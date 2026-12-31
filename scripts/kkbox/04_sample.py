"""유료 사용자 중 기록 누락 결제수단을 쓰지 않은 사용자만 골라 원화로 환산하고 월 매출 약 6,000만 원 규모의 표본을 만든다.
개발용(dev)과 검증용(val) 사용자는 서로 겹치지 않는다. 학년·학교급 보정은 하지 않은 D 상시형 뼈대다.
사용: python 04_sample.py <raw_dir> <interim_dir>"""
import hashlib
import importlib.util
import json
import pathlib
import sys
import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location("c", pathlib.Path(__file__).with_name("02_clean.py"))
c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)

VERSION = "v1"
SEED = 38
KRW_PER_TWD = 36                      # 가정값. 2016년 환율은 약 35~37원(제3자 사이트 기준), 공식 평균은 TODO(확인)
TARGET = 60_000_000                   # 목표 월 매출(원)
BASE = ("2016-04", "2017-03")         # 규모를 맞추는 기준: 마지막 12개월 평균
HOLDOUT = ("2016-10", "2017-03")      # 백테스트에서 가릴 마지막 6개월


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(1 << 22):
            h.update(b)
    return h.hexdigest()


def summary(t, users_n):
    """표본과 전체를 비교할 지표: 유지율(경과 월별 합산), 이탈·취소 비율, 사용자당 매출."""
    first = t[t.is_first_paid].set_index("user_id").transaction_date
    u = first.reset_index().rename(columns={"transaction_date": "first_paid_date"})
    code = pd.Series(np.arange(len(u)), index=u.user_id)
    tab = c.cohort_table(t.assign(uid=code[t.user_id].to_numpy()), u, "first_paid_date")
    tab = tab[tab.cohort_reliable]
    out = {}
    for age in (1, 3, 6, 12):
        a = tab[tab.age_months == age]
        out[f"유지율 {age}개월(%)"] = 100 * a.active_users.sum() / a.cohort_size.sum()
    out["취소 행(%)"] = 100 * (t.is_cancel == 1).mean()
    out["이탈 확정 행(%)"] = 100 * (t.is_churn == 1).fillna(False).mean()
    out["사용자당 누적 매출(TWD)"] = t.revenue.sum() / users_n
    m = t.groupby(t.transaction_date.dt.to_period("M")).revenue.sum()
    return out, m


def main(raw, interim):
    out = pathlib.Path(interim) / f"sample_{VERSION}"
    out.mkdir(exist_ok=True)
    t = pd.read_parquet(f"{interim}/transactions_clean.parquet")
    u = pd.read_parquet(f"{interim}/users.parquet", columns=["user_id", "first_paid_date", "gap_method_user"])
    # 기록 누락 결제수단을 쓴 사용자는 매출이 끊겨 보이므로 뺀다
    paid = u[u.first_paid_date.notna() & ~u.gap_method_user].reset_index(drop=True)
    # 유료 사용자의 첫 유료 결제일부터만 사용한다(그 전 무료 이용·취소는 제외)
    start = t.user_id.map(paid.set_index("user_id").first_paid_date)
    t = t[start.notna() & (t.transaction_date >= start)].copy()
    # 같은 날 첫 유료 결제보다 앞선 0원 행도 제외해 첫 행이 항상 유료 신규가 되게 한다
    t = t[t.is_first_paid.groupby(t.user_id).cumsum() > 0]
    t["event_type"] = np.where(t.is_cancel == 1, "cancel", np.where(t.is_first_paid, "new", "renew"))

    pop, pop_m = summary(t, len(paid))
    base = pop_m[BASE[0]:BASE[1]].mean() * KRW_PER_TWD
    n = round(len(paid) * TARGET / base)
    perm = np.random.default_rng(SEED).permutation(len(paid))
    report, meta = {"모집단": pop}, {}
    for k, name in enumerate(("dev", "val")):
        ids = paid.user_id.iloc[np.sort(perm[k * n:(k + 1) * n])]
        s = t[t.user_id.isin(set(ids))].copy()
        stat, m = summary(s, n)
        report[name] = stat
        f = pd.DataFrame({
            "record_id": np.where(s.source_file == "transactions.csv", "v1-", "v2-") + s.source_row.astype(str),
            "user_id": s.user_id, "event_date": s.transaction_date, "event_type": s.event_type,
            "plan_id": "P" + s.plan_days_adj.astype(str) + "-" + s.list_price_adj.astype(str),
            "plan_period_days": s.plan_days_adj, "list_price": s.list_price_adj * KRW_PER_TWD,
            "paid_amount": s.revenue * KRW_PER_TWD, "is_auto_renew": s.is_auto_renew == 1,
            "expire_date": s.expire_adj, "payment_method": s.payment_method_id,
            "settlement_date": pd.NA, "settlement_amount": pd.NA, "source_grade": pd.NA,
            "segment": "D", "grade_or_course": pd.NA, "stage_end_date": pd.NA})
        f.to_csv(out / f"{name}_transactions.csv", index=False)
        s.assign(record_id=f.record_id)[["record_id", "is_churn", "is_return", "is_free", "flag_far_expire"]].to_csv(
            out / f"{name}_labels.csv", index=False)
        krw = m * KRW_PER_TWD
        share = (m / m.sum() - pop_m / pop_m.sum()).abs() / (pop_m / pop_m.sum())
        meta[name] = {"users": n, "rows": len(f), "base_monthly_revenue_krw": round(krw[BASE[0]:BASE[1]].mean()),
                      "monthly_revenue_krw": {str(i): int(v) for i, v in krw.items()},
                      "max_monthly_shape_error_pct": round(100 * share.max(), 1),
                      "sha256": {p.name: sha(p) for p in sorted(out.glob(f"{name}_*.csv"))}}
    r = pd.DataFrame(report).round(2)
    r.to_csv(out / "comparison.csv", index_label="지표")
    json.dump({"version": VERSION, "seed": SEED, "krw_per_twd": KRW_PER_TWD, "target_monthly_revenue_krw": TARGET,
               "scale_base_months": BASE, "holdout_months": HOLDOUT, "population_users": len(paid), "excluded": "기록 누락 결제수단(31·33·34·39) 사용자",
               "source_sha256": {p.name: sha(p) for p in sorted(pathlib.Path(raw).glob("transactions*.csv"))},
               "samples": meta}, open(out / "manifest.json", "w"), ensure_ascii=False, indent=1)
    print(r.to_string())
    for k, v in meta.items():
        print(k, {x: v[x] for x in ("users", "rows", "base_monthly_revenue_krw", "max_monthly_shape_error_pct")})


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
