"""KKBox 거래 정제: 병합 → 완전 중복 제거 → 값 보정(원본 보존) → 사건 분류 → 30일 규칙 이탈 → 코호트 집계.
원칙: 완전 중복만 삭제하고 나머지 이상치는 flag_* 로 표시한다. 원본 열은 바꾸지 않고 보정값은 *_adj 열에 둔다.
학년·정산 등 KKBox에 없는 값은 만들지 않는다. 사용: python 02_clean.py <raw_dir> <out_dir>"""
import sys
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.csv as pc

END = pd.Timestamp("2017-03-31")   # 관측 종료일
GRACE = 30                         # 만료 후 재결제 허용 일수 (Kaggle 공식 이탈 정의)
FAR = 450                          # 만료일이 거래일보다 이만큼 넘게 뒤면 표시
RELIABLE_FROM = 2015 * 12 + 3      # 2015-04. 그 이전 첫 거래는 기존 가입자가 섞여 신규로 보기 어렵다
# 원본에 거래 기록이 거의 없는 (결제수단, 월). 08_gap_check.py로 확인. 이탈이 아니라 기록 누락으로 본다
GAPS = {39: ["2015-10", "2016-02", "2016-03", "2016-04", "2016-05", "2016-06"]} | {
    k: ["2015-01", "2015-02", "2015-04", "2015-05"] for k in (31, 33, 34)}
INTS = ["payment_method_id", "payment_plan_days", "plan_list_price", "actual_amount_paid",
        "is_auto_renew", "transaction_date", "membership_expire_date", "is_cancel"]


def month_index(s):
    return (s.dt.year * 12 + s.dt.month - 1).astype("int32")


def month_label(i):
    return f"{i // 12}-{i % 12 + 1:02d}"


def load_raw(raw):
    frames = []
    for name in ("transactions.csv", "transactions_v2.csv"):
        d = pc.read_csv(f"{raw}/{name}", convert_options=pc.ConvertOptions(
            column_types={c: pa.int32() for c in INTS} | {"msno": pa.string()})).to_pandas()
        d["source_file"] = name
        d["source_row"] = np.arange(2, len(d) + 2, dtype="int32")  # 원본 CSV 행 번호(헤더=1), 추적용
        frames.append(d)
    t = pd.concat(frames, ignore_index=True)
    t["source_file"] = t.source_file.astype("category")
    return t


