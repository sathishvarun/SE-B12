"""The other கணக்குகள்: petty cash, credit book, loans and EMIs, gold loans, hand loans (கைமாத்து),
chit funds (சீட்டு) and bills. Every number here is calculated in Python, never by the AI."""
import calendar
import io
import time
from datetime import date, datetime, timedelta

from . import db

SCHEMA = """
CREATE TABLE IF NOT EXISTS cash_entries (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, date TEXT NOT NULL, kind TEXT NOT NULL,
  amount REAL NOT NULL, category TEXT NOT NULL, person TEXT DEFAULT '', note TEXT DEFAULT '', created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS cash_closes (
  user_id INTEGER NOT NULL, date TEXT NOT NULL, book_balance REAL NOT NULL, counted REAL NOT NULL, note TEXT DEFAULT '',
  closed_at REAL NOT NULL, PRIMARY KEY(user_id, date));
CREATE TABLE IF NOT EXISTS credit_parties (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, name TEXT NOT NULL, phone TEXT DEFAULT '',
  kind TEXT NOT NULL, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS credit_entries (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, party_id INTEGER NOT NULL, date TEXT NOT NULL,
  kind TEXT NOT NULL, amount REAL NOT NULL, due_date TEXT DEFAULT '', note TEXT DEFAULT '', created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS loans (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, kind TEXT NOT NULL, name TEXT NOT NULL,
  lender TEXT DEFAULT '', principal REAL NOT NULL, rate REAL NOT NULL DEFAULT 0, rate_basis TEXT NOT NULL DEFAULT 'year',
  tenure_months INTEGER NOT NULL DEFAULT 0, start_date TEXT NOT NULL, due_date TEXT DEFAULT '', grams REAL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'open', note TEXT DEFAULT '', created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS loan_payments (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, loan_id INTEGER NOT NULL, date TEXT NOT NULL,
  amount REAL NOT NULL, kind TEXT NOT NULL DEFAULT 'payment', note TEXT DEFAULT '', created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS chits (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, name TEXT NOT NULL, organiser TEXT DEFAULT '',
  chit_value REAL NOT NULL, months INTEGER NOT NULL, monthly_amount REAL NOT NULL, start_date TEXT NOT NULL,
  prize_month INTEGER, prize_amount REAL, status TEXT NOT NULL DEFAULT 'open', created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS chit_payments (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, chit_id INTEGER NOT NULL, month_no INTEGER NOT NULL,
  date TEXT NOT NULL, paid REAL NOT NULL, dividend REAL NOT NULL DEFAULT 0, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS bills (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, name TEXT NOT NULL, category TEXT NOT NULL,
  amount REAL NOT NULL, repeat TEXT NOT NULL, next_due TEXT NOT NULL, book TEXT NOT NULL DEFAULT 'home',
  last_paid TEXT DEFAULT '', created_at REAL NOT NULL);
CREATE INDEX IF NOT EXISTS idx_cash_user ON cash_entries(user_id, date);
CREATE INDEX IF NOT EXISTS idx_credit_user ON credit_entries(user_id, party_id);
"""

CASH_IN = ["Shop sales (cash)", "Customer paid credit", "Owner put in", "Other cash in"]
CASH_OUT = ["Purchase", "Tea and snacks", "Transport", "Staff salary or advance", "Electricity and bills", "Rent",
            "Repairs", "Owner took for home", "Paid supplier", "Other cash out"]
LOAN_KINDS = {"home": "Home loan", "vehicle": "Vehicle loan", "business": "Business loan", "personal": "Personal loan",
              "education": "Education loan", "gold": "Gold loan", "lent": "Money I lent (கைமாத்து)",
              "borrowed": "Money I borrowed (கைமாத்து)", "other": "Other loan"}
BILL_REPEAT = {"monthly": 1, "bimonthly": 2, "quarterly": 3, "halfyearly": 6, "yearly": 12, "once": 0}
BILL_CATS = ["Electricity", "Rent", "Internet and phone", "Insurance", "School fees", "Water", "Gas", "Property tax",
             "Subscription", "Other"]
BOOK_SETTINGS = {"cash": "book_cash", "credit": "book_credit", "loans": "book_loans", "chits": "book_chits",
                 "bills": "book_bills"}


