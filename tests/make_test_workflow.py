"""Makes a test copy of the workflow that talks to the fake server (tests/mock_apis.py)."""
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
wf = json.loads((ROOT / "workflow" / "lab0_pipeline_agent.json").read_text())
wf["id"] = "lab0testrun01"
wf["name"] = "TEST " + wf["name"]
wf["active"] = False
nodes = []
for n in wf["nodes"]:
    if n["name"] == "Form: research one company":
        continue  # CLI runs start from the manual trigger
    if n["name"] in ("Save to Google Sheet", "Telegram: Hot account"):
        n["disabled"] = True
    if n["name"] == "Account list":
        n["parameters"]["jsCode"] = re.sub(r"const accounts = \[.*?\];", 'const accounts = [{"company":"Conneqtion Group","website":"conneqtiongroup.com","platform_hint":"Oracle"},{"company":"CloudFronts","website":"cloudfronts.com","platform_hint":"Dynamics 365"},{"company":"Tiny Cold Co","website":"","platform_hint":""}];', n["parameters"]["jsCode"], flags=re.S)
    if n["name"] == "Normalize + config":
        js = n["parameters"]["jsCode"]
        for k, v in {"TAVILY_URL": "http://127.0.0.1:8787", "GROQ_URL": "http://127.0.0.1:8787", "HUBSPOT_URL": "http://127.0.0.1:8787"}.items():
            js = re.sub(rf'"{k}": "[^"]+"', f'"{k}": "{v}"', js)
        js = js.replace('"WAIT_SECONDS": 65', '"WAIT_SECONDS": 1').replace('"USE_HUBSPOT": false', '"USE_HUBSPOT": true')
        n["parameters"]["jsCode"] = js
    nodes.append(n)
wf["nodes"] = nodes
wf["connections"].pop("Form: research one company", None)
(ROOT / "tests" / "test_workflow.json").write_text(json.dumps(wf, indent=2))

creds = [{"id": cid, "name": name, "type": "httpHeaderAuth", "data": {"name": "Authorization", "value": "Bearer test-key"}}
         for cid, name in [("REPLACE_TAVILY", "Tavily API (Bearer)"), ("REPLACE_GROQ", "Groq API (Bearer)"), ("REPLACE_HUBSPOT", "HubSpot Private App (Bearer)")]]
(ROOT / "tests" / "test_credentials.json").write_text(json.dumps(creds, indent=2))
print("test workflow + credentials written")
