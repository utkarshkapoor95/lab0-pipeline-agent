# Lab0 ICP and scoring rubric

Built from Lab0's own public pages (lab0.ai, /system-integrators, /erp-implementation-partner-india, /erp-end-of-support-dates), read on 5 Dec 2026. This is an outside-in guess, so the founders may correct it.

## Who Lab0 sells to

| Segment | Who | How Lab0 wins | Who runs the sale |
|---|---|---|---|
| **A. Mid-size system integrators (SIs)** | 25 to 500 person firms, often one-platform specialists (Oracle, SAP, Dynamics 365, ServiceNow, Salesforce, Adobe AEM) in India, GCC, US | "[SI] powered by Lab0": agents draft documents, configuration and tests, seniors approve. Value = margin on fixed-bid work, win rate and capacity on time-and-materials work. Entry point = a pilot on one real project | **GTM hire** (this pipeline) |
| B. Enterprises | Large groups in India / GCC / US facing a migration or a new rollout | Lab0 as the AI implementation partner, end to end | Founder-led, GTM supports |
| C. Big Four | Consulting arms of Deloitte, PwC, EY, KPMG | Agents inside their delivery teams | Founder-led only |

This pipeline focuses on **Segment A**, because it's repeatable, the buyer is reachable, and Lab0's SI page is written for it.

## Buyer roles inside an SI

- **Founder / CEO / MD**: cares about margin, win rate, capacity without hiring more seniors.
- **Head of Delivery / Delivery Director**: cares about fixed-bid overruns, long UAT, late change requests.
- **Practice Head (Oracle / SAP / D365 / ServiceNow)**: cares about senior consultants being the bottleneck.
- **Pre-sales / Solutions Head**: cares about faster SOWs and first-workshop questions.

## Segment B: software vendors with implementation teams

Lab0's YC launch pitches B2B software companies whose own implementation teams (20+ people) configure every customer before go-live. Lab0 offers to run one of their hardest deployments end-to-end. The agent scores these as segment "Vendor", reading the same six rubric keys this way:

| Key | Vendor reading | Max |
|---|---|---|
| platform_fit | Every go-live needs heavy configuration and integration (ERP, HCM, CRM/LOS, ITSM, CX) | 25 |
| size_fit | Professional services / implementation team of 20+ | 20 |
| deadline_exposure | Evidence of long go-lives, backlog or phased rollouts | 20 |
| delivery_pressure | Hiring implementation consultants or solution architects | 20 |
| ai_openness | As for SIs | 10 |
| region | As for SIs | 5 |

Buyers: VP or Head of Professional Services, Head of Implementation, Head of Customer Success or Onboarding, Head of Solutions Architecture.

## Why now (dated hooks, verified)

| Hook | Date | Source |
|---|---|---|
| UAE e-invoicing mandatory, large businesses (revenue ≥ AED 50M) | 1 Jan 2027 | KPMG TaxNewsFlash, Jul 2026 |
| UAE e-invoicing, smaller businesses | 1 Jul 2027 | KPMG TaxNewsFlash, Jul 2026 |
| Microsoft Dynamics NAV 2017 extended support ends | 11 Jan 2027 | lab0.ai/erp-end-of-support-dates |
| SAP ECC 6.0 mainstream maintenance ends | End of 2027 | lab0.ai/erp-end-of-support-dates |
| Oracle EBS 12.2 Sales and Marketing Premier Support ends | Dec 2027 | lab0.ai/erp-end-of-support-dates |
| Adobe AEM 6.5 on-premises core support ends (planned) | 28 Feb 2027 | lab0.ai/erp-end-of-support-dates |
| Dynamics GP enhancements and tax updates end | 31 Dec 2029 | lab0.ai/erp-end-of-support-dates |

## Scoring rubric (0 to 100)

The agent's LLM fills in the evidence. **The code recomputes the total**, so the model can't inflate it.

| Component | Points | Rule |
|---|---|---|
| Platform fit | 0 to 25 | Oracle 25 (Lab0's deepest platform), SAP 22, Dynamics 365 20, ServiceNow 18, Salesforce 15, Adobe AEM 15, other 5 |
| Size fit | 0 to 20 | Practice or company of 25 to 500 people = 20; 501 to 1,000 = 12; 10 to 24 = 8; over 1,000 = 3; unknown or conflicting = 8 to 12. Use practice size when known |
| Deadline exposure | 0 to 20 | Explicit evidence they sell migrations or compliance tied to a dated hook above = 20; implied (customer base or region) = 10; none = 0 |
| Delivery pressure | 0 to 20 | Live job posts for implementation consultants, architects or PMs = 20; public growth claims (project counts, acquisitions) = 10; none = 0 |
| AI openness | 0 to 10 | Publicly "AI-first" = 10; mentions AI = 5; none = 0. If they market their own AI accelerator, flag "complement, not replace" |
| Region | 0 to 5 | India + GCC = 5; one of them = 3; other = 1 |

**Tiers:** Hot ≥ 70 · Warm 50 to 69 · Cold < 50

## Guardrails (how the output is checked)

1. Every signal must carry a source URL that came back in the research step. Signals without one are dropped by code.
2. The total is recomputed in code from the component scores, each clamped to its maximum.
3. Outreach is checked by code: under 130 words, names the company, references a real signal, no banned filler phrases, no invented customer names or numbers.
4. Anything that fails a check is marked `needs_review` and isn't pushed as ready.
5. A human reviews every Hot account before any message goes out. Nothing is sent automatically.
