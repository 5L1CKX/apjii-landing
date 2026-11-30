import base64
import csv
import io
import sqlite3

import pytest

from app.config import ROOT, Settings
from app.main import create_app

GOOD = {
    "name": "Budi Santoso",
    "email": "budi@example.co.id",
    "company": "PT Contoh",
    "position": "CTO",
    "phone": "+62 812 0000 0000",
    "demo": True,
    "consent": True,
    "src": "apjii",
    "lang": "id",
}


@pytest.fixture
def app(tmp_path):
    settings = Settings(
        admin_user="boss",
        admin_password="s3cret",
        data_dir=tmp_path,
        web_dir=ROOT / "web",
        trust_proxy=False,
    )
    return create_app(settings)


@pytest.fixture
def client(app):
    return app.test_client()


def basic(user, password):
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def test_refuses_to_start_without_password(tmp_path):
    settings = Settings("admin", "", tmp_path, ROOT / "web", False)
    with pytest.raises(RuntimeError):
        create_app(settings)


@pytest.mark.parametrize("path", ["/", "/apjii", "/webinar", "/demo"])
def test_form_pages(client, path):
    res = client.get(path)
    assert res.status_code == 200
    assert b'id="reg"' in res.data
    assert b'content="live"' in res.data


def test_static_files(client):
    assert client.get("/style.css").status_code == 200
    assert client.get("/app.js").status_code == 200


@pytest.mark.parametrize("path", ["/api", "/api/x", "/admin/x", "/a/b", "/index.html.bak"])
def test_unknown_paths_404(client, path):
    assert client.get(path).status_code == 404


def test_healthz(client):
    assert client.get("/healthz").get_json() == {"status": "ok"}


def test_register_stores_record(client, app, tmp_path):
    res = client.post("/api/register", json=GOOD)
    assert res.status_code == 201
    conn = sqlite3.connect(tmp_path / "registrations.sqlite3")
    row = conn.execute("SELECT name, email, demo, consent, src, lang FROM registrations").fetchone()
    assert row == ("Budi Santoso", "budi@example.co.id", 1, 1, "apjii", "id")


@pytest.mark.parametrize(
    "patch,field",
    [
        ({"name": "  "}, "name"),
        ({"email": "not-an-email"}, "email"),
        ({"email": "a@b"}, "email"),
        ({"consent": False}, "consent"),
        ({"consent": "true"}, "consent"),
        ({"email": "x<script>@evil.com"}, "email"),
        ({"email": "a@b.c"}, "email"),
        ({"phone": "<b>123456</b>"}, "phone"),
        ({"phone": "12"}, "phone"),
    ],
)
def test_register_validation(client, patch, field):
    res = client.post("/api/register", json={**GOOD, **patch})
    assert res.status_code == 400
    assert field in res.get_json()["errors"]


def test_register_rejects_non_json(client):
    assert client.post("/api/register", data="x", content_type="text/plain").status_code == 415
    assert client.post("/api/register", data="x", content_type="application/json").status_code == 400


def test_source_is_sanitized_and_defaults(client):
    client.post("/api/register", json={**GOOD, "src": "<b>Ap JII</b>"})
    client.post("/api/register", json={**GOOD, "email": "other@example.co.id", "src": None})
    res = client.get("/admin/export.csv", headers=basic("boss", "s3cret"))
    rows = list(csv.DictReader(io.StringIO(res.data.decode("utf-8-sig"))))
    assert {r["src"] for r in rows} == {"bapjiib", "direct"}


def test_admin_requires_auth(client):
    assert client.get("/admin").status_code == 401
    assert client.get("/admin/export.csv").status_code == 401
    assert client.get("/admin", headers=basic("boss", "wrong")).status_code == 401
    assert client.get("/admin", headers=basic("x", "s3cret")).status_code == 401
    assert client.get("/admin", headers=basic("boss", "s3cret")).status_code == 200


def test_admin_escapes_html(client):
    client.post("/api/register", json={**GOOD, "name": "<script>alert(1)</script>"})
    res = client.get("/admin", headers=basic("boss", "s3cret"))
    assert b"<script>alert(1)</script>" not in res.data
    assert b"&lt;script&gt;" in res.data


