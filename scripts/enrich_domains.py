#!/usr/bin/env python3
"""Domain-matching and contact-enrichment bridge for CCS signal rows.

Default is --dry-run. Live Monid or Treg calls spend credits and need the student's OK.
Never guess a domain. Never guess an email. Never dedupe against past campaigns.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ccs_lib import (  # noqa: E402
    SEG_MX_MARKERS,
    bare_domain,
    load_env,
    read_csv,
    write_csv,
)

MONID_BASE = "https://api.monid.ai"
TREG_FIND = "treg.people.email.find"
TREG_VERIFY = "treg.people.email.verify"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Match domains for signal rows, document Monid /v1/run and Treg email fallback, "
            "and clean an AI Ark CSV (blank emails, in-file dupes, true SEGs)."
        )
    )
    parser.add_argument("--input", required=True, help="Signal CSV or AI Ark export CSV.")
    parser.add_argument("--output", help="Output CSV path. Defaults next to input with a suffix.")
    parser.add_argument(
        "--mode",
        choices=["domain", "clean", "email-fallback"],
        default="domain",
        help="domain: match missing websites. clean: AI Ark CSV clean. email-fallback: Treg find/verify plan.",
    )
    parser.add_argument("--dry-run", action="store_true", default=True, help="Plan only (default).")
    parser.add_argument(
        "--live",
        action="store_true",
        help="Allow live Monid or Treg calls after the student approves spend.",
    )
    parser.add_argument("--limit", type=int, default=10, help="Pilot size for live calls (default 10).")
    return parser.parse_args()


def mx_hosts(domain: str) -> list[str]:
    if not domain:
        return []
    try:
        result = subprocess.run(
            ["dig", "+short", "MX", domain],
            check=False,
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return []
    hosts = []
    for line in result.stdout.splitlines():
        parts = line.split()
        if parts:
            hosts.append(parts[-1].rstrip(".").lower())
    return hosts


def is_true_seg(domain: str) -> bool:
    hosts = mx_hosts(domain)
    blob = " ".join(hosts)
    return any(marker in blob for marker in SEG_MX_MARKERS)


def email_domain(email: str) -> str:
    text = (email or "").strip().lower()
    if "@" not in text:
        return ""
    return text.split("@", 1)[1]


def clean_contacts(rows: list[dict[str, str]]) -> tuple[list[dict[str, str]], dict[str, int]]:
    """Drop blank emails, in-file duplicate emails, and true SEGs.

    Keep Google, Microsoft, and normal non-SEG business providers.
    Never dedupe against past campaigns, earlier batches, or master lists.
    """
    stats = {
        "input": len(rows),
        "blank_email": 0,
        "infile_dupe": 0,
        "seg": 0,
        "kept": 0,
    }
    seen: set[str] = set()
    kept: list[dict[str, str]] = []
    email_key = None
    if rows:
        for candidate in ("email", "Email", "contact_email", "Contact Email"):
            if candidate in rows[0]:
                email_key = candidate
                break
    if email_key is None:
        raise SystemExit("No email column found. Expected email, Email, or contact_email.")

    for row in rows:
        email = str(row.get(email_key) or "").strip()
        if not email:
            stats["blank_email"] += 1
            continue
        key = email.lower()
        if key in seen:
            stats["infile_dupe"] += 1
            continue
        domain = email_domain(email)
        if is_true_seg(domain):
            stats["seg"] += 1
            continue
        seen.add(key)
        cleaned = dict(row)
        cleaned["email"] = email
        kept.append(cleaned)
    stats["kept"] = len(kept)
    return kept, stats


def monid_headers() -> dict[str, str]:
    key = os.environ.get("MONID_API_KEY", "").strip()
    if not key:
        raise SystemExit("MONID_API_KEY is missing. Set it in .env or use Monid MCP OAuth.")
    return {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}


def monid_discover(query: str) -> Any:
    response = requests.post(
        f"{MONID_BASE}/v1/discover",
        headers=monid_headers(),
        json={"query": query},
        timeout=60,
    )
    if response.status_code == 402:
        raise SystemExit("Monid wallet balance is too low (HTTP 402). Stop and tell the student.")
    response.raise_for_status()
    return response.json()


def monid_inspect(provider: str, endpoint: str) -> Any:
    response = requests.post(
        f"{MONID_BASE}/v1/inspect",
        headers=monid_headers(),
        json={"provider": provider, "endpoint": endpoint},
        timeout=60,
    )
    response.raise_for_status()
    return response.json()


def monid_run(provider: str, endpoint: str, payload: dict[str, Any]) -> Any:
    response = requests.post(
        f"{MONID_BASE}/v1/run",
        headers=monid_headers(),
        json={"provider": provider, "endpoint": endpoint, "input": payload},
        timeout=60,
    )
    if response.status_code == 402:
        raise SystemExit("Monid wallet balance is too low (HTTP 402). Stop and tell the student.")
    response.raise_for_status()
    return response.json()


def plan_domain_match(rows: list[dict[str, str]], live: bool, limit: int) -> list[dict[str, str]]:
    print("Domain match plan")
    print("1. Keep the website already in the file (IAPD WebAddr, FDIC WEBADDR, E-Rate website_url).")
    print("2. For rows with no website, discover a Monid or Treg company-search endpoint.")
    print("3. Inspect inputs and price. Test 10 to 30 rows. Get the student's OK before a full loop.")
    print("4. Accept a match only when the name matches closely and the location agrees.")
    print("5. Never guess a domain. Uncertain rows go to unmatched/ for review.")
    print()
    print("Monid HTTP: POST https://api.monid.ai/v1/discover, /v1/inspect, /v1/run")
    print("Treg: catalog_search 'company domain from name', then catalog_get, then call.")
    print()

    planned = []
    already = 0
    missing = 0
    for row in rows:
        domain = bare_domain(row.get("domain") or row.get("website_url") or row.get("WEBADDR") or row.get("WebAddr") or "")
        out = dict(row)
        if domain:
            out["domain"] = domain
            out["domain_source"] = row.get("domain_source") or "source_file"
            out["domain_confidence"] = row.get("domain_confidence") or "source"
            already += 1
        else:
            out["domain"] = ""
            out["domain_source"] = "needs_match"
            out["domain_confidence"] = ""
            missing += 1
        planned.append(out)

    print(f"Rows with a website already: {already}")
    print(f"Rows that need domain matching: {missing}")

    if live:
        print()
        print(f"Live mode: discovering a company-search endpoint, then piloting {limit} rows.")
        discovered = monid_discover("company domain")
        print(json.dumps(discovered, indent=2)[:2000])
        print("Inspect the chosen endpoint before running it. This script does not guess provider paths.")
    else:
        print("Dry run: no Monid or Treg credits were spent.")
    return planned


def plan_email_fallback(rows: list[dict[str, str]], live: bool, limit: int) -> None:
    print("Treg waterfall email fallback")
    print("Order:")
    print("1. AI Ark web export is the default contact source.")
    print("2. For contacts with no email: treg.people.email.find with first_name, last_name, domain.")
    print("3. Add X-Treg-Route-Verify: true, or call treg.people.email.verify.")
    print("4. Keep only verified emails. Drop invalid. Flag accept_all as risky.")
    print("5. Never guess pattern emails such as info@ or first.last@.")
    print()
    missing = [row for row in rows if not str(row.get("email") or "").strip()]
    print(f"Rows missing email: {len(missing)}")
    print(f"Pilot size: {min(limit, len(missing))}")
    if live:
        token = os.environ.get("TREG_TOKEN", "").strip()
        if not token:
            raise SystemExit("TREG_TOKEN is missing. Connect Treg MCP or set TREG_TOKEN.")
        print("Live Treg calls should go through the Treg CLI or MCP after catalog_get.")
        print(f"Suggested tools: {TREG_FIND}, {TREG_VERIFY}")
        print("This script does not hardcode provider endpoint paths.")
    else:
        print("Dry run: no Treg credits were spent.")


def default_output(input_path: Path, mode: str) -> Path:
    return input_path.with_name(f"{input_path.stem}.{mode}.csv")


def main() -> int:
    load_env()
    args = parse_args()
    live = bool(args.live)
    input_path = Path(args.input)
    if not input_path.exists():
        raise SystemExit(f"Input not found: {input_path}")
    rows = read_csv(input_path)
    output_path = Path(args.output) if args.output else default_output(input_path, args.mode)

    if args.mode == "clean":
        kept, stats = clean_contacts(rows)
        print("AI Ark / contact CSV clean")
        print(json.dumps(stats, indent=2))
        print("Dropped blank emails and true SEGs (Mimecast, Proofpoint, Barracuda, and similar).")
        print("Kept Google, Microsoft, and normal non-SEG business providers.")
        print("Duplicate emails were removed within this CSV only.")
        print("This is NOT a dedupe against past cold-email campaigns.")
        fields = list(kept[0].keys()) if kept else (list(rows[0].keys()) if rows else ["email"])
        if "email" not in fields:
            fields.append("email")
        write_csv(output_path, kept, fields)
        print(f"Wrote {output_path}")
        return 0

    if args.mode == "email-fallback":
        plan_email_fallback(rows, live=live, limit=args.limit)
        return 0

    planned = plan_domain_match(rows, live=live, limit=args.limit)
    fields = list(planned[0].keys()) if planned else ["domain"]
    write_csv(output_path, planned, fields)
    print(f"Wrote {output_path}")
    print("Gate B: student spot-checks 30 matched domains before the contact pull.")
    print("Play 1: paste domains into AI Ark people search for decision makers at the signal companies.")
    print("Play 2: search AI Ark for the vendor niches, then offer a filtered slice of the signal list.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
