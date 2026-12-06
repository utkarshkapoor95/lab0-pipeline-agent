// Offline test: runs every Code node of the workflow in order, with fake API answers,
// to prove the logic works (parsing, guardrails, scoring, QA checks) without real keys.
// Run: node tests/simulate_pipeline.js
const fs = require('fs');
const path = require('path');
const wf = JSON.parse(fs.readFileSync(path.join(__dirname, '../workflow/lab0_pipeline_agent.json'), 'utf8'));
const codeOf = name => wf.nodes.find(n => n.name === name).parameters.jsCode;

const outputs = {}; // node name -> array of items (latest run)
function makeCtx(inputItems) {
  const $ = name => ({
    first: () => outputs[name][0],
    all: () => outputs[name],
  });
  const $input = { all: () => inputItems, first: () => inputItems[0] };
  return { $, $input };
}
function runCode(name, inputItems) {
  const { $, $input } = makeCtx(inputItems);
  const fn = new Function('$', '$input', `return (function(){ ${codeOf(name)} })();`);
  const res = fn($, $input);
  outputs[name] = res;
  return res;
}
let failures = 0;
const check = (cond, msg) => { console.log((cond ? 'PASS ' : 'FAIL ') + msg); if (!cond) failures++; };

// ---- Fake API answers ----
const tavily = [
  { results: [
    { title: 'Conneqtion Group | Built In', url: 'https://builtin.com/company/conneqtion-group', content: 'India-headquartered Oracle Partner, 106 employees, branches in UK and UAE, founded 2019.' },
    { title: 'Duplicate', url: 'https://builtin.com/company/conneqtion-group', content: 'dup' },
  ] },
  { results: [
    { title: 'CQ10141 Project Manager', url: 'https://www.foundit.in/job/cq10141', content: 'Conneqtion Group hiring Project Manager, posted 2 days ago.' },
  ] },
  { results: [] },
];
function groq(obj) { return { choices: [{ message: { content: '```json\n' + JSON.stringify(obj) + '\n```' } }], usage: { total_tokens: 3100 } }; }
const research = groq({
  company: 'Conneqtion Group', website: 'conneqtiongroup.com', hq: 'Bengaluru', primary_platform: 'Oracle', platforms: ['Oracle'],
  size_estimate: '~106', segment: 'SI', summary: 'Oracle partner.',
  signals: [
    { type: 'hiring', evidence: 'Hiring a PM', source_url: 'https://www.foundit.in/job/cq10141' },
    { type: 'deadline', evidence: 'Made-up claim', source_url: 'https://invented.example.com/x' },
    { type: 'ai', evidence: 'No source', source_url: '' },
  ],
  scores: { platform_fit: 25, size_fit: 20, deadline_exposure: 20, delivery_pressure: 20, ai_openness: 10, region: 99 },
  deadline_hook: 'EBS', own_ai_accelerator: false, target_roles: ['Head of Delivery'], best_angle: 'Capacity', disqualifiers: [], missing_info: ['mix'], confidence: 'medium',
});
const outreach = groq({
  email_1: { subject: 'Your PM opening', body: 'Saw Conneqtion is hiring a Project Manager while staffing Fusion projects. Lab0 agents draft about 25 delivery documents per project and your consultants approve them. Worth comparing on one project? Utkarsh, Lab0' },
  linkedin_note: 'Saw Conneqtion is hiring PMs for Oracle delivery. We build agents that draft delivery docs for SI teams. Open to compare notes?',
  email_2: { subject: 'Capacity math', body: 'Short follow-up.' }, email_3: { subject: 'Closing the loop', body: 'Last note.' },
  signal_used: 'hiring', persona: 'Head of Delivery',
});
const brief = groq({ questions: ['How do projects run today?', 'Where do they stall?'], objections: [{ objection: 'We use AI', response: 'Complement' }], pilot_idea: 'EBS to Fusion finance', why_now: 'Hiring' });

