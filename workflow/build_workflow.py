"""Generates workflow/lab0_pipeline_agent.json (the n8n workflow) from readable parts.

Run:  python3 workflow/build_workflow.py
Why a generator: the prompts and code live as normal text here and in /prompts,
so they're easy to read and edit; this script packs them into n8n's JSON format.
"""
import json, re, sys, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "data"))
from accounts_seed import ACCOUNTS  # noqa: E402


def prompt_system(name):
    """Pull the text under '## System' from a prompt markdown file."""
    text = (ROOT / "prompts" / name).read_text()
    m = re.search(r"## System\n(.*?)\n## User", text, re.S)
    return m.group(1).strip()


V = dict(manual=1, form=2.2, code=2, loop=3, http=4.2, ifn=2.2, wait=1.1, sheets=4.5, noop=1, telegram=1.2)

CREDS = {
    "tavily": {"httpHeaderAuth": {"id": "REPLACE_TAVILY", "name": "Tavily API (Bearer)"}},
    "groq": {"httpHeaderAuth": {"id": "REPLACE_GROQ", "name": "Groq API (Bearer)"}},
    "hubspot": {"httpHeaderAuth": {"id": "REPLACE_HUBSPOT", "name": "HubSpot Private App (Bearer)"}},
    "sheets": {"googleSheetsOAuth2Api": {"id": "REPLACE_SHEETS", "name": "Google Sheets account"}},
    "telegram": {"telegramApi": {"id": "REPLACE_TELEGRAM", "name": "Telegram Bot"}},
}

CONFIG = {
    "TAVILY_URL": "https://api.tavily.com",
    "GROQ_URL": "https://api.groq.com/openai/v1",
    "HUBSPOT_URL": "https://api.hubapi.com",
    "MODEL_RESEARCH": "openai/gpt-oss-120b",
    "MODEL_WRITE": "openai/gpt-oss-20b",
    "REASONING_EFFORT": "low",
    "MAX_RESEARCH_CHARS": 6500,
    "HOT_MIN": 70,
    "WARM_MIN": 50,
    "WAIT_SECONDS": 65,
    "SENDER_NAME": "Utkarsh",
    "USE_HUBSPOT": False,
    "HUBSPOT_PIPELINE_ID": "default",
    "HUBSPOT_STAGE_HOT": "appointmentscheduled",
    "HUBSPOT_STAGE_WARM": "qualifiedtobuy",
    "USE_TELEGRAM": False,
    "TELEGRAM_CHAT_ID": "",
    "PROMPT_RESEARCH": prompt_system("1_research_and_score.md"),
    "PROMPT_OUTREACH": prompt_system("2_outreach_sequence.md"),
    "PROMPT_BRIEF": prompt_system("3_discovery_brief.md"),
}

SHARED_JS = r"""
function parseJSON(s) {
  if (!s) return null;
  s = String(s).trim().replace(/^```(?:json)?/i, '').replace(/```$/, '').trim();
  try { return JSON.parse(s); } catch (e) {
    const m = s.match(/\{[\s\S]*\}/);
    if (m) { try { return JSON.parse(m[0]); } catch (e2) {} }
    return null;
  }
}
function llmText(resp) { return resp && resp.choices && resp.choices[0] && resp.choices[0].message ? resp.choices[0].message.content : null; }
function words(s) { return String(s || '').trim().split(/\s+/).filter(Boolean).length; }
"""

from accounts_seed import score  # noqa: E402
_ranked = sorted(ACCOUNTS, key=lambda a: -score(a["scores"])[0])
VENDORS = [  # B2B software vendors with their own implementation teams (Lab0's YC-launch ICP). Seeds only: the agent verifies.
    {"company": "Darwinbox", "website": "darwinbox.com", "platform_hint": "Software vendor (HCM SaaS)"},
    {"company": "LeadSquared", "website": "leadsquared.com", "platform_hint": "Software vendor (CRM / LOS SaaS)"},
    {"company": "iCIMS", "website": "icims.com", "platform_hint": "Software vendor (hiring SaaS)"},
    {"company": "Replicon", "website": "replicon.com", "platform_hint": "Software vendor (time tracking SaaS)"},
    {"company": "Sitetracker", "website": "sitetracker.com", "platform_hint": "Software vendor (project management SaaS)"},
]
_sis = [{"company": a["company"].split(" (")[0], "website": a["website"], "platform_hint": a["platform"]} for a in _ranked]
_all = _sis[:5] + VENDORS + _sis[5:]
JS_ACCOUNT_LIST = ("// 25 target accounts, best fits first: 20 implementation partners (SIs, see data/target_accounts.xlsx)\n"
    "// and 5 software vendors with their own implementation teams (positions 6 to 10).\n"
    "// START and RUN_LIMIT pick which ones run per click. Groq's free plan handles about 20 accounts a day.\n"
    "const START = 0;\nconst RUN_LIMIT = 5;\nconst accounts = [\n" + ",\n".join("  " + json.dumps(a) for a in _all) +
    "\n];\nreturn accounts.slice(START, START + RUN_LIMIT).map(a => ({ json: a }));")

