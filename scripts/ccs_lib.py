"""Shared helpers for the CCS Signals and Intent scripts."""

from __future__ import annotations

import csv
import os
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
SIGNALS_DIR = ROOT / "signals"
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "output"
PROMPTS_DIR = ROOT / "prompts"

LEGAL_SUFFIXES = re.compile(
    r"\b(incorporated|inc|llc|l\.l\.c|ltd|limited|corp|corporation|co|company|"
    r"plc|lp|llp|pllc|pc|p\.c|na|n\.a)\b\.?",
    re.IGNORECASE,
)

SEG_MX_MARKERS = (
    "mimecast",
    "pphosted",
    "proofpoint",
    "ppe-hosted",
    "barracuda",
    "barracudanetworks",
    "iphmx",
    "ironport",
    "cisco.com",
    "messagelabs",
    "symanteccloud",
    "fireeyecloud",
    "trendmicro",
    "mailcontrol",
    "forcepoint",
    "spamexperts",
)


def load_env() -> None:
    load_dotenv(ROOT / ".env")


def repo_path(*parts: str) -> Path:
    return ROOT.joinpath(*parts)


def today() -> date:
    override = os.environ.get("CCS_TODAY")
    if override:
        return datetime.strptime(override, "%Y-%m-%d").date()
    return date.today()


def parse_date(value: Any) -> date | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    text = text.replace("T", " ").split(" ")[0]
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%Y/%m/%d", "%d-%b-%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def format_long_date(value: date | None, current_year: int | None = None) -> str:
    if value is None:
        return ""
    year = current_year if current_year is not None else today().year
    if value.year == year:
        return f"{value.strftime('%B')} {value.day}"
    return f"{value.strftime('%B')} {value.day}, {value.year}"


def clean_company_name(name: str) -> str:
    text = (name or "").strip()
    text = LEGAL_SUFFIXES.sub("", text)
    text = re.sub(r"[,.]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip(" -")
    return text or (name or "").strip()


def bare_domain(value: str) -> str:
    text = (value or "").strip().lower()
    if not text:
        return ""
    text = re.sub(r"^https?://", "", text)
    text = text.split("/")[0]
    text = text.split("?")[0]
    if text.startswith("www."):
        text = text[4:]
    return text


def list_signal_files() -> list[Path]:
    return sorted(SIGNALS_DIR.glob("*.yaml"))


def load_signal(signal_id: str) -> dict[str, Any]:
    wanted = signal_id.strip().lower()
    for path in list_signal_files():
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        ids = {
            str(data.get("id", "")).lower(),
            str(data.get("catalog_id", "")).lower(),
            path.stem.lower(),
        }
        for alias in data.get("aliases") or []:
            ids.add(str(alias).lower())
        if wanted in ids:
            data["_path"] = str(path)
            return data
    known = ", ".join(p.stem for p in list_signal_files())
    raise SystemExit(f"Unknown signal '{signal_id}'. Known ids: {known}")


def load_all_signals() -> list[dict[str, Any]]:
    rows = []
    for path in list_signal_files():
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        data["_path"] = str(path)
        rows.append(data)
    return rows


def ensure_output_dir(signal_id: str, pull_date: str | None = None) -> Path:
    stamp = pull_date or today().isoformat()
    path = OUTPUT_DIR / signal_id / stamp
    (path / "raw").mkdir(parents=True, exist_ok=True)
    return path


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: Iterable[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def default_headers(requires_sec_user_agent: bool = False) -> dict[str, str]:
    headers = {
        "Accept": "*/*",
        "User-Agent": "ClosingClientsSystem-Signals/1.0 (student research)",
    }
    if requires_sec_user_agent:
        sec_ua = os.environ.get("SEC_USER_AGENT", "").strip()
        if not sec_ua:
            raise SystemExit(
                "SEC sources require SEC_USER_AGENT in .env. "
                "Use a descriptive string with the student's own contact."
            )
        headers["User-Agent"] = sec_ua
    return headers


def rolling_window(days: int, end: date | None = None) -> tuple[date, date]:
    end_date = end or today()
    start_date = end_date - timedelta(days=days)
    return start_date, end_date


def row_diff_key(row: dict[str, Any]) -> str:
    record_id = str(row.get("source_record_id") or "").strip()
    if record_id:
        return record_id
    parts = [
        str(row.get("signal_id") or ""),
        str(row.get("company_name_clean") or row.get("company_name_raw") or ""),
        str(row.get("signal_date") or ""),
        str(row.get("domain") or ""),
    ]
    return "|".join(parts).lower()


def diff_net_new(
    current: list[dict[str, Any]], previous: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    seen = {row_diff_key(row) for row in previous}
    return [row for row in current if row_diff_key(row) not in seen]


NORMALIZED_COLUMNS = [
    "company_name_raw",
    "company_name_clean",
    "domain",
    "signal_id",
    "signal_date",
    "signal_deadline",
    "source_url",
    "source_record_id",
]
