"""Share link, compare two cities, re-run, admin cost view."""
from sqlalchemy import select

from app.db import Run, RunMeta, User, db_session
from conftest import admin_client as login_admin
from conftest import new_client, post, signup


def _sample_id(email):
    with db_session() as db:
        u = db.scalar(select(User).where(User.email == email))
        return db.scalar(select(Run.id).where(Run.user_id == u.id, Run.status == "done"))


def test_share_link_public_and_can_be_turned_off(app_started):
    c, email, _ = signup(app_started)
    rid = _sample_id(email)
    r = post(c, f"/app/reports/{rid}/share")
    assert r.status_code == 303
    with db_session() as db:
        token = db.get(RunMeta, rid).share_token
    assert token and len(token) >= 20
    anon = new_client(app_started)
    page = anon.get(f"/r/{token}")
    assert page.status_code == 200 and "shared with you" in page.text
    assert "noindex" in page.headers.get("x-robots-tag", "")
    assert "/delete" not in page.text and "download.md" not in page.text
    post(c, f"/app/reports/{rid}/unshare")
    assert anon.get(f"/r/{token}").status_code == 404
    assert anon.get("/r/short").status_code == 404


def test_other_user_cannot_share_compare_or_rerun_my_report(app_started):
    c, email, _ = signup(app_started)
    rid = _sample_id(email)
    other, email2, _ = signup(app_started)
    rid2 = _sample_id(email2)
    assert post(other, f"/app/reports/{rid}/share").status_code == 404
    assert post(other, f"/app/reports/{rid}/rerun").status_code == 404
    assert post(other, f"/app/reports/{rid}/another-city", {"city": "Salem"}).status_code == 404
    assert other.get(f"/app/compare/{rid}/{rid2}").status_code == 404


def test_another_city_then_compare(app_started, fast_runs):
    c, email, _ = signup(app_started)
    rid = _sample_id(email)
    r = post(c, f"/app/reports/{rid}/another-city", {"city": "Madurai"})
    assert r.status_code == 303 and "/app/runs/" in r.headers["location"]
    new_id = r.headers["location"].rsplit("/", 1)[1]
    with db_session() as db:
        assert db.get(RunMeta, new_id).compare_with == rid
        run = db.get(Run, new_id)
        assert run.market_a == "Madurai" and run.status == "done"
    page = c.get(f"/app/compare/{rid}/{new_id}")
    assert page.status_code == 200 and "Madurai" in page.text and "Price range" in page.text
    assert "Compare" in c.get(f"/app/reports/{rid}").text
    assert c.get(f"/app/compare?a={rid}&b={new_id}", follow_redirects=False).status_code == 303
    same = post(c, f"/app/reports/{rid}/another-city", {"city": "Coimbatore"})
    assert "err=" in same.headers["location"]


def test_rerun_uses_fresh_results(app_started, fast_runs):
    c, email, _ = signup(app_started)
    rid = _sample_id(email)
    r = post(c, f"/app/reports/{rid}/rerun")
    new_id = r.headers["location"].rsplit("/", 1)[1]
    with db_session() as db:
        assert db.get(RunMeta, new_id).fresh is True
        assert db.get(Run, new_id).idea == db.get(Run, rid).idea


def test_fresh_run_skips_search_cache():
    from app.crew.tools import serpapi_query
    from app.db import Run as R, User as U

    calls = []

    def fake(params):
        calls.append(1)
        return {"organic_results": []}

    with db_session() as db:
        u = db.scalar(select(U).limit(1))
        run = R(user_id=u.id, idea="cache test idea", market_a="Salem", status="running")
        db.add(run)
        db.flush()
        rid = run.id
    serpapi_query({"engine": "google", "q": "fresh-cache-test"}, run_id=rid, fetch=fake)
    serpapi_query({"engine": "google", "q": "fresh-cache-test"}, run_id=rid, fetch=fake)
    assert len(calls) == 1
    with db_session() as db:
        db.add(RunMeta(run_id=rid, fresh=True, compare_with=""))
    serpapi_query({"engine": "google", "q": "fresh-cache-test"}, run_id=rid, fetch=fake)
    assert len(calls) == 2


def test_admin_sees_costs(app_started):
    page = login_admin(app_started).get("/admin/reports")
    assert page.status_code == 200 and "This month" in page.text and "SerpApi" in page.text
