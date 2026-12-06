"""Builds deliverables/Lab0_GTM_Proof_Pack.pdf (needs pandoc and Google Chrome)."""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "data"))
from accounts_seed import ACCOUNTS, score  # noqa: E402

rows = sorted(((score(a["scores"]), a) for a in ACCOUNTS), key=lambda r: -r[0][0])
md = ["# Lab0 Pipeline Agent: GTM proof pack", "", "*Utkarsh Kapoor · utkarshkapoor1995@gmail.com · 5 Dec 2026*", "",
      "I built the agent Lab0's first GTM hire would use, then used it to do the job: find implementation partners who fit Lab0, "
      "score them on evidence, write outreach tied to a real signal and prepare the first call. Nothing has been sent to any company.", "",
      "**What's inside:** 20 researched partners (5 Hot, 6 Warm, 9 Cold), 3 outreach sequences, 1 discovery brief, a 30-day plan, "
      "and the n8n workflow (tested end to end in n8n 2.50.7: 26 nodes, 0 errors).", "",
      "## Scored accounts", "", "| # | Account | Platform | Tier | Score | Angle |",
      "|--|------------|--------|-----|-----|--------------------------------|"]
for i, ((t, tier), a) in enumerate(rows, 1):
    md.append(f"| {i} | {a['company']} | {a['platform']} | {tier} | {t} | {a['angle'] if tier != 'Cold' else 'Nurture; re-run in 60 days'} |")
md.append("\nScoring: platform fit 25, size fit 20, deadline exposure 20, delivery pressure 20, AI openness 10, region 5. "
          "Hot ≥ 70, Warm 50 to 69. Every signal's source link is in `data/target_accounts.xlsx`.\n")
for f in ["outreach_samples.md", "discovery_brief_conneqtion.md", "30_day_gtm_plan.md"]:
    t = (ROOT / "deliverables" / f).read_text()
    if t.startswith("# "):
        t = "#" + t  # demote to section heading
    md.append('\n<div class="pb"></div>\n\n' + t)

CSS = """body{font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;font-size:11pt;line-height:1.5;color:#1b1f1d;max-width:780px;margin:0 auto}
h1{font-size:22pt;margin:0 0 4px;color:#0f3d2a}h2{font-size:15pt;color:#0f3d2a;border-bottom:2px solid #d9e7df;padding-bottom:3px;margin-top:22px}h3{font-size:12pt}
table{border-collapse:collapse;width:100%;font-size:9pt}th,td{border:1px solid #d5ddd8;padding:4px 6px;vertical-align:top;text-align:left}th{background:#eef5f1}
blockquote{border-left:3px solid #5fb58a;margin:6px 0;padding:4px 12px;background:#f6faf8;color:#222}
a{color:#17663f}.pb{page-break-after:always}code{font-size:9pt}hr{border:0;border-top:1px solid #ddd}@page{size:A4;margin:16mm 15mm}"""

tmp_md, tmp_html = Path("/tmp/pack.md"), Path("/tmp/pack.html")
tmp_md.write_text("\n".join(md))
subprocess.run(["pandoc", str(tmp_md), "-f", "markdown", "-t", "html5", "-s", "--metadata", "pagetitle=Lab0 GTM Proof Pack", "-o", str(tmp_html)], check=True)
tmp_html.write_text(tmp_html.read_text().replace("</head>", f"<style>{CSS}</style></head>"))
out = ROOT / "deliverables" / "Lab0_GTM_Proof_Pack.pdf"
subprocess.run(["google-chrome", "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                f"--print-to-pdf={out}", f"file://{tmp_html}"], check=True, capture_output=True)
print("wrote", out)
