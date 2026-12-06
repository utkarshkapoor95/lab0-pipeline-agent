# Lab0 Pipeline Agent

**Live page and dashboard: [lab.autothynk.com](https://lab.autothynk.com)**

An AI GTM system built as proof of work for **Lab0 (YC P26)**, for its Founding GTM (AI-native) role. It covers the daily routine of a founding GTM hire with three n8n workflows:

1. **Research and outreach agent:** finds implementation partners and software vendors that fit Lab0, researches each one on the web, and scores the fit against a rubric. It then drafts outreach a busy buyer would read, prepares the discovery call, and logs everything to Google Sheets and HubSpot.
2. **Daily follow-up agent:** every weekday at 9:30 IST, once outreach starts, it reads the pipeline and writes today's to-do list: who to email, message or call, with the exact message. It also lists HubSpot deals nobody has touched for 7+ days.
3. **Live dashboard:** [lab.autothynk.com](https://lab.autothynk.com) reads the same Google Sheet every time it opens. It shows scores, sources, emails and call briefs. (`workflow/lab0_live_dashboard.json` is an alternative dashboard page served by n8n itself.)

A human approves before anything is sent. Built by Utkarsh Kapoor. Not affiliated with or endorsed by Lab0.

## The workflow at a glance

```mermaid
flowchart TB
  subgraph A1["1 · Research agent (Try it box on the page, or a click in n8n)"]
    T["Company from the Try it box,<br/>or 5 from 25 targets"] --> S["Search the web<br/>Tavily, 3 searches"]
    S --> AI1["AI scores the fit<br/>Groq"]
    AI1 --> G["Code checks evidence<br/>deletes unsourced claims"]
    G --> D{"Hot or Warm?"}
    D -- "Cold" --> SAVE
    D -- "yes" --> AI2["AI writes 3 emails,<br/>LinkedIn note, call brief"]
    AI2 --> Q["Code quality gate<br/>numbers, links, platforms"]
    Q --> SAVE["Google Sheet<br/>one row per company"]
    Q -- "passed" --> HS["HubSpot<br/>one deal per company"]
  end
  subgraph A2["2 · Follow-up agent (daily, 9:30 am IST)"]
    R["Read Sheet + HubSpot"] --> P["Plan today<br/>day 1, 3, 7, 10 touches"] --> DA["Daily Actions tab"]
  end
  subgraph A3["3 · Live dashboard (any time)"]
    W["lab.autothynk.com<br/>reads the Sheet"] --> H["Human reviews and sends"]
  end
  SAVE --> R
  HS --> R
  SAVE --> W
  DA --> W
```

## See it live

Open [lab.autothynk.com](https://lab.autothynk.com) and use the **Try it** box at the top. Type any company, or click one of the suggestions. The page calls the real agent: live web search, live AI scoring, outreach drafts and the quality check. Each step lights up as it runs, and in about 90 seconds the result opens on the page and joins the dashboard.

How it connects: the page calls `lab-api.autothynk.com/webhook/lab0-try`. That is the n8n server behind Cloudflare, which adds the secure (https) connection a public page needs. The workflow's first step cleans the input and allows 15 runs a day, so a public button can't use up the free AI and search limits.

## What's in this repo

| Path | What it is |
|---|---|
| `docs/index.html` | The hero page and live dashboard, published at lab.autothynk.com (GitHub Pages) |
| `workflow/lab0_pipeline_agent.json` | Agent 1, the n8n workflow (37 steps, including the Try it entry) |
| `workflow/lab0_daily_followup_agent.json` | Agent 2, the daily follow-up workflow (12 steps, no AI, ₹0) |
| `workflow/lab0_live_dashboard.json` | Optional dashboard page served by n8n (5 steps) |
| `workflow/build_*.py` | Generators that write the three workflow files |
| `data/target_accounts.xlsx` | 20 hand-researched implementation partners with sourced signals |
| `prompts/` | The three AI prompts, readable |
| `config/icp_and_scoring.md` | Lab0's ideal customer, the rubric and the guardrails |
| `deliverables/` | Outreach samples, a discovery brief, the 30-day GTM plan and the proof pack PDF |
| `tests/` | Offline logic tests (26 checks for agent 1, 9 for agent 2) and live results |

## Who it targets, and why

Both segments come from Lab0's own public pages:

- **Segment SI (lab0.ai):** system integrators deliver as "[your firm] powered by Lab0".
  - Target: mid-size Oracle, SAP, Dynamics 365, ServiceNow and Salesforce partners (25 to 500 people) in India, the GCC and the US.
  - Buyer: Founder, Head of Delivery or Practice Head.
- **Segment Vendor (Lab0's YC launch):** B2B software companies whose own implementation teams (20+ people) configure every customer before go-live.
  - Buyer: VP Professional Services, Head of Implementation or Head of Customer Success.

Dated deadlines give the reason to talk now:

- **UAE e-invoicing:** large businesses 1 Jan 2027, smaller ones 1 Jul 2027
- **Dynamics NAV 2017** support ends 11 Jan 2027
- **SAP ECC** mainstream maintenance ends 2027
- **Oracle EBS 12.2** module support ends Dec 2027
- **Adobe AEM 6.5** on-premise core support ends 28 Feb 2027

Enterprises and the Big Four are marked founder-led: the agent prepares those accounts and the founders sell to them.

## Agent 1: how it works (plain words)

*n8n* is a visual tool that connects apps into automated steps. *Groq* runs the AI model. *Tavily* is a search engine built for AI agents. *HubSpot* is the CRM (the sales database).

1. **Input:** a 25-account list (20 SIs + 5 vendors, picked with `START` and `RUN_LIMIT`), or one company typed into a form.
2. **Research:** three web searches per company (profile, hiring, news and deadlines).
3. **Score:** the AI reads only those results, picks the segment and fills the six-part rubric, with a source link for every claim.
4. **Guardrails (code, not AI):**
   - signals whose link didn't come from the search are deleted;
   - scores are capped, and high scores need matching evidence;
   - the total is recalculated by code;
   - contacts must be buyers, never the titles a company is hiring for.
5. **Route:** Hot (70+) and Warm (50 to 69) accounts go on. Cold accounts are saved with no outreach.
6. **Write:** 3 emails and a LinkedIn note around the company's real signal, using only Lab0's public facts. SIs and vendors get different pitches.
7. **Prepare:** a discovery brief with why now, likely pains, six questions, three objection answers and a pilot idea.
8. **Quality check (code):** any failure marks the row `needs_review` and keeps it out of HubSpot. It checks:
   - word limits, that the company is named, and no hype words;
   - email numbers must come from the account's own sourced research or Lab0's facts;
   - claimed results and pilot lengths are flagged (Lab0's only public result: an AEM UAT cut from three months to two weeks);
   - an SI being told it works on a platform it doesn't use is flagged;
   - links must be the company's own site or a sourced signal, and offers of a whitepaper or attachment are flagged (Lab0 has none).
9. **Save:** one row per company in Google Sheets, updated rather than duplicated. For passing rows, HubSpot finds or creates the company, then updates its Lab0 deal or creates one, so there's one deal per company.
10. **Rate limit:** a 65-second pause between companies. Research runs on `gpt-oss-120b` and writing on `gpt-oss-20b`, so each stays inside its own free daily limit.

## Agent 2: daily follow-up

- **New Hot/Warm row:** review and send email 1, then type the send date (for example `2026-12-07`) in `human_check`.
- **After the send date:** day 1 LinkedIn note, day 3 email 2, day 7 email 3, day 10 call, each with the exact text.
- **Missed steps** show as overdue.
- **`needs_review` rows:** fix those first.
- **Stale deals:** Lab0 deals untouched for 7+ days are listed.

Output goes to the **Daily Actions** tab. Agent 2 makes no AI calls, so it costs nothing.

## Set it up (about 15 minutes)

1. **Free keys:** Tavily (app.tavily.com) and Groq (console.groq.com). Neither needs a card.
2. **Import:** in n8n, go to *Workflows > Import from file* and import each file in `workflow/`.
3. **Credentials:** create them as type *Header Auth* with name `Authorization`, then pick each in the matching HTTP steps:
   - Tavily: `Bearer tvly-...`
   - Groq: `Bearer gsk_...`
   - HubSpot service key: `Bearer pat-...` with scopes `crm.objects.companies.read/write` and `crm.objects.deals.read/write`
4. **Google Sheet:**
   - Create tabs `Sheet1` and `Daily Actions`.
   - Share the sheet as Editor with your Google service account.
   - Paste its URL into every Google Sheets step.
5. **Settings:** set `SENDER_NAME` (and `USE_HUBSPOT` / `USE_TELEGRAM` if wanted) in *Normalize + config*, and also in agent 2's *Config* step.
6. **Dashboard:**
   - Set `SHEET_ID` in `docs/index.html`.
   - Share the sheet as "Anyone with the link: Viewer".
   - Turn on GitHub Pages from the `docs` folder.

## Limits and cost (checked 6 Dec 2026)

| Service | Free limit | What it means here |
|---|---|---|
| Groq (each model has its own limit) | 30 requests/min, 8,000 tokens/min, 200,000 tokens/day | About 1 research call (~4k tokens) on 120b and 2 writing calls (~7k) on 20b per Hot/Warm account, so about 20 to 25 accounts a day |
| Tavily | 1,000 credits/month | 3 searches per account, so about 300 accounts a month |
| HubSpot, Sheets, n8n, GitHub Pages | Free | ₹0 |

## Testing

- **`node tests/simulate_pipeline.js`: 26/26 pass.** It runs every code step with fake API answers. It covers every mistake seen in the live runs on 6 Dec: a hiring title used as the contact, an invented "6-day pilot", a made-up date, "a pilot showed a 10-day reduction", "Oracle S/4HANA" sent to an Oracle partner, and a duplicate deal. It also covers the false alarms the first strict version raised: "1,000 staff", the "three-month" fact, and Lab0's own platform list, and "Lab0" itself being read as the number 0. It also covers an invented link ("lab0.com/whitepaper") from the 21:00 run.
- **`node tests/simulate_followup.js`: 9/9 pass.**
- Live results, and what each run taught: `tests/TEST_RESULTS.md`.

## Honest notes

- The ICP is inferred from Lab0's public pages, so the founders will know better.
- Every signal links to a public source, and scores are capped when evidence is missing. Re-open links before any outreach, because job posts close.
- No email has been sent to any company. Contacts are roles, not guessed names or emails.
