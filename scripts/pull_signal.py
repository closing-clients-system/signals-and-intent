#!/usr/bin/env python3
"""Pull, filter, and optionally diff a CCS public-registry signal."""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import sys
import zipfile
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ccs_lib import (  # noqa: E402
    NORMALIZED_COLUMNS,
    bare_domain,
    clean_company_name,
    default_headers,
    diff_net_new,
    ensure_output_dir,
    load_all_signals,
    load_env,
    load_signal,
    parse_date,
    read_csv,
    rolling_window,
    today,
    write_csv,
)

TIMEOUT = 120


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Load a signals/<id>.yaml config, pull the public file or API, filter, and optionally diff."
    )
    parser.add_argument("--list", action="store_true", help="List available signals and exit.")
    parser.add_argument("--signal", help="Signal id, catalog id, or alias (example: sba-7a).")
    parser.add_argument("--dry-run", action="store_true", help="Print the plan. Do not download.")
    parser.add_argument(
        "--diff",
        metavar="PREVIOUS_CSV",
        help=(
            "Keep only net-new event rows versus the previous pull of the SAME signal. "
            "This is not a dedupe against past cold-email campaigns."
        ),
    )
    parser.add_argument("--limit", type=int, default=0, help="Optional cap on output rows.")
    parser.add_argument("--output", help="Optional output CSV path.")
    return parser.parse_args()


def print_signal_list() -> None:
    print("CCS public-registry signals")
    print()
    for signal in load_all_signals():
        print(f"{signal['id']}")
        print(f"  {signal['name']}")
        print(f"  catalog_id: {signal.get('catalog_id')}")
        print(f"  source: {signal.get('source_url')}")
        print(f"  Play 1: {signal.get('play1_target')}")
        niches = signal.get("play2_vendor_niches") or []
        print(f"  Play 2 niches: {'; '.join(niches)}")
        print()


def dry_run(signal: dict[str, Any]) -> None:
    print(f"Dry run for {signal['id']}: {signal['name']}")
    print(f"Source URL: {signal.get('source_url')}")
    print(f"Format: {signal.get('format')}  Method: {signal.get('http_method', 'GET')}")
    print(f"Refresh: {signal.get('refresh_cadence')}")
    print(f"SEC User-Agent required: {bool(signal.get('requires_sec_user_agent'))}")
    print(f"Has website: {bool(signal.get('has_website'))}  Has email: {bool(signal.get('has_email'))}")
    print("Filter rules:")
    print(json.dumps(signal.get("filter_rules") or {}, indent=2))
    print("Play 1 target:", signal.get("play1_target"))
    print("Play 2 vendor niches:", "; ".join(signal.get("play2_vendor_niches") or []))
    print("No download was made.")


def request_get(url: str, signal: dict[str, Any], params: dict[str, Any] | None = None) -> requests.Response:
    headers = default_headers(bool(signal.get("requires_sec_user_agent")))
    response = requests.get(url, headers=headers, params=params, timeout=TIMEOUT)
    response.raise_for_status()
    return response


def request_post(url: str, signal: dict[str, Any], payload: dict[str, Any]) -> requests.Response:
    headers = default_headers(bool(signal.get("requires_sec_user_agent")))
    headers["Content-Type"] = "application/json"
    response = requests.post(url, headers=headers, json=payload, timeout=TIMEOUT)
    response.raise_for_status()
    return response


