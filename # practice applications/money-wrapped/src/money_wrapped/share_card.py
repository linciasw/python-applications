"""Shareable story-sized image (1080x1920) summarizing someone's Wrapped.

Privacy: the card shows a personality, names and percentages only.
No balances, no totals, no account details.
"""

from __future__ import annotations

import io
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from money_wrapped.insights import Insights

W, H = 1080, 1920

THEMES = {
    "sunset": ("#2B1055", "#D53A9D", "#FFD166"),
    "ocean": ("#0B1F4B", "#1A7F9C", "#7CF2C8"),
    "carnival": ("#3A0CA3", "#F72585", "#FFBE0B"),
}

BOLD_FONTS = [
    "C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf",
    "/usr/share/fonts/opentype/inter/Inter-Bold.otf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
REGULAR_FONTS = [
    "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf",
    "/usr/share/fonts/opentype/inter/Inter-Regular.otf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    for path in (BOLD_FONTS if bold else REGULAR_FONTS):
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


def _hex(c: str) -> tuple[int, int, int]:
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _gradient(top: str, bottom: str) -> Image.Image:
    strip = Image.new("RGB", (1, 2))
    strip.putpixel((0, 0), _hex(top))
    strip.putpixel((0, 1), _hex(bottom))
    return strip.resize((W, H), Image.BILINEAR)


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    for width in range(40, 8, -1):
        lines = textwrap.wrap(text, width=width)
        if all(draw.textlength(line, font=font) <= max_width for line in lines):
            return lines
    return textwrap.wrap(text, width=10)


def render_share_card(ins: Insights, theme: str = "carnival") -> bytes:
    top, mid, accent = THEMES.get(theme, THEMES["carnival"])
    img = _gradient(top, mid).convert("RGBA")
    boxes = Image.new("RGBA", (W, H), (0, 0, 0, 0))  # translucent panels go on their own layer
    box_draw = ImageDraw.Draw(boxes)
    draw = ImageDraw.Draw(img)
    white, soft = (255, 255, 255), (235, 235, 245)
    margin = 90

    # Header
    year = ins.period_end.year
    draw.text((margin, 120), "MONEY WRAPPED", font=_font(54, True), fill=_hex(accent))
    draw.text((margin, 190), str(year), font=_font(54, True), fill=white)

    # Personality
    draw.text((margin, 420), "My spending personality", font=_font(44), fill=white)
    y = 490
    for line in _wrap(draw, ins.personality.name, _font(118, True), W - 2 * margin):
        draw.text((margin, y), line, font=_font(118, True), fill=white)
        y += 132
    y += 20
    for line in _wrap(draw, ins.personality.blurb, _font(40), W - 2 * margin):
        draw.text((margin, y), line, font=_font(40), fill=white)
        y += 54

    # Stat blocks
    y = max(y + 70, 1020)
    blocks: list[tuple[str, str]] = []
    if ins.top_merchants:
        m = ins.top_merchants[0]
        blocks.append(("Top spot", f"{m.merchant}  ·  {m.visits} visits"))
    fun = [c for c in ins.top_categories if c.category not in {"Bills & Utilities", "Fees"}]
    if fun:
        blocks.append(("Biggest habit", f"{fun[0].category}  ·  {fun[0].share * 100:.0f}%"))
    if ins.wildest_day:
        blocks.append(("Wildest day", ins.wildest_day.date.strftime("%A %d %B").replace(" 0", " ")))
    blocks.append(("Subscriptions", f"{len(ins.subscriptions)} on autopilot"))

    label_font, value_font = _font(36), _font(54, True)
    texts = []
    for label, value in blocks:
        box_draw.rounded_rectangle((margin - 30, y - 20, W - margin + 30, y + 130),
                                   radius=28, fill=(255, 255, 255, 38))
        texts.append((label, value, y))
        y += 185
    img = Image.alpha_composite(img, boxes)
    draw = ImageDraw.Draw(img)
    for label, value, y in texts:
        draw.text((margin, y), label.upper(), font=label_font, fill=_hex(accent))
        fitted = value
        while draw.textlength(fitted, font=value_font) > W - 2 * margin and len(fitted) > 4:
            fitted = fitted[:-2].rstrip() + "…"
        draw.text((margin, y + 50), fitted, font=value_font, fill=white)

    # Footer
    draw.text((margin, H - 140), "Made with Money Wrapped", font=_font(36), fill=soft)

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    return buf.getvalue()
