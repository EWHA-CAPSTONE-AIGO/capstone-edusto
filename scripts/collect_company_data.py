"""실제 기업 재무 수집: 모의데이터의 매출 규모·성장률·선수수익 비율을 실제 값에 맞추기 위한 자료

표준 라이브러리만 사용합니다. 키는 저장소 루트의 .env 에서 읽습니다.

  python3 scripts/collect_company_data.py dart   # 교육 기업 연간 재무 (DART_API_KEY)
  python3 scripts/collect_company_data.py sec    # 해외 교육 상장사 분기 재무 (키 없음)

결과는 data/raw/opendart/edu_annual_financials.csv, data/raw/sec/edu_quarterly.csv 입니다.
"""
from __future__ import annotations

import html
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from collect_public_data import DART_FATAL, RAW, http_get, load_env, need_key, write_csv

# 회사명: (DART 고유번호, 유형). 유형은 대표 서비스를 보고 팀이 임시로 나눈 값이다.
# A 학년진급 / B 입시(중·고등 학원 포함) / C 자격·직무 / D 어학·취미·콘텐츠 구독 / M 혼합(해외 회사만)
COMPANIES: dict[str, tuple[str, str]] = {
    "천재교과서": ("00973414", "A"),
    "단비교육": ("01385281", "A"),
    "아이스크림에듀": ("00983934", "A"),
    "웅진씽크빅": ("00628189", "A"),
    "대교": ("00108913", "A"),
    "교원구몬": ("01503674", "A"),
    "재능교육": ("00185152", "A"),
    "한솔교육": ("00246301", "A"),
    "비상엠러닝": ("01380754", "A"),
    "비상교육": ("00520887", "A"),
    "천재교육": ("00202228", "A"),
    "잉글리시에그": ("01126439", "A"),
    "튼튼영어": ("01545564", "A"),
    "웅진컴퍼스": ("00886677", "A"),
    "호두랩스": ("01543566", "A"),
    "에누마코리아": ("01630701", "A"),
    "아이헤이트플라잉버그스": ("01757691", "A"),
    "NE능률": ("00363927", "A"),
    "메가스터디교육": ("01074862", "B"),
    "디지털대성": ("00398808", "B"),
    "이투스에듀": ("01673937", "B"),
    "강남대성학원": ("00852698", "B"),
    "하이컨시": ("01374692", "B"),
    "이감": ("01420797", "B"),
    "오누이": ("01640753", "B"),
    "매스프레소": ("01563047", "B"),
    "디쉐어": ("01328620", "B"),
    "타임교육": ("00929431", "B"),
    "그로비교육": ("01740354", "B"),
    "정상제이엘에스": ("00287788", "B"),
    "아발론교육": ("00666383", "B"),
    "에스티유니타스": ("00963295", "C"),
    "에듀윌": ("00875875", "C"),
    "챔프스터디": ("00866080", "C"),
    "해커스어학원": ("00563776", "C"),
    "박문각": ("01157730", "C"),
    "메가엠디": ("00807555", "C"),
    "YBM넷": ("00307222", "C"),
    "데이원컴퍼니": ("01455492", "C"),
    "팀스파르타": ("01724523", "C"),
    "코드잇": ("01801211", "C"),
    "엘리스그룹": ("01754737", "C"),
    "그렙": ("01614624", "C"),
    "휴넷": ("00271343", "C"),
    "멀티캠퍼스": ("00425351", "C"),
    "유비온": ("00531078", "C"),
    "윌비스": ("00104999", "C"),
    "링글": ("01641886", "D"),
    "야나두": ("01157545", "D"),
    "에스제이더블유인터내셔널": ("01088245", "D"),
    "골드앤에스": ("00249502", "D"),
    "위버스마인드": ("01082180", "D"),
    "퀄슨": ("01367559", "D"),
    "캐럿글로벌": ("01374337", "D"),
    "민병철교육그룹": ("01464612", "D"),
    "클래스101": ("01543821", "D"),
    "리디": ("01083587", "D"),
    "왓챠": ("01450424", "D"),
}

