"""TrustMRR 회사 화면 캡처에서 월별 매출과 이탈률을 읽습니다.

캡처와 축 위치는 data/raw/trustmrr/img/ 에만 두고 git에 올리지 않습니다.
마지막 달(2026-12)은 집계가 끝나지 않은 값입니다.

실행: uv run -q --no-project --with pillow --with numpy python scripts/read_trustmrr_chart.py
"""
import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image

RAW = Path(__file__).resolve().parent.parent / "data" / "raw" / "trustmrr"
COLOR = {"revenue": (84, 104, 240), "churn": (232, 158, 53)}
LAST = "2026-12"


def months(start: str) -> list[str]:
    y, m = map(int, start.split("-"))
    out = []
    while (s := f"{y}-{m:02d}") <= LAST:
        out.append(s)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def read(name: str, ax: dict) -> list[dict]:
    company, metric = name.rsplit("_", 1)
    img = np.asarray(Image.open(RAW / "img" / f"{name}.png").convert("RGB")).astype(int)
    line = np.abs(img - np.array(COLOR[metric])).sum(axis=2) < 60
    zero, top = ax["y"]
    names = months(ax["start"])
    out = []
    for month, x in zip(names, np.linspace(*ax["x"], len(names)), strict=True):
        col = round(x)
        ys = np.where(line[top - 5 : zero + 5, col - 1 : col + 2])[0] + top - 5
        value = ax.get("fix", {}).get(month)
        if value is None:
            if not len(ys):
                raise SystemExit(f"[중단] {name} {month}: 선을 찾지 못했습니다. axes.json의 fix에 값을 넣으세요.")
            value = (zero - float(np.median(ys))) / (zero - top) * ax["top"]
        out.append({"company": company, "metric": metric, "month": month, "value": round(value, 2)})
    return out


def main() -> None:
    axes = json.loads((RAW / "img" / "axes.json").read_text(encoding="utf-8"))
    rows = [r for name, ax in axes.items() if isinstance(ax, dict) for r in read(name, ax)]
    with (RAW / "monthly.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["company", "metric", "month", "value"])
        w.writeheader()
        w.writerows(rows)
    with (RAW / "education_startups.csv").open(encoding="utf-8-sig") as f:
        total = {r["slug"]: float(r["revenue_total_usd"]) for r in csv.DictReader(f)}
    for c in dict.fromkeys(r["company"] for r in rows):
        rev = sum(r["value"] for r in rows if r["company"] == c and r["metric"] == "revenue") * 1000
        ch = [r["value"] for r in rows if r["company"] == c and r["metric"] == "churn"]
        print(f"{c}: 매출 합계 차이 {(rev / total[c] - 1) * 100:+.1f}%, 이탈률 {len(ch)}개월 "
              f"평균 {np.mean(ch):.1f}% ({min(ch):.1f}~{max(ch):.1f}), 변동계수 {np.std(ch) / np.mean(ch):.2f}")


if __name__ == "__main__":
    main()
