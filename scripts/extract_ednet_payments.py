"""EdNet KT4에서 결제·환불·쿠폰 행만 뽑고 환불률과 재구매율을 계산합니다. 압축은 풀지 않고 나눠서 동시에 읽습니다.

원본: https://github.com/riiid/ednet (CC BY-NC 4.0, 비상업 연구용). data/raw/ednet/ 에 두고 git에 올리지 않습니다.
timestamp는 원본에서 일정한 값만큼 옮긴 시각이라 날짜로 쓰지 않고 간격만 봅니다.

실행: python3 scripts/extract_ednet_payments.py
"""
from __future__ import annotations

import csv
import io
import os
import zipfile
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "data" / "raw" / "ednet"
ZIP = RAW / "EdNet-KT4.zip"
CONTENTS = RAW / "EdNet-Contents.zip"
DAY = 86_400_000  # 밀리초
OUT = RAW / "payments_events.csv"
KEEP = {b"pay", b"refund", b"enroll_coupon"}
PARTS = max(2, min(6, (os.cpu_count() or 4) - 2))


def user_files(z: zipfile.ZipFile) -> list[zipfile.ZipInfo]:
    return [i for i in z.infolist() if i.filename.endswith(".csv") and not i.filename.startswith("__MACOSX")]


def work(part: int) -> tuple[list[list[str]], Counter, int]:
    """맡은 몫의 사용자 파일을 읽어 결제 관련 행만 돌려줍니다."""
    rows, actions, users = [], Counter(), 0
    with zipfile.ZipFile(ZIP) as z:
        for info in user_files(z)[part::PARTS]:
            data = z.read(info)
            users += 1
            lines = data.split(b"\n")
            if not lines[0].startswith(b"timestamp,action_type,item_id"):
                raise SystemExit(f"[중단] {info.filename}의 열 구성이 다릅니다: {lines[0][:80]!r}")
            user = Path(info.filename).stem
            for line in lines[1:]:
                f = line.rstrip(b"\r").split(b",")
                if len(f) < 3:
                    continue
                actions[f[1].decode()] += 1
                if f[1] in KEEP:
                    rows.append([user, f[0].decode(), f[1].decode(), f[2].decode()])
    return rows, actions, users


def summarize(rows: list[list[str]]) -> None:
    """환불은 같은 사용자가 같은 상품을 산 가장 가까운 결제와 잇습니다."""
    with zipfile.ZipFile(CONTENTS) as z:
        items = csv.DictReader(io.StringIO(z.read("contents/payments.csv").decode()))
        days = {r["payment_item_id"]: float(r["duaration"]) / DAY for r in items if r["type"] == "pass"}
    events = defaultdict(list)
    for user, ts, action, item in rows:
        if action in ("pay", "refund"):
            events[user].append((int(ts) / DAY, action, item))
    pays = sum(a == "pay" for e in events.values() for _, a, _ in e)
    end = max(t for e in events.values() for t, _, _ in e)
    lags, orphan, buyers, again, after, before = [], 0, 0, 0, 0, 0
    for e in events.values():
        kept = defaultdict(list)
        for t, action, item in sorted(e):
            if action == "pay":
                kept[item].append(t)
            elif kept[item]:
                lags.append(t - kept[item].pop())
            else:
                orphan += 1
        passes = sorted((t, days[i]) for i, ts in kept.items() if i in days for t in ts)
        # 첫 이용권이 끝나고 90일 뒤까지 지켜볼 수 있는 사람만 셉니다.
        if passes and sum(passes[0]) + 90 <= end:
            buyers += 1
            # before: 첫 구매 하루 뒤부터 끝나기 전까지 산 사람, after: 끝난 뒤 90일 안에 산 사람. 둘 다 한 사람은 양쪽에 셉니다
            early = any(passes[0][0] + 1 < t <= sum(passes[0]) for t, _ in passes[1:])
            late = any(sum(passes[0]) < t <= sum(passes[0]) + 90 for t, _ in passes[1:])
            before += early
            after += late
            again += early or late
    lags.sort()
    q = lambda p: lags[int(p * (len(lags) - 1))]
    print(f"환불률 {(len(lags) + orphan) / pays:.1%} (결제 {pays:,}건), 원래 결제를 못 찾은 환불 {orphan}건")
    print(f"환불까지 걸린 날: 25% {q(.25):.1f}, 중앙값 {q(.5):.1f}, 75% {q(.75):.1f}, 90% {q(.9):.1f}, "
          f"7일 안 {sum(x <= 7 for x in lags) / len(lags):.0%}")
    print(f"첫 이용권 종료 뒤 90일까지 다시 산 비율 {again / buyers:.1%} ({buyers:,}명, 종료 전 연장 포함)")
    print(f"  끝난 뒤에 산 사람 {after / buyers:.1%}, 끝나기 전에 연장한 사람 {before / buyers:.1%}, "
          f"둘 다 한 사람 {(after + before - again) / buyers:.1%}")


def main() -> None:
    with ProcessPoolExecutor(PARTS) as pool:
        parts = list(pool.map(work, range(PARTS)))
    rows = sorted((r for p in parts for r in p[0]), key=lambda r: (r[0], int(r[1])))
    actions = sum((p[1] for p in parts), Counter())
    users = sum(p[2] for p in parts)
    with zipfile.ZipFile(ZIP) as z:
        if users != len(user_files(z)):
            raise SystemExit("[중단] 읽은 사용자 수가 압축 안의 파일 수와 다릅니다.")
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["user_id", "timestamp", "action_type", "item_id"])
    w.writerows(rows)
    OUT.write_text(buf.getvalue(), encoding="utf-8")
    print(f"사용자 {users:,}명, 행동 {sum(actions.values()):,}건")
    for name, n in actions.most_common():
        print(f"  {name}: {n:,}")
    print(f"저장: {OUT.name} {len(rows):,}행")
    summarize(rows)


if __name__ == "__main__":
    main()
