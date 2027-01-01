"""금융위원회 기업 재무정보에서 교육 기업의 요약 재무를 모읍니다.

이 API에는 회사 이름과 업종이 없어서, OpenDART 회사 목록에서 교육 관련 이름을 찾고
법인등록번호로 연결합니다. 결과는 data/raw/fsc/ 에 저장하며 git에 올리지 않습니다.

실행: python3 scripts/collect_small_company_data.py --years 2022 2023 2024 2025
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ThreadPoolExecutor

from collect_public_data import RAW, load_env, need_key, write_csv

OUT = RAW / "fsc"
FSC = "https://apis.data.go.kr/1160100/service/GetFinaStatInfoService_V2/getSummFinaStat_V2"
DART = "https://opendart.fss.or.kr/api/"
NAME = re.compile(
    r"에듀|교육|학습|스터디|잉글리[시쉬]|영어|수학|학원|아카데미|인강|과외|러닝|스쿨|클래스|튜터|edu|learn|study|academy|school|class|tutor",
    re.IGNORECASE,
)
PAGE = 5000


def get(url: str, params: dict) -> bytes:
    """오류가 나도 주소를 출력하지 않습니다. 주소에 인증키가 들어 있습니다."""
    kind = ""
    for _ in range(4):
        try:
            with urllib.request.urlopen(url + "?" + urllib.parse.urlencode(params), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            kind = f"HTTP {e.code}"
        except Exception as e:  # noqa: BLE001
            kind = type(e).__name__
    raise RuntimeError(f"요청 실패: {url} ({kind})")


def fsc_page(key: str, year: int, page: int) -> tuple[int, list[dict]]:
    q = {"serviceKey": key, "numOfRows": PAGE, "pageNo": page, "resultType": "json", "bizYear": year}
    body = json.loads(get(FSC, q))["response"]["body"]
    items = body["items"]["item"] if body.get("items") else []
    return int(body["totalCount"]), items


def fsc_year(key: str, year: int) -> list[dict]:
    path = OUT / f"summary_{year}.csv"
    if path.exists():
        with path.open(encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))
    total, rows = fsc_page(key, year, 1)
    size = len(rows)
    if size:
        with ThreadPoolExecutor(4) as pool:
            for _, more in pool.map(lambda p: fsc_page(key, year, p), range(2, -(-total // size) + 1)):
                rows += more
    if len(rows) != total:
        raise RuntimeError(f"{year}: 전체 {total}건 중 {len(rows)}건만 받음")
    write_csv(path, rows)
    return rows


def dart_companies(key: str, extra: set[str]) -> list[dict]:
    path = OUT / "dart_edu_companies.csv"

    def info(code: str) -> dict:
        d = json.loads(get(DART + "company.json", {"crtfc_key": key, "corp_code": code}))
        if d.get("status") != "000":
            return {"corp_code": code, "status": d.get("status")}
        return {k: d.get(k, "") for k in ("status", "corp_code", "corp_name", "jurir_no", "induty_code", "est_dt")}

    if path.exists():
        with path.open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        # 지난번에 조회가 실패한 기업만 다시 조회합니다
        failed = [r["corp_code"] for r in rows if r.get("status") != "000"]
        if failed:
            with ThreadPoolExecutor(6) as pool:
                again = dict(zip(failed, pool.map(info, failed), strict=True))
            rows = [again.get(r["corp_code"], r) if r.get("status") != "000" else r for r in rows]
            write_csv(path, rows)
            print(f"  실패했던 {len(failed)}곳 다시 조회: {sum(r.get('status') == '000' for r in again.values())}곳 성공")
        return rows
    xml = zipfile.ZipFile(io.BytesIO(get(DART + "corpCode.xml", {"crtfc_key": key}))).read("CORPCODE.xml")
    codes = [
        c.findtext("corp_code")
        for c in ET.fromstring(xml).iter("list")
        if c.findtext("corp_code") in extra or NAME.search(c.findtext("corp_name") or "")
    ]
    print(f"  교육 관련 이름: {len(codes)}곳")
    with ThreadPoolExecutor(6) as pool:
        rows = list(pool.map(info, codes))
    write_csv(path, rows)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", type=int, nargs="+", default=[2022, 2023, 2024, 2025])
    a = ap.parse_args()
    load_env()
    fsc_key = urllib.parse.unquote(need_key("DATA_GO_KR_KEY"))
    with (RAW / "opendart" / "edu_annual_financials.csv").open(encoding="utf-8-sig") as f:
        known = {r["corp_code"]: r["type"] for r in csv.DictReader(f)}
    by_crno = {
        re.sub(r"\D", "", r["jurir_no"]): r
        for r in dart_companies(need_key("DART_API_KEY"), set(known))
        if r.get("jurir_no")
    }
    out = []
    for year in a.years:
        for r in fsc_year(fsc_key, year):
            c = by_crno.get(r["crno"])
            if c:
                out.append({"company": c["corp_name"], "corp_code": c["corp_code"], "type": known.get(c["corp_code"], ""),
                            "industry": c["induty_code"], "founded": c["est_dt"], **r})
    # 같은 회사·연도·재무제표가 두 번 나오면 기준일이 늦은 행만 남깁니다.
    unique = {(r["crno"], r["bizYear"], r["fnclDcd"]): r for r in sorted(out, key=lambda r: r["basDt"])}
    write_csv(OUT / "edu_summary.csv", list(unique.values()))


if __name__ == "__main__":
    main()
