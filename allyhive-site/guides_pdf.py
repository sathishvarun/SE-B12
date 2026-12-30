"""Free guides as branded PDFs (dist/guides/<slug>.pdf). Plain checklists, company colours, no personal names."""
from pathlib import Path
from fpdf import FPDF

GREEN, ORANGE, CREAM, INK = (31, 61, 43), (217, 115, 26), (244, 239, 230), (40, 44, 40)


class _PDF(FPDF):
    def __init__(self, legal, site):
        super().__init__(format="A4"); self.legal, self.site = legal, site
        self.set_auto_page_break(True, 22); self.set_margins(18, 18, 18)

    def footer(self):
        self.set_y(-14); self.set_font("Helvetica", "", 8.5); self.set_text_color(110, 116, 110)
        self.cell(0, 6, f"{self.legal}  |  {self.site}  |  info@allyhive.in", align="C")


def make(guide: dict, out: Path, logo: Path, legal: str, site: str = "www.allyhive.in") -> None:
    pdf = _PDF(legal, site); pdf.add_page()
    pdf.set_fill_color(*GREEN); pdf.rect(0, 0, 210, 52, "F")
    pdf.image(str(logo), 18, 12, 26, 26)
    pdf.set_xy(50, 15); pdf.set_text_color(*CREAM); pdf.set_font("Helvetica", "B", 11); pdf.cell(0, 6, "ALLYHIVE  |  FREE GUIDE")
    pdf.set_xy(50, 23); pdf.set_font("Helvetica", "B", 19); pdf.multi_cell(142, 8.5, guide["title"])
    pdf.set_y(60); pdf.set_text_color(*INK); pdf.set_font("Helvetica", "", 11.5); pdf.multi_cell(0, 6.2, guide["desc"])
    pdf.ln(2)
    for head, items in guide["sections"]:
        if pdf.get_y() > 245: pdf.add_page()
        pdf.ln(4); pdf.set_text_color(*ORANGE); pdf.set_font("Helvetica", "B", 13.5); pdf.cell(0, 8, head, new_x="LMARGIN", new_y="NEXT")
        pdf.set_draw_color(*ORANGE); pdf.set_line_width(0.5); pdf.line(18, pdf.get_y(), 60, pdf.get_y()); pdf.ln(3)
        pdf.set_text_color(*INK); pdf.set_font("Helvetica", "", 11.2)
        for it in items:
            y = pdf.get_y(); pdf.set_draw_color(*GREEN); pdf.set_line_width(0.4); pdf.rect(19, y + 1.3, 4, 4)
            pdf.set_x(27); pdf.multi_cell(165, 6.2, it); pdf.ln(1.2)
    pdf.ln(6)
    if pdf.get_y() > 240: pdf.add_page()
    y = pdf.get_y(); pdf.set_fill_color(*CREAM); pdf.rect(18, y, 174, 30, "F")
    pdf.set_xy(24, y + 5); pdf.set_text_color(*GREEN); pdf.set_font("Helvetica", "B", 12.5); pdf.cell(0, 7, "Want us to check your answers with you?")
    pdf.set_xy(24, y + 13); pdf.set_font("Helvetica", "", 10.8); pdf.set_text_color(*INK)
    pdf.multi_cell(162, 5.6, "Book a free 30-minute demo. We will show you an AI agent doing one of your tasks. WhatsApp +91 76039 60020 or visit www.allyhive.in.")
    out.parent.mkdir(parents=True, exist_ok=True); pdf.output(str(out))
