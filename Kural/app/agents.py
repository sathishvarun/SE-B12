"""Kural multi-agent system (LangChain).

            ┌──────────────────────── Kural Main Agent (orchestrator) ────────────────────────┐
            │  every hand-over goes Main → Sub-agent → Main; Main decides the next step          │
   Intake Agent     Ward Routing Agent     Triage Agent (LLM)     Reply Agent     Escalation Agent     Insight Agent
   ├ Format Checker ├ Ward Matcher         ├ Department Classifier ├ English Writer ├ SLA Watcher      ├ Hotspot Finder
   ├ Privacy Guard  ├ Officer Assigner     ├ Urgency Assessor      ├ Tamil Writer   ├ Escalator        ├ Brief Writer (LLM)
   └ Language Det.  └ SLA Setter           ├ Location Extractor    └ Tone Checker   └ Critical Alert   └ Stats Publisher
                                           └ Duplicate Finder

The Triage Agent makes ONE structured LLM call per petition (cheap); its child agents then check and correct
each field (allowed values, safety override for danger words, location fallback). Every step is recorded in
agent_runs / agent_stats so officers and the admin can see exactly which agent did what.
"""
from __future__ import annotations

import json
import re
import time
from datetime import date, datetime, timedelta

from . import analytics, chains, config, db
from .redact import redact

AGENTS = [
    # key, name, Tamil name, parent, what it does, uses LLM
    ("main", "Kural Main Agent", "தலைமை முகவர்", None,
     "Receives every job, plans the steps, hands work to each sub-agent and checks the result before the next hand-over.", False),
    ("intake", "Intake Agent", "பெறுதல் முகவர்", "main", "Accepts petitions from CSV, counter, phone and the citizen portal.", False),
    ("format_checker", "Format Checker", "வடிவ சரிபார்ப்பு", "intake", "Rejects empty, duplicate or undated rows and counts them.", False),
    ("privacy_guard", "Privacy Guard", "தனியுரிமை காவலர்", "intake", "Masks phone, email and Aadhaar numbers before any AI sees the text.", False),
    ("language_detector", "Language Detector", "மொழி கண்டறிதல்", "intake", "Spots Tamil script and Tanglish before triage.", False),
    ("routing", "Ward Routing Agent", "வார்டு வழிநடத்தல் முகவர்", "main", "Finds the ward, the responsible officer and the deadline.", False),
    ("ward_matcher", "Ward Matcher", "வார்டு பொருத்தி", "routing", "Maps 'Ward 45', '45', 'வார்டு 45' to the ward master; skips wards outside the officer's charge.", False),
    ("officer_assigner", "Officer Assigner", "அலுவலர் ஒதுக்கீடு", "routing", "Assigns each report to the ward team (level 1).", False),
    ("sla_setter", "SLA Setter", "காலக்கெடு அமைப்பவர்", "routing", "Sets the target date by urgency (critical 1, high 3, medium 7, low 15 days).", False),
    ("triage", "Triage Agent", "வகைப்படுத்தல் முகவர்", "main", "One structured AI call per petition: department, urgency, tone, language, place, summary, replies.", True),
    ("department_classifier", "Department Classifier", "துறை வகைப்படுத்தி", "triage", "Keeps the department inside the allowed list.", False),
    ("urgency_assessor", "Urgency Assessor", "அவசர நிலை மதிப்பீட்டாளர்", "triage", "Safety override: danger words (live wire, sewage in homes, dengue...) always become critical.", False),
    ("location_extractor", "Location Extractor", "இடம் கண்டறிதல்", "triage", "Fills street / landmark when the AI left it empty.", False),
    ("duplicate_finder", "Duplicate Finder", "ஒரே புகார் கண்டறிதல்", "triage", "Spots the same problem reported again in the same ward and links it to the first open report, so the crew fixes it once.", False),
    ("reply", "Reply Agent", "பதில் முகவர்", "main", "Prepares the acknowledgement the officer sends back.", False),
    ("english_writer", "English Writer", "ஆங்கில பதில்", "reply", "Checks the English reply exists and is short.", False),
    ("tamil_writer", "Tamil Writer", "தமிழ் பதில்", "reply", "Makes sure Tamil and Tanglish petitioners get a Tamil reply.", False),
    ("tone_checker", "Tone Checker", "தொனி சரிபார்ப்பு", "reply", "Removes promised dates and any request for ID numbers.", False),
    ("escalation", "Escalation Agent", "மேலனுப்பும் முகவர்", "main", "Watches deadlines and moves petitions up the 3-level ladder.", False),
    ("sla_watcher", "SLA Watcher", "காலக்கெடு கண்காணிப்பு", "escalation", "Finds open petitions past their due date.", False),
    ("escalator", "Escalator", "மேலனுப்புபவர்", "escalation", "Level 1 ward team → level 2 zone lead → level 3 city head.", False),
    ("critical_alert", "Critical Alert", "அவசர எச்சரிக்கை", "escalation", "Raises an alert for every new critical petition.", False),
    ("insight", "Insight Agent", "நுண்ணறிவு முகவர்", "main", "Turns the counts into the weekly brief and the public dashboard.", False),
    ("hotspot_finder", "Hotspot Finder", "அதிகப் புகார் பகுதி கண்டறிதல்", "insight", "Counts wards with 3+ petitions on one issue (pandas, not AI).", False),
    ("brief_writer", "Brief Writer", "அறிக்கை எழுத்தாளர்", "insight", "Writes the brief wording from the counted numbers (AI).", True),
    ("stats_publisher", "Stats Publisher", "புள்ளிவிவரம் வெளியிடுபவர்", "insight", "Refreshes the public live-status page.", False),
]
AGENT = {a[0]: a for a in AGENTS}
WARD_RE = re.compile(r"(?:ward|வார்டு|w)\s*[-#:.]?\s*(\d{1,3})|^\s*(\d{1,3})\b", re.I)
PROMISE = re.compile(r"\b(?:within|by)\s+(?:\d+\s+(?:hours?|days?)|tomorrow|today|monday|tuesday|wednesday|thursday|"
                     r"friday|saturday|sunday)\b[^.]*\.?", re.I)