def init():
    with db.tx() as c:
        c.executescript(SCHEMA)
        for k in BOOK_SETTINGS.values():
            c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, "1"))


def today() -> date:
    return date.today()


def d(s: str) -> date:
    return datetime.strptime(s[:10], "%Y-%m-%d").date()


def add_months(dt: date, n: int) -> date:
    m = dt.month - 1 + n
    y, m = dt.year + m // 12, m % 12 + 1
    return date(y, m, min(dt.day, calendar.monthrange(y, m)[1]))


def months_between(a: date, b: date) -> int:
    n = (b.year - a.year) * 12 + (b.month - a.month)
    return n - (1 if b.day < a.day else 0)


# ------------------------------------------------------------ petty cash

def cash_book(user_id: int, day: str | None = None) -> dict:
    rows = [dict(r) for r in db.q("SELECT * FROM cash_entries WHERE user_id=? ORDER BY date, id", (user_id,))]
    day = day or today().isoformat()
    bal, opening = 0.0, 0.0
    days: dict = {}
    for r in rows:
        signed = r["amount"] if r["kind"] == "in" else -r["amount"]
        if r["date"] < day:
            opening += signed
        bal += signed
        dd = days.setdefault(r["date"], {"date": r["date"], "in": 0.0, "out": 0.0})
        dd["in" if r["kind"] == "in" else "out"] += r["amount"]
    run = 0.0
    for k in sorted(days):
        run += days[k]["in"] - days[k]["out"]
        days[k]["closing"] = round(run, 2)
    closes = {r["date"]: dict(r) for r in db.q("SELECT * FROM cash_closes WHERE user_id=?", (user_id,))}
    today_rows = [r for r in rows if r["date"] == day]
    tin = sum(r["amount"] for r in today_rows if r["kind"] == "in")
    tout = sum(r["amount"] for r in today_rows if r["kind"] == "out")
    month = day[:7]
    mrows = [r for r in rows if r["date"][:7] == month]
    by_cat: dict = {}
    for r in mrows:
        if r["kind"] == "out":
            by_cat[r["category"]] = by_cat.get(r["category"], 0) + r["amount"]
    took_home = sum(r["amount"] for r in mrows if r["category"] == "Owner took for home")
    return {
        "day": day, "opening": round(opening, 2), "in": round(tin, 2), "out": round(tout, 2),
        "closing": round(opening + tin - tout, 2), "cash_in_hand": round(bal, 2), "entries": today_rows,
        "closed": closes.get(day),
        "days": sorted(days.values(), key=lambda x: x["date"], reverse=True)[:31],
        "closes": sorted(closes.values(), key=lambda x: x["date"], reverse=True)[:31],
        "month": month, "month_in": round(sum(r["amount"] for r in mrows if r["kind"] == "in"), 2),
        "month_out": round(sum(r["amount"] for r in mrows if r["kind"] == "out"), 2),
        "month_by_category": sorted(({"category": k, "amount": round(v, 2)} for k, v in by_cat.items()),
                                    key=lambda x: -x["amount"]),
        "owner_took_home": round(took_home, 2), "categories": {"in": CASH_IN, "out": CASH_OUT},
    }


# ------------------------------------------------------------ credit book

def credit_book(user_id: int) -> dict:
    parties = [dict(p) for p in db.q("SELECT * FROM credit_parties WHERE user_id=? ORDER BY name", (user_id,))]
    entries = [dict(e) for e in db.q("SELECT * FROM credit_entries WHERE user_id=? ORDER BY date, id", (user_id,))]
    t = today().isoformat()
    by_party: dict = {p["id"]: [] for p in parties}
    for e in entries:
        by_party.setdefault(e["party_id"], []).append(e)
    out = []
    for p in parties:
        es = by_party.get(p["id"], [])
        bal = sum(e["amount"] if e["kind"] == "bill" else -e["amount"] for e in es)
        open_dues = [e["due_date"] for e in es if e["kind"] == "bill" and e["due_date"]]
        next_due = min([x for x in open_dues], default="") if bal > 0 else ""
        last_pay = max((e["date"] for e in es if e["kind"] == "payment"), default="")
        out.append({**p, "balance": round(bal, 2), "entries": es[-50:], "next_due": next_due,
                    "overdue": bool(bal > 0 and next_due and next_due < t), "last_payment": last_pay})
    owed_to_me = sum(p["balance"] for p in out if p["kind"] == "customer" and p["balance"] > 0)
    i_owe = sum(p["balance"] for p in out if p["kind"] == "supplier" and p["balance"] > 0)
    return {"parties": out, "owed_to_me": round(owed_to_me, 2), "i_owe": round(i_owe, 2),
            "overdue": [p for p in out if p["overdue"]]}


