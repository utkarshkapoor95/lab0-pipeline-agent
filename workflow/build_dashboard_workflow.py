"""Generates workflow/lab0_live_dashboard.json, the third n8n workflow: a live dashboard web page.

Open  http://<your-n8n>/webhook/lab0-dashboard  in any browser. Each time the page opens, n8n:
  1. reads the pipeline (tab Sheet1) and today's to-do list (tab Daily Actions) from the Google Sheet,
  2. turns them into one web page with numbers, charts and tables,
  3. sends that page back.
So the dashboard is always current, needs no extra tool, and costs nothing.

Run:  python3 workflow/build_dashboard_workflow.py
"""
import json, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

JS_PAGE = r"""
// Builds the dashboard page from the two Sheet tabs.
const DASH_KEY = '';   // optional: set a word here, then open the page with ?key=thatword
const q = $('Open dashboard').first().json.query || {};
if (DASH_KEY && q.key !== DASH_KEY) return [{ json: { html: '<h1>Not allowed</h1>', code: 403 } }];

const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const num = v => { const n = Number(v); return Number.isFinite(n) ? n : 0; };
const safeUrl = u => /^https?:\/\//.test(u) ? u : '';
const allRows = $('Read pipeline').all().map(i => i.json).filter(r => r.company);
let actionsAll = [];
try { actionsAll = $('Read daily actions').all().map(i => i.json).filter(r => r.action); } catch (e) {}

// Latest row per company.
const latest = {};
for (const r of allRows) if (!latest[r.company] || String(r.processed_at) > String(latest[r.company].processed_at)) latest[r.company] = r;
const rows = Object.values(latest).sort((a, b) => num(b.score) - num(a.score));
const count = f => rows.filter(f).length;
const hot = count(r => r.tier === 'Hot'), warm = count(r => r.tier === 'Warm'), cold = count(r => r.tier === 'Cold');
const ready = count(r => r.status === 'ready_for_review'), review = count(r => r.status === 'needs_review');
const sent = count(r => /\d{4}-\d{2}-\d{2}/.test(String(r.human_check || '')));
const avg = rows.length ? Math.round(rows.reduce((s, r) => s + num(r.score), 0) / rows.length) : 0;
const lastRun = rows.map(r => String(r.processed_at || '')).sort().pop() || '';
const COLORS = { Hot: '#ff6b4a', Warm: '#f5b83d', Cold: '#5b8def' };

// Donut of tiers (SVG).
function donut(parts) {
  const total = parts.reduce((s, p) => s + p.v, 0) || 1; let a = -Math.PI / 2; const R = 70, r = 44, cx = 90, cy = 90;
  const segs = parts.filter(p => p.v > 0).map(p => {
    const a2 = a + (p.v / total) * Math.PI * 2, large = a2 - a > Math.PI ? 1 : 0;
    const pt = (rad, ang) => `${cx + rad * Math.cos(ang)},${cy + rad * Math.sin(ang)}`;
    const d = p.v === total ? `M${cx},${cy - R}A${R},${R} 0 1 1 ${cx - 0.01},${cy - R}L${cx - 0.01},${cy - r}A${r},${r} 0 1 0 ${cx},${cy - r}Z`
      : `M${pt(R, a)}A${R},${R} 0 ${large} 1 ${pt(R, a2)}L${pt(r, a2)}A${r},${r} 0 ${large} 0 ${pt(r, a)}Z`;
    a = a2; return `<path d="${d}" fill="${p.c}"><title>${esc(p.k)}: ${p.v}</title></path>`;
  }).join('');
  return `<svg viewBox="0 0 180 180" class="donut">${segs}<text x="90" y="88" class="dn">${rows.length}</text><text x="90" y="108" class="dl">accounts</text></svg>`;
}
const legend = [['Hot', hot], ['Warm', warm], ['Cold', cold]].map(([k, v]) => `<div class="lg"><i style="background:${COLORS[k]}"></i>${k}<b>${v}</b></div>`).join('');

// Score bars per company.
const bars = rows.map(r => `<div class="bar"><span class="bn" title="${esc(r.company)}">${esc(r.company)}</span><span class="bt"><span class="bf" style="width:${Math.min(100, num(r.score))}%;background:${COLORS[r.tier] || '#888'}"></span></span><span class="bv">${num(r.score)}</span></div>`).join('')
  + `<div class="m" style="margin-top:8px">Hot is 70 or more, Warm 50 to 69, Cold below 50.</div>`;

// Platform mix.
const plat = {}; rows.forEach(r => { const p = String(r.platform || 'Unknown').split(/[\/,(]/)[0].trim() || 'Unknown'; plat[p] = (plat[p] || 0) + 1; });
const pmax = Math.max(1, ...Object.values(plat));
const platBars = Object.entries(plat).sort((a, b) => b[1] - a[1]).map(([k, v]) => `<div class="bar"><span class="bn">${esc(k)}</span><span class="bt"><span class="bf" style="width:${(v / pmax) * 100}%;background:#5fd39a"></span></span><span class="bv">${v}</span></div>`).join('');

// Funnel.
const funnel = [['Researched', rows.length], ['Hot or Warm', hot + warm], ['Passed quality check', ready], ['Email 1 sent', sent]];
const fmax = Math.max(1, rows.length);
const funnelHtml = funnel.map(([k, v]) => `<div class="fn"><div class="ff" style="width:${Math.max(4, (v / fmax) * 100)}%"></div><span>${k}</span><b>${v}</b></div>`).join('');

// Today's actions (latest date in the Daily Actions tab).
const aDate = actionsAll.map(a => String(a.date || '')).sort().pop() || '';
const todays = actionsAll.filter(a => String(a.date) === aDate && a.company !== '-');
const actHtml = todays.length ? `<table><tr><th>Channel</th><th>Company</th><th>What to do</th><th>Message</th></tr>${todays.map(a => `<tr><td><span class="chip">${esc(a.channel)}</span></td><td><b>${esc(a.company)}</b><div class="m">${esc(a.tier)} ${esc(a.score)}</div></td><td>${esc(a.action)}<div class="m">${esc(a.why)}</div></td><td>${a.message_to_send ? `<details><summary>Show</summary><pre>${esc(a.message_to_send)}</pre></details>` : ''}</td></tr>`).join('')}</table>`
  : `<p class="m">${aDate ? 'Nothing due on ' + esc(aDate) + '.' : 'The Daily Follow-up Agent has not run yet.'}</p>`;

// Accounts table.
const statusChip = s => ({ ready_for_review: ['Ready to send', 'ok'], needs_review: ['Needs review', 'warn'], nurture_later: ['Nurture later', 'mute'] }[s] || [s, 'mute']);
const sigLinks = s => String(s || '').split('\n').filter(Boolean).map(line => { const m = line.match(/\((https?:\/\/[^)\s]+)\)\s*$/); const t = line.replace(/\s*\(https?:\/\/[^)]+\)\s*$/, ''); return `<li>${esc(t)}${m && safeUrl(m[1]) ? ` <a href="${esc(m[1])}" target="_blank" rel="noopener">source</a>` : ''}</li>`; }).join('');
const acctHtml = rows.map(r => { const [lbl, cls] = statusChip(r.status); return `<tr>
<td><b>${esc(r.company)}</b><div class="m">${esc(r.website)} · ${esc(r.hq)}</div></td>
<td>${esc(r.platform)}</td>
<td style="white-space:nowrap"><span class="tier" style="background:${COLORS[r.tier] || '#888'}">${esc(r.tier)}</span> <b>${num(r.score)}</b></td>
<td><span class="st ${cls}">${esc(lbl)}</span></td>
<td>${esc(r.best_angle)}<details><summary>Research, emails and call brief</summary>
<h4>Why now</h4><p>${esc(r.why_now || r.deadline_hook)}</p>
<h4>Evidence</h4><ul>${sigLinks(r.signals)}</ul>
<h4>Contact</h4><p>${esc(r.persona)} (${esc(r.target_roles)})</p>
${r.email_1 ? `<h4>Email 1: ${esc(r.email_1_subject)}</h4><pre>${esc(r.email_1)}</pre>` : ''}
${r.linkedin_note ? `<h4>LinkedIn note</h4><pre>${esc(r.linkedin_note)}</pre>` : ''}
${r.discovery_questions ? `<h4>Discovery questions</h4><pre>${esc(r.discovery_questions)}</pre>` : ''}
${r.qa_issues ? `<h4>Quality check notes</h4><p class="m">${esc(r.qa_issues)}</p>` : ''}
</details></td></tr>`; }).join('');

const tile = (k, v, sub) => `<div class="tile"><div class="tv">${v}</div><div class="tk2">${k}</div>${sub ? `<div class="m">${sub}</div>` : ''}</div>`;
const html = `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lab0 Pipeline Dashboard</title><style>
:root{--bg:#0d1210;--card:#141b18;--line:#24302b;--txt:#e7ece9;--mut:#93a39b;--acc:#5fd39a}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--txt);font:15px/1.5 -apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif}
.wrap{max-width:1200px;margin:0 auto;padding:24px 16px 60px}h1{margin:0;font-size:26px}h2{font-size:17px;margin:0 0 12px}
.sub{color:var(--mut);margin:4px 0 20px}.grid{display:grid;gap:14px}.tiles{grid-template-columns:repeat(auto-fit,minmax(140px,1fr))}
.two{grid-template-columns:repeat(auto-fit,minmax(440px,1fr))}@media(max-width:960px){.two{grid-template-columns:1fr}}.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px}
.tile{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px}.tv{font-size:30px;font-weight:700}.tk2{color:var(--mut);font-size:13px}
.m{color:var(--mut);font-size:12.5px}.donut{width:180px;height:180px}.dn{fill:var(--txt);font-size:30px;font-weight:700;text-anchor:middle}.dl{fill:var(--mut);font-size:12px;text-anchor:middle}
.dwrap{display:flex;align-items:center;gap:24px;flex-wrap:wrap}.lg{display:flex;align-items:center;gap:8px;margin:6px 0}.lg i{width:12px;height:12px;border-radius:3px;display:inline-block}.lg b{margin-left:auto;padding-left:16px}
.bar{display:grid;grid-template-columns:150px 1fr 34px;gap:10px;align-items:center;margin:6px 0}.bn{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:13px}
.bt{background:#1d2622;border-radius:6px;height:14px;overflow:hidden}.bf{display:block;height:100%;border-radius:6px}.bv{text-align:right;font-weight:600;font-size:13px}
.ticks{position:relative;height:16px;margin-left:160px;margin-right:44px}.tk{position:absolute;transform:translateX(-50%);font-size:11px;color:var(--mut)}
.fn{position:relative;background:#1d2622;border-radius:8px;height:34px;margin:8px 0;display:flex;align-items:center;padding:0 12px;overflow:hidden}
.ff{position:absolute;left:0;top:0;bottom:0;background:linear-gradient(90deg,#2f8f62,#5fd39a);opacity:.55}.fn span,.fn b{position:relative}.fn b{margin-left:auto}
table{width:100%;border-collapse:collapse;font-size:13.5px}th,td{text-align:left;padding:10px 8px;border-top:1px solid var(--line);vertical-align:top}th{color:var(--mut);font-weight:600;border-top:0}
.tier{color:#111;font-weight:700;border-radius:6px;padding:1px 7px;font-size:12px}.st{border-radius:999px;padding:2px 9px;font-size:12px;white-space:nowrap}
.ok{background:#1f4d36;color:#8ff0bd}.warn{background:#5a4417;color:#ffd27a}.mute{background:#26302c;color:var(--mut)}.chip{background:#1f3550;color:#9cc4ff;border-radius:6px;padding:1px 7px;font-size:12px}
details summary{cursor:pointer;color:var(--acc);font-size:12.5px;margin-top:6px}pre{white-space:pre-wrap;background:#0f1513;border:1px solid var(--line);border-radius:8px;padding:10px;font:12.5px/1.5 ui-monospace,Menlo,Consolas,monospace}
h4{margin:12px 0 4px;font-size:13px}a{color:var(--acc)}.tablewrap{overflow-x:auto}footer{color:var(--mut);font-size:12px;margin-top:24px}
@media(max-width:560px){.bar{grid-template-columns:100px 1fr 30px}.ticks{margin-left:110px}}
</style></head><body><div class="wrap">
<h1>Lab0 Pipeline Dashboard</h1>
<div class="sub">Implementation partners researched, scored and drafted by the Lab0 Pipeline Agent. Live from the pipeline sheet. Last agent run: ${esc(lastRun.slice(0, 16).replace('T', ' '))} UTC</div>
<div class="grid tiles">${tile('Accounts researched', rows.length)}${tile('Hot (70+)', hot)}${tile('Warm (50 to 69)', warm)}${tile('Average score', avg, 'out of 100')}${tile('Ready to send', ready, 'passed every quality check')}${tile('Needs review', review, 'flagged by the quality check')}${tile('Email 1 sent', sent)}</div>
<div class="grid two" style="margin-top:14px">
<div class="card"><h2>Tier split</h2><div class="dwrap">${donut([{ k: 'Hot', v: hot, c: COLORS.Hot }, { k: 'Warm', v: warm, c: COLORS.Warm }, { k: 'Cold', v: cold, c: COLORS.Cold }])}<div>${legend}</div></div></div>
<div class="card"><h2>Pipeline funnel</h2>${funnelHtml}</div>
<div class="card"><h2>Fit score by company</h2>${bars || '<p class="m">No accounts yet.</p>'}</div>
<div class="card"><h2>Platform mix</h2>${platBars || '<p class="m">No accounts yet.</p>'}</div>
</div>
<div class="card" style="margin-top:14px"><h2>Today's actions ${aDate ? '<span class="m">(' + esc(aDate) + ')</span>' : ''}</h2><div class="tablewrap">${actHtml}</div></div>
<div class="card" style="margin-top:14px"><h2>Accounts</h2><div class="tablewrap"><table><tr><th>Company</th><th>Platform</th><th>Tier</th><th>Status</th><th>Best angle</th></tr>${acctHtml}</table></div></div>
<footer>Every signal links to the public page it came from. Nothing is sent to any company without a human check. Built by Utkarsh Kapoor with n8n, Tavily, Groq, Google Sheets and HubSpot.</footer>
</div></body></html>`;
return [{ json: { html, code: 200 } }];
"""