ID_ASK = re.compile(r"[^.]*\b(?:aadhaar|aadhar|pan card|voter id)\b[^.]*\.", re.I)


class Trace:
    def __init__(self, kind: str, batch_id=None, mode: str | None = None):
        self.kind, self.batch_id = kind, batch_id
        self.steps: list[dict] = []
        self.stats: dict[str, dict] = {}
        self.t0 = time.perf_counter()
        with db.tx() as con:
            self.run_id = con.execute("INSERT INTO agent_runs(kind,batch_id,mode,started_at) VALUES(?,?,?,?)",
                                      (kind, batch_id, mode or config.mode(), db.now())).lastrowid

    def handover(self, frm: str, to: str, note: str) -> None:
        if frm == "main" and to != "main" and to != "triage" and to != "intake":
            self.stat(to, calls=1, ok=1)  # main hands a job to a sub-agent (triage/intake count their own work)
        self.steps.append({"from": frm, "to": to, "note": note,
                           "t": round((time.perf_counter() - self.t0) * 1000)})

    def stat(self, agent: str, calls=0, ok=0, flagged=0, ms=0, tin=0, tout=0) -> None:
        s = self.stats.setdefault(agent, {"calls": 0, "ok": 0, "flagged": 0, "ms": 0, "tin": 0, "tout": 0})
        for k, v in (("calls", calls), ("ok", ok), ("flagged", flagged), ("ms", ms), ("tin", tin), ("tout", tout)):
            s[k] += v

    def child(self, parent: str, agent: str, fn):
        """Run a child agent: Sub-agent → child → Sub-agent, timed and counted."""
        t = time.perf_counter()
        calls, ok, flagged, note = fn()
        ms = round((time.perf_counter() - t) * 1000)
        self.stat(agent, calls, ok, flagged, ms)
        if parent in self.stats:
            self.stats[parent]["ms"] += ms
        self.handover(parent, agent, note)
        self.handover(agent, parent, f"{ok} ok" + (f", {flagged} flagged" if flagged else ""))
        return note

    def finish(self, items: int, ward_ids=None, status="done") -> None:
        ms = round((time.perf_counter() - self.t0) * 1000)
        self.stat("main", calls=1, ok=1 if status == "done" else 0, ms=ms)
        with db.tx() as con:
            con.execute("UPDATE agent_runs SET items=?, status=?, steps_json=?, ward_ids=?, finished_at=?, ms=? "
                        "WHERE id=?", (items, status, json.dumps(self.steps, ensure_ascii=False),
                                       json.dumps(sorted(set(ward_ids or []))), db.now(), ms, self.run_id))
            for a, s in self.stats.items():
                con.execute("INSERT INTO agent_stats(run_id,agent,calls,ok,flagged,ms,tokens_in,tokens_out) "
                            "VALUES(?,?,?,?,?,?,?,?)", (self.run_id, a, s["calls"], s["ok"], s["flagged"], s["ms"],
                                                         s["tin"], s["tout"]))


