"""한국아동·청소년패널조사 2018(초4·중1 코호트)에서 학년이 바뀔 때 학습 서비스를 그만둔 비율을 계산합니다.

원자료는 NYPI 데이터 아카이브에서 이용 동의 후 받아 data/raw/nypi/ 에 둡니다. git에 올리지 않습니다.
이용률 = 하는 학생 ÷ 전체, 중단율 = 그해 하던 학생 중 다음 해에 전혀 안 하는 학생의 비율(가중치 없음).
중1 코호트 4차(고1) 학생 파일은 배포본이 암호화되어 읽을 수 없어, 4차가 든 전환은 뺍니다.
졸업 뒤 보호자 응답은 "지난 1년간"이라 고3 시기가 섞이므로 고3→졸업 전환에서는 쓰지 않습니다.

실행: uv run -q --no-project --with polars python scripts/analyze_kcyps.py
"""
from __future__ import annotations

import io
import zipfile
from pathlib import Path

import polars as pl

RAW = Path(__file__).resolve().parent.parent / "data" / "raw" / "nypi"
COHORTS = {  # 코호트: (zip, 폴더, 2018년부터의 학년, 읽을 수 있는 차수)
    "e4": ("KCYPS2018e4[CSV].zip", "KCYPS2018e4[CSV]", ["초4", "초5", "초6", "중1", "중2", "중3", "고1", "고2"], range(1, 9)),
    "m1": ("KCYPS2018m1[CSV]_ENG(w1-w7)_ENG.zip", "KCYPS2018m1[CSV]_ENG", ["중1", "중2", "중3", "고1", "고2", "고3", "졸업"], [1, 2, 3, 5, 6, 7]),
}
AFTER = {"졸업(전체)": [1, 2, 3, 4, 5], "졸업(대학 재학)": [1, 2, 3], "졸업(취업)": [4], "졸업(학교·일 없음, 재수 포함)": [5]}  # YALL1C04
NAMES = {"online": "인터넷·TV 강의", "academy": "학원·과외", "private": "사교육(보호자 응답)"}


def load(z: zipfile.ZipFile, c: str, who: str, w: int) -> pl.DataFrame:
    d = pl.read_csv(io.BytesIO(z.read(f"{COHORTS[c][1]}/KCYPS2018{c}{who}w{w}.csv")), infer_schema_length=0,
                    encoding="utf8-lossy")  # 한글 응답은 깨질 수 있으나 숫자 열만 씁니다
    return d.rename({d.columns[0]: "ID"})


def num(col: str) -> pl.Expr:
    v = pl.col(col).str.strip_chars().cast(pl.Float64, strict=False)
    return pl.when(v < 9999).then(v)  # 9999는 무응답


def used(a: str, b: str) -> pl.Expr:
    """평일이나 주말 중 하루라도 하면 이용. 1번 보기가 '전혀 안 함'입니다."""
    return pl.when(num(a).is_not_null() & num(b).is_not_null()).then((num(a) > 1) | (num(b) > 1))


def wave(z: zipfile.ZipFile, c: str, w: int) -> pl.DataFrame:
    y = load(z, c, "Y", w)
    p = load(z, c, "P", w).select("ID", "PID", private=num(f"PEDU1A00w{w}") == 1)
    after = c == "m1" and w == 7
    # 졸업 뒤 소속. 아직 고등학교에 다니는 학생(고교 유형이 있음)은 뺍니다
    status = pl.when(num("SCLTYPw7").is_null()).then(num("YALL1C04w7")).cast(pl.Int64) if after else pl.lit(None, pl.Int64)
    y = y.select("ID", "PID", status=status, sex=num(f"YGENDERw{w}"), online=used(f"YTIM1F01w{w}", f"YTIM1F02w{w}"), academy=used(f"YTIM1E01w{w}", f"YTIM1E02w{w}"))
    if y["ID"].n_unique() != y.height:
        raise SystemExit(f"[중단] {w}차: 학생 번호가 겹칩니다.")
    p = p.filter(pl.col("PID").is_in(y["PID"].unique().to_list())).drop("PID")
    if p["ID"].n_unique() != p.height:
        raise SystemExit(f"[중단] {w}차: 보호자 자료의 학생 번호가 겹칩니다.")
    return y.drop("PID").join(p, on="ID", how="left")


def compare(a: pl.DataFrame, b: pl.DataFrame, info: dict[str, str], skip: tuple[str, ...] = ()) -> list[dict]:
    j = a.join(b, on="ID", suffix="_next")
    both = j.filter(pl.col("sex").is_not_null() & pl.col("sex_next").is_not_null())
    same = (both["sex"] == both["sex_next"]).mean()
    if same is None or same < 0.99:
        raise SystemExit(f"[중단] {info}: 성별 일치율이 {same}입니다. 학생 번호 연결을 확인하세요.")
    rows = []
    for m, label in NAMES.items():
        if m in skip:
            continue
        d = j.filter(pl.col(m).is_not_null() & pl.col(f"{m}_next").is_not_null())
        users = d.filter(pl.col(m))
        stop = 1 - users[f"{m}_next"].mean()
        half = 1.96 * (stop * (1 - stop) / users.height) ** 0.5
        rows.append({"metric": label, **info, "users": users.height, "use_rate": round(d[m].mean() * 100, 1),
                     "stop_rate": round(stop * 100, 1), "margin_95": round(half * 100, 1),
                     "start_rate": round(d.filter(~pl.col(m))[f"{m}_next"].mean() * 100, 1)})
    return rows


def main() -> None:
    rows = []
    for c, (name, _, grades, readable) in COHORTS.items():
        with zipfile.ZipFile(RAW / name) as z:
            waves = {w: wave(z, c, w) for w in readable}
        for w in readable:
            if w + 1 not in waves:
                continue
            info = {"cohort": c, "from": grades[w - 1], "to": grades[w], "years": f"{2017 + w}→{2018 + w}"}
            if info["to"] != "졸업":
                rows += compare(waves[w], waves[w + 1], info)
                continue
            for to, codes in AFTER.items():
                rows += compare(waves[w], waves[w + 1].filter(pl.col("status").is_in(codes)), info | {"to": to}, skip=("private",))
    out = pl.DataFrame(rows)
    out.write_csv(RAW / "stop_rate_by_grade.csv", include_bom=True)
    with pl.Config(tbl_rows=60, tbl_cols=12, tbl_width_chars=160, fmt_str_lengths=40):
        print(out.sort("metric", maintain_order=True))


if __name__ == "__main__":
    main()
