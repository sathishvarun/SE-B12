"""My money: read UPI and bank statements, merge them into one ledger, and work out the numbers.

Statement files are read in memory and thrown away; only the transactions list is kept.
All numbers here are calculated in Python. The AI agents only explain and advise on them.
"""
import io
import re
import statistics
import time
from collections import defaultdict
from datetime import date, datetime, timedelta

import pandas as pd

from . import db

CATEGORIES_OUT = ["Food delivery", "Eating out", "Groceries", "Fuel", "Bills and recharge", "EMI and loans", "Rent",
                  "Shopping", "Subscriptions", "Health", "Travel", "Education", "Investments", "Cash withdrawal",
                  "Sent to people", "Business expense", "Other"]
CATEGORIES_IN = ["Salary", "Business income", "Received from people", "Refunds and cashback", "Interest",
                 "Other income"]
ALL_CATEGORIES = CATEGORIES_OUT + CATEGORIES_IN

KEYWORDS = [
    ("Food delivery", r"swiggy|zomato|eatsure|dominos|domino's|pizza hut|mcdonald|kfc|faasos|box8"),
    ("Groceries", r"bigbasket|blinkit|zepto|grofers|dmart|d-mart|more retail|reliance fresh|jiomart|supermarket|"
                  r"super market|kirana|grocer|stores|provision|mini mart|minimart|nilgiris|pazhamudir|vegetable|milk|aavin"),
    ("Fuel", r"petrol|diesel|fuel|hpcl|bpcl|iocl|indian oil|bharat petroleum|hindustan petroleum|shell|nayara|filling station"),
    ("Bills and recharge", r"airtel|jio|bsnl|vodafone|\bvi\b|recharge|electricity|tneb|tangedco|eb bill|bescom|"
                           r"gas|indane|hp gas|bharatgas|water|broadband|act fibernet|dth|tata play|bill pay|billdesk"),
    ("EMI and loans", r"\bemi\b|loan|bajaj fin|home credit|finance|hdb fin|tvs credit|muthoot|manappuram|credit card|cc payment"),
    ("Rent", r"\brent\b|house owner|landlord|pg\b|hostel"),
    ("Shopping", r"amazon|flipkart|myntra|ajio|meesho|nykaa|croma|reliance digital|decathlon|ikea|trends|lifestyle|westside"),
    ("Subscriptions", r"netflix|spotify|hotstar|disney|prime video|youtube|apple\.com|google play|sonyliv|zee5|jiohotstar|chatgpt|openai"),
    ("Health", r"hospital|clinic|pharmacy|medical|medplus|apollo|netmeds|1mg|pharmeasy|diagnostic|lab|dental|doctor"),
    ("Travel", r"irctc|uber|ola|rapido|redbus|makemytrip|goibibo|indigo|air india|metro|toll|fastag|parking|yatra|ixigo"),
    ("Education", r"school|college|fees|tuition|udemy|coursera|byju|academy|institute"),
    ("Eating out", r"hotel|restaurant|cafe|coffee|bakery|biryani|mess|tiffin|juice|tea stall|annapoorna|saravana bhavan|a2b|adyar ananda"),
    ("Investments", r"zerodha|groww|upstox|mutual fund|\bsip\b|lic\b|insurance|ppf|nps|kuvera|coin by|angel one|paytm money"),
    ("Cash withdrawal", r"\batm\b|cash withdrawal|cash wdl|nwd|atw"),
]
IN_KEYWORDS = [
    ("Salary", r"salary|\bsal\b|payroll|wages|stipend"),
    ("Refunds and cashback", r"refund|cashback|reversal|reversed|cash back|rewards"),
    ("Interest", r"interest|int\.pd|int pd|dividend"),
]
MERCHANT_HINT = re.compile(r"pvt|ltd|limited|llp|enterprises|traders|store|mart|shop|services|agency|agencies|"
                           r"centre|center|company|corp|india|solutions|bank|hotel|restaurant|@ybl|@paytm|@axl|@okbiz|"
                           r"merchant|razorpay|payu|cashfree|bharatpe|phonepe|gpay", re.I)

MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec"
DATE_PATTERNS = [
    re.compile(rf"\b(?P<m>(?:{MONTHS})[a-z]*)\s+(?P<d>\d{{1,2}}),\s*(?P<y>\d{{4}})", re.I),      # Nov 30, 2026 (PhonePe)
    re.compile(rf"\b(?P<d>\d{{1,2}})\s+(?P<m>(?:{MONTHS})[a-z]*),?\s+(?P<y>\d{{4}})", re.I),      # 01 Jan, 2026 (Google Pay)
]
TIME_RE = re.compile(r"\b(\d{1,2}):(\d{2})\s*([ap]\.?m\.?)?", re.I)
CUR = r"(?:₹|Rs\.?|INR|■|`|\ufffd)"
AMOUNT_RE = re.compile(CUR + r"\s*([\d,]+(?:\.\d{1,2})?)", re.I)
TYPE_AMOUNT_RE = re.compile(r"\b(?:DEBIT|CREDIT)\b\s*" + CUR + r"?\s*([\d,]+(?:\.\d{1,2})?)", re.I)
LINE_AMOUNT_RE = re.compile(r"^\s*" + CUR + r"?\s*(\d{1,3}(?:,\d{2,3})*(?:\.\d{1,2})?|\d{1,9}(?:\.\d{1,2})?)\s*$", re.M)
REF_RE = re.compile(r"(?:UTR\s*No\.?|UTR|UPI\s*Transaction\s*ID|UPI\s*Ref(?:erence)?\.?\s*(?:No\.?)?|Ref\.?\s*No\.?)"
                    r"\s*[:#-]?\s*(\d{12})", re.I)
DEBIT_WORDS = re.compile(r"\bDEBIT\b|\bPaid to\b|\bSent to\b|\bPayment to\b|\bTransfer to\b|\bBill paid\b|"
                         r"\bMobile recharged\b|\bPaid\b", re.I)
CREDIT_WORDS = re.compile(r"\bCREDIT\b|\bReceived from\b|\bRefund\b|\bCashback\b|\bReceived\b", re.I)
PARTY_RE = re.compile(r"(?:Paid to|Received from|Sent to|Payment to|Transfer to|Bill paid\s*-|Paid\s*-)\s*(.+?)"
                      r"(?=\s+(?:DEBIT|CREDIT|UPI|Transaction|UTR|₹|Rs\.?|INR|Paid by|Debited|Credited)\b|\s*₹|\n|$)", re.I)


class ImportError_(ValueError):
    pass


# ---------------------------------------------------------------- PDF statements (PhonePe, Google Pay, others)

def pdf_text(raw: bytes, password: str = "", max_pages: int = 50) -> str:
    from pypdf import PdfReader
    try:
        r = PdfReader(io.BytesIO(raw))
    except Exception:
        raise ImportError_("This PDF is damaged or not a real PDF.")
    if r.is_encrypted:
        if not password:
            raise ImportError_("This PDF is password-protected. Enter its password and try again.")
        try:
            ok = r.decrypt(password)
        except Exception:
            ok = 0
        if not ok:
            raise ImportError_("That PDF password is wrong.")
    if len(r.pages) > max_pages:
        raise ImportError_(f"This PDF has more than {max_pages} pages. Download a shorter period.")
    return "\n".join((p.extract_text() or "") for p in r.pages)


def detect_app(text: str) -> str:
    t = text[:3000].lower()
    if "phonepe" in t:
        return "PhonePe"
    if "google pay" in t or "gpay" in t:
        return "Google Pay"
    if "paytm" in t:
        return "Paytm"
    if "bhim" in t:
        return "BHIM"
    return "UPI app"


