import re
import unicodedata

EMAIL = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}"
    r"@(?=.{4,190}$)[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*\.[A-Za-z]{2,24}$"
)
PHONE = re.compile(r"^\+?[0-9 ().-]{5,40}$")
SOURCE = re.compile(r"[^a-z0-9_.-]+")

LIMITS = {"name": 120, "email": 200, "company": 200, "position": 200, "phone": 40}
LANGS = ("en", "id")
HONEYPOT = "website"


def clean_text(value, limit: int) -> str:
    if not isinstance(value, str):
        return ""
    visible = "".join(ch if not unicodedata.category(ch).startswith("C") else " " for ch in value)
    return " ".join(visible.split())[:limit]


def clean_source(value) -> str:
    if not isinstance(value, str):
        return "direct"
    cleaned = SOURCE.sub("", value.strip().lower())[:60]
    return cleaned or "direct"


def is_bot(payload) -> bool:
    return isinstance(payload, dict) and bool(clean_text(payload.get(HONEYPOT), 200))


def valid_phone(phone: str) -> bool:
    if not phone:
        return True
    return bool(PHONE.match(phone)) and sum(ch.isdigit() for ch in phone) >= 6


def parse_registration(payload) -> tuple[dict | None, list[str]]:
    if not isinstance(payload, dict):
        return None, ["body"]
    record = {key: clean_text(payload.get(key), limit) for key, limit in LIMITS.items()}
    record["email"] = record["email"].lower()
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
    if not valid_phone(record["phone"]):
        errors.append("phone")
    if not record["consent"]:
        errors.append("consent")
    if errors:
        return None, errors
    return record, []
