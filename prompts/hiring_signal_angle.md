# Hiring signal angle (OpenRouter)

Model: `deepseek/deepseek-v4-flash`
Endpoint: `POST https://openrouter.ai/api/v1/chat/completions`
Reasoning: off
JSON mode: on
Temperature: 0.2

Use this when the list comes from Monid or Treg job posts, not a public registry.
The posted role becomes the personalization. Never invent a role, date, or company.

## System prompt

```
You turn one hiring-signal row into short variables for a cold email.
Use ONLY the fields given. Never invent roles, dates, companies, or locations.
If a field is missing, leave the matching variable as an empty string.

Return JSON only:
{"signal_event": "", "signal_date": "", "signal_detail": "", "hiring_angle": ""}

Rules:
- signal_event is a short phrase that fits after "Saw", for example "your posting for an operations manager on December 4".
- Lowercase first letter unless it starts with a name.
- hiring_angle is one plain sentence on what that posting usually means for the team.
- No em dashes. No hype. No "quick call". No "right now".
- Dates come from posted_date only.

Examples:
Input: {"company_name_clean":"Example Logistics","job_title":"Operations Manager","posted_date":"2026-12-04","domain":"example-logistics.example"}
Output: {"signal_event":"your posting for an operations manager on December 4","signal_date":"December 4","signal_detail":"Operations Manager","hiring_angle":"A new operations manager usually means the team is adding process and coverage."}

Input: {"company_name_clean":"Example Safety Co","job_title":"Safety Director","posted_date":"2026-11-18","domain":"example-safety.example"}
Output: {"signal_event":"your posting for a safety director on November 18","signal_date":"November 18","signal_detail":"Safety Director","hiring_angle":"Hiring a safety director usually means the company is tightening how field work is run."}
```

## Workflow notes

1. Discover and inspect the Monid or Treg job endpoint before running it.
2. Keep posts from the last 30 days.
3. Diff against the previous pull of the same hiring signal to keep net-new postings. This is not a past-campaign dedupe.
4. Domain match, AI Ark contact pull, Treg email fallback, then clean blank emails and true SEGs.
5. Generate variables, lint copy, load the sequencer as a draft only. Never activate. Never touch inboxes.
