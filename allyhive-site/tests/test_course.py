"""Course terms: signing, checks, email copy, admin list, 6-month access, attacks."""
import json
from datetime import date, datetime, timedelta

import pytest
from test_api import env, sign_in, H  # noqa: F401

SIG = [[50, 100, 120, 40, 200, 150, 300, 60, 420, 130]]
OK = {"name": "Priya Raman", "email": "priya.raman@gmail.com", "phone": "94432 18765", "batch": "ah-ai-batch1", "typed": "priya raman", "strokes": SIG,
      "agree": True, "privacy": True, "adult": True, "version": "1.2", "website": "", "elapsed_ms": 60000}


@pytest.fixture(autouse=True)
def fresh(env):  # noqa: F811
    import importlib, sys, api
    sys.modules.pop("api.course", None)
    if hasattr(api, "course"):
        delattr(api, "course")
    main = env[1]
    importlib.reload(main)
    from fastapi.testclient import TestClient
    main._hits.clear()
    return TestClient(main.app), main, env[2]


def sign(c, headers=H, **kw):
    return c.post("/api/course-terms", content=json.dumps({**OK, **kw}), headers=headers)


def rows(main):
    with main.db() as con:
        return [dict(r) for r in con.execute("SELECT * FROM course_terms")] if con.execute("SELECT 1 FROM sqlite_master WHERE name='course_terms'").fetchone() else []


def token(c):
    import re
    return re.search(r'name="token" value="([^"]+)"', c.get("/admin/course/").text).group(1)


def test_sign_saves_and_sends_copy(fresh):
    c, main, sent = fresh
    r = sign(c).json()
    assert r["ok"] and r["ref"] == "AH-CT-00001"
    row = rows(main)[0]
    assert row["batch"] == "AH-AI-Batch1" and row["phone"] == "+919443218765" and json.loads(row["signature"]) == SIG and row["version"] == "1.2" and len(row["digest"]) == 64
    student = [m for m in sent["mail"] if m[0] == OK["email"]][0]
    assert "Videos" in student[2] and "6 months" in student[2] and "/api/verify/course/1/" in student[2]
    assert any(m[0] == "info@allyhive.in" and "Priya Raman" in m[1] for m in sent["mail"])


@pytest.mark.parametrize("field,change", [("name", {"name": ""}), ("name", {"name": "<script>x</script>"}), ("email", {"email": "nope"}), ("email", {"email": "a@mailinator.com"}),
    ("phone", {"phone": "12345"}), ("phone", {"phone": "9999999999"}), ("batch", {"batch": "Batch A"}), ("batch", {"batch": "AH-AI-Batch0"}), ("agree", {"agree": False}), ("privacy", {"privacy": False}),
    ("adult", {"adult": False}), ("typed", {"typed": "Someone Else"}), ("sign", {"strokes": []}), ("sign", {"strokes": [[5, 5]]}), ("sign", {"strokes": [[0, 0, 9999, 9999]]}), ("sign", {"strokes": [[1, 2, 3]]}), ("agree", {"version": "0.9"})])
def test_nothing_is_saved_when_something_is_missing(fresh, field, change):
    c, main, sent = fresh
    r = sign(c, **change)
    assert r.status_code == 422 and r.json()["field"] == field and rows(main) == [] and sent["mail"] == []


def test_typed_signature_for_people_who_cannot_draw(fresh):
    c, main, _ = fresh
    assert sign(c, strokes=[], no_draw=True).json()["ok"] and rows(main)[0]["signature"] == ""


def test_signing_twice_keeps_the_first_record(fresh):
    c, main, _ = fresh
    sign(c); r = sign(c, name="Priya Other", typed="Priya Other").json()
    assert r == {"ok": True, "again": True} and len(rows(main)) == 1 and rows(main)[0]["name"] == "Priya Raman"
    assert "ref" not in r


def test_other_sites_bots_and_big_posts_are_refused(fresh):
    c, main, _ = fresh
    assert sign(c, headers={**H, "Origin": "https://evil.example"}).status_code == 403
    assert c.post("/api/course-terms", content=json.dumps(OK), headers={"Origin": H["Origin"], "Content-Type": "text/plain"}).status_code == 415
    assert c.post("/api/course-terms", content="x" * 17000, headers=H).status_code == 413
    assert sign(c, website="http://spam").json()["ok"] and sign(c, elapsed_ms=100).json()["ok"]
    assert rows(main) == []


def test_flood_limit(fresh):
    c, _, _ = fresh
    codes = [sign(c, email=f"student{i}.kumar@gmail.com").status_code for i in range(42)]
    assert codes[:40] == [200] * 40 and codes[-1] == 429


def test_email_link(fresh):
    c, main, _ = fresh
    sign(c)
    from api import course
    assert c.get("/api/verify/course/1/" + "0" * 32).status_code == 400 and rows(main)[0]["email_verified"] == 0
    assert c.get("/api/verify/course/1/" + course.token(1, OK["email"])).status_code == 200 and rows(main)[0]["email_verified"] == 1


