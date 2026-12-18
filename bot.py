#!/usr/bin/env python3
"""
DS GameZone — turns any Discord server into a beautiful gaming server
with one command: /setup.  10 languages, game roles, private game rooms,
temporary voice rooms, tickets, logs, counters, logo & banner.

Author:  iceroot404
License: MIT
"""
from __future__ import annotations

import asyncio
import datetime
import io
import json
import locale
import os
import random
import re
import shutil
import sys
import time
import traceback
import urllib.error
import urllib.request
from pathlib import Path

import discord
from discord import app_commands, ui
from discord.app_commands import locale_str as _

try:
    import art  # needs Pillow; logo/banner are skipped without it
except ImportError:
    art = None

__author__ = "iceroot404"
__version__ = "2.5.0"
CREDIT = "DS GameZone · made by iceroot404"

for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

BASE = Path(__file__).resolve().parent


def private_dir() -> Path:
    """Settings & data live in the current Windows/Linux/macOS USER's own folder — never in the project
    folder. So zipping / sharing / uploading the project can't leak your token or your servers' data,
    and another person who runs a copy of the project never sees them."""
    home = os.getenv("DS_GAMEZONE_HOME") or os.getenv("GAMEZONE_HOME")
    if home:
        return Path(home)
    if os.name == "nt":
        root, new, old = Path(os.getenv("APPDATA") or Path.home() / "AppData" / "Roaming"), "DSGameZone", "GameZoneSetupBot"
    else:
        root, new, old = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config"), "ds-gamezone", "gamezone-setup-bot"
    if not (root / new).exists() and (root / old).is_dir():  # renamed project → keep your saved settings
        try:
            (root / old).rename(root / new)
        except OSError:
            return root / old
    return root / new


PRIVATE = private_dir()
CONFIG_PATH = PRIVATE / "config.json"
DATA_PATH = PRIVATE / "data.json"
LEGACY = [BASE / "config.json", BASE / "data.json"]  # where older versions kept them
# your own logo / banner picked in the window (copied here, so the original file may be moved or deleted)
PICTURES = {"icon": PRIVATE / "logo.png", "banner": PRIVATE / "banner.png"}


def read_picture(path) -> bytes | None:
    try:
        return Path(path).read_bytes() if path else None
    except OSError:
        return None

ACCENT, GREEN, RED, GOLD = 0x8B5CF6, 0x22C55E, 0xEF4444, 0xF59E0B
PO = discord.PermissionOverwrite

BANNER = r"""
   ____                      _____
  / ___| __ _ _ __ ___   ___|__  /___  _ __   ___
 | |  _ / _` | '_ ` _ \ / _ \ / // _ \| '_ \ / _ \
 | |_| | (_| | | | | | |  __// /| (_) | | | |  __/
  \____|\__,_|_| |_| |_|\___/____\___/|_| |_|\___|
        Setup Bot v{ver}  ·  made by iceroot404
"""

# ─────────────────────────── LANGUAGES ───────────────────────────
LANGS: dict[str, dict] = {
    p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((BASE / "locales").glob("*.json"))
}
_ORDER = ["en", "ru", "uk", "zh", "es", "pt", "fr", "de", "tr", "ja"]
LANG_CODES = [c for c in _ORDER if c in LANGS] + [c for c in LANGS if c not in _ORDER]


def t(lang: str, key: str, /, **kw):
    """Translated string (falls back to English, then to the key itself)."""
    s = LANGS.get(lang, {}).get(key)
    if s is None:
        s = LANGS["en"].get(key, key)
    return s.format(**kw) if kw and isinstance(s, str) else s


def lang_from_locale(loc) -> str:
    code = str(getattr(loc, "value", loc)).split("-")[0].lower()
    return code if code in LANGS else "en"


# ─────────────────────────── STORAGE ───────────────────────────
def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")  # write-then-rename: a crash never leaves a half-written file
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)
    if os.name != "nt":
        os.chmod(path, 0o600)  # only this user can read it


def migrate_legacy():
    """Moves config.json / data.json out of the project folder (older versions kept them there)."""
    for old, new in zip(LEGACY, (CONFIG_PATH, DATA_PATH)):
        if old.exists():
            if not new.exists():
                save_json(new, load_json(old, {}))
            old.unlink()


migrate_legacy()
CONFIG: dict = load_json(CONFIG_PATH, {})
DATA: dict = load_json(DATA_PATH, {})


def forget_guild(guild_id: int):
    """Deletes everything stored about a server (levels, warnings, tickets, channel IDs)."""
    if DATA.pop(str(guild_id), None) is not None:
        save_data()


def save_data():
    save_json(DATA_PATH, DATA)


def gdata(guild_id) -> dict:
    return DATA.setdefault(str(guild_id), {})


def glang(guild_id) -> str:
    return gdata(guild_id).get("lang", "en")


def con(key: str, /, **kw) -> str:
    return t(CONFIG.get("language", "en"), key, **kw)


# ─────────────────────────── CATALOG ───────────────────────────
# key: (emoji, name or None = translated, role color)
GAMES: dict[str, tuple[str, str | None, int]] = {
    "cs2": ("🔫", "CS2", 0xF59E0B),
    "valorant": ("🎯", "Valorant", 0xFF4655),
    "dota2": ("🏹", "Dota 2", 0xDC2626),
    "lol": ("🧙", "League of Legends", 0xC89B3C),
    "minecraft": ("🧱", "Minecraft", 0x22C55E),
    "fortnite": ("🪂", "Fortnite", 0x3B82F6),
    "apex": ("🛸", "Apex Legends", 0xB91C1C),
    "gta": ("🚗", "GTA V", 0x16A34A),
    "roblox": ("🟥", "Roblox", 0xE11D48),
    "pubg": ("🍳", "PUBG", 0xF2A900),
    "cod": ("💣", "Call of Duty", 0x84CC16),
    "overwatch": ("🦾", "Overwatch 2", 0xF97316),
    "rust": ("🪓", "Rust", 0xCE422B),
    "rocketleague": ("⚽", "Rocket League", 0x0EA5E9),
    "genshin": ("✨", "Genshin Impact", 0xA78BFA),
    "eafc": ("🏟️", "EA FC", 0x10B981),
    "mobile": ("📱", None, 0x06B6D4),
}
DEFAULT_GAMES = ["cs2", "valorant", "dota2", "minecraft", "fortnite", "gta", "roblox", "mobile"]

# The other server types have their own «topics» instead of games (names are translated: «topic_<key>»).
# A topic works exactly like a game: its own role + a private room that opens when you pick it.
DEPARTMENTS: dict[str, tuple[str, str | None, int]] = {
    "dev": ("💻", None, 0x3B82F6),
    "design": ("🎨", None, 0xEC4899),
    "marketing": ("📣", None, 0xF97316),
    "sales": ("💰", None, 0x22C55E),
    "hr": ("🤝", None, 0xA855F7),
    "helpdesk": ("🛠️", None, 0x06B6D4),
    "finance": ("📊", None, 0xEAB308),
    "management": ("📋", None, 0xEF4444),
}
SUBJECTS: dict[str, tuple[str, str | None, int]] = {
    "math": ("➗", None, 0x3B82F6),
    "physics": ("⚛️", None, 0x8B5CF6),
    "chemistry": ("🧪", None, 0x22C55E),
    "biology": ("🧬", None, 0x10B981),
    "history": ("🏛️", None, 0xD97706),
    "languages": ("🗣️", None, 0xEC4899),
    "literature": ("📖", None, 0xF43F5E),
    "informatics": ("🖥️", None, 0x06B6D4),
}
INTERESTS: dict[str, tuple[str, str | None, int]] = {
    "games": ("🎮", None, 0x8B5CF6),
    "movies": ("🎬", None, 0xEF4444),
    "music": ("🎵", None, 0xEC4899),
    "anime": ("🍥", None, 0xF472B6),
    "sport": ("⚽", None, 0x22C55E),
    "food": ("🍕", None, 0xF97316),
    "travel": ("✈️", None, 0x0EA5E9),
    "books": ("📚", None, 0xD97706),
}
STREAM_TOPICS: dict[str, tuple[str, str | None, int]] = {
    "livealerts": ("🔴", None, 0xEF4444),
    "videoalerts": ("📺", None, 0xF97316),
    "gamenights": ("🎮", None, 0x8B5CF6),
    "clipmakers": ("✂️", None, 0x06B6D4),
    "artclub": ("🎨", None, 0xEC4899),
    "irl": ("📷", None, 0x22C55E),
    "giveaways": ("🎁", None, 0xEAB308),
    "offstream": ("💬", None, 0x9146FF),
}
GENRES: dict[str, tuple[str, str | None, int]] = {
    "rock": ("🎸", None, 0xEF4444),
    "hiphop": ("🎤", None, 0xF59E0B),
    "electronic": ("🎛️", None, 0x06B6D4),
    "pop": ("🎧", None, 0xEC4899),
    "jazz": ("🎷", None, 0xD97706),
    "metal": ("🤘", None, 0x64748B),
    "classical": ("🎻", None, 0xA855F7),
    "producing": ("🎹", None, 0x22C55E),
}
FANDOMS: dict[str, tuple[str, str | None, int]] = {
    "animeclub": ("🍥", None, 0xF472B6),
    "manga": ("📚", None, 0x3B82F6),
    "ongoing": ("🌸", None, 0xF9A8D4),
    "fanart": ("🎨", None, 0xA855F7),
    "cosplay": ("👘", None, 0xEF4444),
    "animeost": ("🎶", None, 0x06B6D4),
    "gacha": ("🎲", None, 0xEAB308),
    "novels": ("📖", None, 0x22C55E),
}
MARKETS: dict[str, tuple[str, str | None, int]] = {
    "bitcoin": ("🟠", None, 0xF7931A),
    "altcoins": ("🪙", None, 0xEAB308),
    "trading": ("📈", None, 0x22C55E),
    "stocks": ("📊", None, 0x3B82F6),
    "defi": ("🏦", None, 0x8B5CF6),
    "nft": ("🖼️", None, 0xEC4899),
    "startups": ("🚀", None, 0xF97316),
    "signals": ("📡", None, 0x06B6D4),
}
TOPICS = {**GAMES, **DEPARTMENTS, **SUBJECTS, **INTERESTS, **STREAM_TOPICS, **GENRES, **FANDOMS, **MARKETS}

MOD_PERMS = discord.Permissions(
    manage_messages=True, kick_members=True, mute_members=True, deafen_members=True,
    move_members=True, moderate_members=True, manage_nicknames=True, view_audit_log=True,
)
NONE, ADMIN = discord.Permissions.none(), discord.Permissions(administrator=True)
# lowest → highest. «player» = the role you get for accepting the rules, «mod» = moderators (tickets, commands)
STAFF = [
    ("player", "🎮", 0x5865F2, NONE),
    ("bots", "🤖", 0x99AAB5, NONE),
    ("streamer", "🎥", 0x9146FF, NONE),
    ("vip", "💎", 0xF472B6, NONE),
    ("mod", "⚔️", 0x3B82F6, MOD_PERMS),
    ("admin", "🛡️", RED, ADMIN),
    ("owner", "👑", 0xFACC15, ADMIN),
]

# ─────────────────────────── SERVER TYPES ───────────────────────────
# Like Discord's «Create a server» templates. Each type has its own roles, topics and channels;
# its texts are «<type>:<key>» in the locale files (missing ones fall back to the shared «<key>»).
TEMPLATES: dict[str, dict] = {
    "gaming": {"emoji": "🎮", "topics": GAMES, "default": DEFAULT_GAMES, "roles": STAFF},
    "company": {"emoji": "💼", "topics": DEPARTMENTS,
                "default": ["dev", "design", "marketing", "sales", "hr", "management"],
                "roles": [("intern", "🎓", 0x94A3B8, NONE), ("player", "👔", 0x5865F2, NONE),
                          ("bots", "🤖", 0x99AAB5, NONE), ("lead", "⭐", 0xF59E0B, NONE),
                          ("mod", "💼", 0x3B82F6, MOD_PERMS), ("admin", "🛡️", RED, ADMIN),
                          ("owner", "👑", 0xFACC15, ADMIN)]},
    "study": {"emoji": "📚", "topics": SUBJECTS,
              "default": ["math", "physics", "chemistry", "history", "languages", "informatics"],
              "roles": [("player", "🎒", 0x5865F2, NONE), ("bots", "🤖", 0x99AAB5, NONE),
                        ("mentor", "📘", 0x10B981, NONE), ("mod", "🍎", 0x3B82F6, MOD_PERMS),
                        ("admin", "🛡️", RED, ADMIN), ("owner", "👑", 0xFACC15, ADMIN)]},
    "friends": {"emoji": "🍕", "topics": INTERESTS,
                "default": ["games", "movies", "music", "anime", "sport", "food"],
                "roles": [("player", "🙂", 0x5865F2, NONE), ("bots", "🤖", 0x99AAB5, NONE),
                          ("dj", "🎧", 0x9146FF, NONE), ("bestie", "💖", 0xF472B6, NONE),
                          ("mod", "⚔️", 0x3B82F6, MOD_PERMS), ("admin", "🛡️", RED, ADMIN),
                          ("owner", "👑", 0xFACC15, ADMIN)]},
    "streamer": {"emoji": "🎥", "topics": STREAM_TOPICS,
                 "default": ["livealerts", "videoalerts", "gamenights", "clipmakers", "artclub", "giveaways"],
                 "roles": [("player", "👀", 0x5865F2, NONE), ("bots", "🤖", 0x99AAB5, NONE),
                           ("sub", "💜", 0x9146FF, NONE), ("vip", "💎", 0xF472B6, NONE),
                           ("mod", "⚔️", 0x3B82F6, MOD_PERMS), ("admin", "🛡️", RED, ADMIN),
                           ("owner", "🎥", 0xFACC15, ADMIN)]},
    "music": {"emoji": "🎵", "topics": GENRES,
              "default": ["rock", "hiphop", "electronic", "pop", "metal", "producing"],
              "roles": [("player", "🎧", 0x5865F2, NONE), ("bots", "🤖", 0x99AAB5, NONE),
                        ("dj", "💿", 0x9146FF, NONE), ("producer", "🎹", 0x06B6D4, NONE),
                        ("artist", "🎤", 0xEC4899, NONE), ("mod", "⚔️", 0x3B82F6, MOD_PERMS),
                        ("admin", "🛡️", RED, ADMIN), ("owner", "👑", 0xFACC15, ADMIN)]},
    "anime": {"emoji": "🌸", "topics": FANDOMS,
              "default": ["animeclub", "manga", "ongoing", "fanart", "cosplay", "gacha"],
              "roles": [("player", "🍙", 0x5865F2, NONE), ("bots", "🤖", 0x99AAB5, NONE),
                        ("artist", "🎨", 0xA855F7, NONE), ("senpai", "🌸", 0xF9A8D4, NONE),
                        ("mod", "⚔️", 0x3B82F6, MOD_PERMS), ("admin", "🛡️", RED, ADMIN),
                        ("owner", "👑", 0xFACC15, ADMIN)]},
    "crypto": {"emoji": "📈", "topics": MARKETS,
               "default": ["bitcoin", "altcoins", "trading", "stocks", "startups", "signals"],
               "roles": [("player", "💼", 0x5865F2, NONE), ("bots", "🤖", 0x99AAB5, NONE),
                         ("analyst", "🔍", 0x06B6D4, NONE), ("trader", "📈", 0x22C55E, NONE),
                         ("whale", "🐋", 0x3B82F6, NONE), ("mod", "⚔️", 0x6366F1, MOD_PERMS),
                         ("admin", "🛡️", RED, ADMIN), ("owner", "👑", 0xFACC15, ADMIN)]},
}