JS_TRY = r"""
// The Try it box on the page sends ?company=...&website=...  This step cleans that input and
// allows 15 tries a day, so a public button can't use up the free AI and search limits.
const q = $json.query || {};
const company = String(q.company || '').replace(/[<>"]/g, '').trim().slice(0, 80);
const website = String(q.website || '').trim().toLowerCase().replace(/^https?:\/\//, '').replace(/\/.*$/, '').slice(0, 100);
const LIMIT = 15;
const store = $getWorkflowStaticData('global');
const today = new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' });
if (store.tryDay !== today) { store.tryDay = today; store.tryCount = 0; }
let ok = true, reason = '';
if (company.length < 2 || !/[a-z]/i.test(company)) { ok = false; reason = 'Type a company name.'; }
else if (store.tryCount >= LIMIT) { ok = false; reason = 'Today\'s demo limit is used up. Please try again tomorrow.'; }
if (ok) store.tryCount += 1;
return [{ json: { ok, reason, company, website, platform_hint: '', remaining: LIMIT - store.tryCount } }];
"""

JS_NORMALIZE = "const CONFIG = " + json.dumps(CONFIG, indent=2) + r""";

// Works for both triggers: the account list (company/website/platform_hint)
// and the form (Company / Website / Platform).
const runId = new Date().toISOString().replace(/[:.]/g, '-');
const out = [];
for (const item of $input.all()) {
  const j = item.json;
  const company = String(j.company || j.Company || '').trim();
  if (!company) continue;
  let website = String(j.website || j.Website || '').trim().toLowerCase();
  website = website.replace(/^https?:\/\//, '').replace(/^www\./, '').replace(/\/.*$/, '');
  const platform_hint = String(j.platform_hint || j['Platform (optional)'] || j.Platform || '').trim();
  out.push({ json: { company, website, platform_hint, run_id: runId, config: CONFIG } });
}
if (!out.length) throw new Error('No company names in the input.');
return out;
"""

JS_PLAN_QUERIES = r"""
// One account per loop pass. Three searches: profile, hiring, news/deadlines.
const a = $('Loop accounts').first().json;
const name = '"' + a.company + '"';
const p = a.platform_hint || '';
const site = a.website ? ' ' + a.website : '';
const queries = [
  { label: 'Company profile', query: `${name}${site} ${p} implementation partner employees offices` },
  { label: 'Hiring signals', query: `${name} hiring ${p} consultant OR architect OR "project manager" 2026` },
  { label: 'News and deadlines', query: `${name} ${p} migration OR e-invoicing OR AI OR partner 2026` },
];
return queries.map(q => ({ json: { label: q.label, body: { query: q.query.replace(/\s+/g, ' ').trim(), search_depth: 'basic', max_results: 5, include_answer: false } } }));
"""

JS_RESEARCH_PACK = SHARED_JS + r"""
const cfg = $('Normalize + config').first().json.config;
const acct = $('Loop accounts').first().json;
const plans = $('Plan research queries').all();
const snippets = []; const urls = new Set(); let n = 1; let errors = 0;
$input.all().forEach((it, qi) => {
  if (it.json.error) { errors++; return; }
  const label = (plans[qi] && plans[qi].json.label) || 'Search';
  for (const r of (it.json.results || [])) {
    const u = String(r.url || '').trim();
    if (!u || urls.has(u)) continue;
    urls.add(u);
    snippets.push(`[${n++}] (${label}) ${r.title || ''}\nURL: ${u}\n${String(r.content || '').replace(/\s+/g, ' ').slice(0, 600)}`);
  }
});
let text = snippets.join('\n\n');
if (text.length > cfg.MAX_RESEARCH_CHARS) text = text.slice(0, cfg.MAX_RESEARCH_CHARS) + '\n[truncated]';
const user = `Company: ${acct.company}\nWebsite: ${acct.website || 'unknown'}\nPlatform hint: ${acct.platform_hint || 'unknown'}\n\nResearch snippets (numbered, with URLs):\n${text || 'NO RESULTS FOUND'}`;
const groq_body = {
  model: cfg.MODEL_RESEARCH, temperature: 0.2, reasoning_effort: cfg.REASONING_EFFORT,
  response_format: { type: 'json_object' },
  messages: [{ role: 'system', content: cfg.PROMPT_RESEARCH }, { role: 'user', content: user }],
};
return [{ json: { ...acct, config: undefined, research_text: text, allowed_urls: [...urls], source_count: urls.size, search_errors: errors, groq_body } }];
"""

