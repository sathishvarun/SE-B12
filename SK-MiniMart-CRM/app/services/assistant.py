"""Quick help: answers from (1) the help pages and (2) only the records this person is allowed to see.

If neither has the answer, it opens a Case for the right department head and says so.
English and Tamil both work.
"""
import re
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Account, Activity, Case, Contact, Department, Lead, Message, Opportunity, Tenant, User, now
from ..security import department_head, get_scoped, mask_email, mask_phone, scoped, visible_owner_ids
from . import llm
from .knowledge import search
from .mailer import render_email, send_email
from .scoring import is_tamil

ROUTES = [
    ("hr", r"leave|holiday|salary|payslip|payroll|\bpf\b|esi|attendance|appraisal|விடுப்பு|சம்பளம்|லீவ்"),
    ("accounts", r"invoice|bill|billing|payment|paid|gst|refund|tax|பில்|பணம்|கட்டணம்|ஜிஎஸ்டி"),
    ("marketing", r"campaign|journey|template|segment|newsletter|unsubscribe|bulk mail|பிரச்சாரம்"),
    ("sales", r"lead|deal|opportunit|customer|quote|quotation|meeting|price|order|வாடிக்கையாளர்|லீட்|மீட்டிங்"),
]
STAGE_TA = {"new": "புதியது", "nurturing": "தொடர்பில்", "mql": "MQL (ஆர்வம்)", "sql": "SQL (விற்பனைக்குத் தயார்)",
            "opportunity": "வாய்ப்பு", "won": "வென்றது", "lost": "இழந்தது"}


def _route(text: str) -> str:
    t = text.lower()
    for kind, pattern in ROUTES:
        if re.search(pattern, t):
            return kind
    return "support"


def _lead_summary(db: Session, user: User, lead: Lead, ta: bool) -> str:
    c = db.get(Contact, lead.contact_id)
    owner = db.get(User, lead.owner_id) if lead.owner_id else None
    meet = db.scalars(select(Activity).where(Activity.lead_id == lead.id, Activity.kind == "meeting", Activity.status == "open")
                      .order_by(Activity.due_at)).first()
    last = db.scalars(select(Message).where(Message.contact_id == c.id).order_by(Message.created_at.desc())).first()
    company = c.account.name if c.account else (c.business_type or "-")
    reasons = "; ".join((lead.score_reasons or [])[:4]) or "-"
    when = (meet.due_at + timedelta(hours=5, minutes=30)).strftime("%a %d %b, %I:%M %p") if meet and meet.due_at else None
    if ta:
        parts = [f"லீட்: {c.full_name} ({company}, {c.city or '-'})",
                 f"நிலை: {STAGE_TA.get(lead.stage, lead.stage)} · மதிப்பெண் {lead.score}",
                 f"காரணம்: {reasons}", f"பொறுப்பாளர்: {owner.name if owner else '-'}",
                 f"தொலைபேசி: {mask_phone(c.phone, user) or '-'}"]
        if when:
            parts.append(f"அடுத்த மீட்டிங்: {when} ({meet.mode})")
        if last:
            parts.append(f"கடைசி மெசேஜ் ({last.channel}): \"{last.body[:120]}\"")
    else:
        parts = [f"Lead: {c.full_name} ({company}, {c.city or '-'})",
                 f"Stage: {lead.stage.upper()} · score {lead.score}",
                 f"Why: {reasons}", f"Owner: {owner.name if owner else '-'}",
                 f"Phone: {mask_phone(c.phone, user) or '-'} · Email: {mask_email(c.email, user) or '-'}"]
        if when:
            parts.append(f"Next meeting: {when} ({meet.mode})")
        if last:
            parts.append(f"Last message ({last.channel}, {last.direction}): \"{last.body[:120]}\"")
    return "\n".join(parts)


def _opp_summary(opp: Opportunity, ta: bool) -> str:
    if ta:
        return f"வாய்ப்பு: {opp.name} · ₹{opp.amount:,.0f} · நிலை {opp.stage} · தள்ளுபடி {opp.discount_pct:.0f}%"
    return f"Opportunity: {opp.name} · ₹{opp.amount:,.0f} · stage {opp.stage} · {opp.probability}% likely · discount {opp.discount_pct:.0f}%"