# ------------------------------------------------------------ loans

def emi_amount(p: float, annual_rate: float, n: int) -> float:
    if n <= 0:
        return 0.0
    r = annual_rate / 1200
    if r == 0:
        return p / n
    return p * r * (1 + r) ** n / ((1 + r) ** n - 1)


def schedule(p: float, annual_rate: float, n: int, start: date, emi: float) -> list[dict]:
    r = annual_rate / 1200
    bal, rows = p, []
    for i in range(1, n + 1):
        interest = bal * r
        princ = min(emi - interest, bal)
        bal = max(0.0, bal - princ)
        rows.append({"no": i, "date": add_months(start, i).isoformat(), "emi": round(princ + interest, 2),
                     "interest": round(interest, 2), "principal": round(princ, 2), "balance": round(bal, 2)})
        if bal <= 0.005:
            break
    return rows


def months_to_clear(bal: float, annual_rate: float, emi: float) -> int:
    r = annual_rate / 1200
    n = 0
    while bal > 0.005 and n < 1200:
        bal = bal * (1 + r) - emi
        n += 1
    return n


def loan_view(l: dict, pays: list[dict]) -> dict:
    t = today()
    kind = l["kind"]
    base = {**l, "kind_label": LOAN_KINDS.get(kind, kind), "payments": pays[-24:]}
    paid_total = sum(p["amount"] for p in pays)
    if kind in ("gold", "lent", "borrowed"):
        start = d(l["start_date"])
        days = max(0, (t - start).days)
        if l["rate_basis"] == "month":
            interest = l["principal"] * l["rate"] / 100 * days / 30.4375
        else:
            interest = l["principal"] * l["rate"] / 100 * days / 365
        due = l["principal"] + interest - paid_total
        return {**base, "type": "simple", "days": days, "interest_so_far": round(interest, 2), "paid": round(paid_total, 2),
                "outstanding": round(max(0.0, due), 2) if l["status"] == "open" else 0.0,
                "next_due": l["due_date"] or "", "overdue": bool(l["due_date"] and l["due_date"] < t.isoformat()
                                                                and l["status"] == "open" and due > 0)}
    emi = emi_amount(l["principal"], l["rate"], l["tenure_months"])
    sch = schedule(l["principal"], l["rate"], l["tenure_months"], d(l["start_date"]), emi)
    prepaid = sum(p["amount"] for p in pays if p["kind"] == "prepay")
    k = min(len(sch), max(0, months_between(d(l["start_date"]), t)))
    done = sch[:k]
    bal = (sch[k - 1]["balance"] if k else l["principal"]) - prepaid
    bal = max(0.0, bal)
    left_months = months_to_clear(bal, l["rate"], emi) if bal > 0 else 0
    nxt = sch[k]["date"] if k < len(sch) and bal > 0 else ""
    return {**base, "type": "emi", "emi": round(emi, 2), "emis_paid": k, "emis_total": len(sch),
            "interest_paid": round(sum(x["interest"] for x in done), 2),
            "principal_paid": round(sum(x["principal"] for x in done) + prepaid, 2),
            "outstanding": round(bal, 2) if l["status"] == "open" else 0.0, "months_left": left_months,
            "next_due": nxt, "total_interest": round(sum(x["interest"] for x in sch), 2), "prepaid": round(prepaid, 2),
            "end_date": add_months(t, left_months).isoformat() if left_months else "", "overdue": False}


def prepay_saving(l: dict, view: dict, amount: float) -> dict:
    """If you prepay `amount` today and keep the same EMI: months saved and interest saved."""
    if view["type"] != "emi" or view["outstanding"] <= 0:
        return {"ok": False}
    emi, r = view["emi"], l["rate"]
    bal = view["outstanding"]

    def total_interest(b):
        rr, tot, n = r / 1200, 0.0, 0
        while b > 0.005 and n < 1200:
            i = b * rr
            tot += i
            b = b + i - emi
            n += 1
        return tot, n
    before, n1 = total_interest(bal)
    after, n2 = total_interest(max(0.0, bal - amount))
    return {"ok": True, "amount": amount, "interest_saved": round(before - after, 2), "months_saved": n1 - n2,
            "new_months_left": n2}


