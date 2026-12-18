#!/usr/bin/env python3
"""
DS GameZone — window (GUI) version of the console wizard.
Sidebar with 4 steps: your bot (token) → your server → design (with a live preview) → run (status, ping, log).

Author:  iceroot404
License: MIT
"""
from __future__ import annotations

import asyncio
import io
import logging
import math
import os
import queue
import random
import re
import shutil
import sys
import threading
import time
import unicodedata
import tkinter as tk
import tkinter.font as tkfont
import urllib.request
import webbrowser
from tkinter import filedialog, messagebox, ttk

import discord

import bot as core
from bot import CONFIG, CONFIG_PATH, DATA_PATH, LANGS, LANG_CODES, LEGACY, PICTURES, PRIVATE, TEMPLATES

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageTk
except ImportError:  # Pillow is in requirements.txt; without it the window just looks simpler
    Image = None

AUTHOR = "iceroot404"
AUTHOR_URL = f"https://github.com/{AUTHOR}"
URL_RE = re.compile(r"https?://[^\s)»\"']+")


def pick_fonts() -> tuple[str, str, str]:
    """Modern Windows 11 fonts when they are there (Segoe UI Variable, Cascadia Mono), else the classic ones."""
    if os.name != "nt":
        return "Helvetica", "Helvetica", "Courier"
    folder = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    has = lambda name: os.path.exists(os.path.join(folder, name))  # noqa: E731
    variable = has("SegUIVar.ttf")
    return ("Segoe UI Variable Text" if variable else "Segoe UI",
            "Segoe UI Variable Display" if variable else "Segoe UI",
            "Cascadia Mono" if has("CascadiaMono.ttf") else "Consolas")


UI, HEAD, MONO = pick_fonts()  # text · big titles · log

OK, WARN, ERR = "#23a55a", "#f0b232", "#f23f43"  # the same in every theme

# Colour themes of the window. «neon» = the dark neon-purple of the GZ logo and the banner.
# ACCENT → PINK is the neon gradient; the other shades are worked out from these (see apply_theme).
THEMES: dict[str, dict[str, str]] = {
    "neon": dict(SIDE="#0a0614", BG="#120c22", PANEL="#1b1333", FIELD="#0d0819", FG="#f5f0ff", MUTED="#bdb2dc",
                 DIM="#8578ad", ACCENT="#8b5cf6", ACCENT_HOVER="#9f75ff", LINK="#e08cff", PINK="#d946ef",
                 CHIP="#271c45", CHIP_HOVER="#33255a", EDGE="#2f2352",
                 SEL="#2c1d55", ACCENT_PRESS="#7341e6", RAISED="#3e2f6b", FAINT="#6e6294", FAINT2="#5f5385",
                 TRACK="#3b2c66", SIDE_HOVER="#160f29", TOAST="#221838", SOFT="#e6ddff", PINK_PRESS="#c026d3",
                 PINK_HOVER="#e879f9", LIGHT="#e9d5ff"),
    "ocean": dict(SIDE="#050b16", BG="#0a1424", PANEL="#111f36", FIELD="#071020", FG="#eef6ff", MUTED="#a9bfdc",
                  DIM="#6f86a8", ACCENT="#3b82f6", ACCENT_HOVER="#60a5fa", LINK="#7dd3fc", PINK="#06b6d4",
                  CHIP="#182a47", CHIP_HOVER="#213758", EDGE="#1f3253"),
    "crimson": dict(SIDE="#140607", BG="#1e0b0d", PANEL="#2a1115", FIELD="#16080a", FG="#fff1f1", MUTED="#dcb2b4",
                    DIM="#a57478", ACCENT="#e11d48", ACCENT_HOVER="#f43f5e", LINK="#fdba74", PINK="#f97316",
                    CHIP="#3a1a1f", CHIP_HOVER="#4a2228", EDGE="#45212a"),
    "emerald": dict(SIDE="#04100c", BG="#081a14", PANEL="#0f261e", FIELD="#06140f", FG="#ecfdf5", MUTED="#a7d3c0",
                    DIM="#6b9c86", ACCENT="#059669", ACCENT_HOVER="#10b981", LINK="#5eead4", PINK="#06b6d4",
                    CHIP="#16352a", CHIP_HOVER="#1d4436", EDGE="#1c3d31"),
    "sunset": dict(SIDE="#140a05", BG="#1f1009", PANEL="#2b170e", FIELD="#170c06", FG="#fff7ed", MUTED="#e0c0a8",
                   DIM="#a88269", ACCENT="#ea580c", ACCENT_HOVER="#f97316", LINK="#fda4af", PINK="#ec4899",
                   CHIP="#3d2214", CHIP_HOVER="#4d2b19", EDGE="#48291a"),
    "graphite": dict(SIDE="#0b0c0f", BG="#121418", PANEL="#1a1d23", FIELD="#0e1013", FG="#f3f4f6", MUTED="#b4b9c3",
                     DIM="#7c828e", ACCENT="#64748b", ACCENT_HOVER="#7b8aa0", LINK="#93c5fd", PINK="#a5b4c8",
                     CHIP="#252a33", CHIP_HOVER="#2f3540", EDGE="#2a2f38"),
}


def _mix(color: str, other: str, amount: float) -> str:
    a = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(other[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * amount):02x}" for x, y in zip(a, b))


def theme_colors(name: str) -> dict[str, str]:
    """All colours of a theme: its own ones + the shades worked out from them."""
    c = dict(THEMES.get(name) or THEMES["neon"])
    derived = dict(SEL=_mix(c["PANEL"], c["ACCENT"], 0.2), ACCENT_PRESS=_mix(c["ACCENT"], "#000000", 0.15),
                   RAISED=_mix(c["CHIP"], c["ACCENT"], 0.25), FAINT=_mix(c["DIM"], c["BG"], 0.2),
                   FAINT2=_mix(c["DIM"], c["BG"], 0.3), TRACK=_mix(c["CHIP"], c["ACCENT"], 0.2),
                   SIDE_HOVER=_mix(c["SIDE"], c["PANEL"], 0.5), TOAST=_mix(c["PANEL"], c["CHIP"], 0.4),
                   SOFT=_mix(c["FG"], c["ACCENT"], 0.1), PINK_PRESS=_mix(c["PINK"], "#000000", 0.15),
                   PINK_HOVER=_mix(c["PINK"], "#ffffff", 0.25), LIGHT=_mix("#ffffff", c["PINK"], 0.2))
    return {**derived, **c}


def apply_theme(name: str | None):
    """Switches every colour of the window (the UI is rebuilt afterwards)."""
    globals().update(theme_colors(name if name in THEMES else "neon"))
    if "RButton" in globals():
        RButton.KINDS.update(RButton.kinds())


# the names exist from the start (the window applies the chosen theme when it opens)
(SIDE, BG, PANEL, FIELD, FG, MUTED, DIM, ACCENT, ACCENT_HOVER, LINK, PINK, CHIP, CHIP_HOVER, EDGE, SEL, ACCENT_PRESS,
 RAISED, FAINT, FAINT2, TRACK, SIDE_HOVER, TOAST, SOFT, PINK_PRESS, PINK_HOVER, LIGHT) = (
    theme_colors("neon")[k] for k in ("SIDE", "BG", "PANEL", "FIELD", "FG", "MUTED", "DIM", "ACCENT", "ACCENT_HOVER",
                                      "LINK", "PINK", "CHIP", "CHIP_HOVER", "EDGE", "SEL", "ACCENT_PRESS", "RAISED",
                                      "FAINT", "FAINT2", "TRACK", "SIDE_HOVER", "TOAST", "SOFT", "PINK_PRESS",
                                      "PINK_HOVER", "LIGHT"))




def tr(key: str, /, **kw) -> str:
    return core.con(key, **kw)


def save():
    core.save_json(CONFIG_PATH, CONFIG)


def clean(text: str) -> str:
    """Tk draws the invisible emoji «variation selector» as a wide gap → remove it."""
    return text.replace("️", "")


def tidy(text: str) -> str:
    """Console help texts are indented for the terminal → remove that for the window."""
    return clean("\n".join(line.strip() for line in text.strip("\n").splitlines()))


def step_name(key: str) -> str:
    return tr(key).split("·", 1)[-1].strip()


def parse_guild(text: str) -> str:
    m = re.search(r"channels/(\d{17,20})", text)
    gid = m.group(1) if m else re.sub(r"\D", "", text)
    return gid if 17 <= len(gid) <= 20 else ""


def fetch(url: str) -> bytes | None:
    """Downloads a picture (bot avatar / server icon) from Discord's CDN."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": f"DiscordBot (DS-GameZone, {core.__version__})"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.read()
    except Exception:  # noqa: BLE001
        return None


# ───────────────────────── pictures (Pillow) ─────────────────────────
_IMG_CACHE: dict = {}


def mix(color: str, other: str, amount: float) -> str:
    """Blend two #rrggbb colours (amount 0 → color, 1 → other)."""
    a = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(other[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * amount):02x}" for x, y in zip(a, b))


def rounded(w: int, h: int, fill: str | None, radius: int = 8, outline: str | None = None, shine: bool = False):
    """Smooth rounded rectangle as a Tk image (drawn 3× bigger, then scaled down).
    shine=True → soft top-to-bottom gradient and a thin light edge on top (coloured buttons)."""
    key = ("r", w, h, fill, radius, outline, shine)
    if key in _IMG_CACHE:
        return _IMG_CACHE[key]
    if Image is None:
        img = tk.PhotoImage(width=w, height=h)
    else:
        img = ImageTk.PhotoImage(rounded_pil(w, h, fill, radius, outline, shine))
    _IMG_CACHE[key] = img
    return img