def record_context(db: Session, user: User, question: str, page_path: str, ta: bool) -> list[str]:
    found: list[str] = []
    seen_leads: set[int] = set()
    # 1. The record open on screen (only if this user may see it)
    m = re.search(r"/(leads|contacts|opportunities|accounts)/(\d+)", page_path or "")
    if m:
        kind, rid = m.group(1), int(m.group(2))
        try:
            if kind == "leads":
                lead = get_scoped(db, Lead, rid, user)
                found.append(_lead_summary(db, user, lead, ta)); seen_leads.add(lead.id)
            elif kind == "contacts":
                c = get_scoped(db, Contact, rid, user)
                lead = db.scalars(select(Lead).where(Lead.contact_id == c.id)).first()
                if lead:
                    found.append(_lead_summary(db, user, lead, ta)); seen_leads.add(lead.id)
            elif kind == "opportunities":
                found.append(_opp_summary(get_scoped(db, Opportunity, rid, user), ta))
            elif kind == "accounts":
                a = get_scoped(db, Account, rid, user)
                found.append(f"Account: {a.name} · {a.industry} · {a.city}")
        except HTTPException:
            pass
    # 2. Names mentioned in the question (searched only inside what this user can see)
    words = [w for w in re.findall(r"[A-Za-z]{3,}|[஀-௿]{2,}", question)
             if w.lower() not in {"the", "what", "about", "lead", "status", "show", "tell", "with", "how", "when", "where",
                                  "which", "who", "meeting", "opportunity", "this", "that", "and", "for", "next", "many", "leads"}]
    for w in words[:6]:
        like = f"%{w}%"
        for c in db.scalars(scoped(db, Contact, user).where(or_(Contact.first_name.ilike(like), Contact.last_name.ilike(like))).limit(2)):
            lead = db.scalars(select(Lead).where(Lead.contact_id == c.id)).first()
            if lead and lead.id not in seen_leads and db.scalars(scoped(db, Lead, user).where(Lead.id == lead.id)).first():
                found.append(_lead_summary(db, user, lead, ta)); seen_leads.add(lead.id)
        for o in db.scalars(scoped(db, Opportunity, user).where(Opportunity.name.ilike(like)).limit(2)):
            s = _opp_summary(o, ta)
            if s not in found:
                found.append(s)
        if len(found) >= 4:
            break
    # 3. "My" questions: counts and upcoming meetings inside this user's scope
    q = question.lower()
    if re.search(r"how many|count|எத்தனை|total|pipeline|my leads|என் லீட்", q):
        rows = db.execute(select(Lead.stage, func.count()).select_from(scoped(db, Lead, user).subquery())
                          .group_by("stage")).all()
        if rows:
            label = "உங்கள் லீட்கள்" if ta else "Leads you can see"
            found.append(f"{label}: " + ", ".join(f"{s.upper()} {n}" for s, n in rows))
        total = db.scalar(select(func.coalesce(func.sum(Opportunity.amount), 0)).select_from(
            scoped(db, Opportunity, user).where(Opportunity.stage.notin_(["won", "lost"])).subquery()))
        if total:
            found.append(("திறந்த வாய்ப்புகள் மதிப்பு" if ta else "Open pipeline you can see") + f": ₹{total:,.0f}")
    if re.search(r"meeting|call today|my day|schedule|மீட்டிங்|இன்று", q):
        ids = visible_owner_ids(db, user)
        stmt = select(Activity).where(Activity.tenant_id == user.tenant_id, Activity.kind == "meeting",
                                      Activity.status == "open", Activity.due_at >= now()).order_by(Activity.due_at).limit(5)
        if ids is not None:
            stmt = stmt.where(Activity.owner_id.in_(ids))
        meets = list(db.scalars(stmt))
        if meets:
            head = "வரவிருக்கும் மீட்டிங்குகள்" if ta else "Upcoming meetings"
            found.append(head + ":\n" + "\n".join(
                f"· {(a.due_at + timedelta(hours=5, minutes=30)).strftime('%a %d %b %I:%M %p')} — {a.subject} ({a.mode})" for a in meets))
    return found