def test_admin_needs_sign_in_and_token(fresh):
    c, main, _ = fresh
    sign(c)
    for u in ("/admin/course/", "/admin/course/1", "/admin/course/export.csv"):
        r = c.get(u, follow_redirects=False)
        assert r.status_code == 303 and "Priya" not in r.text
    assert c.post("/admin/course/1", data={"action": "delete"}, follow_redirects=False).status_code == 303
    sign_in(c)
    assert c.post("/admin/course/1", data={"action": "delete", "token": "bad"}).status_code == 403
    assert len(rows(main)) == 1


def test_admin_flow_six_months(fresh):
    c, main, _ = fresh
    sign(c); sign_in(c)
    page = c.get("/admin/course/").text
    assert "Priya Raman" in page and "Course not opened yet" in page and "<path d=" in page
    assert c.post("/admin/course/1", data={"action": "give", "token": token(c), "day": "2999-01-01"}).status_code == 400
    today = datetime.now(main.IST).date()
    c.post("/admin/course/1", data={"action": "give", "token": token(c), "day": today.isoformat()})
    from api import course
    r = rows(main)[0]
    assert r["access_start"] == today.isoformat() and r["access_end"] == course.add_months(today).isoformat()
    assert "days left" in c.get("/admin/course/").text and "Videos" in c.get("/admin/course/1").text
    c.post("/admin/course/1", data={"action": "remove", "token": token(c)})
    assert "Access removed on" in c.get("/admin/course/").text
    assert "Priya Raman" in c.get("/admin/course/export.csv").text


def test_month_ends_and_states(fresh):
    from api import course
    assert course.add_months(date(2026, 8, 31)) == date(2027, 2, 28) and course.add_months(date(2027, 1, 15)) == date(2027, 7, 15)
    r = {"removed_at": None, "access_start": "2027-01-01", "access_end": "2027-07-01"}
    assert [course.state(r, d)[0] for d in (date(2027, 1, 1), date(2027, 6, 20), date(2027, 7, 1))] == ["active", "soon", "over"]


def test_reminder_when_access_ends(fresh):
    c, main, sent = fresh
    sign(c)
    from api import course
    assert course.send_ending() == 0
    d = datetime.now(main.IST).date()
    with main.db() as con:
        con.execute("UPDATE course_terms SET access_start=?, access_end=?", ((d - timedelta(days=180)).isoformat(), (d + timedelta(days=3)).isoformat()))
    sent["mail"].clear()
    assert course.send_ending() == 1 and "Priya Raman" in sent["mail"][0][2]


def test_page_has_no_prices_and_is_not_listed():
    from pathlib import Path
    dist = Path(__file__).resolve().parent.parent / "dist"
    t = (dist / "course-terms/index.html").read_text()
    main_part = t.split("<main")[1].split("</main>")[0]
    assert "₹" not in main_part and "Rs" not in main_part and "noindex" in t and "Sathish" not in main_part
    assert "course-terms" not in (dist / "sitemap.xml").read_text() + (dist / "llms.txt").read_text()


def test_terms_say_nothing_about_fees_and_warn_about_adult_content():
    import re
    from pathlib import Path
    raw = (Path(__file__).parent.parent / "api" / "course_terms.json").read_text(encoding="utf-8")
    assert not re.search(r"\b(fees?|refunds?|prices?|paid|payment)\b", raw, re.I)
    page = (Path(__file__).parent.parent / "dist" / "course-terms" / "index.html").read_text(encoding="utf-8")
    assert 'class="ct-warn"' in page and "All community chats are monitored" in page and "we remove your entire access at once" in page


def test_records_are_deleted_six_months_after_access_ends(fresh):
    c, main, sent = fresh
    from api import course
    assert course.add_months(date(2027, 3, 31), -12) == date(2026, 3, 31)
    today = datetime.now(main.IST).date()
    year = course.add_months(today, -6)
    old, new = year.isoformat(), (year + timedelta(days=1)).isoformat()
    cases = {"ended a year ago": (new, old, None), "ended a day later": (old, new, None), "removed early a year ago": (old, today.isoformat(), old),
             "never opened, old": (old, None, None), "never opened, newer": (new, None, None), "open now": (old, today.isoformat(), None)}
    with main.db() as con:
        course.init_table(con)
        for n, (signed, end, gone) in cases.items():
            con.execute("INSERT INTO course_terms (signed_at,name,email,batch,version,digest,access_start,access_end,removed_at) VALUES (?,?,?,?,?,?,?,?,?)",
                        (signed + "T09:00:00+05:30", n, "a@b.in", "AH-AI-Batch1", "1.0", course.DIGEST, signed if end else None, end, gone))
    assert course.purge_old() == 3
    with main.db() as con:
        left = {r[0] for r in con.execute("SELECT name FROM course_terms")}
    assert left == {"ended a day later", "never opened, newer", "open now"}
    assert course.purge_old() == 0


