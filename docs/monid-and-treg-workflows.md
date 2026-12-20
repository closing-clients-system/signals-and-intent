# Monid and Treg Workflows

**CCS Signals and Intent.** How a student's agent uses Monid and Treg alongside the public registries: domain matching, contact enrichment, email fallback, and live intent signals.

Script bridge: `python3 scripts/enrich_domains.py --help`. Default is `--dry-run`. Live Monid or Treg calls need the student's OK and the matching key in `.env`.

Both platforms are catalogs of many third-party data endpoints behind one account. Endpoints, inputs, and prices change, so the agent always **discovers** an endpoint, **inspects** its inputs and price, and only then **runs** it. Do not hardcode provider endpoint paths from memory.

---

## 1. Setup

### Monid

Monid is a data platform with hundreds of scraping, enrichment, social, and search endpoints (people, companies, domains, job posts, social profiles, reviews).

**Option A: MCP (recommended for agents).**

- MCP server URL: `https://mcp.monid.ai/v1` (Streamable HTTP, OAuth sign-in).
- Add it as a custom connector in the agent app, or with the agent's CLI, for example:
  - `claude mcp add --transport http monid https://mcp.monid.ai/v1`
  - `codex mcp add monid --url https://mcp.monid.ai/v1`
- Complete the OAuth sign-in when prompted.
- The MCP tools let the agent discover, inspect, and run data endpoints, check run status, and check the wallet balance.

**Option B: HTTP API (for scripts).**

- Create an API key in the Monid dashboard (API key management). It is shown once.
- Store it as `MONID_API_KEY`. Never print or commit it.
- Base URL `https://api.monid.ai`. All `/v1/*` calls send `Authorization: Bearer $MONID_API_KEY` and JSON bodies.
- Documented routes:
  - `POST /v1/discover`: search for data endpoints by job, for example `{"query": "company email"}`.
  - `POST /v1/inspect`: get one endpoint's input schema, pricing, and docs (`provider` and `endpoint`).
  - `POST /v1/run`: execute an endpoint (`provider`, `endpoint`, `input`).
  - `GET /v1/runs/:runId`: run status and results (runs can be asynchronous; HTTP 202 means accepted).
  - `GET /v1/wallet/balance`: remaining balance.
- HTTP 402 means the wallet balance is too low. Stop and tell the student.

Docs: https://monid.ai/docs/api/overview and https://monid.ai/docs/guide/quickstart-mcp

### Treg

Treg is a catalog of 4,000+ tools across 100+ providers (SEO and SERP data, ad libraries, social profiles, people and company enrichment, email find and verify, web data). One Treg token reaches them all; provider keys stay on Treg's side.

**Option A: MCP.** Connect Treg in the agent app's connector settings. Tools: `catalog_search`, `catalog_get`, `call`, `balance`, `my_tools`. MCP URL: `https://treg.to/mcp/`.

**Option B: CLI.**

```bash
curl -fsSL https://treg.to/install.sh | sh
treg login                      # browser or emailed code
treg catalog search "work email"
treg catalog get treg.people.email.find
```

- For agents and CI, `treg login --token <team-token>`, or give the agent its own token in `TREG_TOKEN`.
- Routed tools (`treg.<capability>`) pick the provider automatically, fall through on a miss, and bill only the answer returned. Useful routed tools:
  - `treg.people.email.find`: find a work email from name plus domain, or a LinkedIn URL.
  - `treg.people.email.verify`: verify an email.
  - `treg.web.search`, `treg.web.extract`, `treg.google.serp.organic`, `treg.google.serp.maps`.
- Add `X-Treg-Route-Verify: true` on an email find to verify the hit in the same call.
- A found email is not a confirmed email. Only a verified result counts.

### Cost control (both)

- Before a loop over many rows, estimate the total and get the student's OK.
- Test on 10 to 30 rows first.
- Cache results by domain so a rerun does not pay twice.
- Report spend in the run report.

---

## 2. Monid playbooks

### 2.1 Domain matching for registry rows

Use when a public registry row has a company name and address but no website (USAspending, SBA 7(a), Form D, state filings, NIH, WARN, NYC façade owners).

1. Skip rows that already carry a website (IAPD `WebAddr`, FDIC `WEBADDR`, E-Rate `website_url`). Normalize those to a bare domain.
2. Discover a company search or enrichment endpoint: `discover` with a query like `"company search"` or `"company domain"`. Inspect it for inputs and price.
3. Run it with the cleaned company name plus city and state.
4. Accept a match only when the name matches closely and the location agrees. Record `domain`, `domain_source`, and `domain_confidence`.
5. Put uncertain matches in `unmatched/` for review. Never guess.

### 2.2 Company enrichment

- Discover a domain-to-company endpoint (`"company firmographics"` or `"domain enrichment"`).
- Pull industry, headcount, location, and description. Use these for qualification and for Play 2 vendor filtering.
- Optional: scrape the homepage and About page (max 3 pages) for qualification context.

### 2.3 People enrichment and contacts

- Discover people search or enrichment endpoints (`"find person"`, `"people search"`, `"work email"`).
- Inputs are usually a name plus company or domain, or a profile URL.
- Use Monid to fill gaps: find the decision maker's name and title when AI Ark returns a company but no contact, or enrich a contact's profile.
- Verify emails before they go on a send list.

### 2.4 Live intent, hiring, and growth signals

Monid's catalog includes job post, social, and web endpoints. Use them to add timing on top of a registry list or to build a signal list of their own:

- **Hiring:** companies posting roles now (for example SDR, operations, safety, or engineering roles). The posted role becomes the personalization.
- **Growth:** companies adding headcount or opening locations, seen in job volume or public profiles.
- **Social and content activity:** recent company or executive posts, useful for checking that a prospect is active.
- **Web changes:** new pages, pricing changes, or new product launches found by scraping.

Output the same normalized columns as registry signals: `company_name_raw`, `company_name_clean`, `domain`, `signal_id`, `signal_date`, `signal_detail`, `source`.

---

## 3. Treg playbooks

### 3.1 Domain matching

- Search the catalog for company search or enrichment (`catalog_search "company domain from name"`).
- Check inputs and price with `catalog_get`.
- Same acceptance rules as Monid 2.1.

### 3.2 Waterfall email fallback

Order of contact sourcing:

1. AI Ark export (default contact source).
2. For contacts with no email, or companies AI Ark did not cover: `treg.people.email.find` with `{first_name, last_name, domain}` or `{full_name, domain}`, with `X-Treg-Route-Verify: true`.
3. Keep only verified emails. Drop `invalid`. Treat `accept_all` as risky and flag it.
4. Never guess pattern emails (`info@` or first.last@) and never present a guess as a result.

### 3.3 Multi-provider intent signals

Search the catalog by the job, then inspect and call:

| Intent type | Catalog search ideas | What to extract |
|---|---|---|
| Job boards and hiring | "job postings", "company jobs" | company, role title, posted date, location |
| Ad libraries | "ad library", "facebook ads", "google ads" | advertiser, active ads, first seen date, ad topic |
| SEO and web | "organic keywords", "backlinks", "traffic" | ranking changes, new pages, traffic trend |
| Web changes | "website extract", "page change" | new product, pricing, careers, or location pages |
| Social signals | "linkedin company posts", "twitter posts" | recent posts, engagement, hiring or funding announcements |
| Reviews | "company reviews" | complaint themes that point to a need |

Normalize every signal to the standard columns, keep the date, and diff against the previous pull to keep net-new signals.

**Combining signals:** a company that appears in a registry signal **and** an intent signal (for example a new federal contractor that is also hiring) is a stronger Play 1 target. Mark it `signal_count`.

---

## 4. Hiring signal to outbound (adapted workflow)

Use this when building a campaign from hiring or intent signals, an AI Ark keyword list, or both.

### 4.1 Decide the list source first

Usually both:

1. **Intent overlay:** companies hiring now (job posts from Monid, Treg, or public job boards). Smaller, higher intent. Personalization can reference the role they posted.
2. **Database or registry:** AI Ark industry keywords plus titles, headcount, and location, or a public registry filtered by size (for example a federal carrier census by fleet size for trucking). Broader.

Keep segments clean: do not mix different business types that need different messages into one list (for example freight brokers into a motor carrier list).

### 4.2 Pull the intent data

Output CSV columns: `company_name_raw`, `company_name_clean` (legal suffixes stripped), `domain`, `job_title`, `source`, `posted_date`.

Keep only recent posts (for example the last 30 days). Diff against the previous pull to keep net-new postings.

### 4.3 Get contacts

- The student pastes company names and domains into AI Ark people search, applies the title list and location filters, and exports.
- Domain match first (Monid or Treg) for rows without a domain.

### 4.4 After the people export

1. Clean the CSV: blank emails out, email column named `email`, duplicates within the file only, true SEGs out. Never dedupe against past campaigns.
2. Optional website scrape: homepage plus About, max 3 pages.
3. **Qualify:** yes or no fit from products, services, description, keywords, and the website scrape. Keep yes only.
4. **Lead info and AI variables:** for example what they are hiring for, taken from the intent CSV, never invented. Generate with OpenRouter `deepseek/deepseek-v4-flash`, reasoning off, JSON mode.
5. **Copy:** exactly 2 steps. Step 2 is `{{firstName}} - bump`. No em dashes. No company-name variable unless needed. Speak to "you" and "your team". Max one question. CTA is a brief intro or sending information.
6. Load the sequencer as a draft. Nothing sends without the student's approval.

Prompts: hand-write 10 to 15 outputs on real rows, get approval, then embed 3 or 4 approved examples in the prompt. Never ship a prompt with no approved examples.

### 4.5 Two-list campaigns

When messaging differs by persona, run two AI Ark searches and two sequences on the same companies with different titles and value props.

Example title lists (phrase or exact match, never word match; skip CEO, President, GM for these personas):

- **Operations / fleet / owner:** Director of Operations, Operations Director, VP of Operations, Vice President of Operations, COO, Chief Operating Officer, Fleet Manager, Director of Fleet, Operations Manager, Owner.
- **Safety / risk:** Safety Director, Director of Safety, Corporate Safety Director, VP of Safety, Vice President of Safety, Safety Manager, Director of Risk, Risk Manager.

---

## 5. Which tool when

| Job | First choice | Fallback |
|---|---|---|
| Signal list | Public registry | Monid or Treg intent endpoints |
| Domain for a registry row | Website in the file, if present | Monid or Treg company search |
| Contacts | AI Ark web export | Monid people endpoints |
| Missing email | Treg `treg.people.email.find` with verify | Monid email endpoints |
| Hiring, ads, web, social intent | Monid or Treg, whichever has the better endpoint and price for the job | Public job boards and careers pages |