def tpl_of(name) -> str:
    return name if name in TEMPLATES else "gaming"


def topics_of(tpl: str) -> dict:
    return TEMPLATES[tpl_of(tpl)]["topics"]


def default_topics(tpl: str) -> list[str]:
    return TEMPLATES[tpl_of(tpl)]["default"][:]


def roles_of(tpl: str) -> list:
    return TEMPLATES[tpl_of(tpl)]["roles"]


def tt(lang: str, tpl: str, key: str, /, **kw):
    """Text for a server type: «company:welcome_desc» if the type has its own wording, else «welcome_desc»."""
    if tpl and tpl != "gaming":
        for code in (lang, "en"):
            s = LANGS.get(code, {}).get(f"{tpl}:{key}")
            if s is not None:
                return s.format(**kw) if kw and isinstance(s, str) else s
    return t(lang, key, **kw)


def gtpl(guild_id) -> str:
    return tpl_of(gdata(guild_id).get("template"))


# ── your own topics, names and channels (set before the build, kept per server in «custom») ──
# custom = {"topics": {"my1": [emoji, name]}, "names": {"cs2": [emoji, name]},
#           "channels": [[kind, emoji, name, category]], "roles": [[emoji, name, colour]]}
MAX_CUSTOM_TOPICS = 8  # 17 games + 8 = 25: the most a Discord menu / button panel can hold
MAX_CUSTOM_CHANNELS = 20
MAX_CUSTOM_ROLES = 10


def clean_custom(c) -> dict:
    """Checks a «custom» dict (it comes from a file the user can edit) and drops anything broken."""
    out = {"topics": {}, "names": {}, "channels": [], "roles": []}
    if not isinstance(c, dict):
        return out

    def pair(v, default):
        if isinstance(v, str):
            v = [default, v]
        if not (isinstance(v, (list, tuple)) and len(v) == 2):
            return None
        emoji, name = (str(x or "").strip() for x in v)
        name = re.sub(r"\s+", " ", name)[:40]
        return [emoji[:8] or default, name] if name else None

    for k, v in list((c.get("topics") or {}).items())[:MAX_CUSTOM_TOPICS]:
        if re.fullmatch(r"my[0-9]{1,3}", str(k)) and (v := pair(v, "⭐")):
            out["topics"][k] = v
    for k, v in (c.get("names") or {}).items():
        if k in TOPICS and (v := pair(v, TOPICS[k][0])):
            out["names"][k] = v
    for ch in (c.get("channels") or [])[:MAX_CUSTOM_CHANNELS]:
        if isinstance(ch, (list, tuple)) and len(ch) in (3, 4) and ch[0] in ("text", "voice"):
            if v := pair(ch[1:3], "💬" if ch[0] == "text" else "🔊"):
                cat = ch[3] if len(ch) == 4 and isinstance(ch[3], str) and re.fullmatch(r"[a-z]{1,20}", ch[3]) else ""
                out["channels"].append([ch[0], *v, cat])
    for r in (c.get("roles") or [])[:MAX_CUSTOM_ROLES]:
        if isinstance(r, (list, tuple)) and len(r) == 3 and (v := pair(r[:2], "⭐")):
            color = r[2] if isinstance(r[2], int) and 0 <= r[2] <= 0xFFFFFF else ACCENT
            out["roles"].append([*v, color])
    return out


CAT_EMOJI = {"info": "📌", "support": "🎫", "staff": "🛡️"}


def custom_cats(tpl: str) -> list[tuple[str, str]]:
    """Categories your own channels can go to: [(key, emoji)] in the order they appear on the server."""
    layout = [(k, e) for k, e, _items in LAYOUTS[tpl_of(tpl)]]
    return [("info", "📌"), *layout, ("support", "🎫"), ("staff", "🛡️")]


def custom_home(tpl: str, kind: str, cat: str = "") -> str:
    """Category of your own channel; without a choice: text → the chat category, voice → the voice one."""
    keys = [k for k, _e in custom_cats(tpl)]
    if cat in keys:
        return cat
    layout = [k for k, _e, _i in LAYOUTS[tpl_of(tpl)]]
    if kind == "voice":
        return "voice" if "voice" in layout else layout[0]
    return next((k for k in layout if k in ("chat", "hub")), layout[0])


def custom_by_cat(tpl: str, custom: dict) -> dict[str, list]:
    out: dict[str, list] = {}
    for kind, emoji, name, *cat in custom.get("channels", []):
        out.setdefault(custom_home(tpl, kind, cat[0] if cat else ""), []).append((kind, emoji, name))
    return out


def gcustom(guild_id) -> dict:
    return gdata(guild_id).get("custom") or {}


CUSTOM_COLORS = [0x8B5CF6, 0xD946EF, 0x06B6D4, 0xF59E0B, 0x22C55E, 0xEF4444, 0x3B82F6, 0xF472B6]


def topic_meta(key: str, custom: dict | None = None) -> tuple[str, str | None, int]:
    """(emoji, name or None = translated, role colour) — your own name / topic wins over the built-in one."""
    custom = custom or {}
    if key in custom.get("topics", {}):
        emoji, name = custom["topics"][key]
        return emoji, name, CUSTOM_COLORS[int(re.sub(r"\D", "", key) or 0) % len(CUSTOM_COLORS)]
    emoji, name, color = TOPICS.get(key, ("🎮", key, ACCENT))
    if key in custom.get("names", {}):
        emoji, name = custom["names"][key]
    return emoji, name, color


def all_topics(tpl: str, custom: dict | None = None) -> list[str]:
    """Topics of a server type + your own ones."""
    return list(topics_of(tpl)) + list((custom or {}).get("topics", {}))


def game_name(key: str, lang: str, custom: dict | None = None) -> str:
    return topic_meta(key, custom)[1] or t(lang, "topic_" + key)


def game_label(key: str, lang: str, custom: dict | None = None) -> str:
    return f"{topic_meta(key, custom)[0]} {game_name(key, lang, custom)}"


def staff_role_name(key: str, emoji: str, lang: str, tpl: str = "gaming") -> str:
    return f"{emoji} {tt(lang, tpl, 'role_' + key)}"


# What build_server() creates between «INFORMATION» and «SUPPORT»: [(category, emoji, [items])].
# item: (kind, key, emoji, options) — kind «text» / «voice» / «topics» (the private rooms of the picked topics).
# options: save — remember the channel under this name · bot — needs the bot (skipped in Builder mode)
#          n — numbered copies · limit — voice user limit · slow — slowmode seconds · topic — channel topic key
#          stream — only the «streamer» role may stream · voice — topics also get a voice room
LAYOUTS: dict[str, list] = {
    "gaming": [
        ("chat", "💬", [("text", "general", "💬", {"save": "general"}), ("text", "memes", "😂", {}),
                       ("text", "media", "📸", {}), ("text", "ideas", "💡", {}), ("text", "bots", "🤖", {})]),
        ("hub", "🎮", [("text", "lfg", "🔍", {"save": "lfg", "slow": 30, "topic": "topic_lfg"}),
                      ("text", "tournaments", "🏆", {}), ("text", "clips", "🎬", {}),
                      ("text", "screenshots", "🖼️", {})]),
        ("voice", "🔊", [("voice", "create", "➕", {"save": "create_room", "bot": True}),
                        ("voice", "general", "🎧", {}), ("voice", "gaming", "🎮", {"n": 3, "limit": 5}),
                        ("voice", "music", "🎵", {}), ("voice", "stream", "🎥", {"stream": True}),
                        ("voice", "afk", "💤", {"save": "afk"})]),
        ("games", "🕹️", [("topics", "", "", {"voice": True})]),
    ],
    "company": [
        ("hub", "💼", [("text", "general", "💬", {"save": "general"}), ("text", "tasks", "✅", {}),
                      ("text", "projects", "📁", {}), ("text", "files", "📎", {}), ("text", "ideas", "💡", {}),
                      ("text", "offtopic", "☕", {}), ("text", "bots", "🤖", {})]),
        ("voice", "🔊", [("voice", "create", "➕", {"save": "create_room", "bot": True}),
                        ("voice", "standup", "🗓️", {}), ("voice", "meetroom", "📞", {"n": 3, "limit": 10}),
                        ("voice", "general", "☕", {}), ("voice", "afk", "💤", {"save": "afk"})]),
        ("games", "🏢", [("topics", "", "", {"voice": True})]),
    ],
    "study": [
        ("hub", "📚", [("text", "general", "💬", {"save": "general"}), ("text", "schedule", "📅", {}),
                      ("text", "homework", "📝", {}), ("text", "materials", "📂", {}),
                      ("text", "questions", "❓", {}), ("text", "memes", "😂", {}), ("text", "bots", "🤖", {})]),
        ("voice", "🔊", [("voice", "create", "➕", {"save": "create_room", "bot": True}),
                        ("voice", "study", "📖", {"n": 3, "limit": 6}), ("voice", "general", "🎧", {}),
                        ("voice", "music", "🎵", {}), ("voice", "afk", "💤", {"save": "afk"})]),
        ("games", "🎓", [("topics", "", "", {"voice": True})]),
    ],
    "friends": [
        ("chat", "💬", [("text", "general", "💬", {"save": "general"}), ("text", "memes", "😂", {}),
                       ("text", "media", "📸", {}), ("text", "music", "🎵", {}), ("text", "plans", "📅", {}),
                       ("text", "bots", "🤖", {})]),
        ("voice", "🔊", [("voice", "create", "➕", {"save": "create_room", "bot": True}),
                        ("voice", "general", "🎧", {}), ("voice", "hangout", "🛋️", {"n": 2}),
                        ("voice", "music", "🎵", {}), ("voice", "stream", "🎥", {}),
                        ("voice", "afk", "💤", {"save": "afk"})]),
        ("games", "✨", [("topics", "", "", {})]),
    ],
    "streamer": [
        ("chat", "💬", [("text", "general", "💬", {"save": "general"}), ("text", "memes", "😂", {}),
                       ("text", "media", "📸", {}), ("text", "ideas", "💡", {}), ("text", "bots", "🤖", {})]),
        ("hub", "🔴", [("text", "live", "🔴", {}), ("text", "schedule", "📅", {}), ("text", "clips", "🎬", {}),
                      ("text", "highlights", "⭐", {}), ("text", "giveaways", "🎁", {})]),
        ("voice", "🔊", [("voice", "create", "➕", {"save": "create_room", "bot": True}),
                        ("voice", "general", "🎧", {}), ("voice", "watchparty", "🍿", {}),
                        ("voice", "gaming", "🎮", {"n": 2, "limit": 5}), ("voice", "stream", "🎥", {}),
                        ("voice", "afk", "💤", {"save": "afk"})]),
        ("games", "💜", [("topics", "", "", {})]),
    ],
    "music": [
        ("chat", "💬", [("text", "general", "💬", {"save": "general"}), ("text", "nowplaying", "🎧", {}),
                       ("text", "recs", "💿", {}), ("text", "memes", "😂", {}), ("text", "bots", "🤖", {})]),
        ("hub", "🎵", [("text", "mytracks", "🎼", {}), ("text", "feedback", "📝", {}),
                      ("text", "collabs", "🤝", {}), ("text", "concerts", "🎟️", {})]),
        ("voice", "🔊", [("voice", "create", "➕", {"save": "create_room", "bot": True}),
                        ("voice", "listening", "🎧", {}), ("voice", "jam", "🎸", {"n": 2, "limit": 6}),
                        ("voice", "studio", "🎙️", {}), ("voice", "general", "☕", {}),
                        ("voice", "afk", "💤", {"save": "afk"})]),
        ("games", "🎶", [("topics", "", "", {})]),
    ],
    "anime": [
        ("chat", "💬", [("text", "general", "💬", {"save": "general"}), ("text", "memes", "😂", {}),
                       ("text", "art", "🎨", {}), ("text", "media", "📸", {}), ("text", "ideas", "💡", {}),
                       ("text", "bots", "🤖", {})]),
        ("hub", "🌸", [("text", "animenews", "📰", {}), ("text", "watchlist", "📺", {}),
                      ("text", "spoilers", "⚠️", {}), ("text", "screenshots", "🖼️", {})]),
        ("voice", "🔊", [("voice", "create", "➕", {"save": "create_room", "bot": True}),
                        ("voice", "general", "🎧", {}), ("voice", "watchparty", "🍿", {"n": 2}),
                        ("voice", "music", "🎵", {}), ("voice", "afk", "💤", {"save": "afk"})]),
        ("games", "🍥", [("topics", "", "", {})]),
    ],
    "crypto": [
        ("hub", "💼", [("text", "general", "💬", {"save": "general"}), ("text", "marketnews", "📰", {}),
                      ("text", "charts", "📈", {}), ("text", "analysis", "🔍", {}),
                      ("text", "offtopic", "☕", {}), ("text", "bots", "🤖", {})]),
        ("voice", "🔊", [("voice", "create", "➕", {"save": "create_room", "bot": True}),
                        ("voice", "general", "☕", {}), ("voice", "tradingroom", "📈", {"n": 2, "limit": 10}),
                        ("voice", "meetroom", "📞", {}), ("voice", "afk", "💤", {"save": "afk"})]),
        ("games", "🪙", [("topics", "", "", {})]),
    ],
}


# How channel and category names look: {e} = emoji, {n} = name. «text» · «voice» · «cat» (category).
CHANNEL_STYLES: dict[str, dict[str, str]] = {
    "classic": {"text": "{e}・{n}", "voice": "{e} {n}", "cat": "{e} {n}"},
    "bar": {"text": "{e}┃{n}", "voice": "{e}┃{n}", "cat": "━━ {e} {n} ━━"},
    "brackets": {"text": "「{e}」{n}", "voice": "「{e}」{n}", "cat": "【 {e} {n} 】"},
    "dots": {"text": "・{e}・{n}", "voice": "・{e}・{n}", "cat": "・・ {e} {n} ・・"},
    "arrow": {"text": "╰・{e}・{n}", "voice": "╰ {e} {n}", "cat": "╭─ {e} {n}"},
    "minimal": {"text": "{n}", "voice": "{n}", "cat": "{n}"},
}


def style_of(name) -> str:
    return name if name in CHANNEL_STYLES else "classic"


def styled(style: str, kind: str, emoji: str, name: str) -> str:
    """A channel («text» / «voice») or category («cat») name in the chosen style."""
    fmt = CHANNEL_STYLES[style_of(style)][kind]
    return (fmt.format(e=emoji, n=name) if emoji else fmt.format(e="", n=name).replace("「」", "")).strip()


def gstyle(guild_id) -> str:
    return style_of(gdata(guild_id).get("style"))


def channel_name(kind: str, key: str, emoji: str, L, n: int | None = None, style: str = "classic") -> str:
    if kind == "text":
        return styled(style, "text", emoji, L("ch_" + key))
    return styled(style, "voice", emoji, L("vc_" + key)) + (f" #{n}" if n else "")


def topic_channel(key: str, lang: str, custom: dict | None = None, style: str = "classic") -> str:
    return styled(style, "text", topic_meta(key, custom)[0], game_name(key, lang, custom).lower().replace(" ", "-"))


def custom_channel_name(kind: str, emoji: str, name: str, style: str = "classic") -> str:
    if kind == "text":
        return styled(style, "text", emoji, name.lower().replace(" ", "-"))
    return styled(style, "voice", emoji, name)


def footer(e: discord.Embed, guild: discord.Guild, credit: bool = False) -> discord.Embed:
    text = f"{guild.name} · {CREDIT}" if credit else guild.name
    e.set_footer(text=text, icon_url=guild.icon.url if guild.icon else None)
    return e


