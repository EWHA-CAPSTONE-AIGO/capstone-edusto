"""거래 기록 공백 점검: 결제수단별 월 결제 수, 월별 재결제율, 이탈 후 재가입 간격.
사용: python 08_gap_check.py <interim_dir>"""
import sys
import numpy as np
import pandas as pd
pd.set_option("display.width", 250)
t = pd.read_parquet(f"{sys.argv[1]}/transactions_clean.parquet",
                    columns=["user_id", "transaction_date", "expire_adj", "is_cancel", "is_auto_renew", "plan_days_adj",
                             "payment_method_id", "is_churn", "is_return", "revenue"])
t["m"] = t.transaction_date.dt.to_period("M")
p = t[(t.is_cancel == 0) & (t.revenue > 0)]
g = p.groupby(["payment_method_id", "m"]).size().unstack(fill_value=0)
g = g.loc[g.sum(axis=1).nlargest(14).index]
g.columns = [str(c)[2:] for c in g.columns]
print("## 결제수단별 월 유료 결제 수(천 건)"); print((g / 1000).round(1).to_string())
ms = sorted(p.m.unique()); s = {}
for m, x in p.groupby("m"):
    s[m] = set(x.user_id[(x.is_auto_renew == 1) & (x.plan_days_adj == 30)]), set(x.user_id)
print("\n## 전월 30일 자동갱신자의 재결제율(%)")
print({str(b): round(100 * len(s[a][0] & s[b][1]) / len(s[a][0]), 1) for a, b in zip(ms, ms[1:])})
prev = t.shift(1); r = t[t.is_return]; q = prev.loc[r.index]
gap = (r.transaction_date - q.expire_adj).dt.days
e = pd.DataFrame({"만료월": q.expire_adj.dt.to_period("M"), "복귀월": r.m, "수단": q.payment_method_id, "같은수단": q.payment_method_id == r.payment_method_id,
                  "자동": q.is_auto_renew, "gap": gap})
print("\n## 복귀월별 재가입 수(천)"); print((e.groupby("복귀월").size() / 1000).round(1).to_dict())
print("\n## 재가입이 많은 (만료월, 복귀월, 결제수단)"); print(e.groupby(["만료월", "복귀월", "수단", "자동", "같은수단"]).size().nlargest(15).to_string())
c = t[t.is_churn == 1]
print("\n## 만료월별 이탈 수(천)"); print((c.groupby(c.expire_adj.dt.to_period("M")).size() / 1000).round(1).to_dict())