def loans_book(user_id: int) -> dict:
    loans = [dict(x) for x in db.q("SELECT * FROM loans WHERE user_id=? ORDER BY status, start_date DESC", (user_id,))]
    pays = [dict(p) for p in db.q("SELECT * FROM loan_payments WHERE user_id=? ORDER BY date", (user_id,))]
    views = [loan_view(l, [p for p in pays if p["loan_id"] == l["id"]]) for l in loans]
    open_ = [v for v in views if v["status"] == "open"]
    owe = sum(v["outstanding"] for v in open_ if v["kind"] != "lent")
    lent = sum(v["outstanding"] for v in open_ if v["kind"] == "lent")
    monthly_emi = sum(v.get("emi", 0) for v in open_ if v["type"] == "emi" and v["outstanding"] > 0)
    year = str(today().year)
    interest_this_year = 0.0
    for v, l in zip(views, loans):
        if v["type"] == "emi":
            emi = emi_amount(l["principal"], l["rate"], l["tenure_months"])
            for row in schedule(l["principal"], l["rate"], l["tenure_months"], d(l["start_date"]), emi):
                if row["date"][:4] == year and row["date"] <= today().isoformat():
                    interest_this_year += row["interest"]
    return {"loans": views, "you_owe": round(owe, 2), "lent_out": round(lent, 2), "monthly_emi": round(monthly_emi, 2),
            "interest_this_year": round(interest_this_year, 2), "kinds": LOAN_KINDS}


# ------------------------------------------------------------ chit funds (சீட்டு)

def chit_view(c: dict, pays: list[dict]) -> dict:
    t = today()
    elapsed = min(c["months"], max(0, months_between(d(c["start_date"]), t) + 1))
    paid = sum(p["paid"] for p in pays)
    dividend = sum(p["dividend"] for p in pays)
    months_paid = len({p["month_no"] for p in pays})
    remaining = max(0, c["months"] - months_paid)
    next_month = months_paid + 1 if remaining else None
    return {**c, "payments": sorted(pays, key=lambda p: p["month_no"]), "months_paid": months_paid,
            "months_elapsed": elapsed, "total_paid": round(paid, 2), "dividend": round(dividend, 2),
            "remaining_months": remaining, "remaining_to_pay": round(remaining * c["monthly_amount"], 2),
            "behind": max(0, elapsed - months_paid),
            "next_due": add_months(d(c["start_date"]), months_paid).isoformat() if next_month else "",
            "prize_taken": bool(c["prize_month"]),
            "net_gain": round((c["prize_amount"] or 0) - paid, 2) if c["prize_month"] else None}


def chits_book(user_id: int) -> dict:
    chits = [dict(c) for c in db.q("SELECT * FROM chits WHERE user_id=? ORDER BY start_date DESC", (user_id,))]
    pays = [dict(p) for p in db.q("SELECT * FROM chit_payments WHERE user_id=?", (user_id,))]
    views = [chit_view(c, [p for p in pays if p["chit_id"] == c["id"]]) for c in chits]
    return {"chits": views, "monthly_total": round(sum(v["monthly_amount"] for v in views if v["remaining_months"]), 2),
            "remaining_total": round(sum(v["remaining_to_pay"] for v in views), 2)}


# ------------------------------------------------------------ bills

def bills_book(user_id: int) -> dict:
    t = today()
    rows = [dict(b) for b in db.q("SELECT * FROM bills WHERE user_id=? ORDER BY next_due", (user_id,))]
    for b in rows:
        b["days_left"] = (d(b["next_due"]) - t).days if b["next_due"] else None
        b["overdue"] = b["days_left"] is not None and b["days_left"] < 0
    return {"bills": rows, "due_7d": [b for b in rows if b["days_left"] is not None and b["days_left"] <= 7],
            "monthly_total": round(sum(b["amount"] / BILL_REPEAT[b["repeat"]] for b in rows if BILL_REPEAT[b["repeat"]]), 2),
            "categories": BILL_CATS, "repeats": list(BILL_REPEAT)}


