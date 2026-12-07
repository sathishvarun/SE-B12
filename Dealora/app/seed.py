"""Sample data so a new workspace is not empty. Every row is marked demo=1 and can be removed in Setup."""
import random
from datetime import date, timedelta

from . import db

ACCOUNTS = [("Ravi Constructions", "Construction", "Coimbatore"), ("Madhu Textiles", "Textiles", "Tiruppur"),
            ("Lakshmi Homes", "Real estate", "Chennai"), ("Arun Traders", "Retail", "Madurai"),
            ("Green Leaf Clinic", "Healthcare", "Salem"), ("Sri Balaji Hospital", "Healthcare", "Erode"),
            ("Kovai Foods", "Food", "Coimbatore"), ("Nila Exports", "Export", "Karur")]
PEOPLE = [("Ravi", "Chandran", "Director"), ("Madhu", "Sundaram", "Owner"), ("Lakshmi", "Narayanan", "Partner"),
          ("Arun", "Kumar", "Manager"), ("Divya", "Raman", "Admin head"), ("Suresh", "Babu", "CFO"),
          ("Meena", "Selvam", "Owner"), ("Karthik", "Raja", "Founder")]
LEADS = [("Priya", "Ramesh", "Priya Interiors", "Website", "Need a quote for 3 office floors, 2,400 sq ft"),
         ("Farook", "Ali", "Brew Street Café", "Instagram", "Café fit-out, opening in March"),
         ("Deepa", "Kumar", "", "WhatsApp", "Asked price for modular kitchen"),
         ("Senthil", "Murugan", "SM Logistics", "Referral", "Referred by Ravi, wants warehouse office"),
         ("Anitha", "Nair", "Bloom School", "Event", "Met at trade fair, 12 classrooms"),
         ("Vignesh", "Prabhu", "VP Motors", "Website", "Showroom redesign"),
         ("Hari", "Krishnan", "", "Telegram", "Asked about wardrobes")]
REASONS = ["Price too high", "Went silent", "Chose a competitor", "Timeline did not fit"]


def load(cid, uid):
    random.seed(7)
    now = db.now()
    today = date.today()
    fy = today.year if today.month >= 4 else today.year - 1
    acc_ids, con_ids = [], []
    for (name, ind, city), (fn, ln, title) in zip(ACCOUNTS, PEOPLE):
        a = db.insert("accounts", {"company_id": cid, "name": name, "industry": ind, "city": city,
                                   "phone": f"+91 98{random.randint(10000000, 99999999)}", "owner_id": uid,
                                   "annual_revenue": random.choice([2, 5, 12, 25]) * 1e7, "demo": 1, "created_at": now})
        c = db.insert("contacts", {"company_id": cid, "account_id": a, "first_name": fn, "last_name": ln, "title": title,
                                   "email": f"{fn.lower()}@example.com", "phone": f"+91 97{random.randint(10000000, 99999999)}",
                                   "owner_id": uid, "demo": 1, "created_at": now})
        acc_ids.append(a)
        con_ids.append(c)
    stages = ["Prospecting", "Qualification", "Proposal", "Negotiation"]
    for i in range(30):
        k = i % len(acc_ids)
        months_back = random.randint(0, max(0, (today.year - fy) * 12 + today.month - 4))
        d = (today.replace(day=1) - timedelta(days=30 * months_back)).replace(day=random.randint(1, 27))
        amount = random.choice([1.8, 2.4, 3.5, 4.2, 6.2, 8.3, 12.5]) * 1e5
        if i < 14:
            stage, reason, closed = "Closed Won", None, d.isoformat()
        elif i < 22:
            stage, reason, closed = "Closed Lost", random.choice(REASONS), d.isoformat()
        else:
            stage, reason, closed = random.choice(stages), None, None
        db.insert("opportunities", {
            "company_id": cid, "name": f"{ACCOUNTS[k][0]} - {random.choice(['Office', 'Showroom', 'Kitchen', 'Phase 2', 'Renovation'])}",
            "account_id": acc_ids[k], "contact_id": con_ids[k], "amount": amount, "stage": stage,
            "probability": {"Closed Won": 100, "Closed Lost": 0, "Prospecting": 10, "Qualification": 25,
                            "Proposal": 50, "Negotiation": 75}[stage],
            "close_date": closed or (today + timedelta(days=random.randint(7, 60))).isoformat(),
            "loss_reason": reason, "closed_at": closed, "owner_id": uid, "demo": 1, "created_at": now})
    for fn, ln, comp, src, note in LEADS:
        lid = db.insert("leads", {"company_id": cid, "first_name": fn, "last_name": ln, "company": comp or None,
                                  "email": f"{fn.lower()}.{ln.lower()}@example.com", "phone": f"+91 99{random.randint(10000000, 99999999)}",
                                  "source": src, "notes": note, "status": random.choice(["New", "Working", "Nurturing"]),
                                  "rating": random.choice(["Hot", "Warm", "Cold"]), "score": random.randint(25, 90),
                                  "owner_id": uid, "demo": 1, "created_at": now})
        db.insert("activities", {"company_id": cid, "type": "email", "subject": f"Thanks for reaching out, {fn}",
                                 "body": "Welcome email (demo).", "status": "sent", "related_type": "lead",
                                 "related_id": lid, "by_ai": 1, "demo": 1, "created_at": now})
    feedback = [("negative", "Delivery delayed again, very disappointed."), ("positive", "Great finish, thank you team!"),
                ("negative", "Price changed after the quote."), ("positive", "Happy with the site visit."),
                ("neutral", "Will check with partner and revert.")]
    for (s, text), c in zip(feedback, con_ids):
        db.insert("activities", {"company_id": cid, "type": "note", "subject": "Customer said", "body": text,
                                 "status": "done", "sentiment": s, "related_type": "contact", "related_id": c,
                                 "demo": 1, "created_at": now})
    for m in range(0, 8):
        d = date(fy, 4, 5) + timedelta(days=30 * m)
        if d <= today:
            for cat, amt in (("Materials", 3.2e5), ("Salaries", 1.2e5), ("Marketing", 0.3e5)):
                db.insert("expenses", {"company_id": cid, "date": d.isoformat(), "category": cat,
                                       "amount": amt * random.uniform(0.8, 1.2), "note": "Demo", "demo": 1})


def clear(cid):
    for t in ("activities", "opportunities", "contacts", "accounts", "leads", "expenses"):
        db.run(f"DELETE FROM {t} WHERE company_id=? AND demo=1", (cid,))