def _parse_date(m) -> str | None:
    try:
        return datetime.strptime(f"{m.group('d')} {m.group('m')[:3].title()} {m.group('y')}", "%d %b %Y").date().isoformat()
    except ValueError:
        return None


def _parse_time(s: str) -> str:
    m = TIME_RE.search(s)
    if not m:
        return ""
    h, mi, ap = int(m.group(1)), int(m.group(2)), (m.group(3) or "").lower().replace(".", "")
    if ap == "pm" and h < 12:
        h += 12
    if ap == "am" and h == 12:
        h = 0
    return f"{h:02d}:{mi:02d}" if h < 24 and mi < 60 else ""


def parse_upi_pdf_text(text: str) -> tuple[list[dict], str]:
    app = detect_app(text)
    marks = []
    for pat in DATE_PATTERNS:
        for m in pat.finditer(text):
            d = _parse_date(m)
            if d:
                marks.append((m.start(), m.end(), d))
    marks.sort()
    # drop overlapping matches
    clean = []
    for mk in marks:
        if not clean or mk[0] >= clean[-1][1]:
            clean.append(mk)
    txs = []
    for i, (s, e, d) in enumerate(clean):
        block = text[e: clean[i + 1][0] if i + 1 < len(clean) else len(text)]
        am = TYPE_AMOUNT_RE.search(block) or AMOUNT_RE.search(block) or LINE_AMOUNT_RE.search(block)
        if not am:
            continue
        if re.search(r"\bDEBIT\b", block):
            direction = "debit"
        elif re.search(r"\bCREDIT\b", block):
            direction = "credit"
        elif re.search(r"Received from|Refund|Cashback", block, re.I):
            direction = "credit"
        elif DEBIT_WORDS.search(block):
            direction = "debit"
        else:
            continue
        pm = PARTY_RE.search(block)
        party = (pm.group(1) if pm else "").strip(" -:") or block.strip().split("\n")[0][:60]
        ref = REF_RE.search(block)
        try:
            amount = float(am.group(1).replace(",", ""))
        except ValueError:
            continue
        if amount <= 0:
            continue
        txs.append({"date": d, "time": _parse_time(block[:40]), "counterparty": tidy_party(party),
                    "description": re.sub(r"\s+", " ", block.strip())[:200], "amount": round(amount, 2),
                    "direction": direction,
                    "app": app, "upi_ref": ref.group(1) if ref else ""})
    return txs, app


# ---------------------------------------------------------------- Excel / CSV statements (Paytm, banks, own sheets)

HEADER_HINTS = {
    "date": ["txn date", "transaction date", "tran date", "date", "value date", "posting date"],
    "time": ["time"],
    "description": ["narration", "description", "particulars", "transaction details", "details", "remarks", "transaction remarks"],
    "counterparty": ["other transaction details", "beneficiary", "payee", "to/from", "name", "merchant"],
    "debit": ["withdrawal amt", "withdrawal amount", "withdrawal", "debit amount", "debit", "dr amount", "dr"],
    "credit": ["deposit amt", "deposit amount", "deposit", "credit amount", "credit", "cr amount", "cr"],
    "amount": ["amount", "transaction amount", "amt"],
    "type": ["type", "dr/cr", "cr/dr", "debit/credit", "txn type"],
    "ref": ["upi ref no", "upi ref", "utr", "ref no", "reference", "chq/ref", "cheque", "transaction id"],
}


def _match(cols: list[str], keys: list[str], used: set) -> str | None:
    low = {c: re.sub(r"[^a-z/ ]", "", str(c).lower()).strip() for c in cols}
    for k in keys:
        for c in cols:
            if c not in used and (low[c] == k):
                return c
    for k in keys:
        for c in cols:
            if c not in used and k in low[c] and len(k) > 2:
                return c
    return None


