import re

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import update

from app import db
from app.config import Config
from app.main import create_app

FULL = {"sender_name": "Rahul", "recipient_name": "Ananya", "message": "Merry Christmas!", "theme_id": "golden",
        "customisation": {"font": "caveat", "size": 1.2, "color": "#ff0000", "background": "#000000",
                          "align": "left", "position": "top", "effects": ["snow", "lights"], "music": True}}


def make(tmp_path, handler=None, **over):
    cfg = Config()
    cfg.database_url = f"sqlite:///{tmp_path / 't.db'}"
    cfg.public_url, cfg.secret_key, cfg.admin_password = "https://xmas.example", "k" * 32, "correct-horse"
    cfg.shrinkme_api_key, cfg.create_limit, cfg.trust_proxy = "SECRETTOKEN", 100, False
    for k, v in over.items():
        setattr(cfg, k, v)
    app = create_app(cfg, httpx.MockTransport(handler) if handler else None)
    return TestClient(app, base_url="https://xmas.example"), app.state.s


def login(c):
    assert c.post("/admin/login", data={"password": "correct-horse"}).status_code == 200
    return re.search(r'name="csrf" value="([0-9a-f]+)"', c.get("/admin/").text).group(1)


def settings(c, provider="shrinkme", days="90"):
    token = login(c)
    c.post("/admin/action/settings", data={"csrf": token, "expiry_days": days, "shortlink_provider": provider,
                                           "ads_client": "", "ads_slot": ""})
    return token


def test_create_all_fields_and_open(tmp_path):
    c, _ = make(tmp_path)
    r = c.post("/api/greetings", json=FULL)
    assert r.status_code == 201
    d = r.json()
    assert d["url"] == f"https://xmas.example/g/{d['id']}" and len(d["id"]) == 10
    assert d["short_url"] is None and d["shortlink_status"] == "off"
    got = c.get(f"/api/greetings/{d['id']}").json()
    assert got["customisation"]["font"] == "caveat" and got["customisation"]["position"] == "top"
    page = c.get(f"/g/{d['id']}")
    assert page.status_code == 200 and "Hey Ananya!" in page.text and "from Rahul" in page.text
    assert c.get(f"/g/{d['id']}/qr.png").content[:4] == b"\x89PNG"


def test_optional_fields_empty(tmp_path):
    c, _ = make(tmp_path)
    r = c.post("/api/greetings", json={"theme_id": "minimal"})
    assert r.status_code == 201
    assert "Hey there!" in c.get(f"/g/{r.json()['id']}").text


@pytest.mark.parametrize("patch", [
    {"theme_id": "nope"}, {"message": "x" * 281}, {"sender_name": "x" * 41},
    {"customisation": {"color": "red"}}, {"customisation": {"font": "comic"}},
    {"customisation": {"effects": ["boom"]}}, {"redirect_url": "https://evil.example"}, {"message": "a\nb\nc\nd\ne\nf\ng"}])
def test_invalid_input(tmp_path, patch):
    c, _ = make(tmp_path)
    assert c.post("/api/greetings", json={**FULL, **patch}).status_code == 422


def test_xss_and_private_metadata(tmp_path):
    c, _ = make(tmp_path)
    evil = "</script><img src=x onerror=alert(1)>"
    gid = c.post("/api/greetings", json={**FULL, "message": evil, "sender_name": "Secretsender"}).json()["id"]
    html = c.get(f"/g/{gid}").text
    assert evil not in html and "<img src=x" not in html
    meta = " ".join(re.findall(r"<meta[^>]+>|<title>.*?</title>", html))
    assert "Secretsender" not in meta and "Ananya" not in meta
    assert "/static/og/golden.jpg" in meta and c.get("/static/og/golden.jpg").status_code == 200
    assert "script-src 'self';" in c.get("/").headers["content-security-policy"]


def test_cross_site_rate_limit_honeypot(tmp_path):
    c, _ = make(tmp_path, create_limit=2)
    assert c.post("/api/greetings", json=FULL, headers={"origin": "https://evil.example"}).status_code == 403
    assert c.post("/api/greetings", json={**FULL, "website": "spam"}).status_code == 400
    assert [c.post("/api/greetings", json=FULL).status_code for _ in range(3)] == [201, 201, 429]


def test_shortlink_success(tmp_path):
    seen = []

    def ok(req):
        seen.append(req)
        return httpx.Response(200, json={"status": "success", "shortenedUrl": "https://shrinkme.click/AbC1"})

    c, _ = make(tmp_path, ok)
    settings(c)
    d = c.post("/api/greetings", json=FULL).json()
    assert d["short_url"] == "https://shrinkme.click/AbC1" and d["shortlink_status"] == "ok"
    assert seen[0].url.params["url"] == d["url"] and seen[0].url.params["api"] == "SECRETTOKEN"
    assert "SECRETTOKEN" not in c.get("/admin/").text + c.get("/create").text


@pytest.mark.parametrize("response", [
    httpx.Response(200, json={"status": "error", "message": "Invalid API token", "shortenedUrl": ""}),
    httpx.Response(500, text="down"), httpx.Response(200, text="<html>"),
    httpx.Response(200, json={"status": "success", "shortenedUrl": "https://evil.example/x"})])
def test_shortlink_failure_keeps_greeting(tmp_path, response):
    c, _ = make(tmp_path, lambda req: response)
    settings(c)
    r = c.post("/api/greetings", json=FULL)
    d = r.json()
    assert r.status_code == 201 and d["short_url"] is None and d["shortlink_status"] == "unavailable"
    assert c.get(f"/g/{d['id']}").status_code == 200
    assert "SECRETTOKEN" not in c.get("/admin/").text


