"""Creates the demo statements in samples/ (made-up people and payments, no real data).
Layouts follow the public PhonePe, Google Pay, Paytm and bank statement formats."""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

random.seed(11)
OUT = Path(__file__).resolve().parent.parent / "samples"
START = date(2026, 9, 1)
DAYS = 91

merchants = [("SWIGGY", 180, 520), ("ZOMATO", 150, 480), ("BIGBASKET", 400, 1800), ("HP PETROL PUMP", 300, 900),
             ("AIRTEL PREPAID", 299, 299), ("SRI ANNAPOORNA HOTEL", 120, 450), ("AMAZON PAY", 250, 3200),
             ("APOLLO PHARMACY", 90, 900), ("UBER INDIA", 120, 420), ("ZEPTO", 150, 700)]
people = ["Ravi Kumar", "Lakshmi S", "Arun Prakash", "Meena Devi"]
txs = []
ref = 400000000000
for i in range(DAYS):
    d = START + timedelta(days=i)
    for _ in range(random.choice([1, 2, 2, 3])):
        m, lo, hi = random.choice(merchants)
        if d.month == 11 and m in ("SWIGGY", "ZOMATO"):
            lo, hi = lo * 2, hi * 2  # unusual spike in November
        ref += random.randint(1000, 90000)
        txs.append({"d": d, "t": f"{random.randint(8, 22):02d}:{random.choice(['05','18','32','47'])}", "party": m,
                    "amt": random.randint(lo, hi), "dir": "debit", "ref": str(ref)})
    if random.random() < 0.15:
        ref += 777
        txs.append({"d": d, "t": "19:10", "party": random.choice(people), "amt": random.randint(200, 2500), "dir": "debit", "ref": str(ref)})
    if random.random() < 0.08:
        ref += 555
        txs.append({"d": d, "t": "11:40", "party": random.choice(people), "amt": random.randint(500, 3000), "dir": "credit", "ref": str(ref)})
for mth in (9, 10, 11):
    for party, day, amt in [("NETFLIX", 5, 199), ("BAJAJ FINANCE EMI", 7, 4850), ("HOUSE OWNER RENT", 2, 9000)]:
        ref += 999
        txs.append({"d": date(2026, mth, day), "t": "09:00", "party": party, "amt": amt, "dir": "debit", "ref": str(ref)})
    ref += 321
    txs.append({"d": date(2026, mth, 1), "t": "10:00", "party": "ACME SOFTWARE PVT LTD SALARY", "amt": 62000, "dir": "credit", "ref": str(ref)})
txs.sort(key=lambda x: (x["d"], x["t"]))

phonepe = [t for i, t in enumerate(txs) if i % 2 == 0]
gpay = [t for i, t in enumerate(txs) if i % 2 == 1]


def pdf(path, header, rows, fmt):
    c = canvas.Canvas(str(path), pagesize=A4)
    w, h = A4
    y = h - 60
    for line in header:
        c.setFont("Helvetica-Bold" if line is header[0] else "Helvetica", 11)
        c.drawString(40, y, line)
        y -= 16
    y -= 8
    c.setFont("Helvetica", 9)
    for t in rows:
        for line in fmt(t):
            if y < 50:
                c.showPage()
                c.setFont("Helvetica", 9)
                y = h - 50
            c.drawString(40, y, line)
            y -= 12
        y -= 6
    c.save()


def tt(t):
    h, m = map(int, t["t"].split(":"))
    return f"{(h - 1) % 12 + 1:02d}:{m:02d} {'pm' if h >= 12 else 'am'}"


pdf(OUT / "phonepe_statement_sample.pdf",
    ["PhonePe", "Transaction Statement for 98XXXXXX10", "Sep 01, 2026 - Nov 30, 2026", "Date Transaction Details Type Amount"],
    phonepe, lambda t: [t["d"].strftime("%b %d, %Y"), tt(t),
                        f"{'Paid to' if t['dir'] == 'debit' else 'Received from'} {t['party']} {t['dir'].upper()} ₹{t['amt']}",
                        "Transaction ID T26" + t["ref"][:10], f"UTR No. {t['ref']}",
                        f"{'Debited from' if t['dir'] == 'debit' else 'Credited to'} XX4321"])
pdf(OUT / "gpay_statement_sample.pdf",
    ["Transaction statement", "Google Pay", "01 September 2026 - 30 November 2026", "Date & time Transaction details Amount"],
    gpay, lambda t: [t["d"].strftime("%d %b, %Y"), tt(t).upper(),
                     f"{'Paid to' if t['dir'] == 'debit' else 'Received from'} {t['party']}",
                     f"UPI Transaction ID: {t['ref']}", "Paid by Canara Bank 4321", f"₹{t['amt']}"])

# Bank statement: every UPI payment from both apps (so all are duplicates) plus ATM and interest
with open(OUT / "bank_statement_sample.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Canara Bank - Statement of account"])
    w.writerow(["Account: XXXXXXXX4321", "", "", "", "", ""])
    w.writerow([])
    w.writerow(["Txn Date", "Narration", "Chq/Ref No", "Withdrawal Amt", "Deposit Amt", "Balance"])
    bal = 25000
    for t in txs[:60]:
        bal += -t["amt"] if t["dir"] == "debit" else t["amt"]
        w.writerow([t["d"].strftime("%d/%m/%Y"), f"UPI/{'DR' if t['dir'] == 'debit' else 'CR'}/{t['ref']}/{t['party']}/CNRB/pay",
                    t["ref"], t["amt"] if t["dir"] == "debit" else "", t["amt"] if t["dir"] == "credit" else "", bal])
    w.writerow(["15/10/2026", "ATM WDL GANAPATHY COIMBATORE", "", 3000, "", bal - 3000])
    w.writerow(["30/09/2026", "SB INT PD", "", "", 214, bal - 2786])

wb = Workbook()
ws = wb.active
ws.title = "Passbook Payment History"
ws.append(["Date", "Time", "Transaction Details", "Other Transaction Details (UPI ID or A/c No)", "Your Account",
           "Amount", "UPI Ref No.", "Order ID", "Remarks", "Tags", "Comment"])
for i in range(25):
    d = date(2026, 11, 1) + timedelta(days=i)
    ref += 4321
    ws.append([d.strftime("%d/%m/%Y"), "18:30", "Paid to Chai Point Ganapathy", "chaipoint@paytm", "Canara Bank - 21",
               f"-{random.randint(40, 160)}.00", str(ref), "", "", "#Food", ""])
wb.save(OUT / "paytm_statement_sample.xlsx")
print("ok", len(txs), "transactions")
