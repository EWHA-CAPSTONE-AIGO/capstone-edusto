"""정제 결과 검증. 사용: python 03_verify.py <raw_dir> <out_dir>  (하나라도 틀리면 종료 코드 1)"""
import importlib.util
import pathlib
import sys
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.csv as pc

spec = importlib.util.spec_from_file_location("c", pathlib.Path(__file__).with_name("02_clean.py"))
c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)
RAW, OUT = sys.argv[1:3]
bad = 0


def check(name, ok, info=""):
    global bad
    bad += not ok
    print(("통과" if ok else "실패"), name, info)


# 1) Kaggle 설명 페이지의 예시 (연도 오타는 바로잡음)
def toy(rows):
    d = pd.DataFrame(rows, columns=["transaction_date", "membership_expire_date", "is_cancel"])
    d = d.assign(msno="u", payment_method_id=1, payment_plan_days=30, plan_list_price=149,
                 actual_amount_paid=149, is_auto_renew=1, source_file="x", source_row=range(len(d)))
    return c.clean(d)[0].is_churn.tolist()
A = toy([(20170101, 20170228, 0), (20170225, 20170315, 0), (20170430, 20170520, 0)])
B = toy([(20170101, 20170228, 0), (20170225, 20170403, 0), (20170315, 20170316, 1), (20170401, 20170630, 0)])
check("공식 예시 1: 46일 뒤 재결제 = 이탈", A[1] == 1 and A[0] == 0, A)
check("공식 예시 2: 취소 후 16일 뒤 재결제 = 이탈 아님", B[:3] == [0, 0, 0], B)

G = pd.DataFrame({"transaction_date": [20160120, 20160720], "membership_expire_date": [20160220, 20160820], "is_cancel": 0,
                  "msno": "u", "payment_method_id": 39, "payment_plan_days": 30, "plan_list_price": 149,
                  "actual_amount_paid": 149, "is_auto_renew": 1, "source_file": "x", "source_row": [0, 1]})
check("기록 누락 연결: 수단 39는 이탈 아님, 41은 이탈", c.clean(G)[0].is_churn[0] == 0
      and c.clean(G.assign(payment_method_id=41))[0].is_churn[0] == 1)

# 2) 원본과 대사
t = pd.read_parquet(f"{OUT}/transactions_clean.parquet")
u = pd.read_parquet(f"{OUT}/users.parquet")
raws = []
for f in ("transactions.csv", "transactions_v2.csv"):
    d = pc.read_csv(f"{RAW}/{f}", convert_options=pc.ConvertOptions(column_types={"msno": pa.string()})).to_pandas()
    d["source_file"], d["source_row"] = f, np.arange(2, len(d) + 2)
    raws.append(d)