ITEMS = {
    "revenue": r"매출액|영업수익|매출|수익\(매출액\)|매출및지분법손익|수익",
    "operating_income": r"영업이익|영업손실|영업손익|영업이익\(손실\)|영업손실\(이익\)|영업손익\(손실\)|영업\(손실\)이익|영업\(손실\)|영업\(손\)익",
    "net_income": r"(연결)?(당기순이익|당기순손실|당기순손익|당기순이익\(손실\)|당기순손실\(이익\)|당기순\(손실\)이익|당기순\(손\)익|당기순손익\(손실\))",
    "cash": r"현금및현금성자산|현금및현금등가물",
    "deferred_revenue": r"(유동)?선수수익",
    "advances": r"선수금",
    "contract_liabilities": r"(유동)?계약부채",
    "refund_liabilities": r"(유동)?(환불부채|환불충당부채|반품충당부채|환불부채\(유동\))",
    "assets": r"자산총계|자산총액",
    "liabilities": r"부채총계|부채총액",
    "equity": r"자본총계|자본총액",
    "operating_cash_flow": r"영업활동(으로인한)?(순)?현금(흐름|유출입|유입\(유출\))(액)?",
    "advertising": r"광고선전비",
    "commissions": r"지급수수료",
}
ITEM_RE = {k: re.compile(v) for k, v in ITEMS.items()}
UNIT = {"원": 1, "천원": 1_000, "백만원": 1_000_000}


def label(s: str) -> str:
    """'Ⅰ. 매출액 (주석 3)' → '매출액'"""
    s = re.sub(r"\s", "", s)
    s = re.sub(r"\((주석?|주)[\d,.\-~및와주석]*\)", "", s)
    return re.sub(r"^([ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩⅪⅫIVX]+|\(?\d+\)?)[.\)]?(?=[가-힣(])", "", s)


def number(s: str) -> int | None:
    s = re.sub(r"\s", "", s)
    m = re.fullmatch(r"([(\-△▲]?)([\d,]+)\)?", s)
    if not m or not re.search(r"\d", s):
        return None
    v = int(m[2].replace(",", ""))
    return -v if m[1] else v


def cells(row: str) -> list[str]:
    return [html.unescape(re.sub(r"<[^>]+>", "", c)).replace("\u3000", " ").strip()
            for c in re.findall(r"<T[EDHU]\b[^>]*>(.*?)</T[EDHU]>", row, re.S)]


def parse_audit(xml: str) -> dict[str, tuple[int | None, int | None]]:
    """감사보고서 본문의 재무상태표·손익계산서·현금흐름표에서 (당기, 전기) 값을 뽑는다."""
    out: dict[str, tuple[int | None, int | None]] = {}
    seen: set[str] = set()
    for m in re.finditer(r"<TABLE\b.*?</TABLE>", xml, re.S):
        rows = [cells(r) for r in re.findall(r"<TR\b.*?</TR>", m[0], re.S)]
        names = {label(r[0]) for r in rows if r}
        if any(ITEM_RE["assets"].fullmatch(n) for n in names) and any(ITEM_RE["liabilities"].fullmatch(n) for n in names):
            kind, keys = "BS", ("cash", "deferred_revenue", "advances", "contract_liabilities",
                                "refund_liabilities", "assets", "liabilities", "equity")
        elif any(ITEM_RE["net_income"].fullmatch(n) for n in names) and any(ITEM_RE["revenue"].fullmatch(n) for n in names):
            kind, keys = "IS", ("revenue", "operating_income", "net_income", "advertising", "commissions")
        elif any(ITEM_RE["operating_cash_flow"].fullmatch(n) for n in names):
            kind, keys = "CF", ("operating_cash_flow",)
        else:
            continue
        # 본문 재무제표는 행이 많다. 주석의 종속기업 요약표는 건너뛴다
        if kind in seen or len(rows) < 12:
            continue
        units = re.findall(r"단위\s*:\s*(천원|백만원|원)", re.sub(r"<[^>]+>", "", xml[max(0, m.start() - 2500):m.start()]) )
        if not units:
            continue
        k = UNIT[units[-1]]
        head = [re.sub(r"\s", "", h) for h in rows[0]]
        note = any("주석" in h for h in head)
        # 기간 열 수: 보통 당기·전기 2개, 설립 첫해 1개, 상장사 사업보고서 3개
        periods = sum(bool(re.search(r"\d", h) or h in ("당기", "전기", "전전기", "당기말", "전기말")) for h in head)
        if not periods:  # 기간 표시가 없는 표는 주석의 요약표다
            continue
        seen.add(kind)
        for r in rows[1:]:
            if len(r) < 3:
                continue
            name = label(r[0])
            vals = r[2:] if note else r[1:]
            width, rest = divmod(len(vals), periods)
            if not width or rest:
                continue
            pair = tuple(next((v for v in map(number, vals[i * width:(i + 1) * width]) if v is not None), None)
                         for i in range(2))
            for key in keys:
                if ITEM_RE[key].fullmatch(name) and pair != (None, None):
                    if key in out:
                        # 유동·비유동처럼 같은 이름이 두 번 나오면 더한다. 그 밖의 항목은 첫 값만 쓴다
                        if key in ("deferred_revenue", "contract_liabilities", "refund_liabilities", "advances"):
                            a = out[key]
                            out[key] = tuple((x or 0) + (y * k if y else 0) if x is not None or y is not None else None
                                             for x, y in zip(a, pair))
                    else:
                        # '영업손실' 행은 10, (10), -10 어느 쪽으로 적혀 있어도 손실이므로 음수로 맞춘다
                        loss = key in ("operating_income", "net_income") and re.fullmatch(r"(연결)?(영업|당기순)손실", name)
                        out[key] = tuple(None if v is None else (-abs(v) if loss else v) * k for v in pair)
    return out