def clean(t):
    """msno 포함 원본 형식의 DataFrame → 정제된 거래. 규칙별 영향 행 수를 함께 돌려준다."""
    log = {"원본 행": len(t)}
    codes, users = pd.factorize(t.msno, sort=True)
    t = t.assign(uid=codes.astype("int32")).drop(columns="msno")
    dup = t.duplicated(["uid"] + INTS)
    log["삭제: 완전 중복"] = int(dup.sum())
    t = t[~dup].copy()
    t["transaction_date"] = pd.to_datetime(t.transaction_date, format="%Y%m%d")
    t["membership_expire_date"] = pd.to_datetime(t.membership_expire_date, format="%Y%m%d")
    td, ed = t.transaction_date, t.membership_expire_date
    pay = t.is_cancel == 0
    gap = (ed - td).dt.days

    # 이용일수 0: 만료일까지의 일수로 복원(28~31일은 30일 요금제로 본다)
    t["flag_plan_days_zero"] = t.payment_plan_days == 0
    restored = gap.where(~gap.between(28, 31), 30).where(gap.between(1, FAR), 0)
    t["plan_days_adj"] = t.payment_plan_days.where(~t.flag_plan_days_zero, restored).astype("int32")
    log["표시·보정: 이용일수 0"] = int(t.flag_plan_days_zero.sum())
    log["  그중 복원 못 함(0 유지)"] = int((t.plan_days_adj == 0).sum())
    # 정가 0인데 결제액이 있음: 정가를 실결제액으로 본다
    t["flag_list_price_zero"] = (t.plan_list_price == 0) & (t.actual_amount_paid > 0)
    t["list_price_adj"] = t.plan_list_price.where(~t.flag_list_price_zero, t.actual_amount_paid)
    log["표시·보정: 정가 0 & 결제액 > 0"] = int(t.flag_list_price_zero.sum())
    # 만료일 < 거래일: 결제는 거래일+이용일수, 취소는 30일 넘게 이르면 거래일로 본다(-1일 등은 정상 취소)
    t["flag_expire_before_tx"] = (pay & (gap < 0)) | (~pay & (gap < -GRACE))
    fixed = td + pd.to_timedelta(t.plan_days_adj.where(pay, 0), unit="D")
    t["expire_adj"] = ed.where(~t.flag_expire_before_tx, fixed)
    log["표시·보정: 만료일이 거래일보다 이름"] = int(t.flag_expire_before_tx.sum())
    t["flag_far_expire"] = gap > FAR
    log[f"표시만: 만료일이 거래일+{FAR}일 초과"] = int(t.flag_far_expire.sum())
    t["is_free"] = pay & (t.actual_amount_paid == 0)
    log["표시만: 0원 이용(체험 등)"] = int(t.is_free.sum())
    # 취소는 새 결제가 아니므로 금액을 매출에서 뺀다(금액이 있는 취소 행의 72.5%는 직전 거래와 금액이 같음)
    t["revenue"] = t.actual_amount_paid.where(pay, 0)
    log["매출 제외: 금액이 있는 취소 행"] = int((~pay & (t.actual_amount_paid > 0)).sum())

    # 사건 순서: 날짜 → 결제 먼저, 취소 나중 → 만료일
    t = t.sort_values(["uid", "transaction_date", "is_cancel", "expire_adj", "source_file", "source_row"],
                      kind="stable").reset_index(drop=True)
    t["same_day_n"] = t.groupby(["uid", "transaction_date"]).uid.transform("size").astype("int16")
    log["표시만: 같은 날 2건 이상"] = int((t.same_day_n > 1).sum())
    pay = t.is_cancel == 0
    g = pay.groupby(t.uid).cumsum()
    t["event_type"] = pd.Categorical(np.where(~pay, "cancel", np.where(g == 1, "new", "renew")),
                                     categories=["new", "renew", "cancel"])
    paid = pay & (t.revenue > 0)
    t["is_first_paid"] = paid & (paid.groupby(t.uid).cumsum() == 1)

    # 이탈: 이 행의 만료일 이후 30일 안에 새 결제가 없으면 1, 관측이 끝나 알 수 없으면 NA
    last = t.uid != t.uid.shift(-1)
    next_td, next_pay = t.transaction_date.shift(-1), pay.shift(-1, fill_value=False)
    # 기록 누락 연결: 같은 누락 수단의 자동갱신이 이어지고 그 사이 달이 모두 누락 월이면 계속 이용한 것으로 본다
    tm = month_index(t.transaction_date)
    nm = tm.shift(-1, fill_value=0)
    bridge = ~last & next_pay & (t.is_auto_renew == 1) & (t.is_auto_renew.shift(-1) == 1) & (nm > tm + 1) & (
        t.payment_method_id == t.payment_method_id.shift(-1)) & t.payment_method_id.isin(list(GAPS))
    for i in np.flatnonzero(bridge):
        gap = GAPS[t.payment_method_id.iat[i]]
        if any(month_label(m) not in gap for m in range(tm.iat[i] + 1, nm.iat[i])):
            bridge.iat[i] = False
    t["flag_record_gap"] = bridge
    t["active_until"] = t.expire_adj.where(~bridge | (t.expire_adj >= next_td), next_td)
    log["표시·연결: 결제수단 기록 누락"] = int(bridge.sum())
    limit = t.active_until + pd.Timedelta(days=GRACE)
    churn = pd.Series(0, index=t.index, dtype="Int8")
    churn[~last & next_pay & (next_td > limit)] = 1
    churn[last & (limit <= END)] = 1
    churn[last & (limit > END)] = pd.NA
    t["is_churn"] = churn
    prev = (churn == 1).fillna(False).astype("int32")
    before = prev.groupby(t.uid).cumsum() - prev
    t["is_return"] = pay & (before > 0) & prev.shift(1, fill_value=0).eq(1)
    log["이탈 확정"] = int((churn == 1).sum())
    log["이탈 여부 미확정(관측 종료)"] = int(churn.isna().sum())
    log["재가입(이탈 뒤 첫 결제)"] = int(t.is_return.sum())
    log["정제 후 행"] = len(t)
    return t, users, log


