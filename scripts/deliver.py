import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALWAYS_SKIP = {".git", ".venv", ".venv-gpu", "venv", "node_modules", "__pycache__", ".pytest_cache"}
BEGIN = "# --- claude-artifacts: begin ---"
END = "# --- claude-artifacts: end ---"


def marked_names() -> set:
    gitignore = ROOT / ".gitignore"
    if not gitignore.exists():
        return set()
    names, inside = set(), False
    for line in gitignore.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line == BEGIN:
            inside = True
        elif line == END:
            inside = False
        elif inside and line and not line.startswith("#"):
            names.add(line.strip("/"))
    return names


def version() -> str:
    text = (ROOT / "VERSIONING.md").read_text(encoding="utf-8") if (ROOT / "VERSIONING.md").exists() else ""
    found = re.findall(r"v(\d+\.\d+\.\d+)", text)
    return found[-1] if found else "dev"


def main() -> int:
    skip = ALWAYS_SKIP | marked_names()
    target = ROOT.parent / f"{ROOT.name}-v{version()}.zip"
    count = 0
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(ROOT.rglob("*")):
            rel = path.relative_to(ROOT)
            if any(part in skip for part in rel.parts) or not path.is_file():
                continue
            arcname = (Path(ROOT.name) / rel).as_posix()
            if path.suffix == ".sh":
                archive.writestr(arcname, path.read_bytes().replace(bytes([13, 10]), bytes([10])))
            elif path.suffix == ".bat":
                data = path.read_bytes().replace(bytes([13, 10]), bytes([10]))
                archive.writestr(arcname, data.replace(bytes([10]), bytes([13, 10])))
            else:
                archive.write(path, arcname)
            count += 1
    print(f"{count} files -> {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
