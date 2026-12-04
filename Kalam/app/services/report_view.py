"""Turns a stored report into what the pages need (source confidence) and into Markdown."""
from __future__ import annotations

import re
from typing import Any


def good_url(url: str) -> bool:
    return bool(re.match(r"^https?://[^\s/]+\.[^\s]+", url or ""))


def confidence(source_ids: list[int], sources: dict[int, dict[str, Any]]) -> str:
    """high: 2+ working sources, medium: 1, low: none."""
    n = len({i for i in source_ids or [] if i in sources and good_url(sources[i].get("url", ""))})
    return "high" if n >= 2 else "medium" if n == 1 else "low"


def enrich(report: dict[str, Any]) -> dict[str, Any]:
    r = dict(report)
    src = {s["id"]: s for s in r.get("sources", [])}
    r["competitors"] = [{**c, "confidence": confidence(c.get("source_ids", []), src)} for c in r.get("competitors", [])]
    r["complaints"] = [{**c, "confidence": confidence(c.get("source_ids", []), src)} for c in r.get("complaints", [])]
    vals = [c["price_value"] for c in r["competitors"] if c.get("price_value")]
    r["price_low"], r["price_high"] = (min(vals), max(vals)) if vals else (None, None)
    r["source_map"] = src
    return r


def to_markdown(report: dict[str, Any], run: Any = None) -> str:
    out = [f"# {report['title']}", ""]
    out += [f"Business idea: {report['idea']}  ", f"City: {report['city']}  "]
    if report.get("target_customer"):
        out.append(f"Target customer: {report['target_customer']}  ")
    out += ["", "## 1. Key Competitors", "",
            "| Competitor | Price | Channel | Strength | Weakness | Sources |", "|---|---|---|---|---|---|"]
    for c in report["competitors"]:
        refs = " ".join(f"[{i}]" for i in c.get("source_ids", []))
        out.append(f"| {c['name']} | {c['price']} | {c['channel']} | {c['strength']} | {c['weakness']} | {refs} |")
    out += ["", "## 2. What Customers Complain About", ""]
    for c in report["complaints"]:
        who = ", ".join(c.get("competitors", []))
        refs = " ".join(f"[{i}]" for i in c.get("source_ids", []))
        out.append(f"- {c['text']}" + (f" ({who})" if who else "") + f" {refs}")
    if report.get("praises"):
        out += ["", "What customers like: " + "; ".join(report["praises"])]
    out += ["", "## 3. Market Gap", "", report["market_gap"], "",
            "## 4. Recommended Positioning", "", f"\"{report['positioning']}\"", "",
            "## 5. 30-Day Launch Plan", ""]
    for w in report["launch_plan"]:
        out.append(f"- **Week {w['week']}: {w['focus']}**: " + "; ".join(w["actions"]))
    out += ["", "## 6. Sources", ""]
    for s in report["sources"]:
        out.append(f"[{s['id']}] {s['title']}: {s['url']}")
    if run is not None and getattr(run, "created_at", None):
        out += ["", f"_Researched by the Kalam agents on {run.created_at:%d %b %Y}._"]
    return "\n".join(out) + "\n"