// ---- Run the chain ----
outputs['Account list'] = runCode('Account list', []);
check(outputs['Account list'].length === 5 && /const accounts = \[/.test(codeOf('Account list')) && (codeOf('Account list').match(/"company"/g) || []).length === 25 && outputs['Account list'][0].json.company === 'Conneqtion Group', 'Account list holds 25 accounts (20 SIs + 5 vendors), runs best 5 first (Conneqtion Group first)');
const norm = runCode('Normalize + config', [{ json: { Company: 'Conneqtion Group', Website: 'https://www.ConneqtionGroup.com/about', 'Platform (optional)': 'Oracle' } }]);
check(norm[0].json.website === 'conneqtiongroup.com', 'Form input normalised (website cleaned)');
outputs['Loop accounts'] = [norm[0]];
const plans = runCode('Plan research queries', []);
check(plans.length === 3 && plans[1].json.body.query.includes('hiring'), '3 search queries planned');
outputs['Tavily: web search'] = tavily.map(j => ({ json: j }));
const pack = runCode('Build research pack', outputs['Tavily: web search']);
check(pack[0].json.source_count === 2, 'Duplicate URLs removed (2 unique sources)');
check(pack[0].json.groq_body.response_format.type === 'json_object', 'Groq body requests JSON');
const v = runCode('Validate + score', [{ json: research }]);
const acc = v[0].json.account;
check(acc.signals.length === 1, 'Invented and unsourced signals dropped');
check(acc.scores.region === 5, 'Out-of-range score clamped (99 -> 5)');
check(acc.scores.deadline_exposure === 10, 'Deadline score capped without sourced evidence');
check(acc.scores.ai_openness === 5, 'AI score capped without sourced evidence');
check(acc.total === 25 + 20 + 10 + 20 + 5 + 5 && acc.tier === 'Hot', `Total recomputed in code: ${acc.total} (${acc.tier})`);
check(v[0].json.route_write === true, 'Hot account routed to writing');
outputs['Groq: write outreach'] = [{ json: outreach }];
const row = runCode('Check outreach + build row', [{ json: brief }]);
check(row[0].json.status === 'ready_for_review', `Outreach passed QA (issues: ${row[0].json.qa_issues || 'none'})`);
outputs['Row ready'] = row;

// Bad outreach should be caught
outputs['Groq: write outreach'] = [{ json: groq({ email_1: { subject: 'x', body: 'I hope this finds you well. We will revolutionize delivery and save 73% for clients.' } }) }];
const bad = runCode('Check outreach + build row', [{ json: brief }]);
check(bad[0].json.status === 'needs_review', 'Bad outreach flagged: ' + bad[0].json.qa_issues);

// Fix 1: hiring roles are not buyers
const vr = runCode('Validate + score', [{ json: groq({ company: 'Conneqtion Group', segment: 'SI', target_roles: ['Project Manager', 'Oracle HCM Functional Consultant'], signals: [], scores: { platform_fit: 25, size_fit: 20, delivery_pressure: 10, region: 5 } }) }]);
check(!vr[0].json.account.target_roles.some(r => /project manager|consultant/i.test(r)) && vr[0].json.persona !== 'Project Manager', 'Hiring roles removed, buyer roles used: ' + vr[0].json.account.target_roles.join(', '));
// Fix 2: invented numbers in subject line and brief are caught
outputs['Validate + score'] = v;
outputs['Groq: write outreach'] = [{ json: groq({ email_1: { subject: 'A 6-day pilot idea', body: 'Saw Conneqtion is hiring a Project Manager. Lab0 agents draft delivery documents and your consultants approve them. Worth a look? Utkarsh, Lab0' }, linkedin_note: 'Saw Conneqtion is hiring.', email_2: { subject: 'x', body: 'y' }, email_3: { subject: 'x', body: 'y' } }) }];
const fab = runCode('Check outreach + build row', [{ json: groq({ questions: ['Q1'], why_now: 'LinkedIn post 2024-07-15 shows hiring', objections: [] }) }]);
check(fab[0].json.status === 'needs_review' && /pilot length/.test(fab[0].json.qa_issues) && /brief: .*2024/.test(fab[0].json.qa_issues) && fab[0].json.push_hubspot === false, 'Invented "6-day" subject and fake 2024 date caught, not pushed to HubSpot');

// Fix 3 (from the live run on 6 Dec): invented results and the wrong platform are caught.
outputs['Groq: write outreach'] = [{ json: groq({ email_1: { subject: 'Your new Oracle SCM architect', body: 'Saw Conneqtion is hiring an Oracle SCM architect. Lab0 agents draft the 25 delivery documents and your consultants approve them. Would a pilot on one of your upcoming Oracle S/4HANA projects help? Utkarsh, Lab0' }, linkedin_note: 'Saw Conneqtion is hiring.', email_2: { subject: 'Free capacity', body: 'A pilot on a recent project showed a big reduction versus the last three. Lab0 drafts the docs, freeing roughly two weeks of effort per project.' }, email_3: { subject: 'x', body: 'An AEM UAT went from three months to two weeks.' } }) }];
const live = runCode('Check outreach + build row', [{ json: groq({ questions: ['Q1'], why_now: 'Hiring', objections: [] }) }]);
check(/invented result/.test(live[0].json.qa_issues) && /Platform they don't use is named: SAP/.test(live[0].json.qa_issues) && live[0].json.status === 'needs_review' && !/three months/.test(live[0].json.qa_issues), 'Live-run mistakes caught: invented pilot result, "freeing two weeks", "Oracle S/4HANA"; real AEM fact allowed');

// One deal per company: an existing Lab0 deal is updated, not duplicated.
outputs['HubSpot: company ready'] = [{ json: { company_id: '42', deal_props: { dealname: 'Lab0 | Acme (Warm 60)', description: 'x', pipeline: 'default', dealstage: 'qualifiedtobuy' } } }];
const dp1 = runCode('HubSpot: deal plan', [{ json: { results: [{ id: '777' }] } }]);
const dp2 = runCode('HubSpot: deal plan', [{ json: { results: [] } }]);
check(dp1[0].json.deal_exists === true && dp1[0].json.deal_id === '777' && !('dealstage' in dp1[0].json.update_props) && dp2[0].json.deal_exists === false, 'Existing deal is updated (stage left alone); new company gets a new deal');
// Vendor pitch: Lab0's public "6 months to 10 days" claim is allowed, nothing invented.
outputs['Validate + score'] = v;
outputs['Groq: write outreach'] = [{ json: groq({ email_1: { subject: 'Your implementation hiring', body: 'Saw Conneqtion is hiring implementation consultants. Lab0 is an AI FDE for your delivery team: it joins discovery calls, writes design documents and test plans, and tests workflows before sign-off. Its goal is go-live in 10 days instead of 6 months. Could we run one of your hardest deployments end-to-end? Utkarsh, Lab0' }, linkedin_note: 'Saw Conneqtion is hiring.', email_2: { subject: 'x', body: 'y' }, email_3: { subject: 'x', body: 'y' } }) }];
const vend = runCode('Check outreach + build row', [{ json: groq({ questions: ['Q1'], why_now: 'Hiring', objections: [] }) }]);
check(!/Unverified number|invented/.test(vend[0].json.qa_issues), 'Vendor pitch with Lab0\'s public numbers passes: ' + (vend[0].json.qa_issues || 'no issues'));

// False alarms seen in the 6 Dec 20:15 run must now pass.
outputs['Build research pack'] = [{ json: { ...outputs['Build research pack'][0].json, research_text: 'Applexus has over 1,000 employees across 12 countries.' } }];
outputs['Validate + score'] = [{ json: { ...v[0].json, account: { ...v[0].json.account, company: 'Applexus Technologies', size_estimate: 'over 1000 employees', segment: 'SI', primary_platform: 'SAP', platforms: ['SAP'] } } }];
outputs['Groq: write outreach'] = [{ json: groq({ email_1: { subject: 'Your SAP hiring', body: 'Saw Applexus is hiring SAP consultants. In a pilot we cut a three‑month UAT to two weeks. Lab0 works across Oracle, SAP S/4HANA and Dynamics 365. Worth a look? Utkarsh, Lab0' }, linkedin_note: 'Saw Applexus is hiring.', email_2: { subject: 'Capacity', body: 'With over 1,000 staff, adding hires is slow.' }, email_3: { subject: 'One-page guide on AI-assisted SAP delivery', body: 'If now is not the right time, here is a short guide on how project teams use it.' } }) }];
const fp = runCode('Check outreach + build row', [{ json: groq({ questions: ['Q1'], why_now: 'Over 1,000 employees in 12 countries', objections: [] }) }]);
check(!/Unverified number|invented result|Platform they/.test(fp[0].json.qa_issues), 'Live false alarms now pass (1,000 staff, three‑month fact, Lab0 platform list, guide email): ' + (fp[0].json.qa_issues || 'no issues'));

// From the 20:32 run: invented maths is caught, a question subject is not a claim.
outputs['Groq: write outreach'] = [{ json: groq({ email_1: { subject: '125+ S/4HANA projects - can we cut your delivery time?', body: 'Applexus is hiring SAP consultants. Lab0 drafts delivery documents and your consultants approve them. Worth a look? Utkarsh, Lab0' }, linkedin_note: 'Saw Applexus is hiring.', email_2: { subject: 'Margin', body: 'That frees 20% of your consultants time for billable work. It is 5x faster.' }, email_3: { subject: 'x', body: 'y' } }) }];
const m = runCode('Check outreach + build row', [{ json: groq({ questions: ['Q1'], why_now: 'Hiring', objections: [] }) }]);
check(/frees 20%/.test(m[0].json.qa_issues) && !/can we cut/.test(m[0].json.qa_issues) && m[0].json.status === 'needs_review', 'Invented "frees 20%" and "5x" caught; a question subject is not flagged');

// From the 21:00 run (CloudFronts): "Lab0's AI ... freeing your consultants" is not a number claim,
// but an invented link and a whitepaper offer are caught.
outputs['Groq: write outreach'] = [{ json: groq({ email_1: { subject: 'Your D365 hiring', body: 'Applexus is hiring consultants. Lab0 drafts delivery documents and your consultants approve them. Worth a look? Utkarsh, Lab0' }, linkedin_note: 'Saw Applexus is hiring.', email_2: { subject: 'Focus', body: 'Lab0\u2019s AI drafts these, freeing your consultants to focus on strategy and client interaction.' }, email_3: { subject: 'Resource', body: 'Here is our whitepaper: https://lab0.com/whitepaper' } }) }];
const cf = runCode('Check outreach + build row', [{ json: groq({ questions: ['Q1'], why_now: 'Hiring', objections: [] }) }]);
check(!/invented result/.test(cf[0].json.qa_issues) && /Invented link: https:\/\/lab0.com\/whitepaper/.test(cf[0].json.qa_issues) && /Invented resource/.test(cf[0].json.qa_issues) && cf[0].json.status === 'needs_review', '"Lab0" no longer counts as a number; invented link and whitepaper caught: ' + cf[0].json.qa_issues);
// A link to one of the account's own sourced signals is fine.
const srcUrl = outputs['Validate + score'][0].json.account.signals[0].source_url;
outputs['Groq: write outreach'] = [{ json: groq({ email_1: { subject: 'Your SAP hiring', body: 'Applexus is hiring SAP consultants (' + srcUrl + '). Lab0 drafts delivery documents and your consultants approve them. Worth a look? Utkarsh, Lab0' }, linkedin_note: 'Saw Applexus is hiring.', email_2: { subject: 'x', body: 'y' }, email_3: { subject: 'x', body: 'Happy to show a short walkthrough instead.' } }) }];
const okl = runCode('Check outreach + build row', [{ json: groq({ questions: ['Q1'], why_now: 'Hiring', objections: [] }) }]);
check(!/Invented/.test(okl[0].json.qa_issues), 'A sourced signal URL in an email is allowed: ' + (okl[0].json.qa_issues || 'no issues'));

// Cold path
const coldResearch = groq({ company: 'Tiny Co', segment: 'SI', signals: [], scores: { platform_fit: 5, size_fit: 8 } });
const vc = runCode('Validate + score', [{ json: coldResearch }]);
check(vc[0].json.route_write === false && vc[0].json.account.tier === 'Cold', 'Cold account skips writing');
const crow = runCode('Build row (no outreach)', vc);
check(crow[0].json.status === 'nurture_later', 'Cold row saved as nurture_later');

// Broken LLM output
const vb = runCode('Validate + score', [{ json: { choices: [{ message: { content: 'not json at all' } }] } }]);
check(vb[0].json.issues.some(i => /no valid JSON/.test(i)) && vb[0].json.account.tier === 'Cold', 'Invalid LLM JSON handled safely');

// HubSpot plan
outputs['Row ready'] = row;
const hp = runCode('HubSpot: plan', [{ json: { results: [] } }]);
check(hp[0].json.exists === false && hp[0].json.deal_props.dealname.includes('Conneqtion'), 'HubSpot plan builds company + deal');

console.log(failures ? `\n${failures} FAILED` : '\nALL CHECKS PASSED');
console.log('\nSample row:\n' + JSON.stringify(row[0].json, null, 2).slice(0, 1500));
process.exit(failures ? 1 : 0);
