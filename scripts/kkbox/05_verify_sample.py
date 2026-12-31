"""표본 검증: 개발·검증 사용자 분리, 첫 행 신규, 원화 환산, 정제본과의 대사.
사용: python 05_verify_sample.py <interim_dir> <v1>"""
import json
import sys
import pandas as pd

D, V = sys.argv[1:3]
meta = json.load(open(f"{D}/sample_{V}/manifest.json"))
t = pd.read_parquet(f"{D}/transactions_clean.parquet",
                    columns=["user_id", "transaction_date", "source_file", "source_row", "revenue"])
t["record_id"] = t.source_file.astype(str).map({"transactions.csv": "v1-", "transactions_v2.csv": "v2-"}) + t.source_row.astype(str)
free_only = set(pd.read_parquet(f"{D}/users.parquet", columns=["user_id", "first_paid_date"])
                .query("first_paid_date.isna()").user_id)
fail, users = 0, {}
for n in ("dev", "val"):
    f = pd.read_csv(f"{D}/sample_{V}/{n}_transactions.csv", low_memory=False, parse_dates=["event_date"])
    lab = pd.read_csv(f"{D}/sample_{V}/{n}_labels.csv")
    users[n] = set(f.user_id)
    first = f.drop_duplicates("user_id")
    src = f[["record_id", "user_id", "paid_amount"]].merge(t[t.user_id.isin(users[n])], on="record_id", how="left")
    b0, b1 = meta["scale_base_months"]
    base = f[f.event_date.between(b0, pd.Period(b1).end_time)].paid_amount.sum() / 12
    for name, ok in {
        "열 17개": f.shape[1] == 17, "record_id 중복 없음": f.record_id.is_unique,
        "라벨 순서 일치": f.record_id.equals(lab.record_id),
        "모든 사용자 첫 행 = 유료 신규": (first.event_type == "new").all() and (first.paid_amount > 0).all(),
        "사용자당 신규 1건": (f.event_type == "new").sum() == len(users[n]) == meta["samples"][n]["users"],
        "무료만 쓴 사용자 없음": not users[n] & free_only,
        "기록 누락 수단 없음": not f.payment_method.isin([31, 33, 34, 39]).any(),
        "취소 금액 0": (f[f.event_type == "cancel"].paid_amount == 0).all(),
        "원본 매출 × 환율 일치": (src.user_id_x == src.user_id_y).all() and (src.paid_amount == src.revenue * meta["krw_per_twd"]).all(),
        "월 매출 6,000만 원 ±5%": abs(base / 6e7 - 1) < .05,
        "마지막 6개월 거래 있음": f.event_date.dt.strftime("%Y-%m").between(*meta["holdout_months"]).any(),
    }.items():
        fail += not ok
        print("통과" if ok else "실패", n, name)
ok = not users["dev"] & users["val"]; fail += not ok
print("통과" if ok else "실패", "개발·검증 사용자 겹침 없음")
sys.exit(bool(fail))
