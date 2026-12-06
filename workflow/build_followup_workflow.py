"""Generates workflow/lab0_daily_followup_agent.json, the second n8n workflow.

What it does, every weekday morning at 9:30 IST (or when you click Run):
  1. Reads every account the Pipeline Agent saved in the Google Sheet (tab Sheet1).
  2. Works out today's job for each one, from a simple follow-up cadence:
       - status needs_review          -> fix the QA issues before anything is sent
       - ready, human_check empty     -> review email 1 and send it, then write today's date in human_check
       - human_check holds a send date -> day 1 LinkedIn note, day 3 email 2, day 7 email 3,
                                          day 10 phone call or break-up note
  3. Asks HubSpot for Lab0 deals nobody has touched for 7+ days (stale deals).
  4. Writes today's to-do list into the tab "Daily Actions", with the exact message to send,
     and (optional) sends a Telegram summary.

No AI calls, so it costs nothing and never hits Groq's free limits.
Run:  python3 workflow/build_followup_workflow.py
"""
import json, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CONFIG = {
    "CADENCE": [
        {"day": 1, "channel": "LinkedIn", "field": "linkedin_note", "action": "Send LinkedIn connection note"},
        {"day": 3, "channel": "Email", "field": "email_2", "action": "Send follow-up email 2"},
        {"day": 7, "channel": "Email", "field": "email_3", "action": "Send final email 3"},
        {"day": 10, "channel": "Phone", "field": "discovery_questions", "action": "Call, or send a short break-up note"},
    ],
    "STALE_DAYS": 7,
    "HUBSPOT_URL": "https://api.hubapi.com",
    "HUBSPOT_PIPELINE_ID": "default",
    "USE_HUBSPOT": False,
    "USE_TELEGRAM": False,
    "TELEGRAM_CHAT_ID": "",
}

JS_CONFIG = "const CONFIG = " + json.dumps(CONFIG, indent=2) + r""";
const stale_before = Date.now() - CONFIG.STALE_DAYS * 86400000;
return [{ json: { config: CONFIG, today: new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' }), stale_before } }];
"""

JS_PLAN = r"""
// Turns the pipeline sheet into today's to-do list.
const { config: cfg, today } = $('Config').first().json;
const rows = $('Read pipeline sheet').all().map(i => i.json).filter(r => r.company);
const dayMs = 86400000;
const t0 = new Date(today + 'T00:00:00Z').getTime();
const parseDate = s => { const m = String(s || '').match(/(\d{4}-\d{2}-\d{2})/); return m ? new Date(m[1] + 'T00:00:00Z').getTime() : null; };
const actions = [];
// Keep only the latest row per company (the pipeline may have run on it more than once).
const latest = {};
for (const r of rows) { if (!latest[r.company] || String(r.processed_at) > String(latest[r.company].processed_at)) latest[r.company] = r; }
for (const r of Object.values(latest)) {
  if (!['Hot', 'Warm'].includes(r.tier)) continue;
  const base = { date: today, company: r.company, tier: r.tier, score: r.score, contact_role: r.persona || r.target_roles || '' };
  if (r.status === 'needs_review') {
    actions.push({ ...base, priority: 1, channel: 'Review', action: 'Fix QA issues before sending anything', message_to_send: '', why: r.qa_issues });
    continue;
  }
  const sent = parseDate(r.human_check);
  if (!sent) {
    if (r.status === 'ready_for_review') actions.push({ ...base, priority: r.tier === 'Hot' ? 1 : 2, channel: 'Email', action: 'Review and send email 1, then write today\'s date in human_check', message_to_send: [r.email_1_subject, r.email_1].filter(Boolean).join('\n\n'), why: r.why_now || r.deadline_hook || r.best_angle || '' });
    continue;
  }
  const day = Math.round((t0 - sent) / dayMs);
  const step = cfg.CADENCE.find(c => c.day === day);
  if (step) actions.push({ ...base, priority: r.tier === 'Hot' ? 1 : 2, channel: step.channel, action: `Day ${day}: ${step.action}`, message_to_send: r[step.field] || '', why: r.why_now || r.best_angle || '' });
  const overdue = cfg.CADENCE.filter(c => c.day < day && c.day > day - 3).pop();
  if (!step && overdue) actions.push({ ...base, priority: 2, channel: overdue.channel, action: `Overdue (was day ${overdue.day}): ${overdue.action}`, message_to_send: r[overdue.field] || '', why: 'Missed on the planned day' });
}
return [{ json: { actions, accounts_read: Object.keys(latest).length } }];
"""

