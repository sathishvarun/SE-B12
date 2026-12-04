"""PDF exports: the full report (A4, print-friendly) and the 6-slide pitch deck
(landscape, Kalam ink and saffron)."""
from __future__ import annotations

import io
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas  # noqa: F401  (used by _page)
from reportlab.platypus import (
    Paragraph, SimpleDocTemplate, Table, TableStyle,
)

INK = colors.HexColor("#2B0A17")
MAROON = colors.HexColor("#6D1131")
SAFFRON = colors.HexColor("#F2B705")
RING = colors.HexColor("#85203F")
IVORY = colors.HexColor("#FFF8EC")
LILAC = colors.HexColor("#F0D9CC")
PAPER = colors.HexColor("#FFFDF8")
RULE = colors.HexColor("#EADBC2")
BROWN = colors.HexColor("#6D1131")


def _t(text: Any) -> str:
    """Safe text for reportlab paragraphs (they understand a little markup)."""
    s = str(text if text is not None else "")
    s = s.replace("₹", "Rs ").replace("’", "'").replace("“", '"').replace("”", '"')
    s = s.encode("latin-1", "replace").decode("latin-1")
    return escape(s)


def _styles():
    return {
        "h1": ParagraphStyle("h1", fontName="Times-Bold", fontSize=22, leading=27, textColor=INK, spaceAfter=4),
        "h2": ParagraphStyle("h2", fontName="Times-Bold", fontSize=15, leading=19, textColor=BROWN,
                             spaceBefore=12, spaceAfter=6),
        "h3": ParagraphStyle("h3", fontName="Helvetica-Bold", fontSize=10.5, leading=14, textColor=INK, spaceBefore=6),
        "body": ParagraphStyle("body", fontName="Helvetica", fontSize=10, leading=14.5, textColor=INK, alignment=TA_LEFT),
        "small": ParagraphStyle("small", fontName="Helvetica", fontSize=8.5, leading=11.5, textColor=colors.HexColor("#5E3B47")),
        "cell": ParagraphStyle("cell", fontName="Helvetica", fontSize=8.5, leading=11, textColor=INK),
        "cellb": ParagraphStyle("cellb", fontName="Helvetica-Bold", fontSize=8.5, leading=11, textColor=INK),
        "verdict": ParagraphStyle("verdict", fontName="Times-Bold", fontSize=13, leading=17, textColor=INK),
    }


def _page(c: canvas.Canvas, doc) -> None:
    c.saveState()
    c.setFillColor(PAPER)
    c.rect(0, 0, A4[0], A4[1], fill=1, stroke=0)
    c.setFillColor(SAFFRON)
    c.rect(0, A4[1] - 6, A4[0], 6, fill=1, stroke=0)
    c.setFont("Times-Bold", 11)
    c.setFillColor(BROWN)
    c.drawString(18 * mm, 12 * mm, "Kalam")
    c.setFont("Helvetica", 8)
    c.setFillColor(colors.HexColor("#8C6B75"))
    c.drawRightString(A4[0] - 18 * mm, 12 * mm, f"Page {doc.page}")
    c.restoreState()


def report_pdf(report: dict[str, Any], meta: str = "") -> bytes:
    st = _styles()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=18 * mm, bottomMargin=20 * mm, title=_t(report["title"]), author="Kalam")
    story: list[Any] = [Paragraph(_t(report["title"]), st["h1"])]
    line = f"Business idea: {report['idea']}  |  City: {report['city']}"
    if report.get("target_customer"):
        line += f"  |  Target customer: {report['target_customer']}"
    story.append(Paragraph(_t(line), st["small"]))
    if meta:
        story.append(Paragraph(_t(meta), st["small"]))

    story.append(Paragraph("1. Key Competitors", st["h2"]))
    rows = [[Paragraph(h, st["cellb"]) for h in ("Competitor", "Price", "Channel", "Strength", "Weakness", "Src")]]
    for c in report["competitors"]:
        rows.append([Paragraph(_t(c["name"]), st["cellb"]), Paragraph(_t(c["price"]), st["cell"]),
                     Paragraph(_t(c["channel"]), st["cell"]), Paragraph(_t(c["strength"]), st["cell"]),
                     Paragraph(_t(c["weakness"]), st["cell"]),
                     Paragraph(" ".join(f"[{i}]" for i in c.get("source_ids", [])), st["cell"])])
    tbl = Table(rows, colWidths=[30 * mm, 24 * mm, 26 * mm, 33 * mm, 33 * mm, 14 * mm], repeatRows=1)
    tbl.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F6E9D4")),
                             ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                             ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    story.append(tbl)

    story.append(Paragraph("2. What Customers Complain About", st["h2"]))
    for c in report["complaints"]:
        who = ", ".join(c.get("competitors", []))
        refs = " ".join(f"[{i}]" for i in c.get("source_ids", []))
        story.append(Paragraph(f"- {_t(c['text'])}" + (f" <font color='#8C6B75'>({_t(who)})</font>" if who else "")
                               + f" {refs}", st["body"]))
    if report.get("praises"):
        story.append(Paragraph("<b>What customers like:</b> " + _t("; ".join(report["praises"])), st["body"]))
    story.append(Paragraph("3. Market Gap", st["h2"]))
    story.append(Paragraph(_t(report["market_gap"]), st["body"]))
    story.append(Paragraph("4. Recommended Positioning", st["h2"]))
    pt = Table([[Paragraph(f"<b>\"{_t(report['positioning'])}\"</b>", st["verdict"])]], colWidths=[None])
    pt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FDF0C8")),
                            ("BOX", (0, 0), (-1, -1), 0.8, SAFFRON), ("LEFTPADDING", (0, 0), (-1, -1), 10),
                            ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    story.append(pt)
    story.append(Paragraph("5. 30-Day Launch Plan", st["h2"]))
    for w in report["launch_plan"]:
        story.append(Paragraph(f"<b>Week {w['week']}: {_t(w['focus'])}.</b> " + _t("; ".join(w["actions"])), st["body"]))
    story.append(Paragraph("6. Sources", st["h2"]))
    for s in report["sources"]:
        story.append(Paragraph(f"[{s['id']}] {_t(s['title'])}: <font color='#6D1131'>{_t(s['url'])}</font>", st["small"]))
    doc.build(story, onFirstPage=_page, onLaterPages=_page)
    return buf.getvalue()
