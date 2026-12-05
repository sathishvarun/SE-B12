from conftest import Browser, admin_browser, new_user, upload_sample, wait_run


def test_admin_overview_and_lists(app_started):
    adm = admin_browser(app_started)
    o = adm.get("/api/admin/overview").json()
    assert "users" in o and len(o["days"]) == 14
    assert adm.get("/api/admin/users").status_code == 200
    assert adm.get("/api/admin/costs").status_code == 200
    assert adm.get("/api/admin/security").status_code == 200
    x = adm.get("/api/admin/users.xlsx")
    assert x.status_code == 200 and x.content[:2] == b"PK"


def test_block_unblock_reset_delete(app_started):
    adm = admin_browser(app_started)
    u = new_user(app_started)
    uid = u.get("/api/me").json()["id"]
    assert adm.post(f"/api/admin/users/{uid}/block").status_code == 200
    assert u.get("/api/me").status_code == 401
    assert Browser().post("/api/auth/login", {"email": u.email, "password": "Thenkasi-77-sun"}).status_code == 403
    assert adm.post(f"/api/admin/users/{uid}/unblock").status_code == 200
    tmp = adm.post(f"/api/admin/users/{uid}/reset-password").json()["temporary_password"]
    b = Browser()
    r = b.post("/api/auth/login", {"email": u.email, "password": tmp})
    assert r.status_code == 200 and r.json()["must_change_pw"]
    assert adm.post(f"/api/admin/users/{uid}/delete", {"confirm": "wrong"}).status_code == 400
    assert adm.post(f"/api/admin/users/{uid}/delete", {"confirm": u.email}).status_code == 200
    actions = [a["action"] for a in adm.get("/api/admin/audit").json()]
    assert {"block_user", "unblock_user", "reset_password", "delete_user"} <= set(actions)


def test_admin_cannot_touch_admin(app_started):
    adm = admin_browser(app_started)
    aid = adm.get("/api/me").json()["id"]
    assert adm.post(f"/api/admin/users/{aid}/block").status_code == 400


def test_settings_validated(app_started):
    adm = admin_browser(app_started)
    assert adm.post("/api/admin/settings", {"max_retries": 99}).status_code == 400
    assert adm.post("/api/admin/settings", {"max_upload_mb": "abc"}).status_code == 400
    assert adm.post("/api/admin/settings", {"max_retries": 3}).json()["max_retries"] == "3"


def test_help_handover_and_reply(app_started):
    u = new_user(app_started)
    r = u.post("/api/help", {"message": "how do I upload my tally file"}).json()
    assert "Upload" in r["answer"] and "Kanakku guide" in r["sources"]
    assert u.post("/api/help/handover", {"message": "I forgot my password"}).status_code == 200
    adm = admin_browser(app_started)
    req = [h for h in adm.get("/api/admin/help").json() if h["message"] == "I forgot my password"][0]
    assert adm.post(f"/api/admin/help/{req['id']}/reply", {"reply": "Reset done"}).status_code == 200
    assert u.get("/api/help/mine").json()[0]["reply"] == "Reset done"


def test_run_cost_tracked(app_started):
    u = new_user(app_started)
    f = upload_sample(u)
    rid = u.post("/api/ask", {"file_id": f["id"], "question": "Top items by amount"}).json()["id"]
    wait_run(u, rid)
    adm = admin_browser(app_started)
    runs = adm.get("/api/admin/runs").json()
    assert any(r["id"] == rid and r["tokens_in"] + r["tokens_out"] > 0 for r in runs)


def test_script_injection_escaped_server_side_stays_text(app_started):
    u = new_user(app_started)
    u.post("/api/account/profile", {"name": "<script>alert(1)</script>Ravi", "business": "<img src=x onerror=1>"})
    me = u.get("/api/me").json()
    assert "<" not in me["name"] and "<" not in me["business"]


def test_forgot_password_request_signed_out(app_started):
    v = Browser()
    assert v.post("/api/help/handover", {"message": "Password reset request.", "contact": "bad"}).status_code == 400
    assert v.post("/api/help/handover", {"message": "Password reset request.", "contact": "kumar@shopmail.in"}).status_code == 200
    adm = admin_browser(app_started)
    assert any(h["contact"] == "kumar@shopmail.in" for h in adm.get("/api/admin/help").json())