JS_HUBSPOT_BODY = r"""
const { config: cfg, stale_before } = $('Config').first().json;
return [{ json: { use: !!cfg.USE_HUBSPOT, body: {
  filterGroups: [{ filters: [
    { propertyName: 'pipeline', operator: 'EQ', value: cfg.HUBSPOT_PIPELINE_ID },
    { propertyName: 'dealname', operator: 'CONTAINS_TOKEN', value: 'Lab0' },
    { propertyName: 'hs_lastmodifieddate', operator: 'LT', value: String(stale_before) },
  ] }],
  properties: ['dealname', 'dealstage', 'hs_lastmodifieddate'], limit: 50,
} } }];
"""

JS_DIGEST = r"""
const { today, config: cfg } = $('Config').first().json;
const plan = $('Plan today\'s touches').first().json;
let stale = [];
try { stale = ($('HubSpot: stale deals').first().json.results || []); } catch (e) { stale = []; }
const actions = [...plan.actions];
for (const d of stale) {
  const p = d.properties || {};
  const name = String(p.dealname || '').replace(/^Lab0 \| /, '').replace(/ \(.*$/, '');
  actions.push({ date: today, company: name, tier: '', score: '', contact_role: '', priority: 2, channel: 'HubSpot',
    action: `Deal untouched for ${cfg.STALE_DAYS}+ days: log the latest touch or move the stage`, message_to_send: '',
    why: `Stage ${p.dealstage}, last change ${String(p.hs_lastmodifieddate || '').slice(0, 10)}` });
}
actions.sort((a, b) => a.priority - b.priority || Number(b.score || 0) - Number(a.score || 0));
const lines = actions.map((a, i) => `${i + 1}. [${a.channel}] ${a.company}: ${a.action}`);
const digest = actions.length
  ? `Lab0 pipeline, ${today}: ${actions.length} action(s)\n` + lines.join('\n')
  : `Lab0 pipeline, ${today}: nothing due today. Accounts checked: ${plan.accounts_read}.`;
const rows = actions.length ? actions : [{ date: today, company: '-', tier: '', score: '', contact_role: '', priority: 3, channel: '-', action: 'Nothing due today', message_to_send: '', why: `Accounts checked: ${plan.accounts_read}` }];
return rows.map(r => ({ json: { ...r, digest } }));
"""


def node(name, ntype, version, pos, params, **extra):
    n = {"parameters": params, "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, "lab0-fu-" + name)), "name": name,
         "type": ntype, "typeVersion": version, "position": pos}
    n.update(extra)
    return n


def code(name, pos, js, **extra):
    return node(name, "n8n-nodes-base.code", 2, pos, {"jsCode": js.strip()}, **extra)


SHEET_URL = "PASTE_YOUR_GOOGLE_SHEET_URL"
SHEETS_CRED = {"googleApi": {"id": "REPLACE_SHEETS", "name": "Google Service Account account"}}
HUBSPOT_CRED = {"httpHeaderAuth": {"id": "REPLACE_HUBSPOT", "name": "HubSpot Service Key (Bearer)"}}
TELEGRAM_CRED = {"telegramApi": {"id": "REPLACE_TELEGRAM", "name": "Telegram Bot"}}


def sheet_params(tab, operation, extra):
    p = {"authentication": "serviceAccount", "operation": operation,
         "documentId": {"__rl": True, "mode": "url", "value": SHEET_URL},
         "sheetName": {"__rl": True, "mode": "name", "value": tab}}
    p.update(extra)
    return p


