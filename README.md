<div align="center">

<img src="assets/banner.png" alt="DS GameZone" width="100%">

# 🎮 DS GameZone

### Turn any Discord server into a beautiful server in one minute — for gaming, a company, studying, friends, streamers, music, anime or crypto.

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/downloads/)
[![discord.py](https://img.shields.io/badge/discord.py-2.4+-5865F2?style=for-the-badge&logo=discord&logoColor=white)](https://github.com/Rapptz/discord.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-22C55E?style=for-the-badge)](LICENSE)
[![Languages](https://img.shields.io/badge/Languages-10-8B5CF6?style=for-the-badge)](#-languages)

**🇬🇧 English** · [🇷🇺 Русский](README.ru.md)

[✨ Features](#-features) · [🆕 What's new](#-whats-new-in-250) · [🚀 Quick start](#-quick-start) · [🏗️ Builder mode](#%EF%B8%8F-builder-mode--build-and-leave) · [⌨️ Commands](#%EF%B8%8F-commands) · [❓ Help](#-troubleshooting)

</div>

<br>

<table>
<tr>
<td width="50%" align="center"><img src="assets/preview_server.png" alt="Server after setup"><br><sub><b>Your server after setup</b></sub></td>
<td width="50%" align="center"><img src="assets/preview_setup.png" alt="The /setup panel"><br><sub><b>The <code>/setup</code> panel</b></sub></td>
</tr>
</table>

<p align="center"><img src="assets/preview_build.gif" alt="The app builds the server live" width="100%"><br><sub><b>🏗️ Watch your server being built — live, in the app window.</b> Old channels go, new categories, channels and roles appear the moment the bot creates them in Discord. Neon effects included ✨</sub></p>

---

## ✨ Features

<table>
<tr>
<td width="33%" valign="top">

### 🛠️ One-click setup
Pick the **server type**, language, topics and mode — the bot creates **roles, categories, channels, permissions, rules, logo and banner**.

</td>
<td width="33%" valign="top">

### 🎭 Game roles
**17 popular games.** Members pick their games and unlock **private game rooms** (text + voice).

</td>
<td width="33%" valign="top">

### 🏗️ Builder mode
Builds the server on **Discord's own features** and **leaves** — everything keeps working without any bot.

</td>
</tr>
<tr>
<td valign="top">

### 🛡️ Moderation
`/clear` `/timeout` `/kick` `/ban` `/warn` `/warnings` — every action goes to the staff **logs** channel.

</td>
<td valign="top">

### 🏅 Levels
Members earn XP for chatting, get level-up messages, and compete in `/rank` and `/top`.

</td>
<td valign="top">

### 🌐 Any number of servers
One bot, many servers. Share the invite link — every server keeps its own settings.

</td>
</tr>
<tr>
<td valign="top">

### ➕ Voice rooms
Join **«Create room»** → get your own voice channel. It disappears when everyone leaves.

</td>
<td valign="top">

### 🎫 Tickets & welcome
Private support tickets, welcome cards with avatars, live **member & boost counters**.

</td>
<td valign="top">

### 🔒 Private by design
Your token never lives in the project folder. Data of servers the bot leaves is **deleted**.

</td>
</tr>
<tr>
<td valign="top">

### 🗂 8 server types
Gaming, company, study, friends, **streamer, music, anime, crypto** — each with its own roles, channels, rules, texts and pictures.

</td>
<td valign="top">

### ✨ Channel styles
6 looks for channel names: `💬・general`, `💬┃general`, `「💬」general` and more — or plain names without emoji.

</td>
<td valign="top">

### 🌈 Window themes
Neon, Ocean, Crimson, Emerald, Sunset and Graphite — switch the look of the app in one click.

</td>
</tr>
<tr>
<td valign="top">

### 📺 Live build view
Press **Start** and watch your **real server** grow in the app: every channel and role appears the moment the bot creates it.

</td>
<td valign="top">

### ✨ Neon build effects
Neon sparks light up every new channel, a glowing comet runs under the list and pushes the progress bar. Confetti when it's done 🎉

</td>
<td valign="top">

### ✨ Animated window
Pages slide, buttons glow on hover, messages slide in, the window fades smoothly between themes and languages.

</td>
</tr>
</table>

### 🆕 What's new in 2.5.0

> 🎬 See the animation at the top of this page.

- 🏗️ **Live build view in the app.** Press **Start bot** and the **Run** page shows the build as it happens:
  - first «Connecting to Discord…», then **your real server**: the channels that are on it now;
  - old channels the bot deletes turn red and disappear, and every new category, channel and role shows up **the moment the bot creates it in Discord** — the list scrolls to follow the bot, the new name and icon appear too;
  - next to it: a neon progress bar, the steps with ticks, the roles as coloured pills and real counters of what was made;
  - ✨ **neon effects** in the style of the app: sparks light up every new channel, a glowing comet runs under the list, a glowing head leads the progress bar — when the server is ready the line lights up and confetti flies 🎉;
  - if the build stops, the card says so and points to the log. It is only in the app window (nothing is posted to Discord), follows the window theme and also plays for `/setup` in Discord while the app runs. Click the card to close it.
- ✨ **The whole window is animated** — pages slide in from the side when you switch them (the title follows and the neon line under it sweeps in), the active menu item lights up softly, buttons fade on hover, messages slide up from the bottom, the window fades in when it opens and fades through a theme or language change, the status dot «breathes» while the bot starts and runs.
- 🎨 The chosen window theme is now marked with a round ring (no more square frame around the colour dot).

### What came in 2.4.0

- 🎥 🎵 🌸 📈 **4 new server types:** Streamer, Music, Anime and Crypto. Each has 8 topics of its own (role + private channel), its own roles, categories, channels, rules, welcome/news texts, onboarding questions, logo and banner — in all 10 languages.
- ✨ **Channel styles** — 6 looks for channel and category names. Pick one on the **Design** tab (with a live preview), with the **🎨 Style** button in `/setup` or in the console wizard. It is used for every channel the bot makes, also for tickets and «Create room» voice rooms.
- 🌈 **Window themes** — 6 colour themes for the app, remembered between starts.
- 📋 **Copy & paste work in every keyboard layout** — Ctrl+V / C / X / A now also work with a Russian, Ukrainian or other non-Latin layout, and every text field has a right-click **Paste** menu.
- 🌍 **The app window is fully translated** into all 10 languages (before, some buttons and hints were English in 8 of them).
- 🗂 Server type tiles are now shown in two rows.

### 📦 What gets created

```text
📊 STATS            👥 Members: 42 · 🚀 Boosts: 3
📌 INFORMATION      👋 welcome · 📜 rules · 📢 announcements · 🎭 pick-roles
💬 COMMUNITY        💬 general · 😂 memes · 📸 media · 💡 suggestions · 🤖 bot-commands
🎮 GAMING HUB       🔍 looking-for-group · 🏆 tournaments · 🎬 clips · 🖼️ screenshots
🔊 VOICE            ➕ Create room · 🎧 Lounge · 🎮 Gaming #1-3 · 🎵 Music · 🎥 Stream · 💤 AFK
🕹️ GAME ROOMS       a private text + voice channel for every selected game
🎫 SUPPORT          🎫 tickets
🛡️ STAFF            🔒 staff-chat · 📋 logs · 🔒 meeting
```

👑 **Roles:** Owner · Admin · Moderator · VIP · Streamer · Player · Bots + one role per game — with colors, permissions and the right order.

### 🗂 Server types

Like Discord's «Create a server»: pick a type and the server gets its own channels, roles, rules and texts.

| Type | Roles | Topics (role + private channels) | Special channels |
|---|---|---|---|
| 🎮 **Gaming** | Owner · Admin · Moderator · VIP · Streamer · Player | 17 games | looking-for-group, tournaments, clips, stream |
| 💼 **Company** | CEO · Admin · Manager · Team lead · Employee · Intern | departments: development, design, marketing, sales, HR, IT support, finance, management | tasks, projects, files, off-topic, daily stand-up, meeting rooms |
| 📚 **Study** | Owner · Admin · Teacher · Mentor · Student | subjects: math, physics, chemistry, biology, history, languages, literature, computer science | schedule, homework, materials, questions, study rooms |
| 🍕 **Friends** | Owner · Admin · Moderator · Best friend · DJ · Friend | interests: games, movies, music, anime, sport, food, travel, books | memes, media, music, plans, hangout, stream |
| 🎥 **Streamer** | Streamer · Admin · Moderator · VIP · Subscriber · Viewer | community roles: stream alerts, new videos, game nights, clip makers, fan art, IRL, giveaways, off-stream chat | stream alerts, schedule, clips, highlights, giveaways, watch party |
| 🎵 **Music** | Owner · Admin · Moderator · Artist · Producer · DJ · Listener | genres: rock, hip-hop, electronic, pop, jazz, metal, classical, production | now playing, recommendations, your tracks, feedback, collabs, concerts, jam rooms, studio |
| 🌸 **Anime** | Owner · Admin · Moderator · Senpai · Artist · Otaku | clubs: anime talk, manga, seasonal anime, fan art, cosplay, anime music, gacha games, light novels | art, anime news, what to watch, spoilers, watch parties |
| 📈 **Crypto** | Owner · Admin · Moderator · Whale · Trader · Analyst · Investor | markets: Bitcoin, altcoins, trading, stocks, DeFi, NFT, startups, signals | market news, charts, analysis, trading rooms |

Choose the type on the **Design** tab of the window, in the `/setup` panel in Discord or in the console wizard. Rebuilding with another type removes the old type's roles.

<details>
<summary><b>📂 Categories and channels of the new types</b></summary>

<br>

```text
🎥 STREAMER   💬 COMMUNITY   general · memes · media · suggestions · bot-commands
              🔴 STREAM      stream-alerts · schedule · clips · highlights · giveaways
              🔊 VOICE       Create room · Lounge · Watch party · Gaming #1-2 · Stream · AFK
              💜 FAN CLUB    a private channel for every picked community role

🎵 MUSIC      💬 COMMUNITY   general · now-playing · recommendations · memes · bot-commands
              🎵 CREATORS    your-tracks · feedback · collabs · concerts
              🔊 VOICE       Create room · Listening party · Jam room #1-2 · Studio · Lounge · AFK
              🎶 GENRES      a private channel for every picked genre

🌸 ANIME      💬 COMMUNITY   general · memes · art · media · suggestions · bot-commands
              🌸 ANIME HUB   anime-news · what-to-watch · spoilers · screenshots
              🔊 VOICE       Create room · Lounge · Watch party #1-2 · Music · AFK
              🍥 CLUBS       a private channel for every picked club

📈 CRYPTO     💼 TRADING FLOOR  general · market-news · charts · analysis · off-topic · bot-commands
              🔊 VOICE          Create room · Lounge · Trading room #1-2 · Meeting room · AFK
              🪙 MARKETS        a private channel for every picked market
```

Every type also gets 📊 stats, 📌 information, 🎫 support and 🛡️ staff categories, like the gaming server.

</details>

### ✨ Channel styles

Pick how channel and category names look — on the **Design** tab, with the **Style** button in `/setup` or in the console wizard:

| Style | Category | Channel |
|---|---|---|
| Classic | 💬 COMMUNITY | 💬・general |
| Bars | ━━ 💬 COMMUNITY ━━ | 💬┃general |
| Brackets | 【 💬 COMMUNITY 】 | 「💬」general |
| Dots | ・・ 💬 COMMUNITY ・・ | ・💬・general |
| Tree | ╭─ 💬 COMMUNITY | ╰・💬・general |
| Minimal | COMMUNITY | general |

The style is saved with the server, so tickets and new voice rooms created later look the same. Change it any time and run `/setup` again.

### 🌈 Window themes

The colour dots under the language in the sidebar switch the look of the window: **Neon** (purple → pink), **Ocean** (blue → cyan), **Crimson** (red → orange), **Emerald** (green → cyan), **Sunset** (orange → pink) and **Graphite** (grey). Buttons, switches, the neon line and the title bar all follow the theme; the choice is remembered. Themes only change the app window — not your Discord server.

<p align="center"><img src="assets/preview_themes.png" alt="The 6 window themes" width="100%"></p>

### 🖼 Your own logo and banner

On the **Design** tab press **Choose…** and pick your picture (PNG, JPG, GIF, WEBP). The logo is cut to a square, the banner keeps its shape. Without your own pictures a **gaming** server gets the built-in neon robot logo and banner with your server name on it; the other types get pictures drawn in their colors. You can change the tagline on the banner.

- The **logo** becomes the server icon.
- The **banner** is shown in the welcome message. With boost level 2 it also becomes the banner above the channel list.

### ⭐ Your own games, channels and roles

Make the server yours before it is built — all on the **Design** tab, and the preview shows the result at once:

- **➕ Add your own** — a game (or topic) that isn't in the list: type a name and an emoji. It gets its own role, button and private room, just like the built-in ones (up to 8).
- **Rename** — right-click (or double-click) any tile to change its name or emoji, e.g. *CS2 → Counter-Strike*.
- **Your own channels** — add text 💬 and voice 🔊 channels with your names and pick the category: information, chat, gaming hub, voice, game rooms, support or staff (up to 20).
- **Your own roles** — e.g. *🦉 Night owl* or *🎨 Artist*: a name, an emoji and a colour (up to 10).

`/setup` in Discord remembers them when you rebuild.

---

## 🚀 Quick start

> [!NOTE]
> Every person runs **their own bot** for their own server. It takes about 5 minutes.

**1. Install [Python 3.10+](https://www.python.org/downloads/)**

> [!IMPORTANT]
> On Windows tick **«Add python.exe to PATH»** during installation.

**2. Download the project** — **Code → Download ZIP** on GitHub and unzip it.

**3. Start it**

| Windows | Linux / macOS |
|:---:|:---:|
| double-click **`start.bat`** | `chmod +x start.sh && ./start.sh` |

> [!TIP]
> 🖥️ A **window** opens with steps *Bot → Server → Design → Run*: a live server preview, **Start / Stop**, ping, uptime and a live log. Prefer the terminal? Run `python bot.py` (or `./start.sh --console`).

<p align="center"><img src="assets/preview_app.png" alt="The DS GameZone window" width="90%"><br><sub>The <b>Run</b> page while the bot builds the server</sub></p>

**4. Follow the wizard** — it explains every step and checks it right away:

```mermaid
flowchart LR
    A["🌍 Language"] --> B["🔑 Bot token"]
    B --> C["👥 Member access"]
    C --> D["🆔 Your server"]
    D --> E["➕ Add the bot"]
    E --> F["🎨 Server design"]
    F --> G(["🎉 Server is built!"])
```

| Step | What happens |
|:---:|---|
| 🌍 | Choose the interface language — 10 languages |
| 🔑 | Create a bot in the [Developer Portal](https://discord.com/developers/applications) and paste its token. The wizard shows the bot's name so you know it's the right one |
| 👥 | Turn on **SERVER MEMBERS INTENT** — you get a direct link, the wizard waits |
| 🆔 | Paste your server ID, a server link — or pick the server from a list |
| ➕ | Open the invite link and press **Authorize** — the wizard waits until the bot is there |
| 🎨 | Choose the server type, channel style, language, topics, name, logo and banner — the bot **builds the server by itself**, no `/setup` needed |

> [!TIP]
> Next time just press **Enter** to start — or **0** to set everything up again.

---

## 🏗️ Builder mode — build and leave

Choose **Builder** in the wizard (step 5) or in the `/setup` panel. The bot builds the server on **Discord's own features** and then **leaves** — nothing on the server depends on the bot anymore.

| Instead of the bot's… | Discord's built-in feature |
|---|---|
| 📜 «Accept rules» button | **Onboarding** — newcomers tick «I have read the rules» → 🎮 Player role |
| 🎭 Game buttons | **Onboarding** + **Channels & Roles** — members pick games → game rooms open |
| 👋 Welcome card | **Welcome Screen** + Discord's own join messages |
| 🎫 Tickets | **Support forum** — one post per question |

<details>
<summary><b>🤖 Stay vs 🏗️ Builder — full comparison</b></summary>

<br>

| | 🤖 Stay | 🏗️ Builder |
|---|:---:|:---:|
| Channels, roles, permissions, logo | ✅ | ✅ |
| Rules & game roles | bot buttons | Discord Onboarding |
| Support | private tickets | public forum |
| Welcome | avatar cards | Welcome Screen |
| Live counters, «Create room» | ✅ | ❌ |
| Levels, moderation commands | ✅ | ❌ |
| Works when the bot is offline | ❌ | ✅ |

> [!NOTE]
> Builder mode switches the server to a **Community** server — Discord requires it for Onboarding and the Welcome Screen.

</details>

---

## ⌨️ Commands

<table>
<tr><th>🎮 Everyone</th><th>🛡️ Moderators</th><th>👑 Admins</th></tr>
<tr>
<td valign="top">

| | |
|---|---|
| `/lfg` | find teammates |
| `/poll` | create a poll |
| `/rank` | your level |
| `/top` | leaderboard |
| `/userinfo` | member info |
| `/avatar` | big avatar |
| `/serverinfo` | server info |
| `/remind` | remind me later |
| `/afk` | away mode |
| `/8ball` | ask the magic ball |
| `/roll` | roll a dice |
| `/coin` | flip a coin |
| `/help` | all commands |

</td>
<td valign="top">

| | |
|---|---|
| `/clear` | delete messages |
| `/slowmode` | slow mode in a channel |
| `/lock` · `/unlock` | close / open a channel |
| `/timeout` | mute for a while |
| `/kick` | kick a member |
| `/ban` | ban a member |
| `/warn` | give a warning |
| `/warnings` | list / clear warnings |
| `/unban` | unban a user |
| `/role` | give / take a role |
| `/nick` | change a nickname |

</td>
<td valign="top">

| | |
|---|---|
| `/setup` | build / rebuild the server |
| `/announce` | post an announcement |
| `/embed` | custom embed message |
| `/giveaway` | start a giveaway 🎉 |

</td>
</tr>
</table>

> 📖 After the build the bot posts this list in the **commands** channel and pins short hints in the chat, LFG, bot and staff channels.

---

## ⚙️ Good to know

<details>
<summary><b>🧹 Setup modes</b></summary>

<br>

| Mode | What happens |
|---|---|
| ✅ **Keep my channels** | Your own channels stay — only channels the bot created before are replaced |
| ⚠️ **Delete ALL channels** | Everything is deleted and built from scratch. **Can't be undone!** |

You can run `/setup` again at any time — existing roles are reused, so members keep them.

</details>

<details>
<summary><b>🌐 Sharing the bot with other servers</b></summary>

<br>

- At start the console prints a **share link** — anyone can add your bot to their server and type `/setup`.
- Others can add it only if **Public Bot** is on (Developer Portal → Bot). The wizard tells you if it's off.
- From **100 servers** on, Discord requires bot verification.

</details>

<details>
<summary><b>⏱️ Keeping the bot online 24/7</b></summary>

<br>

Buttons, tickets, levels and voice rooms work **only while the bot is running**. Close the window — they pause; start it again — they work again, nothing is lost.
For 24/7, host the bot on a VPS or any Python hosting — or use **Builder mode**, which needs no running bot at all.

</details>

<details>
<summary><b>🧹 The clear button</b></summary>

<br>

In the window press **«🧹 Clear settings»** (bottom of the side menu; in the terminal: `python bot.py --clear`) — it deletes the saved token, server ID and all bot data from this computer.
**Your Discord server is not touched.**

</details>

---

## 🔐 Security & privacy

| | |
|---|---|
| 📁 | Token and data live in **your user folder** (`%APPDATA%\DSGameZone` · `~/.config/ds-gamezone`) — **never in the project folder**, so sharing the project can't leak them |
| 🙈 | Choose **«don't remember the token»** — it's then kept only in memory |
| 🗑️ | When the bot leaves a server, **everything stored about it is deleted** |
| 📝 | The bot **never reads message text** and writes **no log files** |
| ☁️ | For hosting you can pass `DISCORD_TOKEN` and `DISCORD_GUILD_ID` as environment variables |

> [!CAUTION]
> Never share your bot token. If it leaks: Developer Portal → **Bot → Reset Token** — right away.

---

## ❓ Troubleshooting

| Problem | Fix |
|---|---|
| `/setup` doesn't show up | Wait a minute and restart Discord (**Ctrl+R**) |
| «The bot needs the Administrator permission» | Server Settings → Roles → drag the bot's role to the **top** |
| No welcome cards / counter is frozen | Turn on **SERVER MEMBERS INTENT** and restart the bot |
| «Invalid token» | **Reset Token** in the Developer Portal and start again |
| `python` is not recognized | Reinstall Python with **Add python.exe to PATH** |
| The window closed after Ctrl+C | Ctrl+C stops the bot — to copy, select text and press **Enter** |
| Ctrl+V doesn't paste into a field | Update to 2.4.0 or newer — shortcuts now work in any keyboard layout. You can also right-click the field → **Paste** |

## 🌍 Languages

🇬🇧 English · 🇷🇺 Русский · 🇺🇦 Українська · 🇨🇳 中文 · 🇪🇸 Español · 🇧🇷 Português · 🇫🇷 Français · 🇩🇪 Deutsch · 🇹🇷 Türkçe · 🇯🇵 日本語

Want another one? Copy `locales/en.json` to `locales/<code>.json`, translate it and restart the bot — it appears everywhere automatically. Pull requests are welcome!

---

## ⚠️ Disclaimer

> [!WARNING]
> This project is provided **«as is», without any warranty** ([MIT License](LICENSE)). **You use it at your own risk.**

<details>
<summary><b>Read the full disclaimer</b></summary>

<br>

The author (**iceroot404**) is **not responsible** for:

- any changes the bot makes to a server — including channels, roles or data deleted in **«Delete ALL channels»** mode or by moderation commands. **Make a backup / server template before you run `/setup`;**
- lost data, broken settings or any damage caused by using or not being able to use the bot;
- leaked or stolen bot tokens and anything done with them — **keeping your token secret is your responsibility;**
- how the bot is used: messages, moderation actions, bans, kicks or content created with it;
- any action Discord takes against your bot, account or server;
- third-party bots or services you add to your server.

**You** — the person who runs the bot — are responsible for following the [Discord Terms of Service](https://discord.com/terms), the [Developer Policy](https://discord.com/developers/docs/policies-and-agreements/developer-policy), the [Community Guidelines](https://discord.com/guidelines) and the laws of your country, including the rules on storing data about server members.

This project is **not affiliated with, endorsed or sponsored by Discord Inc.** Game names are trademarks of their respective owners.

</details>

---

<div align="center">

**🎮 DS GameZone** · made with ❤️ by **iceroot404** · [MIT License](LICENSE)

⭐ **If you like the project — give it a star!** ⭐

</div>