def dart_json(api: str, **params) -> dict:
    d = json.loads(http_get(f"https://opendart.fss.or.kr/api/{api}.json",
                            {"crtfc_key": need_key("DART_API_KEY"), **params}))
    if d.get("status") in DART_FATAL:
        sys.exit(f"[OpenDART 오류 {d['status']}] {DART_FATAL[d['status']]}")
    return d


def decode(b: bytes) -> str:
    """2021년 무렵까지의 공시는 CP949, 그 뒤는 UTF-8이다."""
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("cp949", "replace")


def document(no: str) -> bytes:
    """공시 원문 zip. 한 번 받은 것은 data/raw/opendart/documents 에서 다시 읽는다."""
    path = RAW / "opendart" / "documents" / f"{no}.zip"
    if not path.exists():
        blob = http_get("https://opendart.fss.or.kr/api/document.xml",
                        {"crtfc_key": need_key("DART_API_KEY"), "rcept_no": no})
        if not zipfile.is_zipfile(io.BytesIO(blob)):
            raise zipfile.BadZipFile(no)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(blob)
        time.sleep(0.1)
    return path.read_bytes()


def audit_rows(name: str, code: str, kind: str) -> list[dict]:
    """회사 하나의 연도별 재무. 연결이 있으면 연결, 없으면 별도를 쓴다."""
    items = [it for ty in ("A", "F")  # A 정기공시, F 외부감사
             for it in dart_json("list", corp_code=code, bgn_de="20150101", end_de=f"{date.today():%Y%m%d}",
                                 pblntf_ty=ty, page_count=100).get("list", [])]
    best: dict[str, tuple] = {}
    for it in items:  # 최신 접수 순. 정정본이 있으면 정정본이 먼저 온다
        m = re.search(r"(연결감사보고서|감사보고서|사업보고서) \((\d{4})\.(\d{2})\)", it["report_nm"])
        if not m or "첨부" in it["report_nm"]:
            continue
        rank = {"사업보고서": 3, "연결감사보고서": 2, "감사보고서": 1}[m[1]]
        period = f"{m[2]}-{m[3]}"
        if period not in best or rank > best[period][0]:
            best[period] = (rank, m[1], it["rcept_no"])
    rows = []
    for period, (_, report, no) in sorted(best.items()):
        try:
            with zipfile.ZipFile(io.BytesIO(document(no))) as z:
                docs = {i.filename: decode(z.read(i)) for i in z.infolist()}
        except (zipfile.BadZipFile, RuntimeError):
            print(f"  [건너뜀] {name} {period} 원문 없음")
            continue
        # 첨부 파일 번호 00761 = 연결감사보고서, 00760 = 별도 감사보고서. 연결을 먼저 쓴다
        order = sorted(docs, key=lambda f: ("_00761" not in f, "_00760" not in f))
        fs, vals = "", {}
        for f in order:
            vals = parse_audit(docs[f])
            fs = "CFS" if "_00761" in f else "OFS" if "_00760" in f else "본문"
            if "revenue" in vals:
                break
        row = {"company": name, "corp_code": code, "type": kind, "period": period, "report": report, "fs": fs, "rcept_no": no}
        for key in ITEMS:
            cur, prev = vals.get(key, (None, None))
            row[key], row[f"{key}_prev"] = cur, prev
        rows.append(row)
    return rows


