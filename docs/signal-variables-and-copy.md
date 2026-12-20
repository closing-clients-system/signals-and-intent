# Signal Variables and Copy

**CCS Signals and Intent.** How to turn raw signal rows into dated variables, and how to write Play 1 and Play 2 emails in the CCS voice.

All generation runs on **OpenRouter, model `deepseek/deepseek-v4-flash`, reasoning off, JSON mode**, unless the student picks OpenAI.

---

## 1. LLM call settings

```json
{
  "model": "deepseek/deepseek-v4-flash",
  "messages": [
    {"role": "system", "content": "<prompt>"},
    {"role": "user", "content": "<row inputs as JSON>"}
  ],
  "response_format": {"type": "json_object"},
  "reasoning": {"enabled": false},
  "temperature": 0.2
}
```

- Endpoint: `POST https://openrouter.ai/api/v1/chat/completions`, header `Authorization: Bearer $OPENROUTER_API_KEY`.
- Validate the JSON. On invalid JSON, retry once, then flag the row.
- Cache by `source_record_id` and prompt version so a rerun does not bill the same row twice.
- On an auth or quota error, stop and report. Do not switch providers silently.

## 2. Variable definitions

| Variable | Used in | Meaning | Rules |
|---|---|---|---|
| `signal_event` | Play 1 | Short dated phrase describing what happened, written to fit mid-sentence | Lowercase start unless it begins with a proper noun. Include the date or month when the row has one. No amounts unless the row has them |
| `signal_date` | Both | The event date, formatted "December 1" or "December 1, 2026" | From the row only |
| `signal_deadline` | Both | The date the company must act by | Blank if the signal has no deadline. Never invent |
| `signal_detail` | Optional | One extra fact: agency, buyer, state, industry, service requested | From the row only |
| `trojan_horse_hook` | Play 2 | One or two sentences for the vendor: count, event, time window, and the slice that fits them | Counts come from the filtered pull. Name the slice (state, industry, size) |

## 3. Prompt: Play 1 signal variables (per row)

**System prompt:**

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

**User message:** the row as JSON with `signal_id` and the cleaned source fields.

## 4. Prompt: signal_deadline (per row, deadline signals only)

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

Compute dates in code where possible (for example filing date plus 120 days) and use the model only for formatting.

## 5. Prompt: trojan_horse_hook (Play 2, per vendor or per vendor niche)

**System prompt:**

```
You write one short hook for a cold email to a B2B vendor, offering them a filtered slice of a live public-record list of their ideal buyers.
Use ONLY the facts given. Never invent counts, dates, or slices.

Return JSON only: {"trojan_horse_hook": ""}

Rules:
- One or two sentences. Plain, spoken tone.
- Include the real count, the event, and the time window.
- Mention the slice that fits the vendor (state, industry, size, or deadline) when given.
- Do not say "I wrote the campaign", "at no cost", "free", "right now", or "quick call".
- No em dashes. No question marks (the email's question comes later).

Examples:
Input: {"signal_id":"usaspending_awards","count":1110,"window":"the last 30 days","slice":"by agency, state, and industry code","vendor_niche":"GovCon staffing"}
Output: {"trojan_horse_hook":"1,110 companies won new federal contracts in the last 30 days, and I pulled them by agency, state, and industry code."}

Input: {"signal_id":"sec_iapd_rias","count":10090,"slice":"with websites, managing $100M to $1B","vendor_niche":"compliance consulting"}
Output: {"trojan_horse_hook":"The SEC's latest adviser file lists 10,090 mid-market RIAs managing $100M to $1B, and I pulled the ones with websites."}

Input: {"signal_id":"nyc_facade_fisp","count":4328,"deadline":"February 21, 2027","slice":"by borough","vendor_niche":"facade engineering"}
Output: {"trojan_horse_hook":"4,328 NYC buildings still have no facade report on file for this cycle, and the deadline is February 21, 2027. I pulled the owners by borough."}
```

## 6. QA loop

1. Pilot 5 rows first (`python3 scripts/generate_signal_vars.py --limit 5`), then 30 random rows before the full list.
2. Render each variable into the draft templates.
3. Read every line out loud. Fix the prompt for blanks, awkward phrasing, wrong dates, or invented facts.
4. Run the full list, then spot-check 30 more.
5. Show the student 10 rendered examples for approval (Gate C).

---

## 7. Copy rules (CCS voice)

- Spoken coworker note. Clear to a baby boomer or Gen X business owner. Every line must make sense on its own.
- Exactly 2 steps. Step 2: `{{firstName}} - bump`.
- No em dashes. No "quick call", "short call", "a few minutes". No "right now". No "at no cost" or "free" unless the student approves an offer that is actually free.
- No "Hey", "Hi", or "Hello" opener. Start with `{{firstName}},`.
- Max one question. CTA is a brief intro or sending the list or information.
- Never position the sender as a lead vendor with lines like "we handle introductions" or "your team just shows up to the meetings".
- Never write vendor-style lines like "I wrote the campaign".
- Lead with the outcome or the event as a direct statement or question. No storytelling openers.
- Light spintax only after approval. Do not spintax variables.
- Sign off with the sender's first name.

---

## 8. Play 1 examples (direct signal outbound)

Show one variant at a time when reviewing with the student: template, then filled in.

### 8.1 Federal contract winners (staffing firm selling to contractors)

Template:

{{firstName}},

Congrats on {{signal_event}}.