def mark_bill_paid(b: dict) -> str:
    step = BILL_REPEAT[b["repeat"]]
    nxt = add_months(d(b["next_due"]), step).isoformat() if step else ""
    return nxt


# ------------------------------------------------------------ home screen

def upcoming(user_id: int, days: int = 7) -> list[dict]:
    t = today()
    lim = (t + timedelta(days=days)).isoformat()
    out = []
    for v in loans_book(user_id)["loans"]:
        if v["status"] == "open" and v.get("next_due") and v["next_due"] <= lim:
            out.append({"date": v["next_due"], "what": (v.get("emi") and f"EMI · {v['name']}") or f"Due · {v['name']}",
                        "amount": v.get("emi") or v["outstanding"], "book": "Loans"})
    for b in bills_book(user_id)["bills"]:
        if b["next_due"] and b["next_due"] <= lim:
            out.append({"date": b["next_due"], "what": f"Bill · {b['name']}", "amount": b["amount"], "book": "Bills"})
    for c in chits_book(user_id)["chits"]:
        if c["next_due"] and c["next_due"] <= lim:
            out.append({"date": c["next_due"], "what": f"Chit · {c['name']}", "amount": c["monthly_amount"], "book": "Chits"})
    for p in credit_book(user_id)["parties"]:
        if p["balance"] > 0 and p["next_due"] and p["next_due"] <= lim:
            out.append({"date": p["next_due"], "what": ("Collect from " if p["kind"] == "customer" else "Pay ") + p["name"],
                        "amount": p["balance"], "book": "Credit"})
    return sorted(out, key=lambda x: x["date"])


def facts(user_id: int) -> str:
    """Verified numbers for the report agents. People's names are left out."""
    c, cr, lo, ch, bi = cash_book(user_id), credit_book(user_id), loans_book(user_id), chits_book(user_id), bills_book(user_id)
    loan_lines = "; ".join(f"{v['kind_label']} outstanding ₹{v['outstanding']:,.0f}" +
                           (f", EMI ₹{v['emi']:,.0f}, {v['months_left']} months left, interest paid so far ₹{v['interest_paid']:,.0f}"
                            if v["type"] == "emi" else f", interest so far ₹{v['interest_so_far']:,.0f}")
                           for v in lo["loans"] if v["status"] == "open") or "none"
    return (f"Petty cash: cash in hand ₹{c['cash_in_hand']:,.0f}; this month cash in ₹{c['month_in']:,.0f}, cash out "
            f"₹{c['month_out']:,.0f}; owner took home ₹{c['owner_took_home']:,.0f}; cash out by category: " +
            "; ".join(f"{x['category']} ₹{x['amount']:,.0f}" for x in c["month_by_category"][:8]) + "\n"
            f"Credit book: customers owe ₹{cr['owed_to_me']:,.0f}; the shop owes suppliers ₹{cr['i_owe']:,.0f}; "
            f"{len(cr['overdue'])} overdue accounts.\n"
            f"Loans: total owed ₹{lo['you_owe']:,.0f}; monthly EMIs ₹{lo['monthly_emi']:,.0f}; interest paid this year "
            f"₹{lo['interest_this_year']:,.0f}; money lent out ₹{lo['lent_out']:,.0f}. Details: {loan_lines}\n"
            f"Chits: monthly ₹{ch['monthly_total']:,.0f}, still to pay ₹{ch['remaining_total']:,.0f}.\n"
            f"Bills: about ₹{bi['monthly_total']:,.0f} a month; {len(bi['due_7d'])} due in the next 7 days.")


# ------------------------------------------------------------ demo person: Murugan, Sri Murugan Stores

