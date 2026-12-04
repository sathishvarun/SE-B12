"""Every price needs a source: enforced in code."""
import json

from app.crew.guardrails import report_guardrail, scan_guardrail
from app.crew.runner import load_sample


def _scan():
    s = load_sample()
    return {"competitors": s["competitors"], "sources": s["sources"]}


def test_scan_passes_with_sources():
    ok, result = scan_guardrail(json.dumps(_scan()))
    assert ok, result


def test_scan_rejects_price_without_source():
    scan = _scan()
    scan["competitors"][0]["source_ids"] = [99]
    ok, msg = scan_guardrail(json.dumps(scan))
    assert not ok and "no working source link" in msg


def test_scan_needs_three_competitors():
    scan = _scan()
    scan["competitors"] = scan["competitors"][:2]
    ok, msg = scan_guardrail(json.dumps(scan))
    assert not ok and "at least 3" in msg


def test_scan_rejects_bad_links():
    scan = _scan()
    for s in scan["sources"]:
        s["url"] = "javascript:alert(1)"
    assert not scan_guardrail(json.dumps(scan))[0]


def test_scan_handles_fenced_json_and_garbage():
    assert scan_guardrail("```json\n" + json.dumps(_scan()) + "\n```")[0]
    ok, msg = scan_guardrail("I could not find anything, sorry.")
    assert not ok and "JSON" in msg


def test_report_needs_all_six_sections():
    rep = load_sample()
    assert report_guardrail(json.dumps(rep))[0]
    rep["launch_plan"] = rep["launch_plan"][:2]
    ok, msg = report_guardrail(json.dumps(rep))
    assert not ok and "4 weeks" in msg
    rep = load_sample()
    rep["complaints"] = []
    assert not report_guardrail(json.dumps(rep))[0]