JS_VALIDATE = SHARED_JS + r"""
// Guardrails: the LLM proposes, this code decides.
const cfg = $('Normalize + config').first().json.config;
const pack = $('Build research pack').first().json;
const resp = $input.first().json;
const issues = [];
let a = parseJSON(llmText(resp));
if (!a) { issues.push('Research LLM returned no valid JSON'); a = {}; }
if (resp.error) issues.push('Research LLM call failed: ' + JSON.stringify(resp.error).slice(0, 200));

// 1. Keep only signals whose URL really came back from search (no invented sources).
const allowed = new Set(pack.allowed_urls || []);
const raw = Array.isArray(a.signals) ? a.signals : [];
const signals = raw.filter(s => s && s.source_url && allowed.has(String(s.source_url).trim()));
if (raw.length - signals.length > 0) issues.push(`${raw.length - signals.length} signal(s) dropped: URL not in research`);

// 2. Clamp each score to its maximum and recompute the total in code.
const MAX = { platform_fit: 25, size_fit: 20, deadline_exposure: 20, delivery_pressure: 20, ai_openness: 10, region: 5 };
const scores = {};
for (const k of Object.keys(MAX)) {
  let v = parseInt((a.scores || {})[k], 10); if (isNaN(v)) v = 0;
  scores[k] = Math.max(0, Math.min(MAX[k], v));
}
// 3. Top scores need matching evidence.
const has = t => signals.some(s => s.type === t);
if (scores.delivery_pressure > 10 && !has('hiring')) { scores.delivery_pressure = 10; issues.push('delivery_pressure capped: no sourced hiring signal'); }
if (scores.deadline_exposure > 10 && !has('deadline')) { scores.deadline_exposure = 10; issues.push('deadline_exposure capped: no sourced deadline signal'); }
if (scores.ai_openness > 5 && !has('ai')) { scores.ai_openness = 5; issues.push('ai_openness capped: no sourced AI signal'); }
const total = Object.values(scores).reduce((x, y) => x + y, 0);
const tier = total >= cfg.HOT_MIN ? 'Hot' : total >= cfg.WARM_MIN ? 'Warm' : 'Cold';
if (!pack.source_count) issues.push('No search results: research manually');

const account = {
  company: a.company || pack.company, website: a.website || pack.website, hq: a.hq || '',
  primary_platform: a.primary_platform || pack.platform_hint || '', platforms: a.platforms || [],
  size_estimate: a.size_estimate || 'unknown', segment: a.segment || 'unknown', summary: a.summary || '',
  signals, scores, total, tier, deadline_hook: a.deadline_hook || '', own_ai_accelerator: !!a.own_ai_accelerator,
  target_roles: a.target_roles || [], best_angle: a.best_angle || '', disqualifiers: a.disqualifiers || [],
  missing_info: a.missing_info || [], confidence: a.confidence || 'low',
};
// 4. Contacts must be BUYERS (who sign), never the roles they are hiring for.
const BUYER = /(founder|ceo|chief|managing director|\bmd\b|coo|cto|president|head|director|vp|vice president|partner|practice lead|practice head|principal|owner)/i;
let roles = (account.target_roles || []).filter(r => BUYER.test(String(r)));
if (roles.length < (account.target_roles || []).length) issues.push('Non-buyer contact roles removed');
if (!roles.length) roles = ['Founder / CEO', 'Head of Delivery'];
account.target_roles = roles;
account.website = String(account.website || pack.website || '').toLowerCase().replace(/^https?:\/\//, '').replace(/^www\./, '').replace(/\/.*$/, '');
const route_write = tier !== 'Cold' && pack.source_count > 0 && !['Not a fit', 'Founder-led'].includes(account.segment);
const persona = account.target_roles[0] || 'Head of Delivery';
const accJSON = JSON.stringify(account);
const mk = (system, user) => ({
  model: cfg.MODEL_WRITE, temperature: 0.5, reasoning_effort: cfg.REASONING_EFFORT, response_format: { type: 'json_object' },
  messages: [{ role: 'system', content: system }, { role: 'user', content: user }],
});
return [{ json: {
  account, persona, issues, route_write, run_id: pack.run_id,
  research_tokens: (resp.usage && resp.usage.total_tokens) || null,
  outreach_body: mk(cfg.PROMPT_OUTREACH.replace('{{sender_name}}', cfg.SENDER_NAME), `Account research (validated JSON): ${accJSON}\nWrite for persona: ${persona}`),
  brief_body: mk(cfg.PROMPT_BRIEF, `Account research (validated JSON): ${accJSON}`),
} }];
"""

