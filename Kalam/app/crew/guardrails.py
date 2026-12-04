"""Checks the agents' work in plain Python before it's accepted.

If a check fails, CrewAI sends the message back to the agent and it redoes the
task. This is how "every price needs a source" is enforced."""
import json
import re
from typing import Any, Tuple

from pydantic import ValidationError

from .schemas import CompetitorScan, KalamReport

MIN_COMPETITORS = 3


def extract_json(text: str) -> Any:
    if not isinstance(text, str):
        raise ValueError("Output is not text")
    t = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", t, re.DOTALL)
    if fence:
        t = fence.group(1).strip()
    start = min([i for i in (t.find("{"), t.find("[")) if i >= 0], default=-1)
    end = max(t.rfind("}"), t.rfind("]"))
    if start < 0 or end < start:
        raise ValueError("No JSON found in the answer")
    return json.loads(t[start:end + 1])


def _raw(output: Any) -> str:
    return getattr(output, "raw", output)


def _good_url(url: str) -> bool:
    return bool(re.match(r"^https?://[^\s/]+\.[^\s]+", url or ""))


def check_sources(competitors, sources) -> list[str]:
    problems = []
    valid_ids = {s.id for s in sources if _good_url(s.url)}
    for c in competitors:
        if not c.price or not c.price.strip():
            problems.append(f"{c.name}: price is missing.")
        if not [i for i in c.source_ids if i in valid_ids]:
            problems.append(f"{c.name}: no working source link backs this price. Add the page link or drop it.")
    return problems


def scan_guardrail(output: Any) -> Tuple[bool, Any]:
    try:
        scan = CompetitorScan.model_validate(extract_json(_raw(output)))
    except (ValueError, ValidationError) as exc:
        return False, f"Return valid JSON matching the CompetitorScan schema. Problem: {str(exc)[:300]}"
    problems = check_sources(scan.competitors, scan.sources)
    if len(scan.competitors) < MIN_COMPETITORS:
        problems.append(f"Only {len(scan.competitors)} competitor(s). Find at least {MIN_COMPETITORS} real ones.")
    if problems:
        return False, "Fix these before handing over:\n- " + "\n- ".join(problems[:12])
    return True, scan


def report_guardrail(output: Any) -> Tuple[bool, Any]:
    try:
        report = KalamReport.model_validate(extract_json(_raw(output)))
    except (ValueError, ValidationError) as exc:
        return False, f"Return valid JSON matching the KalamReport schema. Problem: {str(exc)[:400]}"
    problems = check_sources(report.competitors, report.sources)
    if len(report.competitors) < MIN_COMPETITORS:
        problems.append(f"The report needs at least {MIN_COMPETITORS} competitors.")
    if not report.complaints:
        problems.append("Customer complaints are missing.")
    if not report.market_gap.strip():
        problems.append("Market gap is empty.")
    if not report.positioning.strip():
        problems.append("Positioning is empty.")
    if len(report.launch_plan) < 4:
        problems.append("The 30-day launch plan needs all 4 weeks.")
    if not report.sources:
        problems.append("Sources list is empty.")
    if problems:
        return False, "Fix these before handing over:\n- " + "\n- ".join(problems[:12])
    return True, report
