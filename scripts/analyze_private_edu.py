"""초중고사교육비조사 2025 원자료(MDIS 공공용, 연간자료 B형)에서 유료 인강에 쓰는 월 지출을 계산합니다.

원자료는 MDIS에서 직접 받아 data/raw/mdis/ 에 둡니다. git에 올리지 않습니다.
월 지출 = 연간 비용 ÷ 12 (만원), 가중값 적용. A형은 학년 대신 시도가 있어 쓰지 않습니다.
사교육 참여율과 1인당 월평균 사교육비가 KOSIS 공표값과 다르면 멈춥니다(학교급과 학년 모두).

실행: uv run -q --no-project --with polars python scripts/analyze_private_edu.py
"""
from __future__ import annotations

from pathlib import Path

import polars as pl

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
SCHOOLS = {"초등학교": ["1"], "중학교": ["2"], "고등학교": ["3", "4"], "고등학교(특성화고 제외)": ["3"]}
PRICES = {"초등학교": [79_000, 89_000], "중학교": [79_000, 89_000], "고등학교(특성화고 제외)": [119_000, 129_000]}  # docs/mock_companies.md
KOSIS = {"초등학교": "1", "중학교": "2", "고등학교": "3"}


def load() -> pl.DataFrame:
    files = sorted((RAW / "mdis").glob("2025_*_B*.csv"))
    if len(files) != 1:
        raise SystemExit(f"[중단] data/raw/mdis 에 2025년 B형 CSV가 {len(files)}개입니다. 1개만 두세요.")
    raw = files[0].read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp949")
    d = pl.read_csv(text.encode(), infer_schema_length=0)

    def num(c: str) -> pl.Expr:
        return pl.col(c).str.strip_chars().cast(pl.Float64)

    return d.select(school=pl.col("학교급구분코드").str.strip_chars(), grade=pl.col("학년").str.strip_chars().cast(pl.Int64), w=num("가중값"), total=num("사교육비총비용") / 12,
                    online=num("사교육비_일반교과_유료인터넷및통신강좌비용") / 12)


def published(table: str, grade: int = 0) -> float:
    """grade가 0이면 학교급 전체, 아니면 그 학년의 공표값입니다."""
    d = pl.read_csv(RAW / "kosis" / f"101_{table}.csv", infer_schema_length=0)
    v = d.filter((pl.col("PRD_DE") == "2025") & (pl.col("C1") == "00") & (pl.col("ITM_ID") == f"T{grade + 1:02d}"))["DT"]
    if len(v) != 1:
        raise SystemExit(f"[중단] KOSIS {table}에서 2025년 값을 하나로 찾지 못했습니다.")
    return float(v[0])


def quantile(d: pl.DataFrame, p: float) -> float:
    d = d.sort("online").with_columns(cum=pl.col("w").cum_sum())
    return d.filter(pl.col("cum") >= d["w"].sum() * p)["online"][0]


def main() -> None:
    data, rows = load(), []
    groups = [(name, name, 0, data.filter(pl.col("school").is_in(codes))) for name, codes in SCHOOLS.items()]
    for name, count in (("초등학교", 6), ("중학교", 3), ("고등학교", 3)):
        groups += [(f"{name[0]}{g}", name, g, data.filter(pl.col("school").is_in(SCHOOLS[name]) & (pl.col("grade") == g)))
                   for g in range(1, count + 1)]
    for name, school, grade, d in groups:
        weight = d["w"].sum()
        rate = d.filter(pl.col("total") > 0)["w"].sum() / weight * 100
        mean = (d["total"] * d["w"]).sum() / weight
        if school in KOSIS:
            for label, mine, table in (("참여율", rate, "DT_1PE102_"), ("월평균 사교육비", mean, "DT_1PE101_")):
                official = published(table + KOSIS[school], grade)
                if abs(mine - official) > 0.1:
                    raise SystemExit(f"[중단] {name} {label}: 계산 {mine:.2f}, 공표 {official:.2f}")
        u = d.filter(pl.col("online") > 0)
        users = u["w"].sum()
        row = {"school": name, "respondents": d.height, "online_users": u.height, "online_rate": round(users / weight * 100, 1),
               "mean": round((u["online"] * u["w"]).sum() / users, 1)}
        row |= {f"p{int(p * 100)}": round(quantile(u, p), 1) for p in (0.1, 0.25, 0.5, 0.75, 0.9)}
        rows.append(row)
        for price in PRICES.get(name, []):
            share = u.filter(pl.col("online") * 10_000 <= price)["w"].sum() / users * 100
            print(f"{name}: 월 {price:,}원 이하로 쓰는 이용자 {share:.0f}%")
    for label, codes in (("초·중", ["1", "2"]), ("고", ["3", "4"])):
        u = data.filter(pl.col("school").is_in(codes) & (pl.col("online") > 0)).with_columns(pl.col("school").replace("4", "3"))
        mix = u.group_by("school", "grade").agg(pl.col("w").sum()).sort("school", "grade")
        print(f"{label} 유료 인강 이용자의 학년 구성(%):", (mix["w"] / mix["w"].sum() * 100).round(1).to_list())
    out = pl.DataFrame(rows)
    out.write_csv(RAW / "mdis" / "online_spend_by_school.csv", include_bom=True)
    with pl.Config(tbl_rows=30, tbl_cols=12, tbl_width_chars=160):
        print("KOSIS 공표값과 일치\n", out)


if __name__ == "__main__":
    main()
