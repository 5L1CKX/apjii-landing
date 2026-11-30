# Versioning

Semantic Versioning 2.0.0, tags look like `v1.2.3` and are annotated.

- MAJOR: incompatible changes (new required variables, changed data schema, removed behaviour).
- MINOR: new backward compatible features.
- PATCH: bug fixes.

The same number is used in the git tag, the image tag in `docker-compose.yml` and in the archive name produced by `deliver.*`.

## Releases

### v1.2.0

- The live page (`web/`) is the registration form only: the hero and the "What the webinar covers" block are removed in both languages.
- No promised invitation: the thank-you text is "You are registered for the webinar." / "Anda sudah terdaftar untuk webinar ini.", the consent text no longer mentions sending an invitation and has no placeholder note.
- `docs/` (GitHub Pages) keeps the v1.1.0 page with the webinar block.
- Backend, data schema and `.env` are unchanged, the update is the image tag only.

### v1.1.0

- Anti-spam: hidden honeypot field and per-IP limit on registrations.
- `/admin` locks an IP after too many wrong passwords.
- `/api/register` accepts only JSON from the same origin.
- Strict Content-Security-Policy, HSTS on HTTPS and other security headers; nonce for the admin styles.
- Control and invisible characters are removed from fields, stricter email and phone checks (also in the browser).
- Same email does not create a second row, it updates the first one.
- New optional variables `REGISTER_LIMIT`, `REGISTER_WINDOW`, `ADMIN_FAIL_LIMIT`, `ADMIN_FAIL_WINDOW`. Existing `.env` and data keep working.

### v1.0.0

- Registration page in English and Indonesian, demo mode for the preview.
- Flask backend with SQLite storage, admin page under Basic auth and CSV export.
- Docker image and compose file, `start.*` for local runs, `deliver.*` for the archive.
- QR code for `https://go.nasctech.com/apjii`.
