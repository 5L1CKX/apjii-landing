import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def resolve_dir(value: str, default: Path) -> Path:
    if not value:
        return default
    path = Path(value)
    return path if path.is_absolute() else ROOT / path


@dataclass(frozen=True)
class Settings:
    admin_user: str
    admin_password: str
    data_dir: Path
    web_dir: Path
    trust_proxy: bool
    register_limit: int = 60
    register_window: int = 600
    admin_fail_limit: int = 10
    admin_fail_window: int = 900

    @property
    def db_path(self) -> Path:
        return self.data_dir / "registrations.sqlite3"


def env_int(name: str, default: int) -> int:
    value = os.environ.get(name, "").strip()
    return int(value) if value.isdigit() and int(value) > 0 else default


def load_settings() -> Settings:
    return Settings(
        admin_user=os.environ.get("ADMIN_USER", "admin"),
        admin_password=os.environ.get("ADMIN_PASSWORD", ""),
        data_dir=resolve_dir(os.environ.get("DATA_DIR", ""), ROOT / "data"),
        web_dir=resolve_dir(os.environ.get("WEB_DIR", ""), ROOT / "web"),
        trust_proxy=os.environ.get("TRUST_PROXY", "1") not in ("0", "false", "no", ""),
        register_limit=env_int("REGISTER_LIMIT", 60),
        register_window=env_int("REGISTER_WINDOW", 600),
        admin_fail_limit=env_int("ADMIN_FAIL_LIMIT", 10),
        admin_fail_window=env_int("ADMIN_FAIL_WINDOW", 900),
    )