nodes = [
    node("Every weekday 9:30 IST", "n8n-nodes-base.scheduleTrigger", 1.2, [0, 0],
         {"rule": {"interval": [{"field": "cronExpression", "expression": "30 9 * * 1-5"}]}}),
    node("Run now", "n8n-nodes-base.manualTrigger", 1, [0, 200], {}),
    code("Config", [220, 100], JS_CONFIG),
    node("Read pipeline sheet", "n8n-nodes-base.googleSheets", 4.5, [440, 100],
         sheet_params("Sheet1", "read", {"options": {}}), credentials=SHEETS_CRED, alwaysOutputData=True),
    code("Plan today's touches", [660, 100], JS_PLAN, executeOnce=True),
    code("HubSpot: search body", [880, 100], JS_HUBSPOT_BODY),
    node("Use HubSpot?", "n8n-nodes-base.if", 2.2, [1100, 100], {
        "conditions": {"options": {"caseSensitive": True, "typeValidation": "loose", "version": 2},
                       "conditions": [{"id": "c1", "leftValue": "={{ $json.use }}", "rightValue": True,
                                       "operator": {"type": "boolean", "operation": "true", "singleValue": True}}],
                       "combinator": "and"}, "looseTypeValidation": True, "options": {}}),
    node("HubSpot: stale deals", "n8n-nodes-base.httpRequest", 4.2, [1320, 0], {
        "method": "POST", "url": "={{ $('Config').first().json.config.HUBSPOT_URL }}/crm/v3/objects/deals/search",
        "authentication": "genericCredentialType", "genericAuthType": "httpHeaderAuth",
        "sendBody": True, "specifyBody": "json", "jsonBody": "={{ JSON.stringify($json.body) }}", "options": {}},
        credentials=HUBSPOT_CRED, onError="continueRegularOutput"),
    code("Build daily to-do list", [1540, 100], JS_DIGEST, executeOnce=True),
    node("Save to 'Daily Actions' tab", "n8n-nodes-base.googleSheets", 4.5, [1760, 100],
         sheet_params("Daily Actions", "append", {
             "columns": {"mappingMode": "autoMapInputData", "value": {}, "matchingColumns": [], "schema": []},
             "options": {}}),
         credentials=SHEETS_CRED, retryOnFail=True, maxTries=3, waitBetweenTries=3000),
    node("Telegram on?", "n8n-nodes-base.if", 2.2, [1980, 100], {
        "conditions": {"options": {"caseSensitive": True, "typeValidation": "loose", "version": 2},
                       "conditions": [{"id": "c2", "leftValue": "={{ $('Config').first().json.config.USE_TELEGRAM }}", "rightValue": True,
                                       "operator": {"type": "boolean", "operation": "true", "singleValue": True}}],
                       "combinator": "and"}, "looseTypeValidation": True, "options": {}}, executeOnce=True),
    node("Telegram: today's list", "n8n-nodes-base.telegram", 1.2, [2200, 0], {
        "chatId": "={{ $('Config').first().json.config.TELEGRAM_CHAT_ID }}",
        "text": "={{ $('Build daily to-do list').first().json.digest }}", "additionalFields": {"appendAttribution": False}},
        credentials=TELEGRAM_CRED, onError="continueRegularOutput", disabled=True,
        notes="Switched off. To use: connect a Telegram bot, set USE_TELEGRAM true in Config, then re-enable.", notesInFlow=True),
]

def link(*names):
    return {"main": [[{"node": n, "type": "main", "index": 0} for n in names]]}

connections = {
    "Every weekday 9:30 IST": link("Config"),
    "Run now": link("Config"),
    "Config": link("Read pipeline sheet"),
    "Read pipeline sheet": link("Plan today's touches"),
    "Plan today's touches": link("HubSpot: search body"),
    "HubSpot: search body": link("Use HubSpot?"),
    "Use HubSpot?": {"main": [[{"node": "HubSpot: stale deals", "type": "main", "index": 0}],
                              [{"node": "Build daily to-do list", "type": "main", "index": 0}]]},
    "HubSpot: stale deals": link("Build daily to-do list"),
    "Build daily to-do list": link("Save to 'Daily Actions' tab"),
    "Save to 'Daily Actions' tab": link("Telegram on?"),
    "Telegram on?": {"main": [[{"node": "Telegram: today's list", "type": "main", "index": 0}], []]},
}

wf = {"name": "Lab0 Daily Follow-up Agent: today's touches + stale deals", "nodes": nodes, "connections": connections,
      "settings": {"executionOrder": "v1", "timezone": "Asia/Kolkata"}, "active": False}

if __name__ == "__main__":
    out = ROOT / "workflow" / "lab0_daily_followup_agent.json"
    out.write_text(json.dumps(wf, indent=2, ensure_ascii=False))
    print(f"wrote {out} with {len(nodes)} nodes")