def neon_pil(w: int, h: int, radius: int, c1: str | None = None, c2: str | None = None, glow: int = 0):
    """Rounded pill with a left→right purple→pink gradient, a light top edge and (glow>0) a soft neon halo
    around it. The picture is w+2·glow × h+2·glow."""
    c1, c2 = c1 or ACCENT, c2 or PINK
    key = ("np", w, h, radius, c1, c2, glow)
    if key not in _IMG_CACHE:
        k = 3
        W, H = w * k, h * k
        grad = Image.linear_gradient("L").rotate(-90).resize((W, H))  # 255 on the left → 0 on the right
        body = Image.composite(Image.new("RGBA", (W, H), c1), Image.new("RGBA", (W, H), c2), grad)
        light = Image.linear_gradient("L").resize((W, H)).point(lambda v: int((255 - v) * 0.22))
        body = Image.composite(Image.new("RGBA", (W, H), "#ffffff"), body, light)
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, W - 1, H - 1), radius=radius * k, fill=255)
        pill = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        pill.paste(body, (0, 0), mask)
        ImageDraw.Draw(pill).line([(radius * k, k // 2), (W - radius * k, k // 2)], fill=(255, 255, 255, 90), width=k)
        pill = pill.resize((w, h), Image.LANCZOS)
        if glow:
            out = Image.new("RGBA", (w + 2 * glow, h + 2 * glow), (0, 0, 0, 0))
            halo = Image.new("RGBA", out.size, (0, 0, 0, 0))
            hm = Image.new("L", out.size, 0)
            ImageDraw.Draw(hm).rounded_rectangle((glow, glow + 2, glow + w, glow + h + 2), radius=radius, fill=120)
            halo.paste(Image.composite(Image.new("RGBA", out.size, c1), Image.new("RGBA", out.size, c2),
                                       Image.linear_gradient("L").rotate(-90).resize(out.size)),
                       (0, 0), hm.filter(ImageFilter.GaussianBlur(glow * 0.6)))
            out.alpha_composite(halo)
            out.alpha_composite(pill, (glow, glow))
            pill = out
        _IMG_CACHE[key] = pill
    return _IMG_CACHE[key]


def rounded_pil(w: int, h: int, fill: str | None, radius: int = 8, outline: str | None = None, shine: bool = False):
    key = ("rp", w, h, fill, radius, outline, shine)
    if key not in _IMG_CACHE:
        k = 3
        im = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
        box = (0, 0, w * k - 1, h * k - 1)
        if shine and fill:
            mask = Image.new("L", im.size, 0)
            ImageDraw.Draw(mask).rounded_rectangle(box, radius=radius * k, fill=255)
            grad = Image.new("RGBA", im.size)
            d = ImageDraw.Draw(grad)
            top, bottom = mix(fill, "#ffffff", 0.14), mix(fill, "#000000", 0.08)
            for y in range(h * k):
                d.line([(0, y), (w * k, y)], fill=mix(top, bottom, y / max(h * k - 1, 1)))
            edge = mix(fill, "#ffffff", 0.32)
            d.line([(radius * k, k // 2), (w * k - radius * k, k // 2)], fill=edge, width=k)
            im.paste(grad, (0, 0), mask)
        elif fill or outline:
            ImageDraw.Draw(im).rounded_rectangle(box, radius=radius * k, fill=fill,
                                                 outline=outline, width=2 * k if outline else 0)
        _IMG_CACHE[key] = im.resize((w, h), Image.LANCZOS)
    return _IMG_CACHE[key]


def corner_image(r: int, inner: str, outer: str, which: int):
    """Quarter of a rounded corner: `inner` inside the curve, `outer` outside. which: 0 ↖ · 1 ↗ · 2 ↘ · 3 ↙."""
    key = ("c", r, inner, outer, which)
    if key not in _IMG_CACHE:
        k = 4
        im = Image.new("RGB", (r * k, r * k), outer)
        ImageDraw.Draw(im).ellipse((0, 0, 2 * r * k - 1, 2 * r * k - 1), fill=inner)
        im = im.transpose(Image.FLIP_LEFT_RIGHT) if which in (1, 2) else im
        im = im.transpose(Image.FLIP_TOP_BOTTOM) if which in (2, 3) else im
        _IMG_CACHE[key] = ImageTk.PhotoImage(im.resize((r, r), Image.LANCZOS))
    return _IMG_CACHE[key]


def round_corners(frame: tk.Frame, r: int = 10):
    """Gives a plain Tk frame rounded corners: four tiny pictures sit on top of its square corners.
    frame.recolor(bg) changes the frame colour later (hover) and keeps the corners in step."""
    if Image is None:
        frame.recolor = lambda bg: frame.configure(bg=bg)
        return frame
    corners = []
    # a frame's padx/pady also shift place() → step back out by the padding to reach the real corner
    px, py = int(str(frame.cget("padx"))), int(str(frame.cget("pady")))
    for which, (x, y, anchor) in enumerate(((0, 0, "nw"), (1, 0, "ne"), (1, 1, "se"), (0, 1, "sw"))):
        c = tk.Label(frame, bd=0, highlightthickness=0, padx=0, pady=0)
        c.place(relx=x, rely=y, x=px if x else -px, y=py if y else -py, anchor=anchor)
        corners.append(c)

    def recolor(bg=None):
        bg = bg or frame.cget("bg")
        frame.configure(bg=bg)
        outer = frame.master.cget("bg")
        for which, c in enumerate(corners):
            c.configure(image=corner_image(r, bg, outer, which), bg=outer)
            c.lift()
    frame.recolor = recolor
    recolor()
    return frame


FLAG_COLORS = {"ru": ("#ffffff", "#0039a6", "#d52b1e"), "de": ("#000000", "#dd0000", "#ffce00"),
               "uk": ("#0057b7", "#ffd700"), "fr": ("#0055a4", "#ffffff", "#ef4135")}


def flag_image(code: str, w: int = 22, h: int = 15):
    """Small drawn flag for a language (Windows can't show flag emoji — it prints «RU» letters instead)."""
    key = ("f", code, w, h)
    if key in _IMG_CACHE or Image is None:
        return _IMG_CACHE.get(key)
    k = 6
    W, H = w * k, h * k
    im = Image.new("RGB", (W, H), RAISED)
    d = ImageDraw.Draw(im)

    def star(cx, cy, r, color, turn=-90):
        import math
        pts = [(cx + (r if i % 2 == 0 else r * 0.4) * math.cos(math.radians(turn + i * 36)),
                cy + (r if i % 2 == 0 else r * 0.4) * math.sin(math.radians(turn + i * 36))) for i in range(10)]
        d.polygon(pts, fill=color)

    if code in ("ru", "de", "uk"):
        cols = FLAG_COLORS[code]
        for i, c in enumerate(cols):
            d.rectangle((0, H * i // len(cols), W, H * (i + 1) // len(cols)), fill=c)
    elif code == "fr":
        for i, c in enumerate(FLAG_COLORS[code]):
            d.rectangle((W * i // 3, 0, W * (i + 1) // 3, H), fill=c)
    elif code == "es":
        d.rectangle((0, 0, W, H), fill="#aa151b")
        d.rectangle((0, H // 4, W, H * 3 // 4), fill="#f1bf00")
    elif code == "ja":
        d.rectangle((0, 0, W, H), fill="#ffffff")
        r = H * 0.3
        d.ellipse((W / 2 - r, H / 2 - r, W / 2 + r, H / 2 + r), fill="#bc002d")
    elif code == "zh":
        d.rectangle((0, 0, W, H), fill="#de2910")
        star(W * 0.2, H * 0.3, H * 0.2, "#ffde00")
        for x, y in ((0.36, 0.12), (0.43, 0.24), (0.43, 0.4), (0.36, 0.52)):
            star(W * x, H * y, H * 0.065, "#ffde00")
    elif code == "tr":
        d.rectangle((0, 0, W, H), fill="#e30a17")
        r = H * 0.27
        d.ellipse((W * 0.38 - r, H / 2 - r, W * 0.38 + r, H / 2 + r), fill="#ffffff")
        r2 = r * 0.8
        d.ellipse((W * 0.43 - r2, H / 2 - r2, W * 0.43 + r2, H / 2 + r2), fill="#e30a17")
        star(W * 0.6, H / 2, H * 0.13, "#ffffff", turn=180)
    elif code == "pt":  # Brazilian Portuguese
        d.rectangle((0, 0, W, H), fill="#009c3b")
        d.polygon([(W / 2, H * 0.1), (W * 0.92, H / 2), (W / 2, H * 0.9), (W * 0.08, H / 2)], fill="#ffdf00")
        r = H * 0.23
        d.ellipse((W / 2 - r, H / 2 - r, W / 2 + r, H / 2 + r), fill="#002776")
    elif code == "en":  # Union Jack
        d.rectangle((0, 0, W, H), fill="#012169")
        d.line([(0, 0), (W, H)], fill="#ffffff", width=int(H * 0.2))
        d.line([(0, H), (W, 0)], fill="#ffffff", width=int(H * 0.2))
        d.line([(0, 0), (W, H)], fill="#c8102e", width=int(H * 0.07))
        d.line([(0, H), (W, 0)], fill="#c8102e", width=int(H * 0.07))
        d.rectangle((W / 2 - H * 0.17, 0, W / 2 + H * 0.17, H), fill="#ffffff")
        d.rectangle((0, H / 2 - H * 0.17, W, H / 2 + H * 0.17), fill="#ffffff")
        d.rectangle((W / 2 - H * 0.1, 0, W / 2 + H * 0.1, H), fill="#c8102e")
        d.rectangle((0, H / 2 - H * 0.1, W, H / 2 + H * 0.1), fill="#c8102e")
    # rounded corners + a faint edge so white stripes don't melt into the dark background
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, W - 1, H - 1), radius=3 * k, fill=255)
    out.paste(im, (0, 0), mask)
    ImageDraw.Draw(out).rounded_rectangle((0, 0, W - 1, H - 1), radius=3 * k, outline=(0, 0, 0, 70), width=k)
    _IMG_CACHE[key] = ImageTk.PhotoImage(out.resize((w, h), Image.LANCZOS))
    return _IMG_CACHE[key]


def chevron_image(color: str, up: bool = False, size: int = 12):
    key = ("v", color, up, size)
    if key not in _IMG_CACHE and Image is not None:
        k = 4
        im = Image.new("RGBA", (size * k, size * k), (0, 0, 0, 0))
        s = size * k
        pts = [(s * 0.22, s * 0.38), (s * 0.5, s * 0.64), (s * 0.78, s * 0.38)]
        if up:
            pts = [(x, s - y) for x, y in pts]
        ImageDraw.Draw(im).line(pts, fill=color, width=int(1.8 * k), joint="curve")
        _IMG_CACHE[key] = ImageTk.PhotoImage(im.resize((size, size), Image.LANCZOS))
    return _IMG_CACHE.get(key)


def switch_image(on: bool, hover: bool = False):
    """iOS-like toggle: a pill with a white knob."""
    key = ("s", on, hover, ACCENT, PINK, RAISED)
    if key not in _IMG_CACHE and Image is not None:
        k, w, h = 4, 38, 22
        im = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        if on:
            im.alpha_composite(neon_pil(w, h, h // 2, ACCENT_HOVER if hover else ACCENT).resize((w * k, h * k)))
        else:
            d.rounded_rectangle((0, 0, w * k - 1, h * k - 1), radius=h * k // 2, fill=FAINT2 if hover else RAISED)
        r, cy = (h - 6) * k // 2, h * k // 2
        cx = (w - h // 2) * k if on else h * k // 2
        d.ellipse((cx - r, cy - r + k // 2, cx + r, cy + r + k // 2), fill=(0, 0, 0, 60))  # soft shadow
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill="white")
        _IMG_CACHE[key] = ImageTk.PhotoImage(im.resize((w, h), Image.LANCZOS))
    return _IMG_CACHE.get(key)


def font_file(size: int, bold: bool = True):
    for name in (("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf") if bold else ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf")):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def circle_image(data: bytes | None, size: int, initials: str = "", color: str | None = None):
    """Round avatar / server icon. No picture → a coloured circle with the first letters."""
    if Image is None:
        return None
    k = 3
    if data:
        try:
            im = Image.open(io.BytesIO(data)).convert("RGBA").resize((size * k, size * k), Image.LANCZOS)
        except Exception:  # noqa: BLE001
            data = None
    if not data:
        im = Image.new("RGBA", (size * k, size * k), color or ACCENT)
        d = ImageDraw.Draw(im)
        f = font_file(int(size * k * 0.38))
        d.text((size * k / 2, size * k / 2), initials[:2].upper() or "?", font=f, fill="white", anchor="mm")
    mask = Image.new("L", (size * k, size * k), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * k - 1, size * k - 1), fill=255)
    out = Image.new("RGBA", (size * k, size * k), (0, 0, 0, 0))
    out.paste(im, (0, 0), mask)
    return ImageTk.PhotoImage(out.resize((size, size), Image.LANCZOS))


def initials(name: str) -> str:
    name = unicodedata.normalize("NFKC", name)  # «fancy» letters (𝙼𝙾𝙽𝚃𝙰𝙽𝙰) → normal ones the font can draw
    words = [w for w in re.split(r"\s+", re.sub(r"[^\w\s]", "", name)) if w]
    return "".join(w[0] for w in words[:2]) or name[:1]


# ───────────────────────── colour emoji ─────────────────────────
# Tk draws emoji grey and small → they are drawn in colour with Pillow (Segoe UI Emoji) and shown as pictures.
NOT_EMOJI = set("✓✕✔↻↺←→↗▶■⌄●○◉•·…")
_EMOJI_FONT: list = []


def split_emoji(text: str) -> tuple[str, str]:
    """«🎮 Games» → («🎮», «Games»). Arrows, ticks and flags stay normal text."""
    text = clean(text)
    head, sep, rest = text.partition(" ")
    if sep and head and not any(c.isalnum() or c in NOT_EMOJI or ord(c) < 0x2000 or 0x1F1E6 <= ord(c) <= 0x1F1FF
                                for c in head):
        return head, rest.lstrip()
    return "", text


def emoji_pil(e: str, px: int):
    """Colour emoji as a px×px Pillow picture (None when it can't be drawn)."""
    key = ("ep", e, px)
    if key in _IMG_CACHE:
        return _IMG_CACHE[key]
    out = None
    if Image is not None and e:
        try:
            if not _EMOJI_FONT:
                _EMOJI_FONT.append(ImageFont.truetype("seguiemj.ttf", 109))
            im = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
            ImageDraw.Draw(im).text((100, 100), e, font=_EMOJI_FONT[0], embedded_color=True, anchor="mm")
            box = im.getbbox()
            if box:
                im = im.crop(box)
                k = px / max(im.size)
                im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
                out = Image.new("RGBA", (px, px), (0, 0, 0, 0))
                out.alpha_composite(im, ((px - im.width) // 2, (px - im.height) // 2))
        except Exception:  # noqa: BLE001  (no emoji font, old Pillow…) → plain text emoji
            out = None
    _IMG_CACHE[key] = out
    return out


def emoji_image(e: str, px: int):
    key = ("e", e, px)
    if key not in _IMG_CACHE:
        im = emoji_pil(e, px)
        _IMG_CACHE[key] = ImageTk.PhotoImage(im) if im is not None else None
    return _IMG_CACHE[key]


def set_label(label: tk.Label, text: str, size: int = 11):
    """Label text whose leading emoji is shown in colour."""
    e, rest = split_emoji(text)
    img = emoji_image(e, round(size * 1.7)) if e else None
    if img:
        label.configure(image=img, compound="left", text="  " + rest)
    else:
        label.configure(image="", text=clean(text))


def title_font(px: int):
    for name in ("segoeuib.ttf", "seguisb.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, px)
        except OSError:
            continue
    return None


def glow_text(text: str, px: int, glow: int = 10):
    """Big title drawn like the banner: white → lavender letters with a purple-pink neon glow behind,
    colour emoji in front. None if it can't be drawn (no Pillow / font / CJK) → normal label."""
    if Image is None:
        return None
    key = ("gt", text, px, glow, ACCENT, PINK)
    if key in _IMG_CACHE:
        return _IMG_CACHE[key]
    e, rest = split_emoji(text)
    font = title_font(px)
    if font is None or any(ord(c) > 0x2E80 for c in rest):  # Chinese / Japanese → the system font draws it better
        _IMG_CACHE[key] = None
        return None
    em = emoji_pil(e, round(px * 1.05)) if e else None
    gap = round(px * 0.35) if em else 0
    l, t, r, b = font.getbbox(rest)
    tw, th = r - l, b - t
    ew = em.width if em else 0
    W, H = glow * 2 + ew + gap + tw + 2, glow * 2 + max(th, ew) + 4
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    tx, ty = glow + ew + gap - l, (H - th) // 2 - t
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).text((tx, ty), rest, font=font, fill=255)
    halo = Image.composite(Image.new("RGBA", (W, H), ACCENT), Image.new("RGBA", (W, H), PINK),
                           Image.linear_gradient("L").rotate(-90).resize((W, H)))
    halo.putalpha(mask.filter(ImageFilter.GaussianBlur(glow * 0.55)).point(lambda v: min(255, int(v * 1.6))))
    out.alpha_composite(halo)
    fill = Image.composite(Image.new("RGBA", (W, H), "#ffffff"), Image.new("RGBA", (W, H), LIGHT),
                           Image.linear_gradient("L").rotate(-90).resize((W, H)))
    fill.putalpha(mask)
    out.alpha_composite(fill)
    if em:
        out.alpha_composite(em, (glow, (H - em.height) // 2))
    _IMG_CACHE[key] = ImageTk.PhotoImage(out)
    return _IMG_CACHE[key]


_TWEENS: dict = {}


def tween(widget: tk.Misc, key, ms: int, frame, done=None):
    """Runs frame(t) with t going 0 → 1 (ease-out) over `ms` milliseconds, ~60 frames per second.
    A new tween with the same key stops the old one (its `done` is not called)."""
    old = _TWEENS.pop(key, None)
    if old:
        try:
            widget.after_cancel(old)
        except (tk.TclError, ValueError):
            pass
    start = time.perf_counter()

    def step():
        _TWEENS.pop(key, None)
        try:
            k = min(1.0, (time.perf_counter() - start) * 1000 / ms)
            frame(1 - (1 - k) ** 3)
            if k < 1:
                _TWEENS[key] = widget.after(16, step)
            elif done:
                done()
        except tk.TclError:  # the widget was destroyed (page rebuilt) → just stop
            pass
    step()


def theme_dot(name: str, state: str):
    """Round gradient dot of a colour theme; the chosen one gets a round white ring, hover a dim one."""
    if Image is None:
        return None
    key = ("tdot", name, state, FG, DIM, SIDE)
    if key not in _IMG_CACHE:
        c, k, size = theme_colors(name), 4, 30
        im = Image.new("RGBA", (size * k, size * k), (0, 0, 0, 0))
        if state != "off":
            ImageDraw.Draw(im).ellipse((k, k, (size - 1) * k, (size - 1) * k), outline=FG if state == "on" else DIM,
                                       width=2 * k)
        im = im.resize((size, size), Image.LANCZOS)
        disk = neon_pil(20, 20, 10, c["ACCENT"], c["PINK"])
        im.alpha_composite(disk, ((size - disk.width) // 2, (size - disk.height) // 2))
        _IMG_CACHE[key] = ImageTk.PhotoImage(im)
    return _IMG_CACHE[key]


def deco(emoji: str, text: str) -> str:
    """Puts an emoji in front of a text that has none yet."""
    return text if split_emoji(text)[0] else f"{emoji} {text}"


# ───────────────────────── widgets ─────────────────────────
class RButton(tk.Label):
    """Rounded button. kind: primary · secondary · danger · success · ghost · link."""
    @staticmethod
    def kinds() -> dict:
        """(normal, hover, pressed, text) colours of each kind — in the colours of the current theme."""
        return {
            "primary": (ACCENT, ACCENT_HOVER, ACCENT_PRESS, "white"),
            "secondary": (CHIP, CHIP_HOVER, RAISED, FG),
            "danger": ("#da373c", "#e5484d", "#c52d32", "white"),
            "success": ("#248046", "#2a9150", "#1f6e3c", "white"),
            "ghost": (None, CHIP, CHIP_HOVER, MUTED),
            "link": (None, None, None, LINK),
        }

    KINDS: dict = {}

    def __init__(self, parent, text: str, command=None, kind="secondary", small=False, min_width=0, colors=None):
        self.surface = parent.cget("bg")
        super().__init__(parent, bg=self.surface, bd=0, compound="center", cursor="hand2" if command else "arrow")
        self.colors = colors or self.KINDS[kind]
        self.command, self.small, self.min_width, self.kind = command, small, min_width, kind
        self.enabled, self.hover, self.pressed = True, False, False
        self.mixc = None  # colour in between while the hover fades
        self.epx = 17 if small else 19
        self.font = tkfont.Font(family=UI, size=10 if small else 11,
                                weight="bold" if kind in ("primary", "danger", "success") or colors else "normal",
                                underline=False)
        self.configure(font=self.font)
        self.set_text(text)
        if command:
            self.bind("<Enter>", lambda _e: self._hover(True))
            self.bind("<Leave>", lambda _e: self._hover(False))
            self.bind("<ButtonPress-1>", self._press)
            self.bind("<ButtonRelease-1>", self._release)

    def set_text(self, text: str):
        self.emoji, rest = split_emoji(text)
        if self.emoji and emoji_pil(self.emoji, self.epx) is not None:
            # room for the colour emoji (drawn into the button picture) = a few spaces in front of the text
            n = -(-(self.epx + 8) // max(self.font.measure(" "), 1))
            self.text, extra = " " * n + rest, 0
        else:
            self.emoji, self.text = "", clean(text)
            extra = sum(1 for ch in self.text if ord(ch) > 0x2000) * 6
        w = self.font.measure(self.text) + extra + (26 if self.small else 40)
        self.size = (max(w, self.min_width), 32 if self.small else 42)
        self.configure(text=self.text)
        self.paint()

    def paint(self):
        fill, hover, press, fg = self.colors
        if not self.enabled:
            col, fg = (CHIP if fill else None), FAINT
            if self.kind == "primary":
                col = TRACK
        else:
            col = press if self.pressed else hover if self.hover else fill
            col = col or fill
            if self.mixc and not self.pressed:
                col = self.mixc
        if self.kind == "link":
            self.font.configure(underline=self.hover and self.enabled)
        shine = self.enabled and self.kind in ("primary", "success", "danger")
        radius = 8 if self.small else 10
        if self.kind == "primary" and self.enabled and Image is not None:
            self.paint_neon(radius, fg)
            return
        if self.emoji:
            w, h = self.size
            ex = (w - self.font.measure(self.text)) // 2 + 2
            key = ("b", w, h, col, radius, shine, self.emoji, ex, self.enabled)
            if key not in _IMG_CACHE:
                im = rounded_pil(w, h, col, radius=radius, shine=shine).copy()
                em = emoji_pil(self.emoji, self.epx)
                if not self.enabled:  # faded emoji on a disabled button
                    em = em.copy()
                    em.putalpha(em.getchannel("A").point(lambda a: a * 0.45))
                im.alpha_composite(em, (ex, (h - self.epx) // 2))
                _IMG_CACHE[key] = ImageTk.PhotoImage(im)
            img = _IMG_CACHE[key]
        else:
            img = rounded(*self.size, col, radius=radius, shine=shine)
        self.configure(image=img, fg=fg)

    GLOW = 7

    def paint_neon(self, radius: int, fg: str):
        """Main buttons look like the logo: purple → pink neon with a soft glow around."""
        w, h = self.size
        c1 = ACCENT_PRESS if self.pressed else ACCENT_HOVER if self.hover else ACCENT
        c2 = PINK_PRESS if self.pressed else PINK_HOVER if self.hover else PINK
        g = self.GLOW
        key = ("nb", w, h, c1, c2, radius, self.emoji, self.text)
        if key not in _IMG_CACHE:
            im = neon_pil(w, h, radius, c1, c2, glow=g).copy()
            if self.emoji:
                ex = (w - self.font.measure(self.text)) // 2 + 2
                im.alpha_composite(emoji_pil(self.emoji, self.epx), (g + ex, g + (h - self.epx) // 2))
            _IMG_CACHE[key] = ImageTk.PhotoImage(im)
        self.configure(image=_IMG_CACHE[key], fg=fg)

    def set_enabled(self, on: bool):
        if on != self.enabled:
            self.enabled = on
            self.configure(cursor="hand2" if on and self.command else "arrow")
            self.paint()

    def _hover(self, on):
        fill, hover, _press, _fg = self.colors
        a, b = (fill or self.surface), (hover or fill or self.surface)
        self.hover = on
        if not on:
            self.pressed = False
        if self.kind == "primary" or not self.enabled or not (a.startswith("#") and b.startswith("#")) or a == b:
            self.mixc = None
            return self.paint()
        frm, to = (a, b) if on else (b, a)

        def frame(t):
            self.mixc = _mix(frm, to, round(t * 6) / 6)  # 6 shades → the pictures stay cached
            self.paint()

        def done():
            self.mixc = None
            self.paint()
        tween(self, ("btn", id(self)), 140, frame, done)

    def _press(self, _e):
        if self.enabled:
            self.pressed = True
            self.paint()

    def _release(self, _e):
        was = self.pressed
        self.pressed = False
        self.paint()
        if was and self.enabled and self.hover and self.command:
            self.command()


def pill(parent, text: str, fill: str, fg: str = "white") -> RButton:
    """Small coloured badge (not clickable)."""
    return RButton(parent, text, small=True, colors=(fill, fill, fill, fg))


apply_theme("neon")  # the real choice is applied when the window opens (App.__init__)


class Field(tk.Frame):
    """Text field with a thin border that turns purple when you type in it."""

    def __init__(self, parent, var: tk.StringVar, show: str = "", on_enter=None):
        super().__init__(parent, bg=FIELD, highlightthickness=1, highlightbackground=EDGE, highlightcolor=ACCENT)
        self.entry = tk.Entry(self, textvariable=var, show=show, bg=FIELD, fg=FG, insertbackground=FG, relief="flat",
                              font=(UI, 12), bd=0, highlightthickness=0, disabledbackground=FIELD)
        self.entry.pack(fill="x", padx=10, pady=8)
        self.entry.bind("<FocusIn>", lambda _e: self.configure(highlightbackground=ACCENT))
        self.entry.bind("<FocusOut>", lambda _e: self.configure(highlightbackground=EDGE))
        if on_enter:
            self.entry.bind("<Return>", lambda _e: on_enter())
        layout_proof_shortcuts(self.entry)
        self.entry.bind("<Button-3>", self._menu)

    def _menu(self, e):
        """Right click → «Paste», for people who never use Ctrl+V."""
        menu = tk.Menu(self, tearoff=0, bg=PANEL, fg=FG, activebackground=ACCENT, activeforeground="white", bd=0)
        menu.add_command(label=clean(tr("gui_paste")), command=lambda: self.entry.event_generate("<<Paste>>"))
        self.entry.focus_set()
        menu.tk_popup(e.x_root, e.y_root)


# Physical key codes of V / C / X / A, the same on every keyboard layout.
_SHORTCUT_KEYS = ({86: "<<Paste>>", 67: "<<Copy>>", 88: "<<Cut>>", 65: "<<SelectAll>>"} if sys.platform == "win32"
                  else {55: "<<Paste>>", 54: "<<Copy>>", 53: "<<Cut>>", 38: "<<SelectAll>>"})


def layout_proof_shortcuts(widget: tk.Widget):
    """Tk only understands Ctrl+V / C / X / A on a Latin layout: with a Russian (Ukrainian, …) layout
    the key is «м», not «v», and nothing happens. Map them by the physical key instead."""
    def on_key(e):
        if e.keysym.isascii() and len(e.keysym) == 1:
            return None  # Latin layout — Tk handles it itself
        action = _SHORTCUT_KEYS.get(e.keycode)
        if action:
            e.widget.event_generate(action)
            return "break"
        return None
    widget.bind("<Control-KeyPress>", on_key, add="+")


class Switch(tk.Frame):
    """Toggle switch with a label — replaces the plain checkbox."""

    def __init__(self, parent, text: str, var: tk.BooleanVar, command=None, bold=False, wrap=0):
        bg = parent.cget("bg")
        super().__init__(parent, bg=bg, cursor="hand2")
        self.var, self.command, self.hover = var, command, False
        self.knob = tk.Label(self, bg=bg, bd=0, cursor="hand2")
        self.knob.pack(side="left", anchor="n" if wrap else "center", pady=(1, 0))
        self.label = tk.Label(self, text=clean(text), bg=bg, fg=FG, cursor="hand2", justify="left", anchor="w",
                              font=(UI, 11, "bold" if bold else "normal"), wraplength=wrap or 0)
        self.label.pack(side="left", padx=(10, 0), fill="x")
        for w in (self, self.knob, self.label):
            w.bind("<Button-1>", self._click)
            w.bind("<Enter>", lambda _e: self._hover(True))
            w.bind("<Leave>", lambda _e: self._hover(False))
        self._trace = var.trace_add("write", lambda *_a: self.paint())
        self.bind("<Destroy>", lambda e: e.widget is self and self._untrace())
        self.paint()

    def _untrace(self):
        try:
            self.var.trace_remove("write", self._trace)
        except tk.TclError:
            pass

    def _hover(self, on):
        self.hover = on
        self.paint()

    def _click(self, _e):
        self.var.set(not self.var.get())
        if self.command:
            self.command()

    def paint(self):
        img = switch_image(bool(self.var.get()), self.hover)
        if img:
            self.knob.configure(image=img)
        else:
            self.knob.configure(text="☑" if self.var.get() else "☐", fg=ACCENT, font=(UI, 14))


class Dropdown(tk.Frame):
    """Language picker: field with a flag + name; click opens a dark list with flags. Replaces ttk.Combobox."""
    ROW = 34

    def __init__(self, parent, codes: list[str], current: str, on_pick, field_bg: str | None = None):
        field_bg = field_bg or FIELD
        super().__init__(parent, bg=field_bg, highlightthickness=1, highlightbackground=EDGE, cursor="hand2")
        self.codes, self.current, self.on_pick, self.popup = codes, current, on_pick, None
        self.flag = tk.Label(self, bg=field_bg, bd=0, cursor="hand2")
        self.flag.pack(side="left", padx=(10, 8), pady=8)
        self.name = tk.Label(self, bg=field_bg, fg=FG, font=(UI, 11), anchor="w", cursor="hand2")
        self.name.pack(side="left", fill="x", expand=True)
        self.arrow = tk.Label(self, bg=field_bg, bd=0, cursor="hand2")
        self.arrow.pack(side="right", padx=(6, 10))
        for w in (self, self.flag, self.name, self.arrow):
            w.bind("<Button-1>", lambda _e: self.toggle())
            w.bind("<Enter>", lambda _e: self.popup or self.configure(highlightbackground=DIM))
            w.bind("<Leave>", lambda _e: self.popup or self.configure(highlightbackground=EDGE))
        self.bind("<Destroy>", lambda e: e.widget is self and self.close())
        self.show(current)

    def show(self, code: str):
        self.current = code
        img = flag_image(code)
        self.flag.configure(image=img or "", text="" if img else LANGS[code].get("_flag", ""))
        self.name.configure(text=LANGS[code]["_name"])
        self.arrow.configure(image=chevron_image(MUTED, up=bool(self.popup)) or "", text="" if Image else "▾")

    def toggle(self):
        if self.popup:
            self.close()
        else:
            self.open()

    def open(self):
        top = self.winfo_toplevel()
        self.update_idletasks()
        pop = self.popup = tk.Toplevel(self)
        pop.overrideredirect(True)
        pop.configure(bg=EDGE)
        inner = tk.Frame(pop, bg=PANEL, padx=4, pady=4)
        inner.pack(fill="both", expand=True, padx=1, pady=1)
        for code in self.codes:
            self._row(inner, code)
        w = self.winfo_width()
        h = len(self.codes) * self.ROW + 10
        x, y = self.winfo_rootx(), self.winfo_rooty() + self.winfo_height() + 4
        if y + h > top.winfo_rooty() + top.winfo_height():  # no room below → open upwards
            y = self.winfo_rooty() - h - 4
        pop.geometry(f"{w}x{h}+{x}+{y}")
        self.configure(highlightbackground=ACCENT)
        self.show(self.current)
        pop.bind("<Escape>", lambda _e: self.close())
        pop.bind("<ButtonPress-1>", self._outside, add="+")
        pop.focus_set()
        pop.grab_set()

    def _outside(self, e):
        x, y = e.x_root, e.y_root
        p = self.popup
        if p and not (p.winfo_rootx() <= x < p.winfo_rootx() + p.winfo_width()
                      and p.winfo_rooty() <= y < p.winfo_rooty() + p.winfo_height()):
            self.close()

    def _row(self, parent, code: str):
        on = code == self.current
        bg = SEL if on else PANEL
        row = tk.Frame(parent, bg=bg, height=self.ROW, cursor="hand2")
        row.pack(fill="x")
        row.pack_propagate(False)
        parts = [row]
        img = flag_image(code)
        f = tk.Label(row, image=img or "", text="" if img else LANGS[code].get("_flag", ""), bg=bg)
        f.pack(side="left", padx=(8, 10))
        n = tk.Label(row, text=LANGS[code]["_name"], bg=bg, fg=FG if on else SOFT,
                     font=(UI, 11, "bold" if on else "normal"), anchor="w")
        n.pack(side="left", fill="x", expand=True)
        parts += [f, n]
        if on:
            parts.append(tk.Label(row, text="✓", bg=bg, fg=ACCENT, font=(UI, 12, "bold")))
            parts[-1].pack(side="right", padx=(0, 10))
        for w in parts:
            w.bind("<Enter>", lambda _e: [x.configure(bg=CHIP_HOVER if on else CHIP) for x in parts])
            w.bind("<Leave>", lambda _e: [x.configure(bg=bg) for x in parts])
            w.bind("<ButtonRelease-1>", lambda _e, c=code: self.pick(c))

    def pick(self, code: str):
        self.close()
        if code != self.current:
            self.show(code)
            self.on_pick(code)

    def close(self):
        pop, self.popup = self.popup, None
        if pop is not None:
            try:
                pop.grab_release()
                pop.destroy()
            except tk.TclError:
                pass
        try:
            self.configure(highlightbackground=EDGE)
            self.show(self.current)
        except tk.TclError:
            pass


class SlimBar(tk.Canvas):
    """Thin rounded scrollbar (drag the thumb, click the track to jump). Works like ttk.Scrollbar."""

    def __init__(self, parent, command, bg: str | None = None, width: int = 10):
        bg = bg or BG
        super().__init__(parent, width=width, bg=bg, highlightthickness=0, bd=0)
        self.command, self.lo, self.hi, self.hover, self.drag = command, 0.0, 1.0, False, None
        self.bind("<Configure>", lambda _e: self.draw())
        self.bind("<Enter>", lambda _e: self._hover(True))
        self.bind("<Leave>", lambda _e: self._hover(False))
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<B1-Motion>", self._move)
        self.bind("<ButtonRelease-1>", lambda _e: setattr(self, "drag", None) or self.draw())

    def set(self, lo, hi):
        self.lo, self.hi = float(lo), float(hi)
        self.draw()

    def _hover(self, on):
        self.hover = on
        self.draw()

    def _thumb(self):
        h = self.winfo_height()
        y1, y2 = self.lo * h, self.hi * h
        if y2 - y1 < 24:  # keep the thumb grabbable on very long texts
            mid = (y1 + y2) / 2
            y1, y2 = max(0, mid - 12), min(h, mid + 12)
        return int(y1), int(y2)

    def draw(self):
        self.delete("all")
        if self.hi - self.lo >= 0.999:
            return
        y1, y2 = self._thumb()
        w = int(self.cget("width"))
        tw = w - 2 if (self.hover or self.drag is not None) else w - 4
        color = FAINT if self.drag is not None else FAINT2 if self.hover else TRACK
        if y2 - y1 > 2:
            self._img = rounded(tw, y2 - y1, color, radius=tw // 2)
            self.create_image((w - tw) // 2, y1, image=self._img, anchor="nw")

    def _press(self, e):
        y1, y2 = self._thumb()
        if y1 <= e.y <= y2:
            self.drag = (e.y, self.lo)
        else:
            self.command("scroll", 1 if e.y > y2 else -1, "pages")
        self.draw()

    def _move(self, e):
        if self.drag is not None and self.winfo_height():
            y0, lo = self.drag
            self.command("moveto", lo + (e.y - y0) / self.winfo_height())


class SideAction(tk.Frame):
    """Row in the sidebar: icon + text, highlighted on hover (danger → red text on hover)."""

    def __init__(self, parent, text: str, command, danger: bool = False):
        super().__init__(parent, bg=SIDE, padx=10, pady=6, cursor="hand2")
        round_corners(self, 6)
        self.command, self.danger, self.enabled = command, danger, True
        icon, rest = split_emoji(text)
        img = emoji_image(icon, 18) if icon else None
        self.icon = tk.Label(self, image=img or "", text="" if img else icon, bg=SIDE, fg=MUTED, font=(UI, 11),
                             anchor="w", cursor="hand2")
        self.icon.pack(side="left")
        self.label = tk.Label(self, text=rest, bg=SIDE, fg=MUTED, font=(UI, 11), anchor="w", cursor="hand2")
        self.label.pack(side="left", padx=(6, 0), fill="x")
        for w in (self, self.icon, self.label):
            w.bind("<Enter>", lambda _e: self.paint(True))
            w.bind("<Leave>", lambda _e: self.paint(False))
            w.bind("<ButtonRelease-1>", lambda _e: self.enabled and self.command())
        self.paint(False)

    def paint(self, hover: bool):
        hover = hover and self.enabled
        bg = SIDE_HOVER if hover else SIDE
        fg = FAINT2 if not self.enabled else (ERR if self.danger else FG) if hover else MUTED
        self.recolor(bg)
        for w in (self.icon, self.label):
            w.configure(bg=bg, fg=fg)

    def set_enabled(self, on: bool):
        if on != self.enabled:
            self.enabled = on
            cur = "hand2" if on else "arrow"
            for w in (self, self.icon, self.label):
                w.configure(cursor=cur)
            self.paint(False)


class Stream:
    """Sends everything printed (bot messages, errors) into the log window."""

    def __init__(self, q: queue.Queue, original):
        self.q, self.original = q, original

    def write(self, s):
        if s:
            self.q.put(s)
            if self.original:
                try:
                    self.original.write(s)
                except Exception:  # noqa: BLE001
                    pass
        return len(s or "")

    def flush(self):
        pass

    def isatty(self):
        return False


# ───────────────────────── server preview ─────────────────────────
def preview_tree(lang: str, tpl: str, games: list[str], builder: bool,
                 custom: dict | None = None, style: str = "classic") -> list[tuple[str, list[tuple[str, str]]]]:
    """What build_server() in bot.py will create: [(category, [(«#» or «🔊», channel name)])]."""
    custom = core.clean_custom(custom)
    own = core.custom_by_cat(tpl, custom)
    L = lambda key: clean(core.tt(lang, tpl, key))  # noqa: E731

    def text(emoji, name):
        return clean(core.styled(style, "text", emoji, name))

    def voice(emoji, name):
        return clean(core.styled(style, "voice", emoji, name))

    def cat(emoji, key):
        return clean(core.styled(style, "cat", emoji, L("cat_" + key)))

    def own_rows(cat_key):
        return [("#" if kind == "text" else "🔊", "⭐ " + clean(core.custom_channel_name(kind, emoji, name, style)))
                for kind, emoji, name in own.get(cat_key, [])]
    cats = []
    if not builder:
        cats.append((cat("📊", "stats"), [("🔊", f"👥 {L('stat_members')}: 42"), ("🔊", f"🚀 {L('stat_boosts')}: 3")]))
    info = [("welcome", "👋"), ("rules", "📜"), ("news", "📢"), ("roles", "🎭")] + ([] if builder else [("commands", "📖")])
    cats.append((cat("📌", "info"), [("#", text(e, L("ch_" + k))) for k, e in info] + own_rows("info")))
    for cat_key, cat_emoji, items in core.LAYOUTS[core.tpl_of(tpl)]:
        rows = []
        for kind, key, emoji, o in items:
            if o.get("bot") and builder:
                continue
            if kind == "topics":
                for k in games:
                    rows.append(("#", clean(core.topic_channel(k, lang, custom, style))))
                    if o.get("voice"):
                        rows.append(("🔊", voice(core.topic_meta(k, custom)[0], core.game_name(k, lang, custom))))
                continue
            for n in (range(1, o["n"] + 1) if o.get("n") else [None]):
                rows.append(("#" if kind == "text" else "🔊", clean(core.channel_name(kind, key, emoji, L, n, style))))
        rows += own_rows(cat_key)
        cats.append((cat(cat_emoji, cat_key), rows))
    cats.append((cat("🎫", "support"), [("💬" if builder else "#", text("🎫", L("ch_tickets")))] + own_rows("support")))
    cats.append((cat("🛡", "staff"), [("#", text("🔒", L("ch_admin"))), ("#", text("📋", L("ch_logs"))),
                                      ("🔊", voice("🔒", L("vc_meeting")))] + own_rows("staff")))
    return cats


# ───────────────────────── the window ─────────────────────────
# ───────────────────────── builder cats (drawn with Pillow) ─────────────────────────
CAT_FURS = {  # fur, darker stripes / outline, belly
    "ginger": ("#f6a04d", "#c86f24", "#ffe2c2"),
    "grey": ("#a9b1c6", "#6e7690", "#e9ecf5"),
    "black": ("#3b3552", "#221d33", "#6a6386"),
    "white": ("#f4f1ff", "#9d93c2", "#ffffff"),
}
HAT, HAT_DARK, PINK_NOSE = "#facc15", "#ca8a04", "#ff8fb1"


def _cat_head(d, cx, cy, r, fur, dark, light, k, hat=True, happy=False):
    """Head looking right: face, eye with a glint (or a happy «^»), pink nose, blush, whiskers,
    a yellow hard hat and the ears poking out of it."""
    s = lambda *v: tuple(round(x * k) for x in v)  # noqa: E731
    d.ellipse(s(cx - r, cy - r, cx + r, cy + r), fill=fur, outline=dark, width=k)
    d.ellipse(s(cx + r * .05, cy + r * .1, cx + r * 1.0, cy + r * .9), fill=light)  # muzzle
    if happy:
        d.arc(s(cx + r * .18, cy - r * .3, cx + r * .55, cy + r * .1), 200, 340, fill="#1b1530", width=2 * k)
    else:
        d.ellipse(s(cx + r * .2, cy - r * .35, cx + r * .5, cy + r * .15), fill="#1b1530")  # eye
        d.ellipse(s(cx + r * .27, cy - r * .3, cx + r * .38, cy - r * .17), fill="#ffffff")
    d.polygon([s(cx + r * .85, cy + r * .2), s(cx + r * 1.05, cy + r * .2), s(cx + r * .95, cy + r * .38)],
              fill=PINK_NOSE)
    d.ellipse(s(cx - r * .15, cy + r * .2, cx + r * .2, cy + r * .5), fill="#ff9bbd")  # blush
    for dy in (.35, .55):
        d.line([s(cx + r * .7, cy + r * dy), s(cx + r * 1.45, cy + r * (dy - .12))], fill=dark, width=k)
    if hat:
        d.chord(s(cx - r * 1.0, cy - r * 1.25, cx + r * .9, cy + r * .45), 180, 360, fill=HAT, outline=HAT_DARK,
                width=k)
        d.rounded_rectangle(s(cx - r * 1.15, cy - r * .45, cx + r * 1.2, cy - r * .2), radius=k * 2, fill=HAT,
                            outline=HAT_DARK, width=k)
        d.rectangle(s(cx - r * .12, cy - r * 1.2, cx + r * .1, cy - r * .5), fill=HAT_DARK)
    top = cy - (r * .75 if hat else r * .55)
    for ear in (((cx - r * 1.0, top + r * .2), (cx - r * .95, top - r * .75), (cx - r * .4, top - r * .05)),
                ((cx + r * .3, top - r * .05), (cx + r * .85, top - r * .75), (cx + r * .9, top + r * .2))):
        d.polygon([s(*pt) for pt in ear], fill=fur, outline=dark, width=k)
        mid = [(ear[0][0] + ear[2][0]) / 2, ear[0][1] - r * .02]
        d.polygon([s(*pt) for pt in (((ear[0][0] + mid[0]) / 2, mid[1]), (ear[1][0], ear[1][1] + r * .35),
                                     ((ear[2][0] + mid[0]) / 2, mid[1]))], fill="#ff9bbd")


def cat_pil(fur_name: str, pose: str, frame: int, brick: str | None = None, px: int = 46):
    """A small cartoon cat in a hard hat, looking right.
    pose: walk (frame 0/1 = legs) · hammer (frame 0 = up, 1 = hit) · cheer (paws up)."""
    if Image is None:
        return None
    fur, dark, light = CAT_FURS[fur_name]
    k, W, H = 4, 64, 56
    im = Image.new("RGBA", (W * k, H * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s = lambda *v: tuple(round(x * k) for x in v)  # noqa: E731
    if pose in ("walk", "cheer"):
        d.line([s(14, 36), s(7, 30), s(5, 21), s(9, 14)], fill=dark, width=8 * k, joint="curve")  # tail
        d.line([s(14, 36), s(7, 30), s(5, 21), s(9, 14)], fill=fur, width=5 * k, joint="curve")
        sw = (3 if frame else -3) if pose == "walk" else 0
        for i, x in enumerate((17, 24, 34, 41)):
            off = sw if i % 2 == 0 else -sw
            d.rounded_rectangle(s(x + off - 2.5, 38, x + off + 2.5, 50), radius=2 * k, fill=fur, outline=dark,
                                width=k)
        d.ellipse(s(12, 26, 46, 44), fill=fur, outline=dark, width=k)  # body
        d.ellipse(s(20, 34, 40, 44), fill=light)
        for x in (22, 28, 34):  # stripes
            d.arc(s(x - 4, 25, x + 4, 33), 200, 340, fill=dark, width=2 * k)
        if brick:  # a brick on its back, the colour of the window theme
            d.rounded_rectangle(s(17, 14, 37, 25), radius=2 * k, fill=brick, outline=_mix(brick, "#000000", .35),
                                width=k)
            d.line([s(19, 17), s(35, 17)], fill=_mix(brick, "#ffffff", .45), width=k)
        _cat_head(d, 47, 24, 11, fur, dark, light, k, happy=pose == "cheer")
    else:  # sitting and hammering
        d.line([s(22, 52), s(10, 52), s(5, 45), s(8, 39)], fill=dark, width=8 * k, joint="curve")
        d.line([s(22, 52), s(10, 52), s(5, 45), s(8, 39)], fill=fur, width=5 * k, joint="curve")
        d.ellipse(s(13, 24, 41, 54), fill=fur, outline=dark, width=k)
        d.ellipse(s(21, 32, 39, 53), fill=light)
        for x in (31, 37):
            d.rounded_rectangle(s(x - 3, 47, x + 3, 54), radius=2 * k, fill=fur, outline=dark, width=k)
        a = math.radians(-70 if frame == 0 else 25)
        sx, sy = 36, 33
        hx, hy = sx + 11 * math.cos(a), sy + 11 * math.sin(a)
        ex, ey = hx + 13 * math.cos(a), hy + 13 * math.sin(a)
        d.line([s(hx, hy), s(ex, ey)], fill="#8b5a2b", width=3 * k)  # handle
        px_, py_ = -math.sin(a), math.cos(a)
        d.polygon([s(ex + px_ * 6 - math.cos(a) * 3, ey + py_ * 6 - math.sin(a) * 3),
                   s(ex + px_ * 6 + math.cos(a) * 3, ey + py_ * 6 + math.sin(a) * 3),
                   s(ex - px_ * 6 + math.cos(a) * 3, ey - py_ * 6 + math.sin(a) * 3),
                   s(ex - px_ * 6 - math.cos(a) * 3, ey - py_ * 6 - math.sin(a) * 3)],
                  fill="#9aa3b5", outline="#4b5263")
        d.line([s(sx, sy), s(hx, hy)], fill=dark, width=7 * k)  # arm
        d.line([s(sx, sy), s(hx, hy)], fill=fur, width=5 * k)
        d.ellipse(s(hx - 3.5, hy - 3.5, hx + 3.5, hy + 3.5), fill=fur, outline=dark, width=k)
        _cat_head(d, 28, 20, 11, fur, dark, light, k)
    im = im.crop(im.getbbox())
    scale = px / (H * k)
    return im.resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))), Image.LANCZOS)


def cat_image(fur: str, pose: str, frame: int, brick: str | None = None, px: int = 46, flip: bool = False):
    key = ("cat", fur, pose, frame, brick, px, flip)
    if key not in _IMG_CACHE:
        im = cat_pil(fur, pose, frame, brick, px)
        if im is not None and flip:
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
        _IMG_CACHE[key] = ImageTk.PhotoImage(im) if im is not None else None
    return _IMG_CACHE[key]


# ───────────────────────── build animation ─────────────────────────
def canvas_round(c: tk.Canvas, x1, y1, x2, y2, r, **kw):
    """Rounded rectangle on a canvas (a smooth polygon)."""
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    if r < 1:
        return c.create_rectangle(x1, y1, x2, y2, **kw)
    pts = (x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2, x1, y2,
           x1, y2 - r, x1, y1 + r, x1, y1)
    return c.create_polygon(pts, smooth=True, **kw)


class BuildAnim:
    """What the build animation on the «Run» page shows. It lives on the window, so it survives a rebuild
    of the page (language / theme change). Phases: idle → connect → online / build → done / fail → idle."""
    BUILD_STEPS = ("step_cleanup", "step_roles", "step_channels", "step_messages")
    TAU = {"step_cleanup": 2.5, "step_roles": 6, "step_channels": 16, "step_messages": 6, "step_builtin": 8,
           "step_commands": 4}  # how long a step usually takes (s) → how fast the bar creeps on

    def __init__(self):
        self.phase, self.t0 = "idle", 0.0
        self.reset()

    def reset(self):
        # the real server as the bot changes it: id → [kind, name, category id, position, born, died, new]
        self.items: dict[int, list] = {}
        self.roles: list[tuple[str, int, float]] = []  # (name, colour, when) — roles the bot made / updated
        self.last_born = 0.0
        self.steps: list[str] = []
        self.labels: dict[str, str] = {}
        self.step_i, self.step_t = -1, 0.0
        self.p = 0.0  # progress on the screen 0…1
        self.name, self.icon = "", None
        self.scroll = 0.0
        self.parts: list[list] = []  # confetti
        self.until = 0.0  # hide at this time (0 = keep)

    def set(self, phase: str, until: float = 0.0):
        self.phase, self.t0, self.until = phase, time.time(), (time.time() + until if until else 0.0)

    def start(self, info: dict):
        self.reset()
        lang, tpl = info["lang"], info["tpl"]
        now = time.time()
        for n, (cid, kind, name, parent, pos) in enumerate(info.get("existing") or []):
            # what is on the server right now slides in quickly, top to bottom
            self.items[cid] = [kind, clean(name), parent, pos, now + min(n, 40) * 0.025, 0.0, False]
        self.steps = list(self.BUILD_STEPS) + ["step_builtin" if info["builder"] else "step_commands"]
        self.labels = {k: clean(core.tt(lang, tpl, k)).rstrip(".… ") for k in self.steps}
        self.name = info["name"]
        self.icon = circle_image(info.get("icon"), 40, initials(self.name), ACCENT)
        self.set("build")

    def step(self, key: str):
        if self.phase == "build" and key in self.steps:
            self.step_i, self.step_t = self.steps.index(key), time.time()

    def event(self, kind: str, data):
        """A live event from the bot: a channel made / deleted, a role, the new name and icon."""
        if self.phase != "build":
            return
        now = time.time()
        if kind == "channel":
            cid, ck, name, parent, pos = data
            born = max(now, self.last_born + 0.09)  # several at once still appear one after another
            self.last_born = born
            self.items[cid] = [ck, clean(name), parent, pos, born, 0.0, True]
        elif kind == "delete" and data in self.items:
            self.items[data][5] = now
        elif kind == "role":
            self.roles.append((clean(data[0]), int(data[1]), now))
        elif kind == "guild":
            self.name = data[0] or self.name
            if data[1]:
                self.icon = circle_image(data[1], 40, initials(self.name), ACCENT)

    def rows(self, now: float) -> list[int]:
        """The channel list in Discord's order: loose channels, then each category with its channels
        (text first, then voice). Only what has already appeared; deleted ones stay for their fade-out."""
        live = {i: it for i, it in self.items.items() if it[4] <= now and (not it[5] or now - it[5] < 0.5)}
        for i in [i for i, it in self.items.items() if it[5] and now - it[5] >= 0.5]:
            del self.items[i]
        key = lambda i: (live[i][0] == "🔊", live[i][3])  # noqa: E731
        cats = sorted((i for i, it in live.items() if it[0] == "cat"), key=lambda i: live[i][3])
        loose = sorted((i for i, it in live.items() if it[0] != "cat" and it[2] not in live), key=key)
        out = list(loose)
        for c in cats:
            out.append(c)
            out += sorted((i for i, it in live.items() if it[0] != "cat" and it[2] == c), key=key)
        return out

    def counts(self) -> tuple[int, int, int, int]:
        new = [it for it in self.items.values() if it[6] and not it[5]]
        return (sum(1 for it in new if it[0] == "cat"), sum(1 for it in new if it[0] in ("#", "💬")),
                sum(1 for it in new if it[0] == "🔊"), len(self.roles))

    def finish(self, name: str):
        if self.phase != "build":
            return
        self.name = name or self.name
        self.step_i = len(self.steps)
        self.set("done", 9)
        colors = [ACCENT, PINK, LINK, OK, WARN, "#ffffff", ACCENT_HOVER, PINK_HOVER]
        for _ in range(150):  # confetti: bursts from both lower corners + a rain from the top
            side = random.random()
            if side < 0.35:
                x, y, vx, vy = 0.0, 1.0, random.uniform(0.25, 0.75), random.uniform(-1.5, -0.8)
            elif side < 0.7:
                x, y, vx, vy = 1.0, 1.0, -random.uniform(0.25, 0.75), random.uniform(-1.5, -0.8)
            else:
                x, y, vx, vy = random.random(), -random.uniform(0, 0.6), random.uniform(-0.1, 0.1), random.uniform(0, 0.2)
            self.parts.append([x, y, vx, vy, random.choice(colors), random.uniform(0, 6.3), random.uniform(6, 11)])

    # how far the build is (0…1): each step owns an equal part of the bar and creeps through it
    def goal(self, now: float) -> float:
        if self.phase == "done":
            return 1.0
        n = max(1, len(self.steps))
        if self.step_i < 0:
            return 0.02
        tau = self.TAU.get(self.steps[min(self.step_i, n - 1)], 5)
        return min(1.0, (self.step_i + 0.92 * (1 - math.exp(-(now - self.step_t) / tau))) / n)



class BuildShow(tk.Canvas):
    """The animated card: a Discord-like server on the left that fills with channels, the steps on the right."""
    H = 300

    def __init__(self, master, anim: BuildAnim):
        super().__init__(master, bg=PANEL, height=self.H, highlightthickness=0, bd=0)
        self.a = anim
        self.f_title = tkfont.Font(family=HEAD, size=15, weight="bold")
        self.f_row = tkfont.Font(family=UI, size=10)
        self.f_cat = tkfont.Font(family=UI, size=8, weight="bold")
        self.f_small = tkfont.Font(family=UI, size=9)
        self.f_head = tkfont.Font(family=UI, size=10, weight="bold")
        self.last = time.time()
        self.bind("<Button-1>", lambda _e: self.a.phase in ("done", "fail", "online") and self.a.set("idle"))

    def fit(self, text: str, font, width: int) -> str:
        if font.measure(text) <= width:
            return text
        while text and font.measure(text + "…") > width:
            text = text[:-1]
        return text + "…"

    def draw(self):
        now = time.time()
        dt, self.last = min(0.1, now - self.last), now
        a, W, H = self.a, self.winfo_width(), self.H
        self.delete("all")
        if W < 300:
            return
        t = now - a.t0
        a.p += (a.goal(now) - a.p) * min(1.0, dt * (6 if a.phase == "done" else 3))
        # soft neon glow in the background
        for i in range(5):
            r = 140 + i * 40 + 12 * math.sin(now * 1.3 + i)
            self.create_oval(W * 0.72 - r, H * 0.5 - r * 0.6, W * 0.72 + r, H * 0.5 + r * 0.6, outline="",
                             fill=_mix(PANEL, ACCENT if i % 2 else PINK, 0.05 - i * 0.008))
        left = min(600, int(W * 0.56))
        self.draw_server(14, 14, left, H - 14, now, t)
        self.draw_side(left + 26, 18, W - 22, H - 18, now, t)
        if a.parts:
            self.draw_confetti(W, H, dt, now)

    # ── left: the server as Discord shows it ──
    def draw_server(self, x1, y1, x2, y2, now, t):
        a = self.a
        canvas_round(self, x1, y1, x2, y2, 14, fill=SIDE, outline=EDGE)
        # server rail
        rail = x1 + 58
        self.create_rectangle(x1 + 10, y1 + 1, rail, y2 - 1, fill=_mix(SIDE, "#000000", 0.35), outline="")
        cx, cy = (x1 + 10 + rail) / 2, y1 + 34
        busy = a.phase in ("connect", "build")
        if busy:  # a pulsing ring around the server that is being built
            for k in range(2):
                ph = ((now * 0.9 + k * 0.5) % 1.0)
                r = 22 + ph * 12
                self.create_oval(cx - r, cy - r, cx + r, cy + r, outline=_mix(ACCENT, SIDE, ph), width=2)
        self.create_rectangle(x1 + 10, cy - 10, x1 + 13, cy + 10, fill=FG, outline="")
        if a.icon is not None and a.phase in ("build", "done", "fail"):
            self.create_image(cx, cy, image=a.icon)
        else:
            canvas_round(self, cx - 20, cy - 20, cx + 20, cy + 20, 14, fill=ACCENT, outline="")
            self.create_text(cx, cy, text="GZ", fill="white", font=self.f_head)
        for k in range(3):  # other servers (grey)
            yy = cy + 54 + k * 48
            if yy + 20 < y2 - 6:
                self.create_oval(cx - 18, yy - 18, cx + 18, yy + 18, fill=_mix(SIDE, FG, 0.08), outline="")
        # channel column
        cx1, cx2 = rail + 12, x2 - 12
        name = a.name if a.phase in ("build", "done", "fail") else "Discord"
        self.create_text(cx1, y1 + 20, text=self.fit(name, self.f_head, cx2 - cx1), anchor="w", fill=FG,
                         font=self.f_head)
        self.create_line(rail + 1, y1 + 38, x2 - 1, y1 + 38, fill=_mix(SIDE, FG, 0.07))
        top, bottom, rh = y1 + 48, y2 - 50, 19
        self.draw_walker(cx1 - 4, cx2, y2 - 8, now)
        rows = a.rows(now) if a.phase in ("build", "done", "fail") else []
        if not rows:
            for k in range(int((bottom - top) / rh)):  # «loading» skeleton with a moving shine
                yy = top + k * rh + 5
                w = (cx2 - cx1) * (0.45 + 0.4 * ((k * 37) % 10) / 10) - (30 if k % 4 == 0 else 0)
                shine = 0.5 + 0.5 * math.sin(now * 4 - k * 0.6)
                x0 = cx1 + (0 if k % 4 == 0 else 14)
                canvas_round(self, x0, yy, x0 + w, yy + 9, 4, fill=_mix(SIDE, FG, 0.05 + 0.06 * shine), outline="")
            return
        # follow what the bot touches right now: the newest channel (or the one being deleted)
        focus = max(range(len(rows)), key=lambda i: max(a.items[rows[i]][4], a.items[rows[i]][5]))
        vis = int((bottom - top) / rh)
        want = min(max(0, focus - vis + 3), max(0, len(rows) - vis)) * rh
        a.scroll += (want - a.scroll) * 0.18
        newest_y = None
        for i, cid in enumerate(rows):
            y = top + i * rh - a.scroll
            if y < top - 2 or y > bottom - rh + 4:
                continue
            kind, text, _parent, _pos, born, died, new = a.items[cid]
            k = min(1.0, (now - born) / 0.35)  # fade + slide in
            ease = 1 - (1 - k) ** 3
            if died:  # deleted: turns red and slides away
                gone = min(1.0, (now - died) / 0.5)
                ease = 1 - gone
            x = cx1 + (0 if kind == "cat" else 10) + 18 * (1 - ease) * (-1 if died else 1)
            if died:
                canvas_round(self, cx1 - 4, y + 2, cx2, y + rh - 2, 5, fill=_mix(SIDE, ERR, 0.35 * ease), outline="")
            elif k < 1 and new:  # a glowing «brick» lands first
                canvas_round(self, x - 2, y + 2, x + min(cx2 - x, 60 + 120 * ease), y + rh - 3, 5,
                             fill=_mix(SIDE, ACCENT, 0.5 * (1 - ease) + 0.1), outline="")
            fresh = new and now - born < 1.5 and not died
            if kind == "cat":
                self.create_text(x, y + rh / 2 + 1, anchor="w", fill=_mix(SIDE, FG if fresh else DIM, ease),
                                 font=self.f_cat, text=self.fit("▾ " + text.upper(), self.f_cat, cx2 - x - 50))
            else:
                mark = {"🔊": "🔊", "💬": "💬"}.get(kind, "#")
                self.create_text(x, y + rh / 2, anchor="w", fill=_mix(SIDE, DIM, ease), font=self.f_row, text=mark)
                self.create_text(x + 20, y + rh / 2, anchor="w", font=self.f_row,
                                 fill=_mix(SIDE, ERR if died else FG if fresh else MUTED, ease),
                                 text=self.fit(text, self.f_row, cx2 - x - 64))
            if new and not died and i == focus:
                newest_y = y + rh / 2
        if newest_y is not None and a.phase in ("build", "done"):
            hit = int(now / 0.2) % 2 if a.phase == "build" else 0
            pose = "hammer" if a.phase == "build" else "cheer"
            bounce = abs(math.sin(now * 6)) * 8 if a.phase == "done" else 0
            img = cat_image("grey", pose, hit, px=40, flip=True)
            if img:
                self.create_image(cx2 - 4, newest_y + 6 - bounce, image=img, anchor="se")
            if hit:  # sparks where the hammer hits
                sx, sy = cx2 - 39, newest_y + 3
                for k in range(4):
                    ang = now * 9 + k * 1.57
                    self.create_line(sx, sy, sx + 7 * math.cos(ang), sy + 7 * math.sin(ang), fill=HAT, width=2)

    def draw_walker(self, x1, x2, floor, now):
        """A ginger cat walks back and forth under the channels, carrying bricks (jumps for joy when done)."""
        a = self.a
        self.create_line(x1, floor + 1, x2, floor + 1, fill=_mix(SIDE, FG, 0.08), dash=(4, 3))
        span = max(1.0, x2 - x1 - 40)
        pos = (now * 38) % (2 * span)
        right = pos < span
        x = x1 + 20 + (pos if right else 2 * span - pos)
        if a.phase == "done":
            img = cat_image("ginger", "cheer", 0, px=40, flip=False)
            y = floor - abs(math.sin(now * 5)) * 12
            x = (x1 + x2) / 2
        else:
            brick = ACCENT if a.phase == "build" else None
            img = cat_image("ginger", "walk", int(now / 0.16) % 2, brick, px=40, flip=not right)
            y = floor - abs(math.sin(now * 12.5)) * 1.5
        if img:
            self.create_image(x, y, image=img, anchor="s")

    # ── right: what is happening ──
    def draw_side(self, x1, y1, x2, y2, now, t):
        a = self.a
        bob = 3 * math.sin(now * 3)
        if a.phase == "connect":
            emoji, title, color = "🔌", tr("gui_anim_connect"), FG
        elif a.phase == "online":
            emoji, title, color = "✅", clean(tr("gui_status_on")).lstrip("⚪🟡🟢 "), FG
        elif a.phase == "done":
            emoji, title, color = "🎉", tr("gui_anim_done", name=a.name), FG
        elif a.phase == "fail":
            emoji, title, color = "⚠️", tr("gui_anim_fail"), ERR
        else:
            i = min(max(a.step_i, 0), len(a.steps) - 1)
            emoji, title, color = "🏗️", a.labels.get(a.steps[i], ""), FG
        img = emoji_image(clean(emoji), 34)
        if a.phase in ("connect", "build"):  # dots orbiting the emoji
            for k in range(3):
                ang = now * 3.2 + k * 2.09
                ox, oy = x1 + 20 + 27 * math.cos(ang), y1 + 22 + bob + 27 * math.sin(ang)
                self.create_oval(ox - 3, oy - 3, ox + 3, oy + 3, fill=(ACCENT, PINK, LINK)[k], outline="")
        if img:
            self.create_image(x1 + 20, y1 + 22 + (bob if a.phase in ("connect", "build") else 0), image=img)
        tx = x1 + 58
        self.create_text(tx, y1 + 22, anchor="w", fill=color, font=self.f_title,
                         text=self.fit(clean(title), self.f_title, x2 - tx))
        # progress bar: neon gradient, a shine running over it
        by, bh = y1 + 64, 12
        canvas_round(self, x1, by, x2, by + bh, 6, fill=TRACK, outline="")
        bw = x2 - x1
        if a.phase == "connect":  # unknown length → a piece sliding back and forth
            ph = (math.sin(now * 2.4) + 1) / 2
            s1 = x1 + ph * bw * 0.7
            canvas_round(self, s1, by, s1 + bw * 0.3, by + bh, 6, fill=ACCENT, outline="")
        else:
            p = 1.0 if a.phase == "online" else a.p
            fw = max(bh, bw * p)
            seg = 28
            for k in range(seg):  # the gradient
                sx1, sx2 = x1 + fw * k / seg, x1 + fw * (k + 1) / seg + 1
                canvas_round(self, sx1, by, sx2, by + bh, 6 if k in (0, seg - 1) else 0,
                             fill=_mix(ACCENT, PINK, k / seg), outline="")
            if a.phase == "build":
                sh = x1 + ((now * 0.6) % 1.2 - 0.1) * fw
                if x1 < sh < x1 + fw - 10:
                    self.create_rectangle(sh, by + 2, min(sh + 26, x1 + fw - 4), by + bh - 2, outline="",
                                          fill=_mix(PINK, "#ffffff", 0.35))
            if a.phase != "online":
                self.create_text(x2, by + bh + 12, anchor="e", fill=MUTED, font=self.f_small,
                                 text=f"{round(p * 100)}%")
            if a.phase in ("build", "done"):  # a black cat pushes the end of the bar forward
                done = a.phase == "done"
                img = cat_image("white", "cheer" if done else "walk", int(now / 0.18) % 2, px=28)
                if img:
                    hop = abs(math.sin(now * 5)) * 7 if done else abs(math.sin(now * 11)) * 1.2
                    self.create_image(min(x1 + fw, x2 - 8) - 2, by + 3 - hop, image=img, anchor="se")
        # the steps checklist
        if a.steps and a.phase in ("build", "done", "fail"):
            yy = by + bh + 14
            for k, key in enumerate(a.steps):
                y = yy + k * 19
                if y > y2 - 30:
                    break
                done = k < a.step_i or a.phase == "done"
                cur = k == a.step_i and a.phase == "build"
                if done:
                    self.create_text(x1 + 6, y, text="✓", fill=OK, font=self.f_head)
                elif cur:
                    r = 4 + 1.5 * math.sin(now * 6)
                    self.create_oval(x1 + 6 - r, y - r, x1 + 6 + r, y + r, fill=PINK, outline="")
                else:
                    self.create_oval(x1 + 3, y - 3, x1 + 9, y + 3, outline=FAINT, width=1)
                self.create_text(x1 + 20, y, anchor="w", font=self.f_small,
                                 fill=FG if cur else (MUTED if done else FAINT),
                                 text=self.fit(a.labels.get(key, key), self.f_small, x2 - x1 - 70))
            # the roles the bot really made, as coloured pills (newest last, the latest ones that fit)
            ry = yy + len(a.steps) * 19 + 4
            if a.roles and ry < y2 - 40:
                self.create_text(x1, ry, anchor="w", fill=DIM, font=self.f_cat, text=tr("gui_roles").upper())
                pills, x, line, lines = [], x1 + self.f_cat.measure(tr("gui_roles").upper()) + 10, 0, 2
                for name, color, born in reversed(a.roles):
                    w = self.f_small.measure(name) + 24
                    if x + w > x2:
                        line += 1
                        x = x1
                        if line >= lines or ry + line * 22 > y2 - 30:
                            break
                    pills.append((x, ry + line * 22, w, name, color, born))
                    x += w + 6
                for x, y, w, name, color, born in pills:
                    k = min(1.0, (now - born) / 0.3)
                    ease = 1 - (1 - k) ** 3
                    col = f"#{color:06x}" if color else MUTED
                    canvas_round(self, x, y - 9, x + w * ease, y + 9, 9, fill=_mix(PANEL, CHIP, ease), outline="")
                    if k > 0.5:
                        self.create_oval(x + 7, y - 4, x + 15, y + 4, fill=col, outline="")
                        self.create_text(x + 19, y, anchor="w", font=self.f_small, fill=_mix(PANEL, FG, ease),
                                         text=name)
            # real counters: what the bot has made so far
            c, tx_, v, r = a.counts()
            text = tr("gui_preview_hint", c=c, t=tx_, v=v, r=r)
            self.create_text(x1, y2 - 6, anchor="w", fill=DIM, font=self.f_small, text=clean(text))
        elif a.phase == "connect":
            self.create_text(x1, by + bh + 26, anchor="nw", fill=DIM, font=self.f_small, width=x2 - x1,
                             text=clean(tr("gui_status_starting")).lstrip("⚪🟡🟢 "))

    def draw_confetti(self, W, H, dt, now):
        alive = []
        for pt in self.a.parts:
            pt[3] += 1.1 * dt  # gravity
            pt[0] += pt[2] * dt
            pt[1] += pt[3] * dt
            pt[2] *= 0.99
            if pt[1] < 1.15:
                alive.append(pt)
            x, y, w = pt[0] * W, pt[1] * H, pt[6] * abs(math.sin(now * 7 + pt[5]))
            if pt[5] > 4.5:  # some are round
                self.create_oval(x - 3, y - 3, x + 3, y + 3, fill=pt[4], outline="")
            else:
                self.create_rectangle(x - w / 2, y - 2.5, x + w / 2 + 1, y + 2.5, fill=pt[4], outline="")
        self.a.parts = alive



class App(tk.Tk):
    PAGES = ("gui_tab_bot", "gui_tab_guild", "gui_tab_design", "gui_tab_run")
    PAGE_EMOJI = ("🤖", "🏠", "🎨", "🚀")

    def __init__(self):
        super().__init__()
        if CONFIG.get("language") not in LANGS:
            CONFIG["language"] = core.detect_lang()
            save()
        # fits small laptop screens too (e.g. 1366×768): never bigger than the screen, opened in the middle
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(1220, sw - 40), min(840, sh - 90)
        self.geometry(f"{w}x{h}+{max((sw - w) // 2, 0)}+{max((sh - h) // 2 - 20, 0)}")
        self.minsize(min(1060, w), min(700, h))
        self.configure(bg=BG)
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.option_add("*Font", (UI, 11))

        # state that survives a language switch (the whole UI is rebuilt then)
        self.token = tk.StringVar(value=os.getenv("DISCORD_TOKEN") or CONFIG.get("token", ""))
        self.remember = tk.BooleanVar(value=CONFIG.get("remember_token", True))
        self.guild = tk.StringVar(value=str(CONFIG.get("guild_id", "")))
        plan = CONFIG.get("auto_setup") or {}
        self.auto = tk.BooleanVar(value=bool(plan) or "guild_id" not in CONFIG)
        self.server_lang = tk.StringVar(value=plan.get("lang", CONFIG["language"]))
        self.tpl = tk.StringVar(value=core.tpl_of(plan.get("template")))
        self.ch_style = tk.StringVar(value=core.style_of(plan.get("style")))
        # ticks of every server type are kept, so switching the type back and forth loses nothing
        # your own topics / names / channels (see core.clean_custom)
        self.custom = core.clean_custom(plan.get("custom"))
        picked = [k for k in plan.get("games") or [] if k in core.all_topics(self.tpl.get(), self.custom)]
        self.games = {}
        for kind in TEMPLATES:
            chosen = picked if kind == self.tpl.get() and picked else core.default_topics(kind)
            self.games.update({k: tk.BooleanVar(value=k in chosen) for k in core.topics_of(kind)})
        self.games.update({k: tk.BooleanVar(value=k in picked or not picked) for k in self.custom["topics"]})
        self.icon_path = tk.StringVar(value=plan.get("icon") or "")
        self.banner_path = tk.StringVar(value=plan.get("banner") or "")
        self.tagline = tk.StringVar(value=plan.get("tagline") or "")
        self.name = tk.StringVar(value=plan.get("name") or "")
        for var in (self.tagline, self.name):  # the drawn banner shows the name and the tagline
            var.trace_add("write", lambda *_a: self.update_art(delay=600))
        self.wipe = tk.BooleanVar(value=bool(plan.get("wipe")))
        self.builder = tk.BooleanVar(value=plan.get("builder", True))
        self.app_info: dict | None = None
        self.guilds: list | None = None
        self.bot_msg: tuple[str, str] = ("", MUTED)
        self.log_text = ""
        self.page_idx = 0
        self.nav_state = None
        self.pics: dict = {}  # avatar / server icons (Tk images must be kept alive)
        self.pic_data: dict = {}

        # bot thread
        self.q: queue.Queue = queue.Queue()
        sys.stdout = Stream(self.q, sys.__stdout__)
        sys.stderr = Stream(self.q, sys.__stderr__)
        self.loop: asyncio.AbstractEventLoop | None = None
        self.client: core.DSGameZoneBot | None = None
        self.thread: threading.Thread | None = None
        self.status = "off"
        self.started_at = 0.0
        self.built: tuple[str, bool] | None = None  # (server name, builder) → «server ready» banner
        self.events: queue.Queue = queue.Queue()
        core.ON_BUILT = lambda name, builder: self.events.put((name, builder))
        self.anim = BuildAnim()  # the build animation on the «Run» page
        self.steps: queue.Queue = queue.Queue()
        core.ON_STEP = lambda step, info: self.steps.put((step, info))
        self._anim_running = False

        apply_theme(CONFIG.get("theme"))
        self.configure(bg=BG)
        self.set_icon()
        self.dark_title_bar()
        self.style()
        self.build()
        for n in range(4):
            self.bind_all(f"<Control-Key-{n + 1}>", lambda _e, n=n: self.show_page(n))
        self.bind_all("<F5>", lambda _e: self.stop_bot() if self.status != "off" else self.start_bot())
        self.set_alpha(0.0)  # appears softly once it is drawn
        self.after(40, lambda: (self.update(), self.fade_in()))
        self.after(100, self.pump)
        if self.token.get().count(".") == 2:
            self.after(300, self.check_token)

    # ───────────────────────── look ─────────────────────────
    def dark_title_bar(self, win=None):
        """Windows 10/11: dark window title bar in the colour of the sidebar (instead of the white one)."""
        if os.name != "nt":
            return
        win = win or self
        try:
            import ctypes
            win.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
            dwm = ctypes.windll.dwmapi
            on = ctypes.c_int(1)
            for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (new / old Windows 10 number)
                if dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(on), 4) == 0:
                    break
            r, g, b = (int(SIDE[i:i + 2], 16) for i in (1, 3, 5))
            color = ctypes.c_int(r | g << 8 | b << 16)
            dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(color), 4)  # DWMWA_CAPTION_COLOR (Windows 11)
        except Exception:  # noqa: BLE001  (old Windows → normal title bar)
            pass

    def set_icon(self):
        self.logo = None
        if Image is None or core.art is None:
            return
        try:
            im = Image.open(io.BytesIO(core.art.app_logo())).convert("RGBA")
            self.icon_img = ImageTk.PhotoImage(im.resize((64, 64), Image.LANCZOS))
            self.iconphoto(True, self.icon_img)
            mask = Image.new("L", (120, 120), 0)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, 119, 119), radius=30, fill=255)
            small = im.resize((120, 120), Image.LANCZOS)
            small.putalpha(mask)
            self.logo = ImageTk.PhotoImage(small.resize((46, 46), Image.LANCZOS))
        except Exception:  # noqa: BLE001
            pass

    def style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=BG, foreground=FG, fieldbackground=FIELD, font=(UI, 11), bordercolor=EDGE)
        s.configure("TFrame", background=BG)
        s.configure("TLabel", background=BG, foreground=FG)

    def neon_badge(self):
        key = ("nbadge", ACCENT, PINK)
        if key not in _IMG_CACHE:
            _IMG_CACHE[key] = ImageTk.PhotoImage(neon_pil(26, 26, 13))
        return _IMG_CACHE[key]

    def neon_line(self, label: tk.Label, width: int, part: float = 1.0):
        if Image is None or width < 10:
            return
        self._line_w = width
        part = round(part * 12) / 12
        key = ("nline", width, ACCENT, PINK, part)
        if key not in _IMG_CACHE and part < 1:
            self.neon_line(label, width)  # the full line first, then a cut of it
            full = _IMG_CACHE[("nline_pil", width, ACCENT, PINK)]
            cut = Image.new("RGBA", full.size, (0, 0, 0, 0))
            w = max(1, round(width * part))
            cut.paste(full.crop((0, 0, w, full.height)), (0, 0))
            _IMG_CACHE[key] = ImageTk.PhotoImage(cut)
        if key not in _IMG_CACHE:
            im = Image.new("RGBA", (width, 6), (0, 0, 0, 0))
            core_line = Image.composite(Image.new("RGBA", (width, 2), ACCENT), Image.new("RGBA", (width, 2), PINK),
                                        Image.linear_gradient("L").rotate(-90).resize((width, 2)))
            # full colour on the left, fading out over the right third
            core_line.putalpha(Image.linear_gradient("L").rotate(-90).resize((width, 2)).point(lambda v: min(255, v * 3)))
            halo = Image.new("RGBA", (width, 6), (0, 0, 0, 0))
            halo.paste(core_line, (0, 2))
            im.alpha_composite(halo.filter(ImageFilter.GaussianBlur(2)))
            im.alpha_composite(halo)
            _IMG_CACHE[("nline_pil", width, ACCENT, PINK)] = im
            _IMG_CACHE[key] = ImageTk.PhotoImage(im)
        label.configure(image=_IMG_CACHE[key], height=6)

    def lbl(self, parent, text="", fg=None, size=11, bold=False, **kw) -> tk.Label:
        """Label; a leading emoji is drawn in colour. Big sizes use the display font."""
        fg = fg or FG
        label = tk.Label(parent, bg=parent.cget("bg"), fg=fg,
                         font=(HEAD if size >= 15 else UI, size, "bold" if bold else "normal"), **kw)
        set_label(label, text, size)
        return label

    def text_box(self, parent, text: str) -> tk.Text:
        """Read-only help text where links are clickable."""
        text = tidy(text)
        box = tk.Text(parent, wrap="word", height=text.count("\n") + 1, bg=parent.cget("bg"), fg=MUTED,
                      relief="flat", font=(UI, 11), padx=0, pady=0, cursor="arrow", highlightthickness=0,
                      spacing1=2, spacing3=2)
        pos = 0
        for m in URL_RE.finditer(text):
            box.insert("end", text[pos:m.start()])
            tag = f"url{m.start()}"
            box.insert("end", m.group(0), ("link", tag))
            box.tag_bind(tag, "<Button-1>", lambda _e, u=m.group(0): webbrowser.open(u))
            pos = m.end()
        box.insert("end", text[pos:])
        box.tag_configure("link", foreground=LINK, underline=True)
        box.tag_bind("link", "<Enter>", lambda _e: box.configure(cursor="hand2"))
        box.tag_bind("link", "<Leave>", lambda _e: box.configure(cursor="arrow"))
        box.configure(state="disabled")

        def fit(_e=None):  # grow to fit the wrapped lines
            try:
                lines = box.count("1.0", "end", "displaylines")[0]
                box.configure(height=max(lines, 1))
            except (tk.TclError, TypeError):
                pass
        box.bind("<Configure>", lambda _e: box.after_idle(fit))
        return box

    def card(self, parent, title: str = "", hint: str = "", grid: tuple[int, int] | None = None) -> tk.Frame:
        """Panel with a bold title. grid=(row, column) → cards side by side."""
        outer = round_corners(tk.Frame(parent, bg=PANEL, padx=18, pady=14))
        if grid is None:
            outer.pack(fill="x", pady=(0, 12))
        else:
            r, c = grid
            outer.grid(row=r, column=c, sticky="nsew", padx=(0, 6) if c == 0 else (6, 0), pady=(0, 12))
        outer.head = tk.Frame(outer, bg=PANEL)
        if title:
            outer.head.pack(fill="x", pady=(0, 10))
            self.lbl(outer.head, title, size=12, bold=True).pack(side="left")
            if hint:
                self.lbl(outer.head, hint, fg=DIM).pack(side="left", padx=8)
        return outer

    def toast(self, text: str, color: str = OK):
        """Small message at the bottom of the window that disappears by itself."""
        t = tk.Label(self, text=clean(text), bg=TOAST, fg="white", font=(UI, 11, "bold"), padx=16, pady=9,
                     highlightthickness=1, highlightbackground=color)
        t.place(relx=0.6, rely=1.0, y=40, anchor="s")
        t.lift()
        tween(t, ("toast", id(t)), 260, lambda k: t.place_configure(y=40 - 64 * k))

        def away():
            tween(t, ("toast", id(t)), 220, lambda k: t.place_configure(y=-24 + 64 * k), t.destroy)
        self.after(1800, away)

    # ───────────────────────── layout ─────────────────────────
    def build(self):
        for w in self.winfo_children():
            w.destroy()
        self.title(f"{tr('gui_title')} v{core.__version__}")
        self.sidebar()
        self.main = tk.Frame(self, bg=BG)
        self.main.pack(side="left", fill="both", expand=True)
        head = tk.Frame(self.main, bg=BG, padx=28, pady=18)
        head.pack(fill="x")
        self.page_title = self.lbl(head, "", size=24, bold=True)
        self.page_title.pack(anchor="w")
        self.page_sub = self.lbl(head, "", fg=MUTED)
        self.page_sub.pack(anchor="w", pady=(2, 0))
        line = tk.Label(head, bg=BG, bd=0)  # thin purple → pink neon line, like on the banner
        line.pack(fill="x", pady=(12, 0))
        line.bind("<Configure>", lambda e: self.neon_line(line, e.width))
        self.title_line = line
        self.body = tk.Frame(self.main, bg=BG, padx=28)
        self.body.pack(fill="both", expand=True, pady=(0, 18))
        self.nav_state = self._hero_key = None
        self.pages = [self.page_bot(), self.page_guild(), self.page_design(), self.page_run()]
        for p in self.pages:  # all pages lie on top of each other; show_page raises one (no re-layout)
            p.place(x=0, y=0, relwidth=1, relheight=1)
        # a cover that slides off the new page like a curtain, with a neon edge (cheap: one widget moves)
        self.cover = tk.Frame(self.body, bg=BG, bd=0, highlightthickness=0)
        tk.Frame(self.cover, bg=ACCENT, width=3, bd=0).place(x=0, y=0, relheight=1)
        tk.Frame(self.cover, bg=_mix(ACCENT, BG, 0.6), width=6, bd=0).place(x=3, y=0, relheight=1)
        self.refresh_bot_ui()
        self.refresh_guild_ui()
        self.show_page(self.page_idx)
        self.refresh_status()

    def sidebar(self):
        side = tk.Frame(self, bg=SIDE, width=272, padx=14, pady=18)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        top = tk.Frame(side, bg=SIDE)
        top.pack(fill="x", pady=(0, 22))
        if self.logo:
            tk.Label(top, image=self.logo, bg=SIDE).pack(side="left", padx=(0, 10))
        t = tk.Frame(top, bg=SIDE)
        t.pack(side="left")
        brand_img = glow_text("DS GameZone", 20, glow=6)
        if brand_img:
            tk.Label(t, image=brand_img, bg=SIDE, bd=0).pack(anchor="w")
        else:
            self.lbl(t, "DS GameZone", size=15, bold=True).pack(anchor="w")
        by = tk.Frame(t, bg=SIDE)
        by.pack(anchor="w")
        self.lbl(by, f"v{core.__version__} · by", fg=DIM, size=10).pack(side="left")
        link = self.lbl(by, AUTHOR, fg=LINK, size=10, cursor="hand2")
        link.pack(side="left")
        link.bind("<Button-1>", lambda _e: webbrowser.open(AUTHOR_URL))

        self.nav = []
        for n, key in enumerate(self.PAGES):
            row = round_corners(tk.Frame(side, bg=SIDE, padx=10, pady=9, cursor="hand2"), 8)
            row.pack(fill="x", pady=2)
            badge = tk.Label(row, bg=SIDE, fg="white", font=(UI, 10, "bold"), compound="center")
            badge.pack(side="left", padx=(0, 12))
            name = self.lbl(row, f"{self.PAGE_EMOJI[n]} {step_name(key)}", size=12)
            name.pack(side="left")
            for w in (row, badge, name):
                w.bind("<Button-1>", lambda _e, n=n: self.show_page(n))
                w.bind("<Enter>", lambda _e, r=row, n=n: n != self.page_idx and self.paint_nav_row(r, hover=True))
                w.bind("<Leave>", lambda _e, r=row, n=n: n != self.page_idx and self.paint_nav_row(r))
            self.nav.append((row, badge, name))

        bottom = tk.Frame(side, bg=SIDE)
        bottom.pack(side="bottom", fill="x")
        self.status_pill = round_corners(tk.Frame(bottom, bg=PANEL, padx=12, pady=10))
        self.status_pill.pack(fill="x", pady=(0, 12))
        self.status_dot = tk.Label(self.status_pill, text="●", bg=PANEL, font=(UI, 13))
        self.status_dot.pack(side="left")
        self.status_lbl = self.lbl(self.status_pill, "", bold=True)
        self.status_lbl.pack(side="left", padx=6)

        self.lbl(bottom, tr("gui_lang").rstrip(":："), fg=DIM, size=9, bold=True).pack(anchor="w", padx=2)
        Dropdown(bottom, LANG_CODES, CONFIG["language"], self.change_language, field_bg=PANEL) \
            .pack(fill="x", pady=(4, 10))
        self.theme_picker(bottom)
        for text, cmd in ((tr("gui_folder"), self.open_folder), (tr("gui_del_token"), self.delete_token),
                          (tr("gui_clear"), self.clear_settings)):
            b = SideAction(bottom, text, cmd, danger=cmd != self.open_folder)
            b.pack(fill="x")
            if cmd == self.delete_token:
                self.del_btn = b
        self.author_card(bottom)
        self.lbl(bottom, tr("gui_shortcuts"), fg=FAINT2, size=9, wraplength=240, justify="left") \
            .pack(anchor="w", pady=(10, 0))

    def theme_picker(self, parent):
        """«Theme: Neon» + a row of round gradient dots, one per colour theme."""
        current = CONFIG.get("theme") if CONFIG.get("theme") in THEMES else "neon"
        self.lbl(parent, f"{tr('gui_theme')}: {tr('theme_' + current)}", fg=DIM, size=9, bold=True).pack(
            anchor="w", padx=2)
        row = tk.Frame(parent, bg=SIDE)
        row.pack(fill="x", pady=(6, 12))
        for name in THEMES:
            c = theme_colors(name)
            on = name == current
            img = theme_dot(name, "on" if on else "off")
            dot = tk.Label(row, image=img or "", text="" if img else "●", fg=c["ACCENT"], bg=SIDE, cursor="hand2",
                           bd=0, highlightthickness=0, padx=0, pady=0, takefocus=0)
            dot.pack(side="left", padx=(0, 3))
            dot.bind("<Button-1>", lambda _e, n=name: self.change_theme(n))
            if img:
                dot.bind("<Enter>", lambda _e, d=dot, n=name: n != current and d.configure(image=theme_dot(n, "hover")))
                dot.bind("<Leave>", lambda _e, d=dot, n=name: d.configure(
                    image=theme_dot(n, "on" if n == current else "off")))

    def author_card(self, parent):
        """«Author: iceroot404» with the GitHub avatar — click opens the GitHub profile."""
        card = round_corners(tk.Frame(parent, bg=PANEL, padx=10, pady=8, cursor="hand2"))
        card.pack(fill="x", pady=(10, 0))
        pic = self.pics.get("author") or self.pics.setdefault(
            "author_fallback", circle_image(None, 32, AUTHOR[:2], "#24292f"))
        self.author_pic = tk.Label(card, image=pic, bg=PANEL, cursor="hand2") if pic else None
        if self.author_pic:
            self.author_pic.pack(side="left", padx=(0, 10))
        txt = tk.Frame(card, bg=PANEL, cursor="hand2")
        txt.pack(side="left", fill="x", expand=True)
        who = self.lbl(txt, tr("gui_author"), fg=DIM, size=9, cursor="hand2")
        who.pack(anchor="w")
        name = self.lbl(txt, AUTHOR, bold=True, cursor="hand2")
        name.pack(anchor="w")
        gh = self.lbl(card, "GitHub ↗", fg=LINK, size=10, cursor="hand2")
        gh.pack(side="right")
        parts = [w for w in (card, self.author_pic, txt, who, name, gh) if w]
        for w in parts:
            w.bind("<Button-1>", lambda _e: webbrowser.open(AUTHOR_URL))
            w.bind("<Enter>", lambda _e: [x.configure(bg=CHIP) for x in parts[1:]] and card.recolor(CHIP))
            w.bind("<Leave>", lambda _e: [x.configure(bg=PANEL) for x in parts[1:]] and card.recolor(PANEL))
        if "author" not in self.pics and not getattr(self, "_author_loading", False):
            self._author_loading = True

            def got(data):
                if isinstance(data, bytes) and data:
                    self.pics["author"] = circle_image(data, 32)
                    if self.author_pic and self.author_pic.winfo_exists() and self.pics["author"]:
                        self.author_pic.configure(image=self.pics["author"])
            self.background(lambda: fetch(f"{AUTHOR_URL}.png?size=64"), got)

    def paint_nav_row(self, row, hover=False, active=False):
        bg = PANEL if active else SIDE_HOVER if hover else SIDE
        row.recolor(bg)
        for w in row.winfo_children():
            if w.winfo_manager() != "place":  # the corner pictures keep their own colour
                w.configure(bg=bg)

    def refresh_nav(self):
        done = self.steps_done()
        state = (self.page_idx, tuple(done), self.status)
        if state == self.nav_state:
            return
        self.nav_state = state
        was = getattr(self, "_nav_active", None)
        self._nav_active = (self.nav[0][0], self.page_idx)
        for n, (row, badge, name) in enumerate(self.nav):
            active = n == self.page_idx
            if active and was is not None and was[0] is self.nav[0][0] and was[1] != n:
                def frame(t, row=row):
                    bg = _mix(SIDE_HOVER, PANEL, round(t * 6) / 6)
                    row.recolor(bg)
                    for w in row.winfo_children():
                        if w.winfo_manager() != "place":
                            w.configure(bg=bg)
                tween(self, "nav", 200, frame)
            else:
                self.paint_nav_row(row, active=active)
            if n == 3:
                fill = {"on": OK, "starting": WARN}.get(self.status, ACCENT if active else CHIP)
                text = "▶"
            elif done[n]:
                fill, text = OK, "✓"
            else:
                fill, text = (ACCENT if active else CHIP), str(n + 1)
            neon = fill == ACCENT and Image is not None
            badge.configure(image=self.neon_badge() if neon else rounded(26, 26, fill, radius=13), text=text)
            name.configure(fg=FG if active or done[n] else MUTED, font=(UI, 12, "bold" if active else "normal"))

    def steps_done(self) -> list[bool]:
        gid = str(CONFIG.get("guild_id", ""))
        in_guild = bool(self.guilds) and gid in {str(g["id"]) for g in self.guilds}
        design = bool(CONFIG.get("auto_setup")) or not self.auto.get() or bool(gid and core.gdata(gid).get("created"))
        return [self.app_info is not None, in_guild, design, self.status == "on"]

    def show_page(self, n: int):
        old = getattr(self, "_shown", None)
        self.page_idx = n
        page = self.pages[n]
        page.tkraise()
        if getattr(page, "wheel", None):
            self.bind_all("<MouseWheel>", page.wheel)
        moving = old is not None and old[0] is self.pages[0] and old[1] != n and self.winfo_viewable()
        self._shown = (self.pages[0], n)
        if moving:
            cover = self.cover
            width = max(1, self.body.winfo_width() - 56)
            cover.place(x=0, y=0, width=width, relheight=1)
            cover.tkraise()

            def frame(t):
                cover.place_configure(x=round(width * t), width=max(1, round(width * (1 - t))))
                pad = round(18 * (1 - t))
                self.page_title.pack_configure(padx=(pad, 0))
                self.page_sub.pack_configure(padx=(pad, 0))
                if getattr(self, "_line_w", 0):
                    self.neon_line(self.title_line, self._line_w, 0.15 + 0.85 * t)
            tween(self, "page", 240, frame, cover.place_forget)
        title = f"{self.PAGE_EMOJI[n]} {step_name(self.PAGES[n])}"
        img = glow_text(title, 30)
        if img:
            self.page_title.configure(image=img, text="", compound="center")
        else:
            set_label(self.page_title, title, 24)
        self.page_sub.configure(text=clean(tr(("gui_sub_bot", "gui_sub_guild", "gui_sub_design", "gui_sub_run")[n])))
        self.refresh_nav()

    def scroll_page(self, footer: bool = True) -> tuple[tk.Frame, tk.Frame, tk.Frame | None]:
        """Page whose content scrolls with the mouse wheel; optional fixed footer for buttons."""
        page = tk.Frame(self.body, bg=BG)
        foot = None
        if footer:
            foot = tk.Frame(page, bg=BG)
            foot.pack(side="bottom", fill="x", pady=(12, 0))
        holder = tk.Frame(page, bg=BG)
        holder.pack(fill="both", expand=True)
        canvas = tk.Canvas(holder, bg=BG, highlightthickness=0, bd=0)
        sb = SlimBar(holder, canvas.yview)
        inner = tk.Frame(canvas, bg=BG)
        win = canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=sb.set)

        def resize(_e=None):
            canvas.configure(scrollregion=canvas.bbox("all"))
            need = inner.winfo_reqheight() > canvas.winfo_height() + 2
            if need and not sb.winfo_ismapped():
                sb.pack(side="right", fill="y", padx=(8, 0), before=canvas)  # before → the canvas gets narrower
            elif not need and sb.winfo_ismapped():
                sb.pack_forget()
                canvas.yview_moveto(0)
        inner.bind("<Configure>", resize)
        canvas.bind("<Configure>", lambda e: (canvas.itemconfigure(win, width=e.width), resize()))
        canvas.pack(side="left", fill="both", expand=True)

        def wheel(e):
            if sb.winfo_ismapped() and self.pages[getattr(self, "page_idx", 0)] is page:
                canvas.yview_scroll(int(-e.delta / 120) or (-1 if e.delta > 0 else 1), "units")
        page.wheel = wheel
        canvas.bind("<Enter>", lambda _e: canvas.bind_all("<MouseWheel>", wheel))
        canvas.bind("<Leave>", lambda _e: canvas.unbind_all("<MouseWheel>"))
        return page, inner, foot

    # ── 1 · bot ──
    def page_bot(self) -> tk.Frame:
        page, body, foot = self.scroll_page()
        RButton(foot, tr("gui_next"), lambda: self.show_page(1), kind="primary").pack(side="right")

        self.profile = self.card(body, deco("🤖", tr("gui_bot_card")))

        self.token_card = c = self.card(body, deco("🔑", tr("gui_token").rstrip(":：")))
        row = tk.Frame(c, bg=PANEL)
        row.pack(fill="x")
        self.token_field = Field(row, self.token, show="•", on_enter=self.check_token)
        self.token_field.pack(side="left", fill="x", expand=True)
        self.shown = False

        def toggle_show():
            self.shown = not self.shown
            self.token_field.entry.configure(show="" if self.shown else "•")
            eye.set_text("🙈" if self.shown else "👁")
        eye = RButton(row, "👁", toggle_show, kind="secondary", min_width=44)
        eye.pack(side="left", padx=(8, 0))
        RButton(row, deco("📋", tr("gui_paste")), self.paste_token).pack(side="left", padx=(8, 0))
        RButton(row, deco("🔍", tr("gui_check")), self.check_token, kind="primary").pack(side="left", padx=(8, 0))
        Switch(c, tr("gui_remember"), self.remember, self.save_token).pack(anchor="w", pady=(12, 0))
        self.bot_status = self.lbl(c, *self.bot_msg[:1], fg=self.bot_msg[1], wraplength=640, justify="left")
        self.bot_status.pack(anchor="w", pady=(6, 0))

        self.intent_card = self.card(body, deco("👥", tr("gui_intent")))
        self.help_card = c = self.card(body, "💡 " + tr("gui_how_token"))
        self.text_box(c, tr("con_token_help")).pack(fill="x")
        RButton(c, deco("🛠", tr("gui_open_portal")) + "  ↗",
                lambda: webbrowser.open("https://discord.com/developers/applications")).pack(anchor="w", pady=(10, 0))
        return page

    def set_bot_msg(self, text: str, color: str):
        self.bot_msg = (text, color)
        set_label(self.bot_status, text, 11)
        self.bot_status.configure(fg=color)

    def refresh_bot_ui(self):
        app = self.app_info
        # profile card
        for w in self.profile.winfo_children():
            if w is not self.profile.head and w.winfo_manager() != "place":  # keep the rounded corners
                w.destroy()
        box = tk.Frame(self.profile, bg=PANEL)
        box.pack(fill="x")
        if app is None:
            self.lbl(box, tr("gui_need_token"), fg=MUTED).pack(anchor="w")
        else:
            name = CONFIG.get("bot_name", "?")
            pic = self.pics.get("avatar") or circle_image(None, 64, initials(name))
            if pic:
                self.pics.setdefault("avatar_fallback", pic)
                tk.Label(box, image=pic, bg=PANEL).pack(side="left", padx=(0, 16))
            info = tk.Frame(box, bg=PANEL)
            info.pack(side="left", fill="x")
            self.lbl(info, name, size=17, bold=True).pack(anchor="w")
            self.lbl(info, f"ID {app.get('id', '?')}", fg=DIM, size=10).pack(anchor="w")
            chips = tk.Frame(info, bg=PANEL)
            chips.pack(anchor="w", pady=(8, 0))
            members = bool(app.get("flags", 0) & core.MEMBERS_INTENT_FLAGS)
            pill(chips, ("✓ " if members else "✕ ") + tr("gui_members_on" if members else "gui_members_off"),
                 "#1f4d33" if members else "#5c2326", "#7ee2a8" if members else "#ff9a9c").pack(side="left")
            public = app.get("bot_public") is not False
            pill(chips, ("🌐 " if public else "🔒 ") + tr("gui_public" if public else "gui_private"),
                 CHIP, MUTED).pack(side="left", padx=6)
        # «how to get a token» only while there is no working token
        if app is None:
            self.help_card.pack(fill="x", pady=(0, 12))
        else:
            self.help_card.pack_forget()
        # member access card: only when it is off
        for w in self.intent_card.winfo_children():
            if w is not self.intent_card.head and w.winfo_manager() != "place":  # keep the rounded corners
                w.destroy()
        if app is None or app.get("flags", 0) & core.MEMBERS_INTENT_FLAGS:
            self.intent_card.pack_forget()
            return
        self.intent_card.pack(fill="x", pady=(0, 12), after=self.token_card)
        url = f"https://discord.com/developers/applications/{app['id']}/bot"
        self.lbl(self.intent_card, tr("gui_intent_off"), fg=ERR, bold=True).pack(anchor="w")
        self.text_box(self.intent_card, tr("con_intent_help", url=url)).pack(fill="x", pady=8)
        r = tk.Frame(self.intent_card, bg=PANEL)
        r.pack(fill="x")
        RButton(r, deco("⚙", tr("gui_intent_open")) + "  ↗", lambda: webbrowser.open(url), kind="primary").pack(side="left")
        RButton(r, "↻ " + tr("gui_recheck"), self.check_token).pack(side="left", padx=8)

    # ── 2 · server ──
    def page_guild(self) -> tk.Frame:
        page, body, foot = self.scroll_page()
        RButton(foot, tr("gui_next"), lambda: self.show_page(2), kind="primary").pack(side="right")
        RButton(foot, "← " + step_name("gui_tab_bot"), lambda: self.show_page(0), kind="ghost").pack(side="left")

        self.guild_list = self.card(body, deco("🏰", tr("gui_guild_list").rstrip(":：")))
        c = self.card(body, deco("🆔", tr("gui_guild_id").rstrip(":：")))
        row = tk.Frame(c, bg=PANEL)
        row.pack(fill="x")
        Field(row, self.guild, on_enter=self.check_guild).pack(side="left", fill="x", expand=True)
        RButton(row, deco("🔍", tr("gui_check")), self.check_guild, kind="primary").pack(side="left", padx=(8, 0))
        self.guild_status = tk.Frame(c, bg=PANEL)
        self.guild_status.pack(fill="x")
        c = self.card(body, "💡 " + tr("gui_how_id"))
        self.text_box(c, tr("con_guild_help")).pack(fill="x")
        return page

    def refresh_guild_ui(self):
        cur = str(CONFIG.get("guild_id", ""))
        for w in self.guild_list.winfo_children():
            if w is not self.guild_list.head and w.winfo_manager() != "place":  # keep the rounded corners
                w.destroy()
        if not self.guilds:
            self.lbl(self.guild_list, tr("gui_need_token") if self.app_info is None else tr("gui_no_guilds"),
                     fg=MUTED).pack(anchor="w")
        grid = tk.Frame(self.guild_list, bg=PANEL)
        grid.pack(fill="x")
        grid.columnconfigure((0, 1), weight=1, uniform="g")
        for n, g in enumerate(self.guilds or []):
            sel = str(g["id"]) == cur
            bg = SEL if sel else BG
            row = tk.Frame(grid, bg=bg, padx=10, pady=8, cursor="hand2", highlightthickness=2,
                           highlightbackground=ACCENT if sel else BG)
            row.grid(row=n // 2, column=n % 2, sticky="ew", padx=(0 if n % 2 == 0 else 4, 4 if n % 2 == 0 else 0), pady=4)
            pic = self.pics.get(f"g{g['id']}") or self.pics.setdefault(
                f"gi{g['id']}", circle_image(None, 36, initials(g["name"]), CHIP))
            parts = []
            if pic:
                parts.append(tk.Label(row, image=pic, bg=bg))
                parts[-1].pack(side="left", padx=(0, 10))
            txt = tk.Frame(row, bg=bg)
            txt.pack(side="left", fill="x", expand=True)
            parts += [txt, self.lbl(txt, g["name"], bold=True, anchor="w"), self.lbl(txt, f"ID {g['id']}", fg=DIM, size=10, anchor="w")]
            parts[-2].pack(fill="x")
            parts[-1].pack(fill="x")
            if sel:
                parts.append(pill(row, "✓ " + tr("gui_selected_guild"), ACCENT))
                parts[-1].pack(side="right")
            for w in (row, *parts):
                w.bind("<Button-1>", lambda _e, gid=str(g["id"]): (self.guild.set(gid), self.check_guild()))

        for w in self.guild_status.winfo_children():
            w.destroy()
        if not cur:
            return
        box = tk.Frame(self.guild_status, bg=PANEL)
        box.pack(fill="x", pady=(12, 0))
        if self.guilds is None or self.app_info is None:
            self.lbl(box, f"ID {cur}", fg=DIM).pack(anchor="w")
            return
        g = next((g for g in self.guilds if str(g["id"]) == cur), None)
        if g:
            self.lbl(box, tr("con_in_guild", name=g["name"]), fg=OK, bold=True).pack(side="left")
            RButton(box, deco("💬", tr("gui_open_discord")) + "  ↗", lambda: webbrowser.open(f"https://discord.com/channels/{cur}"),
                    small=True).pack(side="right")
        else:
            url = core.invite_link(self.app_info["id"], cur)
            self.lbl(box, tr("gui_guild_not_in"), fg=WARN, wraplength=640, justify="left").pack(anchor="w")
            r = tk.Frame(box, bg=PANEL)
            r.pack(fill="x", pady=(10, 0))
            RButton(r, "➕ " + tr("gui_invite_open"), lambda: webbrowser.open(url), kind="primary").pack(side="left")
            RButton(r, "↻ " + tr("gui_recheck"), self.check_token).pack(side="left", padx=8)

    # ── 3 · design ──
    def page_design(self) -> tk.Frame:
        page, body, foot = self.scroll_page()
        RButton(foot, "💾 " + tr("gui_save").replace("💾", "").strip(), self.save_design, kind="primary").pack(side="left")
        RButton(foot, tr("gui_next"), lambda: (self.save_design(quiet=True), self.show_page(3)), kind="primary") \
            .pack(side="right")

        c = self.card(body)
        Switch(c, tr("gui_auto"), self.auto, self.toggle_design, bold=True).pack(anchor="w")
        self.design_skip = self.lbl(c, tr("con_design_skip"), fg=MUTED, anchor="w")

        self.design_box = box = tk.Frame(body, bg=BG)

        # ── server type: like «Create a server» in Discord
        c = self.card(box, "🗂 " + tr("gui_type"), tr("gui_type_hint"))
        self.tpl_paint = self.type_tiles(c)

        # ── how channel names look
        c = self.card(box, "✨ " + tr("gui_style"), tr("gui_style_hint"))
        self.style_tiles(c)

        row = tk.Frame(box, bg=BG)
        row.pack(fill="x")
        row.columnconfigure((0, 1), weight=1, uniform="half")
        c = self.card(row, "🌍 " + tr("gui_server_lang").rstrip(":："), grid=(0, 0))
        Dropdown(c, LANG_CODES, self.server_lang.get() if self.server_lang.get() in LANGS else CONFIG["language"],
                 lambda code: (self.server_lang.set(code), self.fill_own_channels(), self.update_art())).pack(fill="x")
        name_title, _, name_hint = tr("gui_name").rstrip(":：").partition(" (")
        c = self.card(row, "✏ " + name_title, grid=(0, 1))
        Field(c, self.name).pack(fill="x")
        if name_hint:
            self.lbl(c, name_hint.rstrip(")"), fg=DIM, size=10, anchor="w").pack(fill="x", pady=(4, 0))

        # ── logo, banner, tagline
        self.art_card(box)

        # ── topics of the chosen type (games / departments / subjects / interests)
        c = self.topics_card = self.card(box, " ")
        self.topics_title = c.head.winfo_children()[0]
        self.games_count = self.lbl(c.head, "", fg=DIM)
        self.games_count.pack(side="left", padx=8)
        RButton(c.head, tr("gui_none"), lambda: self.set_all_games(False), kind="link", small=True).pack(side="right")
        RButton(c.head, tr("gui_all"), lambda: self.set_all_games(True), kind="link", small=True).pack(side="right")
        self.chip_grid = tk.Frame(c, bg=PANEL)
        self.chip_grid.pack(fill="x")
        self.lbl(c, tr("gui_own_hint"), fg=DIM, size=10, anchor="w").pack(fill="x", pady=(8, 0))

        # ── your own text / voice channels
        c = self.card(box, "🛠 " + tr("gui_own_channels"), tr("gui_own_channels_hint"))
        self.own_list = tk.Frame(c, bg=PANEL)
        self.own_list.pack(fill="x")
        row = tk.Frame(c, bg=PANEL)
        row.pack(fill="x", pady=(8, 0))
        RButton(row, tr("gui_own_text"), lambda: self.add_channel("text"), small=True).pack(side="left")
        RButton(row, tr("gui_own_voice"), lambda: self.add_channel("voice"), small=True).pack(side="left", padx=8)
        self.fill_own_channels(preview=False)  # the preview below doesn't exist yet

        # ── your own roles
        c = self.card(box, "👑 " + tr("gui_own_roles"), tr("gui_own_roles_hint"))
        self.own_roles = tk.Frame(c, bg=PANEL)
        self.own_roles.pack(fill="x")
        RButton(c, tr("gui_own_role_add"), self.add_role, small=True).pack(anchor="w", pady=(8, 0))
        self.fill_own_roles(preview=False)

        c = self.card(box, "🧹 " + tr("gui_channels").rstrip(":："))
        self.wipe_paint = self.option_cards(c, self.wipe, [
            (False, tr("gui_keep"), False, None), (True, tr("gui_wipe"), True, self.confirm_wipe)])
        c = self.card(box, "🤖 " + tr("gui_after").rstrip(":："))
        self.option_cards(c, self.builder, [
            (True, tr("gui_builder"), False, None), (False, tr("gui_stay"), False, None)])

        self.preview = self.card(box, "👀 " + tr("gui_preview"))
        self.preview_hint = self.lbl(self.preview.head, "", fg=DIM)
        self.preview_hint.pack(side="left", padx=8)
        self.preview_body = tk.Frame(self.preview, bg=PANEL)
        self.preview_body.pack(fill="x")
        self.fill_chips()
        self.toggle_design()
        self.update_art()
        return page

    def style_tiles(self, parent):
        """Tiles with the looks of channel names: each shows a category and two channels in that style."""
        grid = tk.Frame(parent, bg=PANEL)
        grid.pack(fill="x")
        tiles = []
        per_row = 3

        def sample(style):
            lang = self.server_lang.get() if self.server_lang.get() in LANGS else "en"
            L = lambda key: core.tt(lang, self.tpl.get(), key)  # noqa: E731
            return "\n".join(clean(x) for x in (core.styled(style, "cat", "💬", L("cat_info")),
                                                core.styled(style, "text", "👋", L("ch_welcome")),
                                                core.styled(style, "voice", "🎧", L("vc_general"))))

        def paint(hover=None):
            for style, tile, parts in tiles:
                on = self.ch_style.get() == style
                edge = ACCENT if on else (DIM if hover == style else EDGE)
                bg = SEL if on else (CHIP if hover == style else BG)
                tile.configure(bg=bg, highlightbackground=edge, highlightcolor=edge)
                for w in parts:
                    w.configure(bg=bg)
                parts[1].configure(text=sample(style))

        def pick(style):
            self.ch_style.set(style)
            paint()
            self.fill_own_channels()  # own channels + preview show the new look

        for i, style in enumerate(core.CHANNEL_STYLES):
            col = i % per_row
            grid.columnconfigure(col, weight=1, uniform="style")
            tile = tk.Frame(grid, highlightthickness=2, padx=12, pady=10, cursor="hand2")
            tile.grid(row=i // per_row, column=col, sticky="nsew",
                      padx=(0 if col == 0 else 4, 0 if col == per_row - 1 else 4), pady=(0 if i < per_row else 8, 0))
            title = tk.Label(tile, text=clean(tr("style_" + style)), fg=FG, font=(UI, 11, "bold"), anchor="w",
                             cursor="hand2")
            title.pack(anchor="w")
            demo = tk.Label(tile, text="", fg=MUTED, font=(UI, 10), anchor="w", justify="left", cursor="hand2")
            demo.pack(anchor="w", fill="x", pady=(4, 0))
            for w in (tile, title, demo):
                w.bind("<Button-1>", lambda _e, k=style: pick(k))
                w.bind("<Enter>", lambda _e, k=style: paint(hover=k))
                w.bind("<Leave>", lambda _e: paint())
            tiles.append((style, tile, (title, demo)))
        paint()
        self.style_paint = paint

    def type_tiles(self, parent):
        """Big tiles with the server types — pick one and everything below follows it."""
        grid = tk.Frame(parent, bg=PANEL)
        grid.pack(fill="x")
        tiles = []
        ui = CONFIG["language"]

        def paint(hover=None):
            for kind, tile, parts in tiles:
                on = self.tpl.get() == kind
                edge = ACCENT if on else (DIM if hover == kind else EDGE)
                bg = SEL if on else (CHIP if hover == kind else BG)
                tile.configure(bg=bg, highlightbackground=edge, highlightcolor=edge)
                for w in parts:
                    w.configure(bg=bg)

        def pick(kind):
            if self.tpl.get() != kind:
                self.tpl.set(kind)
                self.fill_own_channels(preview=False)  # category names follow the type
                self.fill_chips()
                self.update_art()
            paint()

        per_row = 4
        for i, (kind, info) in enumerate(TEMPLATES.items()):
            col = i % per_row
            grid.columnconfigure(col, weight=1, uniform="tpl")
            tile = tk.Frame(grid, highlightthickness=2, padx=12, pady=12, cursor="hand2")
            tile.grid(row=i // per_row, column=col, sticky="nsew",
                      padx=(0 if col == 0 else 4, 0 if col == per_row - 1 else 4), pady=(0 if i < per_row else 8, 0))
            big = emoji_image(clean(info["emoji"]), 40)
            emoji = tk.Label(tile, image=big or "", text="" if big else clean(info["emoji"]), font=(UI, 23),
                             cursor="hand2")
            emoji.pack(anchor="w")
            title = tk.Label(tile, text=clean(core.t(ui, "tpl_" + kind)), fg=FG, font=(UI, 11, "bold"),
                             anchor="w", cursor="hand2")
            title.pack(anchor="w", pady=(4, 0))
            desc = tk.Label(tile, text=clean(core.t(ui, f"tpl_{kind}_desc")), fg=MUTED, font=(UI, 10),
                            anchor="w", justify="left", cursor="hand2")
            desc.configure(wraplength=140)  # small start width so 4 tiles always fit; <Configure> widens it
            desc.pack(anchor="w", fill="x", pady=(2, 0))
            tile.bind("<Configure>", lambda e, d=desc: d.configure(wraplength=max(e.width - 30, 80)))
            for w in (tile, emoji, title, desc):
                w.bind("<Button-1>", lambda _e, k=kind: pick(k))
                w.bind("<Enter>", lambda _e, k=kind: paint(hover=k))
                w.bind("<Leave>", lambda _e: paint())
            tiles.append((kind, tile, (emoji, title, desc)))
        paint()
        return paint

    def art_card(self, parent):
        """Your own logo and banner (or the ones the bot draws itself) + the tagline of the drawn banner."""
        c = self.card(parent, "🖼 " + tr("gui_art"), tr("gui_art_hint"))
        row = tk.Frame(c, bg=PANEL)
        row.pack(fill="x")
        row.columnconfigure(1, weight=1)
        self.art_views = {}
        self._art_key = None  # new widgets (e.g. after a language switch) → draw the previews again
        for col, kind, var in ((0, "icon", self.icon_path), (1, "banner", self.banner_path)):
            if var.get() and not os.path.exists(var.get()):
                var.set("")  # the picture was deleted (e.g. «Clear settings»)
            box = tk.Frame(row, bg=PANEL)
            box.grid(row=0, column=col, sticky="nw", padx=(0, 24) if col == 0 else 0)
            self.lbl(box, tr("gui_logo" if kind == "icon" else "gui_banner"), fg=MUTED, size=10, bold=True) \
                .pack(anchor="w", pady=(0, 6))
            view = tk.Label(box, bg=PANEL, bd=0)
            view.pack(anchor="w")
            state = self.lbl(box, "", fg=DIM, size=10, anchor="w")
            state.pack(anchor="w", pady=(6, 0))
            btns = tk.Frame(box, bg=PANEL)
            btns.pack(anchor="w", pady=(6, 0))
            RButton(btns, "📁 " + tr("gui_pick"), lambda k=kind: self.pick_picture(k), small=True).pack(side="left")
            reset = RButton(btns, "↺ " + tr("gui_auto_pic"), lambda k=kind: self.reset_picture(k), small=True,
                            kind="link")
            reset.pack(side="left", padx=(6, 0))
            self.art_views[kind] = (view, state, reset)

        f = tk.Frame(c, bg=PANEL)
        f.pack(fill="x", pady=(14, 0))
        self.lbl(f, tr("gui_tagline"), fg=MUTED, size=10, bold=True).pack(anchor="w", pady=(0, 6))
        Field(f, self.tagline).pack(fill="x")
        self.tagline_hint = self.lbl(f, "", fg=DIM, size=10, anchor="w")
        self.tagline_hint.pack(fill="x", pady=(4, 0))

    def pick_picture(self, kind: str):
        path = filedialog.askopenfilename(parent=self, title=tr("gui_logo" if kind == "icon" else "gui_banner"),
                                          filetypes=[(tr("gui_images"), "*.png *.jpg *.jpeg *.gif *.webp *.bmp"),
                                                     ("*", "*.*")])
        if not path:
            return
        try:
            with open(path, "rb") as f:
                data = core.art.fit_picture(f.read(), kind)
            PRIVATE.mkdir(parents=True, exist_ok=True)
            PICTURES[kind].write_bytes(data)
        except Exception as err:  # noqa: BLE001
            messagebox.showerror("🖼", tr("gui_pic_bad", error=err), parent=self)
            return
        (self.icon_path if kind == "icon" else self.banner_path).set(str(PICTURES[kind]))
        self.update_art()

    def reset_picture(self, kind: str):
        PICTURES[kind].unlink(missing_ok=True)
        (self.icon_path if kind == "icon" else self.banner_path).set("")
        self.update_art()

    def server_title(self) -> str:
        """The name the banner will show: the new name, else the server's current name."""
        if self.name.get().strip():
            return self.name.get().strip()
        gid = parse_guild(self.guild.get())
        for g in self.guilds or []:
            if g.get("id") == gid:
                return g.get("name") or "GAME ZONE"
        return "GAME ZONE"

    def update_art(self, delay: int = 0):
        """Redraws the logo / banner previews (the drawn ones are made in the background)."""
        if not hasattr(self, "art_views") or Image is None or core.art is None:
            return
        if delay:
            if getattr(self, "_art_job", None):
                self.after_cancel(self._art_job)
            self._art_job = self.after(delay, self.update_art)
            return
        self._art_job = None
        lang = self.server_lang.get() if self.server_lang.get() in LANGS else "en"
        tpl, title = self.tpl.get(), self.server_title()
        default_tag = clean(core.tt(lang, tpl, "tagline"))
        tag = self.tagline.get().strip() or default_tag
        self.tagline_hint.configure(text=tr("gui_tagline_hint", tagline=default_tag))
        own = {"icon": self.icon_path.get(), "banner": self.banner_path.get()}
        key = (tpl, title, tag, own["icon"], own["banner"],
               *(os.path.getmtime(p) if p and os.path.exists(p) else 0 for p in own.values()))
        if key == getattr(self, "_art_key", None):
            return
        self._art_key = key

        def work():
            icon = core.read_picture(own["icon"]) or core.art.make_icon(tpl, title)
            banner = core.read_picture(own["banner"]) or core.art.make_banner(title, tag, tpl)
            # the strip on top of the «Run» page always shows the DS GameZone banner with the robot
            strip = core.art.make_banner(title, tag, "gaming")
            return icon, banner, strip

        def done(res):
            if isinstance(res, Exception) or key != self._art_key or not self.winfo_exists():
                return
            icon, banner, strip = res
            try:
                im = Image.open(io.BytesIO(icon)).convert("RGBA").resize((96 * 3, 96 * 3), Image.LANCZOS)
                mask = Image.new("L", im.size, 0)
                ImageDraw.Draw(mask).rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius=96, fill=255)
                im.putalpha(mask)
                self.pics["art_icon"] = ImageTk.PhotoImage(im.resize((96, 96), Image.LANCZOS))
                bn = Image.open(io.BytesIO(banner)).convert("RGBA")
                self.banner_src = Image.open(io.BytesIO(strip)).convert("RGBA")  # the big strip on the «Run» page
                bn.thumbnail((320, 180), Image.LANCZOS)
                self.pics["art_banner"] = ImageTk.PhotoImage(bn)
            except Exception:  # noqa: BLE001
                return
            self.paint_run_banner()
            for kind in ("icon", "banner"):
                view, state, reset = self.art_views[kind]
                try:
                    view.configure(image=self.pics["art_" + kind])
                    state.configure(text=clean(tr("gui_pic_own") if own[kind] else tr("gui_pic_auto")),
                                    fg=OK if own[kind] else DIM)
                    reset.set_enabled(bool(own[kind]))
                except tk.TclError:  # the page was rebuilt meanwhile (language switch)
                    return
        self.background(work, done)

    def fill_chips(self):
        """Chips of the topics of the chosen server type."""
        for w in self.chip_grid.winfo_children():
            w.destroy()
        tpl, ui = self.tpl.get(), CONFIG["language"]
        if getattr(self, "tpl_paint", None):
            self.tpl_paint()
        set_label(self.topics_title, f"{core.TEMPLATES[tpl]['emoji']} " + core.tt(ui, tpl, "gui_games").rstrip(":："), 12)
        self.chip_paint = []
        keys = core.all_topics(tpl, self.custom)
        for n, key in enumerate(keys):
            self.chip_grid.columnconfigure(n % 4, weight=1, uniform="chip")
            self.chip(self.chip_grid, key).grid(row=n // 4, column=n % 4, sticky="ew", padx=3, pady=3)
        if len(self.custom["topics"]) < core.MAX_CUSTOM_TOPICS:
            n = len(keys)
            self.chip_grid.columnconfigure(n % 4, weight=1, uniform="chip")
            add = tk.Label(self.chip_grid, text=clean(tr("gui_own_add")), font=(UI, 11, "bold"), pady=8, padx=10,
                           cursor="hand2", bg=BG, fg=LINK, highlightthickness=1, highlightbackground=EDGE)
            add.grid(row=n // 4, column=n % 4, sticky="ew", padx=3, pady=3)
            add.bind("<Button-1>", lambda _e: self.add_topic())
            add.bind("<Enter>", lambda _e: add.configure(bg=CHIP, highlightbackground=ACCENT))
            add.bind("<Leave>", lambda _e: add.configure(bg=BG, highlightbackground=EDGE))
        self.paint_chips()

    def chip(self, parent, key: str) -> tk.Label:
        var = self.games[key]
        lbl = tk.Label(parent, font=(UI, 11), pady=8, padx=10, cursor="hand2", anchor="w", compound="left")
        label = core.game_label(key, CONFIG["language"], self.custom)
        emoji, name = split_emoji(label)
        img = emoji_image(emoji, 20) if emoji else None
        if img:
            lbl.configure(image=img)
        else:
            name = clean(label)
        if len(name) > 22:
            name = name[:21] + "…"
        if key in self.custom["topics"] or key in self.custom["names"]:
            name = "⭐ " + name

        def paint(hover=False):
            on = var.get()
            lbl.configure(text=f"  {name}" + ("   ✓" if on else ""), fg="white" if on else FG,
                          bg=(ACCENT_HOVER if hover else ACCENT) if on else (CHIP_HOVER if hover else CHIP))

        def click(_e):
            var.set(not var.get())
            self.paint_chips()

        def edit(_e, undo=False):
            if undo:  # a double click also counted as one click → put the tick back
                var.set(not var.get())
            self.after(10, lambda: self.edit_topic(key))
        lbl.bind("<Button-1>", click)
        lbl.bind("<Double-Button-1>", lambda e: edit(e, True))
        lbl.bind("<Button-3>", edit)
        lbl.bind("<Enter>", lambda _e: paint(True))
        lbl.bind("<Leave>", lambda _e: paint(False))
        self.chip_paint.append(paint)
        return lbl

    def picked_topics(self) -> list[str]:
        tpl = self.tpl.get()
        return [k for k in core.all_topics(tpl, self.custom) if self.games[k].get()] or core.default_topics(tpl)

    def paint_chips(self):
        for paint in self.chip_paint:
            paint()
        keys = core.all_topics(self.tpl.get(), self.custom)
        n = sum(self.games[k].get() for k in keys)
        self.games_count.configure(text=tr("gui_selected", n=n, total=len(keys)))
        self.update_preview()

    def set_all_games(self, value: bool):
        for k in core.all_topics(self.tpl.get(), self.custom):
            self.games[k].set(value)
        self.paint_chips()

    def option_cards(self, parent, var: tk.Variable, options: list):
        """Two big clickable cards instead of small radio buttons. options: (value, text, danger, on_pick)."""
        grid = tk.Frame(parent, bg=PANEL)
        grid.pack(fill="x")
        cards = []

        def paint(hover=None):
            for value, card, parts, danger in cards:
                on = var.get() == value
                edge = (ERR if danger else ACCENT) if on else (DIM if hover == value else EDGE)
                bg = ("#3b2226" if danger else SEL) if on else BG
                card.configure(bg=bg, highlightbackground=edge, highlightcolor=edge)
                for w in parts:
                    w.configure(bg=bg)
                parts[0].configure(text="◉" if on else "○", fg=(ERR if danger else ACCENT) if on else DIM)

        def pick(value, on_pick):
            var.set(value)
            if on_pick:
                on_pick()
            paint()
            self.update_preview()

        for i, (value, text, danger, on_pick) in enumerate(options):
            grid.columnconfigure(i, weight=1, uniform="opt")
            title, _, desc = clean(text).partition(" — ")
            card = tk.Frame(grid, highlightthickness=2, padx=14, pady=12, cursor="hand2")
            card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 6 if i == 0 else 0))
            dot = tk.Label(card, font=(UI, 14), cursor="hand2")
            dot.grid(row=0, column=0, rowspan=2, sticky="nw", padx=(0, 10))
            t = tk.Label(card, fg=FG, font=(UI, 11, "bold"), anchor="w", justify="left", cursor="hand2")
            set_label(t, title, 11)
            t.grid(row=0, column=1, sticky="w")
            parts = [dot, t]
            if desc:
                d = tk.Label(card, text=desc[:1].upper() + desc[1:], fg=MUTED, anchor="w", justify="left",
                             cursor="hand2")
                d.grid(row=1, column=1, sticky="w", pady=(3, 0))
                parts.append(d)
                card.bind("<Configure>", lambda e, d=d: d.configure(wraplength=max(e.width - 70, 120)))
            card.columnconfigure(1, weight=1)
            for w in (card, *parts):
                w.bind("<Button-1>", lambda _e, v=value, cb=on_pick: pick(v, cb))
                w.bind("<Enter>", lambda _e, v=value: paint(hover=v))
                w.bind("<Leave>", lambda _e: paint())
            cards.append((value, card, parts, danger))
        paint()
        return paint

    def update_preview(self):
        if hasattr(self, "style_paint"):
            self.style_paint()  # the style samples speak the server's language and type
        if not hasattr(self, "preview_body"):
            return
        lang = self.server_lang.get() if self.server_lang.get() in LANGS else "en"
        tpl, games = self.tpl.get(), self.picked_topics()
        role_set = core.roles_of(tpl)
        tree = preview_tree(lang, tpl, games, self.builder.get(), self.custom, self.ch_style.get())
        n_text = sum(1 for _c, chs in tree for kind, _n in chs if kind != "🔊")
        n_voice = sum(1 for _c, chs in tree for kind, _n in chs if kind == "🔊")
        self.preview_hint.configure(text=tr("gui_preview_hint", c=len(tree), t=n_text, v=n_voice,
                                            r=len(role_set) + len(games) + len(self.custom["roles"])))
        for w in self.preview_body.winfo_children():
            w.destroy()
        cols = [round_corners(tk.Frame(self.preview_body, bg=BG, padx=12, pady=10), 8) for _ in range(3)]
        for i, col in enumerate(cols):
            self.preview_body.columnconfigure(i, weight=1, uniform="pv")
            col.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 4, 0))
        # roles first (like the role list in Discord), then categories spread over the columns
        roles = tk.Frame(cols[0], bg=BG)
        roles.pack(fill="x", pady=(0, 8))
        self.lbl(roles, tr("gui_roles").upper(), fg=DIM, size=9, bold=True).pack(anchor="w")
        listed = [(clean(core.staff_role_name(key, emoji, lang, tpl)), color) for key, emoji, color, _p in
                  reversed(role_set)]
        listed[-1:-1] = [("⭐ " + clean(f"{e} {n}"), c) for e, n, c in self.custom["roles"]]
        for text, color in listed:
            self.lbl(roles, text, fg=f"#{color:06x}", size=10).pack(anchor="w")
        total = sum(len(chs) + 2 for _c, chs in tree) + len(listed) + 2
        per_col, col_i, used = total / 3, 0, len(listed) + 2
        for cat, chs in tree:
            size = len(chs) + 2
            if used + size / 2 > per_col and col_i < 2:
                col_i, used = col_i + 1, 0
            used += size
            f = tk.Frame(cols[col_i], bg=BG)
            f.pack(fill="x", pady=(0, 8))
            self.lbl(f, "⌄ " + cat.upper(), fg=DIM, size=9, bold=True, anchor="w").pack(fill="x")
            for kind, name in chs:
                mark = {"#": "#", "🔊": "🔊", "💬": "💬"}[kind]
                self.lbl(f, f"  {mark}  {name}", fg=MUTED, size=10, anchor="w").pack(fill="x")

    # ── your own topics, names and channels ──
    ROLE_COLORS = [0x8B5CF6, 0xD946EF, 0xF472B6, 0xEF4444, 0xF97316, 0xF59E0B, 0xFACC15, 0x22C55E,
                   0x10B981, 0x06B6D4, 0x3B82F6, 0x6366F1, 0x99AAB5, 0xFFFFFF]

    def ask_name(self, emoji: str, name: str, extra: str | None = None, cats: list | None = None,
                 cat: str | None = None, color: int | None = None):
        """Small dark dialog: emoji + name (+ category tiles / colour swatches).
        Returns (emoji, name[, category or colour]), «extra» (delete / reset) or None."""
        dlg = tk.Toplevel(self)
        dlg.withdraw()
        dlg.title(clean(tr("gui_dlg_title")))
        dlg.configure(bg=PANEL)
        dlg.resizable(False, False)
        dlg.transient(self)
        e_var, n_var = tk.StringVar(value=emoji), tk.StringVar(value=name)
        pick = {"cat": cat, "color": color}
        result = {"v": None}

        def finish(value):
            result["v"] = value
            dlg.destroy()

        def ok():
            n = " ".join(n_var.get().split())[:40]
            if not n:
                return name_f.configure(highlightbackground=ERR)
            got = (e_var.get().strip()[:8] or emoji, n)
            if cats:
                got += (pick["cat"],)
            elif color is not None:
                got += (pick["color"],)
            finish(got)

        body = tk.Frame(dlg, bg=PANEL, padx=20, pady=16)
        body.pack(fill="both", expand=True)
        self.lbl(body, tr("gui_dlg_title"), size=13, bold=True, anchor="w").grid(row=0, column=0, columnspan=2,
                                                                                 sticky="w", pady=(0, 10))
        self.lbl(body, tr("gui_dlg_emoji"), fg=MUTED, size=10, anchor="w").grid(row=1, column=0, sticky="w")
        self.lbl(body, tr("gui_dlg_name"), fg=MUTED, size=10, anchor="w").grid(row=1, column=1, sticky="w", padx=(10, 0))
        emoji_f = Field(body, e_var, on_enter=ok)
        emoji_f.entry.configure(width=5, justify="center")
        emoji_f.grid(row=2, column=0, sticky="w")
        name_f = Field(body, n_var, on_enter=ok)
        name_f.entry.configure(width=28)
        name_f.grid(row=2, column=1, sticky="ew", padx=(10, 0))
        self.lbl(body, tr("gui_dlg_emoji_hint"), fg=DIM, size=9, anchor="w").grid(row=3, column=0, columnspan=2,
                                                                                  sticky="w", pady=(6, 0))
        if cats:  # where the channel goes
            self.lbl(body, tr("gui_dlg_cat"), fg=MUTED, size=10, anchor="w").grid(row=4, column=0, columnspan=2,
                                                                                 sticky="w", pady=(12, 4))
            grid = tk.Frame(body, bg=PANEL)
            grid.grid(row=5, column=0, columnspan=2, sticky="ew")
            tiles = []

            def paint_cats():
                for key, tile in tiles:
                    on = key == pick["cat"]
                    tile.configure(bg=ACCENT if on else CHIP, fg="white" if on else FG)
            for n, (key, label) in enumerate(cats):
                grid.columnconfigure(n % 3, weight=1, uniform="cat")
                tile = tk.Label(grid, text=clean(label), font=(UI, 10), pady=6, padx=8, cursor="hand2", anchor="w")
                tile.grid(row=n // 3, column=n % 3, sticky="ew", padx=2, pady=2)
                tile.bind("<Button-1>", lambda _e, k=key: (pick.update(cat=k), paint_cats()))
                tiles.append((key, tile))
            paint_cats()
        if color is not None:  # role colour
            self.lbl(body, tr("gui_dlg_color"), fg=MUTED, size=10, anchor="w").grid(row=4, column=0, columnspan=2,
                                                                                   sticky="w", pady=(12, 4))
            row = tk.Frame(body, bg=PANEL)
            row.grid(row=5, column=0, columnspan=2, sticky="w")
            dots = []

            def paint_dots():
                for c, dot in dots:
                    dot.configure(highlightbackground="white" if c == pick["color"] else PANEL)
            for c in self.ROLE_COLORS:
                dot = tk.Frame(row, bg=f"#{c:06x}", width=24, height=24, cursor="hand2", highlightthickness=2)
                dot.pack(side="left", padx=2)
                dot.bind("<Button-1>", lambda _e, c=c: (pick.update(color=c), paint_dots()))
                dots.append((c, dot))
            paint_dots()
        btns = tk.Frame(body, bg=PANEL)
        btns.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(14, 0))
        RButton(btns, tr("gui_dlg_ok"), ok, kind="primary", small=True).pack(side="right")
        RButton(btns, tr("gui_dlg_cancel"), dlg.destroy, kind="ghost", small=True).pack(side="right", padx=8)
        if extra:
            RButton(btns, tr("gui_dlg_" + extra), lambda: finish(extra), kind="danger" if extra == "delete"
                    else "secondary", small=True).pack(side="left")
        dlg.bind("<Escape>", lambda _e: dlg.destroy())
        dlg.update_idletasks()
        w, h = dlg.winfo_reqwidth(), dlg.winfo_reqheight()
        dlg.geometry(f"+{self.winfo_rootx() + (self.winfo_width() - w) // 2}"
                     f"+{self.winfo_rooty() + (self.winfo_height() - h) // 3}")
        dlg.deiconify()
        self.dark_title_bar(dlg)
        dlg.grab_set()
        name_f.entry.focus_set()
        name_f.entry.select_range(0, "end")
        self.wait_window(dlg)
        return result["v"]

    def add_topic(self):
        if len(self.custom["topics"]) >= core.MAX_CUSTOM_TOPICS:
            return self.toast(tr("gui_own_limit", n=core.MAX_CUSTOM_TOPICS), ERR)
        got = self.ask_name("⭐", "")
        if not got:
            return
        n = 1
        while f"my{n}" in self.custom["topics"]:
            n += 1
        key = f"my{n}"
        self.custom["topics"][key] = list(got)
        self.games[key] = tk.BooleanVar(value=True)
        self.fill_chips()

    def edit_topic(self, key: str):
        ui = CONFIG["language"]
        own = key in self.custom["topics"]
        emoji, name, _c = core.topic_meta(key, self.custom)
        got = self.ask_name(emoji, name or core.game_name(key, ui, self.custom),
                            "delete" if own else "reset" if key in self.custom["names"] else None)
        if got is None:
            return
        if got == "delete":
            self.custom["topics"].pop(key, None)
            self.games.pop(key, None)
        elif got == "reset":
            self.custom["names"].pop(key, None)
        elif own:
            self.custom["topics"][key] = list(got)
        elif tuple(got) != (core.TOPICS[key][0], core.game_name(key, ui)):
            self.custom["names"][key] = list(got)
        else:
            self.custom["names"].pop(key, None)
        self.fill_chips()

    def cat_choices(self) -> list[tuple[str, str]]:
        """Categories of the chosen server type, named in the server language: [(key, «📌 Information»)]."""
        lang = self.server_lang.get() if self.server_lang.get() in LANGS else "en"
        tpl = self.tpl.get()
        return [(k, f"{e} {core.tt(lang, tpl, 'cat_' + k)}") for k, e in core.custom_cats(tpl)]

    def add_channel(self, kind: str):
        if len(self.custom["channels"]) >= core.MAX_CUSTOM_CHANNELS:
            return self.toast(tr("gui_own_limit", n=core.MAX_CUSTOM_CHANNELS), ERR)
        got = self.ask_name("💬" if kind == "text" else "🔊", "", cats=self.cat_choices(),
                            cat=core.custom_home(self.tpl.get(), kind))
        if got:
            self.custom["channels"].append([kind, *got])
            self.fill_own_channels()

    def edit_channel(self, n: int):
        kind, emoji, name, cat = self.custom["channels"][n]
        got = self.ask_name(emoji, name, "delete", cats=self.cat_choices(),
                            cat=core.custom_home(self.tpl.get(), kind, cat))
        if got == "delete":
            self.custom["channels"].pop(n)
        elif got:
            self.custom["channels"][n] = [kind, *got]
        self.fill_own_channels()

    # roles
    def add_role(self):
        if len(self.custom["roles"]) >= core.MAX_CUSTOM_ROLES:
            return self.toast(tr("gui_own_limit", n=core.MAX_CUSTOM_ROLES), ERR)
        got = self.ask_name("⭐", "", color=self.ROLE_COLORS[len(self.custom["roles"]) % len(self.ROLE_COLORS)])
        if got:
            self.custom["roles"].append(list(got))
            self.fill_own_roles()

    def edit_role(self, n: int):
        emoji, name, color = self.custom["roles"][n]
        got = self.ask_name(emoji, name, "delete", color=color)
        if got == "delete":
            self.custom["roles"].pop(n)
        elif got:
            self.custom["roles"][n] = list(got)
        self.fill_own_roles()

    def fill_own_roles(self, preview: bool = True):
        for w in self.own_roles.winfo_children():
            w.destroy()
        if not self.custom["roles"]:
            self.lbl(self.own_roles, tr("gui_own_roles_empty"), fg=DIM, size=10, anchor="w").pack(fill="x")
        for n, (emoji, name, color) in enumerate(self.custom["roles"]):
            row = tk.Frame(self.own_roles, bg=BG, padx=10, pady=5)
            row.pack(fill="x", pady=2)
            tk.Frame(row, bg=f"#{color:06x}", width=12, height=12).pack(side="left", padx=(0, 4))
            self.lbl(row, clean(f"{emoji} {name}"), fg=f"#{color:06x}", size=11, anchor="w").pack(
                side="left", padx=6, fill="x", expand=True)
            RButton(row, "🗑️", lambda n=n: (self.custom["roles"].pop(n), self.fill_own_roles()),
                    kind="ghost", small=True).pack(side="right")
            RButton(row, "✏️", lambda n=n: self.edit_role(n), kind="ghost", small=True).pack(side="right", padx=4)
        if preview:
            self.update_preview()

    def fill_own_channels(self, preview: bool = True):
        for w in self.own_list.winfo_children():
            w.destroy()
        if not self.custom["channels"]:
            self.lbl(self.own_list, tr("gui_own_empty"), fg=DIM, size=10, anchor="w").pack(fill="x")
        cats = dict(self.cat_choices())
        for n, (kind, emoji, name, cat) in enumerate(self.custom["channels"]):
            row = tk.Frame(self.own_list, bg=BG, padx=10, pady=5)
            row.pack(fill="x", pady=2)
            self.lbl(row, "#" if kind == "text" else "🔊", fg=DIM, size=11).pack(side="left")
            self.lbl(row, clean(core.custom_channel_name(kind, emoji, name, self.ch_style.get())), size=11,
                     anchor="w").pack(side="left", padx=8)
            self.lbl(row, "→ " + clean(cats[core.custom_home(self.tpl.get(), kind, cat)]), fg=DIM, size=10,
                     anchor="w").pack(side="left", fill="x", expand=True)
            RButton(row, "🗑️", lambda n=n: (self.custom["channels"].pop(n), self.fill_own_channels()),
                    kind="ghost", small=True).pack(side="right")
            RButton(row, "✏️", lambda n=n: self.edit_channel(n), kind="ghost", small=True).pack(side="right", padx=4)
        if preview:
            self.update_preview()

    def toggle_design(self):
        if self.auto.get():
            self.design_skip.pack_forget()
            self.design_box.pack(fill="x")
        else:
            self.design_box.pack_forget()
            self.design_skip.pack(fill="x", pady=(6, 0))
        self.nav_state = None

    def confirm_wipe(self):
        if not messagebox.askyesno("⚠️", tr("gui_wipe_confirm"), icon="warning", parent=self):
            self.wipe.set(False)

    def save_design(self, quiet: bool = False):
        if self.auto.get():
            CONFIG["auto_setup"] = {"lang": self.server_lang.get() if self.server_lang.get() in LANGS else "en",
                                    "template": self.tpl.get(), "games": self.picked_topics(),
                                    "name": self.name.get().strip()[:100] or None,
                                    "wipe": self.wipe.get(), "builder": self.builder.get(),
                                    "icon": self.icon_path.get() or None, "banner": self.banner_path.get() or None,
                                    "tagline": self.tagline.get().strip()[:80] or None,
                                    "custom": self.custom, "style": self.ch_style.get()}
            msg = tr("gui_saved")
        else:
            CONFIG.pop("auto_setup", None)
            msg = tr("gui_saved_off")
        save()
        self.nav_state = None
        if not quiet:
            self.toast(msg)

    # ── 4 · run ──
    def page_run(self) -> tk.Frame:
        page = tk.Frame(self.body, bg=BG)
        # the server banner as a wide strip on top (follows the «Design» page: type, name, own picture)
        self.run_banner = tk.Label(page, bg=BG, bd=0)
        self.run_banner.pack(fill="x", pady=(0, 12))
        self.run_banner.bind("<Configure>", lambda e: self.paint_run_banner(e.width))
        page.bind("<Configure>", lambda _e: self.paint_run_banner())  # window got taller / shorter
        hero = round_corners(tk.Frame(page, bg=PANEL, padx=20, pady=16))
        hero.pack(fill="x", pady=(0, 12))
        left = tk.Frame(hero, bg=PANEL)
        left.pack(side="left", fill="x", expand=True)
        self.hero_status = self.lbl(left, "", size=19, bold=True)
        self.hero_status.pack(anchor="w")
        self.hero_sub = self.lbl(left, "", fg=MUTED)
        self.hero_sub.pack(anchor="w", pady=(2, 0))
        self.start_btn = RButton(hero, deco("🚀", tr("gui_start").lstrip("▶ ")), self.start_bot, kind="success", min_width=190)
        self.stop_btn = RButton(hero, deco("⏹", tr("gui_stop").lstrip("■ ")), self.stop_bot, kind="danger", min_width=190)

        self.show_wrap = round_corners(tk.Frame(page, bg=PANEL), 14)
        self.show = BuildShow(self.show_wrap, self.anim)
        self.show.pack(fill="x")
        tiles = tk.Frame(page, bg=BG)
        tiles.pack(fill="x", pady=(0, 12))
        self.show_before = tiles
        self.tiles = {}
        for i, (key, icon) in enumerate((("gui_servers", "🌐"), ("gui_ping", "📶"), ("gui_uptime", "⏱"))):
            tiles.columnconfigure(i, weight=1, uniform="t")
            t = round_corners(tk.Frame(tiles, bg=PANEL, padx=16, pady=12))
            t.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0))
            self.lbl(t, f"{icon}  {tr(key)}", fg=DIM, size=10).pack(anchor="w")
            v = self.lbl(t, "—", size=21, bold=True)
            v.pack(anchor="w", pady=(2, 0))
            self.tiles[key] = v

        acts = tk.Frame(page, bg=BG)
        acts.pack(fill="x", pady=(0, 12))
        self.show_after = acts
        RButton(acts, "🔗 " + tr("gui_copy_invite"), self.copy_invite).pack(side="left")
        RButton(acts, deco("💬", tr("gui_open_discord")) + "  ↗", self.open_discord).pack(side="left", padx=8)
        RButton(acts, "← " + step_name("gui_tab_design"), lambda: self.show_page(2), kind="ghost").pack(side="right")

        self.banner = tk.Frame(page, bg="#1f4d33", padx=16, pady=12)
        self.log_card = c = round_corners(tk.Frame(page, bg=PANEL, padx=14, pady=12))
        c.pack(fill="both", expand=True)
        head = tk.Frame(c, bg=PANEL)
        head.pack(fill="x", pady=(0, 8))
        self.lbl(head, "📜 " + tr("gui_log"), size=12, bold=True).pack(side="left")
        RButton(head, deco("🗑", tr("gui_clear_log")), self.clear_log, kind="ghost", small=True).pack(side="right")
        RButton(head, deco("📋", tr("gui_copy_log")), self.copy_log, kind="ghost", small=True).pack(side="right", padx=4)
        wrap = tk.Frame(c, bg=SIDE)
        wrap.pack(fill="both", expand=True)
        self.log = tk.Text(wrap, wrap="word", bg=SIDE, fg=SOFT, relief="flat", font=(MONO, 11),
                           padx=12, pady=10, insertbackground=FG, highlightthickness=0, spacing1=1, spacing3=1)
        sb = SlimBar(wrap, self.log.yview, bg=SIDE)
        self.log.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y", padx=(0, 3), pady=4)
        self.log.pack(side="left", fill="both", expand=True)
        for tag, color in (("ok", "#7ee2a8"), ("err", "#ff8a8c"), ("warn", "#f5cf72"), ("dim", FAINT)):
            self.log.tag_configure(tag, foreground=color)
        self.log.tag_configure("link", foreground=LINK, underline=True)
        self.log.tag_bind("link", "<Enter>", lambda _e: self.log.configure(cursor="hand2"))
        self.log.tag_bind("link", "<Leave>", lambda _e: self.log.configure(cursor="xterm"))
        self.log.bind("<Key>", lambda e: None if (e.state & 4) else "break")  # read-only, Ctrl+C still works
        layout_proof_shortcuts(self.log)
        self.append_log(self.log_text, remember=False)
        self.show_banner()
        self.anim_tick()
        return page

    # ── the build animation ──
    def anim_set(self, phase: str, until: float = 0.0):
        self.anim.set(phase, until)
        self.anim_tick()

    def anim_tick(self):
        """Draws the next frame (~30 per second) while there is something to show; hides the card after."""
        a, wrap = self.anim, getattr(self, "show_wrap", None)
        if a.phase != "idle" and a.until and time.time() > a.until:
            a.set("idle")
        if wrap is None or not wrap.winfo_exists():
            return
        if a.phase == "idle":
            if wrap.winfo_manager():
                wrap.pack_forget()
                self.show_before.pack(fill="x", pady=(0, 12), before=self.show_after)
                self.paint_run_banner()
            return
        if not wrap.winfo_manager():
            self.show_before.pack_forget()
            wrap.pack(fill="x", pady=(0, 12), before=self.show_after)
        if self._anim_running:
            return
        self._anim_running = True
        try:
            if getattr(self, "page_idx", 0) == 3:  # draw only when the page is on screen
                self.show.draw()
        finally:
            self._anim_running = False
        if getattr(self, "_anim_after", None):
            self.after_cancel(self._anim_after)
        self._anim_after = self.after(33, self.anim_tick)

    def paint_run_banner(self, width: int = 0):
        """Cuts a wide strip out of the middle of the banner (where the server name is) and rounds its corners."""
        src, label = getattr(self, "banner_src", None), getattr(self, "run_banner", None)
        if src is None or label is None or Image is None or not label.winfo_exists():
            return
        width = width or label.master.winfo_width()  # the page's width (the strip may be hidden)
        if width < 50:
            return
        # the log below needs room too: small screens (laptops) get a lower strip or none at all
        room = self.winfo_height() - 640
        height = min(210, round(width * 0.24), room)
        if getattr(self, "_run_banner_key", None) == (id(src), width, height):
            return
        self._run_banner_key = (id(src), width, height)
        if height < 80:
            label.pack_forget()
            return
        if not label.winfo_ismapped():
            label.pack(fill="x", pady=(0, 12), before=label.master.winfo_children()[1])
        k = src.width / width
        crop_h = min(src.height, round(height * k))
        mid = src.height * (0.42 if src.height / src.width > 0.5 else 0.5)  # 16:9 picture → its text sits a bit high
        top = int(max(0, min(src.height - crop_h, mid - crop_h / 2)))
        im = src.crop((0, top, src.width, top + crop_h)).resize((width, height), Image.LANCZOS)
        big = Image.new("L", (width * 3, height * 3), 0)
        ImageDraw.Draw(big).rounded_rectangle((0, 0, width * 3 - 1, height * 3 - 1), radius=36, fill=255)
        im.putalpha(big.resize((width, height), Image.LANCZOS))
        self.pics["run_banner"] = ImageTk.PhotoImage(im)
        label.configure(image=self.pics["run_banner"], height=height)

    def show_banner(self):
        """After the server is built: «ready!» + a button to delete the token from this computer."""
        for w in self.banner.winfo_children():
            w.destroy()
        if not self.built or not self.has_token():
            self.banner.pack_forget()
            return
        name, builder = self.built
        self.lbl(self.banner, tr("gui_built_builder" if builder else "gui_built_stay", name=name), fg="white",
                 bold=True, wraplength=520, justify="left").pack(side="left", fill="x", expand=True)
        RButton(self.banner, deco("👌", tr("gui_dismiss")), self.hide_banner, kind="ghost").pack(side="right", padx=(8, 0))
        RButton(self.banner, tr("gui_del_token"), self.delete_token, kind="danger").pack(side="right")
        self.banner.pack(fill="x", pady=(0, 12), before=self.log_card)

    def hide_banner(self):
        self.built = None
        self.show_banner()

    @staticmethod
    def line_tag(line: str) -> str | None:
        if any(m in line for m in ("❌", "Traceback", "Error", "ERROR")):
            return "err"
        if any(m in line for m in ("⚠", "WARNING")):
            return "warn"
        if any(m in line for m in ("✅", "🎉", "🟢", "🏗")):
            return "ok"
        if "INFO" in line or line.startswith("   •"):
            return "dim"
        return None

    def append_log(self, s: str, remember: bool = True):
        if remember:
            self.log_text += s
        for line in clean(s).splitlines(keepends=True):
            tag = self.line_tag(line)
            pos = 0
            for m in URL_RE.finditer(line):
                self.log.insert("end", line[pos:m.start()], tag or ())
                link = f"u{self.log.index('end')}"
                self.log.insert("end", m.group(0), ("link", link))
                self.log.tag_bind(link, "<Button-1>", lambda _e, u=m.group(0): webbrowser.open(u))
                pos = m.end()
            self.log.insert("end", line[pos:], tag or ())
        self.log.see("end")

    def clear_log(self):
        self.log_text = ""
        self.log.delete("1.0", "end")

    def copy_log(self):
        self.clipboard_clear()
        self.clipboard_append(self.log_text)
        self.toast(tr("gui_copied"))

    def invite_url(self) -> str | None:
        app_id = (self.app_info or {}).get("id") or (self.client.user.id if self.client and self.client.user else None)
        gid = parse_guild(self.guild.get())
        if not app_id:
            return None
        return core.invite_link(app_id, gid) if gid else (
            f"https://discord.com/oauth2/authorize?client_id={app_id}&scope=bot+applications.commands&permissions=8")

    def copy_invite(self):
        url = self.invite_url()
        if not url:
            self.toast(tr("gui_need_token"), WARN)
            return
        self.clipboard_clear()
        self.clipboard_append(url)
        self.toast(tr("gui_copied"))

    def open_discord(self):
        gid = parse_guild(self.guild.get())
        webbrowser.open(f"https://discord.com/channels/{gid}" if gid else "https://discord.com/app")

    def pump(self):
        chunks = []
        try:
            while True:
                chunks.append(self.q.get_nowait())
        except queue.Empty:
            pass
        if chunks:
            self.append_log("".join(chunks))
        try:
            while True:
                step, info = self.steps.get_nowait()
                if step == "start":
                    self.anim.start(info)
                    self.anim_tick()
                elif step in ("channel", "delete", "role", "guild"):
                    self.anim.event(step, info)
                elif step == "fail":
                    if self.anim.phase == "build":
                        self.anim_set("fail", 7)
                else:
                    self.anim.step(step)
        except queue.Empty:
            pass
        try:
            while True:
                self.built = self.events.get_nowait()
                self.anim.finish(self.built[0])
                self.show_banner()
                self.show_page(3)
        except queue.Empty:
            pass
        client = self.client
        if self.status == "starting" and client is not None and client.is_ready():
            self.status = "on"
            self.started_at = time.time()
            if self.anim.phase == "connect":
                self.anim_set("online", 3)
        alive = self.thread is not None and self.thread.is_alive()
        if not alive and self.status != "off":
            self.status = "off"
            if self.anim.phase in ("connect", "online"):
                self.anim_set("idle")
            elif self.anim.phase == "build":
                self.anim_set("fail", 7)
            self.check_token()  # the bot may have left the server (Builder) → refresh
        self.refresh_status()
        if self.status != "off" and self.status_dot.winfo_exists():
            base = WARN if self.status == "starting" else OK
            speed = 5.0 if self.status == "starting" else 2.2
            self.status_dot.configure(fg=_mix(base, PANEL, 0.6 * (1 + math.sin(time.time() * speed)) / 2))
        self.after(60 if self.status != "off" else 150, self.pump)

    def refresh_status(self):
        key, color = {"off": ("gui_status_off", DIM), "starting": ("gui_status_starting", WARN),
                      "on": ("gui_status_on", OK)}[self.status]
        text = clean(tr(key)).lstrip("⚪🟡🟢 ")
        self.status_dot.configure(fg=color)
        self.status_lbl.configure(text=text)
        if getattr(self, "_hero_key", None) != key:
            self._hero_key = key
            # the big status: nicer emoji than the plain coloured circles of the console texts
            text = clean(tr(key)).lstrip("⚪🟡🟢 ")
            set_label(self.hero_status, {"off": "💤", "starting": "⏳", "on": "🟢"}[self.status] + " " + text, 19)
        gid = parse_guild(self.guild.get())
        name = next((g["name"] for g in self.guilds or [] if str(g["id"]) == gid), None) or (f"ID {gid}" if gid else "—")
        self.hero_sub.configure(text=f"🤖 {CONFIG.get('bot_name', '—')}   ·   🏠 {name}")
        running = self.status != "off"
        if running and not self.stop_btn.winfo_ismapped():
            self.start_btn.pack_forget()
            self.stop_btn.pack(side="right")
        elif not running and not self.start_btn.winfo_ismapped():
            self.stop_btn.pack_forget()
            self.start_btn.pack(side="right")
        self.del_btn.set_enabled(self.has_token())
        client = self.client
        if self.status == "on" and client is not None:
            up = int(time.time() - self.started_at)
            self.tiles["gui_servers"].configure(text=str(len(client.guilds)))
            lat = client.latency
            self.tiles["gui_ping"].configure(text=f"{lat * 1000:.0f} ms" if lat == lat and lat < 60 else "—")
            self.tiles["gui_uptime"].configure(text=f"{up // 3600}:{up // 60 % 60:02d}:{up % 60:02d}")
        else:
            for v in self.tiles.values():
                v.configure(text="—")
        self.refresh_nav()

    # ───────────────────────── actions ─────────────────────────
    def set_alpha(self, value: float):
        try:
            self.attributes("-alpha", value)
        except tk.TclError:  # some Linux window managers can't do it — no fade then
            pass

    def fade_in(self, start: float = 0.0):
        self.set_alpha(start)
        tween(self, "fade", 320, lambda t: self.set_alpha(start + (1 - start) * t))

    def fade_rebuild(self, work):
        """Dims the window, rebuilds it (theme / language) and brings it back — no hard flash."""
        def done():
            work()
            self.update_idletasks()
            self.fade_in(0.25)
        tween(self, "fade", 120, lambda t: self.set_alpha(1 - 0.75 * t), done)

    def change_language(self, code: str):
        CONFIG["language"] = code
        save()
        self.fade_rebuild(self.build)

    def change_theme(self, name: str):
        if name == (CONFIG.get("theme") or "neon"):
            return
        CONFIG["theme"] = name
        save()

        def work():
            apply_theme(name)
            for key in [k for k in self.pics if k.startswith("gi") or k == "author_fallback"]:
                del self.pics[key]  # letter circles were drawn in the old colours
            self.configure(bg=BG)
            self.style()
            self.dark_title_bar()
            self.build()
        self.fade_rebuild(work)

    def paste_token(self):
        try:
            self.token.set(self.clipboard_get().strip().strip('"').strip("'"))
        except tk.TclError:
            return
        self.check_token()

    def save_token(self):
        CONFIG["remember_token"] = self.remember.get()
        tok = self.token.get().strip()
        if self.remember.get() and tok.count(".") == 2 and not os.getenv("DISCORD_TOKEN"):
            CONFIG["token"] = tok
        else:
            CONFIG.pop("token", None)
        save()

    def has_token(self) -> bool:
        return bool(CONFIG.get("token") or self.token.get().strip())

    def delete_token(self):
        if not self.has_token():
            return
        if not messagebox.askyesno("🔑", tr("gui_del_token_confirm"), parent=self):
            return
        app_id = (self.app_info or {}).get("id")
        CONFIG.pop("token", None)
        CONFIG["remember_token"] = False  # don't save it again by itself
        save()
        self.remember.set(False)
        self.token.set("")
        self.app_info = self.guilds = None
        self.built = None
        self.show_banner()
        self.set_bot_msg("", MUTED)
        self.refresh_bot_ui()
        self.refresh_guild_ui()
        self.refresh_status()
        if messagebox.askyesno("🔑", tr("gui_del_token_done"), parent=self):
            webbrowser.open(f"https://discord.com/developers/applications/{app_id}/bot" if app_id
                            else "https://discord.com/developers/applications")

    def background(self, work, done):
        """Runs a slow network call without freezing the window."""
        def run():
            try:
                res = work()
            except Exception as e:  # noqa: BLE001
                res = e
            self.after(0, lambda: done(res))
        threading.Thread(target=run, daemon=True).start()

    def check_token(self):
        tok = self.token.get().strip().strip('"').strip("'")
        self.token.set(tok)
        if tok.count(".") != 2:
            self.app_info = self.guilds = None
            self.set_bot_msg(tr("con_bad_token_retry") if tok else "", ERR)
            self.refresh_bot_ui()
            self.refresh_guild_ui()
            return
        self.set_bot_msg(tr("con_checking"), MUTED)

        def work():
            app = core.api(tok, "/applications/@me")
            guilds = core.api(tok, "/users/@me/guilds") if app is not None else None
            return app, guilds

        def done(res):
            if isinstance(res, core.BadToken):
                self.app_info = self.guilds = None
                self.set_bot_msg(tr("con_bad_token_retry"), ERR)
            elif isinstance(res, Exception) or res[0] is None:
                self.set_bot_msg(tr("con_offline"), WARN)
            else:
                self.app_info, self.guilds = res
                app = self.app_info
                CONFIG["bot_name"] = (app.get("bot") or {}).get("username") or app.get("name", "?")
                msg = tr("con_bot_ok", bot=CONFIG["bot_name"])
                if app.get("bot_public") is False:
                    msg += "\n" + tr("con_not_public",
                                     url=f"https://discord.com/developers/applications/{app['id']}/bot")
                self.set_bot_msg(msg, OK)
                self.save_token()
                if not CONFIG.get("guild_id") and self.guilds and len(self.guilds) == 1:
                    CONFIG["guild_id"] = int(self.guilds[0]["id"])
                    self.guild.set(str(CONFIG["guild_id"]))
                    save()
                self.load_pictures()
            self.refresh_bot_ui()
            self.refresh_guild_ui()
            self.nav_state = None
        self.background(work, done)

    def load_pictures(self):
        """Bot avatar and server icons from Discord's CDN (in the background)."""
        app, guilds = self.app_info or {}, list(self.guilds or [])[:30]
        b = app.get("bot") or {}
        urls = {}
        if b.get("avatar"):
            urls["avatar"] = f"https://cdn.discordapp.com/avatars/{b.get('id', app.get('id'))}/{b['avatar']}.png?size=128"
        elif app.get("icon"):
            urls["avatar"] = f"https://cdn.discordapp.com/app-icons/{app['id']}/{app['icon']}.png?size=128"
        else:
            urls["avatar"] = "https://cdn.discordapp.com/embed/avatars/0.png"
        for g in guilds:
            if g.get("icon"):
                urls[f"g{g['id']}"] = f"https://cdn.discordapp.com/icons/{g['id']}/{g['icon']}.png?size=64"
        urls = {k: u for k, u in urls.items() if self.pic_data.get(k, (None,))[0] != u}
        if not urls:
            return

        def work():
            return {k: (u, fetch(u)) for k, u in urls.items()}

        def done(res):
            if isinstance(res, Exception):
                return
            for k, (u, data) in res.items():
                if data:
                    self.pic_data[k] = (u, data)
                    self.pics[k] = circle_image(data, 64 if k == "avatar" else 36)
            self.refresh_bot_ui()
            self.refresh_guild_ui()
        self.background(work, done)

    def check_guild(self):
        gid = parse_guild(self.guild.get())
        if not gid:
            for w in self.guild_status.winfo_children():
                w.destroy()
            self.lbl(self.guild_status, tr("con_bad_guild"), fg=ERR).pack(anchor="w", pady=(12, 0))
            return
        self.guild.set(gid)
        CONFIG["guild_id"] = int(gid)
        save()
        self.refresh_guild_ui()
        self.nav_state = None
        if self.app_info is not None:
            self.check_token()

    def ready(self) -> bool:
        return self.token.get().strip().count(".") == 2 and bool(parse_guild(self.guild.get()))

    def start_bot(self):
        if self.status != "off":
            return
        if not self.ready():
            messagebox.showinfo("DS GameZone", tr("gui_not_ready"), parent=self)
            self.show_page(0 if self.token.get().strip().count(".") != 2 else 1)
            return
        token, gid = self.token.get().strip(), int(parse_guild(self.guild.get()))
        CONFIG["guild_id"] = gid
        self.save_token()
        if self.auto.get() and "auto_setup" not in CONFIG and not core.gdata(gid).get("created"):
            self.save_design(quiet=True)
        save()
        self.status = "starting"
        self.anim_set("connect")
        self.refresh_status()
        self.show_page(3)
        print(tr("con_storage", path=PRIVATE))
        self.thread = threading.Thread(target=self.run_bot, args=(token, gid), daemon=True)
        self.thread.start()

    def run_bot(self, token: str, gid: int):
        handler = logging.StreamHandler(sys.stderr)
        discord.utils.setup_logging(handler=handler, level=logging.INFO)
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self.loop = loop

        async def runner():
            for members in (True, False):
                self.client = core.DSGameZoneBot(gid, members_intent=members)
                try:
                    async with self.client:
                        await self.client.start(token)
                    return
                except discord.PrivilegedIntentsRequired:
                    print(tr("con_intent"))
                except discord.LoginFailure:
                    CONFIG.pop("token", None)
                    save()
                    print(tr("con_bad_token"))
                    return

        try:
            loop.run_until_complete(runner())
        except Exception:  # noqa: BLE001
            import traceback
            traceback.print_exc()
        finally:
            try:
                loop.run_until_complete(loop.shutdown_asyncgens())
            except Exception:  # noqa: BLE001
                pass
            loop.close()
            self.loop = self.client = None
            logging.getLogger().removeHandler(handler)
            print("\n" + tr("gui_status_off") + "\n")

    def stop_bot(self):
        if self.loop and self.client and not self.loop.is_closed():
            asyncio.run_coroutine_threadsafe(self.client.close(), self.loop)

    def clear_settings(self):
        if not messagebox.askyesno("🧹", tr("gui_clear_confirm"), parent=self):
            return
        if self.status != "off":
            self.stop_bot()
        lang = CONFIG.get("language", "en")
        for path in (CONFIG_PATH, DATA_PATH, CONFIG_PATH.with_suffix(".tmp"), DATA_PATH.with_suffix(".tmp"), *LEGACY,
                     *PICTURES.values()):
            path.unlink(missing_ok=True)
        try:
            PRIVATE.rmdir()
        except OSError:
            pass
        shutil.rmtree(core.BASE / "__pycache__", ignore_errors=True)
        CONFIG.clear()
        core.DATA.clear()
        CONFIG["language"] = lang  # keep the window in the same language (not saved to disk)
        self.token.set("")
        self.guild.set("")
        self.name.set("")
        self.wipe.set(False)
        self.icon_path.set("")
        self.banner_path.set("")
        self.tagline.set("")
        self.app_info = self.guilds = None
        self.bot_msg = ("", MUTED)
        self.pics.clear()
        self.pic_data.clear()
        self.page_idx = 0
        self.build()
        messagebox.showinfo("🧹", core.t(lang, "con_cleared"), parent=self)

    def open_folder(self):
        PRIVATE.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(PRIVATE)  # noqa: S606
        else:
            webbrowser.open(PRIVATE.as_uri())

    def on_close(self):
        if self.status != "off":
            if not messagebox.askyesno("DS GameZone", tr("gui_running_close"), parent=self):
                return
            self.stop_bot()
            if self.thread:
                self.thread.join(timeout=5)
        self.destroy()


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
