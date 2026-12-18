"""
Server logo & banner generator for DS GameZone.
Author: iceroot404

    python art.py "MY SERVER" "PLAY • CHAT • WIN"   → writes assets/icon.png and assets/banner.png
"""
from __future__ import annotations

import base64
import io
import re
import sys
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

try:  # built-in pictures (packed into brand.py, so no picture files lie in the folder)
    import brand
except ImportError:  # pragma: no cover
    brand = None

PURPLE = (139, 92, 246)
PINK = (236, 72, 153)
CYAN = (34, 211, 238)
DARK = (15, 11, 30)
DEEP = (76, 29, 149)

# Fonts are searched in order; the first one that exists is used.
LATIN_TITLE = ["impact.ttf", "Impact.ttf", "/System/Library/Fonts/Supplemental/Impact.ttf",
               "/usr/share/fonts/truetype/msttcorefonts/Impact.ttf",
               "arialbd.ttf", "DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
LATIN_TEXT = ["segoeuib.ttf", "arialbd.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
              "DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
CJK = ["msyhbd.ttc", "msyh.ttc", "YuGothB.ttc", "meiryob.ttc", "malgunbd.ttf",
       "/System/Library/Fonts/PingFang.ttc", "/System/Library/Fonts/Hiragino Sans GB.ttc",
       "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
       "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc"]

EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF☀-➿️‍⬀-⯿]")
CJK_RE = re.compile("[⺀-鿿가-힯぀-ヿ＀-￯]")


def plain_text(text: str) -> str:
    """Text the banner fonts can draw: «fancy» Unicode letters (𝙼𝙾𝙽𝚃𝙰𝙽𝙰, 𝐁𝐎𝐋𝐃, ＷＩＤＥ…) become normal ones,
    emoji and decorative symbols (⚜ ✦ ★ …) are left out — otherwise they would show up as empty boxes."""
    text = unicodedata.normalize("NFKC", text or "")
    text = EMOJI_RE.sub("", text)
    keep = "".join(c for c in text if unicodedata.category(c)[0] in "LNPZ" or c in "+&$€£₽%#@")
    return " ".join(keep.split())


def _font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont:
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def _fonts_for(text: str, title: bool):
    if CJK_RE.search(text):
        return CJK + LATIN_TEXT
    return LATIN_TITLE if title else LATIN_TEXT


def _gradient(size, c1, c2):
    """Smooth diagonal gradient (rendered small, then upscaled — fast)."""
    small = Image.new("RGB", (64, 64))
    px = small.load()
    for y in range(64):
        for x in range(64):
            k = (x + y) / 126
            px[x, y] = tuple(int(a + (b - a) * k) for a, b in zip(c1, c2))
    return small.resize(size, Image.BICUBIC)


def draw_gamepad(d: ImageDraw.ImageDraw, cx, cy, w, color, accent):
    d.rounded_rectangle((cx - w * .5, cy - w * .24, cx + w * .5, cy + w * .16), radius=w * .2, fill=color)
    d.ellipse((cx - w * .52, cy - w * .12, cx - w * .14, cy + w * .36), fill=color)
    d.ellipse((cx + w * .14, cy - w * .12, cx + w * .52, cy + w * .36), fill=color)
    px, py, s, t = cx - w * .27, cy - w * .04, w * .085, w * .03
    d.rounded_rectangle((px - s, py - t, px + s, py + t), radius=t * .5, fill=accent)
    d.rounded_rectangle((px - t, py - s, px + t, py + s), radius=t * .5, fill=accent)
    bx, by, o, r = cx + w * .27, cy - w * .04, w * .07, w * .033
    for dx, dy, c in ((0, -o, CYAN), (o, 0, PINK), (0, o, (34, 197, 94)), (-o, 0, (250, 204, 21))):
        d.ellipse((bx + dx - r, by + dy - r, bx + dx + r, by + dy + r), fill=c)
    for dx in (-w * .06, w * .06):
        d.rounded_rectangle((cx + dx - w * .03, cy - w * .1, cx + dx + w * .03, cy - w * .075),
                            radius=w * .01, fill=accent)


def _glow(size, painter, blur, color):
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    painter(ImageDraw.Draw(layer), color)
    return layer.filter(ImageFilter.GaussianBlur(blur))


def _png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "PNG", optimize=True)
    return buf.getvalue()


