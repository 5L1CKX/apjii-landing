# apjii-landing

Registration page for the nasctech webinar that follows the APJII Open Policy Meeting (Jakarta, 01.12.2026). The QR code on the banner and brochures points to `https://go.nasctech.com/apjii`. The page collects contacts: name, email, company, position, phone, consent, and a "interested in a demo" flag. A small admin page shows the list and exports CSV.

The page is in English and Indonesian (switch in the header), dark and light theme, built for phones first.

Since v1.2.0 the live page is only the registration form: no block about the webinar program and no promised invitation email. Nothing sends emails, after the form the visitor sees a short "you are registered" message. The full version with the webinar block (placeholders until RB approves the texts) stays on GitHub Pages, see "Preview in demo mode".

## What is in the repo

| Path | What it is |
|---|---|
| `web/` | The page itself: `index.html`, `style.css`, `app.js`. Plain static files, no build step. |
| `app/` | Flask backend: form intake, SQLite, admin page, CSV export. |
| `docs/` | The v1.1.0 page with the webinar block, in demo mode (the form sends nothing). Served by GitHub Pages. Kept as is, not rebuilt from `web/`. |
| `qr/` | `apjii-qr.svg` (vector, for print) and `apjii-qr.png` (2035 px). |
| `scripts/` | `make_qr.py`, `build_preview.py`, `bootstrap.py`, `deliver.py`. |
| `tests/` | pytest suite for the backend. |
| `Dockerfile`, `docker-compose.yml`, `.env.example` | Deployment. |

## Quick start (local)

Python 3.10 or newer is required. The scripts create `.venv`, install dependencies, create `.env` from `.env.example` (with a generated admin password, printed once and saved in `.env`), start the server and open the browser.

Windows:

```
start.bat
```

macOS:

```
./start.sh
```

Ubuntu / Linux:

```
./start.sh
```

If the file is not executable, run `chmod +x start.sh deliver.sh` first. On macOS and Ubuntu install Python 3 with `brew install python` or `sudo apt install python3 python3-venv`.

Default address is `http://127.0.0.1:8000/`, admin is `http://127.0.0.1:8000/admin`. The port comes from `PORT` or `HOST_PORT` in `.env`.

Tests:

```
python -m venv .venv
.venv/bin/pip install -r requirements-test.txt     # Windows: .venv\Scripts\pip
.venv/bin/python -m pytest                         # Windows: .venv\Scripts\python -m pytest
```

## Deploy for support (Docker, go.nasctech.com)

What the support team needs:

1. A host with Docker and a reverse proxy that terminates HTTPS for `go.nasctech.com` (DNS record and certificate are on your side).
2. This repository at the `v1.2.0` tag.

Steps:

```
cp .env.example .env
# edit .env: set ADMIN_PASSWORD (a long random value), optionally ADMIN_USER
docker compose up -d --build
```

Or without compose:

```
docker build -t apjii-landing:1.1.0 .
docker run -d --name apjii-landing --restart unless-stopped \
  --env-file .env -e DATA_DIR=/data -p 127.0.0.1:8000:8000 \
  -v apjii-landing-data:/data apjii-landing:1.1.0
```

Image: based on `python:3.12-slim`, runs as a non-root user, serves with gunicorn (2 workers).

Port: the container listens on `8000` (`PORT`). Compose binds it to `127.0.0.1:${HOST_PORT:-8000}`, so only the reverse proxy on the same host can reach it.

Variables:

| Variable | Required | Meaning |
|---|---|---|
| `ADMIN_PASSWORD` | yes | Password for `/admin`. The app refuses to start without it. |
| `ADMIN_USER` | no | Login for `/admin`, default `admin`. |
| `DATA_DIR` | no | Where the SQLite file lives. In the image it is `/data`. A relative value is resolved from the project root. |
| `PORT` | no | Listening port inside the container, default `8000`. |
| `TRUST_PROXY` | no | `1` (default) trusts one proxy hop for `X-Forwarded-*`. Set `0` if the container is exposed directly. |
| `HOST_PORT` | no | Only for compose: host port on `127.0.0.1`. |
| `REGISTER_LIMIT` / `REGISTER_WINDOW` | no | How many registrations one IP can send per window in seconds. Default 60 per 600. Kept high on purpose: at the event many phones come from one Wi-Fi and one public IP. |
| `ADMIN_FAIL_LIMIT` / `ADMIN_FAIL_WINDOW` | no | Wrong `/admin` passwords allowed from one IP per window in seconds before it is locked with 429. Default 10 per 900. |

Data volume: `/data` holds `registrations.sqlite3`. Keep it on a named volume or a bind mount and include it in backups. Without the volume the registrations are lost when the container is recreated.

Reverse proxy: pass everything to `http://127.0.0.1:8000`, forward `Host`, `X-Forwarded-For`, `X-Forwarded-Proto`. Example for nginx:

```
server {
    server_name go.nasctech.com;
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

URLs:

- `/` and `/apjii` show the form. Any other single-segment path (for example `/webinar`, `/demo`) shows it too, and that path is saved as the source of the registration.
- `/admin` is the list (HTTP Basic auth). `/admin/export.csv` is the CSV download.
- `/healthz` returns `{"status":"ok"}`, used by the container health check.

Check after deploy: open `https://go.nasctech.com/apjii`, submit a test registration, open `/admin`, download the CSV, then delete the test row (see below).