New federal work usually means new hires and new subcontractors in the first couple of months, and finding cleared or skilled people on short notice can slow delivery down.

We place skilled staff for federal contractors so the work starts on schedule.

Would it help if I sent over how we staffed a similar contract?

{{sender_first_name}}

Filled in:

Dana,

Congrats on the new Department of Veterans Affairs contract that started December 1.

New federal work usually means new hires and new subcontractors in the first couple of months, and finding cleared or skilled people on short notice can slow delivery down.

We place skilled staff for federal contractors so the work starts on schedule.

Would it help if I sent over how we staffed a similar contract?

Alex

### 8.2 New York LLCs and the 120-day publication deadline (legal publishing service)

Template:

{{firstName}},

Saw {{signal_event}}.

New York requires every new LLC to publish its formation notice for six weeks in two newspapers by {{signal_deadline}}, or its authority to do business in the state is suspended.

We handle the notices, the affidavits, and the Certificate of Publication filing from start to finish.

Is that already taken care of, or would you like the details?

{{sender_first_name}}

Filled in:

Priya,

Saw your New York LLC filing on December 3.

New York requires every new LLC to publish its formation notice for six weeks in two newspapers by April 2, 2027, or its authority to do business in the state is suspended.

We handle the notices, the affidavits, and the Certificate of Publication filing from start to finish.

Is that already taken care of, or would you like the details?

Alex

### 8.3 NIH SBIR/STTR grant winners (regulatory consultant)

Template:

{{firstName}},

Congrats on {{signal_event}}.

After an award, teams often have to line up study plans, lab work, and regulatory paperwork at the same time, while the grant clock is running.

We help small biotech companies plan their FDA path so the grant money goes toward the studies that matter.

Would you be open to a brief intro to see if it fits your program?

{{sender_first_name}}

### 8.4 NYC façade deadline (façade engineering firm, Play 2 example signal used as Play 1)

Template:

{{firstName}},

The city still shows no facade report filed this cycle for {{signal_detail}}, and the deadline is {{signal_deadline}}.

After that date, late filings cost $1,000 a month, and buildings flagged for repairs last cycle have to be filed as unsafe if the repairs were not done.

We handle the inspection, the filing, and the repair plan on one timeline.

Would it help if I sent over a quote for the inspection?

{{sender_first_name}}

---

## 9. Play 2 examples (Trojan Horse, top CCS priority)

The recipient is a vendor who sells to the companies on the signal list. The offer is a filtered slice of that list.

### 9.1 GovCon staffing firms (USAspending winners)

Template:

{{firstName}},

{{trojan_horse_hook}}

Every one of them has to start delivering, which usually means hiring and subcontracting in the first couple of months.

Would it be useful if I sent you the ones in the agencies and states your recruiters cover?

{{sender_first_name}}

Filled in:

Marcus,

1,110 companies won new federal contracts in the last 30 days, and I pulled them by agency, state, and industry code.

Every one of them has to start delivering, which usually means hiring and subcontracting in the first couple of months.

Would it be useful if I sent you the ones in the agencies and states your recruiters cover?

Alex

### 9.2 Compliance consultants (mid-market RIAs from IAPD)

Template:

{{firstName}},

{{trojan_horse_hook}}

Firms that size usually bring in outside compliance help as they add clients and staff, so the list gives your team a clear group to reach.

Want me to send over the RIAs in the states you work in?

{{sender_first_name}}

Filled in:

Karen,

The SEC's latest adviser file lists 10,090 mid-market RIAs managing $100M to $1B, and I pulled the ones with websites.

Firms that size usually bring in outside compliance help as they add clients and staff, so the list gives your team a clear group to reach.

Want me to send over the RIAs in the states you work in?

Alex

### 9.3 Façade engineers (NYC deadline)

Template:

{{firstName}},

{{trojan_horse_hook}}

After the deadline, late filings cost owners $1,000 a month, so many of them will be looking for an inspector in the next few weeks.

Would it help if I sent you the buildings in the boroughs you cover?

{{sender_first_name}}

Filled in:

Tom,

4,328 NYC buildings still have no facade report on file for this cycle, and the deadline is February 21, 2027. I pulled the owners by borough.

After the deadline, late filings cost owners $1,000 a month, so many of them will be looking for an inspector in the next few weeks.

Would it help if I sent you the buildings in the boroughs you cover?

Alex

### 9.4 E-Rate vendors (open school and library bid windows)

Template:

{{firstName}},

{{trojan_horse_hook}}

Each request stays open for bids for at least 28 days, and the schools list the contact and what they want to buy.

Want me to send the open requests in your states that match what you sell?

{{sender_first_name}}

### 9.5 Bookkeepers (Texas new sales tax permits)

Template:

{{firstName}},

{{trojan_horse_hook}}

Each one has to file a sales tax return every period, even with no sales, and a late report carries a $50 penalty.

Would it be useful if I sent you the new businesses in the cities you serve?

{{sender_first_name}}

### 9.6 Step 2 (both plays)

{{firstName}} - bump

---

## 10. Copy lint (before review)

Reject any variant with:

- An em dash or en dash.
- "quick call", "short call", "quick chat", "a few minutes".
- "right now".
- "at no cost" or "free" (unless approved).
- "Hey", "Hi", or "Hello" as the first word.
- "I wrote the campaign", "we handle introductions", "your team just shows up".
- More than one question.
- An unresolved variable, or a variable with no column.
- A date, count, or amount that is not in the source data.
