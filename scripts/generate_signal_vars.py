#!/usr/bin/env python3
"""Generate dated signal variables with OpenRouter deepseek/deepseek-v4-flash."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import timedelta
from pathlib import Path
from typing import Any

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ccs_lib import (  # noqa: E402
    PROMPTS_DIR,
    format_long_date,
    load_env,
    parse_date,
    read_csv,
    today,
    write_csv,
)

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "deepseek/deepseek-v4-flash"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate signal_event, signal_deadline, and trojan_horse_hook via OpenRouter."
    )
    parser.add_argument("--input", required=True, help="Filtered signal CSV.")
    parser.add_argument("--output", help="Output CSV path.")
    parser.add_argument("--limit", type=int, default=0, help="Pilot size. Use 5 before a bulk run.")
    parser.add_argument("--dry-run", action="store_true", help="Print planned calls. Do not bill OpenRouter.")
    parser.add_argument("--play", choices=["1", "2", "both"], default="both")
    parser.add_argument(
        "--checkpoint",
        help="JSONL checkpoint path for resume. Defaults to output/<input>.checkpoint.jsonl",
    )
    parser.add_argument("--resume", action="store_true", help="Skip rows already in the checkpoint.")
    return parser.parse_args()


def load_prompt(name: str) -> str:
    path = PROMPTS_DIR / name
    return path.read_text(encoding="utf-8")


def compute_deadline(row: dict[str, str]) -> str:
    existing = str(row.get("signal_deadline") or "").strip()
    if existing:
        parsed = parse_date(existing)
        return format_long_date(parsed) if parsed else existing
    signal_id = str(row.get("signal_id") or "")
    if signal_id in {"ny_new_llc", "ny-new-llc"}:
        filed = parse_date(row.get("initial_dos_filing_date") or row.get("signal_date"))
        if filed:
            return format_long_date(filed + timedelta(days=120))
    if signal_id in {"nyc_facade_fisp", "nyc-facade-fisp"}:
        return "February 21, 2027"
    if signal_id in {"erate_form_470", "erate-form-470"}:
        allow = parse_date(row.get("allowable_contract_date") or row.get("signal_deadline"))
        return format_long_date(allow) if allow else ""
    if signal_id in {"ca_warn", "ca-warn"}:
        effective = parse_date(row.get("Effective Date") or row.get("signal_deadline"))
        return format_long_date(effective) if effective else ""
    return ""


def row_payload(row: dict[str, str]) -> dict[str, Any]:
    payload = {key: value for key, value in row.items() if str(value).strip()}
    payload["computed_deadline"] = compute_deadline(row)
    return payload


def openrouter_call(system_prompt: str, user_payload: dict[str, Any]) -> dict[str, Any]:
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("OPENROUTER_API_KEY is missing. Set it in .env.")
    model = os.environ.get("OPENROUTER_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(user_payload)},
        ],
        "response_format": {"type": "json_object"},
        "reasoning": {"enabled": False},
        "temperature": 0.2,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    response = requests.post(OPENROUTER_URL, headers=headers, json=body, timeout=90)
    if response.status_code in {401, 402, 403, 429}:
        raise SystemExit(
            f"OpenRouter auth or quota error ({response.status_code}). Stop and report. "
            "Do not switch providers silently."
        )
    response.raise_for_status()
    data = response.json()
    content = (((data.get("choices") or [{}])[0].get("message") or {}).get("content")) or ""
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        retry = requests.post(OPENROUTER_URL, headers=headers, json=body, timeout=90)
        retry.raise_for_status()
        retry_data = retry.json()
        retry_content = (((retry_data.get("choices") or [{}])[0].get("message") or {}).get("content")) or ""
        try:
            return json.loads(retry_content)
        except json.JSONDecodeError:
            return {"_error": "invalid_json", "raw": retry_content}


def load_checkpoint(path: Path) -> dict[str, dict[str, Any]]:
    done: dict[str, dict[str, Any]] = {}
    if not path.exists():
        return done
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            key = str(item.get("source_record_id") or "")
            if key:
                done[key] = item
    return done


def append_checkpoint(path: Path, item: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(item) + "\n")


def dry_preview(row: dict[str, str]) -> dict[str, str]:
    signal_id = str(row.get("signal_id") or "")
    event = ""
    if signal_id in {"usaspending-awards", "usaspending_awards"}:
        agency = row.get("awarding_agency") or "federal"
        date_text = format_long_date(parse_date(row.get("signal_date")))
        event = f"the new {agency} contract that started {date_text}".strip()
    elif signal_id in {"ny-new-llc", "ny_new_llc"}:
        date_text = format_long_date(parse_date(row.get("signal_date") or row.get("initial_dos_filing_date")))
        event = f"your New York LLC filing on {date_text}".strip()
    elif signal_id in {"nyc-facade-fisp", "nyc_facade_fisp"}:
        event = "the open facade filing for this cycle"
    else:
        event = f"the {signal_id} event on {row.get('signal_date') or 'the source date'}"
    hook = ""
    if row.get("count") and row.get("window"):
        hook = (
            f"{row.get('count')} companies had this signal in {row.get('window')}, "
            f"and I pulled them {row.get('slice') or 'for your niche'}."
        )
    elif row.get("count") and row.get("signal_deadline"):
        hook = (
            f"{row.get('count')} records still need action, and the deadline is "
            f"{format_long_date(parse_date(row.get('signal_deadline')))}."
        )
    return {
        "signal_event": event,
        "signal_date": format_long_date(parse_date(row.get("signal_date"))),
        "signal_deadline": compute_deadline(row),
        "signal_detail": row.get("county") or row.get("awarding_agency") or row.get("state") or "",
        "trojan_horse_hook": hook,
    }


def main() -> int:
    load_env()
    args = parse_args()
    input_path = Path(args.input)
    if not input_path.exists():
        raise SystemExit(f"Input not found: {input_path}")
    rows = read_csv(input_path)
    if args.limit:
        rows = rows[: args.limit]

    output_path = (
        Path(args.output)
        if args.output
        else Path(__file__).resolve().parent.parent / "output" / (input_path.stem + ".vars.csv")
    )
    checkpoint_path = Path(args.checkpoint) if args.checkpoint else output_path.with_suffix(".checkpoint.jsonl")
    done = load_checkpoint(checkpoint_path) if args.resume else {}

    play1_prompt = load_prompt("signal_variables.md")
    play2_prompt = load_prompt("trojan_horse_hook.md")

    print("OpenRouter settings:")
    print(f"  endpoint: {OPENROUTER_URL}")
    print(f"  model: {os.environ.get('OPENROUTER_MODEL', DEFAULT_MODEL)}")
    print("  reasoning: off")
    print("  JSON mode: on")
    print(f"  rows: {len(rows)}")
    if args.limit:
        print("  QA: 5-row sample before a bulk run." if args.limit == 5 else f"  pilot limit: {args.limit}")
    print()

    out_rows: list[dict[str, Any]] = []
    for row in rows:
        record_id = str(row.get("source_record_id") or "")
        merged = dict(row)
        if args.resume and record_id in done:
            merged.update(done[record_id])
            out_rows.append(merged)
            continue

        payload = row_payload(row)
        if args.dry_run:
            preview = dry_preview(row)
            merged.update(preview)
            print(f"DRY {record_id}: {json.dumps(preview)}")
            out_rows.append(merged)
            continue

        result: dict[str, Any] = {"source_record_id": record_id}
        if args.play in {"1", "both"}:
            play1 = openrouter_call(play1_prompt, payload)
            result.update(
                {
                    "signal_event": play1.get("signal_event", ""),
                    "signal_date": play1.get("signal_date", ""),
                    "signal_deadline": play1.get("signal_deadline") or compute_deadline(row),
                    "signal_detail": play1.get("signal_detail", ""),
                }
            )
        if args.play in {"2", "both"}:
            play2 = openrouter_call(play2_prompt, payload)
            result["trojan_horse_hook"] = play2.get("trojan_horse_hook", "")
        if not result.get("signal_deadline"):
            result["signal_deadline"] = compute_deadline(row)
        merged.update(result)
        append_checkpoint(checkpoint_path, result)
        out_rows.append(merged)
        time.sleep(0.05)

    fields = list(out_rows[0].keys()) if out_rows else ["signal_event"]
    for extra in ("signal_event", "signal_date", "signal_deadline", "signal_detail", "trojan_horse_hook"):
        if extra not in fields:
            fields.append(extra)
    write_csv(output_path, out_rows, fields)
    print(f"Wrote {output_path}")
    if args.dry_run:
        print("Dry run: OpenRouter was not called.")
    print("Read every rendered line from the 5-row sample before a bulk run (Gate C).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