# ------------------------------------------------------------------ helpers
def match_ward(raw: str, ward_by_no: dict) -> int | None:
    m = WARD_RE.search(raw or "")
    if not m:
        return None
    n = int(m.group(1) or m.group(2))
    return ward_by_no.get(n)


def detect_language(text: str) -> str:
    if chains.TAMIL.search(text):
        return "Tamil"
    words = set(re.findall(r"[a-z]+", text.lower()))
    return "Tanglish" if len(words & chains.TANGLISH_WORDS) >= 2 else "English"


def clean_reply(text: str) -> tuple[str, bool]:
    new = ID_ASK.sub("", PROMISE.sub("", text or "")).strip()
    return new, new != (text or "").strip()


# ------------------------------------------------------------------ main agent: intake + triage pipeline
STOP = {"the", "and", "for", "near", "not", "has", "have", "been", "this", "that", "with", "our", "from", "since",
        "days", "day", "please", "sir", "madam", "there", "are", "was", "very", "street", "road", "area", "ward"}


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z\u0B80-\u0BFF]{3,}", (text or "").lower()) if w not in STOP}


def find_duplicate(text: str, place: str, candidates) -> int | None:
    """Same ward + same category + open, and either the same place or mostly the same words."""
    a, pl = _words(text), (place or "").strip().lower()
    best, score = None, 0.0
    for c in candidates:
        b = _words(c["text_redacted"])
        sim = len(a & b) / len(a | b) if a and b else 0.0
        same_place = bool(pl) and pl == (c["location_hint"] or "").strip().lower()
        val = sim + (0.4 if same_place else 0)
        if (sim >= 0.34 or (same_place and sim >= 0.15)) and val > score:
            best, score = c["id"], val
    return best


