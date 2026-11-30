import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

COLUMNS = ("id", "created_at", "name", "email", "company", "position", "phone", "demo", "consent", "src", "lang")
FIELDS = ("name", "email", "company", "position", "phone", "demo", "consent", "src", "lang")

SCHEMA = (
    """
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
    """,
    "CREATE INDEX IF NOT EXISTS registrations_email ON registrations (email)",
    """
    CREATE TABLE IF NOT EXISTS throttle (
        bucket TEXT NOT NULL,
        client TEXT NOT NULL,
        at REAL NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS throttle_lookup ON throttle (bucket, client, at)",
)

THROTTLE_KEEP = 3600


class Storage:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as conn, conn:
            conn.execute("PRAGMA journal_mode=WAL")
            for statement in SCHEMA:
                conn.execute(statement)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10, isolation_level=None)
        conn.row_factory = sqlite3.Row
        return conn

    def add(self, record: dict) -> int:
        created_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        values = [record[f] if f not in ("demo", "consent") else int(record[f]) for f in FIELDS]
        with closing(self._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                found = conn.execute(
                    "SELECT id FROM registrations WHERE email = ? ORDER BY id LIMIT 1", (record["email"],)
                ).fetchone()
                if found:
                    conn.execute(
                        "UPDATE registrations SET " + ", ".join(f"{f} = ?" for f in FIELDS) + " WHERE id = ?",
                        (*values, found["id"]),
                    )
                    row_id = found["id"]
                else:
                    cur = conn.execute(
                        "INSERT INTO registrations (created_at, " + ", ".join(FIELDS) + ") "
                        "VALUES (?" + ", ?" * len(FIELDS) + ")",
                        (created_at, *values),
                    )
                    row_id = cur.lastrowid
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return row_id

    def all(self) -> list[dict]:
        with closing(self._connect()) as conn:
            rows = conn.execute(f"SELECT {', '.join(COLUMNS)} FROM registrations ORDER BY id DESC").fetchall()
        return [dict(row) for row in rows]

    def count(self) -> int:
        with closing(self._connect()) as conn:
            return conn.execute("SELECT COUNT(*) FROM registrations").fetchone()[0]

    def throttled(self, bucket: str, client: str, limit: int, window: int, record: bool = True) -> bool:
        now = time.time()
        with closing(self._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                conn.execute("DELETE FROM throttle WHERE at < ?", (now - THROTTLE_KEEP,))
                used = conn.execute(
                    "SELECT COUNT(*) FROM throttle WHERE bucket = ? AND client = ? AND at >= ?",
                    (bucket, client, now - window),
                ).fetchone()[0]
                blocked = used >= limit
                if record and not blocked:
                    conn.execute("INSERT INTO throttle (bucket, client, at) VALUES (?, ?, ?)", (bucket, client, now))
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return blocked

    def note(self, bucket: str, client: str) -> None:
        with closing(self._connect()) as conn:
            conn.execute("INSERT INTO throttle (bucket, client, at) VALUES (?, ?, ?)", (bucket, client, time.time()))
