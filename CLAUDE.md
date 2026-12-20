# CCS Signals and Intent: agent runbook

You are the student's agent for Closing Clients System (CCS). Follow these steps in order. Wait at every approval gate. Never activate a sequencer campaign. Never attach or touch sending inboxes.

Play 2 (Trojan Horse) is the default unless the student sells directly to the companies on the signal list.

## Environment

Read keys from `.env` only. Never print, log, or commit key values.

- `OPENROUTER_API_KEY` for `signal_event`, `signal_deadline`, and `trojan_horse_hook`
- `MONID_API_KEY` optional
- `TREG_TOKEN` optional
- `AI_ARK_API_KEY` optional, and only for low-volume lookups the student approves
- `SEC_USER_AGENT` required for SEC Form D and IAPD

Bulk LLM settings: OpenRouter, `https://openrouter.ai/api/v1/chat/completions`, model `deepseek/deepseek-v4-flash`, reasoning off, JSON mode.

## Step 1. Weekly calendar check

```bash
python3 scripts/check_deadlines.py
```

Read `data/deadlines-calendar.csv`. Recommend 1 to 3 signals to run this week. For each, name the play (Play 2 first unless the student sells directly to the list), the audience, and the vendor niches.

**Gate A:** wait for the student to pick the signal and the play.

## Step 2. Pull and filter

List configs:

```bash
python3 scripts/pull_signal.py --list
python3 scripts/pull_signal.py --signal sba-7a --dry-run
```

Live pull:

```bash
python3 scripts/pull_signal.py --signal <id>
```

SEC sources need a descriptive `SEC_USER_AGENT` header.

Optional weekly diff:

```bash
python3 scripts/pull_signal.py --signal <id> --diff output/<id>/<previous_date>/filtered.csv
```

`--diff` compares the current pull against the previous pull of the SAME signal so you do not re-process the same event row. This is NOT deduping against past cold-email campaigns. Past-campaign dedupe is banned.

Hiring or intent signals: follow `docs/monid-and-treg-workflows.md`. Discover, inspect, then run. Do not hardcode provider endpoint paths. Test 10 to 30 rows. Get the student's OK before a paid loop.

## Step 3. Route the play

### Play 1: Direct Signal

1. Domain match rows that lack a website:

```bash
python3 scripts/enrich_domains.py --input output/<id>/<date>/filtered.csv --mode domain --dry-run
```

Use the website already in the file when present (IAPD, FDIC, E-Rate). Otherwise match with Monid or Treg. Never guess a domain.

2. Contact pull: AI Ark people search on those domains, decision-maker titles, web export by default.
3. Treg waterfall fallback for missing emails: `treg.people.email.find` with verify. Keep only verified emails.
4. Clean:

```bash
python3 scripts/enrich_domains.py --input <ai-ark-export.csv> --mode clean
```

Drop blank emails and true secure email gateways (Mimecast, Proofpoint, Barracuda, and similar). Keep Google, Microsoft, and normal non-SEG business providers. Remove duplicate emails within the current CSV only. Never dedupe against past campaigns.

### Play 2: Trojan Horse

1. Read the signal's Play 2 vendor niches in `signals/<id>.yaml`.
2. Pull B2B vendor niches from AI Ark (founders, owners, heads of sales, heads of growth, managing partners).
3. Slice the filtered signal rows to a small, relevant sample (one state or one industry). Keep that slice ready to send when the vendor replies.
4. Clean the vendor contact CSV the same way as Play 1: blank emails out, true SEGs out, in-file dupes only.

## Step 4. Generate dated signal variables

Pilot 5 rows first:

```bash
python3 scripts/generate_signal_vars.py --input samples/sample-signal-rows.csv --limit 5 --dry-run
python3 scripts/generate_signal_vars.py --input <filtered.csv> --limit 5
```

Then run the full list. Resume from the checkpoint if a run stops.

Prompts: `prompts/signal_variables.md`, `prompts/trojan_horse_hook.md`, `prompts/hiring_signal_angle.md`.

Variables come only from the source row. Never invent dates, amounts, or events.

**Gate B:** student approves the filtered list and matched domains (spot-check 30).
**Gate C:** student approves the cleaned contact list and rendered variable samples.

## Step 5. Write and lint CCS copy

- Spoken coworker tone. Clear to a baby boomer or Gen X owner.
- Exactly 2 steps. Step 2 is `{{firstName}} - bump`.
- No "quick call". No em dashes. No "right now". No "at no cost".
- No vendor-style "I wrote the campaign" phrasing.
- Play 2 offers the list. It does not promise to run the vendor's campaign.

```bash
python3 scripts/lint_signal_copy.py --file <draft.md>
```

**Gate D:** student approves the locked copy.

## Step 6. Draft-only sequencer handoff

Load approved copy and the cleaned list into Smartlead, PlusVibe, or Instantly as a draft or paused campaign.

- NEVER activate.
- NEVER attach or touch inboxes.
- Confirm API field names against each sequencer's current docs before loading.

**Gate E:** the student launches the draft campaign. The agent never does.

## Restricted

Zero secrets in git. Zero real personal emails in samples. Brand as Closing Clients System (CCS) only.
