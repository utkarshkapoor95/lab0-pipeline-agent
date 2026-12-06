"""Builds data/target_accounts.xlsx and data/target_accounts.csv from accounts_seed.py."""
import csv
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo
from accounts_seed import ACCOUNTS, EXCLUDED_FOUNDER_LED, MAX, score

HERE = Path(__file__).parent
rows = []
for a in ACCOUNTS:
    total, tier = score(a["scores"])
    rows.append((total, tier, a))
rows.sort(key=lambda r: -r[0])

HEAD = ["Rank", "Company", "Website", "HQ", "Platform", "Size", "Tier", "Score",
        "Platform fit /25", "Size fit /20", "Deadline /20", "Delivery pressure /20", "AI openness /10", "Region /5",
        "Summary", "Signals (with sources)", "Why now (deadline hook)", "Best angle", "Who to contact",
        "Has own AI tool?", "Missing info", "Human check", "Next step"]

def next_step(tier):
    return {"Hot": "Find named contact, human-check, send sequence", "Warm": "Verify missing info, then sequence",
            "Cold": "Nurture: re-run agent in 60 days"}[tier]

data = []
for i, (total, tier, a) in enumerate(rows, 1):
    s = a["scores"]
    data.append([
        i, a["company"], a["website"] or "(not found)", a["hq"], a["platform"], a["size"], tier, total,
        s["platform_fit"], s["size_fit"], s["deadline_exposure"], s["delivery_pressure"], s["ai_openness"], s["region"],
        a["summary"], "\n".join(f"[{t}] {e}\n{u}" for t, e, u in a["signals"]), a["deadline_hook"], a["angle"],
        ", ".join(a["roles"]), "Yes (position as complement)" if a["own_ai"] else "No",
        ", ".join(a["missing"]), "Sources checked 5 Dec 2026", next_step(tier),
    ])

wb = Workbook()
ws = wb.active
ws.title = "Accounts (scored)"
ws.append(HEAD)
for r in data:
    ws.append(r)
widths = [6, 26, 22, 26, 13, 24, 8, 8, 9, 9, 9, 10, 9, 8, 45, 70, 40, 50, 32, 16, 30, 22, 30]
for c, w in enumerate(widths, 1):
    ws.column_dimensions[get_column_letter(c)].width = w
thin = Side(style="thin", color="DDDDDD")
fills = {"Hot": "FDE2E1", "Warm": "FFF4D6", "Cold": "E8EEF5"}
for row in ws.iter_rows(min_row=2):
    tier = row[6].value
    for cell in row:
        cell.alignment = Alignment(vertical="top", wrap_text=True)
        cell.border = Border(top=thin, bottom=thin)
    row[6].fill = PatternFill("solid", fgColor=fills[tier])
    row[6].font = Font(bold=True)
    row[7].font = Font(bold=True)
for cell in ws[1]:
    cell.font = Font(bold=True, color="FFFFFF")
    cell.fill = PatternFill("solid", fgColor="1F2A24")
    cell.alignment = Alignment(vertical="center", wrap_text=True)
ws.row_dimensions[1].height = 32
ws.freeze_panes = "C2"
tab = Table(displayName="Accounts", ref=f"A1:{get_column_letter(len(HEAD))}{len(data) + 1}")
tab.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=False)
ws.add_table(tab)

# Summary sheet
sm = wb.create_sheet("Summary", 0)
sm["A1"] = "Lab0 target accounts: implementation partners (Segment A)"
sm["A1"].font = Font(bold=True, size=14)
sm["A2"] = "Built 5 Dec 2026 with AI-assisted web research. Every signal links to a public source. Scored with the rubric in the 'Rubric' tab."
sm["A4"], sm["B4"] = "Tier", "Accounts"
for c in ("A4", "B4"):
    sm[c].font = Font(bold=True)