def guess_mapping(cols: list[str]) -> dict:
    used: set = set()
    mp = {}
    for field in ["date", "time", "debit", "credit", "amount", "type", "ref", "description", "counterparty"]:
        c = _match(cols, HEADER_HINTS[field], used)
        if c:
            mp[field] = c
            used.add(c)
    return mp


def mapping_ok(mp: dict) -> bool:
    return "date" in mp and ("amount" in mp or "debit" in mp or "credit" in mp) and ("description" in mp or "counterparty" in mp)


def read_table(raw: bytes, ext: str) -> pd.DataFrame:
    """Finds the real header row (banks put address lines above it)."""
    try:
        if ext == "csv":
            import csv as _csv
            text = None
            for enc in ("utf-8-sig", "cp1252", "latin-1"):
                try:
                    text = raw.decode(enc)
                    break
                except UnicodeDecodeError:
                    continue
            rows = list(_csv.reader(io.StringIO(text)))[:200000]
            width = max((len(r) for r in rows), default=0)
            grid = pd.DataFrame([r + [""] * (width - len(r)) for r in rows], dtype=str).replace("", float("nan"))
        else:
            xl = pd.ExcelFile(io.BytesIO(raw), engine="openpyxl")
            sheet = next((s for s in xl.sheet_names if "passbook" in s.lower() or "history" in s.lower()), xl.sheet_names[0])
            grid = xl.parse(sheet, header=None, dtype=str)
    except Exception:
        raise ImportError_("Couldn't read this file. Save it again as .xlsx or .csv and retry.")
    for i in range(min(40, len(grid))):
        row = [str(x) for x in grid.iloc[i].tolist() if str(x) != "nan"]
        if len(row) >= 3 and mapping_ok(guess_mapping(row)):
            df = grid.iloc[i + 1:].copy()
            df.columns = [str(c) if str(c) != "nan" else f"col{j}" for j, c in enumerate(grid.iloc[i].tolist())]
            return df.dropna(how="all")
    df = grid.iloc[1:].copy()
    df.columns = [str(c) for c in grid.iloc[0].tolist()]
    return df.dropna(how="all")


def _num(v) -> float | None:
    if v is None:
        return None
    s = str(v).strip().replace(",", "").replace("₹", "").replace("Rs.", "").replace("INR", "").strip()
    if s in ("", "nan", "-", "None"):
        return None
    sign = -1 if s.startswith("-") or s.endswith("Dr") or s.endswith("DR") else 1
    s = re.sub(r"[^\d.]", "", s)
    try:
        return sign * float(s) if s else None
    except ValueError:
        return None


def parse_table(df: pd.DataFrame, mp: dict, source: str) -> list[dict]:
    out = []
    for _, r in df.iterrows():
        d = pd.to_datetime(str(r.get(mp["date"], "")), dayfirst=True, errors="coerce")
        if pd.isna(d):
            continue
        desc = " ".join(str(r.get(mp[k], "")) for k in ("description", "counterparty") if k in mp and str(r.get(mp[k], "")) != "nan").strip()
        amount, direction = None, None
        dr = _num(r.get(mp["debit"])) if "debit" in mp else None
        cr = _num(r.get(mp["credit"])) if "credit" in mp else None
        if dr:
            amount, direction = abs(dr), "debit"
        elif cr:
            amount, direction = abs(cr), "credit"
        elif "amount" in mp:
            a = _num(r.get(mp["amount"]))
            if a:
                t = str(r.get(mp.get("type"), "")).lower() if "type" in mp else ""
                if t:
                    direction = "credit" if ("cr" in t or "credit" in t or "received" in t) else "debit"
                elif a < 0:
                    direction = "debit"
                elif re.search(r"received|credit|refund|cashback", desc, re.I):
                    direction = "credit"
                elif re.search(r"paid|sent|debit|payment", desc, re.I):
                    direction = "debit"
                else:
                    direction = "debit" if str(r.get(mp["amount"])).strip().startswith("-") else "credit"
                amount = abs(a)
        if not amount or not direction:
            continue
        ref = ""
        if "ref" in mp:
            m = re.search(r"\d{12}", str(r.get(mp["ref"], "")))
            ref = m.group(0) if m else ""
        if not ref:
            m = re.search(r"(?<!\d)\d{12}(?!\d)", desc)
            ref = m.group(0) if m else ""
        tm = _parse_time(str(r.get(mp["time"], ""))) if "time" in mp else (d.strftime("%H:%M") if d.hour or d.minute else "")
        out.append({"date": d.date().isoformat(), "time": tm, "counterparty": party_from_text(desc),
                    "description": re.sub(r"\s+", " ", desc)[:200], "amount": round(amount, 2),
                    "direction": direction, "app": source, "upi_ref": ref})
    return out


