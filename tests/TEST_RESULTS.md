# Test results

## 1. Agent 1 logic test: `node tests/simulate_pipeline.js` (6 Dec 2026)
19/19 checks pass:
- duplicate links removed; invented and unsourced signals dropped;
- scores clamped and capped without evidence; total recomputed in code;
- Hot/Warm routed to writing, Cold skipped;
- bad outreach flagged (filler phrase, hype word, company not named, unverified number);
- broken AI output handled; HubSpot payload built;
- account list holds 20 companies and runs the best 5 first.

Two checks were added after the first live run showed two AI mistakes:
- **Wrong contact:** the AI picked "Project Manager", a role the company was hiring for, as the person to email. Code now keeps buyer roles only (Founder, CEO, Head of Delivery, Practice Head, COO) and defaults to Founder / CEO + Head of Delivery.
- **Invented facts:** the AI wrote "6-day pilot" in a subject line and "LinkedIn post 2024-07-15" in the brief. Neither was in the research. The quality check now scans subject lines, all 3 emails, the LinkedIn note and the brief. Any number or date not in the research or Lab0's facts marks the row `needs_review`, and that row is not pushed to HubSpot. The prompts also forbid inventing dates, numbers or pilot lengths.

## 2. Agent 2 logic test: `node tests/simulate_followup.js` (6 Dec 2026)
9/9 checks pass:
- new Hot account gets email 1; day-3 account gets email 2 with its text; missed step flagged overdue;
- Cold rows and needs_review rows handled correctly;
- stale HubSpot deal added; list sorted Hot first; an empty day still writes a "nothing due" row.

## 3. Import test
Both workflows import cleanly into n8n 2.50.7.

## 4. Earlier full run against a fake API server (5 Dec 2026)
Agent 1 ran 3 accounts end to end inside real n8n against `tests/mock_apis.py`: 26 nodes, 0 errors, guardrail fired on an invented signal.

## 5. Later live runs on the real server (6 Dec 2026, 20:15 to 21:00 IST)
Same five SIs, after the stricter check. Writing ran on `gpt-oss-20b` because `gpt-oss-120b` had used most of its free daily limit.

| Company | Tier | Score | Status |
|---|---|---|---|
| SAVIC Technologies | Hot | 73 | ready_for_review, pushed to HubSpot |
| CloudFronts | Warm | 66 | needs_review |
| Conneqtion Group | Warm | 63 | ready_for_review, existing deal updated |
| Alphavima Technologies | Warm | 54 | ready_for_review, pushed to HubSpot |
| LeadSquared (vendor) | Hot | 80 | ready_for_review, pushed to HubSpot |

- **No duplicate deals:** Conneqtion's deal (created 13:10) was updated at 15:19 UTC instead of a new one being made. The one older duplicate is from before the fix.
- **No duplicate rows:** the Sheet updates the row for a company that already exists.
- **What the check caught:** invented maths from the smaller model ("frees 20%", "5x faster") and a made-up link ("lab0.com/whitepaper") in CloudFronts email 3.
- **One false alarm, now fixed:** the check read the "0" in "Lab0" as a number, so "Lab0's AI drafts these, freeing your consultants" looked like an invented result. Numbers now count only when they stand alone.
- Both fixes have tests, and the live workflow code was confirmed identical to the tested code (same length and checksum) after saving.

## 6. Live run on the real server (6 Dec 2026, 18:40 IST)
Real Tavily, Groq, Google Sheets and HubSpot. Five companies, best seed fits first:

| Company | Tier | Score | Status |
|---|---|---|---|
| Conneqtion Group | Warm | 61 | ready_for_review |
| Applexus Technologies | Warm | 60 | needs_review |
| CloudFronts | Warm | 58 | ready_for_review |
| Alphavima Technologies | Warm | 54 | needs_review |
| SAVIC Technologies | Warm | 50 | needs_review (email 1 did not name the company) |

- 5 rows landed in the Google Sheet (tab Sheet1).
- 2 HubSpot deals were created for the rows that passed, and checked through the HubSpot API.
- The Daily Follow-up Agent then ran and wrote today's actions to the Daily Actions tab.
- The live dashboard rendered from that data.

What the live run taught, honestly:
- **Scores came out lower than the hand-researched seed** (seed 70 to 85, live 50 to 61). Live search did not find dated-deadline evidence or headcount, so the code capped those scores. The guardrail is doing its job; tiers will rise when the research finds that evidence.
- **Two mistakes passed the old check:** CloudFronts email 2 claimed "a pilot showed a 10-day reduction", and Conneqtion email 1 said "Oracle S/4HANA". The quality check was made stricter right after:
  - numbers must come from the company's own signals, not anywhere in the research;
  - invented results are flagged;
  - wrong platforms are flagged.

  A test now covers both mistakes. Under the new check those two rows would be `needs_review`, so read them before sending.
- **A second run on the same company makes a second HubSpot deal** (Conneqtion has deals at 63 and 61). Fixed in section 5: the agent now looks up the company's Lab0 deal and updates it.

## 7. Earlier live run (6 Dec 2026, 16:50 IST)
On Conneqtion Group alone, this run surfaced the wrong-contact and invented-date mistakes above. The Sheet stayed empty because the Sheet step's column mapping had switched to manual and the step was set to continue on error. Mapping is now automatic.