r = pd.concat(raws, ignore_index=True)
k = [x for x in r.columns if not x.startswith("source")]
rd = r.drop_duplicates(k)
check("행 수 = 원본 − 완전 중복", len(t) == len(rd), f"{len(t):,}")
check("사용자 수 일치", len(u) == r.msno.nunique(), f"{len(u):,}")
m1 = rd[rd.is_cancel == 0].groupby(rd.transaction_date // 100).actual_amount_paid.sum()
m2 = t.groupby(t.transaction_date.dt.year * 100 + t.transaction_date.dt.month).revenue.sum()
check("월별 매출 27개월 일치", len(m1) == 27 and (m1.to_numpy() == m2.to_numpy()).all(), f"합계 {m2.sum():,} TWD")
s = t.sample(20000, random_state=1).merge(u[["user_id", "msno"]], on="user_id")
j = s.assign(source_file=s.source_file.astype(str)).merge(r, on=["source_file", "source_row"], suffixes=("", "_raw"))
check("표본 2만 행 원본 행 추적", len(j) == 20000 and (j.msno == j.msno_raw).all()
      and (j.actual_amount_paid == j.actual_amount_paid_raw).all()
      and (j.transaction_date.dt.strftime("%Y%m%d").astype(int) == j.transaction_date_raw).all())

# 3) 이탈: 사용자 3,000명을 한 건씩 다시 계산
ids = u.user_id.sample(3000, random_state=2)
diff = n = 0
for _, g in t[t.user_id.isin(ids)].groupby("user_id", sort=False):
    ev = list(zip(g.transaction_date, g.active_until, g.is_cancel, g.is_churn))
    for i, (_, exp, _, got) in enumerate(ev):
        lim = exp + pd.Timedelta(days=30)
        if i + 1 < len(ev):
            want = 1 if ev[i + 1][2] == 0 and ev[i + 1][0] > lim else 0
        else:
            want = 1 if lim <= pd.Timestamp("2017-03-31") else None
        n += 1
        diff += (None if pd.isna(got) else int(got)) != want
check("이탈 재계산 일치", diff == 0, f"{n:,}행 중 불일치 {diff}")
nx = t.shift(-1)
late = (t.user_id == nx.user_id) & (nx.is_cancel == 1) & (nx.transaction_date > t.active_until + pd.Timedelta(days=30))
print("참고 만료 30일 뒤에 취소 행만 이어지는 경우:", int(late.sum()))

# 4) 코호트 표: 사용자 집합으로 유지율 직접 계산
for col, name in (("first_payment_date", "all"), ("first_paid_date", "paid"), ("first_paid_date", "paid_nogap")):
    tab = pd.read_csv(f"{OUT}/cohort_monthly_{name}.csv")
    worst = 0
    for co, mo in (("2015-06", "2016-06"), ("2015-10", "2016-10"), ("2016-02", "2017-02"), ("2016-09", "2017-03")):
        pool = u[~u.gap_method_user] if name == "paid_nogap" else u
        who = pool[pool[col].dt.strftime("%Y-%m") == co]
        x = t[t.user_id.isin(who.user_id)]
        x = x[x.transaction_date <= pd.Period(mo).end_time]
        x = x[x.transaction_date >= x.user_id.map(who.set_index("user_id")[col])]
        lastx = x.drop_duplicates("user_id", keep="last")
        want = int((lastx.active_until >= pd.Period(mo).start_time).sum())
        row = tab[(tab.cohort_month == co) & (tab.month == mo)].iloc[0]
        worst = max(worst, abs(want - row.active_users), abs(len(who) - row.cohort_size))
    check(f"코호트 표({name}) 이용 중 사용자 일치", worst == 0, f"최대 차이 {worst}")
    check(f"코호트 표({name}) 매출 합 = 거래 매출 합", tab.revenue_cash_twd.sum() == (
        t.revenue.sum() if name != "paid_nogap" else t.revenue[~t.user_id.isin(u.user_id[u.gap_method_user])].sum()))
    check(f"코호트 표({name}) 배분 매출 ≤ 결제 매출", tab.revenue_accrual_twd.sum() <= tab.revenue_cash_twd.sum(),
          f"{tab.revenue_accrual_twd.sum() / tab.revenue_cash_twd.sum():.1%}")
    a = tab[(tab.age_months == 12)].set_index("cohort_month").retention.mul(100).round(1)
    print(f"참고 12개월 유지율({name}):", a.to_dict())

# 5) 참고 수치
cx = t.is_cancel == 1
pv = t.actual_amount_paid.shift().where(t.user_id == t.user_id.shift())
amt = cx & (t.actual_amount_paid > 0)
print(f"참고 금액이 있는 취소 행 중 직전 거래와 금액이 같은 비율: {100 * (t.actual_amount_paid == pv)[amt].mean():.1f}%, "
      f"첫 거래인 비율: {100 * pv.isna()[amt].mean():.1f}%, 매출에 넣을 때 증가분: "
      f"{100 * t.actual_amount_paid[amt].sum() / t.revenue.sum():.1f}%")
f = pd.read_csv(f"{OUT}/f1_template_sample.csv", low_memory=False)
check("F1 템플릿 17열 + 통화", f.shape[1] == 18 and f.user_id.nunique() == 1000, f"{len(f):,}행")
sys.exit(bool(bad))