def test_signed_pdf_has_name_signature_and_date(fresh):
    import io, zipfile
    c, main, sent = fresh
    sign(c)
    assert len(sent["files"]) == 2 and all(f and f[0] == "AH-AI-Batch1_Priya-Raman_AH-CT-00001.pdf" and f[1][:5] == b"%PDF-" for f in sent["files"])
    assert c.get("/admin/course/1/signed.pdf", follow_redirects=False).status_code != 200     # not without signing in
    assert c.get("/admin/course/signed.zip", follow_redirects=False).status_code != 200
    sign_in(c)
    r = c.get("/admin/course/1/signed.pdf")
    assert r.headers["content-type"] == "application/pdf" and r.content[:5] == b"%PDF-"
    assert c.get("/admin/course/99/signed.pdf").status_code == 404
    z = zipfile.ZipFile(io.BytesIO(c.get("/admin/course/signed.zip?batch=AH-AI-Batch1").content))
    assert z.namelist() == ["AH-AI-Batch1_Priya-Raman_AH-CT-00001.pdf"]


def test_pdf_works_without_drawing_with_tamil_name_and_blank():
    from api import course, course_pdf
    row = {"signed_at": "2026-12-25T09:15:00+05:30", "name": "\u0baa\u0bcd\u0bb0\u0bbf\u0baf\u0bbe", "email": "a" * 60 + "@gmail.com", "batch": "AH-AI-Batch1", "phone": "+919443218765", "signature": "", "digest": "0" * 64}
    assert course_pdf.build(course.TERMS, row, "AH-CT-00002")[:5] == b"%PDF-" and course_pdf.build(course.TERMS)[:5] == b"%PDF-"
    assert course_pdf.build(course.TERMS, {**row, "signature": "[[5, 5], [10, 10, 300, 150]]"}, "AH-CT-00003")[:5] == b"%PDF-"


def test_signed_pdf_goes_to_the_info_mailbox_and_the_student(fresh):
    c, main, sent = fresh
    sign(c)
    assert [m[0] for m in sent["mail"]] == ["priya.raman@gmail.com", "info@allyhive.in"] and all(sent["files"])
    assert sent["from"] == ["AllyHive <info@allyhive.in>"] * 2


def test_only_students_on_the_list_can_sign(fresh):
    c, main, sent = fresh
    from api import course
    sign_in(c)
    tok = token(c)
    page = c.get("/admin/course/students").text
    assert "The list is empty" in page
    assert c.post("/admin/course/students", data={"token": "wrong", "text": "x"}).status_code == 403
    rows_ = "Name\\tEmail\\tMobile\\tBatch\\nR. Priya\\tPriya.Raman@gmail.com\\t94432 18765\\tah ai batch 1\\nBad Row\\tnot-an-email\\t\\tAH-AI-Batch1\\n<b>x</b>\\ta@b.in\\t\\tAH-AI-Batch1".replace("\\\\t", "\\t").replace("\\\\n", "\\n").encode().decode("unicode_escape")
    r = c.post("/admin/course/students", data={"token": tok, "text": rows_})
    assert "1 student(s) saved" in r.text and "Line 3 (Bad Row)" in r.text and "<b>x</b>" not in r.text and "Not signed yet" in r.text
    sent["mail"].clear()
    for kw in ({}, {"name": "Priya R", "typed": "Priya R", "email": "other@gmail.com"}, {"name": "Priya R", "typed": "Priya R", "batch": "AH-AI-Batch2"}):
        d = sign(c, **kw)
        assert d.status_code == 422 and d.json()["field"] == "form" and "do not match our student list" in d.json()["error"]
    assert not rows(main) and not sent["mail"]
    assert sign(c, name="priya r", typed="Priya R").json()["ok"] and len(rows(main)) == 1
    assert ">Signed</a>" in c.get("/admin/course/students").text
    assert course.same_name("S.Sathish", "sathish s") and not course.same_name("Sathish", "Varun") and not course.same_name("", "")
    rid = 1
    assert "No students on the list yet" in c.post("/admin/course/students", data={"token": tok, "remove": rid}).text


def test_student_list_needs_admin(fresh):
    c, main, sent = fresh
    assert c.get("/admin/course/students", follow_redirects=False).status_code != 200
    assert c.post("/admin/course/students", data={"text": "A B,a@b.in,,AH-AI-Batch1"}, follow_redirects=False).status_code != 200


def test_terms_cover_live_classes_recording_and_backlog():
    from api import course
    s = dict(course.TERMS["sections"])
    live, late = " ".join(s["Live classes"]), " ".join(s["If you fall behind"])
    assert all(x in live for x in ("Monday to Friday", "Google Meet link by email every day", "3-hour", "no leave", "We may record"))
    assert "do not stop" in late and "not responsible for a student's backlog" in late
