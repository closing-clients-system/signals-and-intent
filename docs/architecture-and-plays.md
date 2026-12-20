# Signals and Intent: Architecture and Plays

**Closing Clients System (CCS).** This repo teaches a student's agent how to find companies at the moment something changes for them (a new contract, a new filing, a new loan, a deadline), turn that into a dated, specific list, and use the list in one of two ways.

The whole repo runs on four ideas:

1. **Public records are the signal.** Government and regulator data is free, dated, and names the company. Most of it refreshes daily, weekly, or monthly.
2. **Timing beats volume.** A company that just won a contract or just filed to raise money is making buying decisions now. The email should say what happened and when.
3. **Two plays from one list.** Pitch the companies on the list (Play 1), or pitch the B2B vendors who sell to those companies and offer them the list (Play 2, the Trojan Horse).
4. **Draft first, always.** Nothing is sent, activated, or loaded into live inboxes without the student's approval.

---

## 1. The two plays

### Play 1: Direct Signal Outbound

**Who gets the email:** the companies experiencing the event (the contract winners, the new filers, the borrowers, the buildings facing a deadline).

**What the email says:** one plain sentence naming the event and its date, one sentence on what that usually means for them, and one question.

**Variables:**

- `signal_event`: a short, dated description of what happened, for example "won a new federal contract that started December 1".
- `signal_deadline`: the date the company has to act by, when the signal has one, for example "February 21, 2027". Leave it blank when there is no deadline. Never invent one.

**Best for:** a student (or their client) who sells directly to the companies on the list. Example: a staffing firm that places workers with federal contractors runs Play 1 on USAspending contract winners.

### Play 2: Trojan Horse (Agency and Vendor Play). Top CCS priority.

**Who gets the email:** not the companies on the signal list. The email goes to the B2B vendors, agencies, consultants, and software companies that sell to those companies.

**What the email says:** the live signal list itself is the opener. Tell the vendor how many of their ideal buyers just had the event, say the list is already pulled and filtered to their niche, and ask if they want the slice that fits their clients.

**Why it works for an agency:**

- The agency proves it can find buyers before it asks for a meeting.
- The list is timely, so the vendor can see the value right away.
- It wins agency clients (the vendors), who then need ongoing outbound.

**Variables:**

- `trojan_horse_hook`: one sentence with the count, the event, the time window, and the slice that fits the vendor, for example "1,110 companies won new federal contracts in the last 30 days, and I pulled them by agency, state, and industry code."
- `signal_deadline` (optional): when the vendors' buyers face a deadline, for example "each bid window closes after 28 days".

**How to build the Play 2 list:**

1. Pick a signal from `public-registries-catalog.md`.
2. Read its **Play 2 vendor niches**.
3. Build an AI Ark people search for those vendor niches (industry keywords, decision-maker titles, US or UK, headcount if useful).
4. Pull a filtered slice of the signal list that matches each vendor niche (by state, industry code, size, or deadline). Keep that slice ready to attach or send when the vendor replies.
5. Write Play 2 copy with `trojan_horse_hook` (see `signal-variables-and-copy.md`).

**Play 2 rules:**

- Offer the list. Do not promise to run the vendor's campaign, and never write "I wrote the campaign" or similar vendor-style lines.
- Be specific: a real count, a real time window, and a real filter.
- Keep the slice small and relevant (for example one state or one industry), so it looks hand-picked.

---

## 2. Signal sources

| Source | What it gives | Where documented |
|---|---|---|
| Public registries (10 core signals) | Dated government and regulator records: contracts, filings, loans, registrations, grants, layoff notices, bid requests | `public-registries-catalog.md` |
| Deadlines calendar | Dated regulatory and filing deadlines, with send windows and vendor niches | `deadlines-calendar.csv` |
| Monid | People and company enrichment, domain matching, job, social, and web data endpoints | `monid-and-treg-workflows.md` |
| Treg | Domain matching, routed waterfall email find and verify, job boards, ad libraries, SEO and web data | `monid-and-treg-workflows.md` |
| Hiring signals | Companies posting jobs now (job boards, careers pages) | `monid-and-treg-workflows.md`, section 4 |

---

## 3. End-to-end flow

Every signal campaign follows the same eight steps. Do them in order.

### Step 1. Pull the signal

- Pick the signal (weekly: run the deadlines calendar check in section 5 first).
- Download the public file or call the public API listed in `public-registries-catalog.md`.
- Or pull a Monid or Treg intent signal (hiring, ads, web changes, social activity).
- Save the raw pull to `output/<signal_id>/<pull_date>/raw/`. Keep the pull date; it goes into the copy later.

### Step 2. Filter and diff net-new rows

- Apply the signal's filter rules (amount, date window, status, size tier, entity type).
- Normalize one row per company: `company_name_raw`, `company_name_clean` (legal suffixes stripped), `domain` (if the source has a website), `signal_id`, `signal_date`, `signal_deadline`, `source_url`, `source_record_id`.
- **Diff against the previous pull of the same signal** to keep only net-new rows (new contract awards, new filings, newly posted notices). This is a diff of the source data between pulls, so the same company is not emailed twice about the same event.
- This diff is **not** a dedupe against past campaigns. See Step 5.

### Step 3. Domain match

Many registry rows have a company name and address but no website.

