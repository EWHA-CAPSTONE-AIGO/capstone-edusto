"""혁신의숲 화면을 모은 PDF에서 월별·주별 거래, 방문자, 재구매율을 읽습니다.

data/raw/innoforest/ (git 제외) 에 아래를 둡니다.
  img/<회사>_<순번>.png   PDF에서 꺼낸 원본 이미지
  axes.json               회사별 이미지 순번, 세로축 최댓값, 화면 표의 값(검산용)
결과: transactions_monthly.csv, transactions_weekly.csv, repurchase_monthly.csv

  uv run --with pillow --with numpy python scripts/read_innoforest_pdf.py --last-month 2026-11 --last-week 2026-12-20
"""
import argparse
import csv
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
from PIL import Image

DIR = Path(__file__).resolve().parent.parent / "data" / "raw" / "innoforest"
GREEN, BLUE = (0, 217, 166), (119, 144, 250)
NAN = float("nan")


def runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """참인 구간의 [시작, 끝) 목록."""
    edge = np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0]))
    return [(int(s), int(e)) for s, e in zip(edge[::2], edge[1::2])]


def near(a: np.ndarray, color: tuple, tol: int) -> np.ndarray:
    return abs(a - np.array(color)).max(2) <= tol


class Chart:
    def __init__(self, path: Path, n: int, area: bool = False):
        self.a = np.asarray(Image.open(path).convert("RGB")).astype(int)
        self.n = n
        gray = (np.ptp(self.a, axis=2) <= 4) & (self.a.min(2) >= 225) & (self.a.max(2) <= 252)
        # 그래프 좌우 끝의 세로선은 위에서 아래까지 끊기지 않는다
        lines = [(x, s, e) for x in range(self.a.shape[1]) for s, e in runs(gray[150:950, x]) if 440 < e - s < 600]
        lines = [(x, s + 150, e + 150) for x, s, e in lines if 40 < x < self.a.shape[1] - 40]
        if not lines:
            raise ValueError(f"{path.name}: 그래프 테두리를 찾지 못했습니다")
        self.left, self.right = lines[0][0], lines[-1][0]
        # 안쪽 눈금선은 그래프에 가려 짧게 보이므로 바깥 두 줄만 쓴다
        outer = [r for r in lines if r[0] - self.left < 3 or self.right - r[0] < 3]
        self.top, self.bottom = float(min(r[1] for r in outer)), float(max(r[2] for r in outer))
        width = self.right - self.left
        # 막대 그래프는 칸의 가운데, 방문자(면) 그래프는 양 끝에서 1.84% 안쪽이 첫 점과 끝 점
        pad = width * 0.0184 if area else width / n / 2
        self.first, self.step = self.left + pad, (width - 2 * pad) / (n - 1)

    def x(self, i: int) -> int:
        return round(self.first + i * self.step)

    def ratio(self, y: float) -> float:
        return (self.bottom - y) / (self.bottom - self.top)

    def bars(self) -> list[float]:
        g, out = near(self.a, GREEN, 14), []
        half = min(int(self.step * 0.2), 11)
        for i in range(self.n):
            tops = []
            for x in range(self.x(i) - half, self.x(i) + half + 1):
                ys = np.flatnonzero(g[int(self.top) - 2:int(self.bottom), x])
                if len(ys):
                    tops.append(ys[0] + int(self.top) - 2)
            # 꺾은선이 막대 끝을 가릴 수 있어 가장 높은 곳을 쓴다
            out.append(self.ratio(min(tops)) if len(tops) > half else NAN)
        return out

    def dots(self, color: tuple) -> list[float]:
        """색 고리 안이 흰 점의 중심."""
        white, ring = self.a.min(2) >= 235, near(self.a, color, 60)
        out = []
        for i in range(self.n):
            best = (0.0, NAN)
            for x in range(self.x(i) - 2, self.x(i) + 3):
                for s, e in runs(white[int(self.top) - 8:int(self.bottom) + 8, x]):
                    s, e = s + int(self.top) - 8, e + int(self.top) - 8
                    if not 4 <= e - s <= 12:
                        continue
                    y = (s + e - 1) / 2
                    c = round(y)
                    score = sum([ring[s - 4:s, x].any(), ring[e:e + 4, x].any(),
                                 ring[c - 1:c + 2, x - 9:x - 3].any(), ring[c - 1:c + 2, x + 4:x + 10].any()])
                    score += white[s:e, x - 2:x + 3].mean() + (e - s) / 100
                    if score > best[0]:
                        best = (score, y)
            out.append(self.ratio(best[1]) if best[0] >= 4.6 else NAN)
        return out


