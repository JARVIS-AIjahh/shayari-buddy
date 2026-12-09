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
SERIF_CANDIDATES = [
    os.path.join(_HERE, "NotoSerifDevanagari-Regular.ttf"),
    os.path.join(_HERE, "fonts", "NotoSansDevanagari-Regular.ttf"),
    "/usr/share/fonts/truetype/noto/NotoSerifDevanagari-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
]
SERIF_BOLD_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSerifDevanagari-SemiBold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSerifDevanagari-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-SemiBold.ttf",
]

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


TOKEN = os.environ.get("BOT_TOKEN", "").strip()
API = f"https://api.telegram.org/bot{TOKEN}"

SHAYARI = {
    "dard": [
        [
            "भीड़ में रहकर भी तन्हा रहा मैं,",
            "हर ख़ुशी में सबसे जुदा रहा मैं।",
            "",
            "किसी ने न पूछा मेरा हाल कभी,",
            "फिर भी हँसकर सबसे मिला मैं।",
        ],
        [
            "दिल टूटा तो आवाज़ नहीं हुई,",
            "बस भीतर कुछ टूटता रहा।",
            "",
            "लोग समझे मैं ख़ामोश हूँ,",
            "मैं ख़ुद से ही रूठता रहा।",
        ],
    ],
    "ishq": [
        [
            "तेरा नाम लूँ तो दुआ बन जाए,",
            "तेरी याद आए तो हवा बन जाए।",
            "",
            "मैं तुझको भूलना चाहूँ भी तो कैसे,",
            "तू ज़िक्र में मेरे सदा बन जाए।",
        ]
    ],
    "zindagi": [
        [
            "ज़िंदगी गुज़ार तो रही है,",
            "बस अब पहले जैसी नहीं।",
            "",
            "वो तो शायद भूल भी गया,",
            "पर ये दिल मानता नहीं।",
        ]
    ],
    "yaad": [
        [
            "हर रात मुझे एक नाम याद आता है,",
            "कभी सुबह तो कभी शाम याद आता है।",
            "",
            "जब दिल करता है कर लूँ दुनिया से बातें,",
            "तब सिर्फ़ तेरा सलाम याद आता है।",
        ]
    ],
    "dost": [
        [
            "जो हँसते हुए भी दर्द छुपाए बैठे हैं,",
            "वही लोग सबसे ज़्यादा अकेले हैं।",
            "",
            "कभी पूछ लेना उनका हाल भी,",
            "जो सबका हाल पूछते रहते हैं।",
        ]
    ],
}

GREETINGS = {"hi", "hello", "hey", "hii", "hlo", "namaste", "start", "hii!", "hello!"}

WELCOME = (
    "नमस्ते! मैं Shayari Buddy हूँ।\n\n"
    "हर शायरी एक कार्ड पर बनाकर भेजता हूँ।\n\n"
    "/shayari - किसी भी मूड की शायरी\n"
    "मूड: dard, ishq, zindagi, yaad, dost\n"
    "या अपनी लाइन भेजो, उसका कार्ड बना दूँगा।"
)


def api(method, **params):
    files = params.pop("files", None)
    r = requests.post(f"{API}/{method}", data=params, files=files, timeout=60)
    return r.json()


def send_card(chat_id, lines, caption=None):
    path = f"/tmp/card-{chat_id}-{int(time.time())}.png"
    render_card(lines, path)
    with open(path, "rb") as fh:
        return api(
            "sendPhoto",
            chat_id=chat_id,
            caption=caption or "",
            files={"photo": ("shayari.png", fh, "image/png")},
        )


def pick(mood=None):
    if mood and mood in SHAYARI:
        return random.choice(SHAYARI[mood])
    pool = [s for v in SHAYARI.values() for s in v]
    return random.choice(pool)


def handle(msg):
    chat_id = msg["chat"]["id"]
    text = (msg.get("text") or "").strip()
    low = text.lower()

    if low.startswith("/start") or low.startswith("/help") or low in GREETINGS:
        api("sendMessage", chat_id=chat_id, text=WELCOME)
        return send_card(chat_id, pick(), "शायरी बॉट - Shayari Buddy")

    if low.startswith("/shayari"):
        mood = low.split(maxsplit=1)[1] if len(low.split()) > 1 else None
        return send_card(chat_id, pick(mood))

    if text:
        # custom line from the user, split on newlines or |
        raw = text.replace("|", "\n")
        lines = [ln.strip() for ln in raw.split("\n") if ln.strip()]
        if 1 <= len(lines) <= 8:
            return send_card(chat_id, lines)
        api("sendMessage", chat_id=chat_id, text="8 लाइन तक की शायरी भेजो।")
        return None

    return None


FONT_URLS = [
    "https://raw.githubusercontent.com/google/fonts/main/ofl/notoserifdevanagari/NotoSerifDevanagari%5Bwdth%2Cwght%5D.ttf",
    "https://github.com/notofonts/noto-fonts/raw/main/hinted/ttf/NotoSansDevanagari/NotoSansDevanagari-Regular.ttf",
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


def _serve():
    """Tiny HTTP endpoint so Render keeps the web service alive and pingers get a 200."""
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.startswith("/_card"):
                try:
                    render_card([
                        "मेरी हर सुबह का आगाज़ तुमसे होता है,",
                        "दिल का हर एक साज़ तुमसे होता है,",
                        "और कहीं देखें न ये मेरी आँखें अब,",
                        "ज़िंदगी का हर ख़्वाब तुमसे होता है।",
                    ], "/tmp/live-card.png")
                    with open("/tmp/live-card.png", "rb") as fh:
                        data = fh.read()
                    self.send_response(200)
                    self.send_header("Content-Type", "image/png")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                except Exception as exc:
                    self.send_response(500)
                    self.end_headers()
                    self.wfile.write(("card error: " + str(exc)).encode())
                    return
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"shayari bot ok")

        def do_HEAD(self):
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    port = int(os.environ.get("PORT", "10000"))
    threading.Thread(target=lambda: HTTPServer(("0.0.0.0", port), H).serve_forever(), daemon=True).start()


def main():
    _serve()
    try:
        ensure_font()
    except Exception as exc:
        print("font init failed:", exc, flush=True)
    if not TOKEN:
        raise SystemExit("BOT_TOKEN missing")
    offset = 0
    api("setMyCommands", commands='[{"command":"shayari","description":"Random shayari card"},{"command":"help","description":"How to use"}]')
    print("bot started", flush=True)
    while True:
        try:
            data = api("getUpdates", offset=offset, timeout=50).get("result", [])
        except Exception as exc:  # network hiccup: back off, keep polling
            print("poll error:", exc, flush=True)
            time.sleep(5)
            continue
        for upd in data:
            offset = upd["update_id"] + 1
            msg = upd.get("message") or upd.get("edited_message")
            if not msg:
                continue
            try:
                handle(msg)
            except Exception as exc:
                print("handle error:", exc, flush=True)


if __name__ == "__main__":
    main()