- Use the website already in the file when there is one (IAPD `WebAddr`, FDIC `WEBADDR`, E-Rate `website_url`).
- Otherwise match the company name plus city and state to a domain with Monid or Treg (company search or enrichment endpoints). See `monid-and-treg-workflows.md`.
- Never guess a domain. If no confident match, keep the row in `unmatched/` for manual review.

### Step 4. Contact pull

- **Play 1:** find decision makers at the signal companies. Paste the domains into AI Ark people search with the right titles, and export the CSV.
- **Play 2:** find decision makers at the vendor companies in the Play 2 niches (founders, owners, heads of sales, heads of growth, managing partners).
- **Fallback:** when AI Ark has no email for a contact, use the Treg routed email finder (`treg.people.email.find`) and verify the result before it goes on a list.
- Do not run paid AI Ark API exports unless the student asks. The default is the AI Ark web export.

### Step 5. Clean

Remove only:

1. Rows with a blank email.
2. Duplicate emails **within the current CSV**.
3. Blocklisted emails or domains.
4. Leads behind a **true secure email gateway (SEG)**: Mimecast, Proofpoint, Barracuda, Cisco IronPort, and similar. Check MX records.

Keep leads on any other provider, including non-Google and non-Microsoft providers.

**Never dedupe against past campaigns, earlier batches, or master lists.** A company that was emailed before can be emailed again about a new signal.

### Step 6. Generate dated signal variables

Use **OpenRouter, model `deepseek/deepseek-v4-flash`, reasoning off, JSON mode**.

- Input per row: the cleaned signal fields (event type, dates, amounts, agency or buyer, state, deadline).
- Output: `signal_event`, `signal_deadline`, and for Play 2 `trojan_horse_hook`.
- Variables come only from the source row. The model never invents dates, amounts, or events.
- Pilot 5 rows first (`python3 scripts/generate_signal_vars.py --limit 5`), read every rendered line, fix the prompt, then run the full list. Spot-check 30 more after the bulk run.
- Prompts: `signal-variables-and-copy.md`, `prompts/signal_variables.md`, `prompts/trojan_horse_hook.md`.

### Step 7. Write CCS-style copy

- Exactly 2 steps. Step 2 is one line: `{{firstName}} - bump`.
- Spoken coworker tone, clear to a baby boomer or Gen X business owner.
- No em dashes. No "quick call". No "right now". No "at no cost". No "Hey", "Hi", or "Hello" opener.
- Max one question. CTA is a brief intro or sending the list or information.
- No vendor-style phrasing like "I wrote the campaign", "we handle introductions", or "your team just shows up".
- Add light spintax after the copy is approved.
- Review one variant at a time with the student.

### Step 8. Load as drafts only

- Load approved copy and the cleaned list into Smartlead, PlusVibe, or Instantly as a **draft or paused campaign**.
- **Never activate a campaign and never touch sending inboxes.** The student reviews and launches.
- Confirm API field names against each sequencer's current docs before loading.

---

## 4. Folder layout

```
signals-and-intent/
  README.md                     student guide
  AGENTS.md / CLAUDE.md         instructions for the student's agent
  docs/
    architecture-and-plays.md
    public-registries-catalog.md
    monid-and-treg-workflows.md
    signal-variables-and-copy.md
  data/
    deadlines-calendar.csv
  signals/                      one YAML config per signal
  prompts/                      OpenRouter prompts
  scripts/
    check_deadlines.py          weekly "what to run now"
    pull_signal.py              pull, filter, and --diff any YAML signal
    enrich_domains.py           Monid / Treg domain match, Treg email fallback, SEG clean
    generate_signal_vars.py     OpenRouter deepseek/deepseek-v4-flash
    lint_signal_copy.py         CCS copy rules
  samples/
    sample-signal-rows.csv
  output/<signal_id>/<pull_date>/
```

## 5. Weekly calendar check

Once a week the student's agent:

1. Reads `data/deadlines-calendar.csv` with `python3 scripts/check_deadlines.py`.
2. Keeps rows whose `recommended_send_start` is within the next 21 days, or whose window is open today, and drops rows whose deadline has passed.
3. For rolling signals (contracts, filings, new businesses), notes the refresh cadence and suggests a fresh pull.
4. Recommends 1 to 3 signals to run this week, each with the play (Play 2 first unless the student sells directly to the list), the audience, and the vendor niches.
5. Waits for the student's pick before pulling or spending credits.

## 6. Environment variables

| Variable | Used for |
|---|---|
| `OPENROUTER_API_KEY` | Signal variable generation and copy drafts |
| `MONID_API_KEY` | Monid HTTP API (or connect the Monid MCP server with OAuth instead) |
| `TREG_TOKEN` | Treg CLI or MCP calls |
| `AI_ARK_API_KEY` | Optional. Only for low-volume lookups the student approves |
| `SMARTLEAD_API_KEY`, `PLUSVIBE_API_KEY`, `INSTANTLY_API_KEY` | Draft campaign loads |

Never print, log, or commit key values. Read them from the environment only.

## 7. Approval gates

- **Gate A:** the student picks the signal and the play.
- **Gate B:** the student approves the filtered signal list and the matched domains (spot-check 30).
- **Gate C:** the student approves the cleaned contact list and 30 rendered variable samples.
- **Gate D:** the student approves the locked copy.
- **Gate E:** the student launches the draft campaign in the sequencer. The agent never does.
