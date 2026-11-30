import csv
import hashlib
import hmac
import io
import re
import secrets
from functools import wraps
from urllib.parse import urlsplit

from flask import Flask, Response, abort, jsonify, render_template_string, request, send_from_directory
from werkzeug.middleware.proxy_fix import ProxyFix

from .config import Settings, load_settings
from .storage import COLUMNS, Storage
from .validation import is_bot, parse_registration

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
<style nonce="{{ nonce }}">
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


SITE_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "connect-src 'self'; font-src 'self'; form-action 'self'; frame-ancestors 'none'; "
    "base-uri 'none'; object-src 'none'"
)
ADMIN_CSP = (
    "default-src 'none'; style-src 'nonce-{nonce}'; img-src 'self'; form-action 'none'; "
    "frame-ancestors 'none'; base-uri 'none'"
)


def create_app(settings: Settings | None = None) -> Flask:
    settings = settings or load_settings()
    if not settings.admin_password:
        raise RuntimeError("ADMIN_PASSWORD is not set")

    app = Flask(__name__)
    if settings.trust_proxy:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
    storage = Storage(settings.db_path)
    client_salt = hashlib.sha256(("throttle:" + settings.admin_password).encode()).digest()

    def client_id() -> str:
        address = request.remote_addr or "unknown"
        return hmac.new(client_salt, address.encode(), hashlib.sha256).hexdigest()[:32]

    def same_origin() -> bool:
        origin = request.headers.get("Origin")
        if not origin:
            return True
        return urlsplit(origin).netloc.lower() == request.host.lower()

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
            client = client_id()
            if storage.throttled("admin-fail", client, settings.admin_fail_limit, settings.admin_fail_window, record=False):
                return Response("Too many attempts, try again later", 429, {"Retry-After": str(settings.admin_fail_window)})
            if not authorized():
                if request.authorization:
                    storage.note("admin-fail", client)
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
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
        response.headers.setdefault("Content-Security-Policy", SITE_CSP)
        if request.is_secure:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        if request.path.startswith("/admin") or request.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Robots-Tag"] = "noindex, nofollow"
        return response

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(405)
    @app.errorhandler(413)
    @app.errorhandler(429)
    def http_error(error):
        if request.path.startswith("/api"):
            return jsonify(ok=False, error=error.name), error.code
        return Response(error.name, error.code, mimetype="text/plain")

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
        if not same_origin():
            abort(403)
        if not request.is_json:
            return jsonify(ok=False, errors=["body"]), 415
        if storage.throttled("register", client_id(), settings.register_limit, settings.register_window):
            return jsonify(ok=False, error="Too Many Requests"), 429, {"Retry-After": str(settings.register_window)}
        payload = request.get_json(silent=True)
        if is_bot(payload):
            return jsonify(ok=True), 201
        record, errors = parse_registration(payload)
        if errors:
            return jsonify(ok=False, errors=errors), 400
        storage.add(record)
        return jsonify(ok=True), 201

    @app.get("/admin")
    @app.get("/admin/")
    @admin_only
    def admin():
        nonce = secrets.token_urlsafe(16)
        response = Response(render_template_string(ADMIN_PAGE, rows=storage.all(), columns=COLUMNS, nonce=nonce))
        response.headers["Content-Security-Policy"] = ADMIN_CSP.format(nonce=nonce)
        return response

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