def check(rows: list[dict]) -> None:
    """검산 ① 자산 = 부채 + 자본 ② 올해 보고서의 전기 매출 = 작년 보고서의 당기 매출"""
    by = {(r["company"], r["period"]): r for r in rows}
    for r in rows:
        a, l, e = r["assets"], r["liabilities"], r["equity"]
        r["balance_ok"] = None if None in (a, l, e) else abs(a - l - e) <= max(2_000_000, abs(a) * 1e-6)
        y, m = r["period"].split("-")
        p = by.get((r["company"], f"{int(y) - 1}-{m}"))
        r["prev_match"] = None
        if p and p["fs"] == r["fs"] and p["revenue"] and r["revenue_prev"]:
            r["prev_match"] = abs(p["revenue"] - r["revenue_prev"]) <= abs(p["revenue"]) * 0.001


def cmd_dart() -> None:
    need_key("DART_API_KEY")
    with ThreadPoolExecutor(5) as pool:
        rows = [r for rs in pool.map(lambda kv: audit_rows(kv[0], *kv[1]), COMPANIES.items()) for r in rs]
    check(rows)
    write_csv(RAW / "opendart" / "edu_annual_financials.csv", rows)
    n = len(rows)
    print(f"  회사 {len({r['company'] for r in rows})}곳, 매출 있음 {sum(r['revenue'] is not None for r in rows)}/{n}")
    for c in ("balance_ok", "prev_match"):
        print(f"  {c}: 통과 {sum(r[c] is True for r in rows)}, 실패 {sum(r[c] is False for r in rows)}, 확인 불가 {sum(r[c] is None for r in rows)}")


# ---------------------------------------------------------------- SEC
SEC = {"Duolingo": (1562088, "D"), "Coursera": (1651562, "C"), "Udemy": (1607939, "C"), "Chegg": (1364954, "M"),
       "Nerdy": (1819404, "M"), "2U": (1459417, "C"), "Stride": (1157408, "A")}
SEC_TAGS = {
    "revenue": ("RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet",
                "RevenueFromContractWithCustomerIncludingAssessedTax"),
    "net_income": ("NetIncomeLoss", "ProfitLoss"),
    "deferred_revenue": ("ContractWithCustomerLiabilityCurrent", "DeferredRevenueCurrent"),
    "cash": ("CashAndCashEquivalentsAtCarryingValue",),
}


def sec_quarters(facts: dict, tags: tuple[str, ...], flow: bool) -> dict[str, int]:
    out: dict[str, int] = {}
    for tag in tags:
        got: dict[str, tuple[str, int]] = {}
        spans: dict[tuple[str, str], tuple[str, int]] = {}
        for v in facts.get(tag, {}).get("units", {}).get("USD", []):
            if not flow:
                if v["end"] not in got or v["filed"] > got[v["end"]][0]:
                    got[v["end"]] = (v["filed"], v["val"])
            else:
                key = (v["start"], v["end"])
                if key not in spans or v["filed"] > spans[key][0]:
                    spans[key] = (v["filed"], v["val"])
        if flow:
            days = lambda s, e: (date.fromisoformat(e) - date.fromisoformat(s)).days  # noqa: E731
            for (s, e), v in spans.items():
                if 80 <= days(s, e) <= 100:
                    got[e] = v
            for (s, e), v in spans.items():  # 4분기 = 연간 − 9개월 누적
                if 350 <= days(s, e) <= 380 and e not in got:
                    nine = [x for (s2, e2), x in spans.items() if s2 == s and 260 <= days(s2, e2) <= 285]
                    if nine:
                        got[e] = (v[0], v[1] - nine[0][1])
        for e, (_, val) in got.items():
            out.setdefault(e, val)
    return out


def cmd_sec() -> None:
    rows = []
    for name, (cik, kind) in SEC.items():
        req = urllib.request.Request(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json",
                                     headers={"User-Agent": "academic-research-script"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.load(r)
        except Exception as e:  # noqa: BLE001
            print(f"  [건너뜀] {name}: {e}")
            continue
        g = d["facts"]["us-gaap"]
        q = {k: sec_quarters(g, t, k in ("revenue", "net_income")) for k, t in SEC_TAGS.items()}
        for end in sorted(q["revenue"]):
            rows.append({"company": name, "entity": d["entityName"], "type": kind, "quarter_end": end, "currency": "USD",
                         **{k: q[k].get(end) for k in SEC_TAGS}})
        print(f"  {name} ({d['entityName']}): 분기 {len(q['revenue'])}개")
        time.sleep(0.3)
    write_csv(RAW / "sec" / "edu_quarterly.csv", rows)


if __name__ == "__main__":
    load_env()
    cmds = {"dart": cmd_dart, "sec": cmd_sec}
    if len(sys.argv) != 2 or sys.argv[1] not in cmds:
        sys.exit(__doc__)
    cmds[sys.argv[1]]()
