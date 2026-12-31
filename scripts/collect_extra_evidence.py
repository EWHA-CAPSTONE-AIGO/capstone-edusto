"""설정값의 근거를 보강하는 공개 자료를 받고 계산합니다.

1) 한국은행 ECOS: 학원 서비스업생산지수(~2026-11), 교육 업종 개인 신용카드 사용액(~2023-08)의 월별 계절성
2) KOSIS 사교육비조사: 같은 또래를 이어 본 유료 인터넷·통신강좌 참여율 변화
3) UCI Online Retail II(CC BY 4.0): 실제 거래의 중복·취소·원구매 연결 비율

실행: uv run -q --no-project --with polars --with fastexcel python scripts/collect_extra_evidence.py
"""
from __future__ import annotations

import csv
import io
import json
import zipfile
from collections import defaultdict
from statistics import mean, median

import polars as pl
from collect_public_data import RAW, http_get, load_env, need_key, write_csv

ONLINE = "유료인터넷"


def ecos() -> None:
    key = need_key("ECOS_API_KEY")
    for name, table, item in (("academy_index", "901Y038", "I51AJAD/1"), ("education_card", "601Y002", "X/2100/TOT")):
        url = f"https://ecos.bok.or.kr/api/StatisticSearch/{key}/json/kr/1/5000/{table}/M/201501/202611/{item}"
        rows = json.loads(http_get(url))["StatisticSearch"]["row"]
        if len({r["TIME"] for r in rows}) != len(rows):
            raise SystemExit(f"[중단] {name}: 같은 달이 두 번 있습니다. 항목 코드를 확인하세요.")
        write_csv(RAW / "ecos" / f"{name}.csv", [{"month": r["TIME"], "value": r["DATA_VALUE"], "unit": r["UNIT_NAME"]} for r in rows])
        year = defaultdict(dict)
        for r in rows:
            year[r["TIME"][:4]][r["TIME"][4:]] = float(r["DATA_VALUE"])
        index = defaultdict(list)
        for y, v in year.items():
            if len(v) == 12 and y not in ("2020", "2021"):  # 코로나 영향이 큰 해는 뺌
                for m, x in v.items():
                    index[m].append(x / mean(v.values()))
        print(f"  {name}: {len(rows)}개월, 계절지수", {m: round(mean(v), 2) for m, v in sorted(index.items())})


def cohort() -> None:
    rate = defaultdict(dict)
    for n, offset in ((1, 0), (2, 6), (3, 9)):
        with (RAW / "kosis" / f"101_DT_1PE102_{n}.csv").open(encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                names = [v for k, v in r.items() if k.endswith("_NM") and v]
                grade = [v for v in names if v.endswith("학년") and v[:-2].isdigit()]
                if grade and any(ONLINE in v for v in names):
                    rate[int(r["PRD_DE"])][offset + int(grade[0][0])] = float(r["DT"])
    rows = []
    for g in range(1, 12):
        change = {y: rate[y + 1][g + 1] / rate[y][g] - 1 for y in rate if y + 1 in rate}
        usual = {y: v for y, v in change.items() if y != 2020}  # 2020년은 코로나로 급감한 해라 다음 해 반등이 큼
        rows.append({"from_grade": g, "to_grade": g + 1, "median_change": round(median(change.values()), 3),
                     "median_without_2020": round(median(usual.values()), 3), "min": round(min(usual.values()), 3), "max": round(max(usual.values()), 3)})
    write_csv(RAW / "kosis" / "online_rate_by_cohort.csv", rows)
    for r in rows:
        print("  ", r)


def retail() -> None:
    path = RAW / "online_retail" / "online_retail_ii.zip"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(http_get("https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"))
    book = zipfile.ZipFile(path).read("online_retail_II.xlsx")
    sheets = [pl.read_excel(io.BytesIO(book), sheet_id=i, schema_overrides={"Invoice": pl.String, "StockCode": pl.String}) for i in (1, 2)]
    # 2010-12-01~09 거래는 두 시트에 모두 들어 있어 첫 시트에서 뺍니다.
    start = sheets[1]["InvoiceDate"].min()
    d = pl.concat([sheets[0].filter(pl.col("InvoiceDate") < start), sheets[1]], how="vertical_relaxed").rename({"Customer ID": "customer"})
    dup = 1 - d.unique().height / d.height
    d = d.unique().with_columns(cancel=pl.col("Invoice").str.starts_with("C"))
    orders = d.group_by("Invoice").agg(pl.col("cancel").first())
    known = d.filter(pl.col("customer").is_not_null())
    buy = known.filter(~pl.col("cancel") & (pl.col("Quantity") > 0)).select("customer", "StockCode", bought="InvoiceDate", bought_qty="Quantity").sort("bought")
    back = known.filter("cancel").sort("InvoiceDate").join_asof(
        buy, left_on="InvoiceDate", right_on="bought", by=["customer", "StockCode"], strategy="backward", check_sortedness=False)
    linked = back.filter(pl.col("bought").is_not_null()).with_columns(days=(pl.col("InvoiceDate") - pl.col("bought")).dt.total_hours() / 24)
    print(f"  거래 {d.height:,}행, 완전 중복 {dup:.1%}, 취소 주문 {orders['cancel'].mean():.1%}, 원구매와 연결된 취소 {linked.height / back.height:.1%}, "
          f"일부만 취소 {(linked['Quantity'].abs() < linked['bought_qty']).mean():.1%}, 취소까지 일수(25·50·75·90%)",
          [round(linked["days"].quantile(q), 1) for q in (0.25, 0.5, 0.75, 0.9)])


if __name__ == "__main__":
    load_env()
    ecos()
    cohort()
    retail()