# Colors of each server type: (dark start, bright end, spot 1, spot 2, glow, tagline)
PALETTES = {
    "gaming": (DEEP, (219, 39, 119), CYAN, PINK, PURPLE, (216, 180, 254)),
    "company": ((15, 23, 42), (37, 99, 235), (56, 189, 248), (99, 102, 241), (59, 130, 246), (191, 219, 254)),
    "study": ((6, 78, 59), (13, 148, 136), (250, 204, 21), (34, 197, 94), (20, 184, 166), (204, 251, 241)),
    "friends": ((124, 45, 18), (236, 72, 153), (250, 204, 21), (249, 115, 22), (244, 114, 182), (254, 215, 170)),
    "streamer": ((30, 12, 60), (145, 70, 255), (239, 68, 68), (236, 72, 153), (145, 70, 255), (221, 214, 254)),
    "music": ((40, 8, 48), (190, 24, 93), (34, 211, 238), (168, 85, 247), (236, 72, 153), (251, 207, 232)),
    "anime": ((60, 18, 66), (244, 114, 182), (253, 224, 71), (192, 132, 252), (249, 168, 212), (252, 231, 243)),
    "crypto": ((6, 26, 20), (21, 128, 61), (250, 204, 21), (16, 185, 129), (34, 197, 94), (187, 247, 208)),
}


def draw_briefcase(d: ImageDraw.ImageDraw, cx, cy, w, color, accent):
    d.rounded_rectangle((cx - w * .17, cy - w * .36, cx + w * .17, cy - w * .14), radius=w * .07,
                        outline=color, width=int(w * .06))
    d.rounded_rectangle((cx - w * .5, cy - w * .22, cx + w * .5, cy + w * .34), radius=w * .09, fill=color)
    d.rectangle((cx - w * .5, cy - w * .01, cx + w * .5, cy + w * .03), fill=accent)
    d.rounded_rectangle((cx - w * .07, cy - w * .06, cx + w * .07, cy + w * .08), radius=w * .02, fill=color,
                        outline=accent, width=int(w * .025))


def draw_book(d: ImageDraw.ImageDraw, cx, cy, w, color, accent):
    # an open book + a little cap above it
    d.polygon([(cx - w * .5, cy - w * .2), (cx - w * .03, cy - w * .12), (cx - w * .03, cy + w * .36),
               (cx - w * .5, cy + w * .28)], fill=color)
    d.polygon([(cx + w * .5, cy - w * .2), (cx + w * .03, cy - w * .12), (cx + w * .03, cy + w * .36),
               (cx + w * .5, cy + w * .28)], fill=color)
    for k in (0, 1, 2):
        y = cy - w * .04 + k * w * .1
        d.line((cx - w * .42, y - w * .015, cx - w * .1, y + w * .035), fill=accent, width=max(int(w * .025), 1))
        d.line((cx + w * .1, y + w * .035, cx + w * .42, y - w * .015), fill=accent, width=max(int(w * .025), 1))
    d.polygon([(cx, cy - w * .5), (cx + w * .3, cy - w * .38), (cx, cy - w * .26), (cx - w * .3, cy - w * .38)],
              fill=color)
    d.line((cx + w * .22, cy - w * .35, cx + w * .22, cy - w * .2), fill=color, width=max(int(w * .03), 1))


def draw_heart(d: ImageDraw.ImageDraw, cx, cy, w, color, accent):
    r = w * .27
    d.ellipse((cx - w * .5, cy - w * .38, cx - w * .5 + 2 * r, cy - w * .38 + 2 * r), fill=color)
    d.ellipse((cx + w * .5 - 2 * r, cy - w * .38, cx + w * .5, cy - w * .38 + 2 * r), fill=color)
    d.polygon([(cx - w * .48, cy - w * .04), (cx + w * .48, cy - w * .04), (cx, cy + w * .44)], fill=color)


