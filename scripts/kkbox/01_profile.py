"""KKBox 원본 점검: 행 수·결측·중복·이상치·v1/v2 겹침·가입일 매칭·12개월 유지율 재현.
원본은 읽기만 하고 수정하지 않는다. 사용: python 01_profile.py <raw_dir> [--v2-only]"""
import sys
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.csv as pc

RAW = sys.argv[1]
V2_ONLY = "--v2-only" in sys.argv
DATES = ["transaction_date", "membership_expire_date"]
INTS = ["payment_method_id", "payment_plan_days", "plan_list_price", "actual_amount_paid",
        "is_auto_renew", "is_cancel"] + DATES


def load(name):
    types = {c: pa.int32() for c in INTS} | {"msno": pa.string()}
    return pc.read_csv(f"{RAW}/{name}", convert_options=pc.ConvertOptions(column_types=types)).to_pandas()


def show(title, obj):
    print(f"\n## {title}")
    print(obj.to_string() if hasattr(obj, "to_string") else obj)


frames = []
for src, f in ([] if V2_ONLY else [(1, "transactions.csv")]) + [(2, "transactions_v2.csv")]:
    d = load(f)
    d["src"] = np.int8(src)
    print(f"{f}: {len(d):,}행, 사용자 {d.msno.nunique():,}명, "
          f"{d.transaction_date.min()}~{d.transaction_date.max()}, 결측 {int(d.isna().sum().sum())}")
    frames.append(d)
t = pd.concat(frames, ignore_index=True)
del frames
codes, users = pd.factorize(t.msno)
t["uid"] = codes.astype("int32")
t = t.drop(columns="msno")
print(f"합계 {len(t):,}행, 합친 사용자 {len(users):,}명")

# 중복·겹침
key = [c for c in t.columns if c != "src"]
for s in t.src.unique():
    print(f"파일 {s} 내부 완전 중복: {int(t[t.src == s].duplicated(key).sum()):,}행")
dup = t.duplicated(key)
print(f"합친 뒤 완전 중복: {int(dup.sum()):,}행")
if not V2_ONLY:
    a = set(np.unique(t.uid[t.src == 1]))
    b = np.unique(t.uid[t.src == 2])
    print(f"v2 사용자 중 v1에도 있는 수: {sum(u in a for u in b):,} / {len(b):,}")
show("파일별 거래 월 행 수", t.groupby([t.transaction_date // 100, "src"]).size().unstack(fill_value=0))
t = t[~dup].copy()
print(f"같은 사용자·같은 날 2건 이상인 행: {int(t.duplicated(['uid', 'transaction_date'], keep=False).sum()):,}")

# 날짜·금액 이상치
td = pd.to_datetime(t.transaction_date, format="%Y%m%d", errors="coerce")
ed = pd.to_datetime(t.membership_expire_date, format="%Y%m%d", errors="coerce")
gap = (ed - td).dt.days
pay = t.is_cancel == 0
checks = {
    "거래일 해석 불가": td.isna(), "만료일 해석 불가": ed.isna(),
    "만료일 2015년 이전": ed < "2015-01-01",
    "만료일 < 거래일 (결제)": (gap < 0) & pay, "만료일 < 거래일 (취소)": (gap < 0) & ~pay,
    "만료일이 거래일+450일 초과": gap > 450,
    "이용일수 0": t.payment_plan_days == 0, "이용일수 > 31": t.payment_plan_days > 31,
    "정가 0 & 실결제 > 0": (t.plan_list_price == 0) & (t.actual_amount_paid > 0),
    "실결제 0 (결제 행)": (t.actual_amount_paid == 0) & pay,
    "실결제 < 정가, 0 초과": (t.actual_amount_paid < t.plan_list_price) & (t.actual_amount_paid > 0),
    "실결제 > 정가 > 0": (t.actual_amount_paid > t.plan_list_price) & (t.plan_list_price > 0),
    "음수 금액": (t.actual_amount_paid < 0) | (t.plan_list_price < 0),
    "취소 행": ~pay, "취소 행 & 실결제 > 0": ~pay & (t.actual_amount_paid > 0),
    "자동갱신": t.is_auto_renew == 1,
}
show("점검 항목", pd.DataFrame({"행": {k: int(v.sum()) for k, v in checks.items()},
                             "%": {k: round(100 * v.mean(), 3) for k, v in checks.items()}}))
show("이용일수 상위", t.payment_plan_days.value_counts().head(15))
show("실결제액 상위", t.actual_amount_paid.value_counts().head(12))

# 월별 결제액
m = t[pay].groupby(t.transaction_date // 100).agg(
    결제행=("uid", "size"), 사용자=("uid", "nunique"), 매출_NTD=("actual_amount_paid", "sum"))
show("월별 결제 (취소 제외)", m)

# 가입일 매칭
mem = pc.read_csv(f"{RAW}/members_v3.csv", convert_options=pc.ConvertOptions(
    include_columns=["msno", "registration_init_time"],
    column_types={"msno": pa.string(), "registration_init_time": pa.int32()})).to_pandas()
print(f"\n회원 {len(mem):,}행, 고유 {mem.msno.nunique():,}, 가입일 {mem.registration_init_time.min()}~{mem.registration_init_time.max()}")
reg = mem.drop_duplicates("msno").set_index("msno").registration_init_time.reindex(users).to_numpy()
t["td"], t["ed"] = td, ed
pt = t[pay]
first = pt.groupby("uid").td.min()
r = pd.to_datetime(pd.Series(reg[first.index], index=first.index).astype("Int64").astype("string"),
                   format="%Y%m%d", errors="coerce")
fm = first.dt.to_period("M")
print(f"결제 사용자 {len(first):,}명, 가입일 없음 {int(r.isna().sum()):,}명 ({100 * r.isna().mean():.1f}%)")
show("첫 거래 월별: 2015년 이전 가입자 / 같은 달 가입자 비율(%)", pd.DataFrame({
    "사용자": fm.value_counts().sort_index(),
    "2015년전가입%": (100 * (r < "2015-01-01")[r.notna()].groupby(fm[r.notna()]).mean()).round(1),
    "같은달가입%": (100 * (r.dt.to_period("M") == fm)[r.notna()].groupby(fm[r.notna()]).mean()).round(1)}))

# 12개월 유지율 재현 (첫 결제 월 코호트)
if not V2_ONLY:
    limit = 201702  # 보고서 기간에 맞춤
    p = pt[pt.transaction_date // 100 <= limit][["uid", "td", "ed"]].copy()
    tm = p.td.dt.year * 12 + p.td.dt.month
    em = p.ed.dt.year * 12 + p.ed.dt.month
    c = tm.groupby(p.uid).transform("min")
    end = 2017 * 12 + 2
    size = c.groupby(p.uid).first().value_counts().sort_index()
    pay12 = p.uid[tm == c + 12].drop_duplicates()
    act12 = p.uid[(tm <= c + 12) & (em >= c + 12)].drop_duplicates()
    cu = c.groupby(p.uid).first()
    out = pd.DataFrame({"사용자": size,
                        "12개월째 결제%": 100 * cu[pay12].value_counts() / size,
                        "12개월째 이용중%": 100 * cu[act12].value_counts() / size})
    out = out[out.index <= end - 12].round(1)
    out.index = [f"{(i - 1) // 12}-{(i - 1) % 12 + 1:02d}" for i in out.index]
    show("첫 결제 월 코호트 12개월 유지율", out)
