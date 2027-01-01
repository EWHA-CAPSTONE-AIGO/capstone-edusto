"""네이버 데이터랩 검색어트렌드에서 월별 계절 모양을 계산해 가상 기업의 월별 신규 값과 비교합니다.

엑셀은 데이터랩에서 직접 받아 data/raw/naver/ 에 둡니다. git에 올리지 않습니다.
월별 지수 = 그달 검색량 ÷ 그해 월평균, 2023~2026년 4개 해의 평균. 1이면 평소와 같습니다.
검색량은 관심의 크기일 뿐 가입자 수가 아니므로, 모양만 비교합니다.

실행: uv run -q --no-project --with openpyxl python scripts/analyze_search_trend.py
"""
from __future__ import annotations

import warnings
from pathlib import Path
from statistics import correlation, mean

import openpyxl

SRC = Path(__file__).resolve().parent.parent / "data" / "raw" / "naver" / "datalab_2023-01_2026-12.xlsx"
MONTHS = [f"{y}-{m:02d}-01" for y in range(2023, 2027) for m in range(1, 13)]
TOPICS = ("초등인강", "수능인강")
# docs/mock_companies.md 3절, 1월부터
SETTINGS = {
    "초등인강": {"A 신규": [1.2, 1.1, 1.2, 1.0, 0.9, 0.9, 0.9, 0.9, 0.9, 0.9, 1.0, 1.1]},
    "수능인강": {
        "B 월 구독 신규": [1.2, 1.1, 1.4, 0.9, 0.8, 1.0, 1.3, 1.0, 0.9, 0.6, 0.7, 1.1],
        "B 패스 판매": [25, 10, 8, 2, 2, 2, 5, 2, 1, 1, 12, 30],
    },
}


def load() -> dict[str, list[float]]:
    """주제어별 48개월 값을 읽습니다. 달이 빠졌거나 주제어가 다르면 멈춥니다."""
    if not SRC.exists():
        raise SystemExit(f"[중단] {SRC} 이 없습니다.")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)  # 기본 서식이 없다는 안내
        rows = list(openpyxl.load_workbook(SRC).worksheets[0].iter_rows(values_only=True))
    head = next((i for i, r in enumerate(rows) if r[0] == "날짜"), None)
    if head is None:
        raise SystemExit("[중단] '날짜' 행을 찾지 못했습니다.")
    out = {}
    for topic in TOPICS:
        if topic not in rows[head]:
            raise SystemExit(f"[중단] 주제어 '{topic}'이 없습니다.")
        col = rows[head].index(topic)
        body = rows[head + 1:]
        if [r[col - 1] for r in body] != MONTHS:
            raise SystemExit(f"[중단] '{topic}'의 기간이 2023-01~2026-12 월간이 아닙니다.")
        out[topic] = [float(r[col]) for r in body]
    return out


def seasonal(values: list[float]) -> list[list[float]]:
    """해마다 그해 평균으로 나눈 지수. 해마다 달라지는 전체 검색량의 영향을 없앱니다."""
    years = [values[i:i + 12] for i in range(0, len(values), 12)]
    return [[v / mean(y) for v in y] for y in years]


def main() -> None:
    line = lambda xs: " ".join(f"{x:5.2f}" for x in xs)
    for topic, values in load().items():
        by_year = seasonal(values)
        index = [mean(y[m] for y in by_year) for m in range(12)]
        print(f"[{topic}] 1월~12월")
        print("  평균     ", line(index))
        print("  가장 낮은 해", line(min(y[m] for y in by_year) for m in range(12)))
        print("  가장 높은 해", line(max(y[m] for y in by_year) for m in range(12)))
        print("  1과 평균의 중간", line((1 + x) / 2 for x in index))
        for name, setting in SETTINGS[topic].items():
            print(f"  설정 '{name}'과 상관계수 {correlation(index, setting):.2f}")


if __name__ == "__main__":
    main()
