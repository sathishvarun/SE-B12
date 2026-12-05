import io
import zipfile

from conftest import Browser, admin_browser, new_user, upload_sample, wait_run


def test_upload_and_preview(app_started):
    b = new_user(app_started)
    f = upload_sample(b)
    assert f["rows"] == 712 and f["cols"] == 9
    p = b.get(f"/api/files/{f['id']}/preview").json()
    assert p["columns"][0] == "date" and len(p["rows"]) == 20


def test_bad_uploads_rejected(app_started):
    b = new_user(app_started)
    def up(name, raw):
        return b.c.post("/api/files", files={"file": (name, raw, "application/octet-stream")}, headers={"X-CSRF-Token": b.csrf})
    assert up("x.exe", b"MZ....").status_code == 400
    assert up("x.xlsx", b"not really excel").status_code == 400
    assert up("x.csv", b"").status_code == 400
    assert up("x.csv", b"\x00\x01\x02binary").status_code == 400
    # macro-enabled workbook disguised as xlsx
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/workbook.xml", "<x/>")
        z.writestr("xl/vbaProject.bin", "macro")
    assert "macro" in up("m.xlsx", buf.getvalue()).json()["error"]
    # zip bomb
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/workbook.xml", "<x/>")
        z.writestr("xl/big.xml", "0" * 60_000_000)
    assert "unsafe" in up("bomb.xlsx", buf.getvalue()).json()["error"]
    # too large
    assert up("big.csv", b"a,b\n" + b"1,2\n" * 3_000_000).status_code == 400


def test_ask_full_agent_flow(app_started):
    b = new_user(app_started)
    f = upload_sample(b)
    rid = b.post("/api/ask", {"file_id": f["id"], "question": "Top items by amount"}).json()["id"]
    r = wait_run(b, rid)
    assert r["status"] == "done", r
    agents = {s["agent"] for s in r["steps"]}
    assert {"Manager", "Planner", "Coder", "Executor", "Reviewer"} <= agents
    a = r["answer"]
    assert a["reviewed"] and a["result"]["kind"] == "table" and a["chart"]["labels"]
    # every handover goes through the Manager: no two worker agents speak back to back
    workers = [s["agent"] for s in r["steps"]]
    for x, y in zip(workers, workers[1:]):
        assert not (x != "Manager" and y != "Manager" and x != y), (x, y)
    # Excel download, with formula-injection guard
    x = b.get(f"/api/runs/{rid}/excel")
    assert x.status_code == 200 and x.content[:2] == b"PK"


def test_self_correction(app_started):
    b = new_user(app_started)
    f = upload_sample(b)
    rid = b.post("/api/ask", {"file_id": f["id"], "question": "please retry this one"}).json()["id"]
    r = wait_run(b, rid)
    assert r["status"] == "done" and r["retries"] == 1
    assert any(s["kind"] == "error" and s["agent"] == "Executor" for s in r["steps"])


def test_tamil_detected(app_started):
    from app.agents import detect_lang
    assert detect_lang("கடந்த மாதம் அதிகம் விற்ற பொருள்") == "ta"
    assert detect_lang("top items") == "en"


def test_users_cannot_see_each_other(app_started):
    a = new_user(app_started)
    b = new_user(app_started, name="Selvi Raj")
    f = upload_sample(a)
    rid = a.post("/api/ask", {"file_id": f["id"], "question": "Top items by amount"}).json()["id"]
    wait_run(a, rid)
    assert b.get(f"/api/files/{f['id']}/preview").status_code == 404
    assert b.delete(f"/api/files/{f['id']}").status_code == 404
    assert b.get(f"/api/runs/{rid}").status_code == 404
    assert b.get(f"/api/runs/{rid}/excel").status_code == 404
    assert b.post(f"/api/runs/{rid}/rerun").status_code == 404
    assert b.post("/api/ask", {"file_id": f["id"], "question": "steal it"}).status_code == 404
    assert all(x["id"] != f["id"] for x in b.get("/api/files").json())
    assert b.get("/api/runs").json() == []


def test_admin_api_refused_for_users(app_started):
    b = new_user(app_started)
    for url in ["/api/admin/overview", "/api/admin/users", "/api/admin/runs", "/api/admin/costs",
                "/api/admin/security", "/api/admin/audit", "/api/admin/help", "/api/admin/settings", "/api/admin/users.xlsx"]:
        assert b.get(url).status_code == 403, url
    assert b.post("/api/admin/settings", {"max_retries": 5}).status_code == 403
    assert b.post("/api/admin/users/1/block").status_code == 403


def test_delete_file_and_account(app_started):
    b = new_user(app_started)
    f = upload_sample(b)
    assert b.delete(f"/api/files/{f['id']}").status_code == 200
    assert b.get("/api/files").json() == []
    exp = b.get("/api/account/export")
    assert exp.status_code == 200 and b.email in exp.text
    assert b.post("/api/account/delete", {"confirm": "nope"}).status_code == 400
    assert b.post("/api/account/delete", {"confirm": "DELETE"}).status_code == 200
    assert Browser().post("/api/auth/login", {"email": b.email, "password": "Thenkasi-77-sun"}).status_code == 400


def test_daily_limit(app_started):
    adm = admin_browser(app_started)
    adm.post("/api/admin/settings", {"daily_question_limit": 1})
    b = new_user(app_started)
    f = upload_sample(b)
    rid = b.post("/api/ask", {"file_id": f["id"], "question": "Top items by amount"}).json()["id"]
    wait_run(b, rid)
    assert b.post("/api/ask", {"file_id": f["id"], "question": "Top items again"}).status_code == 429
    adm.post("/api/admin/settings", {"daily_question_limit": 40})


def test_retention_sweep(app_started):
    import time as _t
    from app import config, db, main
    b = new_user(app_started)
    f = upload_sample(b)
    row = db.one("SELECT stored_name FROM files WHERE id=?", (f["id"],))
    db.run("UPDATE files SET created_at=? WHERE id=?", (_t.time() - 40 * 86400, f["id"]))
    main.retention_sweep()
    assert db.one("SELECT id FROM files WHERE id=?", (f["id"],)) is None
    assert not (config.UPLOAD_DIR / row["stored_name"]).exists()


def test_excel_safe():
    from app.files import excel_safe
    assert excel_safe("=CMD|' /C calc'!A0") == "'=CMD|' /C calc'!A0"
    assert excel_safe("@SUM(1)").startswith("'")
    assert excel_safe("Ponni Rice") == "Ponni Rice"


def test_masking():
    from app.files import mask_value
    assert mask_value("call 9876543210 or ravi@x.com") == "call [phone] or [email]"
