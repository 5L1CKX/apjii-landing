import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
OUT = ROOT / "docs"


def build() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(WEB, OUT)
    page = OUT / "index.html"
    html = page.read_text(encoding="utf-8")
    html = re.sub(r'(<meta name="form-mode" content=")live(">)', r"\1demo\2", html)
    page.write_text(html, encoding="utf-8")
    (OUT / ".nojekyll").write_text("", encoding="utf-8")


if __name__ == "__main__":
    build()
    print(f"preview built in {OUT}")