def get_role(guild: discord.Guild, key: str) -> discord.Role | None:
    return guild.get_role(gdata(guild.id).get("roles", {}).get(key, 0))


def get_channel(guild: discord.Guild, key: str):
    return guild.get_channel(gdata(guild.id).get("channels", {}).get(key, 0))


# ─────────────────────────── EMBEDS ───────────────────────────
def welcome_embed(guild, lang, name, builder: bool = False, tpl: str = "gaming") -> discord.Embed:
    roles = " · ".join(staff_role_name(k, e, lang, tpl) for k, e, *_ in reversed(roles_of(tpl)) if k != "bots")
    e = discord.Embed(title=t(lang, "welcome_title", server=name), color=ACCENT,
                      description=tt(lang, tpl, "b_welcome_desc" if builder else "welcome_desc", roles=roles))
    return footer(e, guild)


def rules_embed(guild, lang, tpl: str = "gaming") -> discord.Embed:
    e = discord.Embed(title=t(lang, "rules_title"), description=tt(lang, tpl, "rules_desc"), color=RED)
    for name, value in tt(lang, tpl, "rules"):
        e.add_field(name=name, value=value, inline=False)
    e.add_field(name=t(lang, "punish_name"), value=t(lang, "punish_text"), inline=False)
    return footer(e, guild)


def roles_embed(guild, lang, games, tpl: str = "gaming") -> discord.Embed:
    lines = "\n".join(f"> {game_label(k, lang, gcustom(guild.id))}" for k in games)
    e = discord.Embed(title=tt(lang, tpl, "roles_title"),
                      description=tt(lang, tpl, "roles_desc") + "\n\n" + lines, color=ACCENT)
    return footer(e, guild)


# ─────────────────────────── PERSISTENT BUTTONS ───────────────────────────
class GameRoleButton(ui.DynamicItem[ui.Button], template=r"gz:role:(?P<key>[a-z0-9]+)"):
    def __init__(self, key: str, lang: str = "en", custom: dict | None = None):
        label = game_name(key, lang, custom)[:80]
        emoji = topic_meta(key, custom)[0] if key in TOPICS or key in (custom or {}).get("topics", {}) else None
        super().__init__(ui.Button(label=label, emoji=emoji, style=discord.ButtonStyle.secondary,
                                   custom_id=f"gz:role:{key}"))
        self.key = key

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["key"])

    async def callback(self, i: discord.Interaction):
        lang = glang(i.guild_id)
        role = get_role(i.guild, "game:" + self.key)
        if role is None:
            return await i.response.send_message(t(lang, "role_missing"), ephemeral=True)
        if role in i.user.roles:
            await i.user.remove_roles(role, reason="DS GameZone: pick roles")
            await i.response.send_message(t(lang, "role_removed", role=role.name), ephemeral=True)
        else:
            await i.user.add_roles(role, reason="DS GameZone: pick roles")
            await i.response.send_message(tt(lang, gtpl(i.guild_id), "role_added", role=role.name), ephemeral=True)


class AcceptView(ui.View):
    def __init__(self, lang: str = "en"):
        super().__init__(timeout=None)
        self.accept.label = t(lang, "accept_btn")

    @ui.button(emoji="✅", style=discord.ButtonStyle.success, custom_id="gz:accept")
    async def accept(self, i: discord.Interaction, _b: ui.Button):
        lang = glang(i.guild_id)
        role = get_role(i.guild, "player")
        if role and role not in i.user.roles:
            await i.user.add_roles(role, reason="DS GameZone: accepted rules")
        await i.response.send_message(t(lang, "accepted", role=role.name if role else "🎮"), ephemeral=True)


class TicketOpenView(ui.View):
    def __init__(self, lang: str = "en"):
        super().__init__(timeout=None)
        self.open.label = t(lang, "ticket_btn")

    @ui.button(emoji="🎫", style=discord.ButtonStyle.primary, custom_id="gz:ticket_open")
    async def open(self, i: discord.Interaction, _b: ui.Button):
        lang, d, guild = glang(i.guild_id), gdata(i.guild_id), i.guild
        tickets = d.setdefault("tickets", {})
        existing = guild.get_channel(tickets.get(str(i.user.id), 0))
        if existing:
            return await i.response.send_message(t(lang, "ticket_exists", channel=existing.mention), ephemeral=True)
        await i.response.defer(ephemeral=True, thinking=True)
        mod = get_role(guild, "mod")
        ow = {
            guild.default_role: PO(view_channel=False),
            i.user: PO(view_channel=True, send_messages=True, attach_files=True, read_message_history=True),
            guild.me: PO(view_channel=True, send_messages=True, manage_channels=True),
        }
        if mod:
            ow[mod] = PO(view_channel=True, send_messages=True, read_message_history=True)
        ch = await guild.create_text_channel(styled(gstyle(guild.id), "text", "🎫", i.user.name)[:90], overwrites=ow,
                                             category=get_channel(guild, "support_cat"))
        tickets[str(i.user.id)] = ch.id
        save_data()
        e = discord.Embed(title=t(lang, "ticket_title"),
                          description=t(lang, "ticket_welcome", user=i.user.mention), color=ACCENT)
        ping = i.user.mention + (f" {mod.mention}" if mod else "")
        await ch.send(content=ping, embed=footer(e, guild), view=TicketCloseView(lang))
        await i.followup.send(t(lang, "ticket_opened", channel=ch.mention), ephemeral=True)


class TicketCloseView(ui.View):
    def __init__(self, lang: str = "en"):
        super().__init__(timeout=None)
        self.close.label = t(lang, "ticket_close_btn")

    @ui.button(emoji="🔒", style=discord.ButtonStyle.danger, custom_id="gz:ticket_close")
    async def close(self, i: discord.Interaction, _b: ui.Button):
        await i.response.send_message(t(glang(i.guild_id), "ticket_closing"))
        tickets = gdata(i.guild_id).get("tickets", {})
        for uid, cid in list(tickets.items()):
            if cid == i.channel_id:
                del tickets[uid]
        save_data()
        await asyncio.sleep(5)
        try:
            await i.channel.delete(reason="DS GameZone: ticket closed")
        except discord.HTTPException:
            pass


# ─────────────────────────── SERVER BUILDER ───────────────────────────
BUILDING: set[int] = set()
ON_BUILT = None  # optional callback(server_name, builder) — the window (gui.py) uses it
ON_STEP = None  # optional callback(step, info) — the window's build animation follows the build with it


def live(event: str, data=None):
    """Tells the window what just happened on the server (a channel / role made or deleted…), so it can
    show the real server growing. Never lets a window problem break the build."""
    if ON_STEP:
        try:
            ON_STEP(event, data)
        except Exception:  # noqa: BLE001
            pass


def live_channel(ch) -> tuple:
    """(id, kind, name, category id, position) — kind: «cat» · «#» · «🔊» · «💬» (forum)."""
    kind = ("cat" if isinstance(ch, discord.CategoryChannel) else
            "🔊" if isinstance(ch, (discord.VoiceChannel, discord.StageChannel)) else
            "💬" if isinstance(ch, discord.ForumChannel) else "#")
    parent = getattr(ch, "category_id", None)
    pos = getattr(ch, "position", 0)
    return (ch.id, kind, ch.name, parent if isinstance(parent, int) else None, pos if isinstance(pos, int) else 0)


async def setup_builtin(guild: discord.Guild, L, staff: dict, game_roles: dict, games: list[str], public: list,
                        named: dict, support_cat, created: list, channels: dict):
    """Builder mode: Discord's own features instead of the bot's buttons — they keep working without any bot.
    • Community            → needed for everything below
    • Onboarding           → new members accept the rules («player» role) and pick their topics (topic roles)
    • Welcome Screen       → «where to start» card for newcomers
    • Forum «support»      → instead of ticket buttons
    Returns the support channel."""
    everyone = guild.default_role
    lang = getattr(L, "lang", "en")
    custom = gcustom(guild.id)

    # 1) Community
    try:
        await guild.edit(community=True, rules_channel=named["rules"], public_updates_channel=named["admin"],
                         explicit_content_filter=discord.ContentFilter.all_members,
                         verification_level=max(guild.verification_level, discord.VerificationLevel.low),
                         reason="DS GameZone builder")
    except discord.HTTPException as err:
        print(con("con_builder_fail", what="Community", error=err))

    # 2) Support forum (fallback: a normal channel where everyone can write)
    guide = discord.Embed(title=L("ticket_title"), description=L("b_ticket_desc"), color=ACCENT)
    ow = {**support_cat.overwrites,
          everyone: PO(send_messages=True, send_messages_in_threads=True, create_public_threads=True)}
    try:
        support = await guild.create_forum(styled(gstyle(guild.id), "text", "🎫", L("ch_tickets")),
                                           category=support_cat, overwrites=ow,
                                           topic=L("b_ticket_topic"))
        post = await support.create_thread(name=L("b_ticket_post")[:100], embed=guide)
        try:
            await post.thread.edit(pinned=True)
        except discord.HTTPException:
            pass
    except discord.HTTPException as err:
        print(con("con_builder_fail", what="Forum", error=err))
        support = await support_cat.create_text_channel(styled(gstyle(guild.id), "text", "🎫", L("ch_tickets")),
                                                        overwrites=ow,
                                                        topic=L("b_ticket_topic"))
        await support.send(embed=guide)
    created.append(support.id)
    channels["tickets"] = support.id
    live("channel", (support.id, "💬" if isinstance(support, discord.ForumChannel) else "#", support.name,
                     support_cat.id, 10_000 + len(created)))

    # 3) Onboarding: rules (required) + topics (optional, several)
    def prompts(with_emoji: bool):
        em = (lambda e: {"emoji": e}) if with_emoji else (lambda e: {})
        rules = discord.OnboardingPrompt(
            type=discord.OnboardingPromptType.multiple_choice, title=L("ob_rules_title")[:100],
            single_select=True, required=True, in_onboarding=True,
            options=[discord.OnboardingPromptOption(title=L("ob_rules_option")[:50], roles=[staff["player"]],
                                                    description=L("ob_rules_desc")[:100], **em("✅"))])
        pick = discord.OnboardingPrompt(
            type=discord.OnboardingPromptType.multiple_choice, title=L("ob_games_title")[:100],
            single_select=False, required=False, in_onboarding=True,
            options=[discord.OnboardingPromptOption(title=game_name(k, lang, custom)[:50],
                                                    roles=[game_roles[k]], **em(topic_meta(k, custom)[0]))
                     for k in games])
        return [rules, pick]

    error = None
    for with_emoji in (True, False):  # some emoji may be refused → try again without them
        try:
            await guild.edit_onboarding(prompts=prompts(with_emoji), default_channels=public, enabled=True,
                                        mode=discord.OnboardingMode.default, reason="DS GameZone builder")
            error = None
            break
        except discord.HTTPException as err:
            error = err
    if error:
        print(con("con_builder_fail", what="Onboarding", error=error))

    # 4) Welcome screen (only the channels this server type has)
    named["support"] = support
    cards = [(named.get(c), k, e) for c, k, e in (("rules", "ws_rules", "📜"), ("roles", "ws_roles", "🎭"),
                                                  ("general", "ws_general", "💬"), ("lfg", "ws_lfg", "🔍"),
                                                  ("support", "ws_support", "🎫"))]
    try:
        await guild.edit_welcome_screen(
            enabled=True, description=L("b_ws_desc")[:140], reason="DS GameZone builder",
            welcome_channels=[discord.WelcomeChannel(channel=c, description=L(k)[:42], emoji=e)
                              for c, k, e in cards if c])
    except discord.HTTPException as err:
        print(con("con_builder_fail", what="Welcome Screen", error=err))
    return support


async def build_server(*args, **kw) -> discord.TextChannel:
    """Builds the server (see _build_server); tells the window when it fails, so its animation stops."""
    try:
        return await _build_server(*args, **kw)
    except BaseException:
        if ON_STEP:
            ON_STEP("fail", None)
        raise