def build_users(t, users, raw):
    pay = t[t.is_cancel == 0]
    u = pd.DataFrame({"msno": users})
    u["user_id"] = "K" + pd.Series(np.arange(len(users))).astype(str).str.zfill(7)
    u["first_payment_date"] = pay.groupby("uid").transaction_date.min().reindex(u.index)
    u["first_paid_date"] = t[t.is_first_paid].set_index("uid").transaction_date.reindex(u.index)
    u["n_payments"] = pay.groupby("uid").size().reindex(u.index, fill_value=0)
    u["n_cancels"] = (t.is_cancel == 1).groupby(t.uid).sum()
    u["gap_method_user"] = t.payment_method_id.isin(list(GAPS)).groupby(t.uid).any()
    u["revenue_total"] = t.groupby("uid").revenue.sum()
    u["n_churn"] = (t.is_churn == 1).fillna(False).astype(int).groupby(t.uid).sum()
    u["started_free"] = u.first_payment_date.notna() & (u.first_paid_date != u.first_payment_date)
    m = pc.read_csv(f"{raw}/members_v3.csv", convert_options=pc.ConvertOptions(
        include_columns=["msno", "registration_init_time"],
        column_types={"msno": pa.string(), "registration_init_time": pa.int32()})).to_pandas()
    reg = m.set_index("msno").registration_init_time.reindex(users)
    u["registration_date"] = pd.to_datetime(pd.Series(reg.to_numpy()).astype("Int64").astype("string"), format="%Y%m%d")
    u["no_member_info"] = u.registration_date.isna()
    u["cohort_reliable"] = (month_index(u.first_payment_date.fillna(pd.Timestamp("1900-01-01"))) >= RELIABLE_FROM)
    return u


def cohort_table(t, u, col):
    """코호트(첫 결제 월) × 경과 월: 이용 중 사용자, 결제 사용자, 결제월 매출, 이용일 배분 매출.
    이용 중 = 해당 월까지의 마지막 거래 기준 만료 월이 해당 월 이후(중간발표와 같은 정의)."""
    base, n = 2015 * 12, month_index(pd.Series([END]))[0] - 2015 * 12 + 1
    start = u[col]
    c = month_index(start.fillna(pd.Timestamp("1900-01-01"))).to_numpy() - base
    cu = c[t.uid]
    keep = (cu >= 0) & (t.transaction_date >= start.to_numpy()[t.uid])
    x, cu = t[keep], cu[keep]
    tm = month_index(x.transaction_date).to_numpy() - base
    em = month_index(x.active_until).to_numpy() - base
    uid = x.uid.to_numpy()
    lastm = np.r_[(uid[1:] != uid[:-1]) | (tm[1:] != tm[:-1]), True]
    a, cc, uu, ee = tm[lastm], cu[lastm], uid[lastm], em[lastm]
    nxt = np.r_[np.where(uu[1:] == uu[:-1], a[1:], n), n]
    stop = np.minimum(np.minimum(ee, nxt - 1), n - 1)
    ok = stop >= a
    diff = np.zeros((n, n + 1), "int64")
    np.add.at(diff, (cc[ok], a[ok]), 1)
    np.add.at(diff, (cc[ok], stop[ok] + 1), -1)
    active = diff.cumsum(1)[:, :n]
    p = (x.is_cancel == 0).to_numpy()
    rev = np.zeros((n, n)); np.add.at(rev, (cu[p], tm[p]), x.revenue.to_numpy()[p])
    pu = pd.DataFrame({"u": uid[p], "c": cu[p], "m": tm[p]}).drop_duplicates()
    payers = np.zeros((n, n), "int64"); np.add.at(payers, (pu.c, pu.m), 1)
    acc = np.zeros((n, n))
    q = p & (x.revenue.to_numpy() > 0)
    s = x.transaction_date.to_numpy()[q].astype("datetime64[D]")
    days = np.maximum(x.plan_days_adj.to_numpy()[q], 1)
    r, qc = x.revenue.to_numpy()[q], cu[q]
    e = s + days
    for m in range(n):
        ms = np.datetime64(month_label(base + m), "M")
        lo, hi = ms.astype("datetime64[D]"), (ms + 1).astype("datetime64[D]")
        ov = np.clip((np.minimum(e, hi) - np.maximum(s, lo)).astype(int), 0, None)
        acc[:, m] = np.bincount(qc, weights=r * ov / days, minlength=n)
    size = np.bincount(c[c >= 0], minlength=n)
    i, j = np.triu_indices(n)
    return pd.DataFrame({
        "cohort_month": [month_label(base + k) for k in i], "month": [month_label(base + k) for k in j],
        "age_months": j - i, "cohort_size": size[i], "active_users": active[i, j],
        "retention": active[i, j] / size[i], "paying_users": payers[i, j],
        "revenue_cash_twd": rev[i, j].astype("int64"), "revenue_accrual_twd": acc[i, j].round(2),
        "cohort_reliable": i + base >= RELIABLE_FROM})


