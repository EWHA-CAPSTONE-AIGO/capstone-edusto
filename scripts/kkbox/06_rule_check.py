"""정제 규칙 민감도: ① 먼 만료일 ② 이탈 기준 일수 ③ 만료 뒤 취소 ④ 2017-03 완전성.
사용: python 06_rule_check.py <interim_dir>"""
import importlib.util
import pathlib
import sys
import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location("c", pathlib.Path(__file__).with_name("02_clean.py"))
c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)
D = sys.argv[1]
END = c.END
pd.set_option("display.width", 200)

u = pd.read_parquet(f"{D}/users.parquet", columns=["user_id", "first_paid_date"])
t = pd.read_parquet(f"{D}/transactions_clean.parquet")
code = pd.Series(np.arange(len(u)), index=u.user_id)
t["uid"] = code[t.user_id].to_numpy()
t = t.drop(columns=["user_id"])
t["expire_adj"] = t.active_until  # 기록 누락을 연결한 만료일
fp = u.first_paid_date.to_numpy()[t.uid]
t = t[t.transaction_date.to_numpy() >= fp].reset_index(drop=True)  # 유료 사용자, 첫 유료 결제일부터
pay = t.is_cancel == 0
print(f"유료 사용자 거래 {len(t):,}행")


def ret(x):
    x = x.assign(active_until=x.expire_adj)
    tab = c.cohort_table(x, u, "first_paid_date")
    tab = tab[tab.cohort_reliable]
    r = {f"유지율{a}개월": round(100 * g.active_users.sum() / g.cohort_size.sum(), 2)
         for a in (1, 3, 6, 12) for g in [tab[tab.age_months == a]]}
    m = tab[tab.age_months == 12].retention
    return r | {"12개월 최저": round(100 * m.min(), 1), "12개월 최고": round(100 * m.max(), 1)}


def churn_n(x, grace):
    last = (x.uid != x.uid.shift(-1)).to_numpy()
    lim = x.expire_adj + pd.Timedelta(days=grace)
    p = (x.is_cancel == 0).to_numpy()
    npay = np.r_[p[1:], False]
    late = (x.transaction_date.shift(-1) > lim).to_numpy()
    back = ~last & npay & late
    end = last & (lim <= END).to_numpy()
    return {"이탈": int(back.sum() + end.sum()), "그중 재가입": int(back.sum()),
            "재가입 비율%": round(100 * back.sum() / (back.sum() + end.sum()), 1),
            "미확정": int((last & (lim > END).to_numpy()).sum())}


print("\n## 1. 만료일이 450일 넘게 뒤인 거래")
f = t.flag_far_expire
print(f"행 {int(f.sum()):,} / 사용자 {t.uid[f].nunique():,}")
cap = t.copy()
cap["expire_adj"] = t.expire_adj.where(~f, t.transaction_date + pd.to_timedelta(t.plan_days_adj, unit="D"))
print(pd.DataFrame({"그대로": ret(t) | churn_n(t, 30), "거래일+이용일수로 제한": ret(cap) | churn_n(cap, 30),
                    "행 제외": ret(t[~f]) | churn_n(t[~f], 30)}).to_string())
nx = (t.uid == t.uid.shift(-1))
g = (t.transaction_date.shift(-1) - t.transaction_date).dt.days
a = f & pay & (t.plan_days_adj == 30)
print(f"30일 요금제 & 먼 만료일 {int(a.sum()):,}행 중 45일 안에 다음 거래가 있음: {100 * (nx & (g <= 45))[a].mean():.1f}% "
      f"(정상 30일 요금제: {100 * (nx & (g <= 45))[pay & ~f & (t.plan_days_adj == 30)].mean():.1f}%)")

print("\n## 2. 이탈 기준 일수")
print(pd.DataFrame({f"{k}일": churn_n(t, k) for k in (7, 30, 60)}).to_string())

print("\n## 3. 만료 30일 뒤 취소만 이어지는 경우")
k = nx & ~pay.shift(-1, fill_value=True) & (t.transaction_date.shift(-1) > t.expire_adj + pd.Timedelta(days=30))
n = t.shift(-1)[k]
dd = (n.expire_adj - n.transaction_date).dt.days
print(f"{int(k.sum()):,}행. 취소 행의 만료일이 취소일 전후 1일: {100 * dd.between(-1, 1).mean():.1f}%, 그보다 이름: {100 * (dd < -1).mean():.1f}%, 늦음: {100 * (dd > 1).mean():.1f}%")
print("앞 거래 만료 → 취소까지 일수 분위:", (n.transaction_date - t.expire_adj[k]).dt.days.quantile([.1, .5, .9]).tolist())
print("앞 거래 종류:", t[k].groupby(["is_cancel", "is_auto_renew"]).size().to_dict(), "/ 앞 거래가 먼 만료일이 아닌 과거 만료:", int((~t.flag_far_expire[k]).sum()))
print("취소 뒤 30일 안 재결제:", int((k.shift(1, fill_value=False) & nx & pay.shift(-1, fill_value=False) & (g <= 30)).sum()))
print("앞 거래 → 취소 간격(일) 분위:", g[k].quantile([.1, .5, .9]).tolist())

print("\n## 4. 2017-03 완전성")
mon = t.transaction_date.dt.to_period("M")
rows = []
um = t[pay & (t.is_auto_renew == 1) & (t.plan_days_adj == 30)]
sets = {m: np.unique(x) for m, x in um.uid.groupby(mon[um.index])}
paid_sets = {m: np.unique(x) for m, x in t.uid[pay].groupby(mon[pay])}
ms = sorted(paid_sets)
for p0, p1 in zip(ms[-9:-1], ms[-8:]):
    x = t[mon == p1]
    rows.append({"월": str(p1), "결제 행": int((x.is_cancel == 0).sum()), "일평균": int((x.is_cancel == 0).sum() / p1.days_in_month),
                 "취소 행": int((x.is_cancel == 1).sum()), "신규 유료": int(x.is_first_paid.sum()),
                 "전월 30일 자동갱신자의 재결제%": round(100 * np.isin(sets[p0], paid_sets[p1]).mean(), 2)})
print(pd.DataFrame(rows).to_string(index=False))
d = t[pay & (mon == ms[-1])].groupby(t.transaction_date.dt.day).size()
print("2017-03 일별 결제 최소/중앙/최대:", d.min(), int(d.median()), d.max(), "/ 거래 없는 날:", 31 - len(d))
v2 = t[t.source_file == "transactions_v2.csv"]
early = v2[v2.transaction_date < "2017-03-01"]
v1u = np.unique(t.uid[t.source_file == "transactions.csv"])
print(f"v2의 2017-03 이전 {len(early):,}행 중 v1에 없는 사용자: {100 * (~np.isin(early.uid, v1u)).mean():.1f}%")