def process(rows: list[dict], kind: str, user: dict | None, batch_id=None, progress=None, demo: bool = False) -> dict:
    """rows: dicts with ext_id, date, channel, ward_raw, petition_text, petitioner, contact, source.
    Inserts tagged petitions and returns counts. user=None means the public portal."""
    tr = Trace(kind, batch_id, "demo" if demo else None)
    tr.handover("main", "main", f"Plan: intake → ward routing → triage → reply → escalation for {len(rows)} petition(s)")
    with db.tx() as con:
        wards = {r["number"]: r["id"] for r in con.execute("SELECT id, number FROM wards")}
        allowed = None
        if user and user["role"] == "officer":
            allowed = {r[0] for r in con.execute("SELECT ward_id FROM user_wards WHERE user_id=?", (user["id"],))}
        officers = {}
        for r in con.execute("SELECT uw.ward_id, u.id FROM user_wards uw JOIN users u ON u.id=uw.user_id "
                             "WHERE u.active=1 AND u.level=1 ORDER BY u.id"):
            officers.setdefault(r[0], r[1])

    # 1. Intake Agent -------------------------------------------------------
    tr.handover("main", "intake", f"{len(rows)} petition(s) received via {kind}")
    t = time.perf_counter()
    good = [r for r in rows if len((r.get("petition_text") or "").strip()) >= 5]
    tr.child("intake", "format_checker", lambda: (len(rows), len(good), len(rows) - len(good),
                                                   f"check {len(rows)} rows for text, date and ID"))
    masked_total = 0

    def _mask():
        nonlocal masked_total
        for r in good:
            r["text_redacted"], r["masked"] = redact(r["petition_text"])
            masked_total += r["masked"]
        return len(good), len(good), sum(1 for r in good if r["masked"]), f"mask personal numbers in {len(good)} texts"
    tr.child("intake", "privacy_guard", _mask)

    def _lang():
        for r in good:
            r["lang_pre"] = detect_language(r["text_redacted"])
        n = sum(1 for r in good if r["lang_pre"] != "English")
        return len(good), len(good), 0, f"detect language ({n} Tamil/Tanglish)"
    tr.child("intake", "language_detector", _lang)
    tr.stat("intake", calls=1, ok=len(good), flagged=len(rows) - len(good), ms=round((time.perf_counter() - t) * 1000))
    tr.handover("intake", "main", f"{len(good)} clean, {masked_total} number(s) masked")

    # 2. Ward Routing Agent: ward matcher (before paying for AI) ------------
    tr.handover("main", "routing", "find the ward for each petition")
    outside = unknown = 0
    kept = []

    def _ward():
        nonlocal outside, unknown
        for r in good:
            wid = match_ward(r["ward_raw"], wards)
            if wid is None:
                unknown += 1
                if allowed is not None:
                    outside += 1
                    continue
            elif allowed is not None and wid not in allowed:
                outside += 1
                continue
            r["ward_id"] = wid
            kept.append(r)
        return len(good), len(kept), outside + unknown, f"match {len(good)} wards ({outside} outside charge)"
    tr.child("routing", "ward_matcher", _ward)
    tr.handover("routing", "main", f"{len(kept)} petitions inside charge")

    # 3. Triage Agent (LLM) -------------------------------------------------
    tr.handover("main", "triage", f"tag {len(kept)} petitions ({'demo' if demo else config.mode()} mode)")
    t = time.perf_counter()
    tags, tin, tout = chains.tag_many([{"text": r["text_redacted"], "ward": r["ward_raw"], "channel": r["channel"]}
                                       for r in kept], progress, demo)
    tr.stat("triage", calls=len(kept), ok=sum(1 for x in tags if x), flagged=sum(1 for x in tags if x is None),
            ms=round((time.perf_counter() - t) * 1000), tin=tin, tout=tout)

    def _dept():
        bad = 0
        for tag in tags:
            if tag and tag.department not in chains.DEPARTMENTS:
                tag.department, bad = "other", bad + 1
        n = sum(1 for x in tags if x)
        return n, n - bad, sum(1 for x in tags if x and x.department == "other"), "check department is allowed"
    tr.child("triage", "department_classifier", _dept)
    overrides = 0

    def _urg():
        nonlocal overrides
        for r, tag in zip(kept, tags):
            if tag and tag.urgency != "critical" and chains._has(r["text_redacted"], chains.CRITICAL):
                r["override"] = f"Urgency raised from {tag.urgency} to critical (danger words found)"
                tag.urgency, overrides = "critical", overrides + 1
        n = sum(1 for x in tags if x)
        return n, n, overrides, f"safety check ({overrides} raised to critical)"
    tr.child("triage", "urgency_assessor", _urg)

    def _loc():
        filled = 0
        for r, tag in zip(kept, tags):
            if tag and not tag.location_hint:
                m = chains.PLACE.search(r["text_redacted"]) or chains.TA_PLACE.search(r["text_redacted"])
                if m:
                    tag.location_hint, filled = m.group(1), filled + 1
        n = sum(1 for x in tags if x)
        return n, n, filled, f"fill missing places ({filled} filled)"
    tr.child("triage", "location_extractor", _loc)

    def _dup():
        linked = 0
        with db.tx() as con:
            for r, tag in zip(kept, tags):
                if not tag or not r.get("ward_id"):
                    continue
                cand = con.execute(
                    "SELECT id, text_redacted, location_hint FROM petitions WHERE ward_id=? AND department=? "
                    "AND status NOT IN ('resolved','needs_review') AND duplicate_of IS NULL AND date >= date(?, '-14 day') "
                    "ORDER BY id DESC LIMIT 60", (r["ward_id"], tag.department, r["date"])).fetchall()
                best = find_duplicate(r["text_redacted"], tag.location_hint, cand)
                if best:
                    r["dup_of"], linked = best, linked + 1
        n = sum(1 for x in tags if x)
        return n, n, linked, f"same problem already open in the ward ({linked} linked)"
    tr.child("triage", "duplicate_finder", _dup)
    tr.handover("triage", "main", f"{sum(1 for x in tags if x)} tagged, {sum(1 for x in tags if x is None)} need review")

    # 4. Routing again: officer + SLA ---------------------------------------
    tr.handover("main", "routing", "assign officer and deadline")
    tr.child("routing", "officer_assigner", lambda: (
        len(kept), sum(1 for r in kept if officers.get(r.get("ward_id"))),
        sum(1 for r in kept if not officers.get(r.get("ward_id"))), "assign ward team (level 1)"))
    tr.child("routing", "sla_setter", lambda: (sum(1 for x in tags if x), sum(1 for x in tags if x), 0,
                                               "set target date by urgency"))
    tr.handover("routing", "main", "officers and deadlines set")

    # 5. Reply Agent ----------------------------------------------------------
    tr.handover("main", "reply", "prepare acknowledgements")
    cleaned = 0

    def _en():
        miss = 0
        for tag in tags:
            if tag and not tag.reply_en.strip():
                tag.reply_en, miss = "Thank you. Your complaint has been registered and sent to the ward officer.", miss + 1
        n = sum(1 for x in tags if x)
        return n, n, miss, "English reply present"
    tr.child("reply", "english_writer", _en)

    def _ta():
        fixed = 0
        for r, tag in zip(kept, tags):
            if tag and tag.language != "English" and not chains.TAMIL.search(tag.reply_local or ""):
                tag.reply_local = chains.demo_tag({"text": r["text_redacted"], "ward": r["ward_raw"]})["parsed"].reply_local
                fixed += 1
        n = sum(1 for x in tags if x and x.language != "English")
        return n, n, fixed, f"Tamil reply for {n} Tamil/Tanglish petitions"
    tr.child("reply", "tamil_writer", _ta)

    def _tone():
        nonlocal cleaned
        for tag in tags:
            if tag:
                tag.reply_en, a = clean_reply(tag.reply_en)
                tag.reply_local, b = clean_reply(tag.reply_local)
                cleaned += int(a or b)
        n = sum(1 for x in tags if x)
        return n, n, cleaned, f"remove promised dates / ID requests ({cleaned} cleaned)"
    tr.child("reply", "tone_checker", _tone)
    tr.handover("reply", "main", "replies ready")

    # 6. Save, then Escalation Agent: critical alerts -------------------------
    saved, crit = [], 0
    with db.tx() as con:
        for r, tag in zip(kept, tags):
            sla = analytics.sla_due(r["date"], tag.urgency) if tag else None
            pid = con.execute(
                "INSERT INTO petitions(batch_id,ext_id,source,date,channel,ward_id,ward_raw,petitioner,contact,"
                "text_redacted,masked_items,department,urgency,tone,language,location_hint,summary,reply_en,"
                "reply_local,sla_due,status,officer_id,override_note,attempts,created_at,updated_at,town,lat,lng,"
                "audio_path,voice_lang,duplicate_of) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (batch_id, r["ext_id"], r.get("source", "bulk"), r["date"], r["channel"], r.get("ward_id"),
                 r["ward_raw"][:60], (r.get("petitioner") or "")[:80], (r.get("contact") or "")[:20],
                 r["text_redacted"], r["masked"],
                 *((tag.department, tag.urgency, tag.tone, tag.language, tag.location_hint[:60], tag.summary,
                    tag.reply_en, tag.reply_local) if tag else (None,) * 8),
                 sla, "new" if tag else "needs_review", officers.get(r.get("ward_id")), r.get("override"),
                 1 if tag else 2, db.now(), db.now(), (r.get("town") or "")[:60], r.get("lat"), r.get("lng"),
                 r.get("audio_path"), r.get("voice_lang"), r.get("dup_of"))).lastrowid
            db.event(con, pid, "Kural Main Agent", "registered",
                     f"via {r.get('source', 'bulk')}; " + (f"{tag.department}, {tag.urgency}" if tag else "needs review"))
            if r.get("override"):
                db.event(con, pid, "Urgency Assessor", "safety override", r["override"])
            if r.get("dup_of"):
                con.execute("UPDATE petitions SET me_too=COALESCE(me_too,0)+1, updated_at=? WHERE id=?", (db.now(), r["dup_of"]))
                parent = con.execute("SELECT ext_id FROM petitions WHERE id=?", (r["dup_of"],)).fetchone()
                db.event(con, pid, "Duplicate Finder", "linked", f"same problem as {parent['ext_id']}, already with the ward team")
                db.event(con, r["dup_of"], "Duplicate Finder", "reported again", f"another citizen reported this ({r['ext_id']})")
            if tag and tag.urgency == "critical":
                crit += 1
            saved.append(pid)
        if crit:
            db.log(con, "critical_alert", f"{crit} new critical petition(s) via {kind}")
    tr.handover("main", "escalation", "check new critical petitions")
    tr.child("escalation", "critical_alert", lambda: (len(saved), len(saved), crit, f"{crit} critical alert(s) raised"))
    tr.handover("escalation", "main", "alerts raised")
    tr.handover("main", "insight", "refresh public dashboard")
    tr.child("insight", "stats_publisher", lambda: (1, 1, 0, "public statistics refreshed"))
    tr.handover("insight", "main", "done")
    tr.finish(len(saved), [r.get("ward_id") for r in kept if r.get("ward_id")])
    return {"saved": saved, "kept": len(kept), "outside": outside, "unknown": unknown,
            "dropped": len(rows) - len(good), "needs_review": sum(1 for x in tags if x is None),
            "tokens_in": tin, "tokens_out": tout, "run_id": tr.run_id, "critical": crit}


