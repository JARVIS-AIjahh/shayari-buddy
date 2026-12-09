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

import json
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
BOLD_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
]

WHITE = (255, 255, 255)
AVATAR_FILL = (38, 38, 38)


def _font(paths, size):
    for p in paths:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    raise FileNotFoundError("Devanagari font not found in " + ", ".join(paths))


def _bold_font(size):
    for p in BOLD_CANDIDATES:
        if os.path.exists(p):
            return ImageFont.truetype(p, size), True
    return _font(SERIF_CANDIDATES, size), False


def _wrap(draw, text, font, max_w):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        probe = (cur + " " + w).strip()
        if draw.textlength(probe, font=font) <= max_w or not cur:
            cur = probe
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _avatar(size, avatar_path=None, initial="S"):
    """Circular avatar from an image file, or a plain dark disc with an initial."""
    d = size
    if avatar_path and os.path.exists(avatar_path):
        src_img = Image.open(avatar_path).convert("RGB")
        s = min(src_img.size)
        left = (src_img.width - s) // 2
        top = (src_img.height - s) // 2
        src_img = src_img.crop((left, top, left + s, top + s)).resize((d, d), Image.LANCZOS)
        mask = Image.new("L", (d * 4, d * 4), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, d * 4 - 1, d * 4 - 1], fill=255)
        mask = mask.resize((d, d), Image.LANCZOS)
        out = Image.new("RGB", (d, d), (0, 0, 0))
        out.paste(src_img, (0, 0), mask)
        return out
    out = Image.new("RGB", (d, d), (0, 0, 0))
    dr = ImageDraw.Draw(out)
    dr.ellipse([0, 0, d - 1, d - 1], fill=AVATAR_FILL)
    f, _ = _bold_font(int(d * 0.46))
    tw = dr.textlength(initial, font=f)
    bbox = dr.textbbox((0, 0), initial, font=f)
    dr.text(((d - tw) / 2, (d - (bbox[3] - bbox[1])) / 2 - bbox[1]), initial, font=f, fill=WHITE)
    return out


def render_card(lines, out_path, handle=None, avatar_path=None, brand=None):
    """Instagram-style card: pure black, optional avatar + handle header, white Devanagari.

    lines: list of strings; an empty string means a stanza gap.
    No handle means the plain variant: text only, no header, nothing decorative.
    """
    img = Image.new("RGB", (W, H), (0, 0, 0))
    draw = ImageDraw.Draw(img)

    margin = 96
    max_w = W - 2 * margin

    top = 0
    if handle:
        d = 108
        av = _avatar(d, avatar_path, initial=handle.lstrip("@")[:1].upper() or "S")
        img.paste(av, (margin, 110))
        hf, bold_native = _bold_font(42)
        sw = 0 if bold_native else 2
        hb = draw.textbbox((0, 0), handle, font=hf, stroke_width=sw)
        hy = 110 + (d - (hb[3] - hb[1])) / 2 - hb[1]
        draw.text((margin + d + 26, hy), handle, font=hf, fill=WHITE,
                  stroke_width=sw, stroke_fill=WHITE)
        top = 110 + d + 70

    avail_h = H - top - 260
    # keep every authored line on one line: pick the largest size where they all fit,
    # then shrink further only if the block is too tall for the canvas
    size = 84
    while size > 40:
        font = _font(SERIF_CANDIDATES, size)
        if all(draw.textlength(ln, font=font) <= max_w for ln in lines if ln.strip()):
            break
        size -= 2
    while True:
        font = _font(SERIF_CANDIDATES, size)
        wrapped = []
        for ln in lines:
            if not ln.strip():
                wrapped.append("")
            else:
                wrapped.extend(_wrap(draw, ln, font, max_w))
        gap = int(size * 0.62)
        heights = [gap if not w else int(size * 1.45) for w in wrapped]
        if sum(heights) <= avail_h or size <= 34:
            break
        size -= 2
    total = sum(heights)

    y = top + (avail_h - total) / 2
    for w, h in zip(wrapped, heights):
        if w:
            tw = draw.textlength(w, font=font)
            draw.text(((W - tw) / 2, y), w, font=font, fill=WHITE)
        y += h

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


# Profiles are held in process memory only. Nothing is written to disk, so a
# restart or redeploy clears them and every card goes back to the plain variant.
# That is deliberate: a "delete" that leaves a copy somewhere is not a delete.
PROFILES = {}


def user_settings(uid):
    u = PROFILES.get(str(uid)) or {}
    return u.get("handle") or None, u.get("pic") or None


