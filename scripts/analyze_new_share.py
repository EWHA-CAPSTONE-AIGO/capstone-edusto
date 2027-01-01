"""실제 결제 기록에서 '그달 결제한 사람 중 처음 결제한 사람 비율'을 계산합니다. F2 신규 가입 비율 점검의 참고 범위입니다.

정의는 Recurly의 acquisition rate(그달 신규 유료 구독자 ÷ 전체 유료 구독자)를 따르되, 구독자 대신 그달 결제한 사람을 셉니다.
- KKBox: 자료 첫 12개월(2015년)은 이전 결제가 안 보여 신규가 부풀려지므로 뺍니다.
  대회용 표본이라 전체 가입자와 다를 수 있습니다. 마지막 석 달 값을 따로 봅니다.
- EdNet: 기간권 판매라 '구매자 중 첫 구매자 비율'입니다. 시각이 옮겨져 있어 30일 단위로만 묶습니다.
원본은 data/raw/ 에 두고 git에 올리지 않습니다.

실행: uv run -q --no-project --with polars python scripts/analyze_new_share.py
"""
from __future__ import annotations

from pathlib import Path

import polars as pl

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
DAY = 86_400_000  # 밀리초


def share(paid: pl.LazyFrame, subset: pl.LazyFrame | None = None) -> pl.DataFrame:
    """user, period 열을 받아 기간별 결제자 수와 첫 결제자 비율을 돌려줍니다.

    첫 결제 시점은 항상 paid 전체에서 구합니다. subset을 주면 그 결제자만 셉니다.
    """
    first = paid.group_by("user").agg(pl.col("period").min().alias("first"))
    return (
        (paid if subset is None else subset).unique().join(first, on="user")
        .group_by("period")
        .agg(pl.len().alias("payers"), (pl.col("period") == pl.col("first")).sum().alias("new"))
        .with_columns((pl.col("new") / pl.col("payers") * 100).round(1).alias("new_pct"))
        .sort("period")
        .collect()
    )


def report(name: str, df: pl.DataFrame) -> None:
    q = [round(df["new_pct"].quantile(p, "linear"), 1) for p in (0.1, 0.5, 0.9)]
    print(f"\n[{name}] 기간 {df.height}개, 결제자 합 {df['payers'].sum():,}")
    print(f"  첫 결제자 비율 하위 10% / 중앙 / 상위 10%: {q[0]} / {q[1]} / {q[2]}%")
    print("  기간별:", " ".join(f"{p}:{v}" for p, v in zip(df["period"], df["new_pct"], strict=True)))


def kkbox() -> None:
    files = [RAW / "kkbox" / n for n in ("transactions.csv", "transactions_v2.csv")]
    # 2015년부터의 이력이 없으면 예전에 결제한 사람이 신규로 잡히므로 멈춥니다
    if not files[0].exists():
        raise SystemExit(f"[중단] {files[0]} 가 없습니다. 전체 이력 없이는 첫 결제를 알 수 없습니다.")
    tx = pl.concat([pl.scan_csv(f) for f in files if f.exists()]).filter(
        (pl.col("actual_amount_paid") > 0) & (pl.col("is_cancel") == 0)
    )
    cols = (pl.col("msno").alias("user"), (pl.col("transaction_date") // 100).alias("period"))
    paid = tx.select(*cols)
    df = share(paid)
    print(f"[KKBox] 전체 기간 {df['period'].min()}~{df['period'].max()}")
    report("KKBox 2016-01~2016-12", df.filter(pl.col("period").is_between(201601, 201612)))
    report("KKBox 2016-12~2017-02 (표본 치우침이 가장 작음)", df.filter(pl.col("period").is_between(201612, 201702)))
    auto = share(paid, tx.filter(pl.col("is_auto_renew") == 1).select(*cols))
    report("KKBox 자동 갱신 결제만 2016-12~2017-02", auto.filter(pl.col("period").is_between(201612, 201702)))


def ednet() -> None:
    ev = pl.scan_csv(RAW / "ednet" / "payments_events.csv").filter(pl.col("action_type") == "pay")
    start = ev.select(pl.col("timestamp").min()).collect().item()
    df = share(ev.select(pl.col("user_id").alias("user"), ((pl.col("timestamp") - start) // (30 * DAY)).alias("period")))
    print(f"\n[EdNet] 30일 묶음 {df.height}개")
    # 앞 12묶음은 이전 구매가 안 보이고, 결제자 100명 미만 묶음은 흔들려서 뺍니다
    report("EdNet 13번째 묶음부터", df.filter((pl.col("period") >= 12) & (pl.col("payers") >= 100)))


if __name__ == "__main__":
    kkbox()
    ednet()