JS_CHECK_OUTREACH = SHARED_JS + r"""
// Quality gate for the writing. Anything failing is marked needs_review.
const cfg = $('Normalize + config').first().json.config;
const v = $('Validate + score').first().json;
const acc = v.account;
const out = parseJSON(llmText($('Groq: write outreach').first().json)) || {};
const brief = parseJSON(llmText($input.first().json)) || {};
const issues = [...v.issues];
const banned = ['i hope', 'i came across', 'my name is', 'revolutioniz', 'synergy', 'cutting-edge', 'game-changer', 'leverage', 'unlock', 'seamless'];
const e1 = (out.email_1 || {}).body || '';
const all = [e1, (out.email_2 || {}).body, (out.email_3 || {}).body, out.linkedin_note].join(' ').toLowerCase();
if (!e1) issues.push('Outreach missing');
if (words(e1) > 130) issues.push(`Email 1 too long (${words(e1)} words)`);
if ((out.linkedin_note || '').length > 300) issues.push('LinkedIn note over 300 characters');
banned.forEach(b => { if (all.includes(b)) issues.push(`Banned phrase: "${b}"`); });
const short = acc.company.split(/[\s(]/)[0].toLowerCase();
if (e1 && !e1.toLowerCase().includes(short)) issues.push('Email 1 does not name the company');
// NUMBERS. Emails go to a buyer, so their numbers must come from Lab0's public facts or from the
// account's own sourced research (signals, size, summary, but only where the research snippets contain them).
// The brief is internal call prep, so any number found in the research snippets is allowed there.
const plain = s => String(s || '').replace(/(\d),(?=\d{3}\b)/g, '$1');
const research = plain($('Build research pack').first().json.research_text);
const inResearch = x => new RegExp('\\b' + x + '\\b').test(research);
const okEmail = new Set(['1', '2', '3', '4', '6', '10', '25', '2026', '2027', '365']);
(plain(JSON.stringify(acc.signals)) + ' ' + plain(acc.deadline_hook)).match(/\d+/g)?.forEach(x => okEmail.add(x));
(plain(acc.size_estimate) + ' ' + plain(acc.summary)).match(/\d+/g)?.forEach(x => { if (inResearch(x)) okEmail.add(x); });
const checkText = (label, s, extraOk) => {
  const found = plain(s).match(/\b\d+\b/g) || [];
  const bad = [...new Set(found.filter(x => !okEmail.has(x) && !(extraOk && extraOk(x))))];
  if (bad.length) issues.push(`Unverified number in ${label}: ${bad.join(', ')}`);
};
checkText('email 1', [(out.email_1 || {}).subject, e1].join(' '));
checkText('email 2', [(out.email_2 || {}).subject, (out.email_2 || {}).body].join(' '));
checkText('email 3', [(out.email_3 || {}).subject, (out.email_3 || {}).body].join(' '));
checkText('LinkedIn note', out.linkedin_note);
checkText('brief', [brief.snapshot, brief.why_now, brief.hypothesis, (brief.likely_pains || []).join(' '), brief.pilot_idea].join(' '), inResearch);
// INVENTED RESULTS. A sentence that claims an outcome with a quantity ("a pilot showed a 10-day reduction",
// "freeing roughly two weeks") is flagged, unless it is Lab0's one public result (AEM UAT, three months to two weeks).
const sentences = [(out.email_1 || {}).subject, e1, (out.email_2 || {}).subject, (out.email_2 || {}).body, (out.email_3 || {}).subject, (out.email_3 || {}).body, out.linkedin_note]
  .filter(Boolean).join('\n').split(/(?<=[.!?])\s+|\n+/);
const writing = sentences.join(' ');
const resultVerb = /\b(showed|resulted|achieved|saved|saving|saves|reduced|reduction|cut|freed|freeing|frees|boosted|increased|faster by)\b/i;
// Digits only count as a quantity when they stand alone, so the 0 in "Lab0" is not a number.
const quantity = /(?<![A-Za-z])\d+(\.\d+)?(?![A-Za-z])|%|\b(days?|weeks?|months?|hours?|half|twice|double)\b/i;
const lab0Fact = /(three|3)[\s\-\u2010\u2011\u2012\u2013\u2014]?months?|\b6 months\b|\b10 days\b/i;
sentences.forEach(s => { if (!/\?\s*$/.test(s) && resultVerb.test(s) && quantity.test(s) && !lab0Fact.test(s)) issues.push(`Possible invented result: "${s.trim().slice(0, 90)}"`); });
// Invented pilot lengths ("a 6-day pilot", "a pilot of 2 weeks"): Lab0 has published none.
if (/\b\d+[- ]?(day|week|month)s?[- ]pilot\b|\bpilot\s+(of|in|lasting|for)\s+\d+/i.test(writing)) issues.push('Possible invented result: pilot length');
// WRONG PLATFORM. "your Oracle S/4HANA projects" to an Oracle partner (S/4HANA is SAP). Only checked for SIs,
// and only where the platform is said to be theirs ("your ...", "you ..."), so listing Lab0's platforms is fine.
if (acc.segment === 'SI') {
  const PLAT = { Oracle: 'oracle', SAP: 'sap|s\\/4hana|rise with sap', 'Dynamics 365': 'dynamics|d365|business central', ServiceNow: 'servicenow', Salesforce: 'salesforce' };
  const theirs = [acc.primary_platform, ...(acc.platforms || [])].join(' ');
  for (const [name, pat] of Object.entries(PLAT)) {
    const claimed = new RegExp('\\b(your|you|you\'re)\\b[^.]{0,50}\\b(' + pat + ')\\b', 'i').test(writing);
    if (claimed && !new RegExp('\\b(' + pat + ')\\b', 'i').test(theirs)) issues.push(`Platform they don't use is named: ${name}`);
  }
}
// INVENTED LINKS AND RESOURCES. Any URL in the outreach must be one of the account's sourced signal URLs or the
// company's own website. Lab0 has no public whitepaper, case-study file or deck, so offering one is flagged too.
const okUrls = new Set([...(acc.signals || []).map(s => String(s.source_url || '').trim()), String(acc.website || '').trim()].filter(Boolean));
const host = u => { try { return new URL(u).hostname.replace(/^www\./, ''); } catch (e) { return ''; } };
const okHosts = new Set([...okUrls].map(host).filter(Boolean));
(writing.match(/https?:\/\/[^\s)\]>"']+/gi) || []).map(u => u.replace(/[.,;:!?]+$/, '')).forEach(u => {
  if (!okUrls.has(u) && !(host(u) && okHosts.has(host(u)) && host(u) === host(acc.website || ''))) issues.push(`Invented link: ${u}`);
});
if (/\b(white ?paper|case[- ]study (pdf|file|deck)|one[- ]pager|attached (deck|pdf|file)|download (our|the))\b/i.test(writing)) issues.push('Invented resource offered (whitepaper, case-study file or attachment)');
if (!(brief.questions || []).length) issues.push('Discovery brief missing');
const qa_pass = !issues.some(i => /Outreach missing|too long|Banned|does not name|Unverified number|invented result|Invented link|Invented resource|Platform they don't use|invalid|failed/i.test(i));
const row = {
  run_id: v.run_id, company: acc.company, website: acc.website, hq: acc.hq, platform: acc.primary_platform,
  size: acc.size_estimate, segment: acc.segment, tier: acc.tier, score: acc.total,
  score_breakdown: Object.entries(acc.scores).map(([k, x]) => `${k}:${x}`).join(' | '),
  summary: acc.summary, best_angle: acc.best_angle, deadline_hook: acc.deadline_hook,
  signals: acc.signals.map(s => `[${s.type}] ${s.evidence} (${s.source_url})`).join('\n'),
  persona: v.persona, target_roles: acc.target_roles.join(', '),
  email_1_subject: (out.email_1 || {}).subject || '', email_1: e1,
  linkedin_note: out.linkedin_note || '',
  email_2: [(out.email_2 || {}).subject, (out.email_2 || {}).body].filter(Boolean).join('\n\n'),
  email_3: [(out.email_3 || {}).subject, (out.email_3 || {}).body].filter(Boolean).join('\n\n'),
  discovery_questions: (brief.questions || []).map((q, i) => `${i + 1}. ${q}`).join('\n'),
  objections: (brief.objections || []).map(o => `${o.objection} -> ${o.response}`).join('\n'),
  pilot_idea: brief.pilot_idea || '', why_now: brief.why_now || '',
  missing_info: acc.missing_info.join(', '), confidence: acc.confidence,
  status: qa_pass ? 'ready_for_review' : 'needs_review', qa_issues: issues.join('; '),
  human_check: '', processed_at: new Date().toISOString(),
};
return [{ json: { ...row, push_hubspot: cfg.USE_HUBSPOT && qa_pass, alert_hot: cfg.USE_TELEGRAM && acc.tier === 'Hot' } }];
"""