def detect_table_source(cols: list[str], name: str) -> str:
    j = " ".join(cols).lower() + " " + name.lower()
    if "paytm" in j or "your account" in j:
        return "Paytm"
    if "phonepe" in j:
        return "PhonePe"
    if "narration" in j or "withdrawal" in j or "deposit" in j or "balance" in j or "chq" in j:
        return "Bank"
    return "Sheet"


# ---------------------------------------------------------------- tidying names

def party_from_text(desc: str) -> str:
    m = PARTY_RE.search(desc)
    if m:
        return tidy_party(m.group(1))
    if "/" in desc:  # bank narration like UPI/DR/412345678901/SWIGGY/YESB/swiggy@yes/Pay
        parts = [p.strip() for p in desc.split("/") if p.strip()]
        skip = {"upi", "dr", "cr", "p2a", "p2m", "imps", "neft", "rtgs", "mob", "ib", "pos", "ach", "nach", "pay", "payment", "upiintent"}
        for p in parts:
            if p.lower() in skip or re.fullmatch(r"[\d\s]+", p) or re.fullmatch(r"[A-Z]{4}\d*", p) or "@" in p:
                continue
            if re.search(r"[A-Za-z]{3,}", p):
                return tidy_party(p)
    return tidy_party(desc)


def tidy_party(s: str) -> str:
    s = " ".join(w for w in str(s or "").split() if "@" not in w)
    s = re.sub(r"\s+", " ", s).strip(" -:/")
    s = re.sub(r"(?i)\b(upi|ref|txn|transaction)\b.*$", "", s).strip(" -:/")
    return s[:60] or "Unknown"


def norm_party(s: str) -> str:
    return re.sub(r"[^a-z]", "", (s or "").lower())[:12]


def looks_like_person(party: str) -> bool:
    if MERCHANT_HINT.search(party):
        return False
    if re.search(r"\d{10}", party):
        return True
    words = [w for w in re.split(r"\s+", party.strip()) if w]
    return 1 <= len(words) <= 4 and all(re.fullmatch(r"[A-Za-z.]+", w) for w in words) and len(party) <= 30


# ---------------------------------------------------------------- categories

def rule_category(tx: dict, user_rules: list) -> str | None:
    text = f"{tx['counterparty']} {tx.get('description', '')}".lower()
    for r in user_rules:
        if r["pattern"] and r["pattern"].lower() in text:
            return r["category"]
    if tx["direction"] == "credit":
        for cat, pat in IN_KEYWORDS:
            if re.search(pat, text):
                return cat
        return None
    for cat, pat in KEYWORDS:
        if re.search(pat, text):
            return cat
    return None


def fallback_category(tx: dict) -> str:
    person = looks_like_person(tx["counterparty"])
    if tx["direction"] == "credit":
        return "Received from people" if person else "Other income"
    return "Sent to people" if person else "Other"


# ---------------------------------------------------------------- saving with duplicate check

