import csv
import hmac
import io
import re
from functools import wraps

from flask import Flask, Response, abort, jsonify, render_template_string, request, send_from_directory
from werkzeug.middleware.proxy_fix import ProxyFix

from .config import Settings, load_settings
from .storage import COLUMNS, Storage
from .validation import parse_registration

STATIC_FILES = {"style.css", "app.js"}
RESERVED = {"api", "admin", "healthz"}
SLUG = re.compile(r"^[A-Za-z0-9_-]{1,60}$")

ADMIN_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>Registrations</title>
<style>
:root { --bg:#0a1530; --bg-2:#0f1f42; --bg-3:#152a55; --border:#22396b; --text:#e8f0ff; --muted:#9db0d3; --accent:#19c3c9; --on-accent:#04202a; --radius:0.625rem; }
@media (prefers-color-scheme: light) {
  :root { --bg:#f2f6fc; --bg-2:#ffffff; --bg-3:#e8eff9; --border:#d3deee; --text:#0e1b3a; --muted:#52627f; --accent:#0a8f96; --on-accent:#ffffff; }
}
* { box-sizing: border-box; }
body { margin:0; background:var(--bg); color:var(--text); font:1rem/1.5 system-ui, sans-serif; padding:clamp(1rem,3vw,2rem); }
header { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:1rem; margin-bottom:1rem; }
h1 { margin:0; font-size:clamp(1.25rem,3vw,1.75rem); }
.meta { color:var(--muted); }
.btn { display:inline-block; padding:0.6rem 1rem; border-radius:var(--radius); background:var(--accent); color:var(--on-accent); font-weight:700; text-decoration:none; }
.wrap { overflow-x:auto; border:1px solid var(--border); border-radius:var(--radius); background:var(--bg-2); }
table { border-collapse:collapse; width:100%; }
th, td { padding:0.55rem 0.75rem; text-align:left; border-bottom:1px solid var(--border); vertical-align:top; overflow-wrap:anywhere; }
th { background:var(--bg-3); color:var(--muted); font-size:0.8rem; text-transform:uppercase; letter-spacing:0.06em; white-space:nowrap; }
tr:last-child td { border-bottom:0; }
.empty { padding:1.5rem; color:var(--muted); }
</style>
</head>
<body>
<header>
  <div><h1>Registrations</h1><div class="meta">Total: {{ rows|length }}</div></div>
  <a class="btn" href="/admin/export.csv">Download CSV</a>
</header>
{% if rows %}
<div class="wrap"><table>
<thead><tr>{% for c in columns %}<th>{{ c }}</th>{% endfor %}</tr></thead>
<tbody>
{% for r in rows %}<tr>{% for c in columns %}<td>{{ r[c] }}</td>{% endfor %}</tr>
{% endfor %}
</tbody></table></div>
{% else %}
<div class="wrap"><div class="empty">No registrations yet.</div></div>
{% endif %}
</body>
</html>
"""


def csv_safe(value) -> str:
    text = "" if value is None else str(value)
    if text and text[0] in "=+-@\t\r":
        return "'" + text
    return text


def create_app(settings: Settings | None = None) -> Flask:
    settings = settings or load_settings()
    if not settings.admin_password:
        raise RuntimeError("ADMIN_PASSWORD is not set")

    app = Flask(__name__)
    if settings.trust_proxy:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
    storage = Storage(settings.db_path)

    def authorized() -> bool:
        auth = request.authorization
        if not auth or auth.type != "basic":
            return False
        user_ok = hmac.compare_digest(auth.username or "", settings.admin_user)
        pass_ok = hmac.compare_digest(auth.password or "", settings.admin_password)
        return user_ok and pass_ok

    def admin_only(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if not authorized():
                return Response(
                    "Authentication required",
                    401,
                    {"WWW-Authenticate": 'Basic realm="Registrations", charset="UTF-8"'},
                )
            return view(*args, **kwargs)

        return wrapper

    @app.after_request
    def secure(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("X-Frame-Options", "DENY")
        if request.path.startswith("/admin") or request.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/healthz")
    def healthz():
        return jsonify(status="ok")

    @app.get("/")
    def index():
        return send_from_directory(settings.web_dir, "index.html", max_age=0)

    @app.get("/<path:slug>")
    def landing(slug: str):
        if slug in STATIC_FILES:
            return send_from_directory(settings.web_dir, slug, max_age=300)
        if not SLUG.match(slug.rstrip("/")) or slug.rstrip("/").lower() in RESERVED:
            abort(404)
        return send_from_directory(settings.web_dir, "index.html", max_age=0)

    @app.post("/api/register")
    def register():
        record, errors = parse_registration(request.get_json(silent=True))
        if errors:
            return jsonify(ok=False, errors=errors), 400
        storage.add(record)
        return jsonify(ok=True), 201

    @app.get("/admin")
    @app.get("/admin/")
    @admin_only
    def admin():
        return render_template_string(ADMIN_PAGE, rows=storage.all(), columns=COLUMNS)

    @app.get("/admin/export.csv")
    @admin_only
    def export_csv():
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(COLUMNS)
        for row in storage.all():
            writer.writerow([csv_safe(row[c]) for c in COLUMNS])
        body = "﻿" + buffer.getvalue()
        return Response(
            body,
            mimetype="text/csv",
            headers={"Content-Disposition": 'attachment; filename="registrations.csv"'},
        )

    return app