def test_csv_export_and_formula_guard(client):
    client.post("/api/register", json={**GOOD, "name": "=HYPERLINK(1)"})
    res = client.get("/admin/export.csv", headers=basic("boss", "s3cret"))
    assert res.mimetype == "text/csv"
    rows = list(csv.DictReader(io.StringIO(res.data.decode("utf-8-sig"))))
    assert rows[0]["name"] == "'=HYPERLINK(1)"
    assert rows[0]["email"] == "budi@example.co.id"
    assert rows[0]["demo"] == "1"


def make_app(tmp_path, **overrides):
    settings = Settings(
        admin_user="boss",
        admin_password="s3cret",
        data_dir=tmp_path,
        web_dir=ROOT / "web",
        trust_proxy=False,
        **overrides,
    )
    return create_app(settings)


def rows(tmp_path):
    conn = sqlite3.connect(tmp_path / "registrations.sqlite3")
    conn.row_factory = sqlite3.Row
    return [dict(r) for r in conn.execute("SELECT * FROM registrations ORDER BY id")]


def test_sql_injection_is_stored_as_text(client, tmp_path):
    evil = "x'); DROP TABLE registrations; --"
    assert client.post("/api/register", json={**GOOD, "name": evil, "company": "' OR 1=1 --"}).status_code == 201
    stored = rows(tmp_path)
    assert stored[0]["name"] == evil
    assert stored[0]["company"] == "' OR 1=1 --"


def test_control_and_bidi_chars_removed(client, tmp_path):
    client.post("/api/register", json={**GOOD, "name": "Bu\u0000di\u202e \r\nSan\ttoso\u200b"})
    assert rows(tmp_path)[0]["name"] == "Bu di San toso"


def test_honeypot_accepts_but_drops(client, tmp_path):
    res = client.post("/api/register", json={**GOOD, "website": "http://spam.example"})
    assert res.status_code == 201
    assert rows(tmp_path) == []


def test_same_email_updates_instead_of_duplicate(client, tmp_path):
    client.post("/api/register", json=GOOD)
    client.post("/api/register", json={**GOOD, "email": "BUDI@Example.co.id", "company": "New Co", "demo": False})
    stored = rows(tmp_path)
    assert len(stored) == 1
    assert stored[0]["email"] == "budi@example.co.id"
    assert stored[0]["company"] == "New Co"
    assert stored[0]["demo"] == 0


def test_register_rate_limit(tmp_path):
    client = make_app(tmp_path, register_limit=3, register_window=600).test_client()
    codes = [client.post("/api/register", json={**GOOD, "email": f"u{i}@example.com"}).status_code for i in range(4)]
    assert codes == [201, 201, 201, 429]
    assert len(rows(tmp_path)) == 3


def test_admin_bruteforce_lockout(tmp_path):
    client = make_app(tmp_path, admin_fail_limit=3, admin_fail_window=900).test_client()
    assert client.get("/admin").status_code == 401
    for _ in range(3):
        assert client.get("/admin", headers=basic("boss", "guess")).status_code == 401
    assert client.get("/admin", headers=basic("boss", "s3cret")).status_code == 429


def test_cross_origin_post_rejected(client, tmp_path):
    res = client.post("/api/register", json=GOOD, headers={"Origin": "https://evil.example"})
    assert res.status_code == 403
    assert rows(tmp_path) == []
    ok = client.post("/api/register", json=GOOD, headers={"Origin": "http://localhost"})
    assert ok.status_code == 201


def test_oversized_body(client):
    res = client.post("/api/register", json={**GOOD, "name": "x" * 20000})
    assert res.status_code == 413
    assert res.get_json()["ok"] is False


def test_security_headers(client):
    res = client.get("/apjii")
    csp = res.headers["Content-Security-Policy"]
    assert "script-src 'self'" in csp and "frame-ancestors 'none'" in csp and "unsafe-inline" not in csp
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["X-Frame-Options"] == "DENY"
    assert "Strict-Transport-Security" not in res.headers
    secure = client.get("/apjii", base_url="https://localhost")
    assert "max-age=" in secure.headers["Strict-Transport-Security"]


def test_admin_uses_nonce(client):
    res = client.get("/admin", headers=basic("boss", "s3cret"))
    csp = res.headers["Content-Security-Policy"]
    nonce = csp.split("'nonce-")[1].split("'")[0]
    assert f'<style nonce="{nonce}">'.encode() in res.data
    assert "script-src" not in csp
    assert res.headers["Cache-Control"] == "no-store"