def save_transactions(user_id: int, import_id: int, txs: list[dict], rules: list) -> dict:
    existing_refs = {(r["upi_ref"], r["direction"], round(r["amount"], 2)) for r in
                     db.q("SELECT upi_ref, direction, amount FROM transactions WHERE user_id=? AND upi_ref!=''", (user_id,))}
    existing_soft = {(r["date"], round(r["amount"], 2), r["direction"]): r["app"] for r in
                     db.q("SELECT date, amount, direction, app FROM transactions WHERE user_id=?", (user_id,))}
    added, dupes, unknown = 0, 0, []
    now = time.time()
    seen_batch = set()
    for t in txs:
        key = (t["upi_ref"], t["direction"], round(t["amount"], 2))
        if t["upi_ref"] and (key in existing_refs or key in seen_batch):
            dupes += 1
            continue
        soft = (t["date"], round(t["amount"], 2), t["direction"])
        if not t["upi_ref"] and soft in existing_soft and existing_soft[soft] != t["app"]:
            dupes += 1
            continue
        cat = rule_category(t, rules)
        if t["upi_ref"]:
            seen_batch.add(key)
        tid = db.run("INSERT INTO transactions(user_id,import_id,date,time,counterparty,description,amount,direction,app,"
                     "upi_ref,category,cat_source,tag,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (user_id, import_id, t["date"], t["time"], t["counterparty"], t["description"], t["amount"],
                      t["direction"], t["app"], t["upi_ref"], cat or fallback_category(t), "rule" if cat else "auto",
                      "personal", now))
        if not cat:
            unknown.append((tid, t))
        added += 1
    return {"added": added, "dupes": dupes, "unknown": unknown}


# ---------------------------------------------------------------- numbers for the dashboard

def frame(user_id: int) -> pd.DataFrame:
    rows = db.q("SELECT * FROM transactions WHERE user_id=? ORDER BY date, time", (user_id,))
    if not rows:
        return pd.DataFrame(columns=["id", "date", "time", "counterparty", "amount", "direction", "app", "category", "tag", "upi_ref"])
    df = pd.DataFrame([dict(r) for r in rows])
    df["d"] = pd.to_datetime(df["date"])
    df["month"] = df["d"].dt.strftime("%Y-%m")
    return df


def months(df) -> list[str]:
    return sorted(df["month"].unique().tolist(), reverse=True) if len(df) else []


def recurring(df) -> list[dict]:
    out = []
    deb = df[df["direction"] == "debit"] if len(df) else df
    if not len(deb):
        return out
    for party, g in deb.groupby(deb["counterparty"].map(norm_party)):
        if len(g) < 2 or not party:
            continue
        g = g.sort_values("d")
        gaps = [(b - a).days for a, b in zip(g["d"], g["d"].iloc[1:])]
        med_gap = statistics.median(gaps)
        med_amt = statistics.median(g["amount"])
        similar = all(abs(a - med_amt) <= max(0.15 * med_amt, 50) for a in g["amount"])
        if 25 <= med_gap <= 35 and similar and g["month"].nunique() >= 2:
            last = g["d"].iloc[-1]
            nxt = (last + timedelta(days=int(round(med_gap)))).date()
            out.append({"payee": g["counterparty"].iloc[-1], "category": g["category"].iloc[-1],
                        "amount": round(float(med_amt), 2), "every_days": int(round(med_gap)),
                        "last_paid": last.date().isoformat(), "next_due": nxt.isoformat(), "times": int(len(g))})
    return sorted(out, key=lambda x: x["next_due"])