def test_retry_needs_owner_token(tmp_path):
    state = {"up": False}

    def flaky(req):
        if not state["up"]:
            raise httpx.ConnectError("no")
        return httpx.Response(200, json={"status": "success", "shortenedUrl": "https://shrinkme.click/Z9"})

    c, _ = make(tmp_path, flaky)
    settings(c)
    d = c.post("/api/greetings", json=FULL).json()
    state["up"] = True
    url = f"/api/greetings/{d['id']}/shortlink"
    assert c.post(url, json={"manage_token": "wrong"}).status_code == 403
    assert c.post(url, json={"manage_token": d["manage_token"]}).json()["short_url"].endswith("/Z9")


def test_expired(tmp_path):
    c, s = make(tmp_path)
    gid = c.post("/api/greetings", json=FULL).json()["id"]
    with s.engine.begin() as con:
        con.execute(update(db.greetings).values(expires_at=db.now() - 1))
    assert c.get(f"/g/{gid}").status_code == 410
    assert c.get(f"/api/greetings/{gid}").status_code == 410
    assert c.get("/g/doesnotexist").status_code == 404


def test_admin_security(tmp_path):
    c, _ = make(tmp_path)
    assert "Admin sign in" in c.get("/admin/").text
    assert c.get("/admin/export.csv").status_code == 403
    assert c.post("/admin/action/delete_greeting", data={"id": "x"}).status_code == 403
    c.cookies.set("cm_admin", "9999999999.aa.bb", path="/admin")
    assert "Admin sign in" in c.get("/admin/").text
    c.cookies.clear()
    login(c)
    assert c.post("/admin/action/delete_greeting", data={"id": "x", "csrf": "bad"}).status_code == 403
    c.cookies.clear()
    codes = [c.post("/admin/login", data={"password": "no"}).status_code for _ in range(5)]
    assert codes[-1] == 429


def test_report_delete_themes_analytics(tmp_path):
    c, _ = make(tmp_path)
    d = c.post("/api/greetings", json=FULL).json()
    c.get(f"/g/{d['id']}", headers={"user-agent": "Mozilla/5.0", "referer": "https://web.whatsapp.com/"})
    c.get(f"/g/{d['id']}", headers={"user-agent": "WhatsApp/2.24"})  # preview fetcher is not a view
    assert c.post("/api/reports", json={"greeting": d["url"], "reason": "This is abusive"}).status_code == 201
    assert c.post("/api/reports", json={"greeting": "nothing", "reason": "This is abusive"}).status_code == 404
    token = login(c)
    dash = c.get("/admin/").text
    assert "This is abusive" in dash and "Raw greeting views<b>1</b>" in dash
    csv = c.get("/admin/export.csv").text
    assert "whatsapp" in csv and "testclient" not in csv
    c.post("/admin/action/delete_greeting", data={"csrf": token, "id": d["id"]})
    assert c.get(f"/g/{d['id']}").status_code == 404
    assert "delete_greeting" in c.get("/admin/").text
    c.post("/admin/action/toggle_theme", data={"csrf": token, "id": "golden"})
    assert "golden" not in [t["id"] for t in c.get("/api/themes").json()]
    assert c.post("/api/greetings", json=FULL).status_code == 422


def test_health_and_production_guard(tmp_path, monkeypatch):
    c, _ = make(tmp_path)
    assert c.get("/_christmasly/health").json() == {"ok": True}
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SECRET_KEY", "k" * 32)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError):
        Config()
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@host/db?sslmode=require")
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://x.onrender.com")
    monkeypatch.delenv("PUBLIC_URL", raising=False)
    cfg = Config()
    assert cfg.database_url.startswith("postgresql+psycopg://u:p@host")
    assert cfg.public_url == "https://x.onrender.com"


def test_dashboard_key_is_encrypted_and_not_exported(tmp_path):
    seen = []

    def ok(req):
        seen.append(req.url.params["api"])
        return httpx.Response(200, json={"status": "success", "shortenedUrl": "https://shrinkme.click/AbC1"})

    c, s = make(tmp_path, ok, shrinkme_api_key="", encryption_key=Fernet.generate_key().decode())
    token = settings(c)
    c.post("/admin/action/save_shrinkme_key", data={"csrf": token, "token": "dashboardtoken123"})
    assert "dashboardtoken123" not in s.settings()["shrinkme_key_encrypted"]
    c.post("/admin/action/test_shrinkme", data={"csrf": token})
    assert c.post("/api/greetings", json=FULL).json()["short_url"]
    assert seen == ["dashboardtoken123"] * 2
    export = c.get("/admin/export.json").text
    assert "Ananya" in export
    for secret in ("dashboardtoken123", "shrinkme_key_encrypted", "manage_hash"):
        assert secret not in export
    assert "dashboardtoken123" not in c.get("/admin/").text
    c.post("/admin/action/remove_shrinkme_key", data={"csrf": token})
    assert s.shrinkme_key() == ("", "not set")


@pytest.mark.parametrize("key", ["", "not-a-fernet-key"])
def test_key_not_saved_without_encryption_key(tmp_path, key):
    c, s = make(tmp_path, encryption_key=key)
    token = login(c)
    c.post("/admin/action/save_shrinkme_key", data={"csrf": token, "token": "dashboardtoken123"})
    assert "shrinkme_key_encrypted" not in s.settings()