JS_ROW_COLD = r"""
const v = $input.first().json;
const acc = v.account;
const row = {
  run_id: v.run_id, company: acc.company, website: acc.website, hq: acc.hq, platform: acc.primary_platform,
  size: acc.size_estimate, segment: acc.segment, tier: acc.tier, score: acc.total,
  score_breakdown: Object.entries(acc.scores).map(([k, x]) => `${k}:${x}`).join(' | '),
  summary: acc.summary, best_angle: acc.best_angle, deadline_hook: acc.deadline_hook,
  signals: acc.signals.map(s => `[${s.type}] ${s.evidence} (${s.source_url})`).join('\n'),
  persona: '', target_roles: acc.target_roles.join(', '),
  email_1_subject: '', email_1: '', linkedin_note: '', email_2: '', email_3: '',
  discovery_questions: '', objections: '', pilot_idea: '', why_now: '',
  missing_info: acc.missing_info.join(', '), confidence: acc.confidence,
  status: acc.tier === 'Cold' ? 'nurture_later' : 'skipped_' + acc.segment.toLowerCase().replace(/\s+/g, '_'),
  qa_issues: v.issues.join('; '), human_check: '', processed_at: new Date().toISOString(),
};
return [{ json: { ...row, push_hubspot: false, alert_hot: false } }];
"""