def draw_play(d: ImageDraw.ImageDraw, cx, cy, w, color, accent):
    # a screen with a «play» triangle + a red «live» dot
    d.rounded_rectangle((cx - w * .5, cy - w * .32, cx + w * .5, cy + w * .3), radius=w * .12, fill=color)
    d.polygon([(cx - w * .12, cy - w * .16), (cx + w * .2, cy - w * .01), (cx - w * .12, cy + w * .14)], fill=accent)
    d.rounded_rectangle((cx - w * .2, cy + w * .36, cx + w * .2, cy + w * .42), radius=w * .03, fill=color)
    r = w * .06
    d.ellipse((cx + w * .3 - r, cy - w * .2 - r, cx + w * .3 + r, cy - w * .2 + r), fill=(239, 68, 68))


def draw_note(d: ImageDraw.ImageDraw, cx, cy, w, color, accent):
    # two joined eighth notes
    t = w * .07
    for x in (cx - w * .3, cx + w * .26):
        d.ellipse((x - w * .2, cy + w * .14, x + w * .06, cy + w * .38), fill=color)
        d.rectangle((x - t / 2 + w * .02, cy - w * .36, x + t / 2 + w * .02, cy + w * .26), fill=color)
    d.polygon([(cx - w * .3 - t / 2 + w * .02, cy - w * .36), (cx + w * .26 + t / 2 + w * .02, cy - w * .46),
               (cx + w * .26 + t / 2 + w * .02, cy - w * .3), (cx - w * .3 - t / 2 + w * .02, cy - w * .2)], fill=color)


def draw_sakura(d: ImageDraw.ImageDraw, cx, cy, w, color, accent):
    # a five-petal cherry blossom
    import math
    for k in range(5):
        a = math.radians(k * 72 - 90)
        px, py, r = cx + math.cos(a) * w * .25, cy + math.sin(a) * w * .25, w * .2
        d.ellipse((px - r, py - r, px + r, py + r), fill=color)
    r = w * .1
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=accent)


def draw_coin(d: ImageDraw.ImageDraw, cx, cy, w, color, accent):
    # a coin + a rising chart line
    r = w * .4
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color)
    d.ellipse((cx - r * .78, cy - r * .78, cx + r * .78, cy + r * .78), outline=accent, width=max(int(w * .03), 1))
    pts = [(cx - w * .24, cy + w * .14), (cx - w * .08, cy - w * .02), (cx + w * .04, cy + w * .08),
           (cx + w * .22, cy - w * .14)]
    d.line(pts, fill=accent, width=max(int(w * .06), 1), joint="curve")
    d.polygon([(cx + w * .27, cy - w * .2), (cx + w * .12, cy - w * .17), (cx + w * .24, cy - w * .06)], fill=accent)


SYMBOLS = {"gaming": draw_gamepad, "company": draw_briefcase, "study": draw_book, "friends": draw_heart,
           "streamer": draw_play, "music": draw_note, "anime": draw_sakura, "crypto": draw_coin}


def _kind(tpl) -> str:
    return tpl if tpl in PALETTES else "gaming"


def built_in(name: str) -> Image.Image | None:
    """A picture from brand.py: APP_LOGO · SERVER_LOGO · SERVER_BANNER (None if it's missing)."""
    try:
        return Image.open(io.BytesIO(base64.b64decode(getattr(brand, name)))).convert("RGBA")
    except Exception:  # noqa: BLE001
        return None


def app_logo() -> bytes:
    """Logo of the program itself (window icon, sidebar) — the «GZ» picture, else the drawn gamepad."""
    img = built_in("APP_LOGO")
    return _png(img) if img else make_icon("gaming", drawn=True)