async def _build_server(guild: discord.Guild, lang: str, games: list[str], wipe_all: bool,
                       new_name: str | None, progress=None, builder: bool = False, tpl: str = "gaming",
                       icon: bytes | None = None, banner: bytes | None = None,
                       tagline: str | None = None, custom: dict | None = None,
                       style: str = "classic") -> discord.TextChannel:
    """tpl — server type (TEMPLATES): its roles, channels and texts. style — look of the names (CHANNEL_STYLES).
    icon / banner — your own pictures (PNG bytes); without them the bot draws them itself.
    builder=True → «Builder» mode: nothing on the server needs the bot afterwards. Buttons are replaced
    by Discord's own features (Community, Onboarding, Welcome Screen, a forum for support), so the bot
    can leave the server and everything keeps working."""
    tpl, style = tpl_of(tpl), style_of(style)
    custom = clean_custom(custom)  # your own topics, names and channels
    games = [k for k in games if k in all_topics(tpl, custom)] or default_topics(tpl)
    d = gdata(guild.id)
    me, everyone = guild.me, guild.default_role

    def L(key, **kw):
        return tt(lang, tpl, key, **kw)
    L.lang = lang
    server_name = (new_name or guild.name).strip()[:100]
    print(con("con_building", guild=server_name, lang=lang))
    if ON_STEP:
        existing = []
        for ch in guild.channels:
            try:
                existing.append(live_channel(ch))
            except Exception:  # noqa: BLE001
                pass
        live("start", dict(name=server_name, lang=lang, tpl=tpl, games=games, builder=builder, custom=custom,
                           style=style, icon=icon, existing=existing))

    async def step(key):
        print("   •", L(key))
        live(key, L(key))
        if progress:
            try:
                await progress(L(key))
            except discord.HTTPException:
                pass

    # 1 ── cleanup
    await step("step_cleanup")
    old = set(d.get("created", [])) | set(d.get("rooms", []))
    for ch in sorted(guild.channels, key=lambda c: isinstance(c, discord.CategoryChannel)):
        if wipe_all or ch.id in old:
            try:
                await ch.delete(reason="DS GameZone setup")
                live("delete", ch.id)
            except discord.HTTPException:
                pass
    created: list[int] = []
    channels: dict[str, int] = {}
    d.update(lang=lang, games=games, created=created, channels=channels, rooms=[], built_by=me.id, builder=builder,
             template=tpl, custom=custom, style=style)

    # 2 ── roles (existing ones are reused, so members keep them)
    await step("step_roles")
    roles_map: dict = d.setdefault("roles", {})
    role_set = roles_of(tpl)

    async def upsert_role(key, name, color, perms, hoist):
        role = guild.get_role(roles_map.get(key, 0)) or discord.utils.get(guild.roles, name=name)
        if role and (role.managed or role >= me.top_role):
            role = None
        if role:
            if (role.name, role.colour.value, role.hoist, role.permissions) != (name, color, hoist, perms):
                await role.edit(name=name, colour=discord.Colour(color), permissions=perms,
                                hoist=hoist, mentionable=True)
        else:
            role = await guild.create_role(name=name, colour=discord.Colour(color), permissions=perms,
                                           hoist=hoist, mentionable=True, reason="DS GameZone setup")
        roles_map[key] = role.id
        live("role", (name, color))
        return role

    # roles of topics that were unticked, or of another server type, are removed
    keep = {"game:" + k for k in games} | {k for k, *_ in role_set} | {f"own:{n}" for n in range(len(custom["roles"]))}
    for key in [k for k in roles_map if k not in keep]:
        r = guild.get_role(roles_map.pop(key))
        if r and r < me.top_role and not r.managed:
            try:
                await r.delete(reason="DS GameZone: no longer used")
            except discord.HTTPException:
                pass
    game_roles = {k: await upsert_role("game:" + k, game_label(k, lang, custom)[:100], topic_meta(k, custom)[2],
                                       discord.Permissions.none(), False) for k in games}
    staff = {k: await upsert_role(k, staff_role_name(k, e, lang, tpl), c, p, True) for k, e, c, p in role_set}
    taken = {r.name for r in (*staff.values(), *game_roles.values())}
    own_roles = [await upsert_role(f"own:{n}", f"{e} {name}"[:100], c, discord.Permissions.none(), True)
                 for n, (e, name, c) in enumerate(custom["roles"]) if f"{e} {name}"[:100] not in taken]

    await asyncio.sleep(1)  # let the role cache catch up
    order = [staff[k] for k, *_ in reversed(role_set)]
    order[-1:-1] = own_roles  # your own roles sit right above the members' role
    order += [game_roles[k] for k in games]
    top = me.top_role.position
    if top - len(order) >= 1:
        try:
            await guild._state.http.move_role_position(
                guild.id, [{"id": r.id, "position": top - 1 - n} for n, r in enumerate(order)],
                reason="DS GameZone setup")
        except discord.HTTPException:
            pass
    for member, role in ((me, staff["bots"]), (guild.owner, staff["owner"])):
        try:
            member = member or await guild.fetch_member(guild.owner_id)
            if role not in member.roles:
                await member.add_roles(role)
        except discord.HTTPException:
            pass

    # 3 ── channels
    await step("step_channels")
    mod = staff["mod"]
    readonly = {
        everyone: PO(send_messages=False, add_reactions=True, create_public_threads=False,
                     create_private_threads=False),
        mod: PO(send_messages=True),
        me: PO(view_channel=True, send_messages=True, embed_links=True, attach_files=True),
    }
    staff_only = {everyone: PO(view_channel=False), mod: PO(view_channel=True),
                  me: PO(view_channel=True, send_messages=True)}
    named: dict = {}  # «welcome», «rules», … → channel (text) · «vc_afk», … (voice)
    public: list = []  # text channels everyone sees (for onboarding)

    async def category(key, emoji, overwrites=None):
        c = await guild.create_category(styled(style, "cat", emoji, L("cat_" + key))[:100], overwrites=overwrites or {})
        created.append(c.id)
        live("channel", (c.id, "cat", c.name, None, 10_000 + len(created)))
        return c

    async def make(cat, kind, key, emoji, o=None, n=None, name=None, **kw):
        o = o or {}
        name = name or channel_name(kind, key, emoji, L, n, style)
        if kind == "text":
            if o.get("slow"):
                kw["slowmode_delay"] = o["slow"]
            if o.get("topic"):
                kw["topic"] = L(o["topic"])
            ch = await cat.create_text_channel(name, **kw)
        else:
            if o.get("limit"):
                kw["user_limit"] = o["limit"]
            if o.get("stream") and "streamer" in staff:
                kw["overwrites"] = {everyone: PO(stream=False), staff["streamer"]: PO(stream=True)}
            ch = await cat.create_voice_channel(name, **kw)
        created.append(ch.id)
        live("channel", (ch.id, "#" if kind == "text" else "🔊", ch.name, cat.id, 10_000 + len(created)))
        if o.get("save") and n in (None, 1):
            channels[o["save"]] = ch.id
        named.setdefault(key if kind == "text" else "vc_" + key, ch)
        return ch

    if not builder:  # live counters need the bot
        cat = await category("stats", "📊", {everyone: PO(connect=False), me: PO(connect=True, manage_channels=True)})
        await make(cat, "voice", "", "", {"save": "stat_members"},
                   name=f"👥 {L('stat_members')}: {guild.member_count}")
        await make(cat, "voice", "", "", {"save": "stat_boosts"},
                   name=f"🚀 {L('stat_boosts')}: {guild.premium_subscription_count}")

    cat = await category("info", "📌", readonly)
    info = [("welcome", "👋"), ("rules", "📜"), ("news", "📢"), ("roles", "🎭")]
    if not builder:  # the bot's commands only work while the bot stays
        info.append(("commands", "📖"))
    for key, emoji in info:
        public.append(await make(cat, "text", key, emoji, {"save": key}))
    own = custom_by_cat(tpl, custom)  # your own channels, by category

    async def make_own(cat, cat_key):
        for kind, emoji, name in own.get(cat_key, []):
            ch = await make(cat, kind, "own", "", name=custom_channel_name(kind, emoji, name, style)[:100])
            if kind == "text" and cat_key not in ("staff", "support"):
                public.append(ch)
    await make_own(cat, "info")

    for cat_key, cat_emoji, items in LAYOUTS[tpl]:
        cat = await category(cat_key, cat_emoji)
        for kind, key, emoji, o in items + [("own", cat_key, "", {})]:
            if kind == "own":  # your own channels at the end of the category
                await make_own(cat, cat_key)
                continue
            if o.get("bot") and builder:
                continue
            if kind == "topics":  # private rooms: only members with the topic's role see them
                for k in games:
                    ow = {everyone: PO(view_channel=False), game_roles[k]: PO(view_channel=True),
                          mod: PO(view_channel=True), me: PO(view_channel=True)}
                    await make(cat, "text", "topic:" + k, "", name=topic_channel(k, lang, custom, style)[:100],
                               overwrites=ow)
                    if o.get("voice"):
                        voice = styled(style, "voice", topic_meta(k, custom)[0], game_name(k, lang, custom))
                        await make(cat, "voice", "topic:" + k, "", name=voice[:100], overwrites=ow,
                                   user_limit=5)
                continue
            for n in (range(1, o["n"] + 1) if o.get("n") else [None]):
                ch = await make(cat, kind, key, emoji, o, n)
                if kind == "text":
                    public.append(ch)

    cat = await category("support", "🎫", readonly)
    channels["support_cat"] = cat.id
    support_cat = cat
    ch_tickets = None if builder else await make(cat, "text", "tickets", "🎫", {"save": "tickets"})
    await make_own(cat, "support")

    cat = await category("staff", "🛡️", staff_only)
    await make(cat, "text", "admin", "🔒")
    await make(cat, "text", "logs", "📋", {"save": "logs"})
    await make(cat, "voice", "meeting", "🔒")
    await make_own(cat, "staff")

    # 4 ── server settings, logo, banner, messages
    await step("step_messages")
    ch_welcome = named["welcome"]
    edit = dict(name=server_name, system_channel=ch_welcome,
                default_notifications=discord.NotificationLevel.only_mentions)
    if named.get("vc_afk"):
        edit.update(afk_channel=named["vc_afk"], afk_timeout=300)
    if guild.verification_level < discord.VerificationLevel.low:
        edit["verification_level"] = discord.VerificationLevel.low
    if icon:  # your own logo always replaces the current one
        edit["icon"] = icon
    elif art and guild.icon is None:
        edit["icon"] = art.make_icon(tpl, server_name)
    try:
        await guild.edit(**edit)
        live("guild", (server_name, edit.get("icon")))
    except discord.HTTPException as err:
        if icon:
            print(con("con_icon_fail", error=err))
        edit.pop("icon", None)
        try:
            await guild.edit(**edit)
        except discord.HTTPException:
            pass
    if not banner and art:
        banner = art.make_banner(server_name, tagline or L("tagline"), tpl)
    if banner and "BANNER" in guild.features:  # the banner above the channel list needs boost level 2
        try:
            await guild.edit(banner=banner)
        except discord.HTTPException:
            pass

    if builder:
        await step("step_builtin")
        ch_tickets = await setup_builtin(guild, L, staff, game_roles, games, public, named, support_cat,
                                         created, channels)

    e = welcome_embed(guild, lang, server_name, builder, tpl)
    files = []
    if banner:
        files.append(discord.File(io.BytesIO(banner), "banner.png"))
        e.set_image(url="attachment://banner.png")
    await ch_welcome.send(embed=e, files=files)
    ch_rules, ch_roles, ch_news = named["rules"], named["roles"], named["news"]
    if builder:  # no buttons: everything below works without the bot
        await ch_rules.send(embed=rules_embed(guild, lang, tpl))
        roles_e = roles_embed(guild, lang, games, tpl)
        roles_e.description = L("b_roles_desc") + "\n\n" + "\n".join(f"> {game_label(k, lang, custom)}" for k in games)
        await ch_roles.send(embed=roles_e)
        news = discord.Embed(title=L("news_title"), description=L("b_news_desc"), color=GREEN)
        await ch_news.send(embed=footer(news, guild, credit=True))
    else:
        await ch_rules.send(embed=rules_embed(guild, lang, tpl), view=AcceptView(lang))
        view = ui.View(timeout=None)
        for k in games:
            view.add_item(GameRoleButton(k, lang, custom))
        await ch_roles.send(embed=roles_embed(guild, lang, games, tpl), view=view)
        news = discord.Embed(title=L("news_title"), description=L("news_desc"), color=GREEN)
        await ch_news.send(embed=footer(news, guild, credit=True))
        tk = discord.Embed(title=L("ticket_title"), description=L("ticket_desc"), color=ACCENT)
        await ch_tickets.send(embed=footer(tk, guild), view=TicketOpenView(lang))
        await step("step_commands")
        await named["commands"].send(embed=commands_embed(lang, guild))
        await post_hints(guild, lang, named)

    save_data()
    print(con("con_done", guild=server_name))
    if ON_BUILT:
        ON_BUILT(server_name, builder)
    return ch_welcome


async def update_stats(guild: discord.Guild):
    lang = glang(guild.id)
    for key, label, value in (("stat_members", "👥 " + t(lang, "stat_members"), guild.member_count),
                              ("stat_boosts", "🚀 " + t(lang, "stat_boosts"), guild.premium_subscription_count)):
        ch = get_channel(guild, key)
        name = f"{label}: {value}"
        if ch and ch.name != name:
            try:
                await ch.edit(name=name)
            except discord.HTTPException:
                pass


# ─────────────────────────── /setup PANEL ───────────────────────────
class NameModal(ui.Modal):
    def __init__(self, panel: "SetupView"):
        super().__init__(title=t(panel.lang, "name_modal"))
        self.panel = panel
        self.name = ui.TextInput(label=t(panel.lang, "name_label"), default=panel.name, max_length=100)
        self.add_item(self.name)

    async def on_submit(self, i: discord.Interaction):
        self.panel.name = self.name.value.strip() or self.panel.name
        await i.response.edit_message(embed=self.panel.embed(), view=self.panel)


class SetupView(ui.View):
    def __init__(self, user_id: int, guild: discord.Guild, lang: str):
        super().__init__(timeout=900)
        d = gdata(guild.id)
        self.user_id, self.guild, self.lang = user_id, guild, lang
        self.tpl = tpl_of(d.get("template"))
        self.custom = d.get("custom") or {}
        self.games = [g for g in d.get("games", []) if g in all_topics(self.tpl, self.custom)] or default_topics(self.tpl)
        self.wipe = False
        self.builder = False
        self.name = guild.name
        self.style = style_of(d.get("style"))
        self.render()

    def L(self, key, **kw):
        return tt(self.lang, self.tpl, key, **kw)

    def embed(self) -> discord.Embed:
        e = discord.Embed(title=self.L("setup_title"), description=self.L("setup_desc"), color=ACCENT)
        e.add_field(name=self.L("setup_field_type"),
                    value=f"{TEMPLATES[self.tpl]['emoji']} {t(self.lang, 'tpl_' + self.tpl)}")
        e.add_field(name=self.L("setup_field_lang"), value=f"{LANGS[self.lang]['_flag']} {LANGS[self.lang]['_name']}")
        e.add_field(name=self.L("setup_field_name"), value=self.name)
        e.add_field(name=self.L("setup_field_mode"),
                    value=("⚠️ " + self.L("mode_wipe")) if self.wipe else ("✅ " + self.L("mode_keep")))
        e.add_field(name=self.L("setup_field_bot"),
                    value=("🏗️ " + self.L("bot_builder")) if self.builder else ("🤖 " + self.L("bot_stay")))
        e.add_field(name=self.L("setup_field_style"),
                    value=f"{self.L('style_' + self.style)} · `{styled(self.style, 'text', '💬', self.L('ch_general'))}`")
        e.add_field(name=self.L("setup_field_games") + f" ({len(self.games)})",
                    value=", ".join(game_label(k, self.lang, self.custom) for k in self.games)[:1024], inline=False)
        e.set_footer(text=CREDIT)
        return e

    def render(self):
        self.clear_items()
        topics = all_topics(self.tpl, self.custom)[:25]
        tpl_sel = ui.Select(row=0, options=[
            discord.SelectOption(label=t(self.lang, "tpl_" + k), value=k, emoji=v["emoji"],
                                 description=t(self.lang, f"tpl_{k}_desc")[:100], default=k == self.tpl)
            for k, v in TEMPLATES.items()])
        lang_sel = ui.Select(placeholder=self.L("setup_lang_ph"), row=1, options=[
            discord.SelectOption(label=LANGS[c]["_name"], value=c, emoji=LANGS[c]["_flag"], default=c == self.lang)
            for c in LANG_CODES])
        games_sel = ui.Select(placeholder=self.L("setup_games_ph"), row=2, min_values=1, max_values=len(topics),
                              options=[discord.SelectOption(label=game_name(k, self.lang, self.custom)[:100], value=k,
                                                            emoji=topic_meta(k, self.custom)[0] or None,
                                                            default=k in self.games)
                                       for k in topics])
        bot_sel = ui.Select(row=3, options=[
            discord.SelectOption(label=self.L("bot_stay"), description=self.L("bot_stay_desc"),
                                 value="stay", emoji="🤖", default=not self.builder),
            discord.SelectOption(label=self.L("bot_builder"), description=self.L("bot_builder_desc"),
                                 value="builder", emoji="🏗️", default=self.builder)])
        name_btn = ui.Button(label=self.L("setup_name_btn"), emoji="✏️", row=4)
        mode_btn = ui.Button(label=self.L("mode_wipe" if self.wipe else "mode_keep"), row=4,
                             emoji="⚠️" if self.wipe else "✅",
                             style=discord.ButtonStyle.danger if self.wipe else discord.ButtonStyle.secondary)
        style_btn = ui.Button(label=self.L("setup_style_btn"), emoji="🎨", row=4)
        start_btn = ui.Button(label=self.L("setup_start"), emoji="🚀", row=4,
                              style=discord.ButtonStyle.danger if self.wipe else discord.ButtonStyle.success)

        async def on_tpl(i):
            if tpl_sel.values[0] != self.tpl:
                self.tpl = tpl_sel.values[0]
                self.games = default_topics(self.tpl)
            await self.refresh(i)

        async def on_lang(i):
            self.lang = lang_sel.values[0]
            await self.refresh(i)

        async def on_games(i):
            self.games = [k for k in topics if k in games_sel.values]
            await self.refresh(i)

        async def on_mode(i):
            self.wipe = not self.wipe
            await self.refresh(i)

        async def on_bot(i):
            self.builder = bot_sel.values[0] == "builder"
            await self.refresh(i)

        async def on_name(i):
            await i.response.send_modal(NameModal(self))

        async def on_style(i):  # every press → the next look
            names = list(CHANNEL_STYLES)
            self.style = names[(names.index(self.style) + 1) % len(names)]
            await self.refresh(i)

        tpl_sel.callback, lang_sel.callback, games_sel.callback, bot_sel.callback = on_tpl, on_lang, on_games, on_bot
        name_btn.callback, mode_btn.callback, start_btn.callback = on_name, on_mode, self.on_start
        style_btn.callback = on_style
        for item in (tpl_sel, lang_sel, games_sel, bot_sel, name_btn, style_btn, mode_btn, start_btn):
            self.add_item(item)

    async def refresh(self, i: discord.Interaction):
        self.render()
        await i.response.edit_message(embed=self.embed(), view=self)

    async def interaction_check(self, i: discord.Interaction) -> bool:
        return i.user.id == self.user_id

    def status(self, text: str, color=GOLD) -> discord.Embed:
        return discord.Embed(title=self.L("setup_title"), description=text, color=color).set_footer(text=CREDIT)

    async def on_start(self, i: discord.Interaction):
        gid = self.guild.id
        if gid in BUILDING:
            return await i.response.send_message(self.L("setup_busy"), ephemeral=True)
        BUILDING.add(gid)
        self.stop()
        await i.response.edit_message(embed=self.status(self.L("setup_working")), view=None)

        async def progress(msg):
            await i.edit_original_response(embed=self.status(f"{self.L('setup_working')}\n\n⏳ {msg}"))

        try:
            welcome = await build_server(self.guild, self.lang, self.games, self.wipe, self.name, progress,
                                         builder=self.builder, tpl=self.tpl, custom=self.custom, style=self.style)
            result = self.status(self.L("setup_done_builder" if self.builder else "setup_done",
                                        channel=welcome.mention), GREEN)
        except discord.Forbidden:
            result = self.status(self.L("no_permission"), RED)
        except Exception as err:  # noqa: BLE001
            traceback.print_exc()
            result = self.status(self.L("setup_failed", error=str(err)[:500]), RED)
        finally:
            BUILDING.discard(gid)
        try:
            await i.edit_original_response(embed=result)
        except discord.HTTPException:
            pass  # the channel with this message may have been deleted (wipe mode)
        if self.builder and result.colour == discord.Colour(GREEN):
            await asyncio.sleep(3)
            await self.guild.leave()
            print(con("con_builder_done", guild=self.guild.name))


