import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

COLUMNS = ("id", "created_at", "name", "email", "company", "position", "phone", "demo", "consent", "src", "lang")

SCHEMA = """
CREATE TABLE IF NOT EXISTS registrations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    company TEXT NOT NULL DEFAULT '',
    position TEXT NOT NULL DEFAULT '',
    phone TEXT NOT NULL DEFAULT '',
    demo INTEGER NOT NULL DEFAULT 0,
    consent INTEGER NOT NULL DEFAULT 0,
    src TEXT NOT NULL DEFAULT 'direct',
    lang TEXT NOT NULL DEFAULT 'en'
)
"""


class Storage:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def add(self, record: dict) -> int:
        created_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        with closing(self._connect()) as conn, conn:
            cur = conn.execute(
                "INSERT INTO registrations (created_at, name, email, company, position, phone, demo, consent, src, lang) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    created_at,
                    record["name"],
                    record["email"],
                    record["company"],
                    record["position"],
                    record["phone"],
                    int(record["demo"]),
                    int(record["consent"]),
                    record["src"],
                    record["lang"],
                ),
            )
            return cur.lastrowid

    def all(self) -> list[dict]:
        with closing(self._connect()) as conn:
            rows = conn.execute(f"SELECT {', '.join(COLUMNS)} FROM registrations ORDER BY id DESC").fetchall()
        return [dict(row) for row in rows]

    def count(self) -> int:
        with closing(self._connect()) as conn:
            return conn.execute("SELECT COUNT(*) FROM registrations").fetchone()[0]
