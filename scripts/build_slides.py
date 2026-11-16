"""Build a standalone copy of the slide deck from slides/source/.

    uv run python scripts/build_slides.py            # writes slides/deck.html
    uv run python scripts/build_slides.py --pdf      # also prints slides/deck.pdf with headless Chrome

slides/source/ is the source of the Slides artifact (deck.json gives the order, deck.css the
styles, one HTML <section> per slide). In the artifact the figures are uploaded assets
(`/_blob/<id>`); here they are mapped back to docs/figures/ so the deck works offline.
Speaker notes (<aside>) are printed under each slide in the HTML and hidden in the PDF.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "slides" / "source"
OUT = ROOT / "slides" / "deck.html"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
BLOBS = {
    "8bd5fb02c130d8da200021bf4672a579": "fig1_gap_exceedance.png",
    "2870082fa9a9ddd9d9b9807555c93179": "fig6_cost_layers.png",
    "a763af609a1144bd715b9694c9a008e4": "fig7_gap_decomposition.png",
    "d5abbd2beeebabb81d0b7ba0606de477": "fig10_sensitivity.png",
    "8329aac4158dcf8e074b2597fe73a9f7": "fig14_calendar.png",
    "854a2d51e032fe72aec47a767855b172": "fig12_lead_lag.png",
    "a92394de27b5861822b76589bfc77508": "fig15_book_capacity.png",
    "1d6cf7de6454eed0928fde77ee419670": "fig16_strategies.png",
}

PAGE_CSS = """
html, body { margin: 0; background: #2a2f3a; }
section { width: 1920px; height: 1080px; margin: 0 auto 24px; overflow: hidden; position: relative; }
section aside { display: none; }
.notes { width: 1920px; margin: -12px auto 48px; font: 22px/1.4 'IBM Plex Sans', Arial, sans-serif; color: #d7dbe3; }
th, td { text-align: left; padding: 10px 14px; border-bottom: 1px solid #D9D6CE; vertical-align: top; }
@page { size: 1920px 1080px; margin: 0; }
@media print {
  html, body { background: none; }
  section { margin: 0; page-break-after: always; }
  .notes { display: none; }
  .stat, .card { animation: none !important; }
}
"""


def build() -> None:
    deck = json.loads((SRC / "deck.json").read_text())
    fonts = "\n".join(f'<link rel="stylesheet" href="{f["href"]}">' for f in deck.get("faces", {}).values())
    parts = []
    for slide_id in deck["order"]:
        html = (SRC / "slides" / f"{slide_id}.html").read_text()
        html = re.sub(r"/_blob/([0-9a-f]{32})", lambda m: f"../docs/figures/{BLOBS[m.group(1)]}", html)
        notes = re.search(r"<aside>(.*?)</aside>", html, re.S)
        parts.append(html + (f'\n<div class="notes"><b>Notes:</b> {notes.group(1)}</div>' if notes else ""))
    OUT.write_text(
        "<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">\n"
        f"<title>{deck['title']}</title>\n{fonts}\n"
        f"<style>\n{(SRC / 'deck.css').read_text()}\n{PAGE_CSS}</style>\n</head><body>\n"
        + "\n".join(parts)
        + "\n</body></html>\n"
    )
    print(f"wrote {OUT} ({len(parts)} slides)")


def pdf() -> None:
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or CHROME
    target = OUT.with_suffix(".pdf")
    subprocess.run(
        [chrome, "--headless", "--disable-gpu", "--no-pdf-header-footer", "--virtual-time-budget=10000",
         f"--print-to-pdf={target}", OUT.as_uri()],
        check=True, capture_output=True,
    )
    print(f"wrote {target}")


if __name__ == "__main__":
    build()
    if "--pdf" in sys.argv[1:]:
        pdf()
