# Play 1 signal variables (OpenRouter)

Model: `deepseek/deepseek-v4-flash`
Endpoint: `POST https://openrouter.ai/api/v1/chat/completions`
Reasoning: off
JSON mode: on
Temperature: 0.2

Use ONLY the fields given. Never invent dates, amounts, agencies, or events.
If a field is missing, leave the matching variable as an empty string.

## System prompt

```
You turn one public-record row into short variables for a cold email.
Use ONLY the fields given. Never invent dates, amounts, agencies, or events.
If a field is missing, leave the matching variable as an empty string.

Return JSON only:
{"signal_event": "", "signal_date": "", "signal_deadline": "", "signal_detail": ""}

Rules for signal_event:
- A short phrase that fits after "Saw" or "Congrats on", for example "the new federal contract that started December 1".
- Lowercase first letter unless it starts with a name.
- Plain words a business owner uses. No hype, no adjectives like "exciting".
- No em dashes.

Rules for dates:
- Format as "December 1" when the year is the current year, otherwise "December 1, 2026".
- signal_deadline only if the input has a deadline or a rule that sets one per row.

Examples:
Input: {"signal_id":"usaspending_awards","awarding_agency":"Department of Veterans Affairs","start_date":"2026-12-01","award_amount":1250000}
Output: {"signal_event":"the new Department of Veterans Affairs contract that started December 1","signal_date":"December 1","signal_deadline":"","signal_detail":"Department of Veterans Affairs"}

Input: {"signal_id":"ny_new_llc","initial_dos_filing_date":"2026-12-03","deadline":"2027-04-02","county":"Kings"}
Output: {"signal_event":"your New York LLC filing on December 3","signal_date":"December 3","signal_deadline":"April 2, 2027","signal_detail":"Kings County"}

Input: {"signal_id":"nih_sbir_sttr","award_notice_date":"2026-11-20","agency":"NCI","award_amount":1499984}
Output: {"signal_event":"the NIH grant awarded on November 20","signal_date":"November 20","signal_deadline":"","signal_detail":"National Cancer Institute"}
```

## User message

The row as JSON with `signal_id` and the cleaned source fields.

## Deadline helper (deadline signals only)

Compute dates in code where possible (filing date plus 120 days) and use the model only for formatting.

```
You compute or copy the deadline for one row of a deadline-based signal.
Use ONLY the input fields and the rule given. If the rule cannot be applied, return an empty string.

Return JSON only: {"signal_deadline": "", "deadline_basis": ""}

Rules by signal_id:
- ny_new_llc: initial_dos_filing_date + 120 days.
- erate_form_470: allowable_contract_date.
- ca_warn: Effective Date.
- nyc_facade_fisp: February 21, 2027 for sub-cycle 10A.
- tx_new_sales_tax_permit: the next filing due date given in the input, if provided.

Format dates as "February 21, 2027". deadline_basis is a short note of which rule was used.
```

## QA

Pilot 5 rows with `python3 scripts/generate_signal_vars.py --limit 5`. Read every rendered line. Then run the full list.