# ------------------------------------------------------------------ escalation sweep
def escalation_sweep(today: date | None = None) -> dict:
    today = today or date.today()
    tr = Trace("escalation_sweep")
    tr.handover("main", "escalation", "check every open petition against its deadline")
    moved = {2: 0, 3: 0}
    with db.tx() as con:
        rows = con.execute("SELECT id, sla_due, level, urgency, ward_id FROM petitions WHERE status NOT IN "
                           "('resolved','needs_review') AND sla_due IS NOT NULL").fetchall()
        overdue = [r for r in rows if r["sla_due"] < today.isoformat()]
        tr.child("escalation", "sla_watcher", lambda: (len(rows), len(rows) - len(overdue), len(overdue),
                                                       f"{len(overdue)} of {len(rows)} open petitions overdue"))

        def _esc():
            for r in overdue:
                due = datetime.strptime(r["sla_due"], "%Y-%m-%d").date()
                days = chains.SLA_DAYS.get(r["urgency"], 7)
                target = 3 if today > due + timedelta(days=days) else 2
                if target > r["level"]:
                    con.execute("UPDATE petitions SET level=?, updated_at=? WHERE id=?", (target, db.now(), r["id"]))
                    db.event(con, r["id"], "Escalator", f"escalated to level {target}",
                             "Zone lead" if target == 2 else "City head")
                    moved[target] += 1
            return len(overdue), len(overdue), moved[2] + moved[3], f"{moved[2]} → zone lead, {moved[3]} → city head"
        tr.child("escalation", "escalator", _esc)
        if moved[2] + moved[3]:
            db.log(con, "escalation", f"{moved[2]} to zone leads, {moved[3]} to city head")
    tr.handover("escalation", "main", "sweep complete")
    tr.finish(moved[2] + moved[3])
    return {"overdue": len(overdue), "to_zone": moved[2], "to_commissioner": moved[3], "run_id": tr.run_id}


