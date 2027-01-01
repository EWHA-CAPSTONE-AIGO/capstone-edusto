"""혁신의숲 화면 캡처에서 월별 값을 읽습니다. (36개월 그래프 전용)

캡처는 data/raw/innoforest/ 에 `<회사>_거래액.png`(합계·월간), `<회사>_방문자.png`(월간)로 둡니다.
세로축 맨 위 숫자를 직접 넣어 줍니다. 결과는 monthly.csv 에 회사별로 갱신됩니다.

  uv run --with pillow --with numpy python scripts/read_innoforest_chart.py 오누이 \
      --transactions-max 8000 --visitors-max 250000 --last 2026-11
"""
import argparse
import csv
from pathlib import Path

import numpy as np
from PIL import Image

DIR = Path(__file__).resolve().parent.parent / "data" / "raw" / "innoforest"
FIELDS = ["company", "month", "transactions", "index", "visitors"]
GREEN, BLUE = (100, 215, 170), (123, 140, 243)
MONTHS = 36


def load(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB")).astype(int)


def near(a: np.ndarray, color: tuple, tol: int) -> np.ndarray:
    return abs(a - np.array(color)).max(2) <= tol


def runs(mask: np.ndarray) -> list[tuple[int, int]]:
    edge = np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0]))
    return [(int(s), int(e) - 1) for s, e in zip(edge[::2], edge[1::2])]


def grid_top(a: np.ndarray) -> int:
    """옅은 회색 세로 눈금선이 시작하는 곳. 세로축 맨 위 값의 위치다."""
    gray = (a.max(2) - a.min(2) <= 6) & (a.max(2) >= 215) & (a.max(2) <= 246)
    for x in range(a.shape[1] // 20, a.shape[1] - a.shape[1] // 20):
        for s, e in runs(gray[:, x]):
            if e - s > 25 and 150 < s < 400:
                return s
    raise ValueError("눈금선을 찾지 못했습니다")


def marker(a: np.ndarray, line: np.ndarray, x: int, top: int, bottom: int) -> float:
    """색 고리 안이 흰 점의 세로 중심."""
    white = (a >= 240).all(2)
    best, ys = -1.0, []
    for y in range(max(top - 5, 12), bottom - 5):
        ring = np.mean([line[y - 10:y - 5, x - 1:x + 2].any(), line[y + 6:y + 11, x - 1:x + 2].any(),
                        line[y - 1:y + 2, x - 10:x - 5].any(), line[y - 1:y + 2, x + 6:x + 11].any()])
        score = white[y - 4:y + 5, x - 3:x + 4].mean() + ring
        if score > best + 1e-9:
            best, ys = score, [y]
        elif abs(score - best) < 1e-9:
            ys.append(y)
    return float(np.mean(ys)) if best >= 1.7 else float("nan")


def months(last: str) -> list[str]:
    y, m = map(int, last.split("-"))
    n = y * 12 + m - 1
    return [f"{k // 12}-{k % 12 + 1:02d}" for k in range(n - MONTHS + 1, n + 1)]


def read_transactions(path: Path, top_value: float) -> tuple[list[int], list[float]]:
    a = load(path)
    bar, line = near(a, GREEN, 14), near(a, BLUE, 30)
    # 막대 바닥: 첫 막대의 가장 긴 초록 구간의 끝
    bars = [r for r in runs(bar[a.shape[0] // 2:a.shape[0] - 150].mean(0) > 0.6) if 35 < r[1] - r[0] < 70]
    if len(bars) != MONTHS:
        raise ValueError(f"막대가 {len(bars)}개입니다 (36개여야 함)")
    bottom = max(runs(bar[:, bars[0][0] + 5]), key=lambda r: r[1] - r[0])[1] + 1
    top = grid_top(a)
    count, index = [], []
    for s, e in bars:
        tops = []
        for x in (s + 4, s + 7, e - 7, e - 4):
            ys = np.flatnonzero(bar[top:bottom, x])
            tops.append(ys[0] + top)
        count.append(round((bottom - float(np.median(tops))) / (bottom - top) * top_value))
        index.append(round((bottom - marker(a, line, (s + e + 1) // 2, top, bottom)) / (bottom - top) * 110, 1))
    return count, index


def read_visitors(path: Path, top_value: float) -> list[int]:
    a = load(path)
    line = near(a, GREEN, 14)
    fill = near(a, (145, 228, 196), 10) | line
    top = grid_top(a)
    # 아래쪽 끝: 색칠 영역의 바닥, 좌우: 색칠 영역의 범위
    area = next(r for r in runs(fill[top:].sum(0) > 40) if r[1] - r[0] > a.shape[1] // 2)
    bottom = max(runs(fill[:, area[0] + 14]), key=lambda r: r[1])[1] + 1
    white = (a >= 240).all(2)

    def height(x: int) -> float:
        return marker(a, line, x, top, bottom)

    def whiteness(x: int) -> float:
        y = height(x)
        return -1.0 if np.isnan(y) else float(white[int(y) - 4:int(y) + 5, x - 3:x + 4].mean())

    # 양 끝 점은 색칠 영역 끝에서 고리 반지름만큼 안쪽에 있다
    first = max(range(area[0], area[0] + 16), key=whiteness)
    end = max(range(area[1] - 16, area[1] + 1), key=whiteness)
    xs = [round(first + i * (end - first) / (MONTHS - 1)) for i in range(MONTHS)]
    return [round((bottom - height(x)) / (bottom - top) * top_value) for x in xs]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("company")
    p.add_argument("--transactions-max", type=float, required=True)
    p.add_argument("--visitors-max", type=float)
    p.add_argument("--last", required=True, help="마지막 달 (예: 2026-11)")
    a = p.parse_args()
    count, index = read_transactions(DIR / f"{a.company}_거래액.png", a.transactions_max)
    visit = read_visitors(DIR / f"{a.company}_방문자.png", a.visitors_max) if a.visitors_max else [""] * MONTHS
    out = DIR / "monthly.csv"
    old = [r for r in csv.DictReader(out.open(encoding="utf-8"))] if out.exists() else []
    rows = [r for r in old if r["company"] != a.company]
    rows += [dict(zip(FIELDS, (a.company, *v))) for v in zip(months(a.last), count, index, visit)]
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    for r in rows[-MONTHS:]:
        print(r["month"], r["transactions"], r["index"], r["visitors"])


if __name__ == "__main__":
    main()