JS_HUBSPOT_PLAN = r"""
const cfg = $('Normalize + config').first().json.config;
const row = $('Row ready').first().json;
const found = ($input.first().json.results || [])[0];
const stage = row.tier === 'Hot' ? cfg.HUBSPOT_STAGE_HOT : cfg.HUBSPOT_STAGE_WARM;
return [{ json: {
  exists: !!found, company_id: found ? found.id : null,
  company_body: { properties: { name: row.company, domain: row.website, description: `${row.tier} ${row.score}/100. ${row.summary}`.slice(0, 1000) } },
  deal_props: { dealname: `Lab0 | ${row.company} (${row.tier} ${row.score})`, pipeline: cfg.HUBSPOT_PIPELINE_ID, dealstage: stage,
    description: `Angle: ${row.best_angle}\nWhy now: ${row.why_now}\nNext step: send email 1 to ${row.persona} after human check.`.slice(0, 2000) },
} }];
"""

JS_HUBSPOT_CARRY = r"""
const plan = $('HubSpot: plan').first().json;
return [{ json: { ...plan, company_id: $input.first().json.id } }];
"""

JS_HUBSPOT_COMPANY_READY = r"""
// Both paths (company found, company just created) arrive here with company_id + deal_props.
return [{ json: $input.first().json }];
"""

JS_HUBSPOT_DEAL_PLAN = r"""
// One deal per company: if a Lab0 deal already exists for this company, update it instead of creating a second one.
const c = $('HubSpot: company ready').first().json;
const found = ($input.first().json.results || [])[0];
return [{ json: { ...c, deal_exists: !!found, deal_id: found ? found.id : null,
  update_props: { dealname: c.deal_props.dealname, description: c.deal_props.description } } }];
"""

JS_SUMMARY = r"""
// Count what happened across every loop pass.
const tally = { Hot: 0, Warm: 0, Cold: 0, needs_review: 0, total: 0 };
for (let run = 0; run < 500; run++) {
  let items;
  try { items = $('Row ready').all(0, run); } catch (e) { break; }
  if (!items || !items.length) break;
  for (const it of items) { tally.total++; tally[it.json.tier] = (tally[it.json.tier] || 0) + 1; if (it.json.status === 'needs_review') tally.needs_review++; }
}
return [{ json: { finished_at: new Date().toISOString(), ...tally } }];
"""


def node(name, ntype, version, pos, params, **extra):
    n = {"parameters": params, "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, "lab0-" + name)), "name": name,
         "type": ntype, "typeVersion": version, "position": pos}
    n.update(extra)
    return n


def code(name, pos, js, notes=""):
    return node(name, "n8n-nodes-base.code", V["code"], pos, {"jsCode": js.strip()}, notes=notes, notesInFlow=bool(notes))


def http(name, pos, url_expr, body_expr, cred, notes=""):
    return node(name, "n8n-nodes-base.httpRequest", V["http"], pos, {
        "method": "POST", "url": url_expr, "authentication": "genericCredentialType", "genericAuthType": "httpHeaderAuth",
        "sendBody": True, "specifyBody": "json", "jsonBody": body_expr, "options": {"timeout": 60000},
    }, credentials=CREDS[cred], retryOnFail=True, maxTries=3, waitBetweenTries=5000,
        onError="continueRegularOutput", notes=notes, notesInFlow=bool(notes))


def patch_http(name, pos, url_expr, body_expr, cred):
    n = http(name, pos, url_expr, body_expr, cred)
    n["parameters"]["method"] = "PATCH"
    return n


def if_bool(name, pos, expr):
    return node(name, "n8n-nodes-base.if", V["ifn"], pos, {
        "conditions": {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "loose", "version": 2},
                       "conditions": [{"id": str(uuid.uuid5(uuid.NAMESPACE_DNS, name)), "leftValue": expr, "rightValue": "",
                                       "operator": {"type": "boolean", "operation": "true", "singleValue": True}}],
                       "combinator": "and"},
        "options": {}})


