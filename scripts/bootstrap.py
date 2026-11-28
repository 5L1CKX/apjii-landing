import os
import secrets
import socket
import subprocess
import sys
import threading
import time
import venv
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV = ROOT / ".venv"
ENV_FILE = ROOT / ".env"
ENV_EXAMPLE = ROOT / ".env.example"


def venv_python() -> Path:
    sub = "Scripts/python.exe" if os.name == "nt" else "bin/python"
    return VENV / sub


def ensure_venv() -> Path:
    python = venv_python()
    if not python.exists():
        print("Creating virtual environment")
        venv.EnvBuilder(with_pip=True).create(VENV)
    stamp = VENV / ".installed"
    reqs = ROOT / "requirements.txt"
    if not stamp.exists() or stamp.stat().st_mtime < reqs.stat().st_mtime:
        print("Installing dependencies")
        subprocess.check_call([str(python), "-m", "pip", "install", "-q", "-r", str(reqs)])
        stamp.touch()
    return python


def read_env(path: Path) -> dict:
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip()
    return values


def ensure_env() -> dict:
    if not ENV_FILE.exists():
        ENV_FILE.write_text(ENV_EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
        print("Created .env from .env.example")
    values = read_env(ENV_FILE)
    if not values.get("ADMIN_PASSWORD"):
        password = secrets.token_urlsafe(12)
        text = ENV_FILE.read_text(encoding="utf-8")
        lines = [f"ADMIN_PASSWORD={password}" if l.startswith("ADMIN_PASSWORD=") else l for l in text.splitlines()]
        if not any(l.startswith("ADMIN_PASSWORD=") for l in lines):
            lines.append(f"ADMIN_PASSWORD={password}")
        ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
        values["ADMIN_PASSWORD"] = password
        print(f"Generated admin password: {password}")
    return values


def open_when_ready(port: int) -> None:
    url = f"http://127.0.0.1:{port}/"
    for _ in range(60):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                break
        except OSError:
            time.sleep(0.5)
    else:
        print(f"Server did not respond, open {url} manually")
        return
    try:
        if not webbrowser.open(url):
            raise RuntimeError
    except Exception:
        print(f"Open {url} in your browser")


def main() -> int:
    python = ensure_venv()
    values = ensure_env()
    env = {**os.environ, **values, "PYTHONPATH": str(ROOT)}
    port = int(env.get("PORT", env.get("HOST_PORT", "8000")))
    env["PORT"] = str(port)
    print(f"Landing: http://127.0.0.1:{port}/   Admin: http://127.0.0.1:{port}/admin (user {values.get('ADMIN_USER', 'admin')})")
    threading.Thread(target=open_when_ready, args=(port,), daemon=True).start()
    try:
        return subprocess.call([str(python), "-m", "app.serve"], cwd=ROOT, env=env)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
