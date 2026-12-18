"""Capture documentation screenshots of the running app with headless Chrome.

Start the server first (uvicorn server:app --port 8601), then:  python scripts/screenshots.py
Writes docs/screenshots/*.png. Needs Google Chrome and Pillow (dev only).
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "screenshots"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8601"

SHOTS = [  # name, url fragment, window height
    ("01_overview", "#/", 1500),
    ("02_bid_inputs", "#/quotes", 1100),
    ("03_bid_result", "#/quotes/saved/compare", 3300),
    ("04_bid_findings", "#/quotes/saved/findings", 3900),
    ("05_bid_savings", "#/quotes/saved/savings", 4200),
    ("06_bid_recommendation", "#/quotes/saved/rec", 4800),
    ("07_bid_spec_compliance", "#/quotes/saved/spec", 4800),
    ("08_invoice_result", "#/invoices/saved", 4300),
    ("09_architecture", "#/architecture", 1500),
]


def trim(path: Path) -> None:
    """Crop the empty background below the content."""
    im = Image.open(path).convert("RGB")
    content = im.crop((260, 0, im.width, im.height))  # ignore the full-height sidebar
    bg = Image.new("RGB", content.size, content.getpixel((content.width - 5, content.height - 5)))
    box = ImageChops.difference(content, bg).getbbox()
    if box:
        im = im.crop((0, 0, im.width, min(im.height, box[3] + 40)))
    im.save(path, optimize=True)


def tab_bar_y(path: Path) -> int | None:
    """Find the tab bar in the 'compare' shot by its active-tab underline (first tab, so a fixed x range)."""
    im = Image.open(path).convert("RGB")
    for y in range(1200, im.height):
        row = [im.getpixel((x, y)) for x in range(290, 420)]
        if sum(1 for p in row if p[0] < 40 and p[1] < 80 and p[2] < 60) > 60:
            return y
    return None


def crop_from(path: Path, y: int) -> None:
    """Tab screenshots repeat the page above the tabs (shot 03); keep only the tabs and their content."""
    im = Image.open(path)
    im.crop((260, y - 50, im.width, im.height)).save(path, optimize=True)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    tabs_y = None
    for name, frag, h in SHOTS:
        target = OUT / f"{name}.png"
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-prefers-reduced-motion",
                        f"--window-size=1440,{h}", "--virtual-time-budget=8000", "--force-device-scale-factor=1",
                        f"--screenshot={target}", f"{BASE}/?shot=1{frag}"],
                       check=True, capture_output=True)
        trim(target)
        if frag.endswith("/saved/compare"):
            tabs_y = tab_bar_y(target)
        elif "/quotes/saved/" in frag and tabs_y:
            crop_from(target, tabs_y)
        print(target.relative_to(ROOT), Image.open(target).size)


if __name__ == "__main__":
    main()