CFG = "$('Normalize + config').first().json.config"
nodes = [
    node("Run on account list", "n8n-nodes-base.manualTrigger", V["manual"], [-1200, 0], {}),
    node("Try it (from the page)", "n8n-nodes-base.webhook", 2, [-1640, 440],
         {"httpMethod": "GET", "path": "lab0-try", "responseMode": "responseNode", "options": {}},
         webhookId="lab0-try", notes="Called by the Try it box on lab.autothynk.com", notesInFlow=True),
    code("Check visitor input", [-1420, 440], JS_TRY, "Cleans the input, 15 tries a day"),
    node("Reply to the page", "n8n-nodes-base.respondToWebhook", 1.1, [-1200, 440], {
        "respondWith": "json",
        "responseBody": "={{ JSON.stringify({ ok: $json.ok, reason: $json.reason, company: $json.company, remaining: $json.remaining }) }}",
        "options": {"responseHeaders": {"entries": [{"name": "Access-Control-Allow-Origin", "value": "*"},
                                                    {"name": "Cache-Control", "value": "no-store"}]}}}),
    if_bool("Accepted?", [-980, 440], "={{ $json.ok }}"),
    node("Form: research one company", "n8n-nodes-base.formTrigger", V["form"], [-1200, 220], {
        "formTitle": "Lab0 account research",
        "formDescription": "Type a company. The agent researches it, scores it against Lab0's ICP and drafts outreach for review.",
        "formFields": {"values": [
            {"fieldLabel": "Company", "requiredField": True},
            {"fieldLabel": "Website"},
            {"fieldLabel": "Platform (optional)", "fieldType": "dropdown", "fieldOptions": {"values": [
                {"option": x} for x in ["Oracle", "SAP", "Dynamics 365", "ServiceNow", "Salesforce", "Adobe AEM", "Software vendor (B2B SaaS)", "Other"]]}},
        ]},
        "options": {},
    }, webhookId=str(uuid.uuid5(uuid.NAMESPACE_DNS, "lab0-form"))),
    code("Account list", [-980, 0], JS_ACCOUNT_LIST, "Edit targets here"),
    code("Normalize + config", [-760, 100], JS_NORMALIZE, "All settings + prompts live here"),
    node("Loop accounts", "n8n-nodes-base.splitInBatches", V["loop"], [-540, 100], {"options": {}}),
    code("Plan research queries", [-320, 200], JS_PLAN_QUERIES),
    http("Tavily: web search", [-100, 200], f"={{{{ {CFG}.TAVILY_URL }}}}/search", "={{ JSON.stringify($json.body) }}", "tavily", "3 searches per account"),
    code("Build research pack", [120, 200], JS_RESEARCH_PACK),
    http("Groq: research + score", [340, 200], f"={{{{ {CFG}.GROQ_URL }}}}/chat/completions", "={{ JSON.stringify($json.groq_body) }}", "groq"),
    code("Validate + score", [560, 200], JS_VALIDATE, "Guardrails: drop unsourced signals, recompute score"),
    if_bool("Hot or Warm?", [780, 200], "={{ $json.route_write }}"),
    http("Groq: write outreach", [1000, 100], f"={{{{ {CFG}.GROQ_URL }}}}/chat/completions", "={{ JSON.stringify($json.outreach_body) }}", "groq"),
    http("Groq: discovery brief", [1220, 100], f"={{{{ {CFG}.GROQ_URL }}}}/chat/completions", "={{ JSON.stringify($('Validate + score').first().json.brief_body) }}", "groq"),
    code("Check outreach + build row", [1440, 100], JS_CHECK_OUTREACH, "Quality gate"),
    code("Build row (no outreach)", [1220, 320], JS_ROW_COLD),
    node("Row ready", "n8n-nodes-base.noOp", V["noop"], [1660, 200], {}),
    node("Save to Google Sheet", "n8n-nodes-base.googleSheets", V["sheets"], [1880, 0], {
        "operation": "appendOrUpdate",
        "documentId": {"__rl": True, "value": "PASTE_YOUR_GOOGLE_SHEET_URL", "mode": "url"},
        "sheetName": {"__rl": True, "value": "Sheet1", "mode": "name"},
        "columns": {"mappingMode": "autoMapInputData", "value": {}, "matchingColumns": ["company"], "schema": []},
        "options": {},
    }, credentials=CREDS["sheets"], retryOnFail=True, maxTries=3, waitBetweenTries=3000),
    if_bool("Hot alert?", [1880, 160], "={{ $json.alert_hot }}"),
    node("Telegram: Hot account", "n8n-nodes-base.telegram", V["telegram"], [2100, 140], {
        "chatId": f"={{{{ {CFG}.TELEGRAM_CHAT_ID }}}}",
        "text": "=🔥 Hot account: {{ $json.company }} ({{ $json.score }}/100)\n{{ $json.best_angle }}\nStatus: {{ $json.status }}",
        "additionalFields": {},
    }, credentials=CREDS["telegram"], onError="continueRegularOutput"),
    if_bool("Push to HubSpot?", [1880, 340], "={{ $json.push_hubspot }}"),
    http("HubSpot: find company", [2100, 320], f"={{{{ {CFG}.HUBSPOT_URL }}}}/crm/v3/objects/companies/search",
         "={{ JSON.stringify({ filterGroups: [{ filters: [{ propertyName: 'domain', operator: 'EQ', value: $json.website || 'none' }] }], properties: ['name', 'domain'], limit: 1 }) }}", "hubspot"),
    code("HubSpot: plan", [2320, 320], JS_HUBSPOT_PLAN),
    if_bool("Company exists?", [2540, 320], "={{ $json.exists }}"),
    http("HubSpot: create company", [2760, 420], f"={{{{ {CFG}.HUBSPOT_URL }}}}/crm/v3/objects/companies", "={{ JSON.stringify($json.company_body) }}", "hubspot"),
    code("HubSpot: carry id", [2980, 420], JS_HUBSPOT_CARRY),
    code("HubSpot: company ready", [3200, 320], JS_HUBSPOT_COMPANY_READY),
    http("HubSpot: find deal", [3420, 320], f"={{{{ {CFG}.HUBSPOT_URL }}}}/crm/v3/objects/deals/search",
         "={{ JSON.stringify({ filterGroups: [{ filters: [{ propertyName: 'associations.company', operator: 'EQ', value: String($json.company_id) }, { propertyName: 'dealname', operator: 'CONTAINS_TOKEN', value: 'Lab0' }] }], properties: ['dealname', 'dealstage'], limit: 1 }) }}", "hubspot"),
    code("HubSpot: deal plan", [3640, 320], JS_HUBSPOT_DEAL_PLAN),
    if_bool("Deal exists?", [3860, 320], "={{ $json.deal_exists }}"),
    patch_http("HubSpot: update deal", [4080, 220], f"={{{{ {CFG}.HUBSPOT_URL }}}}/crm/v3/objects/deals/{{{{ $json.deal_id }}}}", "={{ JSON.stringify({ properties: $json.update_props }) }}", "hubspot"),
    http("HubSpot: create deal", [4080, 420], f"={{{{ {CFG}.HUBSPOT_URL }}}}/crm/v3/objects/deals",
         "={{ JSON.stringify({ properties: $json.deal_props, associations: [{ to: { id: $json.company_id }, types: [{ associationCategory: 'HUBSPOT_DEFINED', associationTypeId: 341 }] }] }) }}", "hubspot"),
    node("Wait (Groq free-tier limit)", "n8n-nodes-base.wait", V["wait"], [1880, 560], {"amount": f"={{{{ {CFG}.WAIT_SECONDS }}}}", "unit": "seconds"},
         webhookId=str(uuid.uuid5(uuid.NAMESPACE_DNS, "lab0-wait"))),
    code("Run summary", [-320, -60], JS_SUMMARY),
]