def node(name, ntype, version, pos, params, **extra):
    n = {"parameters": params, "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, "lab0-dash-" + name)), "name": name,
         "type": ntype, "typeVersion": version, "position": pos}
    n.update(extra)
    return n


SHEET_URL = "PASTE_YOUR_GOOGLE_SHEET_URL"
SHEETS_CRED = {"googleApi": {"id": "REPLACE_SHEETS", "name": "Google Service Account account"}}


def read_tab(name, tab, pos, **extra):
    return node(name, "n8n-nodes-base.googleSheets", 4.5, pos, {
        "authentication": "serviceAccount", "operation": "read",
        "documentId": {"__rl": True, "mode": "url", "value": SHEET_URL},
        "sheetName": {"__rl": True, "mode": "name", "value": tab}, "options": {}},
        credentials=SHEETS_CRED, alwaysOutputData=True, executeOnce=True, **extra)


nodes = [
    node("Open dashboard", "n8n-nodes-base.webhook", 2, [0, 0],
         {"httpMethod": "GET", "path": "lab0-dashboard", "responseMode": "responseNode", "options": {}},
         webhookId="lab0-dashboard"),
    read_tab("Read pipeline", "Sheet1", [220, 0]),
    read_tab("Read daily actions", "Daily Actions", [440, 0], onError="continueRegularOutput"),
    node("Build page", "n8n-nodes-base.code", 2, [660, 0], {"jsCode": JS_PAGE.strip()}, executeOnce=True),
    node("Send page", "n8n-nodes-base.respondToWebhook", 1.1, [880, 0], {
        "respondWith": "text", "responseBody": "={{ $json.html }}",
        "options": {"responseCode": "={{ $json.code }}",
                    "responseHeaders": {"entries": [{"name": "Content-Type", "value": "text/html; charset=utf-8"},
                                                    {"name": "Cache-Control", "value": "no-store"}]}}}),
]
connections = {
    "Open dashboard": {"main": [[{"node": "Read pipeline", "type": "main", "index": 0}]]},
    "Read pipeline": {"main": [[{"node": "Read daily actions", "type": "main", "index": 0}]]},
    "Read daily actions": {"main": [[{"node": "Build page", "type": "main", "index": 0}]]},
    "Build page": {"main": [[{"node": "Send page", "type": "main", "index": 0}]]},
}
wf = {"name": "Lab0 Live Dashboard: web page from the pipeline sheet", "nodes": nodes, "connections": connections,
      "settings": {"executionOrder": "v1", "timezone": "Asia/Kolkata"}, "active": False}

if __name__ == "__main__":
    out = ROOT / "workflow" / "lab0_live_dashboard.json"
    out.write_text(json.dumps(wf, indent=2, ensure_ascii=False))
    print(f"wrote {out} with {len(nodes)} nodes")
