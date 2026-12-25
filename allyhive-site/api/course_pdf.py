"""The signed course terms as a PDF: the full text, then name, signature and date. Used for the email copy, the admin download and the draft."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from fpdf import FPDF

A = Path(__file__).resolve().parent / "assets"
GREEN, INK, MUTED, RED, LINE = (31, 61, 43), (28, 35, 31), (84, 94, 88), (145, 32, 24), (216, 206, 188)


class Doc(FPDF):
    foot = ""

    def footer(self):
        self.set_y(-13)
        self.set_font("On", "", 8)
        self.set_text_color(*MUTED)
        self.cell(0, 5, f"{self.foot} \u00b7 Page {self.page_no()} of {{nb}}", align="C")


def build(terms: dict, r: dict | None = None, ref: str = "") -> bytes:
    """r = one row of course_terms. Without r: the same document with empty lines, marked as a draft."""
    p = Doc(format="A4")
    p.set_margins(18, 15, 18)
    p.c_margin = 0
    p.set_auto_page_break(True, 18)
    for fam, st, f in (("On", "", "onest-400"), ("On", "B", "onest-700"), ("Se", "", "serif-600"), ("Ta", "", "tamil-400")):
        p.add_font(fam, st, str(A / f"{f}.ttf"))
    p.set_fallback_fonts(["Ta"], exact_match=False)          # names written in Tamil
    p.set_text_shaping(True)
    p.set_title("AllyHive AI Course: terms and conditions")
    p.set_author("AllyHive")
    p.foot = f"AllyHive AI Course terms \u00b7 {ref}" if r else "AllyHive AI Course terms \u00b7 Draft"
    p.add_page()
    w = p.epw

    def text(s, size=10.5, st="", col=INK, h=5.1, gap=1.8, fam="On", indent=0.0):
        p.set_font(fam, st, size)
        p.set_text_color(*col)
        p.set_x(p.l_margin + indent)
        p.multi_cell(w - 2 * indent, h, s, align="L", new_x="LMARGIN", new_y="NEXT")
        p.ln(gap)

    def lines(s, size, width, st=""):
        p.set_font("On", st, size)
        return len(p.multi_cell(width, 5, s, align="L", dry_run=True, output="LINES"))

    p.image(str(A / "logo.png"), x=18, y=14, w=11)
    p.set_xy(31, 16.5)
    p.set_font("On", "B", 15)
    for t, c in (("A", (217, 115, 26)), ("llyH", GREEN), ("i", (217, 115, 26)), ("ve\u2122", GREEN)):
        p.set_text_color(*c)
        p.cell(p.get_string_width(t), 6, t)
    p.set_xy(18, 29)
    text("AllyHive AI Course: terms and conditions", 21, fam="Se", h=9, gap=1)
    text(f"Version {terms['version']}, {terms['updated']}." + (f" Reference {ref}." if r else " Draft for approval."), 9.5, col=MUTED, gap=2.5)

    def box(rows, fill, edge):
        """rows: (text, bold, colour). Draws a rounded box behind them."""
        hh = sum(lines(t, 10, w - 12, st) * 5 + 1.4 for t, st, _ in rows) + 6.6
        if p.will_page_break(hh):
            p.add_page()
        y = p.get_y()
        p.set_fill_color(*fill)
        p.set_draw_color(*edge)
        p.set_line_width(.4)
        p.rect(18, y, w, hh, style="DF", round_corners=True, corner_radius=3)
        p.set_y(y + 4)
        for t, st, col in rows:
            text(t, 10, st, col, h=5, gap=1.4, indent=6)
        p.set_y(y + hh + 4)

    box([(f"\u2022  {h}. {t}", "", INK) for h, t in terms["key"]], (244, 239, 230), (244, 239, 230))
    if terms.get("warning"):
        h, ps = terms["warning"]
        box([(h, "B", RED)] + [(t, "B" if i else "", INK) for i, t in enumerate(ps)], (253, 236, 234), (180, 35, 24))
    for i, (h, ps) in enumerate(terms["sections"], 1):
        if p.will_page_break(9 + lines(ps[0], 10.5, w) * 5.1):
            p.add_page()
        text(f"{i}. {h}", 12.5, col=GREEN, fam="Se", h=6, gap=.8)
        for t in ps:
            text(t)
        p.ln(1.2)

    # ---- acceptance: name, signature, date, always together on one page
    if p.will_page_break(112):
        p.add_page()
    p.ln(2)
    y0 = p.get_y()
    p.set_draw_color(*GREEN)
    p.set_line_width(.6)
    p.rect(18, y0, w, 106, style="D", round_corners=True, corner_radius=3)
    p.set_y(y0 + 5)
    text("Accepted and signed by the student", 14, col=GREEN, fam="Se", h=7, gap=1.5, indent=6)
    for t in ("I have read the course terms and I agree to them.", "I agree that AllyHive may use my details for the course, as written in \u201cYour personal details\u201d.", "I am 18 or older."):
        y = p.get_y()
        p.set_draw_color(*GREEN)
        p.set_line_width(.35)
        p.rect(24, y + .7, 3.6, 3.6)
        if r:
            p.set_line_width(.7)
            p.polyline([(24.7, y + 2.5), (25.6, y + 3.5), (27.1, y + 1.4)])
        p.set_xy(30, y)
        p.set_font("On", "", 10)
        p.set_text_color(*INK)
        p.cell(0, 5, t, new_x="LMARGIN", new_y="NEXT")
        p.ln(1)
    p.ln(2)
    when = datetime.fromisoformat(r["signed_at"]) if r else None

    def field(x, y, width, label, val):
        p.set_xy(x, y)
        p.set_font("On", "", 8.5)
        p.set_text_color(*MUTED)
        p.cell(width, 4, label)
        size = 11.0
        p.set_font("On", "B", size)
        while p.get_string_width(val) > width - 1 and size > 6:
            size -= .5
            p.set_font("On", "B", size)
        p.set_text_color(*INK)
        p.set_xy(x, y + 4.5)
        p.cell(width, 6, val)
        p.set_draw_color(*LINE)
        p.set_line_width(.3)
        p.line(x, y + 11, x + width, y + 11)

    y = p.get_y()
    g = lambda k: (r[k] or "") if r else ""  # noqa: E731
    field(24, y, 77, "Full name", g("name"))
    field(109, y, 77, "Batch name", g("batch"))
    field(24, y + 15, 77, "Email address", g("email"))
    field(109, y + 15, 77, "Mobile number", g("phone"))
    p.set_xy(24, y + 30)
    p.set_font("On", "", 8.5)
    p.set_text_color(*MUTED)
    p.cell(77, 4, "Signature")
    if r and r["signature"]:
        k = 26 / 200                                        # the signature box is 600 x 200
        p.set_draw_color(*GREEN)
        p.set_line_width(.55)
        for s in json.loads(r["signature"]):
            pts = [(24 + s[i] * k, y + 34 + s[i + 1] * k) for i in range(0, len(s) - 1, 2)]
            p.polyline(pts if len(pts) > 1 else [pts[0], (pts[0][0] + .3, pts[0][1])])
    elif r:
        p.set_xy(24, y + 46)
        p.set_font("Se", "", 15)
        p.set_text_color(*GREEN)
        p.cell(77, 8, r["name"])
    p.set_draw_color(*LINE)
    p.set_line_width(.3)
    p.line(24, y + 61, 101, y + 61)
    field(109, y + 30, 77, "Date", when.strftime("%d %B %Y") if r else "")
    field(109, y + 45, 77, "Time", when.strftime("%I:%M %p") + " (India time)" if r else "")
    if r:
        p.set_xy(18, y0 + 109)
        p.set_font("On", "", 7.5)
        p.set_text_color(*MUTED)
        note = "Signed online on www.allyhive.in" + (" by typing the name" if not r["signature"] else "") + f". Text check code (SHA-256): {r['digest']}"
        p.multi_cell(w, 3.6, note, align="L")
    return bytes(p.output())