def normalize_row(
    signal: dict[str, Any],
    raw_name: str,
    record_id: str,
    signal_date: str,
    signal_deadline: str = "",
    domain: str = "",
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    row = {
        "company_name_raw": raw_name,
        "company_name_clean": clean_company_name(raw_name),
        "domain": bare_domain(domain),
        "signal_id": signal.get("catalog_id") or signal["id"],
        "signal_date": signal_date,
        "signal_deadline": signal_deadline,
        "source_url": signal.get("source_url"),
        "source_record_id": record_id,
    }
    if extra:
        row.update(extra)
    return row


def pull_usaspending(signal: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    rules = signal.get("filter_rules") or {}
    start, end = rolling_window(int(rules.get("window_days") or 30))
    page = 1
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    while True:
        payload = {
            "filters": {
                "award_type_codes": rules.get("award_type_codes") or ["A", "B", "C", "D"],
                "award_amounts": [{"lower_bound": rules.get("award_amounts_lower_bound") or 250000}],
                "time_period": [
                    {
                        "start_date": start.isoformat(),
                        "end_date": end.isoformat(),
                        "date_type": rules.get("date_type") or "new_awards_only",
                    }
                ],
            },
            "fields": (signal.get("request") or {}).get("fields"),
            "limit": (signal.get("request") or {}).get("limit") or 100,
            "page": page,
        }
        data = request_post(signal["source_url"], signal, payload).json()
        results = data.get("results") or []
        for item in results:
            uei = str(item.get("Recipient UEI") or item.get("Award ID") or "")
            if uei in seen:
                continue
            seen.add(uei)
            name = str(item.get("Recipient Name") or "")
            rows.append(
                normalize_row(
                    signal,
                    name,
                    str(item.get("Award ID") or uei),
                    str(item.get("Start Date") or ""),
                    extra=item,
                )
            )
            if limit and len(rows) >= limit:
                return rows
        meta = data.get("page_metadata") or {}
        if not meta.get("hasNext"):
            break
        page += 1
    return rows


def pull_uk_contracts(signal: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    rules = signal.get("filter_rules") or {}
    start, end = rolling_window(int(rules.get("window_days") or 30))
    url = (
        f"{signal['source_url']}?publishedFrom={start.isoformat()}T00:00:00"
        f"&publishedTo={end.isoformat()}T23:59:59&stages=award&limit=100"
    )
    rows: list[dict[str, Any]] = []
    min_amount = float(rules.get("min_amount_gbp") or 100000)
    while url:
        data = request_get(url, signal).json()
        for release in data.get("releases") or []:
            tender = release.get("tender") or {}
            buyer = ((release.get("buyer") or {}).get("name")) or ""
            classification = ((tender.get("classification") or {}).get("description")) or ""
            for award in release.get("awards") or []:
                amount = ((award.get("value") or {}).get("amount")) or 0
                try:
                    amount_n = float(amount)
                except (TypeError, ValueError):
                    amount_n = 0
                if amount_n < min_amount:
                    continue
                start_date = ((award.get("contractPeriod") or {}).get("startDate")) or ""
                for supplier in award.get("suppliers") or []:
                    name = str(supplier.get("name") or "")
                    sid = str(supplier.get("id") or award.get("id") or name)
                    rows.append(
                        normalize_row(
                            signal,
                            name,
                            sid,
                            str(start_date)[:10],
                            extra={
                                "supplier_name": name,
                                "supplier_id": sid,
                                "amount": amount_n,
                                "tender_title": tender.get("title") or "",
                                "classification": classification,
                                "buyer_name": buyer,
                                "contract_start": start_date,
                            },
                        )
                    )
                    if limit and len(rows) >= limit:
                        return rows
        url = ((data.get("links") or {}).get("next")) or ""
    return rows


def pull_sba(signal: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    rules = signal.get("filter_rules") or {}
    response = request_get(signal["source_url"], signal)
    text = response.content.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    rows: list[dict[str, Any]] = []
    fy = str(rules.get("approval_fy") or "")
    age = str(rules.get("business_age") or "")
    minimum = float(rules.get("min_gross_approval") or 0)
    for item in reader:
        if fy and str(item.get("ApprovalFY") or "") != fy:
            continue
        if age and str(item.get("BusinessAge") or "") != age:
            continue
        try:
            amount = float(str(item.get("GrossApproval") or "0").replace(",", ""))
        except ValueError:
            continue
        if amount < minimum:
            continue
        name = str(item.get("BorrName") or "")
        record_id = f"{name}|{item.get('ApprovalDate')}|{item.get('GrossApproval')}|{item.get('BorrZip')}"
        rows.append(
            normalize_row(
                signal,
                name,
                record_id,
                str(item.get("ApprovalDate") or ""),
                extra=item,
            )
        )
        if limit and len(rows) >= limit:
            break
    return rows


def pull_fdic(signal: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    rules = signal.get("filter_rules") or {}
    response = request_get(signal["source_url"], signal)
    text = response.content.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    rows: list[dict[str, Any]] = []
    lo = float(rules.get("min_asset_thousands") or 100000)
    hi = float(rules.get("max_asset_thousands") or 1000000)
    for item in reader:
        try:
            asset = float(str(item.get("ASSET") or "0").replace(",", ""))
        except ValueError:
            continue
        if asset < lo or asset > hi:
            continue
        name = str(item.get("NAME") or "")
        rows.append(
            normalize_row(
                signal,
                name,
                str(item.get("CERT") or name),
                str(item.get("DATEUPDT") or ""),
                domain=str(item.get("WEBADDR") or ""),
                extra=item,
            )
        )
        if limit and len(rows) >= limit:
            break
    return rows


def socrata_url(signal: dict[str, Any], extra_where: str = "") -> str:
    base = signal["source_url"].split("?")[0]
    socrata = signal.get("socrata") or {}
    rules = signal.get("filter_rules") or {}
    params = []
    if socrata.get("select"):
        params.append(f"$select={socrata['select']}")
    where_parts = []
    date_field = socrata.get("date_field")
    window_days = rules.get("window_days")
    if date_field and window_days:
        start, _end = rolling_window(int(window_days))
        where_parts.append(f"{date_field}>='{start.isoformat()}T00:00:00'")
    if rules.get("entitystatus"):
        where_parts.append(f"entitystatus='{rules['entitystatus']}'")
    if rules.get("entity_type"):
        where_parts.append(f"entity_type='{rules['entity_type']}'")
    if extra_where:
        where_parts.append(extra_where)
    if where_parts:
        params.append("$where=" + " AND ".join(where_parts))
    if date_field:
        params.append(f"$order={date_field} DESC")
    limit = socrata.get("limit") or 50000
    params.append(f"$limit={limit}")
    if "funding_year=" in signal["source_url"]:
        return signal["source_url"]
    return base + "?" + "&".join(params)


def pull_socrata(signal: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    url = socrata_url(signal)
    response = request_get(url, signal)
    text = response.content.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    raw_rows = list(reader)
    sid = signal["id"]
    if sid == "nyc-facade-fisp":
        return filter_nyc_facade(signal, raw_rows, limit)
    if sid == "erate-form-470":
        return filter_erate(signal, raw_rows, limit)
    if sid == "co-new-business":
        return filter_colorado(signal, raw_rows, limit)
    if sid == "ny-new-llc":
        return filter_ny_llc(signal, raw_rows, limit)
    if sid == "tx-new-sales-tax-permit":
        return filter_texas(signal, raw_rows, limit)
    rows = []
    for item in raw_rows:
        name = str(item.get("company_name_raw") or item.get("name") or "")
        rows.append(normalize_row(signal, name, str(item), "", extra=item))
        if limit and len(rows) >= limit:
            break
    return rows


def filter_colorado(signal: dict[str, Any], raw_rows: list[dict[str, str]], limit: int) -> list[dict[str, Any]]:
    allowed = set((signal.get("filter_rules") or {}).get("entitytype") or [])
    rows = []
    for item in raw_rows:
        if allowed and item.get("entitytype") not in allowed:
            continue
        name = str(item.get("entityname") or "")
        rows.append(
            normalize_row(
                signal,
                name,
                str(item.get("entityid") or name),
                str(item.get("entityformdate") or "")[:10],
                extra=item,
            )
        )
        if limit and len(rows) >= limit:
            break
    return rows


def filter_ny_llc(signal: dict[str, Any], raw_rows: list[dict[str, str]], limit: int) -> list[dict[str, Any]]:
    days = int((signal.get("filter_rules") or {}).get("deadline_days_after_filing") or 120)
    rows = []
    for item in raw_rows:
        filed = parse_date(item.get("initial_dos_filing_date"))
        deadline = (filed + timedelta(days=days)).isoformat() if filed else ""
        name = str(item.get("current_entity_name") or "")
        rows.append(
            normalize_row(
                signal,
                name,
                str(item.get("dos_id") or name),
                filed.isoformat() if filed else "",
                signal_deadline=deadline,
                extra=item,
            )
        )
        if limit and len(rows) >= limit:
            break
    return rows


def filter_texas(signal: dict[str, Any], raw_rows: list[dict[str, str]], limit: int) -> list[dict[str, Any]]:
    seen: set[str] = set()
    rows = []
    for item in raw_rows:
        key = str(item.get("taxpayer_number") or "")
        if key in seen:
            continue
        seen.add(key)
        name = str(item.get("taxpayer_name") or "")
        rows.append(
            normalize_row(
                signal,
                name,
                key or name,
                str(item.get("outlet_permit_issue_date") or "")[:10],
                extra=item,
            )
        )
        if limit and len(rows) >= limit:
            break
    return rows


def filter_erate(signal: dict[str, Any], raw_rows: list[dict[str, str]], limit: int) -> list[dict[str, Any]]:
    now = today()
    seen: set[str] = set()
    rows = []
    for item in raw_rows:
        if str(item.get("fcc_form_470_status") or "") != "Certified":
            continue
        allow = parse_date(item.get("allowable_contract_date"))
        if allow and allow < now:
            continue
        app = str(item.get("application_number") or "")
        if app in seen:
            continue
        seen.add(app)
        name = str(item.get("billed_entity_name") or "")
        rows.append(
            normalize_row(
                signal,
                name,
                app or name,
                str(item.get("certified_date_time") or "")[:10],
                signal_deadline=allow.isoformat() if allow else "",
                domain=str(item.get("website_url") or ""),
                extra=item,
            )
        )
        if limit and len(rows) >= limit:
            break
    return rows


def filter_nyc_facade(
    signal: dict[str, Any], raw_rows: list[dict[str, str]], limit: int
) -> list[dict[str, Any]]:
    rules = signal.get("filter_rules") or {}
    endings = set(str(x) for x in (rules.get("block_endings") or ["4", "5", "6", "9"]))
    cycle10_bins = {
        str(item.get("bin") or "")
        for item in raw_rows
        if str(item.get("cycle") or "") == "10"
    }
    latest: dict[str, dict[str, str]] = {}
    for item in raw_rows:
        if str(item.get("cycle") or "") != "9":
            continue
        block = str(item.get("block") or "")
        if not block or block[-1] not in endings:
            continue
        bin_id = str(item.get("bin") or "")
        if bin_id in cycle10_bins:
            continue
        prev = latest.get(bin_id)
        if prev is None or str(item.get("filing_date") or "") >= str(prev.get("filing_date") or ""):
            latest[bin_id] = item
    deadline = str(rules.get("deadline") or "2027-02-21")
    rows = []
    for bin_id, item in latest.items():
        name = str(item.get("owner_bus_name") or item.get("owner_name") or "")
        rows.append(
            normalize_row(
                signal,
                name,
                bin_id,
                str(item.get("filing_date") or "")[:10],
                signal_deadline=deadline,
                extra=item,
            )
        )
        if limit and len(rows) >= limit:
            break
    return rows


def pull_form_d(signal: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    rules = signal.get("filter_rules") or {}
    response = request_get(signal["source_url"], signal)
    zf = zipfile.ZipFile(io.BytesIO(response.content))
    tables: dict[str, list[dict[str, str]]] = {}
    for name in zf.namelist():
        upper = name.upper()
        if upper.endswith("FORMDSUBMISSION.TSV") or upper.endswith("OFFERING.TSV") or upper.endswith("ISSUERS.TSV"):
            with zf.open(name) as handle:
                text = io.TextIOWrapper(handle, encoding="utf-8", errors="replace")
                tables[upper.split("/")[-1]] = list(csv.DictReader(text, delimiter="\t"))
    submissions = {row.get("ACCESSIONNUMBER"): row for row in tables.get("FORMDSUBMISSION.TSV", [])}
    offerings = {row.get("ACCESSIONNUMBER"): row for row in tables.get("OFFERING.TSV", [])}
    issuers = tables.get("ISSUERS.TSV", [])
    min_amt = float(rules.get("min_total_offering_amount") or 0)
    max_amt = float(rules.get("max_total_offering_amount") or 10**18)
    drop_funds = bool(rules.get("drop_pooled_investment_fund"))
    rows = []
    seen: set[str] = set()
    for issuer in issuers:
        acc = issuer.get("ACCESSIONNUMBER") or ""
        if acc in seen:
            continue
        sub = submissions.get(acc) or {}
        offering = offerings.get(acc) or {}
        if str(sub.get("SUBMISSIONTYPE") or "") != "D":
            continue
        if str(offering.get("ISAMENDMENT") or "").lower() in {"true", "1", "yes"}:
            continue
        industry = str(offering.get("INDUSTRYGROUPTYPE") or "")
        if drop_funds and industry == "Pooled Investment Fund":
            continue
        raw_amt = str(offering.get("TOTALOFFERINGAMOUNT") or "").replace(",", "")
        if raw_amt.lower() in {"", "indefinite"}:
            continue
        try:
            amount = float(raw_amt)
        except ValueError:
            continue
        if amount < min_amt or amount > max_amt:
            continue
        seen.add(acc)
        name = str(issuer.get("ENTITYNAME") or "")
        extra = {}
        extra.update(issuer)
        extra.update(offering)
        extra.update(sub)
        rows.append(
            normalize_row(
                signal,
                name,
                acc,
                str(sub.get("FILING_DATE") or ""),
                extra=extra,
            )
        )
        if limit and len(rows) >= limit:
            break
    return rows


def pull_iapd(signal: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    rules = signal.get("filter_rules") or {}
    response = request_get(signal["source_url"], signal)
    xml_bytes = gzip.decompress(response.content)
    root = ET.fromstring(xml_bytes)
    lo = float(rules.get("min_aum") or 100000000)
    hi = float(rules.get("max_aum") or 1000000000)
    require_web = bool(rules.get("require_webaddr"))
    rows = []
    for firm in root.findall(".//Firm"):
        info = firm.find("Info")
        addr = firm.find("MainAddr")
        item5f = firm.find(".//Item5F")
        web = firm.find(".//WebAddr")
        aum_text = item5f.get("Q5F2C") if item5f is not None else ""
        try:
            aum = float(str(aum_text).replace(",", "") or 0)
        except ValueError:
            continue
        if aum < lo or aum > hi:
            continue
        website = (web.text or "").strip() if web is not None and web.text else ""
        if require_web and not website:
            continue
        name = ""
        crd = ""
        if info is not None:
            name = info.get("BusNm") or info.get("LegalNm") or ""
            crd = info.get("FirmCrdNb") or ""
        extra = {
            "FirmCrdNb": crd,
            "BusNm": info.get("BusNm") if info is not None else "",
            "LegalNm": info.get("LegalNm") if info is not None else "",
            "City": addr.get("City") if addr is not None else "",
            "State": addr.get("State") if addr is not None else "",
            "WebAddr": website,
            "Q5F2C": aum_text,
        }
        rows.append(
            normalize_row(
                signal,
                name,
                crd or name,
                "",
                domain=website,
                extra=extra,
            )
        )
        if limit and len(rows) >= limit:
            break
    return rows


def pull_nih(signal: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    rules = signal.get("filter_rules") or {}
    request_cfg = signal.get("request") or {}
    offset = 0
    page_size = int(request_cfg.get("limit") or 500)
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    while True:
        payload = {
            "criteria": {
                "fiscal_years": rules.get("fiscal_years") or [2026, 2027],
                "activity_codes": rules.get("activity_codes")
                or ["R41", "R42", "R43", "R44", "SB1", "U44"],
            },
            "include_fields": request_cfg.get("include_fields"),
            "offset": offset,
            "limit": page_size,
        }
        data = request_post(signal["source_url"], signal, payload).json()
        results = data.get("results") or []
        if not results:
            break
        for item in results:
            org = item.get("organization") or {}
            name = str(org.get("org_name") or "")
            key = name.lower()
            if key in seen:
                continue
            seen.add(key)
            agency = item.get("agency_ic_admin") or {}
            extra = {
                "ProjectNum": item.get("project_num") or item.get("ProjectNum") or "",
                "org_name": name,
                "org_city": org.get("org_city") or "",
                "org_state": org.get("org_state") or "",
                "primary_uei": org.get("primary_uei") or "",
                "award_amount": item.get("award_amount") or "",
                "award_notice_date": item.get("award_notice_date") or "",
                "contact_pi_name": item.get("contact_pi_name") or "",
                "agency_ic_admin": agency.get("abbreviation") if isinstance(agency, dict) else agency,
                "activity_code": item.get("activity_code") or "",
                "project_title": item.get("project_title") or "",
            }
            rows.append(
                normalize_row(
                    signal,
                    name,
                    str(extra["ProjectNum"] or name),
                    str(extra["award_notice_date"] or "")[:10],
                    extra=extra,
                )
            )
            if limit and len(rows) >= limit:
                return rows
        if len(results) < page_size:
            break
        offset += page_size
    return rows


def _xlsx_sheet_rows(xlsx_bytes: bytes, sheet_name: str) -> list[list[str]]:
    zf = zipfile.ZipFile(io.BytesIO(xlsx_bytes))
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    workbook = ET.fromstring(zf.read("xl/workbook.xml"))
    rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
    rel_map = {
        rel.get("Id"): rel.get("Target")
        for rel in rels
        if rel.get("Id") and rel.get("Target")
    }
    target = None
    for sheet in workbook.findall("m:sheets/m:sheet", ns):
        if sheet.get("name") == sheet_name:
            rid = sheet.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
            target = rel_map.get(rid or "")
            break
    if not target:
        raise SystemExit(f"Sheet '{sheet_name}' not found in WARN workbook.")
    if not target.startswith("xl/"):
        target = "xl/" + target.lstrip("/")
    shared: list[str] = []
    if "xl/sharedStrings.xml" in zf.namelist():
        sst = ET.fromstring(zf.read("xl/sharedStrings.xml"))
        for si in sst.findall("m:si", ns):
            texts = [node.text or "" for node in si.findall(".//m:t", ns)]
            shared.append("".join(texts))
    sheet = ET.fromstring(zf.read(target))
    rows: list[list[str]] = []
    for row in sheet.findall("m:sheetData/m:row", ns):
        values: list[str] = []
        for cell in row.findall("m:c", ns):
            ref_type = cell.get("t")
            value_node = cell.find("m:v", ns)
            raw = value_node.text if value_node is not None else ""
            if ref_type == "s" and raw.isdigit():
                values.append(shared[int(raw)])
            else:
                values.append(raw or "")
        rows.append(values)
    return rows


def pull_warn(signal: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    sheet_name = (signal.get("filter_rules") or {}).get("sheet_name") or "Detailed WARN Report "
    response = request_get(signal["source_url"], signal)
    table = _xlsx_sheet_rows(response.content, sheet_name)
    if not table:
        return []
    header = [h.strip() for h in table[0]]
    now = today()
    rows = []
    for values in table[1:]:
        item = {header[i]: values[i] if i < len(values) else "" for i in range(len(header))}
        effective = parse_date(item.get("Effective Date"))
        if effective and effective < now:
            continue
        name = str(item.get("Company") or "")
        record_id = f"{name}|{item.get('Notice Date')}|{item.get('Effective Date')}|{item.get('County/Parish')}"
        rows.append(
            normalize_row(
                signal,
                name,
                record_id,
                str(item.get("Notice Date") or ""),
                signal_deadline=effective.isoformat() if effective else "",
                extra=item,
            )
        )
        if limit and len(rows) >= limit:
            break
    return rows


PULLERS = {
    "usaspending-awards": pull_usaspending,
    "uk-contracts-finder": pull_uk_contracts,
    "sec-form-d": pull_form_d,
    "sba-7a": pull_sba,
    "sec-iapd-rias": pull_iapd,
    "fdic-banks": pull_fdic,
    "co-new-business": pull_socrata,
    "ny-new-llc": pull_socrata,
    "tx-new-sales-tax-permit": pull_socrata,
    "nih-sbir-sttr": pull_nih,
    "ca-warn": pull_warn,
    "erate-form-470": pull_socrata,
    "nyc-facade-fisp": pull_socrata,
}


def output_fields(signal: dict[str, Any], rows: list[dict[str, Any]]) -> list[str]:
    fields = list(signal.get("output_columns") or [])
    for col in NORMALIZED_COLUMNS:
        if col not in fields:
            fields.append(col)
    if rows:
        for key in rows[0].keys():
            if key not in fields:
                fields.append(key)
    return fields


def main() -> int:
    load_env()
    args = parse_args()
    if args.list:
        print_signal_list()
        return 0
    if not args.signal:
        raise SystemExit("Pass --list or --signal <id>.")
    signal = load_signal(args.signal)
    if args.dry_run:
        dry_run(signal)
        if args.diff:
            print()
            print(
                "Diff note: --diff compares this pull against the previous pull of the SAME signal "
                "so the same event row is not re-processed. It is NOT a dedupe against past cold-email campaigns."
            )
        return 0

    puller = PULLERS.get(signal["id"])
    if puller is None:
        raise SystemExit(f"No puller wired for {signal['id']}")
    print(f"Pulling {signal['id']} from {signal['source_url']}")
    rows = puller(signal, args.limit)
    print(f"Filtered rows: {len(rows)}")

    if args.diff:
        previous_path = Path(args.diff)
        if not previous_path.exists():
            raise SystemExit(f"Previous pull not found: {previous_path}")
        previous = read_csv(previous_path)
        before = len(rows)
        rows = diff_net_new(rows, previous)
        print(
            f"Net-new event rows after --diff: {len(rows)} (from {before}). "
            "This compares the current pull against the previous pull of the SAME signal only. "
            "It is NOT a dedupe against past cold-email campaigns."
        )

    out_dir = ensure_output_dir(signal["id"])
    out_path = Path(args.output) if args.output else out_dir / "filtered.csv"
    write_csv(out_path, rows, output_fields(signal, rows))
    print(f"Wrote {out_path}")
    print("Gate B: student approves the filtered list before domain matching.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