# ─────────────────────────── MODERATION & LEVELS ───────────────────────────
async def mod_log(guild: discord.Guild, text: str, color: int, member: discord.abc.User | None = None):
    """Writes a moderation / event line into the staff «logs» channel (if the server has one)."""
    ch = get_channel(guild, "logs")
    if not ch:
        return
    e = discord.Embed(description=text, color=color, timestamp=discord.utils.utcnow())
    if member:
        e.set_thumbnail(url=member.display_avatar.url)
    try:
        await ch.send(embed=e)
    except discord.HTTPException:
        pass


def can_act(i: discord.Interaction, target: discord.Member) -> bool:
    """A moderator can only act on members below them — and below the bot."""
    g = i.guild
    if target.id in (g.owner_id, i.user.id, g.me.id):
        return False
    if i.user.id != g.owner_id and target.top_role >= i.user.top_role:
        return False
    return target.top_role < g.me.top_role


XP_COOLDOWN = 60          # seconds between two messages that give XP
XP_RANGE = (15, 25)       # XP per message
_xp_last: dict[tuple[int, int], float] = {}
_xp_saved = 0.0


def level_of(xp: int) -> int:
    """Level 1 = 100 XP, level 2 = 400 XP, level 3 = 900 XP ... (level² × 100)."""
    return int((xp / 100) ** 0.5)


def xp_for(level: int) -> int:
    return level * level * 100


def add_xp(guild_id: int, user_id: int) -> int | None:
    """Gives XP for a message (once per minute). Returns the new level if the member leveled up."""
    global _xp_saved
    now = time.monotonic()
    key = (guild_id, user_id)
    if now - _xp_last.get(key, -XP_COOLDOWN) < XP_COOLDOWN:
        return None
    _xp_last[key] = now
    xp = gdata(guild_id).setdefault("xp", {})
    before = xp.get(str(user_id), 0)
    xp[str(user_id)] = before + random.randint(*XP_RANGE)
    up = level_of(xp[str(user_id)]) > level_of(before)
    if up or now - _xp_saved > 30:  # don't write the file on every message
        _xp_saved = now
        save_data()
    return level_of(xp[str(user_id)]) if up else None


def progress_bar(value: int, total: int, size: int = 12) -> str:
    filled = round(size * value / total) if total else size
    return "▰" * filled + "▱" * (size - filled)


# ─────────────────────────── COMMAND LIST ───────────────────────────
# command → locale key of its description. Used by /help, the «📖 commands» channel and the channel hints.
CMD_KEYS = {"lfg": "cmd_lfg", "poll": "cmd_poll", "rank": "cmd_rank", "top": "cmd_top", "userinfo": "cmd_userinfo",
            "avatar": "cmd_avatar", "serverinfo": "cmd_info", "remind": "cmd_remind", "afk": "cmd_afk",
            "8ball": "cmd_8ball", "roll": "cmd_roll", "coin": "cmd_coin", "help": "cmd_help",
            "clear": "cmd_clear", "slowmode": "cmd_slowmode", "lock": "cmd_lock", "unlock": "cmd_unlock",
            "timeout": "cmd_timeout", "warn": "cmd_warn", "warnings": "cmd_warnings", "kick": "cmd_kick",
            "ban": "cmd_ban", "unban": "cmd_unban", "role": "cmd_role", "nick": "cmd_nick",
            "setup": "cmd_setup", "announce": "cmd_announce", "embed": "cmd_embed", "giveaway": "cmd_giveaway"}
CMD_GROUPS = [
    ("cmds_everyone", ["lfg", "poll", "rank", "top", "remind", "afk", "userinfo", "avatar", "serverinfo",
                       "8ball", "roll", "coin", "help"]),
    ("cmds_mods", ["clear", "slowmode", "lock", "unlock", "timeout", "warn", "warnings", "kick", "ban", "unban",
                   "role", "nick"]),
    ("cmds_admins", ["setup", "announce", "embed", "giveaway"]),
]
# pinned «💡 commands for this channel» hints: channel (its key in build_server) → commands
CMD_HINTS = {
    "general": ["rank", "top", "poll", "remind", "afk"],
    "lfg": ["lfg", "poll"],
    "bots": ["rank", "top", "userinfo", "avatar", "serverinfo", "8ball", "roll", "coin", "help"],
    "admin": CMD_GROUPS[1][1] + CMD_GROUPS[2][1],
}


def cmd_line(lang: str, name: str) -> str:
    desc = re.sub(r"\s*[(（][^)）]*[)）]\s*$", "", t(lang, CMD_KEYS[name]))  # «… (mods)» → the group says it
    return f"`/{name}` — {desc}"


def commands_embed(lang: str, guild: discord.Guild | None = None) -> discord.Embed:
    """All commands in three groups — for /help and the «📖 commands» channel."""
    e = discord.Embed(title=t(lang, "cmds_title"), description=t(lang, "cmds_desc"), color=ACCENT)
    for key, names in CMD_GROUPS:
        e.add_field(name=t(lang, key), value="\n".join(cmd_line(lang, n) for n in names), inline=False)
    e.add_field(name="\u200b", value=t(lang, "help_desc").split("\n\n")[-1], inline=False)  # «➕ Create room»
    return footer(e, guild) if guild else e


async def post_hints(guild: discord.Guild, lang: str, named: dict):
    """Pins a short «💡 commands for this channel» message in the chat, LFG, bot and staff channels."""
    for key, names in CMD_HINTS.items():
        ch = named.get(key)
        if not isinstance(ch, discord.TextChannel):
            continue
        e = discord.Embed(title=t(lang, "hint_title"), description="\n".join(cmd_line(lang, n) for n in names),
                          color=ACCENT)
        try:
            msg = await ch.send(embed=e)
            await msg.pin(reason="DS GameZone: command hint")
            async for m in ch.history(limit=5):  # remove Discord's «… pinned a message» notice
                if m.type == discord.MessageType.pins_add and m.author.id == guild.me.id:
                    await m.delete()
                    break
        except discord.HTTPException:
            pass


def parse_color(text: str | None) -> int:
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", (text or "").strip())
    return int(m.group(1), 16) if m else ACCENT


# ─────────────────────────── SLASH COMMANDS ───────────────────────────
class Translator(app_commands.Translator):
    async def translate(self, string: app_commands.locale_str, locale: discord.Locale, context):
        key = string.extras.get("key")
        lang = lang_from_locale(locale)
        if not key or lang == "en":
            return None
        return LANGS.get(lang, {}).get(key)


class AnnounceModal(ui.Modal):
    def __init__(self, lang: str):
        super().__init__(title=t(lang, "ann_modal"))
        self.lang = lang
        self.header = ui.TextInput(label=t(lang, "ann_header"), max_length=200)
        self.body = ui.TextInput(label=t(lang, "ann_text"), style=discord.TextStyle.paragraph, max_length=3500)
        self.ping = ui.TextInput(label=t(lang, "ann_ping"), required=False, max_length=5,
                                 default=t(lang, "poll_no").lower())
        for item in (self.header, self.body, self.ping):
            self.add_item(item)

    async def on_submit(self, i: discord.Interaction):
        e = discord.Embed(title=f"📢 {self.header.value}", description=self.body.value, color=ACCENT,
                          timestamp=discord.utils.utcnow())
        e.set_author(name=i.user.display_name, icon_url=i.user.display_avatar.url)
        ping = self.ping.value.strip().lower() in t(self.lang, "yes_words").split()
        await i.channel.send(content="@everyone" if ping else None, embed=footer(e, i.guild),
                             allowed_mentions=discord.AllowedMentions(everyone=True))
        await i.response.send_message(t(self.lang, "ann_done"), ephemeral=True)


class EmbedModal(ui.Modal):
    def __init__(self, lang: str):
        super().__init__(title=t(lang, "emb_modal"))
        self.lang = lang
        self.header = ui.TextInput(label=t(lang, "emb_title"), max_length=250, required=False)
        self.body = ui.TextInput(label=t(lang, "emb_text"), style=discord.TextStyle.paragraph, max_length=3800)
        self.color = ui.TextInput(label=t(lang, "emb_color"), required=False, max_length=7, placeholder="#8b5cf6")
        self.image = ui.TextInput(label=t(lang, "emb_image"), required=False, max_length=500,
                                  placeholder="https://…")
        for item in (self.header, self.body, self.color, self.image):
            self.add_item(item)

    async def on_submit(self, i: discord.Interaction):
        e = discord.Embed(title=self.header.value or None, description=self.body.value,
                          color=parse_color(self.color.value))
        if self.image.value.strip().startswith(("http://", "https://")):
            e.set_image(url=self.image.value.strip())
        try:
            await i.channel.send(embed=footer(e, i.guild))
        except discord.HTTPException:
            return await i.response.send_message(t(self.lang, "no_permission"), ephemeral=True)
        await i.response.send_message(t(self.lang, "emb_done"), ephemeral=True)


def giveaway_embed(lang: str, g: dict, winners: list[int] | None = None) -> discord.Embed:
    if winners is None:
        return discord.Embed(title=t(lang, "gw_title", prize=g["prize"]), color=GOLD, description=t(
            lang, "gw_desc", end=f"<t:{g['end']}:R>", winners=g["winners"], host=f"<@{g['host']}>"))
    text = t(lang, "gw_won", winners=", ".join(f"<@{u}>" for u in winners)) if winners else t(lang, "gw_nobody")
    return discord.Embed(title=t(lang, "gw_ended_title", prize=g["prize"]), color=0x6B7280,
                         description=f"{text}\n👤 <@{g['host']}>")


async def end_giveaway(guild: discord.Guild, msg_id: str, g: dict):
    """Picks random winners among everyone who reacted with 🎉 and announces them."""
    lang = glang(guild.id)
    ch = guild.get_channel_or_thread(g["ch"])
    if not ch:
        return
    try:
        msg = await ch.fetch_message(int(msg_id))
    except discord.HTTPException:
        return
    users = []
    for r in msg.reactions:
        if str(r.emoji) == "🎉":
            users = [u.id async for u in r.users(limit=None) if not u.bot]
    winners = random.sample(users, min(g["winners"], len(users)))
    try:
        await msg.edit(embed=footer(giveaway_embed(lang, g, winners), guild))
        if winners:
            await ch.send(t(lang, "gw_congrats", winners=" ".join(f"<@{u}>" for u in winners), prize=g["prize"]),
                          reference=msg, allowed_mentions=discord.AllowedMentions(users=True))
    except discord.HTTPException:
        pass


