"""Payroll and leave maths. Indian statutory rules as of 2026 (check with your CA before going live):
- PF: employee 12% of basic, on basic up to ₹15,000 (so at most ₹1,800); employer the same.
- ESI: only when monthly gross is ₹21,000 or less: employee 0.75%, employer 3.25%.
- Professional tax and TDS: entered per person (they depend on the state's slabs and each person's tax choices).
"""
import calendar
import math
from datetime import date, datetime, timedelta

PF_WAGE_CAP = 15000
ESI_LIMIT = 21000
DEFAULT_LEAVE_POLICY = {"Casual leave": 12, "Sick leave": 12, "Earned leave": 15, "Loss of pay": 0}


def working_days(start: date, end: date) -> float:
    """Days between start and end inclusive, not counting Sundays."""
    if end < start:
        return 0
    n, d = 0, start
    while d <= end:
        if d.weekday() != 6:
            n += 1
        d += timedelta(days=1)
    return float(n)


def month_bounds(month: str) -> tuple[date, date, int]:
    y, m = (int(x) for x in month.split("-"))
    last = calendar.monthrange(y, m)[1]
    return date(y, m, 1), date(y, m, last), last


def overlap_days(start: date, end: date, month: str) -> float:
    m_start, m_end, _ = month_bounds(month)
    return working_days(max(start, m_start), min(end, m_end))


def payslip(struct, days_in_month: int, lop_days: float) -> dict:
    factor = max(0.0, (days_in_month - lop_days) / days_in_month) if days_in_month else 1
    earnings = {"Basic": struct.basic, "HRA": struct.hra, "Special allowance": struct.special, "Other allowance": struct.other}
    earnings = {k: round(v * factor, 2) for k, v in earnings.items() if v}
    gross = round(sum(earnings.values()), 2)
    deductions, employer = {}, {}
    if struct.pf:
        base = min(earnings.get("Basic", 0), PF_WAGE_CAP)
        deductions["PF (employee 12%)"] = round(base * 0.12)
        employer["PF (employer 12%)"] = round(base * 0.12)
    if struct.esi and 0 < gross <= ESI_LIMIT:
        deductions["ESI (0.75%)"] = math.ceil(gross * 0.0075)
        employer["ESI (employer 3.25%)"] = math.ceil(gross * 0.0325)
    if struct.professional_tax:
        deductions["Professional tax"] = round(struct.professional_tax)
    if struct.monthly_tds:
        deductions["Income tax (TDS)"] = round(struct.monthly_tds)
    total_ded = round(sum(deductions.values()), 2)
    return {"earnings": earnings, "deductions": deductions, "employer": employer, "gross": gross,
            "total_deductions": total_ded, "net": round(gross - total_ded, 2)}


def financial_year(d: datetime) -> str:
    y = d.year if d.month >= 4 else d.year - 1
    return f"{y}-{str(y + 1)[-2:]}"


GST_RATES = [0, 0.25, 3, 5, 18, 40]  # GST 2.0 slabs from 22 Sep 2025 (+ special rates for precious metals/stones)


def invoice_totals(items: list[dict], same_state: bool) -> dict:
    taxable = tax = 0.0
    for it in items:
        line = round(float(it["qty"]) * float(it["rate"]), 2)
        it["amount"] = line
        it["tax"] = round(line * float(it["gst"]) / 100, 2)
        taxable += line
        tax += it["tax"]
    taxable, tax = round(taxable, 2), round(tax, 2)
    if same_state:
        half = round(tax / 2, 2)
        return {"taxable": taxable, "cgst": half, "sgst": round(tax - half, 2), "igst": 0.0, "total": round(taxable + tax, 2)}
    return {"taxable": taxable, "cgst": 0.0, "sgst": 0.0, "igst": tax, "total": round(taxable + tax, 2)}