C = lambda *targets: [[{"node": t, "type": "main", "index": 0} for t in targets]]
connections = {
    "Run on account list": {"main": C("Account list")},
    "Try it (from the page)": {"main": C("Check visitor input")},
    "Check visitor input": {"main": C("Reply to the page")},
    "Reply to the page": {"main": C("Accepted?")},
    "Accepted?": {"main": [[{"node": "Normalize + config", "type": "main", "index": 0}], []]},
    "Form: research one company": {"main": C("Normalize + config")},
    "Account list": {"main": C("Normalize + config")},
    "Normalize + config": {"main": C("Loop accounts")},
    "Loop accounts": {"main": [[{"node": "Run summary", "type": "main", "index": 0}], [{"node": "Plan research queries", "type": "main", "index": 0}]]},
    "Plan research queries": {"main": C("Tavily: web search")},
    "Tavily: web search": {"main": C("Build research pack")},
    "Build research pack": {"main": C("Groq: research + score")},
    "Groq: research + score": {"main": C("Validate + score")},
    "Validate + score": {"main": C("Hot or Warm?")},
    "Hot or Warm?": {"main": [[{"node": "Groq: write outreach", "type": "main", "index": 0}], [{"node": "Build row (no outreach)", "type": "main", "index": 0}]]},
    "Groq: write outreach": {"main": C("Groq: discovery brief")},
    "Groq: discovery brief": {"main": C("Check outreach + build row")},
    "Check outreach + build row": {"main": C("Row ready")},
    "Build row (no outreach)": {"main": C("Row ready")},
    "Row ready": {"main": C("Save to Google Sheet", "Hot alert?", "Push to HubSpot?", "Wait (Groq free-tier limit)")},
    "Hot alert?": {"main": [[{"node": "Telegram: Hot account", "type": "main", "index": 0}], []]},
    "Push to HubSpot?": {"main": [[{"node": "HubSpot: find company", "type": "main", "index": 0}], []]},
    "HubSpot: find company": {"main": C("HubSpot: plan")},
    "HubSpot: plan": {"main": C("Company exists?")},
    "Company exists?": {"main": [[{"node": "HubSpot: company ready", "type": "main", "index": 0}], [{"node": "HubSpot: create company", "type": "main", "index": 0}]]},
    "HubSpot: create company": {"main": C("HubSpot: carry id")},
    "HubSpot: carry id": {"main": C("HubSpot: company ready")},
    "HubSpot: company ready": {"main": C("HubSpot: find deal")},
    "HubSpot: find deal": {"main": C("HubSpot: deal plan")},
    "HubSpot: deal plan": {"main": C("Deal exists?")},
    "Deal exists?": {"main": [[{"node": "HubSpot: update deal", "type": "main", "index": 0}], [{"node": "HubSpot: create deal", "type": "main", "index": 0}]]},
    "Wait (Groq free-tier limit)": {"main": C("Loop accounts")},
}

workflow = {
    "name": "Lab0 Pipeline Agent: research, score, outreach, CRM",
    "nodes": nodes,
    "connections": connections,
    "settings": {"executionOrder": "v1", "timezone": "Asia/Kolkata"},
    "pinData": {},
    "meta": {"templateCredsSetupCompleted": False},
    "tags": [],
}

if __name__ == "__main__":
    out = ROOT / "workflow" / "lab0_pipeline_agent.json"
    out.write_text(json.dumps(workflow, indent=2, ensure_ascii=False))
    print(f"wrote {out} with {len(nodes)} nodes")