def register_commands(tree: app_commands.CommandTree):
    @tree.command(name="setup", description=_("🛠️ Build a beautiful gaming server", key="cmd_setup"))
    @app_commands.guild_only()
    @app_commands.default_permissions(administrator=True)
    async def setup_cmd(i: discord.Interaction):
        lang = gdata(i.guild_id).get("lang") or lang_from_locale(i.locale)
        if not i.guild.me.guild_permissions.administrator:
            return await i.response.send_message(t(lang, "no_permission"), ephemeral=True)
        view = SetupView(i.user.id, i.guild, lang)
        await i.response.send_message(embed=view.embed(), view=view, ephemeral=True)

    @tree.command(name="lfg", description=_("🔍 Find teammates", key="cmd_lfg"))
    @app_commands.guild_only()
    @app_commands.describe(game=_("Which game", key="p_game"),
                           players=_("How many players you need", key="p_players"),
                           comment=_("Rank, mode, etc.", key="p_comment"))
    async def lfg(i: discord.Interaction, game: str, players: app_commands.Range[int, 1, 10] = 1,
                  comment: str | None = None):
        lang = glang(i.guild_id)
        custom = gcustom(i.guild_id)
        known = game in TOPICS or game in custom.get("topics", {})
        role = get_role(i.guild, "game:" + game) if known else None
        title = game_label(game, lang, custom) if known else game[:80]
        e = discord.Embed(title=t(lang, "lfg_title", game=title), color=role.colour if role else ACCENT,
                          timestamp=discord.utils.utcnow())
        e.set_author(name=i.user.display_name, icon_url=i.user.display_avatar.url)
        e.add_field(name=t(lang, "lfg_players"), value=f"**{players}**")
        voice = i.user.voice.channel if i.user.voice else None
        e.add_field(name=t(lang, "lfg_voice"), value=voice.mention if voice else "—")
        if comment:
            e.add_field(name=t(lang, "lfg_comment"), value=comment[:1000], inline=False)
        e.set_footer(text=t(lang, "lfg_footer"))
        await i.response.send_message(content=role.mention if role else None, embed=e,
                                      allowed_mentions=discord.AllowedMentions(roles=True))
        await (await i.original_response()).add_reaction("✅")

    @lfg.autocomplete("game")
    async def lfg_games(i: discord.Interaction, current: str):
        lang = glang(i.guild_id)
        custom = gcustom(i.guild_id)
        keys = gdata(i.guild_id).get("games") or all_topics(gtpl(i.guild_id), custom)
        return [app_commands.Choice(name=game_label(k, lang, custom)[:100], value=k) for k in keys
                if (k in TOPICS or k in custom.get("topics", {}))
                and current.lower() in game_name(k, lang, custom).lower()][:25]

    @tree.command(name="poll", description=_("📊 Create a poll", key="cmd_poll"))
    @app_commands.guild_only()
    @app_commands.describe(question=_("Your question", key="p_question"),
                           options=_("Options separated by ; (empty = yes/no)", key="p_options"))
    async def poll(i: discord.Interaction, question: str, options: str | None = None):
        lang = glang(i.guild_id)
        nums = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
        opts = [o.strip() for o in (options or "").split(";") if o.strip()][:10]
        if len(opts) >= 2:
            desc, reactions = "\n\n".join(f"{nums[n]}  {o}" for n, o in enumerate(opts)), nums[:len(opts)]
        else:
            desc, reactions = f"✅  {t(lang, 'poll_yes')}\n\n❌  {t(lang, 'poll_no')}", ["✅", "❌"]
        e = discord.Embed(title=f"📊 {question[:240]}", description=desc, color=GOLD,
                          timestamp=discord.utils.utcnow())
        e.set_author(name=i.user.display_name, icon_url=i.user.display_avatar.url)
        await i.response.send_message(embed=e)
        msg = await i.original_response()
        for r in reactions:
            await msg.add_reaction(r)

    @tree.command(name="announce", description=_("📢 Post a beautiful announcement (admins)", key="cmd_announce"))
    @app_commands.guild_only()
    @app_commands.default_permissions(administrator=True)
    async def announce(i: discord.Interaction):
        await i.response.send_modal(AnnounceModal(glang(i.guild_id)))

    @tree.command(name="serverinfo", description=_("ℹ️ Server information", key="cmd_info"))
    @app_commands.guild_only()
    async def serverinfo(i: discord.Interaction):
        g, lang = i.guild, glang(i.guild_id)
        e = discord.Embed(title=f"ℹ️ {g.name}", color=ACCENT)
        if g.icon:
            e.set_thumbnail(url=g.icon.url)
        for key, value in (("info_owner", f"<@{g.owner_id}>"), ("info_members", g.member_count),
                           ("info_boosts", g.premium_subscription_count), ("info_channels", len(g.channels)),
                           ("info_roles", len(g.roles)), ("info_created", discord.utils.format_dt(g.created_at, "D"))):
            e.add_field(name=t(lang, key), value=str(value))
        await i.response.send_message(embed=footer(e, g, credit=True))

    # ── 🛡️ Moderation ──
    def reason_text(lang, reason):
        return (reason or t(lang, "mod_no_reason"))[:400]

    async def done(i, lang, key, color, target, **kw):
        text = t(lang, key, **kw)
        await i.response.send_message(text)
        await mod_log(i.guild, t(lang, "log_by", text=text, mod=i.user.mention), color, target)

    @tree.command(name="clear", description=_("🧹 Delete recent messages (mods)", key="cmd_clear"))
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_messages=True)
    @app_commands.describe(amount=_("How many messages (1–100)", key="p_amount"))
    async def clear(i: discord.Interaction, amount: app_commands.Range[int, 1, 100]):
        lang = glang(i.guild_id)
        await i.response.defer(ephemeral=True, thinking=True)
        try:
            deleted = await i.channel.purge(limit=amount, reason=f"/clear by {i.user}")
        except discord.HTTPException:
            return await i.followup.send(t(lang, "no_permission"), ephemeral=True)
        text = t(lang, "mod_cleared", n=len(deleted), channel=i.channel.mention)
        await i.followup.send(text, ephemeral=True)
        await mod_log(i.guild, t(lang, "log_by", text=text, mod=i.user.mention), GOLD)

    @tree.command(name="timeout", description=_("🔇 Mute a member for a while (mods)", key="cmd_timeout"))
    @app_commands.guild_only()
    @app_commands.default_permissions(moderate_members=True)
    @app_commands.describe(member=_("Member", key="p_member"),
                           minutes=_("For how many minutes", key="p_minutes"),
                           reason=_("Reason", key="p_reason"))
    async def timeout_cmd(i: discord.Interaction, member: discord.Member,
                          minutes: app_commands.Range[int, 1, 40320] = 10, reason: str | None = None):
        lang = glang(i.guild_id)
        if not can_act(i, member):
            return await i.response.send_message(t(lang, "mod_cant", user=member.mention), ephemeral=True)
        r = reason_text(lang, reason)
        await member.timeout(datetime.timedelta(minutes=minutes), reason=f"{i.user}: {r}")
        await done(i, lang, "mod_timeout_done", GOLD, member, user=member.mention, minutes=minutes, reason=r)

    @tree.command(name="kick", description=_("👢 Kick a member (mods)", key="cmd_kick"))
    @app_commands.guild_only()
    @app_commands.default_permissions(kick_members=True)
    @app_commands.describe(member=_("Member", key="p_member"), reason=_("Reason", key="p_reason"))
    async def kick(i: discord.Interaction, member: discord.Member, reason: str | None = None):
        lang = glang(i.guild_id)
        if not can_act(i, member):
            return await i.response.send_message(t(lang, "mod_cant", user=member.mention), ephemeral=True)
        r = reason_text(lang, reason)
        await member.kick(reason=f"{i.user}: {r}")
        await done(i, lang, "mod_kick_done", RED, member, user=f"**{member}**", reason=r)

    @tree.command(name="ban", description=_("🔨 Ban a member (mods)", key="cmd_ban"))
    @app_commands.guild_only()
    @app_commands.default_permissions(ban_members=True)
    @app_commands.describe(member=_("Member", key="p_member"), reason=_("Reason", key="p_reason"))
    async def ban(i: discord.Interaction, member: discord.Member, reason: str | None = None):
        lang = glang(i.guild_id)
        if not can_act(i, member):
            return await i.response.send_message(t(lang, "mod_cant", user=member.mention), ephemeral=True)
        r = reason_text(lang, reason)
        await member.ban(reason=f"{i.user}: {r}", delete_message_seconds=0)
        await done(i, lang, "mod_ban_done", RED, member, user=f"**{member}**", reason=r)

    @tree.command(name="warn", description=_("⚠️ Warn a member (mods)", key="cmd_warn"))
    @app_commands.guild_only()
    @app_commands.default_permissions(moderate_members=True)
    @app_commands.describe(member=_("Member", key="p_member"), reason=_("Reason", key="p_reason"))
    async def warn(i: discord.Interaction, member: discord.Member, reason: str | None = None):
        lang = glang(i.guild_id)
        if member.bot or not can_act(i, member):
            return await i.response.send_message(t(lang, "mod_cant", user=member.mention), ephemeral=True)
        r = reason_text(lang, reason)
        warns = gdata(i.guild_id).setdefault("warns", {}).setdefault(str(member.id), [])
        warns.append({"by": i.user.id, "reason": r, "at": int(discord.utils.utcnow().timestamp())})
        save_data()
        await done(i, lang, "mod_warn_done", GOLD, member, user=member.mention, n=len(warns), reason=r)

    @tree.command(name="warnings", description=_("📋 A member's warnings", key="cmd_warnings"))
    @app_commands.guild_only()
    @app_commands.default_permissions(moderate_members=True)
    @app_commands.describe(member=_("Member", key="p_member"),
                           clear=_("Delete all their warnings", key="p_clear"))
    async def warnings(i: discord.Interaction, member: discord.Member, clear: bool = False):
        lang = glang(i.guild_id)
        all_warns = gdata(i.guild_id).setdefault("warns", {})
        if clear:
            all_warns.pop(str(member.id), None)
            save_data()
            return await done(i, lang, "mod_warns_cleared", GREEN, member, user=member.mention)
        warns = all_warns.get(str(member.id), [])
        if not warns:
            return await i.response.send_message(t(lang, "mod_warnings_none", user=member.mention), ephemeral=True)
        e = discord.Embed(title=t(lang, "mod_warnings_title", user=member.display_name, n=len(warns)), color=GOLD)
        for n, w in enumerate(warns[-10:], max(1, len(warns) - 9)):
            e.add_field(name=f"#{n} · <t:{w['at']}:d>", value=f"{w['reason']}\n👮 <@{w['by']}>", inline=False)
        e.set_thumbnail(url=member.display_avatar.url)
        await i.response.send_message(embed=e, ephemeral=True)

    @tree.command(name="unban", description=_("♻️ Unban a user (mods)", key="cmd_unban"))
    @app_commands.guild_only()
    @app_commands.default_permissions(ban_members=True)
    @app_commands.describe(user=_("User ID or @mention", key="p_user"), reason=_("Reason", key="p_reason"))
    async def unban(i: discord.Interaction, user: str, reason: str | None = None):
        lang = glang(i.guild_id)
        uid = re.sub(r"\D", "", user)
        if not 15 <= len(uid) <= 21:
            return await i.response.send_message(t(lang, "mod_unban_none"), ephemeral=True)
        r = reason_text(lang, reason)
        try:
            await i.guild.unban(discord.Object(id=int(uid)), reason=f"{i.user}: {r}")
        except discord.NotFound:
            return await i.response.send_message(t(lang, "mod_unban_none"), ephemeral=True)
        except discord.HTTPException:
            return await i.response.send_message(t(lang, "no_permission"), ephemeral=True)
        await done(i, lang, "mod_unban_done", GREEN, None, user=f"<@{uid}> (`{uid}`)", reason=r)

    @tree.command(name="slowmode", description=_("🐢 Slow mode in a channel (mods)", key="cmd_slowmode"))
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_channels=True)
    @app_commands.describe(seconds=_("Seconds between messages (0 = off)", key="p_seconds"),
                           channel=_("Channel (empty = this one)", key="p_channel"))
    async def slowmode(i: discord.Interaction, seconds: app_commands.Range[int, 0, 21600],
                       channel: discord.TextChannel | None = None):
        lang, ch = glang(i.guild_id), channel or i.channel
        try:
            await ch.edit(slowmode_delay=seconds, reason=f"/slowmode by {i.user}")
        except (discord.HTTPException, AttributeError):
            return await i.response.send_message(t(lang, "no_permission"), ephemeral=True)
        key = "mod_slowmode_done" if seconds else "mod_slowmode_off"
        await done(i, lang, key, GOLD, None, channel=ch.mention, seconds=seconds)

    async def set_lock(i: discord.Interaction, channel, locked: bool):
        lang, ch = glang(i.guild_id), channel or i.channel
        try:
            await ch.set_permissions(i.guild.default_role, send_messages=False if locked else None,
                                     reason=f"/{'lock' if locked else 'unlock'} by {i.user}")
            mod = get_role(i.guild, "mod")
            if mod:  # moderators keep writing in a locked channel
                await ch.set_permissions(mod, send_messages=True if locked else None)
        except (discord.HTTPException, AttributeError):
            return await i.response.send_message(t(lang, "no_permission"), ephemeral=True)
        await done(i, lang, "mod_lock_done" if locked else "mod_unlock_done", RED if locked else GREEN, None,
                   channel=ch.mention)

    @tree.command(name="lock", description=_("🔒 Lock a channel: only staff can write (mods)", key="cmd_lock"))
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_channels=True)
    @app_commands.describe(channel=_("Channel (empty = this one)", key="p_channel"))
    async def lock(i: discord.Interaction, channel: discord.TextChannel | None = None):
        await set_lock(i, channel, True)

    @tree.command(name="unlock", description=_("🔓 Unlock a channel (mods)", key="cmd_unlock"))
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_channels=True)
    @app_commands.describe(channel=_("Channel (empty = this one)", key="p_channel"))
    async def unlock(i: discord.Interaction, channel: discord.TextChannel | None = None):
        await set_lock(i, channel, False)

    @tree.command(name="role", description=_("🎭 Give or take away a role (mods)", key="cmd_role"))
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_roles=True)
    @app_commands.describe(member=_("Member", key="p_member"), role=_("Role", key="p_role"))
    async def role_cmd(i: discord.Interaction, member: discord.Member, role: discord.Role):
        lang, g = glang(i.guild_id), i.guild
        if (role.is_default() or role.managed or role >= g.me.top_role
                or (i.user.id != g.owner_id and role >= i.user.top_role)):
            return await i.response.send_message(t(lang, "mod_role_cant", role=role.mention), ephemeral=True)
        give = role not in member.roles
        try:
            if give:
                await member.add_roles(role, reason=f"/role by {i.user}")
            else:
                await member.remove_roles(role, reason=f"/role by {i.user}")
        except discord.HTTPException:
            return await i.response.send_message(t(lang, "mod_role_cant", role=role.mention), ephemeral=True)
        await done(i, lang, "mod_role_added" if give else "mod_role_removed", ACCENT, member,
                   user=member.mention, role=role.mention)

    @tree.command(name="nick", description=_("✏️ Change a member's nickname (mods)", key="cmd_nick"))
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_nicknames=True)
    @app_commands.describe(member=_("Member", key="p_member"), nickname=_("New nickname (empty = reset)", key="p_nick"))
    async def nick(i: discord.Interaction, member: discord.Member,
                   nickname: app_commands.Range[str, 1, 32] | None = None):
        lang = glang(i.guild_id)
        if member.id != i.user.id and not can_act(i, member):
            return await i.response.send_message(t(lang, "mod_cant", user=member.mention), ephemeral=True)
        try:
            await member.edit(nick=nickname, reason=f"/nick by {i.user}")
        except discord.HTTPException:
            return await i.response.send_message(t(lang, "mod_cant", user=member.mention), ephemeral=True)
        if nickname:
            await done(i, lang, "mod_nick_done", ACCENT, member, user=member.mention, nick=nickname)
        else:
            await done(i, lang, "mod_nick_reset", ACCENT, member, user=member.mention)

    # ── 🏅 Levels ──
    @tree.command(name="rank", description=_("🏅 Level and XP", key="cmd_rank"))
    @app_commands.guild_only()
    @app_commands.describe(member=_("Member", key="p_member"))
    async def rank(i: discord.Interaction, member: discord.Member | None = None):
        lang, member = glang(i.guild_id), member or i.user
        xp_map = gdata(i.guild_id).get("xp", {})
        xp = xp_map.get(str(member.id), 0)
        lvl = level_of(xp)
        cur, nxt = xp_for(lvl), xp_for(lvl + 1)
        place = 1 + sum(1 for v in xp_map.values() if v > xp)
        e = discord.Embed(title=t(lang, "rank_title", user=member.display_name), color=ACCENT)
        e.set_thumbnail(url=member.display_avatar.url)
        e.add_field(name=t(lang, "rank_level"), value=f"**{lvl}**")
        e.add_field(name=t(lang, "rank_xp"), value=f"**{xp}**")
        e.add_field(name=t(lang, "rank_place"), value=f"**#{place}**" if xp else "—")
        e.add_field(name=t(lang, "rank_next", level=lvl + 1),
                    value=f"{progress_bar(xp - cur, nxt - cur)}  {xp - cur}/{nxt - cur}", inline=False)
        await i.response.send_message(embed=footer(e, i.guild))

    @tree.command(name="top", description=_("🏆 Top members by level", key="cmd_top"))
    @app_commands.guild_only()
    async def top(i: discord.Interaction):
        lang = glang(i.guild_id)
        xp_map = gdata(i.guild_id).get("xp", {})
        best = sorted(xp_map.items(), key=lambda kv: kv[1], reverse=True)[:10]
        medals = ["🥇", "🥈", "🥉"]
        lines = [f"{medals[n] if n < 3 else f'`{n + 1}.`'} <@{uid}> — {t(lang, 'rank_level')} **{level_of(xp)}** · {xp} XP"
                 for n, (uid, xp) in enumerate(best)]
        e = discord.Embed(title=t(lang, "top_title"), description="\n".join(lines) or t(lang, "top_empty"),
                          color=GOLD)
        await i.response.send_message(embed=footer(e, i.guild), allowed_mentions=discord.AllowedMentions.none())

    # ── 🎲 Useful & fun ──
    @tree.command(name="userinfo", description=_("👤 Member information", key="cmd_userinfo"))
    @app_commands.guild_only()
    @app_commands.describe(member=_("Member", key="p_member"))
    async def userinfo(i: discord.Interaction, member: discord.Member | None = None):
        lang, m = glang(i.guild_id), member or i.user
        e = discord.Embed(title=f"👤 {m.display_name}", description=m.mention, color=m.colour or ACCENT)
        e.set_thumbnail(url=m.display_avatar.url)
        e.add_field(name="ID", value=str(m.id))
        if m.joined_at:
            e.add_field(name=t(lang, "user_joined"), value=discord.utils.format_dt(m.joined_at, "D"))
        e.add_field(name=t(lang, "user_created"), value=discord.utils.format_dt(m.created_at, "D"))
        xp = gdata(i.guild_id).get("xp", {}).get(str(m.id), 0)
        e.add_field(name=t(lang, "rank_level"), value=f"{level_of(xp)} · {xp} XP")
        warns = len(gdata(i.guild_id).get("warns", {}).get(str(m.id), []))
        e.add_field(name="⚠️", value=str(warns))
        roles = [r.mention for r in reversed(m.roles) if r != i.guild.default_role]
        e.add_field(name=t(lang, "user_roles") + f" ({len(roles)})", value=" ".join(roles[:20]) or "—", inline=False)
        await i.response.send_message(embed=footer(e, i.guild))

    @tree.command(name="avatar", description=_("🖼️ Show a member's avatar", key="cmd_avatar"))
    @app_commands.describe(member=_("Member", key="p_member"))
    async def avatar(i: discord.Interaction, member: discord.User | None = None):
        lang = glang(i.guild_id) if i.guild_id else lang_from_locale(i.locale)
        m = member or i.user
        e = discord.Embed(title=t(lang, "avatar_title", user=m.display_name), color=ACCENT)
        e.set_image(url=m.display_avatar.with_size(1024).url)
        await i.response.send_message(embed=e)

    @tree.command(name="roll", description=_("🎲 Roll a dice", key="cmd_roll"))
    @app_commands.describe(sides=_("Number of sides (default 6)", key="p_sides"))
    async def roll(i: discord.Interaction, sides: app_commands.Range[int, 2, 1000] = 6):
        lang = glang(i.guild_id) if i.guild_id else lang_from_locale(i.locale)
        await i.response.send_message(t(lang, "roll_result", user=i.user.mention, n=random.randint(1, sides),
                                        sides=sides))

    @tree.command(name="coin", description=_("🪙 Flip a coin", key="cmd_coin"))
    async def coin(i: discord.Interaction):
        lang = glang(i.guild_id) if i.guild_id else lang_from_locale(i.locale)
        await i.response.send_message(t(lang, random.choice(["coin_heads", "coin_tails"]), user=i.user.mention))

    @tree.command(name="8ball", description=_("🎱 Ask the magic ball", key="cmd_8ball"))
    @app_commands.describe(question=_("Your question", key="p_question"))
    async def eight_ball(i: discord.Interaction, question: app_commands.Range[str, 1, 200]):
        lang = glang(i.guild_id) if i.guild_id else lang_from_locale(i.locale)
        e = discord.Embed(title=t(lang, "ball_title"), color=0x1F1147,
                          description=f"❓ {question}\n\n🎱 **{random.choice(t(lang, 'ball_answers'))}**")
        e.set_author(name=i.user.display_name, icon_url=i.user.display_avatar.url)
        await i.response.send_message(embed=e)

    @tree.command(name="remind", description=_("⏰ Remind me later", key="cmd_remind"))
    @app_commands.guild_only()
    @app_commands.describe(minutes=_("In how many minutes", key="p_in_minutes"),
                           text=_("What to remind you about", key="p_text"))
    async def remind(i: discord.Interaction, minutes: app_commands.Range[int, 1, 10080],
                     text: app_commands.Range[str, 1, 300]):
        lang = glang(i.guild_id)
        at = int(time.time()) + minutes * 60
        mine = [r for r in gdata(i.guild_id).get("reminders", []) if r["user"] == i.user.id]
        if len(mine) >= 10:
            return await i.response.send_message(t(lang, "rem_limit", n=10), ephemeral=True)
        gdata(i.guild_id).setdefault("reminders", []).append(
            {"user": i.user.id, "ch": i.channel_id, "at": at, "text": text})
        save_data()
        await i.response.send_message(t(lang, "rem_set", when=f"<t:{at}:R>"), ephemeral=True)

    @tree.command(name="afk", description=_("💤 Away mode: the bot answers when someone pings you", key="cmd_afk"))
    @app_commands.guild_only()
    @app_commands.describe(reason=_("Why you are away", key="p_afk"))
    async def afk(i: discord.Interaction, reason: app_commands.Range[str, 1, 150] | None = None):
        lang = glang(i.guild_id)
        r = reason or t(lang, "afk_default")
        gdata(i.guild_id).setdefault("afk", {})[str(i.user.id)] = {"reason": r, "since": int(time.time())}
        save_data()
        await i.response.send_message(t(lang, "afk_set", user=i.user.mention, reason=r),
                                      allowed_mentions=discord.AllowedMentions.none())

    @tree.command(name="embed", description=_("🧩 Post a custom embed message (admins)", key="cmd_embed"))
    @app_commands.guild_only()
    @app_commands.default_permissions(administrator=True)
    async def embed_cmd(i: discord.Interaction):
        await i.response.send_modal(EmbedModal(glang(i.guild_id)))

    @tree.command(name="giveaway", description=_("🎉 Start a giveaway (admins)", key="cmd_giveaway"))
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_guild=True)
    @app_commands.describe(prize=_("What you give away", key="p_prize"),
                           minutes=_("How many minutes it lasts", key="p_duration"),
                           winners=_("How many winners", key="p_winners"))
    async def giveaway(i: discord.Interaction, prize: app_commands.Range[str, 1, 200],
                       minutes: app_commands.Range[int, 1, 43200] = 60,
                       winners: app_commands.Range[int, 1, 20] = 1):
        lang = glang(i.guild_id)
        g = {"ch": i.channel_id, "end": int(time.time()) + minutes * 60, "winners": winners, "prize": prize,
             "host": i.user.id}
        await i.response.send_message(embed=footer(giveaway_embed(lang, g), i.guild))
        msg = await i.original_response()
        try:
            await msg.add_reaction("🎉")
        except discord.HTTPException:
            pass  # members can still add 🎉 themselves
        gdata(i.guild_id).setdefault("giveaways", {})[str(msg.id)] = g
        save_data()

    @tree.command(name="help", description=_("❓ All bot commands", key="cmd_help"))
    async def help_cmd(i: discord.Interaction):
        lang = glang(i.guild_id) if i.guild_id else lang_from_locale(i.locale)
        e = commands_embed(lang)
        e.set_footer(text=CREDIT)
        await i.response.send_message(embed=e, ephemeral=True)