def summary(user_id: int, month: str | None = None) -> dict:
    df = frame(user_id)
    ms = months(df)
    if not ms:
        return {"empty": True, "months": [], "imports": import_list(user_id)}
    month = month if month in ms else ms[0]
    cur = df[df["month"] == month]
    deb, cre = cur[cur["direction"] == "debit"], cur[cur["direction"] == "credit"]
    today = date.today().isoformat()
    by_cat = deb.groupby("category")["amount"].sum().sort_values(ascending=False)
    by_cat_in = cre.groupby("category")["amount"].sum().sort_values(ascending=False)
    by_app = deb.groupby("app")["amount"].sum().sort_values(ascending=False)
    top_payees = deb.groupby("counterparty")["amount"].agg(["sum", "count"]).sort_values("sum", ascending=False).head(8)
    days = deb.groupby("date")["amount"].sum()
    prev = ms[ms.index(month) + 1] if ms.index(month) + 1 < len(ms) else None
    prev_by_cat = df[(df["month"] == prev) & (df["direction"] == "debit")].groupby("category")["amount"].sum() if prev else pd.Series(dtype=float)
    budgets = {r["category"]: r["monthly_limit"] for r in db.q("SELECT * FROM budgets WHERE user_id=?", (user_id,))}
    budget_rows = []
    for cat, lim in budgets.items():
        spent = float(by_cat.get(cat, 0))
        budget_rows.append({"category": cat, "limit": lim, "spent": round(spent, 2),
                            "percent": round(100 * spent / lim) if lim else 0})
    alerts = []
    for b in budget_rows:
        if b["percent"] >= 100:
            alerts.append({"kind": "budget", "level": "high", "text": f"{b['category']} is over budget: ₹{b['spent']:,.0f} of ₹{b['limit']:,.0f}."})
        elif b["percent"] >= 80:
            alerts.append({"kind": "budget", "level": "mid", "text": f"{b['category']} is at {b['percent']}% of its ₹{b['limit']:,.0f} budget."})
    older = df[(df["month"] < month) & (df["direction"] == "debit")]
    if older["month"].nunique() >= 2:
        avg = older.groupby(["month", "category"])["amount"].sum().groupby("category").mean()
        for cat, amt in by_cat.items():
            a = float(avg.get(cat, 0))
            if a and amt >= 1.8 * a and amt - a >= 1000:
                alerts.append({"kind": "unusual", "level": "mid",
                               "text": f"{cat}: ₹{amt:,.0f} this month, {amt / a:.1f}× your usual ₹{a:,.0f}."})
    rec = recurring(df)
    regular = {norm_party(r["payee"]) for r in rec}
    if len(deb) >= 5:
        med = float(deb["amount"].median())
        big = deb[(deb["amount"] >= max(5000, 3 * med)) & ~deb["counterparty"].map(norm_party).isin(regular)
                  & ~deb["category"].isin(["Rent", "EMI and loans"])]
        for _, r in big.head(3).iterrows():
            alerts.append({"kind": "large", "level": "info",
                           "text": f"Large payment: ₹{r['amount']:,.0f} to {r['counterparty']} on {r['date']}."})
    return {
        "empty": False, "month": month, "months": ms, "prev_month": prev,
        "spent": round(float(deb["amount"].sum()), 2), "received": round(float(cre["amount"].sum()), 2),
        "spent_today": round(float(df[(df["date"] == today) & (df["direction"] == "debit")]["amount"].sum()), 2),
        "count": int(len(cur)),
        "business_spent": round(float(deb[deb["tag"] == "business"]["amount"].sum()), 2),
        "by_category": [{"category": k, "amount": round(float(v), 2), "prev": round(float(prev_by_cat.get(k, 0)), 2)} for k, v in by_cat.items()],
        "income_by_category": [{"category": k, "amount": round(float(v), 2)} for k, v in by_cat_in.items()],
        "by_app": [{"app": k, "amount": round(float(v), 2)} for k, v in by_app.items()],
        "top_payees": [{"payee": k, "amount": round(float(v["sum"]), 2), "times": int(v["count"])} for k, v in top_payees.iterrows()],
        "daily": [{"date": k, "amount": round(float(v), 2)} for k, v in days.items()],
        "budgets": budget_rows, "alerts": alerts, "recurring": rec,
        "imports": import_list(user_id),
    }