def update_user(uid, **fields):
    key = str(uid)
    cur = dict(PROFILES.get(key) or {})
    for k, v in fields.items():
        if v is None:
            cur.pop(k, None)
        else:
            cur[k] = v
    if cur:
        PROFILES[key] = cur
    else:
        PROFILES.pop(key, None)
    return cur


def avatar_file(uid, pic):
    """Fetch the user's own Telegram photo to /tmp and cache it. Never a shared copy."""
    if not pic:
        return None
    cached = "/tmp/avatar-" + str(uid) + ".img"
    if os.path.exists(cached) and os.path.getsize(cached) > 500:
        return cached
    try:
        info = (api("getFile", file_id=pic) or {}).get("result") or {}
        fp = info.get("file_path")
        if not fp:
            return None
        r = requests.get("https://api.telegram.org/file/bot" + TOKEN + "/" + fp, timeout=30)
        r.raise_for_status()
        with open(cached, "wb") as fh:
            fh.write(r.content)
        return cached
    except Exception as exc:
        print("avatar fetch failed:", exc, flush=True)
        return None


def api(method, **params):
    files = params.pop("files", None)
    r = requests.post(f"{API}/{method}", data=params, files=files, timeout=60)
    return r.json()


def send_card(chat_id, lines, caption=None):
    handle, pic = user_settings(chat_id)
    path = "/tmp/card-" + str(chat_id) + "-" + str(int(time.time())) + ".png"
    render_card(lines, path, handle=handle, avatar_path=avatar_file(chat_id, pic))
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

    if low.startswith("/sethandle"):
        parts = text.split(maxsplit=1)
        name = parts[1].strip() if len(parts) > 1 else ""
        if not name:
            api("sendMessage", chat_id=chat_id, text="Use: /sethandle yourname")
            return None
        name = name[:32]
        if not name.startswith("@"):
            name = "@" + name
        update_user(chat_id, handle=name)
        api("sendMessage", chat_id=chat_id, text="Handle set to " + name + ". Your cards will carry it.")
        return send_card(chat_id, pick())

    if low.startswith("/setpic"):
        photos = msg.get("photo")
        if not photos:
            reply = msg.get("reply_to_message") or {}
            photos = reply.get("photo")
        if not photos:
            api(
                "sendMessage",
                chat_id=chat_id,
                text="Send a photo with /setpic as the caption, or reply to a photo with /setpic.",
            )
            return None
        file_id = photos[-1]["file_id"]
        update_user(chat_id, pic=file_id)
        try:
            os.remove("/tmp/avatar-" + str(chat_id) + ".img")
        except OSError:
            pass
        api("sendMessage", chat_id=chat_id, text="Picture saved.")
        return send_card(chat_id, pick())

    if low.startswith("/clearhandle"):
        update_user(chat_id, handle=None)
        api("sendMessage", chat_id=chat_id, text="Handle cleared. Your cards are plain again.")
        return None

    if low.startswith("/clearpic"):
        update_user(chat_id, pic=None)
        try:
            os.remove("/tmp/avatar-" + str(chat_id) + ".img")
        except OSError:
            pass
        api("sendMessage", chat_id=chat_id, text="Picture deleted.")
        return None

    if low.startswith("/start") or low.startswith("/help") or low in GREETINGS:
        api("sendMessage", chat_id=chat_id, text=WELCOME)
        return send_card(chat_id, pick())

    if low.startswith("/shayari"):
        mood = low.split(maxsplit=1)[1] if len(low.split()) > 1 else None
        return send_card(chat_id, pick(mood))

    if text:
        raw = text.replace("|", "\n")
        lines = [ln.strip() for ln in raw.split("\n") if ln.strip()]
        if 1 <= len(lines) <= 8:
            return send_card(chat_id, lines)
        api("sendMessage", chat_id=chat_id, text="8 \u0932\u093e\u0907\u0928 \u0924\u0915 \u0915\u0940 \u0936\u093e\u092f\u0930\u0940 \u092d\u0947\u091c\u094b\u0964")
        return None

    return None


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
            # Fixed demo card only. Path and query are never read, so nothing in a
            # URL can put text or a picture on the card.
            if self.path.split("?")[0] == "/_card":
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
    api("setMyCommands", commands=json.dumps([
        {"command": "shayari", "description": "Random shayari card"},
        {"command": "sethandle", "description": "Put your name on your cards"},
        {"command": "setpic", "description": "Use a photo as your card avatar"},
        {"command": "clearhandle", "description": "Remove your handle"},
        {"command": "clearpic", "description": "Delete your avatar photo"},
        {"command": "help", "description": "How to use"},
    ]))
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