def months(last: str, n: int) -> list[str]:
    y, m = map(int, last.split("-"))
    k = y * 12 + m - 1
    return [f"{j // 12}-{j % 12 + 1:02d}" for j in range(k - n + 1, k + 1)]


def scale(values: list[float], top: float, digits: int = 0) -> list:
    return ["" if np.isnan(v) else (round(max(v, 0) * top, digits) if digits else round(max(v, 0) * top)) for v in values]


def rounding(want: float) -> float:
    """화면 표는 1억 이상은 0.1억, 1만 이상은 0.1만 단위로 반올림되어 있다."""
    return 5e6 if want >= 1e8 else 500 if want >= 1e4 else 0.5


def compare(name: str, got: list, want: list, top: float) -> None:
    """화면 표(최근 6칸)와 비교. 표의 반올림을 넘는 차이만 세로축 최댓값 대비 %로 센다."""
    diff = [max(abs(g - w) - rounding(w), 0) / top * 100 for g, w in zip(got[-len(want):], want) if g != "" and w is not None]
    lost = sum(g == "" and w is not None for g, w in zip(got[-len(want):], want))
    flag = "  <-- 확인" if lost or (diff and max(diff) > 0.5) else ""
    print(f"  {name}: 표와 최대 차이 {max(diff, default=0):.2f}% / 못 읽은 칸 {got.count('')}{flag}")


def write(name: str, fields: list[str], rows: list[tuple]) -> None:
    with (DIR / name).open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(fields)
        w.writerows(rows)
    print(f"저장: {name} {len(rows)}행")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--last-month", required=True)
    p.add_argument("--last-week", required=True, help="마지막 주의 시작일")
    a = p.parse_args()
    start = date.fromisoformat(a.last_week)
    weeks = [(start - timedelta(weeks=k)).isoformat() for k in range(11, -1, -1)]
    monthly, weekly, rates = [], [], []
    for c, v in json.loads((DIR / "axes.json").read_text(encoding="utf-8")).items():
        print(c)
        img, fix = v["images"], v.get("fix", {})

        def chart(k: int, n: int, area: bool = False, c: str = c) -> Chart:
            return Chart(DIR / "img" / f"{c}_{k:02d}.png", n, area)

        def patch(key: str, labels: list[str], values: list, fix: dict = fix) -> list:
            """말풍선에 가려 잘못 읽히는 칸은 axes.json의 fix 값으로 바꾼다. (null이면 비움)"""
            f = fix.get(key, {})
            return [("" if f[m] is None else f[m]) if m in f else x for m, x in zip(labels, values)]

        ms, m = months(a.last_month, 36), chart(img["month"], 36)
        tx = patch("transactions", ms, scale(m.bars(), v["tx_max"]))
        am = patch("amount", ms, scale(m.dots(BLUE), v["amount_max"]))
        vi = patch("visitors", ms, scale(chart(img["visitors"], 36, area=True).dots(GREEN), v["visitors_max"]))
        for name, got, top in (("transactions", tx, v["tx_max"]), ("amount", am, v["amount_max"]), ("visitors", vi, v["visitors_max"])):
            compare(f"월간 {name}", got, v["table"][name], top)
        # 표에 정확한 건수가 있으면(1만 미만) 그래프에서 읽은 값 대신 쓴다
        exact = v["table"]["transactions"]
        tx[-6:] = [w if w is not None and w < 10000 else g for g, w in zip(tx[-6:], exact)]
        monthly += [(c, v["type"], *r) for r in zip(ms, tx, am, vi)]

        w = chart(img["week"], 12)
        wt, wa = scale(w.bars(), v["week_tx_max"]), scale(w.dots(BLUE), v["week_amount_max"])
        compare("주간 transactions", wt, v["week_table"]["transactions"], v["week_tx_max"])
        compare("주간 amount", wa, v["week_table"]["amount"], v["week_amount_max"])
        weekly += [(c, v["type"], *r) for r in zip(weeks, wt, wa)]

        ms = months(a.last_month, 12)
        for window, k, top, latest in zip((1, 3, 6, 12), img["rate"], v["rate_max"], v["latest"]["rate"]):
            r = patch(f"rate{window}", ms, scale(chart(k, 12).bars(), top, 1))
            compare(f"재구매율 {window}개월", r, [latest], top)
            rates += [(c, v["type"], mo, window, x) for mo, x in zip(ms, r)]
    write("transactions_monthly.csv", ["company", "type", "month", "transactions", "amount_krw", "visitors"], monthly)
    write("transactions_weekly.csv", ["company", "type", "week_start", "transactions", "amount_krw"], weekly)
    write("repurchase_monthly.csv", ["company", "type", "month", "window_months", "repurchase_pct"], rates)


if __name__ == "__main__":
    main()
