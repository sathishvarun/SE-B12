"""Demo data: one demo ward officer + the sample week processed by the agents + some citizen activity.
Runs once on first start when DEMO_SEED=1. Never enabled in production (config refuses it)."""
import os
import random
from datetime import date, timedelta

from . import agents, analytics, config, db, master, security

DEMO_EMAIL = os.getenv("DEMO_EMAIL", "demo.officer@kural.demo").lower()
DEMO_PASSWORD = os.getenv("DEMO_PASSWORD") or "KuralDemo#2026"
STAFF = [("Murugan S", "water_supply"), ("Selvi K", "solid_waste"), ("Ravi P", "sewage_drainage"),
         ("Anand R", "streetlights"), ("Kumar V", "roads"), ("Banu M", "public_health")]
NOTES = {"water_supply": "Valve repaired and supply restored; tanker sent for one day.",
         "sewage_drainage": "Manhole desilted with jetting machine; area disinfected.",
         "roads": "Pothole patched with cold mix; permanent relaying scheduled.",
         "streetlights": "Faulty LED fittings replaced; line checked by electrician.",
         "solid_waste": "Garbage cleared and bin replaced; daily pickup confirmed.",
         "public_health": "Fogging and larvicide done across the street.",
         "encroachment": "Notice served; footpath cleared with police support.",
         "property_tax": "Receipt re-issued and sent to the petitioner.", "other": "Attended by ward staff."}


def seed() -> None:
    with db.tx() as con:
        if con.execute("SELECT 1 FROM users WHERE is_demo=1").fetchone():
            return
        west = con.execute("SELECT id FROM zones WHERE name='West'").fetchone()[0]
        uid = con.execute(
            "INSERT INTO users(name,email,password_hash,role,level,designation,phone,zone_id,created_at,is_demo) "
            "VALUES(?,?,?,?,?,?,?,?,?,1)", ("Demo Ward Team", DEMO_EMAIL, security.hash_pw(DEMO_PASSWORD),
                                           "officer", 1, "Ward team · West zone (demo)", "", west, db.now())).lastrowid
        ward_ids = [r[0] for r in con.execute("SELECT id FROM wards WHERE zone_id=?", (west,))]
        for w in ward_ids:
            con.execute("INSERT INTO user_wards(user_id,ward_id) VALUES(?,?)", (uid, w))
        for i, w in enumerate(ward_ids[:8]):
            name, dept = STAFF[i % len(STAFF)]
            con.execute("INSERT INTO field_staff(ward_id,name,phone,department,created_by,created_at) VALUES(?,?,?,?,?,?)",
                        (w, name, f"9{random.randint(100000000, 999999999)}", dept, uid, db.now()))
        admin = con.execute("SELECT * FROM users WHERE role='admin'").fetchone()
        bid = con.execute("INSERT INTO batches(user_id,filename,rows,mode,created_at) VALUES(?,?,?,?,?)",
                          (admin["id"], "sample_petitions_week49.csv", 0, config.mode(), db.now())).lastrowid
    # the sample week goes through the full agent pipeline with the built-in engine (no AI credits spent)
    df, dropped, _ = analytics.read_csv((config.DATA_DIR / "sample_petitions_week49.csv").read_bytes())
    rows = [{"ext_id": r.petition_id, "date": r.date, "channel": r.channel, "ward_raw": r.ward,
             "petition_text": r.petition_text, "petitioner": r.petitioner, "contact": r.contact, "source": "bulk"}
            for r in df.itertuples(index=False)]
    res = agents.process(rows, "bulk", dict(admin), bid, demo=True)
    rnd = random.Random(7)
    with db.tx() as con:
        con.execute("UPDATE batches SET rows=?, processed=?, dropped=?, mode='demo', state='done', finished_at=? "
                    "WHERE id=?", (len(rows), len(rows), dropped, db.now(), bid))
        ids = [r["id"] for r in con.execute("SELECT id FROM petitions WHERE status='new' ORDER BY id")]
        staff = {r["department"]: r["name"] for r in con.execute("SELECT name, department FROM field_staff")}
        for pid in rnd.sample(ids, k=len(ids) // 3):  # a third already resolved, some with citizen ratings
            p = con.execute("SELECT department, date, sla_due FROM petitions WHERE id=?", (pid,)).fetchone()
            d0 = date.fromisoformat(p["date"])
            done = min(d0 + timedelta(days=rnd.choice([0, 1, 2, 3, 5, 8])), date.today())
            con.execute("UPDATE petitions SET status='resolved', assigned_to=?, resolution_note=?, resolved_at=?, "
                        "rating=?, updated_at=? WHERE id=?",
                        (staff.get(p["department"], "Ward staff"), NOTES.get(p["department"], NOTES["other"]),
                         done.isoformat() + "T10:00:00+00:00", rnd.choice([None, 3, 4, 4, 5, 5, 5, 2]), db.now(), pid))
            db.event(con, pid, "Demo Ward Team", "updated", "status → resolved")
        rest = [i for i in ids if con.execute("SELECT status FROM petitions WHERE id=?", (i,)).fetchone()[0] == "new"]
        for pid in rnd.sample(rest, k=len(rest) // 4):
            con.execute("UPDATE petitions SET status='assigned', assigned_to=? WHERE id=?",
                        (rnd.choice([s[0] for s in STAFF]), pid))
    for text, ward in [("Streetlight near Selvapuram bus stop has not worked for 5 days. Very dark at night.", 73),
                       ("Kuppai vandi 3 naala varala, Gandhipuram 5th street la romba naaram.", 45)]:
        ext = f"KRL-DEMO-{ward:03d}"
        agents.process([{"ext_id": ext, "date": date.today().isoformat(), "channel": "portal",
                         "ward_raw": f"Ward {ward}", "petition_text": text, "petitioner": "Demo Citizen",
                         "contact": "9876500000", "source": "citizen"}], "citizen", None, demo=True)
    agents.escalation_sweep()
    with db.tx() as con:
        db.log(con, "demo_seeded", f"{res['kept']} sample petitions, demo officer {DEMO_EMAIL}")
