"""표본 안정성(⑤)과 기준 모델 백테스트(⑥, dev만 사용).
사용: python 07_sample_check.py <interim_dir> <sample_dir>"""
import importlib.util
import json
import pathlib
import sys
import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location("c", pathlib.Path(__file__).with_name("02_clean.py"))
c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)
D, S = sys.argv[1:3]
meta = json.load(open(f"{S}/manifest.json"))
FX, N = meta["krw_per_twd"], meta["samples"]["dev"]["users"]

print("## 5. 표본 안정성")
u = pd.read_parquet(f"{D}/users.parquet", columns=["user_id", "first_paid_date", "gap_method_user"])
u = u[u.first_paid_date.notna() & ~u.gap_method_user].reset_index(drop=True)
t = pd.read_parquet(f"{D}/transactions_clean.parquet",
                    columns=["user_id", "transaction_date", "active_until", "revenue"])
t["uid"] = pd.Series(np.arange(len(u)), index=u.user_id).reindex(t.user_id).to_numpy()
t = t[t.uid.notna()]
t["uid"] = t.uid.astype(int)
base = 2015 * 12
tm = c.month_index(t.transaction_date).to_numpy() - base
fm = c.month_index(u.first_paid_date).to_numpy() - base
rev = np.zeros((len(u), 27), "float32")
np.add.at(rev, (t.uid.to_numpy(), tm), t.revenue.to_numpy())
k = t[(t.transaction_date.to_numpy() >= u.first_paid_date.to_numpy()[t.uid]) & (tm <= fm[t.uid] + 12)]
lastx = k.drop_duplicates("uid", keep="last")
act = np.zeros(len(u), bool)
act[lastx.uid] = c.month_index(lastx.active_until).to_numpy() - base >= fm[lastx.uid] + 12
elig = (fm + 12 <= 26) & (fm + base >= c.RELIABLE_FROM)
pop_shape = rev.sum(0) / rev.sum()
out = []
for seed in range(1000, 1200):
    i = np.random.default_rng(seed).choice(len(u), N, replace=False)
    r = rev[i]
    m = r.sum(0, dtype="float64")
    out.append((100 * act[i][elig[i]].mean(), m[15:].mean() * FX / 1e4, 100 * np.abs(m / m.sum() / pop_shape - 1).max()))
o = pd.DataFrame(out, columns=["12개월 유지율(%)", "월 매출(만 원)", "월별 비중 최대 오차(%)"])
print(f"전체: 12개월 유지율 {100 * act[elig].mean():.2f}%")
print("seed 10개:"); print(o[:10].describe().loc[["mean", "std", "min", "max"]].round(2).to_string())
print("seed 200개:"); print(o.describe().loc[["mean", "std", "min", "max"]].round(2).to_string())

print("\n## 6. 기준 모델 백테스트 (dev, 2016-10 ~ 2017-03 가림)")
d = pd.read_csv(f"{S}/dev_transactions.csv", low_memory=False, parse_dates=["event_date", "expire_date"])
du = d[d.event_type == "new"][["user_id", "event_date"]].rename(columns={"event_date": "first_paid_date"}).reset_index(drop=True)
x = pd.DataFrame({"uid": pd.Series(du.index, index=du.user_id)[d.user_id].to_numpy(), "transaction_date": d.event_date,
                  "active_until": d.expire_date, "is_cancel": (d.event_type == "cancel").astype(int),
                  "revenue": d.paid_amount, "plan_days_adj": d.plan_period_days})
CUT = 21  # 2015-01=0 → 2016-10
train = x[x.transaction_date < "2016-10-01"]


def grid(tab, col):
    p = tab.pivot(index="cohort_month", columns="month", values=col)
    return p.to_numpy()


full, tr = c.cohort_table(x, du, "first_paid_date"), c.cohort_table(train, du, "first_paid_date")
A = grid(tr, "active_users")[:CUT, :CUT]          # 학습 구간에서 보이는 이용 중 사용자만 사용
num, den = np.zeros(CUT), np.zeros(CUT)
for i in range(CUT):
    for j in range(i + 1, CUT):
        num[j - i] += A[i, j]; den[j - i] += A[i, j - 1]
ratio = np.ones(CUT + 6)
ratio[1:CUT] = num[1:] / den[1:]
ratio[CUT:] = num[-3:].sum() / den[-3:].sum()     # 관측된 적 없는 경과 기간은 마지막 3개 비율(외삽)
res = []
for col, name in (("revenue_cash_twd", "결제월 기준"), ("revenue_accrual_twd", "이용일 배분 기준")):
    R, F = grid(tr, col)[:CUT, :CUT], grid(full, col)
    arpu = np.nansum(R[:, CUT - 6:CUT]) / np.nansum(A[:, CUT - 6:CUT])   # 최근 6개월 이용자당 매출
    for h in range(6):
        pred = sum(A[i, CUT - 1] * np.prod(ratio[CUT - i:CUT - i + h + 1]) for i in range(CUT)) * arpu
        res.append({"기준": name, "월": f"{2016 + (9 + h) // 12}-{(9 + h) % 12 + 1:02d}", "예측(만 원)": pred / 1e4,
                    "실제 기존(만 원)": np.nansum(F[:CUT, CUT + h]) / 1e4, "신규 실제(만 원)": np.nansum(F[CUT:, CUT + h]) / 1e4})
r = pd.DataFrame(res)
r["오차%"] = 100 * (r["예측(만 원)"] / r["실제 기존(만 원)"] - 1)
print(r.round(1).to_string(index=False))
print("기존 사용자 매출 MAPE(%):", r.assign(a=r["오차%"].abs()).groupby("기준").a.mean().round(2).to_dict())
