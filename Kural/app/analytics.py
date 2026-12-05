"""All numbers come from pandas, never from the model."""
from __future__ import annotations

import io
from datetime import date, datetime, timedelta

import pandas as pd

from .chains import DEPT_LABEL, SLA_DAYS

REQUIRED = ["petition_id", "date", "channel", "ward", "petition_text"]
OPTIONAL = ["petitioner", "contact"]
CHANNELS = {"whatsapp", "email", "counter", "phone", "twitter", "x", "app", "letter"}


def read_csv(raw: bytes) -> tuple[pd.DataFrame, int, list[str]]:
    """Validate an uploaded CSV. Returns clean frame, number of dropped rows, problems."""
    try:
        df = pd.read_csv(io.BytesIO(raw), dtype=str, encoding="utf-8-sig", keep_default_na=False)
    except Exception as e:  # noqa: BLE001
        return pd.DataFrame(), 0, [f"Could not read the file as CSV ({type(e).__name__})."]
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
    if "review_text" in df.columns and "petition_text" not in df.columns:
        df = df.rename(columns={"review_text": "petition_text"})
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        return pd.DataFrame(), 0, ["Missing column(s): " + ", ".join(missing)]
    for c in OPTIONAL:
        if c not in df.columns:
            df[c] = ""
    df = df[REQUIRED + OPTIONAL].copy()
    for c in df.columns:
        df[c] = df[c].astype(str).str.strip()
    before = len(df)
    df["date"] = pd.to_datetime(df["date"], errors="coerce", dayfirst=False)
    df = df[(df["petition_text"].str.len() >= 5) & df["date"].notna() & (df["petition_id"] != "")]
    df = df.drop_duplicates(subset="petition_id", keep="first")
    df["date"] = df["date"].dt.strftime("%Y-%m-%d")
    df["channel"] = df["channel"].str.lower().where(df["channel"].str.lower().isin(CHANNELS), "other")
    df["ward"] = df["ward"].replace("", "Unknown ward")
    df["petition_text"] = df["petition_text"].str.slice(0, 2000)
    return df.reset_index(drop=True), before - len(df), []


def sla_due(d: str, urgency: str) -> str:
    base = datetime.strptime(d, "%Y-%m-%d").date()
    return (base + timedelta(days=SLA_DAYS.get(urgency, 7))).isoformat()


def frame(rows) -> pd.DataFrame:
    return pd.DataFrame([dict(r) for r in rows])


def dashboard(df: pd.DataFrame, today: date | None = None) -> dict:
    today = today or date.today()
    if df.empty:
        return {"total": 0}
    tagged = df[df["status"] != "needs_review"]
    total = len(df)
    by_dept = tagged["department"].value_counts()
    by_urg = tagged["urgency"].value_counts()
    by_lang = tagged["language"].value_counts()
    by_tone = tagged["tone"].value_counts()
    open_ = df[~df["status"].isin(["resolved"])]
    overdue = open_[(open_["sla_due"].notna()) & (open_["sla_due"] < today.isoformat())]
    grid = (tagged.groupby(["ward", "department"]).size().reset_index(name="count"))
    hotspots = grid[grid["count"] >= 3].sort_values("count", ascending=False)
    wards = tagged["ward"].value_counts()
    tamil = int(by_lang.get("Tamil", 0) + by_lang.get("Tanglish", 0))
    upset = int(by_tone.get("angry", 0) + by_tone.get("frustrated", 0))
    pct = lambda n: round(100 * n / max(len(tagged), 1))  # noqa: E731
    return {
        "total": total,
        "tagged": len(tagged),
        "needs_review": int((df["status"] == "needs_review").sum()),
        "critical": int(by_urg.get("critical", 0)), "high": int(by_urg.get("high", 0)),
        "medium": int(by_urg.get("medium", 0)), "low": int(by_urg.get("low", 0)),
        "resolved": int((df["status"] == "resolved").sum()),
        "open": len(open_), "overdue": len(overdue),
        "date_from": df["date"].min(), "date_to": df["date"].max(),
        "departments": [{"key": k, "label": DEPT_LABEL.get(k, k), "count": int(v)} for k, v in by_dept.items()],
        "languages": {k: int(v) for k, v in by_lang.items()},
        "tones": {k: int(v) for k, v in by_tone.items()},
        "channels": {k: int(v) for k, v in df["channel"].value_counts().items()},
        "tamil_share": pct(tamil), "repeat_share": pct(upset),
        "wards": [{"ward": k, "count": int(v)} for k, v in wards.items()],
        "zones": {k: int(v) for k, v in df["zone"].value_counts().items()} if "zone" in df else {},
        "escalated": int((open_["level"] > 1).sum()) if "level" in df else 0,
        "grid": [{"ward": r.ward, "department": r.department, "count": int(r.count)} for r in grid.itertuples()],
        "hotspots": [{"ward": r.ward, "department": r.department, "label": DEPT_LABEL.get(r.department, ""),
                      "count": int(r.count)} for r in hotspots.itertuples()],
    }


def brief_stats(d: dict) -> dict:
    return {"total": d["total"], "critical": d["critical"], "high": d["high"], "overdue": d["overdue"],
            "date_from": d["date_from"], "date_to": d["date_to"],
            "top_departments": d["departments"][:4], "hotspots": d["hotspots"][:5],
            "tamil_share": d["tamil_share"], "repeat_share": d["repeat_share"],
            "needs_review": d["needs_review"]}


EXPORT_COLS = ["ext_id", "date", "source", "channel", "zone", "ward", "petitioner", "contact", "text_redacted",
               "department", "urgency", "tone", "language", "location_hint", "summary", "reply_en", "reply_local",
               "sla_due", "level", "status", "assigned_to", "resolution_note", "resolved_at", "rating"]


def to_csv(df: pd.DataFrame) -> bytes:
    out = df.reindex(columns=EXPORT_COLS).rename(columns={"ext_id": "petition_id", "text_redacted": "petition_text"})
    # utf-8-sig so Excel shows Tamil letters correctly
    return out.to_csv(index=False).encode("utf-8-sig")
