"""@Shayaribuddybot - Telegram shayari bot with card images.

Every shayari is sent as a rendered card (Devanagari, framed, 1080x1920),
never as plain text.

Run:
    BOT_TOKEN=... python3 bot.py

Commands:
    /start, /help      - what the bot does
    /shayari           - random shayari card
    /shayari <mood>    - mood: dard | ishq | zindagi | yaad | dost
    any text           - a card for that line, or a random one if it is a greeting

Everything free: python-telegram-bot is optional; this uses raw HTTP so only
`requests` and `Pillow` are needed.
"""

from __future__ import annotations

import os
import random
import time

import requests

from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920

_HERE = os.path.dirname(os.path.abspath(__file__))
FONT_URLS = [
    "https://raw.githubusercontent.com/google/fonts/main/ofl/notoserifdevanagari/NotoSerifDevanagari%5Bwdth%2Cwght%5D.ttf",
    "https://github.com/notofonts/noto-fonts/raw/main/hinted/ttf/NotoSansDevanagari/NotoSansDevanagari-Regular.ttf",
]
SERIF_CANDIDATES = [
    os.path.join(_HERE, "NotoSerifDevanagari-Regular.ttf"),
    "/usr/share/fonts/truetype/noto/NotoSerifDevanagari-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
]


def ensure_font():
    """Download the free Devanagari font once if the host does not ship it."""
    target = SERIF_CANDIDATES[0]
    if os.path.exists(target) and os.path.getsize(target) > 50000:
        return
    import urllib.request
    for url in FONT_URLS:
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                data = r.read()
            if len(data) > 50000:
                with open(target, "wb") as fh:
                    fh.write(data)
                return
        except Exception as exc:
            print("font fetch failed:", url, exc, flush=True)
SERIF_BOLD_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSerifDevanagari-SemiBold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSerifDevanagari-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-SemiBold.ttf",
]

ensure_font()

INK = (243, 236, 224)
GOLD = (201, 162, 74)
GOLD_DIM = (122, 106, 69)
TOP = (14, 12, 17)
MID = (30, 23, 31)
BOTTOM = (11, 10, 14)


def _font(paths, size):
    for p in paths:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    raise FileNotFoundError("Devanagari font not found in " + ", ".join(paths))


def _background():
    img = Image.new("RGB", (W, H), TOP)
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / (H - 1)
        # gentle three-stop gradient
        if t < 0.5:
            k = t / 0.5
            c = tuple(int(TOP[i] + (MID[i] - TOP[i]) * k) for i in range(3))
        else:
            k = (t - 0.5) / 0.5
            c = tuple(int(MID[i] + (BOTTOM[i] - MID[i]) * k) for i in range(3))
        d.line([(0, y), (W, y)], fill=c)

    # soft glow behind the text block
    glow = Image.new("L", (W, H), 0)
    gd = ImageDraw.Draw(glow)
    gd.ellipse([W * 0.05, H * 0.30, W * 0.95, H * 0.72], fill=46)
    glow = glow.filter(__import__("PIL.ImageFilter", fromlist=["GaussianBlur"]).GaussianBlur(140))
    img = Image.composite(Image.new("RGB", (W, H), (60, 46, 40)), img, glow)
    return img


def _frame(img):
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([46, 46, W - 46, H - 46], radius=26, outline=GOLD, width=5)
    d.rounded_rectangle([66, 66, W - 66, H - 66], radius=16, outline=GOLD_DIM, width=2)

    # small corner ticks
    tick, gap = 54, 26
    for cx, cy, sx, sy in (
        (46 + gap, 46 + gap, 1, 1),
        (W - 46 - gap, 46 + gap, -1, 1),
        (46 + gap, H - 46 - gap, 1, -1),
        (W - 46 - gap, H - 46 - gap, -1, -1),
    ):
        d.line([(cx, cy), (cx + sx * tick, cy)], fill=GOLD, width=4)
        d.line([(cx, cy), (cx, cy + sy * tick)], fill=GOLD, width=4)
    return img


def _wrap(draw, text, font, max_w):
    words = text.split()
    if not words:
        return [""]
    lines, cur = [], words[0]
    for w in words[1:]:
        probe = cur + " " + w
        if draw.textlength(probe, font=font) <= max_w:
            cur = probe
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def render_card(lines, out_path, brand=None):
    """lines: list of strings; an empty string means a stanza gap."""
    img = _background()
    img = _frame(img)
    draw = ImageDraw.Draw(img)

    max_w = W - 2 * 150
    # prefer keeping each authored line on one line: shrink until they all fit
    size = 84
    chosen = None
    while size >= 46:
        font = _font(SERIF_CANDIDATES, size)
        if all(draw.textlength(ln, font=font) <= max_w for ln in lines if ln.strip()):
            chosen = size
            break
        size -= 2
    if chosen is None:
        chosen = 44
    size = chosen
    font = _font(SERIF_CANDIDATES, size)
    gap = int(size * 0.66)
    wrapped = []
    for ln in lines:
        if not ln.strip():
            wrapped.append("")
        else:
            wrapped.extend(_wrap(draw, ln, font, max_w))
    heights = [gap if not w else int(size * 1.5) for w in wrapped]
    total = sum(heights)
    while total > H - 2 * 340 and size > 34:
        size -= 2
        font = _font(SERIF_CANDIDATES, size)
        gap = int(size * 0.66)
        wrapped = []
        for ln in lines:
            if not ln.strip():
                wrapped.append("")
            else:
                wrapped.extend(_wrap(draw, ln, font, max_w))
        heights = [gap if not w else int(size * 1.5) for w in wrapped]
        total = sum(heights)

    y = (H - total) / 2 + 40
    for w, h in zip(wrapped, heights):
        if w:
            tw = draw.textlength(w, font=font)
            draw.text(((W - tw) / 2, y), w, font=font, fill=INK, anchor="la")
        y += h

    # ornament under the text
    oy = y + 34
    if oy < H - 190:
        d = 11
        cx = W / 2
        draw.polygon(
            [(cx, oy - d), (cx + d, oy), (cx, oy + d), (cx - d, oy)], fill=GOLD
        )
        draw.line([(cx - 150, oy), (cx - 40, oy)], fill=GOLD_DIM, width=2)
        draw.line([(cx + 40, oy), (cx + 150, oy)], fill=GOLD_DIM, width=2)

    if brand:
        bf = _font(SERIF_CANDIDATES, 30)
        tw = draw.textlength(brand, font=bf)
        draw.text(((W - tw) / 2, H - 150), brand, font=bf, fill=GOLD_DIM, anchor="la")

    img.save(out_path, "PNG")
    return out_path


if __name__ == "__main__":
    main()