for i, t in enumerate(["Hot", "Warm", "Cold"], 5):
    sm[f"A{i}"] = t
    sm[f"B{i}"] = f"=COUNTIF('Accounts (scored)'!G:G,\"{t}\")"
    sm[f"A{i}"].fill = PatternFill("solid", fgColor=fills[t])
sm["A8"] = "Total"
sm["B8"] = "=SUM(B5:B7)"
sm["A8"].font = Font(bold=True)
sm["A10"] = "Average score"
sm["B10"] = "=ROUND(AVERAGE('Accounts (scored)'!H2:H200),1)"
sm["A12"] = "How to use"
sm["A12"].font = Font(bold=True)
notes = [
    "1. Start with Hot accounts: find the named contact for 'Who to contact', check the sources, then send the sequence.",
    "2. Warm accounts: fill the 'Missing info' first (usually hiring signals), then re-score.",
    "3. Cold accounts: no outreach now. Re-run the agent in 60 days.",
    "4. 'Human check' records that a person verified the sources. Nothing is sent without it.",
    "5. This set is also the benchmark for the n8n agent: run it on the same companies and compare tiers.",
]
for i, n in enumerate(notes, 13):
    sm[f"A{i}"] = n
sm.column_dimensions["A"].width = 18
sm.column_dimensions["B"].width = 14

# Rubric sheet
rb = wb.create_sheet("Rubric")
rb.append(["Component", "Max", "Rule"])
rules = {
    "platform_fit": "Oracle 25 (Lab0's deepest), SAP 22, Dynamics 365 20, ServiceNow 18, Salesforce 15, Adobe AEM 15, other 5",
    "size_fit": "25 to 500 people = 20; 501 to 1,000 = 12; 10 to 24 = 8; over 1,000 = 3; unknown or conflicting = 8 to 12 (practice size used when known)",
    "deadline_exposure": "Explicit evidence they sell migration/compliance work tied to a dated hook = 20; implied = 10; none = 0",
    "delivery_pressure": "Live implementation job posts = 20; public growth claims = 10; none = 0",
    "ai_openness": "Publicly AI-first = 10; mentions AI = 5; none = 0",
    "region": "India + GCC = 5; one of them = 3; other = 1",
}
for k, m in MAX.items():
    rb.append([k, m, rules[k]])
rb.append(["Tiers", 100, "Hot >= 70, Warm 50 to 69, Cold < 50"])
rb.append([])
rb.append(["Dated hooks", "", ""])
for h in ["UAE e-invoicing: large businesses 1 Jan 2027, smaller 1 Jul 2027 (KPMG TaxNewsFlash)",
          "Dynamics NAV 2017 extended support ends 11 Jan 2027 (lab0.ai)",
          "SAP ECC 6.0 mainstream maintenance ends end of 2027 (lab0.ai)",
          "Oracle EBS 12.2 Sales & Marketing Premier Support ends Dec 2027 (lab0.ai)",
          "Adobe AEM 6.5 on-prem core support ends 28 Feb 2027, planned (lab0.ai)"]:
    rb.append(["", "", h])
for cell in rb[1]:
    cell.font = Font(bold=True)
rb.column_dimensions["A"].width = 20
rb.column_dimensions["C"].width = 110

# Excluded sheet
ex = wb.create_sheet("Founder-led or excluded")
ex.append(["Accounts", "Why not in the SDR pipeline"])
for r in EXCLUDED_FOUNDER_LED:
    ex.append(list(r))
for cell in ex[1]:
    cell.font = Font(bold=True)
ex.column_dimensions["A"].width = 55
ex.column_dimensions["B"].width = 110
for row in ex.iter_rows(min_row=2):
    for cell in row:
        cell.alignment = Alignment(wrap_text=True, vertical="top")

wb.save(HERE / "target_accounts.xlsx")
with open(HERE / "target_accounts.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(HEAD)
    w.writerows(data)
print("saved", len(data), "accounts")
