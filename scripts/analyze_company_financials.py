"""국내 교육 기업 연간 재무(OpenDART)에서 유형별 성장률·영업이익률·선수금 비율의 분포를 계산합니다.

입력: data/raw/opendart/edu_annual_financials.csv (scripts/collect_company_data.py dart 로 만듦, git 제외)
- 회사와 연도를 한데 모아 하위 25% / 중앙값 / 상위 25%를 냅니다.
- 성장률은 같은 보고서 안의 당기 매출과 전기 매출로 계산합니다.
- 모의데이터 검증용으로 남긴 두 곳(HOLDOUT)은 뺍니다. 설정값을 정할 때 본 자료로 다시 검증하지 않기 위해서입니다.

실행: python3 scripts/analyze_company_financials.py           # 검증용 두 곳 제외
      python3 scripts/analyze_company_financials.py --all     # 전체 (비교용)
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "data" / "raw" / "opendart" / "edu_annual_financials.csv"
HOLDOUT = {"아이스크림에듀", "매스프레소"}
NAMES = {"A": "A 학년진급", "B": "B 입시", "C": "C 자격·직무", "D": "D 어학·콘텐츠 구독"}
PREPAID = ("advances", "deferred_revenue", "contract_liabilities")


def num(x: str) -> float | None:
    return float(x) if x else None


def quartiles(v: list[float]) -> str:
    if not v:
        return "자료 없음"
    v = sorted(v)
    out = []
    for p in (0.25, 0.5, 0.75):
        k = (len(v) - 1) * p
        lo, hi = int(k), min(int(k) + 1, len(v) - 1)
        out.append(f"{v[lo] + (v[hi] - v[lo]) * (k - lo):.1f}")
    return " / ".join(out)


def main() -> None:
    drop = set() if "--all" in sys.argv else HOLDOUT
    with SRC.open(encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if r["company"] not in drop]
    print(f"회사 {len({r['company'] for r in rows})}곳, {len(rows)}개 연도" + (f" (제외: {', '.join(sorted(drop))})" if drop else ""))
    print("| 유형 | 회사 | 매출 성장률(%) | 영업이익률(%) | 선수금·선수수익·계약부채 ÷ 매출(%) |")
    print("| --- | --- | --- | --- | --- |")
    for t, name in NAMES.items():
        rs = [r for r in rows if r["type"] == t]
        growth, margin, prepaid = [], [], []
        for r in rs:
            rev, prev, op = num(r["revenue"]), num(r["revenue_prev"]), num(r["operating_income"])
            if not rev:
                continue
            if prev:
                growth.append((rev / prev - 1) * 100)
            if op is not None:
                margin.append(op / rev * 100)
            parts = [num(r[k]) for k in PREPAID]
            if any(x is not None for x in parts):
                prepaid.append(sum(x or 0 for x in parts) / rev * 100)
        print(f"| {name} | {len({r['company'] for r in rs})} | {quartiles(growth)} | {quartiles(margin)} | {quartiles(prepaid)} |")


if __name__ == "__main__":
    main()
