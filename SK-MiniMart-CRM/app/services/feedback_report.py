"""Tester feedback → Excel report (Summary with live formulas, All feedback, Suggestions).

Built on demand (Tester feedback › Download Excel) and every night at 9 PM India time, saved in data/reports/
for 60 days, and emailed to the owner when mail is set up.
"""
from __future__ import annotations

import io
import re
from datetime import datetime, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy import select

from ..config import DATA_DIR, settings
from ..models import Feedback
from .calendar import IST

REPORT_DIR = DATA_DIR / "reports"
NAME_RE = re.compile(r"^feedback-report-\d{4}-\d{2}-\d{2}\.xlsx$")
REPORT_HOUR = 21  # 9 PM India time
KEEP_DAYS = 60

TEAL, TURMERIC, BRICK, STONE = "0B3C49", "E9A23B", "B84A2B", "EEF0EC"
F = "Arial"
HEAD = Font(name=F, bold=True, color="FFFFFF", size=10)
HEAD_FILL = PatternFill("solid", fgColor=TEAL)
BODY = Font(name=F, size=10)
BOLD = Font(name=F, size=10, bold=True)
TITLE = Font(name=F, size=16, bold=True, color=TEAL)
SUB = Font(name=F, size=10, italic=True, color="56625F")
KPI = Font(name=F, size=14, bold=True, color=TEAL)
THIN = Border(bottom=Side(style="thin", color="D5DBD8"))
WRAP = Alignment(wrap_text=True, vertical="top")

COLUMNS = [  # header, attribute, width
    ("ID", "id", 6), ("Date (IST)", "created_at", 17), ("Name", "name", 18), ("Contact", "contact", 22),
    ("Tested as", "tested_as", 22), ("Signed in as", "login_as", 26), ("Overall (1-5)", "overall", 10),
    ("Ease (1-5)", "ease", 9), ("Looks (1-5)", "looks", 9), ("Voice", "voice", 11), ("Would use", "would_use", 10),
    ("Device", "device", 9), ("Liked", "liked", 40), ("Problems", "problems", 40), ("Wanted", "wanted", 40), ("Status", "status", 9),
]
MAX_ROW = 5000  # formulas cover this many feedback rows


def _ist(dt: datetime) -> datetime:
    return (dt + IST).replace(microsecond=0)


def _header(ws, row, labels, widths=None):
    for i, label in enumerate(labels, 1):
        c = ws.cell(row=row, column=i, value=label)
        c.font, c.fill, c.alignment = HEAD, HEAD_FILL, Alignment(vertical="center", wrap_text=True)
        if widths:
            ws.column_dimensions[get_column_letter(i)].width = widths[i - 1]
    ws.row_dimensions[row].height = 28


