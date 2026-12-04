"""Research end to end (demo mode), the live tracker, reports, downloads, isolation."""
import json

from conftest import new_client, post, signup

from app.config import config
from app.db import Run, db_session


def start_run(c, idea="South Indian breakfast cloud kitchen", city="Chennai"):
    r = post(c, "/app/new", {"idea": idea, "city": city, "customer": "College students"})
    assert r.status_code == 303, r.text[:400]
    return r.headers["location"].rsplit("/", 1)[-1]


def test_research_end_to_end(app_started, fast_runs):
    c, _, _ = signup(app_started)
    assert "Research your competitors" in c.get("/app/new").text
    rid = start_run(c)
    with db_session() as db:
        assert db.get(Run, rid).status == "done"
    assert c.get(f"/app/runs/{rid}", follow_redirects=False).headers["location"] == f"/app/reports/{rid}"
    events = c.get(f"/api/runs/{rid}/events").text
    for agent in ["Market Researcher", "Review Analyst", "Strategy Analyst", "Report Writer"]:
        assert f"Assigns {agent}" in events
    assert '"status": "done"' in events
    page = c.get(f"/app/reports/{rid}").text
    for section in ["Key competitors", "What customers complain about", "Market gap", "Recommended positioning",
                    "30-day launch plan", "Sources"]:
        assert section in page
    assert "Agents at work" in c.get(f"/app/runs/{rid}?live=1").text
    md = c.get(f"/app/reports/{rid}/download.md")
    assert md.status_code == 200 and "## 6. Sources" in md.text and "## 1. Key Competitors" in md.text
    pdf = c.get(f"/app/reports/{rid}/report.pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    assert (config.DATA_DIR / "reports" / f"report-{rid}.md").exists()   # saved to a file, as the brief asks
    assert "South Indian breakfast" in c.get("/app/reports").text


def test_users_cannot_see_each_others_reports(app_started, fast_runs):
    a, _, _ = signup(app_started)
    b, _, _ = signup(app_started)
    rid = start_run(a)
    for url in [f"/app/reports/{rid}", f"/app/runs/{rid}", f"/app/reports/{rid}/report.pdf",
                f"/app/reports/{rid}/download.md"]:
        assert b.get(url).status_code == 404, url
    assert b.get(f"/api/runs/{rid}/events").status_code == 404
    assert post(b, f"/app/reports/{rid}/delete").status_code == 404
    assert post(b, f"/app/runs/{rid}/stop").status_code == 404
    assert b.get("/admin").status_code == 404


def test_daily_limit(app_started, fast_runs):
    c, _, _ = signup(app_started)
    for i in range(3):
        start_run(c, idea=f"Idea number {i} for limits")
    r = post(c, "/app/new", {"idea": "One too many ideas", "city": "Madurai"})
    assert r.status_code == 429 and "used all 3" in r.text


def test_form_validation(app_started, fast_runs):
    c, _, _ = signup(app_started)
    assert post(c, "/app/new", {"idea": "short", "city": "Chennai"}).status_code == 400
    assert post(c, "/app/new", {"idea": "A valid long idea text", "city": ""}).status_code == 400


def test_web_content_cannot_inject_html(app_started, fast_runs):
    c, _, _ = signup(app_started)
    rid = start_run(c)
    with db_session() as db:
        run = db.get(Run, rid)
        rep = run.report
        rep["title"] = "<script>alert('x')</script>Evil"
        rep["competitors"][0]["name"] = "<img src=x onerror=alert(1)>"
        rep["sources"][0]["url"] = "javascript:alert(document.cookie)"
        run.report_json = json.dumps(rep)
    page = c.get(f"/app/reports/{rid}").text
    assert "<script>alert('x')</script>" not in page and "&lt;script&gt;" in page
    assert "<img src=x" not in page
    assert 'href="javascript:' not in page


def test_stop_and_delete(app_started, monkeypatch):
    from app.crew import runner

    c, _, _ = signup(app_started)
    monkeypatch.setattr(runner, "submit", lambda run_id: None)
    rid = start_run(c)
    assert post(c, f"/app/runs/{rid}/stop").status_code == 303
    monkeypatch.setattr(runner.time, "sleep", lambda s: None)
    runner._worker(rid)
    with db_session() as db:
        assert db.get(Run, rid).status == "cancelled"
    assert post(c, f"/app/reports/{rid}/delete").status_code == 303
    with db_session() as db:
        assert db.get(Run, rid) is None


def test_public_pages(app_started):
    c = new_client(app_started)
    assert "Know your competitors" in c.get("/").text
    r = c.get("/sample")
    assert r.status_code == 200 and "illustrative" in r.text and "Market gap" in r.text


def test_contact_form(app_started):
    c = new_client(app_started)
    assert post(c, "/contact", {"name": "Arun", "email": "arun@example.com", "message": "Hi", "topic": "demo"}).status_code == 400
    r = post(c, "/contact", {"name": "Arun", "email": "arun@example.com", "message": "Need a demo for 5 people", "topic": "demo"})
    assert r.status_code == 200 and "Thank you" in r.text