def make_icon(tpl: str = "gaming", name: str = "", drawn: bool = False) -> bytes:
    """Server logo: the gaming robot picture for a gaming server, else the symbol of the server type
    on its gradient (name is kept for future use)."""
    S, tpl = 1024, _kind(tpl)
    if tpl == "gaming" and not drawn and (pic := built_in("SERVER_LOGO")):
        return _png(pic.resize((512, 512), Image.LANCZOS))
    c1, c2, s1, s2, _glow_c, _tag = PALETTES[tpl]
    draw = SYMBOLS[tpl]
    deep = c1
    img = _gradient((S, S), c1, c2).convert("RGBA")
    spots = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(spots)
    sd.ellipse((-200, -200, 500, 500), fill=(*s1, 90))
    sd.ellipse((600, 600, 1250, 1250), fill=(*s2, 110))
    img.alpha_composite(spots.filter(ImageFilter.GaussianBlur(160)))
    w = 720 if tpl == "gaming" else 600
    img.alpha_composite(_glow((S, S), lambda d, c: draw(d, S / 2, S / 2 - 20, w, c, c),
                              40, (255, 255, 255, 160)))
    draw(ImageDraw.Draw(img), S / 2, S / 2 - 20, w, (255, 255, 255), deep)
    return _png(img.resize((512, 512), Image.LANCZOS))


def _picture_banner(pic: Image.Image, title: str, tagline: str) -> bytes:
    """Gaming banner picture + the server name and tagline in its empty middle (between «GZ» and the robot)."""
    W, H = pic.size
    img = pic.copy()
    cx, cy, max_w = W * 0.535, H * 0.40, W * 0.33

    def fit(lines: list[str], start: int):
        size = start
        while True:
            f = _font(_fonts_for(title, True), size)
            if max(f.getlength(t) for t in lines) <= max_w or size <= 36:
                return f, size
            size -= 4

    lines = [title]
    tf, size = fit(lines, 150)
    words = title.split()
    if size < 100 and len(words) > 1:  # long name → two lines, split near the middle
        cut = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
        lines = [" ".join(words[:cut]), " ".join(words[cut:])]
        tf, size = fit(lines, 130)
    asc, desc = tf.getmetrics()
    line_h = int((asc + desc) * 0.92)
    tag_size = 40
    while True:
        sf = _font(_fonts_for(tagline, False), tag_size)
        sb = sf.getbbox(tagline)
        if sb[2] - sb[0] <= max_w * 1.05 or tag_size <= 20:
            break
        tag_size -= 2
    gap = 20
    block = line_h * len(lines) + gap + (sb[3] - sb[1])
    top = cy - block / 2
    sx, sy = cx - (sb[2] - sb[0]) / 2 - sb[0], top + line_h * len(lines) + gap - sb[1]
    widest = max(max(tf.getlength(t) for t in lines), sb[2] - sb[0])

    # soft dark cloud behind the words, so they read well on the busy picture
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hw, hh = widest / 2 + 90, block / 2 + 70
    ImageDraw.Draw(shade).ellipse((cx - hw, cy - hh, cx + hw, cy + hh), fill=(8, 4, 20, 150))
    img.alpha_composite(shade.filter(ImageFilter.GaussianBlur(45)))

    def paint(d, c):
        for i, t in enumerate(lines):
            d.text((cx - tf.getlength(t) / 2, top + i * line_h), t, font=tf, fill=c)
    img.alpha_composite(_glow((W, H), paint, 26, (*PURPLE, 255)))
    img.alpha_composite(_glow((W, H), paint, 9, (*PINK, 210)))
    d = ImageDraw.Draw(img)
    paint(d, (255, 255, 255))
    d.text((sx, sy), tagline, font=sf, fill=(233, 213, 255))
    return _png(img)


