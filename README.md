# Closing Clients System: Signals and Intent

This repository is the Closing Clients System (CCS) playbook for finding companies at the moment something changes for them, turning that into a dated list, and using the list in one of two ways.

Public records are the signal. Timing beats volume. Draft first, always.

## 1. Play 1 vs Play 2

**Play 1: Direct Signal.** Email the companies on the list: the contract winners, the new filers, the borrowers, the buildings facing a deadline. The email names the event and the date, says what that usually means, and asks one question.

**Play 2: Trojan Horse (Agency and Vendor Play). Top CCS priority.** Skip the raw list as the audience. Pull the B2B vendors, agencies, consultants, and software companies who sell to those companies from AI Ark. Open with a filtered slice of the live signal list: a real count, a real time window, and a real filter. Ask if they want the slice that fits their clients.

Play 2 wins agency clients. The vendor sees that you can find their buyers before you ask for a meeting. Offer the list. Do not promise to run their campaign, and never write "I wrote the campaign."

Use Play 1 when the student (or their client) sells directly to the companies on the list. Use Play 2 when the goal is to win the vendors who sell to those companies.

## 2. Signals in this repo

Ten core public-registry families, plus the NYC facade Play 2 example:

| Signal id | What it is |
|---|---|
| `usaspending-awards` | New US federal contract awards |
| `uk-contracts-finder` | UK public contract award notices |
| `sec-form-d` | SEC Form D initial filings (private raises) |
| `sba-7a` | SBA 7(a) loans of $500K+ to established businesses |
| `sec-iapd-rias` | SEC investment advisers, $100M to $1B AUM |
| `fdic-banks` | FDIC insured banks, $100M to $1B assets |
| `co-new-business` | Colorado new business filings |
| `ny-new-llc` | New York new LLCs and the 120-day publication rule |
| `tx-new-sales-tax-permit` | Texas new sales tax permits |
| `nih-sbir-sttr` | NIH SBIR/STTR research grants |
| `ca-warn` | California WARN layoff notices |
| `erate-form-470` | E-Rate school and library bid requests |
| `nyc-facade-fisp` | NYC facade inspection deadline (Play 2 model campaign) |

Colorado, New York, and Texas sit under the state new-business family and each have their own YAML config so a student can pull one state at a time.

Full URLs, filters, and verified columns: [docs/public-registries-catalog.md](docs/public-registries-catalog.md).

Hiring, ads, web, and social intent come from Monid and Treg. Setup, domain matching, email fallback, and the hiring workflow: [docs/monid-and-treg-workflows.md](docs/monid-and-treg-workflows.md).

Weekly timing: [data/deadlines-calendar.csv](data/deadlines-calendar.csv).

## 3. Five-minute setup

```bash
cp .env.example .env
```

Set `OPENROUTER_API_KEY` in `.env`. Optional: `MONID_API_KEY`, `TREG_TOKEN`, `AI_ARK_API_KEY`. SEC pulls also need `SEC_USER_AGENT` with the student's own contact string.

```bash
python3 -m pip install -r requirements.txt
```

Never commit `.env`. Never print key values.

## 4. Quickstart

```bash
python3 scripts/check_deadlines.py
python3 scripts/pull_signal.py --list
python3 scripts/pull_signal.py --signal sba-7a --dry-run
python3 scripts/generate_signal_vars.py --input samples/sample-signal-rows.csv --dry-run
python3 scripts/lint_signal_copy.py --file samples/sample-copy-drafts.md
```

`--diff previous.csv` keeps net-new event rows versus the previous pull of the **same** signal. That is not a dedupe against past cold-email campaigns. Past-campaign dedupe is banned.

Sequencer uploads are always draft-only. NEVER activate a campaign. NEVER attach or touch inboxes.

### Hand this repo to an AI agent

Paste this one line into Cursor, Claude Code, or Grok Bot:

```
Read AGENTS.md and run the CCS weekly signal workflow: check deadlines, wait for my pick, then pull, filter, and draft Play 2 Trojan Horse copy. Never activate a sequencer campaign.
```

## Agent runbook

Students and agents follow [AGENTS.md](AGENTS.md) (same text as [CLAUDE.md](CLAUDE.md)).

## Docs

- [docs/architecture-and-plays.md](docs/architecture-and-plays.md)
- [docs/public-registries-catalog.md](docs/public-registries-catalog.md)
- [docs/monid-and-treg-workflows.md](docs/monid-and-treg-workflows.md)
- [docs/signal-variables-and-copy.md](docs/signal-variables-and-copy.md)

## Copy rules (short)

Spoken coworker tone. Clear to a baby boomer or Gen X owner. Exactly 2 steps. Step 2 is `{{firstName}} - bump`. No "quick call". No em dashes. No "right now". No "at no cost". No vendor-style "I wrote the campaign" phrasing.

Bulk LLM steps use OpenRouter, model `deepseek/deepseek-v4-flash`, reasoning off, JSON mode.