# ─────────────────────────── BOT ───────────────────────────
class DSGameZoneBot(discord.Client):
    """Every user runs their own bot for their own server (guild_id from config.json)."""

    def __init__(self, guild_id: int, members_intent: bool = True):
        intents = discord.Intents.default()
        intents.members = members_intent
        super().__init__(intents=intents, activity=discord.Game("🎮 /help · by iceroot404"))
        self.home = discord.Object(id=guild_id)
        self.tree = app_commands.CommandTree(self)
        register_commands(self.tree)

    async def setup_hook(self):
        self.add_dynamic_items(GameRoleButton)
        self.add_view(AcceptView())
        self.add_view(TicketOpenView())
        self.add_view(TicketCloseView())
        self.timer_task = asyncio.create_task(self.timers())  # giveaways and reminders
        await self.tree.set_translator(Translator())
        # Global commands → work on EVERY server the bot is added to, however many there are
        await self.tree.sync()
        # older versions registered the commands only on your server → remove those copies (no duplicates)
        try:
            await self.tree.sync(guild=self.home)
        except discord.HTTPException:
            pass

    async def timers(self):
        """Every 10 s: ends giveaways and sends reminders whose time has come (also after a restart)."""
        await self.wait_until_ready()
        while not self.is_closed():
            try:
                await self.timers_tick()
            except Exception:  # noqa: BLE001  — one bad entry must never stop giveaways / reminders for good
                traceback.print_exc()
            await asyncio.sleep(10)

    async def timers_tick(self):
        now = time.time()
        for gid, d in list(DATA.items()):
            guild = self.get_guild(int(gid)) if gid.isdigit() else None
            if guild is None:
                continue
            changed = False
            for msg_id, g in list(d.get("giveaways", {}).items()):
                if g["end"] <= now:
                    d["giveaways"].pop(msg_id, None)
                    changed = True
                    await end_giveaway(guild, msg_id, g)
            due = [r for r in d.get("reminders", []) if r["at"] <= now]
            if due:
                d["reminders"] = [r for r in d["reminders"] if r["at"] > now]
                changed = True
                for r in due:
                    text = t(glang(guild.id), "rem_ping", user=f"<@{r['user']}>", text=r["text"])
                    ch = guild.get_channel_or_thread(r["ch"])
                    try:
                        if ch:
                            await ch.send(text, allowed_mentions=discord.AllowedMentions(users=True))
                        else:
                            await (await self.fetch_user(r["user"])).send(text)
                    except discord.HTTPException:
                        pass
            if changed:
                save_data()

    def invite_url(self, only_home: bool = True) -> str:
        """only_home=True → link locked to your server; False → a link you can share with anyone."""
        return discord.utils.oauth_url(self.user.id, permissions=discord.Permissions(administrator=True),
                                       guild=self.home if only_home else discord.utils.MISSING,
                                       disable_guild_select=only_home,
                                       scopes=("bot", "applications.commands"))

    async def on_ready(self):
        if getattr(self, "_started", False):  # on_ready also fires after reconnects
            return
        self._started = True
        print(con("con_logged_in", bot=self.user, count=len(self.guilds)))
        for g in self.guilds:
            print(f"   • {g.name}  ({g.id})")
        print(con("con_share", url=self.invite_url(only_home=False)))
        # servers the bot was removed from while it was offline → delete their data too
        # (your own server is kept: e.g. while you switch to a new bot)
        here = {str(g.id) for g in self.guilds} | {str(self.home.id)}
        for gid in [k for k in DATA if k not in here]:
            forget_guild(int(gid))
        guild = self.get_guild(self.home.id)
        if guild is None:
            print(con("con_not_in_guild", url=self.invite_url()))
        else:
            print(con("con_ready"))
            if not await self.auto_build(guild):
                print(con("con_setup_hint"))
        for g in self.guilds:
            await update_stats(g)

    async def buttons_owner(self, guild: discord.Guild) -> int | None:
        """Which bot posted the rules/roles/ticket buttons last time (None = server not built yet)."""
        d = gdata(guild.id)
        if not d.get("created") or d.get("builder"):
            return None
        if d.get("built_by"):
            return d["built_by"]
        ch = get_channel(guild, "rules")  # built by an older version → look at who posted the rules
        if ch:
            try:
                async for m in ch.history(limit=10, oldest_first=True):
                    if m.author.bot and m.components:
                        return m.author.id
            except discord.HTTPException:
                pass
        return None

    async def auto_build(self, guild: discord.Guild) -> bool:
        """Builds the server by itself: with the plan from the console wizard, or again
        when another bot is now used (old buttons only work for the bot that posted them)."""
        d = gdata(guild.id)
        plan = CONFIG.get("auto_setup")
        if not plan:
            owner = await self.buttons_owner(guild)
            if owner is None or owner == self.user.id:
                return False
            print(con("con_auto_new_bot"))
            plan = {"lang": d.get("lang", CONFIG.get("language", "en")), "template": d.get("template"),
                    "games": d.get("games", DEFAULT_GAMES), "name": None, "wipe": False, "custom": d.get("custom"),
                    "style": d.get("style")}
        if guild.id in BUILDING:
            return True
        me = guild.me
        if not me.guild_permissions.administrator:
            print(con("con_auto_no_admin", url=self.invite_url()))
            return True
        # Roles from an earlier build that sit above the bot can't be edited → ask to drag the bot's role up
        higher = [r for r in (guild.get_role(i) for i in d.get("roles", {}).values()) if r and r >= me.top_role]
        if higher:
            print(con("con_auto_role_top", role=me.top_role.name))
            for _attempt in range(120):  # wait up to 10 minutes
                await asyncio.sleep(5)
                if not any(r >= guild.me.top_role for r in higher if guild.get_role(r.id)):
                    print(con("con_auto_role_ok"))
                    break
        BUILDING.add(guild.id)
        try:
            print(con("con_auto_start"))
            tpl = tpl_of(plan.get("template"))
            lang = plan.get("lang") if plan.get("lang") in LANGS else "en"
            builder = bool(plan.get("builder"))
            await build_server(guild, lang, plan.get("games") or [], bool(plan.get("wipe")), plan.get("name"),
                               builder=builder, tpl=tpl, icon=read_picture(plan.get("icon")),
                               banner=read_picture(plan.get("banner")), tagline=plan.get("tagline") or None,
                               custom=plan.get("custom"), style=plan.get("style"))
            CONFIG.pop("auto_setup", None)
            save_json(CONFIG_PATH, CONFIG)
            if builder:
                await guild.leave()
                print(con("con_builder_done", guild=guild.name))
            else:
                print(con("con_auto_done"))
        except Exception:  # noqa: BLE001
            traceback.print_exc()
            print(con("con_auto_failed"))
        finally:
            BUILDING.discard(guild.id)
        return True

    async def on_guild_join(self, guild: discord.Guild):
        print(con("con_joined", guild=guild.name, id=guild.id, count=len(self.guilds)))
        if guild.id == self.home.id:
            print(con("con_ready"))
            if CONFIG.get("auto_setup"):
                await self.auto_build(guild)
                return
            print(con("con_setup_hint"))
        # any server: greet the admins and tell them about /setup
        lang = lang_from_locale(guild.preferred_locale)
        ch = guild.system_channel or next((c for c in guild.text_channels
                                           if c.permissions_for(guild.me).send_messages), None)
        if ch:
            e = discord.Embed(title="🎮 DS GameZone", description=t(lang, "hello_guild"), color=ACCENT)
            e.set_footer(text=CREDIT)
            try:
                await ch.send(embed=e)
            except discord.HTTPException:
                pass

    async def on_message(self, message: discord.Message):
        """Levels: every message gives a little XP (once per minute). Message text is never read."""
        if message.author.bot or not message.guild or message.type not in (
                discord.MessageType.default, discord.MessageType.reply):
            return
        await self.check_afk(message)
        level = add_xp(message.guild.id, message.author.id)
        if level:
            lang = glang(message.guild.id)
            try:
                await message.channel.send(t(lang, "lvl_up", user=message.author.mention, level=level),
                                           allowed_mentions=discord.AllowedMentions(users=[message.author]))
            except discord.HTTPException:
                pass

    async def check_afk(self, message: discord.Message):
        """/afk: writing again turns it off; pinging someone who is away gets a short answer."""
        afk = gdata(message.guild.id).get("afk")
        if not afk:
            return
        lang = glang(message.guild.id)
        try:
            if afk.pop(str(message.author.id), None):
                save_data()
                await message.channel.send(t(lang, "afk_back", user=message.author.mention), delete_after=10,
                                           allowed_mentions=discord.AllowedMentions.none())
            away = [(m, afk[str(m.id)]) for m in message.mentions if str(m.id) in afk][:3]
            if away:
                await message.reply("\n".join(t(lang, "afk_is", user=m.mention, reason=a["reason"],
                                                 since=f"<t:{a['since']}:R>") for m, a in away),
                                    allowed_mentions=discord.AllowedMentions.none(), delete_after=30)
        except discord.HTTPException:
            pass

    async def on_guild_remove(self, guild: discord.Guild):
        # the bot was removed / left → keep nothing about that server
        forget_guild(guild.id)
        print(con("con_left", guild=guild.name, id=guild.id, count=len(self.guilds)))

    async def on_member_join(self, member: discord.Member):
        guild, lang = member.guild, glang(member.guild.id)
        ch = get_channel(guild, "welcome")
        if ch:
            rules, roles = get_channel(guild, "rules"), get_channel(guild, "roles")
            tpl = gtpl(guild.id)
            e = discord.Embed(title=tt(lang, tpl, "join_title"), color=ACCENT, description=tt(
                lang, tpl, "join_desc", user=member.mention, n=guild.member_count,
                rules=rules.mention if rules else "📜", roles=roles.mention if roles else "🎭"))
            e.set_thumbnail(url=member.display_avatar.url)
            await ch.send(embed=footer(e, guild))
        await self.log(guild, t(lang, "log_join", user=f"{member.mention} (`{member}`)"), GREEN, member)
        await update_stats(guild)

    async def on_member_remove(self, member: discord.Member):
        lang = glang(member.guild.id)
        await self.log(member.guild, t(lang, "log_leave", user=f"`{member}`"), RED, member)
        await update_stats(member.guild)

    async def log(self, guild, text, color, member):
        ch = get_channel(guild, "logs")
        if ch:
            e = discord.Embed(description=text, color=color, timestamp=discord.utils.utcnow())
            e.set_thumbnail(url=member.display_avatar.url)
            try:
                await ch.send(embed=e)
            except discord.HTTPException:
                pass

    async def on_voice_state_update(self, member, before, after):
        d = gdata(member.guild.id)
        rooms: list = d.setdefault("rooms", [])
        try:
            if after.channel and after.channel.id == d.get("channels", {}).get("create_room"):
                lang = glang(member.guild.id)
                room = await after.channel.category.create_voice_channel(
                    styled(gstyle(member.guild.id), "voice", "🎮", t(lang, "room_of", name=member.display_name))[:100],
                    overwrites={**after.channel.category.overwrites,
                                member: PO(manage_channels=True, move_members=True, mute_members=True)})
                rooms.append(room.id)
                save_data()
                await member.move_to(room)
            if before.channel and before.channel.id in rooms and not before.channel.members:
                rooms.remove(before.channel.id)
                save_data()
                await before.channel.delete(reason="DS GameZone: room is empty")
        except discord.HTTPException:
            pass


