// Logic test for the Daily Follow-up Agent: runs its Code nodes on a fake sheet and fake HubSpot reply.
// Run: node tests/simulate_followup.js
const wf = require('../workflow/lab0_daily_followup_agent.json');
const codeOf = name => wf.nodes.find(n => n.name === name).parameters.jsCode;
const out = {};
const $ = name => ({ first: () => out[name][0], all: () => out[name] });
const run = name => new Function('$', '$input', codeOf(name))($, { first: () => null, all: () => [] });
let fails = 0;
const check = (ok, msg) => { console.log((ok ? 'PASS ' : 'FAIL ') + msg); if (!ok) fails++; };

out['Config'] = run('Config');
const today = out['Config'][0].json.today;
const daysAgo = n => new Date(Date.parse(today + 'T00:00:00Z') - n * 86400000).toISOString().slice(0, 10);
out['Read pipeline sheet'] = [
  { company: 'A Hot new', tier: 'Hot', score: 85, status: 'ready_for_review', human_check: '', email_1_subject: 'S', email_1: 'Body', processed_at: '1' },
  { company: 'B Day 3', tier: 'Warm', score: 60, status: 'ready_for_review', human_check: daysAgo(3), email_2: 'Follow-up 2', processed_at: '1' },
  { company: 'C Needs fix', tier: 'Hot', score: 80, status: 'needs_review', qa_issues: 'Unverified number in email 1: 6', processed_at: '1' },
  { company: 'D Cold', tier: 'Cold', score: 30, status: 'nurture_later', processed_at: '1' },
  { company: 'E Day 5', tier: 'Hot', score: 75, status: 'ready_for_review', human_check: daysAgo(5), processed_at: '1' },
  { company: 'B Day 3', tier: 'Warm', score: 60, status: 'ready_for_review', human_check: '', processed_at: '0' },
].map(j => ({ json: j }));
out["Plan today's touches"] = run("Plan today's touches");
const acts = out["Plan today's touches"][0].json.actions;
check(acts.some(a => a.company === 'A Hot new' && /email 1/.test(a.action) && a.message_to_send.includes('Body')), 'New Hot account: review and send email 1');
check(acts.some(a => a.company === 'B Day 3' && /email 2/.test(a.action) && a.message_to_send === 'Follow-up 2'), 'Day 3 account: email 2 with its text (latest row used)');
check(acts.some(a => a.company === 'C Needs fix' && a.channel === 'Review'), 'QA-flagged account: fix before sending');
check(!acts.some(a => a.company === 'D Cold'), 'Cold account left alone');
check(acts.some(a => a.company === 'E Day 5' && /Overdue/.test(a.action)), 'Missed day 3 step flagged as overdue');
out['HubSpot: search body'] = run('HubSpot: search body');
check(out['HubSpot: search body'][0].json.body.filterGroups[0].filters.length === 3, 'HubSpot stale-deal search has 3 filters');
out['HubSpot: stale deals'] = [{ json: { results: [{ properties: { dealname: 'Lab0 | Zeta Corp (Warm 55)', dealstage: 'qualifiedtobuy', hs_lastmodifieddate: '2026-11-20T10:00:00Z' } }] } }];
const digest = run('Build daily to-do list');
check(digest.some(r => r.json.company === 'Zeta Corp' && r.json.channel === 'HubSpot'), 'Stale HubSpot deal added to the list');
check(digest[0].json.priority === 1 && /action\(s\)/.test(digest[0].json.digest), 'List sorted, Hot first, with a summary line');
out["Plan today's touches"] = [{ json: { actions: [], accounts_read: 0 } }];
out['HubSpot: stale deals'] = [{ json: {} }];
const empty = run('Build daily to-do list');
check(empty.length === 1 && /Nothing due/.test(empty[0].json.action), 'Empty day still writes one "nothing due" row');
console.log(fails ? `${fails} FAILED` : 'ALL CHECKS PASSED');
process.exit(fails ? 1 : 0);