def make_banner(title: str, tagline: str, tpl: str = "gaming") -> bytes:
    W, H, tpl = 1600, 600, _kind(tpl)
    c1, c2, s1, s2, glow_c, tag_c = PALETTES[tpl]
    draw = SYMBOLS[tpl]
    title = plain_text(title) or "GAME ZONE"
    tagline = plain_text(tagline)
    if not CJK_RE.search(title):
        title = title.upper()
    if tpl == "gaming" and (pic := built_in("SERVER_BANNER")):
        return _picture_banner(pic, title, tagline)

    dark = DARK if tpl == "gaming" else tuple(int(v * .35) for v in c1)
    img = Image.new("RGBA", (W, H), (*dark, 255))
    fx = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fx)
    fd.ellipse((-300, -250, 700, 650), fill=(*glow_c, 150))
    fd.ellipse((1000, 50, 1900, 850), fill=(*c2, 130))
    fd.ellipse((600, 400, 1100, 900), fill=(*s1, 60))
    img.alpha_composite(fx.filter(ImageFilter.GaussianBlur(170)))

    grid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    if tpl == "gaming":  # retro «synthwave» floor
        horizon = 440
        for i in range(-20, 21):
            gd.line((W / 2 + i * 40, horizon, W / 2 + i * 260, H), fill=(*PURPLE, 90), width=2)
        y, step = horizon, 8.0
        while y < H:
            gd.line((0, y, W, y), fill=(*PURPLE, 90), width=2)
            y += step
            step *= 1.35
    else:  # calm dotted pattern
        for y in range(30, H, 44):
            for x in range(30 + (y // 44 % 2) * 22, W, 44):
                gd.ellipse((x - 2, y - 2, x + 2, y + 2), fill=(255, 255, 255, 28))
    img.alpha_composite(grid)

    stripes = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    st = ImageDraw.Draw(stripes)
    for i, c in enumerate((s1, glow_c, s2)):
        x = 1560 + i * 46
        st.polygon([(x, 0), (x + 22, 0), (x - 280, H), (x - 302, H)], fill=(*c, 120))
    img.alpha_composite(stripes)

    # Fit the title: symbol (≈230px) + gap + text must fit in ~1400px
    pad_w, max_text = (190 if tpl == "gaming" else 160), 1400 - 230
    size = 190
    while True:
        tf = _font(_fonts_for(title, True), size)
        bbox = tf.getbbox(title)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        if tw <= max_text or size <= 40:
            break
        size -= 6
    total = 230 + tw
    left = (W - total) / 2
    pad_cx = left + 190 / 2 + 10
    tx = left + 230 - bbox[0]
    ty = 250 - th / 2 - bbox[1]

    def paint(d, c):
        d.text((tx, ty), title, font=tf, fill=c)
        draw(d, pad_cx, 250, pad_w, c, c)
    img.alpha_composite(_glow((W, H), paint, 28, (*glow_c, 255)))
    img.alpha_composite(_glow((W, H), paint, 10, (*s2, 200)))
    d = ImageDraw.Draw(img)
    draw(d, pad_cx, 250, pad_w, (255, 255, 255), c1)
    d.text((tx, ty), title, font=tf, fill=(255, 255, 255))

    sf = _font(_fonts_for(tagline, False), 42)
    sb = sf.getbbox(tagline)
    d.text(((W - (sb[2] - sb[0])) / 2 - sb[0], 380), tagline, font=sf, fill=tag_c)
    return _png(img)


def fit_picture(data: bytes, kind: str) -> bytes:
    """Your own picture → what Discord accepts. kind «icon»: square 512×512 (cut to the middle);
    «banner»: kept as it is, only made smaller than 1920×1080. Always a PNG. Raises an error if it's not a picture."""
    img = Image.open(io.BytesIO(data))
    img.seek(0)  # first frame of a GIF
    img = img.convert("RGBA")
    if kind == "icon":
        w, h = img.size
        s = min(w, h)
        img = img.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))
        img = img.resize((512, 512), Image.LANCZOS)
    else:
        img.thumbnail((1920, 1080), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


if __name__ == "__main__":
    out = Path(__file__).parent / "assets"
    out.mkdir(exist_ok=True)
    name = sys.argv[1] if len(sys.argv) > 1 else "GAME ZONE"
    tag = sys.argv[2] if len(sys.argv) > 2 else "PLAY  •  CHAT  •  WIN"
    kind = sys.argv[3] if len(sys.argv) > 3 else "gaming"
    (out / "icon.png").write_bytes(make_icon(kind, name))
    (out / "banner.png").write_bytes(make_banner(name, tag, kind))
    print("✅ assets/icon.png, assets/banner.png")