# ─────────────────────────── FIRST-RUN WIZARD ───────────────────────────
def ask(prompt: str) -> str:
    """input() that ignores invisible BOM characters some terminals add."""
    return input(prompt).replace("\ufeff", "").strip()


def detect_lang() -> str:
    try:
        code = (locale.getlocale()[0] or "").lower()
    except ValueError:
        code = ""
    names = {"russian": "ru", "ukrainian": "uk", "chinese": "zh", "spanish": "es", "portuguese": "pt",
             "french": "fr", "german": "de", "turkish": "tr", "japanese": "ja"}
    for name, c in names.items():
        if code.startswith(name):
            return c
    return code[:2] if code[:2] in LANGS else "en"


API = "https://discord.com/api/v10"
MEMBERS_INTENT_FLAGS = (1 << 14) | (1 << 15)  # GATEWAY_GUILD_MEMBERS (+ _LIMITED)


class BadToken(Exception):
    pass


def api(token: str, path: str):
    """Small REST call used by the wizard. Returns JSON, or None if Discord can't be reached."""
    req = urllib.request.Request(API + path, headers={
        "Authorization": f"Bot {token}", "User-Agent": f"DiscordBot (DS-GameZone, {__version__})"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 401:
            raise BadToken from None
        return None
    except (urllib.error.URLError, OSError, ValueError):
        return None


def invite_link(app_id, guild_id) -> str:
    return (f"https://discord.com/oauth2/authorize?client_id={app_id}&scope=bot+applications.commands"
            f"&permissions=8&guild_id={guild_id}&disable_guild_select=true")


def step(n: int, title_key: str):
    print("\n" + con("con_step", n=n, title=con(title_key)))


def choose_language():
    guess = detect_lang()
    print("🌍 " + " / ".join(LANGS[c]["con_choose_lang"] for c in ("en", "ru", "zh", "es") if c in LANGS))
    for n, c in enumerate(LANG_CODES, 1):
        print(f"  {n:>2}. {LANGS[c].get('_flag', '')} {LANGS[c]['_name']}")
    ans = ask(f"> [{LANG_CODES.index(guess) + 1}] ")
    CONFIG["language"] = LANG_CODES[int(ans) - 1] if ans.isdigit() and 1 <= int(ans) <= len(LANG_CODES) else guess
    save_json(CONFIG_PATH, CONFIG)


def guild_list(guilds) -> None:
    for n, g in enumerate(guilds, 1):
        print(f"     {n}. {g['name']}  (ID {g['id']})")


def wizard() -> tuple[str, int]:
    """Step by step: language → your bot (token) → member access → server ID → add the bot.
    Everything is checked right away and saved to config.json, so the next start is just Enter."""
    print(BANNER.format(ver=__version__))
    interactive = sys.stdin.isatty() and not os.getenv("DISCORD_TOKEN")

    # Saved settings → Enter starts, 0 sets everything up from scratch
    fresh = True
    saved_token = CONFIG.get("token") or CONFIG.get("remember_token") is False
    if interactive and CONFIG.get("language") in LANGS and saved_token and CONFIG.get("guild_id"):
        print(con("con_menu", language=LANGS[CONFIG["language"]]["_name"],
                  bot=CONFIG.get("bot_name", "?"), guild=CONFIG["guild_id"]))
        if ask("> ") == "0":
            CONFIG.clear()
            save_json(CONFIG_PATH, CONFIG)
        else:
            fresh = False

    if CONFIG.get("language") not in LANGS:
        if interactive:
            choose_language()
        else:
            CONFIG["language"] = detect_lang()

    # ── Step 1: the user's own bot (token) ──
    token = (os.getenv("DISCORD_TOKEN") or CONFIG.get("token", "")).strip()
    app, shown = None, False
    while True:
        if token.count(".") != 2:
            if not interactive:
                raise SystemExit(con("con_bad_token"))
            if not shown:
                step(1, "con_step_bot")
                if CONFIG.get("remember_token") is False and CONFIG.get("bot_name"):
                    print(con("con_token_again", bot=CONFIG["bot_name"]))  # token isn't stored on purpose
                else:
                    print(con("con_token_help"))
                shown = True
            token = ask(con("con_token_prompt") + "\n> ").strip('"').strip("'").strip()
            continue
        print(con("con_checking"))
        try:
            app = api(token, "/applications/@me")
        except BadToken:
            if not interactive:
                raise SystemExit(con("con_bad_token"))
            print(con("con_bad_token_retry"))
            token = ""
            continue
        break
    if app is None:
        print(con("con_offline"))
    else:
        CONFIG["bot_name"] = (app.get("bot") or {}).get("username") or app.get("name", "?")
        print(con("con_bot_ok", bot=CONFIG["bot_name"]))
        if app.get("bot_public") is False:  # others can't add a private bot to their servers
            print(con("con_not_public", url=f"https://discord.com/developers/applications/{app['id']}/bot"))
    if interactive and shown and "remember_token" not in CONFIG:
        CONFIG["remember_token"] = ask(con("con_remember_token") + "\n> ") != "0"
    if CONFIG.get("remember_token", True) and not os.getenv("DISCORD_TOKEN"):
        CONFIG["token"] = token
    else:
        CONFIG.pop("token", None)  # only kept in memory while the bot runs
    save_json(CONFIG_PATH, CONFIG)

    # ── Step 2: SERVER MEMBERS INTENT ──
    if app is not None:
        shown = False
        while not app.get("flags", 0) & MEMBERS_INTENT_FLAGS:
            if not interactive:
                break  # the bot still starts, it just warns about it
            if not shown:
                step(2, "con_step_intent")
                print(con("con_intent_help", url=f"https://discord.com/developers/applications/{app['id']}/bot"))
                shown = True
            if ask(con("con_intent_prompt") + "\n> ") == "0":
                break
            fresh = api(token, "/applications/@me")
            if fresh is None:
                break
            app = fresh
            if not app.get("flags", 0) & MEMBERS_INTENT_FLAGS:
                print(con("con_intent_still_off"))
        else:
            print(con("con_intent_ok"))

    guilds = api(token, "/users/@me/guilds") if app is not None else None

    # ── Step 3: server ID ──
    gid = (os.getenv("DISCORD_GUILD_ID") or str(CONFIG.get("guild_id", ""))).strip()
    asked = False
    while not (gid.isdigit() and 17 <= len(gid) <= 20):
        if not interactive:
            raise SystemExit(con("con_bad_guild"))
        if not asked:
            step(3, "con_step_guild")
            print(con("con_guild_help"))
            if guilds:
                print(con("con_guild_pick"))
                guild_list(guilds)
        else:
            print(con("con_bad_guild"))
        ans = ask(con("con_guild_prompt") + "\n> ")
        if guilds and ans.isdigit() and 1 <= int(ans) <= len(guilds):
            gid = str(guilds[int(ans) - 1]["id"])
        else:
            m = re.search(r"channels/(\d{17,20})", ans)  # a pasted server link also works
            gid = m.group(1) if m else re.sub(r"\D", "", ans)
        asked = True
    CONFIG["guild_id"] = int(gid)
    save_json(CONFIG_PATH, CONFIG)

    # ── Step 4: is the bot on that server? ──
    if guilds is not None and interactive:
        shown = False
        while str(CONFIG["guild_id"]) not in {str(g["id"]) for g in guilds}:
            if not shown:
                step(4, "con_step_invite")
                print(con("con_invite_help", url=invite_link(app["id"], CONFIG["guild_id"])))
                if guilds:
                    print(con("con_other_guilds"))
                    guild_list(guilds)
                shown = True
            ans = ask(con("con_invite_prompt") + "\n> ")
            if ans == "0":
                break
            # a number from the list, a pasted server ID or a server link → switch to that server
            new = None
            if guilds and ans.isdigit() and 1 <= int(ans) <= len(guilds):
                new = str(guilds[int(ans) - 1]["id"])
            elif ans:
                m = re.search(r"channels/(\d{17,20})", ans)
                new = m.group(1) if m else re.sub(r"\D", "", ans)
                if not 17 <= len(new) <= 20:
                    print(con("con_bad_guild"))
                    continue
            if new and new != str(CONFIG["guild_id"]):
                CONFIG["guild_id"] = int(new)
                save_json(CONFIG_PATH, CONFIG)
                if new not in {str(g["id"]) for g in guilds}:
                    print(con("con_invite_help", url=invite_link(app["id"], new)))
                continue
            fresh = api(token, "/users/@me/guilds")
            if fresh is None:
                break
            guilds = fresh
            if str(CONFIG["guild_id"]) not in {str(g["id"]) for g in guilds}:
                print(con("con_still_not", guild=CONFIG["guild_id"]))
        else:
            name = next(g["name"] for g in guilds if str(g["id"]) == str(CONFIG["guild_id"]))
            print(con("con_in_guild", name=name))

    # ── Step 5: how the server should look → the bot builds it by itself, no /setup needed ──
    if interactive and fresh:
        server_name = next((g["name"] for g in guilds or [] if str(g["id"]) == str(CONFIG["guild_id"])), None)
        design(server_name)

    print(con("con_storage", path=PRIVATE))
    print(con("con_all_set"))
    return token, int(CONFIG["guild_id"])


def design(server_name: str | None):
    """Console version of the /setup panel. The plan is saved; the bot builds the server when it's online."""
    step(5, "con_step_design")
    if ask(con("con_design_intro") + "\n> ") == "0":
        CONFIG.pop("auto_setup", None)
        save_json(CONFIG_PATH, CONFIG)
        print(con("con_design_skip"))
        return
    ui_lang = CONFIG["language"]

    print("\n" + con("con_design_lang"))
    for n, c in enumerate(LANG_CODES, 1):
        print(f"  {n:>2}. {LANGS[c].get('_flag', '')} {LANGS[c]['_name']}")
    ans = ask(f"> [{LANG_CODES.index(ui_lang) + 1}] ")
    lang = LANG_CODES[int(ans) - 1] if ans.isdigit() and 1 <= int(ans) <= len(LANG_CODES) else ui_lang

    kinds = list(TEMPLATES)
    print("\n" + con("con_design_type"))
    for n, k in enumerate(kinds, 1):
        print(f"  {n}. {TEMPLATES[k]['emoji']} {t(ui_lang, 'tpl_' + k)} — {t(ui_lang, f'tpl_{k}_desc')}")
    ans = ask("> [1] ")
    tpl = kinds[int(ans) - 1] if ans.isdigit() and 1 <= int(ans) <= len(kinds) else "gaming"

    topics, defaults = topics_of(tpl), default_topics(tpl)
    keys = list(topics)
    print("\n" + tt(ui_lang, tpl, "con_design_games"))
    for n, k in enumerate(keys, 1):
        print(f"  {n:>2}. {'✓' if k in defaults else ' '} {topics[k][0]} {game_name(k, ui_lang)}")
    nums = [int(x) for x in re.findall(r"\d+", ask("> "))]
    games = [k for n, k in enumerate(keys, 1) if n in nums] or defaults

    print()
    name = ask(con("con_design_name", name=server_name or "—") + "\n> ")[:100] or None

    print()
    wipe = ask(con("con_design_mode") + "\n> ") == "2"
    if wipe:
        yes = {"y", "yes", *t(ui_lang, "yes_words").split()}
        wipe = ask(con("con_design_wipe_confirm") + "\n> ").lower() in yes

    print("\n" + con("con_design_style"))
    styles = list(CHANNEL_STYLES)
    for n, k in enumerate(styles, 1):
        print(f"  {n}. {t(ui_lang, 'style_' + k)} — {styled(k, 'text', '💬', t(lang, 'ch_general'))}")
    ans = ask("> [1] ")
    style = styles[int(ans) - 1] if ans.isdigit() and 1 <= int(ans) <= len(styles) else "classic"

    print()
    builder = ask(con("con_design_bot") + "\n> ") != "2"

    CONFIG["auto_setup"] = {"lang": lang, "template": tpl, "games": games, "name": name, "wipe": wipe,
                            "builder": builder, "style": style}
    save_json(CONFIG_PATH, CONFIG)
    print(con("con_design_saved", lang=LANGS[lang]["_name"], n=len(games),
              name=name or server_name or "—", mode="⚠️" if wipe else "✅"))
    print(con("con_design_builder_on" if builder else "con_design_builder_off"))


def clear_folder():
    """Deletes local settings & data only. The Discord server is never touched."""
    lang = CONFIG.get("language", "en")
    print(con("con_clear_confirm"))
    answer = ask("> ").strip().lower()
    if answer not in {"y", "yes", *t(lang, "yes_words").split()}:
        print(con("con_cancelled"))
        return
    for path in (CONFIG_PATH, DATA_PATH, CONFIG_PATH.with_suffix(".tmp"), DATA_PATH.with_suffix(".tmp"), *LEGACY,
                 *PICTURES.values()):
        path.unlink(missing_ok=True)
    try:
        PRIVATE.rmdir()  # removed only if nothing else is inside
    except OSError:
        pass
    shutil.rmtree(BASE / "__pycache__", ignore_errors=True)
    print(t(lang, "con_cleared"))


def main():
    if "--clear" in sys.argv:
        return clear_folder()
    token, guild_id = wizard()
    try:
        DSGameZoneBot(guild_id, members_intent=True).run(token)
    except discord.PrivilegedIntentsRequired:
        print(con("con_intent"))
        DSGameZoneBot(guild_id, members_intent=False).run(token, log_handler=None)
    except discord.LoginFailure:
        CONFIG.pop("token", None)
        save_json(CONFIG_PATH, CONFIG)
        print(con("con_bad_token"))
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):  # Ctrl+C / closed input → no scary traceback
        print()
        print(con("con_stopped"))