def seed_demo(uid: int) -> None:
    if db.one("SELECT id FROM loans WHERE user_id=?", (uid,)) or db.one("SELECT id FROM cash_entries WHERE user_id=?", (uid,)):
        return
    import random
    rnd = random.Random(uid * 7 + 3)
    now = time.time()
    t = today()
    ins = lambda sql, a: db.run(sql, a)
    ins("INSERT INTO cash_entries(user_id,date,kind,amount,category,note,created_at) VALUES(?,?,?,?,?,?,?)",
        (uid, (t - timedelta(days=40)).isoformat(), "in", 5000, "Owner put in", "Opening cash", now))
    for i in range(39, -1, -1):
        dd = (t - timedelta(days=i)).isoformat()
        ins("INSERT INTO cash_entries(user_id,date,kind,amount,category,note,created_at) VALUES(?,?,?,?,?,?,?)",
            (uid, dd, "in", rnd.randint(18, 42) * 100, "Shop sales (cash)", "", now))
        for cat, lo, hi in [("Tea and snacks", 60, 180), ("Transport", 0, 300), ("Purchase", 0, 2500)]:
            a = rnd.randint(lo, hi)
            if a >= 50:
                ins("INSERT INTO cash_entries(user_id,date,kind,amount,category,note,created_at) VALUES(?,?,?,?,?,?,?)",
                    (uid, dd, "out", a, cat, "", now))
        if i % 7 == 3:
            ins("INSERT INTO cash_entries(user_id,date,kind,amount,category,person,note,created_at) VALUES(?,?,?,?,?,?,?,?)",
                (uid, dd, "out", 2000, "Owner took for home", "Murugan", "Home expenses", now))
        if i % 10 == 5:
            ins("INSERT INTO cash_entries(user_id,date,kind,amount,category,person,note,created_at) VALUES(?,?,?,?,?,?,?,?)",
                (uid, dd, "out", 1500, "Staff salary or advance", "Selvam", "Advance", now))
        if i % 9 == 0 and i:
            ins("INSERT INTO cash_entries(user_id,date,kind,amount,category,note,created_at) VALUES(?,?,?,?,?,?,?)",
                (uid, dd, "out", 6000, "Paid supplier", "Aachi Masala distributor", now))
    for i in (3, 2, 1):
        dd = (t - timedelta(days=i)).isoformat()
        cb = cash_book(uid, dd)
        diff = [0, -40, 0][i - 1]
        ins("INSERT INTO cash_closes(user_id,date,book_balance,counted,note,closed_at) VALUES(?,?,?,?,?,?)",
            (uid, dd, cb["closing"], cb["closing"] + diff, "Short ₹40" if diff else "", now))
    parties = [("Ravi Kumar", "+91 98400 12345", "customer", [(25, "bill", 1850, 10), (18, "bill", 1600, 15), (5, "payment", 1000, 0)]),
               ("Lakshmi Hotel", "+91 94430 66778", "customer", [(32, "bill", 7400, 15), (20, "bill", 5400, 15), (12, "payment", 4000, 0)]),
               ("Arun Prakash", "", "customer", [(9, "bill", 950, 7)]),
               ("Aachi Masala distributor", "+91 98940 22110", "supplier", [(28, "bill", 18500, 30), (14, "payment", 6000, 0)]),
               ("Ponni Rice wholesale", "+91 90030 55443", "supplier", [(21, "bill", 42000, 30), (6, "payment", 15000, 0)])]
    for name, ph, kind, ents in parties:
        pid = db.run("INSERT INTO credit_parties(user_id,name,phone,kind,created_at) VALUES(?,?,?,?,?)", (uid, name, ph, kind, now))
        for ago, k, amt, due in ents:
            dd = t - timedelta(days=ago)
            db.run("INSERT INTO credit_entries(user_id,party_id,date,kind,amount,due_date,created_at) VALUES(?,?,?,?,?,?,?)",
                   (uid, pid, dd.isoformat(), k, amt, (dd + timedelta(days=due)).isoformat() if due else "", now))
    loans = [("business", "Shop expansion loan", "Canara Bank", 500000, 11.0, "year", 36, add_months(t, -9), "", 0),
             ("vehicle", "TVS Jupiter scooter", "Bajaj Finance", 85000, 14.0, "year", 24, add_months(t, -5), "", 0),
             ("gold", "Gold loan (chain and bangles)", "Muthoot Finance", 120000, 12.0, "year", 0, add_months(t, -4),
              add_months(t, 8).isoformat(), 42),
             ("lent", "Lent to Arun for his shop", "Arun", 20000, 1.5, "month", 0, add_months(t, -3),
              add_months(t, 1).isoformat(), 0)]
    for kind, name, lender, p, r, basis, n, start, due, g in loans:
        lid = db.run("INSERT INTO loans(user_id,kind,name,lender,principal,rate,rate_basis,tenure_months,start_date,due_date,"
                     "grams,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                     (uid, kind, name, lender, p, r, basis, n, start.isoformat(), due, g, now))
        if kind == "lent":
            db.run("INSERT INTO loan_payments(user_id,loan_id,date,amount,kind,note,created_at) VALUES(?,?,?,?,?,?,?)",
                   (uid, lid, (t - timedelta(days=30)).isoformat(), 5000, "payment", "Part returned", now))
    start = add_months(t, -7)
    cid = db.run("INSERT INTO chits(user_id,name,organiser,chit_value,months,monthly_amount,start_date,created_at) "
                 "VALUES(?,?,?,?,?,?,?,?)", (uid, "Sri Vinayaga Chits 1 lakh", "Sri Vinayaga Chit Funds, Ganapathy",
                                              100000, 20, 5000, start.isoformat(), now))
    for m in range(1, 8):
        db.run("INSERT INTO chit_payments(user_id,chit_id,month_no,date,paid,dividend,created_at) VALUES(?,?,?,?,?,?,?)",
               (uid, cid, m, add_months(start, m - 1).isoformat(), 5000 - [0, 400, 350, 300, 250, 300, 200][m - 1],
                [0, 400, 350, 300, 250, 300, 200][m - 1], now))
    for name, cat, amt, rep, due in [("TNEB electricity (shop)", "Electricity", 2400, "bimonthly", 5),
                                     ("House rent", "Rent", 9000, "monthly", 2), ("ACT Fibernet", "Internet and phone", 799, "monthly", 9),
                                     ("LIC policy", "Insurance", 14250, "yearly", 40), ("School fees, term 3", "School fees", 18000, "quarterly", 25)]:
        db.run("INSERT INTO bills(user_id,name,category,amount,repeat,next_due,book,created_at) VALUES(?,?,?,?,?,?,?,?)",
               (uid, name, cat, amt, rep, (t + timedelta(days=due)).isoformat(), "shop" if "shop" in name else "home", now))


def wipe(uid: int) -> None:
    for tbl in ("cash_entries", "cash_closes", "credit_entries", "credit_parties", "loan_payments", "loans",
                "chit_payments", "chits", "bills"):
        db.run(f"DELETE FROM {tbl} WHERE user_id=?", (uid,))


def ledger_rows(user_id: int) -> list[dict]:
    """Every money movement from every book, in one table, for Ask Kanakku."""
    from .money import looks_like_person
    rows = []
    for t in db.q("SELECT date,counterparty,category,direction,amount,app,tag FROM transactions WHERE user_id=?", (user_id,)):
        rows.append({"book": "upi_bank", "date": t["date"], "party": t["counterparty"], "category": t["category"],
                     "direction": "out" if t["direction"] == "debit" else "in", "amount": t["amount"],
                     "interest_part": 0, "tag": t["tag"], "source": t["app"]})
    for c in db.q("SELECT date,kind,amount,category,person FROM cash_entries WHERE user_id=?", (user_id,)):
        rows.append({"book": "petty_cash", "date": c["date"], "party": c["person"] or "", "category": c["category"],
                     "direction": c["kind"], "amount": c["amount"], "interest_part": 0, "tag": "business", "source": "cash"})
    for e in db.q("SELECT e.date,e.kind,e.amount,p.name,p.kind pk FROM credit_entries e JOIN credit_parties p ON p.id=e.party_id "
                  "WHERE e.user_id=?", (user_id,)):
        cat = ("Credit sale" if e["kind"] == "bill" else "Customer payment") if e["pk"] == "customer" else \
              ("Supplier bill" if e["kind"] == "bill" else "Supplier payment")
        rows.append({"book": "credit", "date": e["date"], "party": e["name"], "category": cat,
                     "direction": "in" if cat == "Customer payment" else "out" if cat == "Supplier payment" else "none",
                     "amount": e["amount"], "interest_part": 0, "tag": "business", "source": e["pk"]})
    for l in db.q("SELECT * FROM loans WHERE user_id=?", (user_id,)):
        l = dict(l)
        if l["tenure_months"] and l["kind"] not in ("gold", "lent", "borrowed"):
            emi = emi_amount(l["principal"], l["rate"], l["tenure_months"])
            for r in schedule(l["principal"], l["rate"], l["tenure_months"], d(l["start_date"]), emi):
                if r["date"] <= today().isoformat():
                    rows.append({"book": "loan_emi", "date": r["date"], "party": l["lender"], "category": LOAN_KINDS[l["kind"]],
                                 "direction": "out", "amount": r["emi"], "interest_part": r["interest"], "tag": "personal",
                                 "source": l["name"]})
    for p in db.q("SELECT c.name, p.date, p.paid, p.dividend FROM chit_payments p JOIN chits c ON c.id=p.chit_id WHERE p.user_id=?",
                  (user_id,)):
        rows.append({"book": "chit", "date": p["date"], "party": p["name"], "category": "Chit payment", "direction": "out",
                     "amount": p["paid"], "interest_part": 0, "tag": "personal", "source": f"dividend {p['dividend']}"})
    for r in rows:
        if looks_like_person(str(r["party"])):
            r["party_is_person"] = 1
    return sorted(rows, key=lambda r: r["date"])


def accounts_pack(user_id: int, month: str) -> bytes:
    """Monthly Excel for the owner or their auditor: every book on its own sheet."""
    from openpyxl import Workbook
    from .files import excel_safe
    wb = Workbook()
    s = wb.active
    s.title = "Summary"
    c, cr, lo, ch, bi = cash_book(user_id, f"{month}-28" if month else None), credit_book(user_id), loans_book(user_id), \
        chits_book(user_id), bills_book(user_id)
    for row in [("Month", month), ("Cash in (petty cash)", c["month_in"]), ("Cash out (petty cash)", c["month_out"]),
                ("Owner took home", c["owner_took_home"]), ("Customers owe the shop", cr["owed_to_me"]),
                ("Shop owes suppliers", cr["i_owe"]), ("Loans outstanding", lo["you_owe"]), ("Monthly EMIs", lo["monthly_emi"]),
                ("Interest paid this year", lo["interest_this_year"]), ("Money lent out", lo["lent_out"]),
                ("Chit: still to pay", ch["remaining_total"]), ("Bills per month (approx.)", bi["monthly_total"])]:
        s.append(list(row))
    w = wb.create_sheet("Petty cash")
    w.append(["Date", "In/Out", "Category", "Person", "Amount (₹)", "Note"])
    for r in db.q("SELECT * FROM cash_entries WHERE user_id=? AND substr(date,1,7)=? ORDER BY date,id", (user_id, month)):
        w.append([r["date"], r["kind"], r["category"], excel_safe(r["person"]), r["amount"], excel_safe(r["note"])])
    w = wb.create_sheet("Credit book")
    w.append(["Name", "Customer / supplier", "Phone", "Balance (₹)", "Next due"])
    for p in cr["parties"]:
        w.append([excel_safe(p["name"]), p["kind"], excel_safe(p["phone"]), p["balance"], p["next_due"]])
    w = wb.create_sheet("Loans")
    w.append(["Loan", "Type", "Lender", "Principal", "Rate %", "EMI", "Outstanding", "Interest paid", "Next due"])
    for v in lo["loans"]:
        w.append([excel_safe(v["name"]), v["kind_label"], excel_safe(v["lender"]), v["principal"], v["rate"], v.get("emi", ""),
                  v["outstanding"], v.get("interest_paid", v.get("interest_so_far", 0)), v.get("next_due", "")])
    w = wb.create_sheet("Chits")
    w.append(["Chit", "Value", "Monthly", "Months paid", "Paid so far", "Dividend", "Still to pay"])
    for v in ch["chits"]:
        w.append([excel_safe(v["name"]), v["chit_value"], v["monthly_amount"], v["months_paid"], v["total_paid"], v["dividend"],
                  v["remaining_to_pay"]])
    w = wb.create_sheet("Bills")
    w.append(["Bill", "Category", "Amount", "Repeats", "Next due"])
    for b in bi["bills"]:
        w.append([excel_safe(b["name"]), b["category"], b["amount"], b["repeat"], b["next_due"]])
    w = wb.create_sheet("Business UPI")
    w.append(["Date", "Payee", "Category", "Amount (₹)", "App"])
    for t in db.q("SELECT * FROM transactions WHERE user_id=? AND tag='business' AND substr(date,1,7)=? ORDER BY date",
                  (user_id, month)):
        w.append([t["date"], excel_safe(t["counterparty"]), t["category"], t["amount"], t["app"]])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
