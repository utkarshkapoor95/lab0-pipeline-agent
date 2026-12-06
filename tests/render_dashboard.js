// Renders the dashboard page from sample rows (the 20 researched accounts) to tests/dashboard_preview.html.
const fs = require('fs');
const wf = require('../workflow/lab0_live_dashboard.json');
const code = wf.nodes.find(n => n.name === 'Build page').parameters.jsCode;
const rows = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const actions = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const data = { 'Open dashboard': [{ json: { query: {} } }], 'Read pipeline': rows.map(j => ({ json: j })), 'Read daily actions': actions.map(j => ({ json: j })) };
const $ = n => ({ first: () => data[n][0], all: () => data[n] });
const out = new Function('$', code)($);
fs.writeFileSync(__dirname + '/dashboard_preview.html', out[0].json.html);
console.log('status', out[0].json.code, 'bytes', out[0].json.html.length);
