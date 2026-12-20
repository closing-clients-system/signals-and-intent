#!/usr/bin/env python3
"""Weekly deadlines check: recommend which Play 1 / Play 2 signals to run now."""

from __future__ import annotations

import argparse
import csv
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ccs_lib import DATA_DIR, parse_date, today  # noqa: E402

CALENDAR = DATA_DIR / "deadlines-calendar.csv"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read data/deadlines-calendar.csv and recommend signals to run this week."
    )
    parser.add_argument(
        "--today",
        help="Override today's date as YYYY-MM-DD (useful for dry checks).",
    )
    parser.add_argument(
        "--horizon-days",
        type=int,
        default=21,
        help="Keep send windows that open within this many days (default 21).",
    )
    return parser.parse_args()


def load_calendar() -> list[dict[str, str]]:
    with CALENDAR.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def window_open(row: dict[str, str], now: date, horizon: int) -> tuple[bool, str]:
    deadline = parse_date(row.get("deadline_date"))
    start = parse_date(row.get("recommended_send_start"))
    end = parse_date(row.get("recommended_send_end"))
    date_type = (row.get("date_type") or "").strip()

    if deadline and deadline < now:
        return False, "deadline passed"

    if start and end:
        if start <= now <= end:
            return True, "send window open today"
        if now < start <= now + timedelta(days=horizon):
            return True, f"send window opens {start.isoformat()}"
        if now > end:
            return False, "send window closed"
        return False, "outside horizon"

    if start and not end:
        if start <= now <= start + timedelta(days=horizon):
            return True, "send window recently opened"
        if now < start <= now + timedelta(days=horizon):
            return True, f"send window opens {start.isoformat()}"

    rolling_types = {
        "rolling_30_day",
        "rolling",
        "registry_snapshot",
        "per_row_deadline",
        "recurring_monthly",
        "quarterly_release",
    }
    if date_type in rolling_types or (row.get("deadline_date") or "").strip() in {
        "rolling",
        "none",
        "quarterly",
        "monthly on the 20th",
    }:
        return True, "rolling or snapshot signal; pull a fresh file"

    start_text = (row.get("recommended_send_start") or "").lower()
    if any(
        token in start_text
        for token in ("monday", "weekly", "as soon as", "first week", "within")
    ):
        return True, "calendar says this signal can run now"

    return False, "no open window"


def recommend(rows: list[dict[str, str]], now: date, horizon: int) -> list[dict[str, str]]:
    scored: list[tuple[int, dict[str, str], str]] = []
    for row in rows:
        open_now, reason = window_open(row, now, horizon)
        if not open_now:
            continue
        score = 0
        date_type = row.get("date_type") or ""
        if date_type == "fixed_deadline":
            score += 50
        if date_type == "per_row_deadline":
            score += 30
        if "facade" in (row.get("signal_id") or "") or "nyc" in (row.get("signal_id") or ""):
            score += 20
        if date_type == "rolling_30_day":
            score += 10
        item = dict(row)
        item["_reason"] = reason
        scored.append((score, item, reason))
    scored.sort(key=lambda item: (-item[0], item[1].get("signal_id") or ""))
    return [item[1] for item in scored]


def print_row(row: dict[str, str], index: int | None = None) -> None:
    prefix = f"{index}. " if index is not None else "- "
    print(f"{prefix}{row.get('signal_name')} [{row.get('signal_id')}]")
    print(f"   Why now: {row.get('_reason')}")
    print(f"   Deadline / event: {row.get('deadline_or_event')} ({row.get('deadline_date')})")
    print(
        f"   Send window: {row.get('recommended_send_start')} to {row.get('recommended_send_end')}"
    )
    print(f"   Note: {row.get('send_window_note')}")
    print(f"   Play 1 audience: {row.get('play_1_audience')}")
    print(f"   Play 2 vendor niches: {row.get('play_2_trojan_horse_vendor_niches')}")
    print(f"   Source: {row.get('source_url')}")
    print()


def main() -> int:
    args = parse_args()
    now = parse_date(args.today) if args.today else today()
    if now is None:
        raise SystemExit("Could not parse --today. Use YYYY-MM-DD.")

    rows = load_calendar()
    print("Closing Clients System: weekly signal check")
    print(f"Today: {now.isoformat()}")
    print(f"Calendar rows: {len(rows)}")
    print()
    print("Play 2 (Trojan Horse) is the default unless the student sells directly to the list.")
    print("Wait for the student's pick before pulling or spending credits.")
    print()

    active = recommend(rows, now, args.horizon_days)
    print(f"Signals to consider this week ({len(active)}):")
    print()
    if not active:
        print("No calendar windows are open. Recheck next Monday.")
        return 0

    top = active[:3]
    print("Recommended now (1 to 3):")
    print()
    for i, row in enumerate(top, start=1):
        print_row(row, i)

    if len(active) > 3:
        print("Also active or rolling:")
        print()
        for row in active[3:]:
            print_row(row)

    print("Next step: student picks the signal and the play (Gate A).")
    print("Then: python3 scripts/pull_signal.py --signal <id> --dry-run")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
