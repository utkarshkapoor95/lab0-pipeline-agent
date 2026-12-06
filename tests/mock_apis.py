"""Fake Tavily + Groq + HubSpot server for testing the n8n workflow without real keys.
Run: python3 tests/mock_apis.py  (listens on 127.0.0.1:8787, logs requests to tests/mock_log.jsonl)
"""
import json, re
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

LOG = Path(__file__).parent / "mock_log.jsonl"
LOG.write_text("")


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def groq_reply(obj):
    return {"choices": [{"message": {"role": "assistant", "content": json.dumps(obj)}}], "usage": {"total_tokens": 2500}}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        with LOG.open("a") as f:
            f.write(json.dumps({"path": self.path, "auth": self.headers.get("Authorization"), "body": body}) + "\n")

        if self.path == "/search":
            q = body.get("query", "")
            name = (re.findall(r'"([^"]+)"', q) or ["unknown"])[0]
            if "Cold" in name:
                return self.send({"results": []} if "hiring" in q else {"results": [
                    {"title": f"{name} home", "url": f"https://{slug(name)}.example/", "content": "Small consultancy."}]})
            if "hiring" in q:
                res = [{"title": f"{name} hiring Project Manager", "url": f"https://jobs.example/{slug(name)}-pm", "content": f"{name} is hiring a Project Manager and Fusion consultants."}]
            elif "migration" in q:
                res = [{"title": f"{name} UAE e-invoicing", "url": f"https://news.example/{slug(name)}-einvoicing", "content": f"{name} offers UAE e-invoicing projects for 2027 go-lives."}]
            else:
                res = [{"title": f"{name} profile", "url": f"https://dir.example/{slug(name)}", "content": f"{name} is an Oracle partner with 120 employees in India and UAE."},
                       {"title": "dup", "url": f"https://dir.example/{slug(name)}", "content": "duplicate"}]
            return self.send({"query": q, "results": res})

        if self.path == "/chat/completions":
            system = body["messages"][0]["content"]
            user = body["messages"][1]["content"]
            if "B2B research analyst" in system:
                name = re.search(r"Company: (.+)", user).group(1).strip()
                urls = re.findall(r"URL: (\S+)", user)
                cold = "Cold" in name
                sig = [] if cold else [
                    {"type": "hiring", "evidence": "Hiring a Project Manager", "source_url": next((u for u in urls if "jobs." in u), "")},
                    {"type": "deadline", "evidence": "UAE e-invoicing work", "source_url": next((u for u in urls if "news." in u), "")},
                    {"type": "ai", "evidence": "Invented claim", "source_url": "https://made-up.example/ai"},
                ]
                return self.send(groq_reply({
                    "company": name, "website": "", "hq": "India", "primary_platform": "Oracle", "platforms": ["Oracle"],
                    "size_estimate": "~120", "segment": "SI", "summary": f"{name} is an Oracle partner.", "signals": sig,
                    "scores": {"platform_fit": 25, "size_fit": 8 if cold else 20, "deadline_exposure": 0 if cold else 20,
                               "delivery_pressure": 0 if cold else 20, "ai_openness": 10, "region": 3 if cold else 5},
                    "deadline_hook": "UAE e-invoicing 1 Jan 2027", "own_ai_accelerator": False,
                    "target_roles": ["Head of Delivery", "CEO"], "best_angle": "Capacity is the constraint.",
                    "disqualifiers": [], "missing_info": ["fixed-bid share"], "confidence": "medium"}))
            acc = json.loads(re.search(r"Account research \(validated JSON\): (\{.*\})", user, re.S).group(1).split("\nWrite for persona")[0])
            if "first-touch" in system:
                c = acc["company"]
                return self.send(groq_reply({
                    "email_1": {"subject": f"PM hire at {c}", "body": f"Hi {{first name}},\n\n{c} is hiring a Project Manager while taking on UAE e-invoicing work for 2027. Lab0 agents draft the design documents and test scripts, and your consultants approve every output. Worth a look on one project?\n\nUtkarsh, Lab0"},
                    "linkedin_note": f"Saw {c} is hiring PMs. Lab0 agents draft delivery docs; your team approves. Open to compare notes?",
                    "email_2": {"subject": "fixed-bid", "body": "Short follow-up on margin."},
                    "email_3": {"subject": "closing the loop", "body": "Last note from me."},
                    "signal_used": "hiring", "persona": "Head of Delivery"}))
            return self.send(groq_reply({
                "snapshot": "x", "why_now": "Hiring + e-invoicing", "hypothesis": "capacity",
                "likely_pains": ["seniors write docs"], "questions": ["How do projects run today?", "Where do they stall?"],
                "objections": [{"objection": "We have AI", "response": "Complement"}],
                "qualification": {"need": "", "authority": "", "timing": "", "budget": ""},
                "pilot_idea": "One EBS-to-Fusion move", "red_flags": []}))

        if self.path == "/crm/v3/objects/companies/search":
            return self.send({"total": 0, "results": []})
        if self.path == "/crm/v3/objects/companies":
            return self.send({"id": "9001", "properties": body.get("properties")}, 201)
        if self.path == "/crm/v3/objects/deals":
            return self.send({"id": "5001", "properties": body.get("properties")}, 201)
        self.send({"error": "not found"}, 404)


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", 8787), H).serve_forever()
