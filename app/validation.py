import re

EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")
SOURCE = re.compile(r"[^a-z0-9_.-]+")

LIMITS = {"name": 120, "email": 200, "company": 200, "position": 200, "phone": 40}
LANGS = ("en", "id")


def clean_text(value, limit: int) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(value.split())[:limit]


def clean_source(value) -> str:
    if not isinstance(value, str):
        return "direct"
    cleaned = SOURCE.sub("", value.strip().lower())[:60]
    return cleaned or "direct"


def parse_registration(payload) -> tuple[dict | None, list[str]]:
    if not isinstance(payload, dict):
        return None, ["body"]
    record = {key: clean_text(payload.get(key), limit) for key, limit in LIMITS.items()}
    record["demo"] = payload.get("demo") is True
    record["consent"] = payload.get("consent") is True
    record["src"] = clean_source(payload.get("src"))
    lang = payload.get("lang")
    record["lang"] = lang if lang in LANGS else "en"

    errors = []
    if not record["name"]:
        errors.append("name")
    if not EMAIL.match(record["email"]):
        errors.append("email")
    if not record["consent"]:
        errors.append("consent")
    if errors:
        return None, errors
    return record, []
