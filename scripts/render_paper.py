"""Render a markdown document (the paper) to PDF with its figures embedded.

    uv run --with reportlab python scripts/render_paper.py docs/paper.md docs/paper.pdf

Handles the subset of markdown the paper uses: #/##/### headings, paragraphs with **bold**,
*italic*, `code` and [links](url), "- " and "1. " lists, pipe tables, ![caption](image) figures,
and "---" page breaks.
"""

from __future__ import annotations

import html
import re
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image, KeepTogether, ListFlowable, ListItem, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

BASE = getSampleStyleSheet()
BODY = ParagraphStyle("body", parent=BASE["BodyText"], fontName="Times-Roman", fontSize=11, leading=14.5, spaceAfter=6)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=8.5, leading=10.5, spaceAfter=0)
CAPTION = ParagraphStyle("caption", parent=BODY, fontSize=9.5, leading=12, alignment=TA_CENTER, spaceAfter=10)
TITLE = ParagraphStyle("title", parent=BODY, fontName="Times-Bold", fontSize=17, leading=21, alignment=TA_CENTER, spaceAfter=4)
H = {1: ParagraphStyle("h1", parent=BODY, fontName="Times-Bold", fontSize=13.5, leading=17, spaceBefore=12, spaceAfter=5),
     2: ParagraphStyle("h2", parent=BODY, fontName="Times-Bold", fontSize=12, leading=15, spaceBefore=9, spaceAfter=4),
     3: ParagraphStyle("h3", parent=BODY, fontName="Times-BoldItalic", fontSize=11, leading=14, spaceBefore=6, spaceAfter=3)}
WIDTH = letter[0] - 2 * inch


def inline(text: str) -> str:
    t = html.escape(text, quote=False)
    t = re.sub(r"`([^`]+)`", r'<font face="Courier" size="9.5">\1</font>', t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![*\w])\*([^*]+)\*(?!\*)", r"<i>\1</i>", t)
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", lambda m: m.group(1) if not m.group(2).startswith("http") else f'<link href="{m.group(2)}" color="#1f4e9e">{m.group(1)}</link>', t)
    return t


def table(lines: list[str]) -> Table:
    rows = [[c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", ln.strip().strip("|"))]
            for ln in lines if not re.match(r"^\|?\s*:?-{2,}", ln.strip())]
    data = [[Paragraph(f"<b>{inline(c)}</b>" if i == 0 else inline(c), SMALL) for c in r] for i, r in enumerate(rows)]
    n = max(len(r) for r in rows)
    first = 0.24 if n > 4 else 0.34
    widths = [WIDTH * first] + [WIDTH * (1 - first) / (n - 1)] * (n - 1) if n > 1 else [WIDTH]
    t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 0.8, colors.black), ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.black),
        ("LINEBELOW", (0, -1), (-1, -1), 0.8, colors.black), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def figure(path: Path, caption: str) -> KeepTogether:
    from PIL import Image as PILImage

    w, h = PILImage.open(path).size
    width = WIDTH * 0.92
    return KeepTogether([Image(str(path), width=width, height=width * h / w), Paragraph(inline(caption), CAPTION)])


def build(src: Path, out: Path) -> None:
    lines = src.read_text().splitlines()
    story, i, para = [], 0, []

    def flush() -> None:
        if para:
            story.append(Paragraph(inline(" ".join(para)), BODY))
            para.clear()

    first_heading = True
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if not s:
            flush(); i += 1; continue
        if s == "---":
            flush(); story.append(PageBreak()); i += 1; continue
        m = re.match(r"^(#{1,3})\s+(.*)", s)
        if m:
            flush()
            level = len(m.group(1))
            if first_heading and level == 1:
                story.append(Paragraph(inline(m.group(2)), TITLE)); first_heading = False
            else:
                story.append(Paragraph(inline(m.group(2)), H[min(level - 1, 3)]))
            i += 1; continue
        m = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)", s)
        if m:
            flush(); story.append(figure((src.parent / m.group(2)).resolve(), m.group(1))); i += 1; continue
        if s.startswith("|"):
            flush()
            block = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                block.append(lines[i]); i += 1
            story += [table(block), Spacer(1, 8)]
            continue
        if re.match(r"^(-|\d+\.)\s+", s):
            flush()
            ordered = bool(re.match(r"^\d+\.", s))
            items = []
            while i < len(lines) and re.match(r"^\s*(-|\d+\.)\s+", lines[i]):
                text = re.sub(r"^\s*(-|\d+\.)\s+", "", lines[i]); i += 1
                while i < len(lines) and lines[i].startswith("  ") and lines[i].strip() and not re.match(r"^\s*(-|\d+\.)\s+", lines[i]):
                    text += " " + lines[i].strip(); i += 1
                items.append(ListItem(Paragraph(inline(text), BODY), leftIndent=14))
            story.append(ListFlowable(items, bulletType="1" if ordered else "bullet", start="1" if ordered else None,
                                      bulletFontName="Times-Roman", bulletFontSize=9 if not ordered else 11, leftIndent=14))
            continue
        para.append(s); i += 1
    flush()

    def page(canvas, doc) -> None:
        canvas.saveState(); canvas.setFont("Times-Roman", 9)
        canvas.drawCentredString(letter[0] / 2, 0.55 * inch, str(doc.page)); canvas.restoreState()

    SimpleDocTemplate(str(out), pagesize=letter, leftMargin=inch, rightMargin=inch, topMargin=inch, bottomMargin=inch,
                      title=src.stem).build(story, onFirstPage=page, onLaterPages=page)


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