def _open_case(db: Session, tenant: Tenant, user: User | None, question: str, visitor_email: str) -> tuple[Case, str, str]:
    kind = _route(question)
    dept, head = department_head(db, tenant.id, kind)
    if not head:
        head = db.scalars(select(User).where(User.tenant_id == tenant.id, User.role == "owner")).first()
    case = Case(tenant_id=tenant.id, subject=question[:120], body=question, source="quick_help" if user else "quick_help_public",
                from_user_id=user.id if user else None, from_email=(user.email if user else visitor_email),
                department_id=dept.id if dept else None, assigned_to=head.id if head else None)
    db.add(case)
    db.flush()
    if head:
        send_email(head.email, f"Question #{case.id} for you: {question[:60]}",
                   render_email("case", head.name.split()[0],
                                [f"Quick help couldn't answer this, so it came to you as {dept.name if dept else 'owner'}:", f"\"{question}\""],
                                details=[("Asked by", user.name if user else (visitor_email or "website visitor"))],
                                button=("Open case", f"{settings.BASE_URL}/cases/{case.id}")))
    return case, (dept.name if dept else "the owner"), (head.name if head else "")


def answer(db: Session, tenant: Tenant, user: User | None, question: str, page_path: str = "", visitor_email: str = "") -> dict:
    question = question.strip()[:800]
    ta = is_tamil(question)
    records = record_context(db, user, question, page_path, ta) if user else []
    docs = search(question, user, "ta" if ta else "en")
    sources = [f"{d['title']} › {d['heading']}" for d in docs]
    if records or docs:
        context = "\n\n".join(records + [d["text"] for d in docs])
        ai = llm.generate(
            f"Answer the user's question using ONLY the context. Reply in {'Tamil' if ta else 'English'}, plainly, in under 120 words. "
            "If the context does not answer it, say you don't have that information.",
            data=f"Question: {question}\n\nContext:\n{context[:5000]}")
        if not ai:
            pieces = records[:3]
            if docs:
                body = re.sub(r"^#+\s*", "", docs[0]["text"], flags=re.M).strip()
                pieces.append(body[:700])
            ai = "\n\n".join(pieces)
        return {"answer": ai, "sources": (["Your CRM records (only what your role can see)"] if records else []) + sources,
                "case_id": None, "lang": "ta" if ta else "en"}
    if user is None and not visitor_email:
        msg = ("இந்தத் தகவல் எங்கள் தளத்தில் இல்லை. உங்கள் மின்னஞ்சலைக் கொடுத்தால், எங்கள் குழு பதில் அனுப்பும்." if ta else
               "I couldn't find that on our site. Add your email below and our team will reply to you.")
        return {"answer": msg, "sources": [], "case_id": None, "need_email": True, "lang": "ta" if ta else "en"}
    if user is not None:
        from ..agents import helpdesk_agent
        from ..models import Ticket, TicketMessage
        t = Ticket(tenant_id=tenant.id, subject=question[:120], category="Other", raised_by=user.id)
        db.add(t)
        db.flush()
        db.add(TicketMessage(tenant_id=tenant.id, ticket_id=t.id, author_id=user.id, body=question))
        helpdesk_agent.route(db, t, question)
        dept = db.get(Department, t.department_id) if t.department_id else None
        who = f"{dept.name if dept else 'the right team'}{' (' + t.assignee.name + ')' if t.assignee else ''}"
        msg = (f"இது பற்றிய தகவல் CRM-ல் இல்லை. உங்கள் கேள்வியை {who}-க்கு அனுப்பியுள்ளேன் — கோரிக்கை #{t.id}." if ta else
               f"I couldn't find this in the CRM, so I've sent it to {who} as helpdesk request #{t.id}. You'll get an email when they reply.")
        return {"answer": msg, "sources": [], "case_id": t.id, "ticket_id": t.id, "lang": "ta" if ta else "en"}
    case, dept_name, head_name = _open_case(db, tenant, user, question, visitor_email)
    who = f"{dept_name}{' (' + head_name + ')' if head_name else ''}"
    msg = (f"இது பற்றிய தகவல் CRM-ல் இல்லை. உங்கள் கேள்வியை {who}-க்கு அனுப்பியுள்ளேன் — கேஸ் #{case.id}. அவர்கள் பதில் அளிப்பார்கள்." if ta else
           f"I couldn't find this in the CRM. I've sent your question to {who} as case #{case.id}. They'll get back to you.")
    return {"answer": msg, "sources": [], "case_id": case.id, "lang": "ta" if ta else "en"}