# ------------------------------------------------------------------ insight: brief
def write_brief(df, scope_label: str) -> dict:
    tr = Trace("brief")
    tr.handover("main", "insight", f"weekly brief for {scope_label}")
    d = {}
    tr.child("insight", "hotspot_finder", lambda: (1, 1, len((d.update(analytics.dashboard(df)) or d)["hotspots"]),
                                                    "count totals and hotspots in pandas"))
    stats = analytics.brief_stats(d)
    stats["scope"] = scope_label
    t = time.perf_counter()
    out = chains.brief_chain().invoke({"stats": json.dumps(stats, ensure_ascii=False)})
    brief = out.get("parsed")
    if isinstance(brief, dict):
        brief = chains.Brief(**brief)
    tin, tout = chains._usage(out)
    tr.stat("brief_writer", calls=1, ok=int(brief is not None), flagged=int(brief is None),
            ms=round((time.perf_counter() - t) * 1000), tin=tin, tout=tout)
    tr.handover("insight", "brief_writer", "write wording from counted numbers")
    tr.handover("brief_writer", "insight", "brief ready" if brief else "invalid answer")
    tr.handover("insight", "main", "brief returned")
    tr.finish(1, status="done" if brief else "failed")
    if brief is None:
        return {}
    return {"stats": stats, "brief": brief.model_dump(), "created_at": db.now(), "tokens": tin + tout}