def template(t, u):
    """F1 CSV 템플릿 v0. KKBox에 없는 열은 비워 둔다. 금액은 원화 환산 전(TWD)."""
    f = pd.DataFrame({
        "record_id": np.where(t.source_file == "transactions.csv", "v1-", "v2-") + t.source_row.astype(str),
        "user_id": u.user_id.to_numpy()[t.uid], "event_date": t.transaction_date, "event_type": t.event_type,
        "plan_id": "P" + t.plan_days_adj.astype(str) + "-" + t.list_price_adj.astype(str),
        "plan_period_days": t.plan_days_adj, "list_price": t.list_price_adj,
        "paid_amount": t.revenue, "is_auto_renew": t.is_auto_renew == 1, "expire_date": t.expire_adj,
        "payment_method": t.payment_method_id})
    for c in ["settlement_date", "settlement_amount", "source_grade", "segment", "grade_or_course", "stage_end_date"]:
        f[c] = pd.NA
    f["currency"] = "TWD"
    return f


def main(raw, out):
    t, users, log = clean(load_raw(raw))
    u = build_users(t, users, raw)
    u.to_parquet(f"{out}/users.parquet", index=False)
    t.assign(user_id=u.user_id.to_numpy()[t.uid]).drop(columns="uid").to_parquet(
        f"{out}/transactions_clean.parquet", index=False)
    cohort_table(t, u, "first_payment_date").to_csv(f"{out}/cohort_monthly_all.csv", index=False)
    cohort_table(t, u, "first_paid_date").to_csv(f"{out}/cohort_monthly_paid.csv", index=False)
    # 기록 누락 수단을 쓴 사용자를 뺀 유료 코호트. 매출 예측(F3)에는 이 표를 권장한다
    ok = ~u.gap_method_user.to_numpy()
    cohort_table(t[ok[t.uid]], u.assign(first_paid_date=u.first_paid_date.where(ok)), "first_paid_date").to_csv(
        f"{out}/cohort_monthly_paid_nogap.csv", index=False)
    pick = np.random.default_rng(38).choice(len(users), 1000, replace=False)
    template(t[t.uid.isin(pick)], u).to_csv(f"{out}/f1_template_sample.csv", index=False)
    log |= {"사용자": len(users), "결제 없이 취소만 있는 사용자": int((u.n_payments == 0).sum()),
            "기록 누락 수단을 쓴 유료 사용자": int((u.gap_method_user & u.first_paid_date.notna()).sum()),
            "0원 이용으로 시작한 사용자": int(u.started_free.sum()),
            "가입일 정보 없는 사용자": int(u.no_member_info.sum())}
    pd.Series(log, name="count").rename_axis("rule").to_csv(f"{out}/cleaning_log.csv")
    print("\n".join(f"{k}: {v:,}" for k, v in log.items()))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