def build_workbook(rows: list[Feedback], generated: datetime | None = None, tested_roles: list[str] | None = None) -> bytes:
    generated = generated or _ist(datetime.utcnow())
    wb = Workbook()

    # ---------------------------------------------------------------- All feedback
    fb = wb.active
    fb.title = "All feedback"
    _header(fb, 1, [h for h, _, _ in COLUMNS], [w for _, _, w in COLUMNS])
    for r, item in enumerate(rows, 2):
        for c, (_, attr, _) in enumerate(COLUMNS, 1):
            v = getattr(item, attr)
            if attr == "created_at":
                v = _ist(v)
            elif attr in ("overall", "ease", "looks"):
                v = v or None
            cell = fb.cell(row=r, column=c, value=v)
            cell.font, cell.alignment, cell.border = BODY, WRAP, THIN
            if attr == "created_at":
                cell.number_format = "dd-mmm-yyyy hh:mm"
    fb.freeze_panes = "C2"
    fb.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNS))}{max(2, len(rows) + 1)}"

    # ---------------------------------------------------------------- Suggestions
    sg = wb.create_sheet("Suggestions")
    _header(sg, 1, ["Date (IST)", "Name", "Tested as", "Overall", "Problems / confusing", "Wanted / missing", "Status"],
            [17, 18, 22, 9, 55, 55, 9])
    r = 2
    for item in rows:
        if not (item.problems.strip() or item.wanted.strip()):
            continue
        vals = [_ist(item.created_at), item.name, item.tested_as, item.overall or None, item.problems, item.wanted, item.status]
        for c, v in enumerate(vals, 1):
            cell = sg.cell(row=r, column=c, value=v)
            cell.font, cell.alignment, cell.border = BODY, WRAP, THIN
        sg.cell(row=r, column=1).number_format = "dd-mmm-yyyy hh:mm"
        r += 1
    if r == 2:
        sg.cell(row=2, column=1, value="No suggestions yet.").font = SUB
    sg.freeze_panes = "A2"

    # ---------------------------------------------------------------- Summary (live formulas over 'All feedback')
    sm = wb.create_sheet("Summary", 0)
    sm.column_dimensions["A"].width = 34
    for col in "BCDE":
        sm.column_dimensions[col].width = 16
    sm["A1"] = "SK Mini Mart CRM — tester feedback report"
    sm["A1"].font = TITLE
    sm["A2"] = f"Generated {generated:%d %b %Y, %I:%M %p} IST · numbers below are formulas over the 'All feedback' sheet"
    sm["A2"].font = SUB
    rng = lambda col: f"'All feedback'!${col}$2:${col}${MAX_ROW}"  # noqa: E731
    kpis = [
        ("Responses", f"=COUNTA({rng('A')})", "0"),
        ("Average overall (out of 5)", f'=IFERROR(AVERAGEIF({rng("G")},">0"),0)', "0.0"),
        ("Average ease of use (out of 5)", f'=IFERROR(AVERAGEIF({rng("H")},">0"),0)', "0.0"),
        ("Average look & colours (out of 5)", f'=IFERROR(AVERAGEIF({rng("I")},">0"),0)', "0.0"),
        ("Would use it: yes", f'=COUNTIF({rng("K")},"yes")', "0"),
        ("Would use it: maybe", f'=COUNTIF({rng("K")},"maybe")', "0"),
        ("Would use it: no", f'=COUNTIF({rng("K")},"no")', "0"),
        ("Voice assistant worked well", f'=COUNTIF({rng("J")},"worked")', "0"),
        ("Voice assistant had problems", f'=COUNTIF({rng("J")},"problems")', "0"),
        ("Not read yet", f'=COUNTIF({rng("P")},"new")', "0"),
    ]
    _header(sm, 4, ["Measure", "Value"])
    for i, (label, formula, fmt) in enumerate(kpis, 5):
        sm.cell(row=i, column=1, value=label).font = BODY
        c = sm.cell(row=i, column=2, value=formula)
        c.font, c.number_format = KPI if i <= 6 else BOLD, fmt
    row = 5 + len(kpis) + 1

    _header(sm, row, ["By login tested", "Responses", "Avg overall"])
    roles = tested_roles or sorted({x.tested_as for x in rows if x.tested_as})
    start = row + 1
    for j, role in enumerate(roles):
        rr = start + j
        sm.cell(row=rr, column=1, value=role).font = BODY
        sm.cell(row=rr, column=2, value=f"=COUNTIF({rng('E')},A{rr})").font = BODY
        c = sm.cell(row=rr, column=3, value=f'=IFERROR(AVERAGEIFS({rng("G")},{rng("E")},A{rr},{rng("G")},">0"),0)')
        c.font, c.number_format = BODY, "0.0"
    row = start + max(1, len(roles)) + 1

    _header(sm, row, ["By device", "Responses"])
    for j, dev in enumerate(["Phone", "Laptop", "Tablet"], row + 1):
        sm.cell(row=j, column=1, value=dev).font = BODY
        sm.cell(row=j, column=2, value=f"=COUNTIF({rng('L')},A{j})").font = BODY
    row += 5

    _header(sm, row, ["Last 14 days (date)", "Responses"])
    today = generated.date()
    for j in range(14):
        rr = row + 1 + j
        d = today - timedelta(days=13 - j)
        c = sm.cell(row=rr, column=1, value=datetime(d.year, d.month, d.day))
        c.font, c.number_format, c.alignment = BODY, "ddd dd-mmm-yyyy", Alignment(horizontal="left")
        sm.cell(row=rr, column=2, value=f'=COUNTIFS({rng("B")},">="&A{rr},{rng("B")},"<"&(A{rr}+1))').font = BODY
    sm.freeze_panes = "A4"

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def all_rows(db) -> list[Feedback]:
    return list(db.scalars(select(Feedback).order_by(Feedback.created_at.desc())))


def saved_reports() -> list[Path]:
    if not REPORT_DIR.exists():
        return []
    return sorted((p for p in REPORT_DIR.iterdir() if NAME_RE.match(p.name)), reverse=True)


def nightly(db, force_now: datetime | None = None) -> Path | None:
    """Called every minute by the background loop. From 9 PM IST builds today's report once, keeps 60 days, emails the owner."""
    now_ist = force_now or _ist(datetime.utcnow())
    if now_ist.hour < REPORT_HOUR:
        return None
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORT_DIR / f"feedback-report-{now_ist:%Y-%m-%d}.xlsx"
    if path.exists():
        return None
    from ..routes.demo import TESTED
    rows = all_rows(db)
    data = build_workbook(rows, now_ist, TESTED)
    path.write_bytes(data)
    for old in saved_reports():
        try:
            day = datetime.strptime(old.name[16:26], "%Y-%m-%d")
        except ValueError:
            continue
        if (now_ist - day).days > KEEP_DAYS:
            old.unlink(missing_ok=True)
    from .mailer import render_email, send_email
    today = [x for x in rows if _ist(x.created_at).date() == now_ist.date()]
    send_email(settings.OWNER_EMAIL, f"CRM feedback report — {now_ist:%d %b %Y} ({len(today)} new today, {len(rows)} total)",
               render_email("alert", "Sathish", [f"Your 9 PM feedback report is attached: {len(today)} new response(s) today, {len(rows)} in total.",
                                                 "Open the Summary sheet for averages, the Suggestions sheet for what testers want changed."],
                            button=("Open Tester feedback", f"{settings.BASE_URL}/platform/feedback")),
               attachments=[(path.name, data, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")])
    return path