Deleting a test row:

```
docker compose exec landing python -c "import sqlite3;c=sqlite3.connect('/data/registrations.sqlite3');c.execute('DELETE FROM registrations WHERE email=?',('test@example.com',));c.commit()"
```

Registrations store personal data. The IP address is not stored in the registrations. For rate limits the app keeps a keyed hash of the IP (not the IP itself) in the `throttle` table for one hour, then deletes it. Access to `/admin` and the volume should be limited to the people who handle the invitations.

## Security

What the backend does against the usual attacks:

- SQL injection: every query is parameterized, column names come only from constants. A value like `'); DROP TABLE ...` is stored as plain text.
- XSS: the page fills texts through `textContent`, the admin table is rendered by Jinja with autoescape. The site sends a strict `Content-Security-Policy` (only own scripts and styles, no inline code); the admin page allows only its own style block via a per-request nonce and no scripts at all.
- CSRF and posts from other sites: `/api/register` accepts only `application/json` (a plain HTML form from another site cannot send it, so it gets 415) and rejects a foreign `Origin` with 403.
- Spam bots: a hidden honeypot field `website`. If it is filled, the server answers 201 and stores nothing, so the bot does not learn it was caught. Plus a per-IP limit (see `REGISTER_LIMIT`).
- Password guessing on `/admin`: after `ADMIN_FAIL_LIMIT` wrong passwords from one IP the admin is closed for that IP for `ADMIN_FAIL_WINDOW` seconds, even with the right password. Password check runs in constant time.
- Junk in fields: control and invisible characters (null bytes, RTL override, zero-width) are removed, whitespace is collapsed, length is cut. Email and phone are checked by format on both sides, email is stored lowercase.
- Duplicates: the same email registered again updates its row instead of adding a second one. The answer is the same either way, so the form does not reveal who is already registered.
- CSV export: cells starting with `= + - @` get an apostrophe, so Excel does not run them as formulas.
- Other headers: `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, HSTS on HTTPS, `no-store` and `noindex` on `/api` and `/admin`.
- Request body is limited to 16 KB, unknown paths are 404, files outside `web/` are never served.

HTTPS itself is on the reverse proxy. Basic auth over plain HTTP sends the password in clear text, so `/admin` must be opened only through `https://`.

## How the data flows

```
phone scans QR
  -> https://go.nasctech.com/apjii
  -> reverse proxy -> container :8000
  -> app/main.py  GET /apjii  returns web/index.html  (also web/style.css, web/app.js)

web/app.js in the browser
  - takes the source from ?src= or from the path ("apjii"; "direct" for the root)
  - checks name, email and phone format and consent
  - sends the hidden honeypot field "website" (empty for people)
  - POST /api/register  (JSON)

app/main.py  POST /api/register
  -> Origin check, JSON only, per-IP limit (app/storage.py, table throttle)
  -> honeypot filled: answer 201, store nothing
  -> app/validation.py  removes control chars, trims and limits fields, checks email and phone, requires name, email, consent
  -> app/storage.py     INSERT, or UPDATE of the row with the same email, in DATA_DIR/registrations.sqlite3

organizer opens /admin (Basic auth, ADMIN_USER / ADMIN_PASSWORD from the environment)
  -> app/storage.py reads all rows
  -> HTML table, or /admin/export.csv (UTF-8 with BOM for Excel; cells starting with = + - @ are prefixed with an apostrophe)
```

Config is read once in `app/config.py` from environment variables. Paths in it are resolved from the project root, not from the current directory.

## Preview in demo mode

`docs/` is the v1.1.0 page with `<meta name="form-mode" content="demo">`: the form validates, shows "thank you" and sends nothing. The source from the path or `?src=` goes to the hidden `src` field but is not stored anywhere.

GitHub Pages serves it from `main`, folder `/docs`: https://5l1ckx.github.io/apjii-landing/. Since v1.2.0 `docs/` intentionally differs from `web/`: Pages keeps the full version with the webinar block, `go.nasctech.com` gets the form only. Do not run `scripts/build_preview.py` while both versions are needed, it overwrites `docs/` with the current `web/`.

To look at it locally without the backend, open `docs/index.html` in a browser or run `python -m http.server -d docs 8080`.

## QR code

`qr/apjii-qr.svg` and `qr/apjii-qr.png` encode exactly `https://go.nasctech.com/apjii`. Error correction Q, version 3 (29x29 modules), quiet zone of 4 modules, black modules on white, no logo in the middle. PNG is 2035x2035 px (7 px per module).

To regenerate (for example if the address changes):

```
pip install -r requirements-dev.txt
python scripts/make_qr.py                      # default address
python scripts/make_qr.py https://example.com  # another address
```

Print the SVG. Keep the white border: do not crop the quiet zone. Do not print smaller than 3 cm on the side (checked at that size), and test a printed proof with two phones before the whole run.

## Handing the project over

`deliver.bat` (Windows) or `./deliver.sh` (macOS, Linux) packs the working folder into `apjii-landing-vX.Y.Z.zip` next to it. The archive includes `.env` if it exists, so treat it as a secret. `.git`, `.venv`, `__pycache__` and tool folders are left out.

## Versions

See `VERSIONING.md`.