def import_list(user_id: int) -> list[dict]:
    return [dict(r) for r in db.q("SELECT id, ts, source, file_kind, added, dupes, status FROM money_imports "
                                  "WHERE user_id=? ORDER BY ts DESC LIMIT 30", (user_id,))]


def stats_for_agents(s: dict) -> str:
    """The verified numbers the money agents are allowed to talk about (no names of people)."""
    def cats(rows):
        return "; ".join(f"{r['category']} ₹{r['amount']:,.0f}" + (f" (last month ₹{r['prev']:,.0f})" if r.get("prev") else "") for r in rows)
    payees = "; ".join(f"{p['payee'] if not looks_like_person(p['payee']) else 'a person'} ₹{p['amount']:,.0f} ×{p['times']}"
                       for p in s["top_payees"])
    rec = "; ".join(f"{r['category']} ₹{r['amount']:,.0f} every {r['every_days']} days" for r in s["recurring"])
    return (f"Month: {s['month']}. Spent ₹{s['spent']:,.0f}. Received ₹{s['received']:,.0f}. "
            f"Saved ₹{s['received'] - s['spent']:,.0f}. Transactions: {s['count']}. Business spending ₹{s['business_spent']:,.0f}.\n"
            f"Spending by category: {cats(s['by_category'])}\n"
            f"Income by category: {cats(s['income_by_category'])}\n"
            f"By app: " + "; ".join(f"{a['app']} ₹{a['amount']:,.0f}" for a in s["by_app"]) + "\n"
            f"Top payees: {payees}\nRecurring payments: {rec or 'none found'}\n"
            f"Budgets: " + ("; ".join(f"{b['category']} {b['percent']}% of ₹{b['limit']:,.0f}" for b in s["budgets"]) or "none set") + "\n"
            f"Alerts: " + ("; ".join(a["text"] for a in s["alerts"]) or "none"))


def ledger_csv(user_id: int) -> bytes:
    df = frame(user_id)
    cols = ["date", "time", "counterparty", "category", "direction", "amount", "app", "tag"]
    out = df[cols] if len(df) else pd.DataFrame(columns=cols)
    return out.to_csv(index=False).encode()


def excel_report(user_id: int, month: str | None) -> bytes:
    from openpyxl import Workbook
    from .files import excel_safe
    s = summary(user_id, month)
    df = frame(user_id)
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    if s.get("empty"):
        ws.append(["No transactions yet"])
    else:
        ws.append(["Month", s["month"]])
        ws.append(["Spent (₹)", s["spent"]])
        ws.append(["Received (₹)", s["received"]])
        ws.append(["Saved (₹)", round(s["received"] - s["spent"], 2)])
        ws.append([])
        ws.append(["Spending by category", "Amount (₹)", "Last month (₹)"])
        for r in s["by_category"]:
            ws.append([r["category"], r["amount"], r["prev"]])
        ws.append([])
        ws.append(["Income by category", "Amount (₹)"])
        for r in s["income_by_category"]:
            ws.append([r["category"], r["amount"]])
    tw = wb.create_sheet("Transactions")
    tw.append(["Date", "Time", "Payee / payer", "Category", "In / out", "Amount (₹)", "App", "Tag", "UPI ref"])
    sub = df if not month or not len(df) else df[df["month"] == s.get("month")]
    for _, r in sub.iterrows():
        tw.append([r["date"], r["time"], excel_safe(r["counterparty"]), r["category"],
                   "Out" if r["direction"] == "debit" else "In", r["amount"], r["app"], r["tag"], r["upi_ref"]])
    rw = wb.create_sheet("Recurring")
    rw.append(["Payee", "Category", "Amount (₹)", "Every (days)", "Last paid", "Next due"])
    for r in s.get("recurring", []):
        rw.append([excel_safe(r["payee"]), r["category"], r["amount"], r["every_days"], r["last_paid"], r["next_due"]])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
