"""TrustMRR 공식 API에서 교육 분야 스타트업의 매출·구독 수를 받습니다.

비상업적 용도로만 씁니다. 원본은 data/raw/trustmrr/ 에만 두고 git에 올리지 않습니다.
웹페이지는 긁지 않습니다(사이트 안내). 창업자 이름과 계정은 저장하지 않습니다.

실행: python3 scripts/collect_trustmrr.py          # 약 11분 (1분에 10번 제한). 끊기면 다시 실행해 이어 받기
      python3 scripts/collect_trustmrr.py --test   # 1쪽만 받아 키 확인
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from statistics import median, quantiles

from collect_public_data import RAW, load_env, need_key, write_csv

URL = "https://trustmrr.com/api/v1/startups"
OUT = RAW / "trustmrr"
WAIT = 6.5  # 1분에 10번 제한을 지키는 간격(초)
FIELDS = ("slug", "name", "description", "country", "foundedDate", "paymentProvider", "targetAudience", "customers",
          "activeSubscriptions", "growth30d", "growthMRR30d", "profitMarginLast30Days")


def fetch(key: str, page: int) -> dict:
    q = urllib.parse.urlencode({"category": "education", "limit": 10, "page": page, "sort": "revenue-desc"})
    req = urllib.request.Request(f"{URL}?{q}", headers={"Authorization": f"Bearer {key}", "User-Agent": "research-client"})
    for _ in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                reset = float(e.headers.get("X-RateLimit-Reset") or 0)
                reset = reset / 1000 if reset > 1e11 else reset
                time.sleep(min(max(reset - time.time(), 10), 65))
            elif e.code >= 500:
                time.sleep(10)
            else:
                raise SystemExit(f"[중단] HTTP {e.code}: 401이면 키, 403이면 사용 권한을 확인하세요.") from None
        except (urllib.error.URLError, TimeoutError):
            time.sleep(10)
    raise SystemExit(f"[중단] {page}쪽을 받지 못했습니다. 다시 실행하면 이어 받습니다.")


def flatten(d: dict) -> dict:
    """문서에는 금액이 센트라고 돼 있지만, 사이트 화면과 비교하면 달러입니다. (2026-12-31 회사 5곳 확인)"""
    rev = d.get("revenue") or {}
    row = {k: d.get(k) for k in FIELDS}
    for src, dst in (("last30Days", "revenue_30d_usd"), ("mrr", "mrr_usd"), ("total", "revenue_total_usd")):
        row[dst] = None if rev.get(src) is None else round(rev[src], 2)
    subs = row["activeSubscriptions"]
    row["mrr_per_subscription_usd"] = round(row["mrr_usd"] / subs, 2) if subs and row["mrr_usd"] else None
    return row


def summarize(rows: list[dict]) -> list[dict]:
    out = []
    for name, low, high in (("전체", 0, 1e12), ("월 1천~1만 달러", 1e3, 1e4), ("월 1만~10만 달러", 1e4, 1e5)):
        # 구독이 20건보다 적으면 비율이 크게 흔들려서 뺍니다.
        group = [r for r in rows if (r["activeSubscriptions"] or 0) >= 20 and low <= (r["mrr_usd"] or 0) < high]
        for col in ("activeSubscriptions", "mrr_per_subscription_usd", "growthMRR30d"):
            v = [r[col] for r in group if r[col] is not None]
            if len(v) >= 10:
                q = quantiles(v, n=4)
                out.append({"group": name, "metric": col, "n": len(v), "p25": round(q[0], 2),
                            "median": round(median(v), 2), "p75": round(q[2], 2)})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    load_env()
    key = need_key("TRUSTMRR_API_KEY")
    pages = OUT / "pages"
    pages.mkdir(parents=True, exist_ok=True)
    rows, page, total = {}, 1, 0
    while True:
        path = pages / f"{page:03d}.json"
        data = None
        if path.exists() and not a.test:  # --test는 키를 확인하려는 것이라 항상 새로 받습니다
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                print(f"  {path.name}이 깨져 있어 다시 받습니다")
        if data is None:
            res = fetch(key, page)
            data = {"rows": [flatten(d) for d in res["data"]], "meta": res["meta"]}
            if not a.test:  # 키 확인용 응답은 저장하지 않습니다. 받은 시점이 다른 쪽이 섞이면 회사가 빠질 수 있습니다
                tmp = path.with_suffix(".tmp")  # 쓰다가 끊겨도 반쪽 파일이 캐시로 남지 않게 합니다
                tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                tmp.replace(path)
            if not a.test and data["meta"]["hasMore"]:
                time.sleep(WAIT)
        total = data["meta"]["total"]
        rows.update({r["slug"]: r for r in data["rows"]})
        if a.test or not data["meta"]["hasMore"]:
            break
        page += 1
    print(f"  {len(rows)}곳 받음 / 전체 {total}곳")
    if not a.test:
        write_csv(OUT / "education_startups.csv", list(rows.values()))
        write_csv(OUT / "education_summary.csv", summarize(list(rows.values())))


if __name__ == "__main__":
    main()
