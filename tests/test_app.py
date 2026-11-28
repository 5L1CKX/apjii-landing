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
    ],
)
def test_register_validation(client, patch, field):
    res = client.post("/api/register", json={**GOOD, **patch})
    assert res.status_code == 400
    assert field in res.get_json()["errors"]


def test_register_rejects_non_json(client):
    assert client.post("/api/register", data="x", content_type="text/plain").status_code == 400


def test_source_is_sanitized_and_defaults(client):
    client.post("/api/register", json={**GOOD, "src": "<b>Ap JII</b>"})
    client.post("/api/register", json={**GOOD, "src": None})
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
