import math
import sys
from pathlib import Path

import segno

URL = "https://go.nasctech.com/apjii"
BORDER = 4
MIN_PNG_SIDE = 2000
DARK = "#000000"
LIGHT = "#ffffff"


def build(url: str, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    qr = segno.make(url, error="q", micro=False, boost_error=False)
    modules = qr.symbol_size(scale=1, border=BORDER)[0]
    scale = math.ceil(MIN_PNG_SIDE / modules)
    qr.save(out_dir / "apjii-qr.svg", scale=10, border=BORDER, dark=DARK, light=LIGHT, xmldecl=True, omitsize=True)
    qr.save(out_dir / "apjii-qr.png", scale=scale, border=BORDER, dark=DARK, light=LIGHT)
    print(f"version={qr.version} modules={modules - 2 * BORDER} png_side={modules * scale}")


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    build(sys.argv[1] if len(sys.argv) > 1 else URL, root / "qr")
