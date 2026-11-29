<div align="center">

<img src="assets/brand/kagebot-logo-kurukafa.png" width="220" alt="KageBot">

# KageBot

[Türkçe](README.md) · **English**

**A local cyber-security news intelligence terminal**

Collects cyber-security news from around the world and Turkey, merges articles about the same incident, ranks them,
builds **Instagram post and story** cards with the news image, pushes stories to **Telegram** and **Discord**, and
tracks **CVEs** for the vendors you choose.

Runs **entirely on your computer** · no accounts, no cloud · just Python

[![Stars](https://img.shields.io/github/stars/basriakkaya/kagebot?style=flat-square&color=e63946)](https://github.com/basriakkaya/kagebot/stargazers)
[![Forks](https://img.shields.io/github/forks/basriakkaya/kagebot?style=flat-square&color=e63946)](https://github.com/basriakkaya/kagebot/forks)
[![Watchers](https://img.shields.io/github/watchers/basriakkaya/kagebot?style=flat-square&color=e63946)](https://github.com/basriakkaya/kagebot/watchers)
[![Tests](https://img.shields.io/github/actions/workflow/status/basriakkaya/kagebot/ci.yml?style=flat-square&label=tests)](https://github.com/basriakkaya/kagebot/actions)

<img src="docs/img/karanlik.jpg" alt="KageBot dashboard">

</div>

> The user interface is in Turkish (the project serves a Turkish Instagram news page). News from international
> sources stays in English; an optional local AI (Ollama) can translate headlines and captions.

---

## ⚡ Quick install

> 🤖 **Install with an AI assistant:** paste the block in [docs/AI_KURULUM.md](docs/AI_KURULUM.md) into any assistant
> that can run commands (Claude, ChatGPT, Gemini, Copilot, Cursor…). It installs, verifies and reports back.

**macOS / Linux** (Terminal):

```bash
curl -fsSL https://raw.githubusercontent.com/basriakkaya/kagebot/main/scripts/install.sh | bash
```

**Windows 10 / 11** (PowerShell, no admin needed):

```powershell
irm https://raw.githubusercontent.com/basriakkaya/kagebot/main/scripts/install.ps1 | iex
```

The installers install only **published releases** and verify the package's **SHA-256** (and the Sigstore build
provenance when `gh` is available); pin a version with `KAGEBOT_VERSION=3.2.0`. The installer finds Python 3.9+ (on Windows it installs it with `winget` if missing), downloads KageBot, runs a
self-check, adds the `kagebot` command (short form: `kage`) and a desktop shortcut. Then, in a **new** terminal:

| Command | Alias | What it does |
|---|---|---|
| `kage ac` | `start` | Start in the background and open the browser (keeps running after the terminal closes) |
| `kage kapat` | `stop` | Stop |
| `kage durum` | `status` | Running? Address, uptime |
| `kage yeniden` | `restart` | Restart (after updating) |
| `kage log` | `logs` | Recent log lines |
| `kage guncelle` | `update` | Update to the latest verified release |
| `kage help` | `yardim` | All commands |

The UI is at **http://127.0.0.1:1337**. Full guide: [docs/USAGE.md](docs/USAGE.md) · Turkish: [docs/KULLANIM.md](docs/KULLANIM.md)

**Developers**

```bash
git clone https://github.com/basriakkaya/kagebot && cd kagebot
python3 -m kagebot                              # http://127.0.0.1:1337
python3 -m unittest discover -s tests -t .      # tests
```

**Update:** `kage guncelle` (alias `update`) downloads the latest release, verifies its SHA-256, installs it and restarts KageBot if it was running. When a new version is out, a yellow **UPDATE** bar appears at the top of the UI (checked once a day against GitHub; can be turned off in Settings). Your news, queue, CVEs, settings and integrations live in a
separate data folder (`~/Library/Application Support/KageBot`, `~/.local/share/kagebot`, `%APPDATA%\KageBot`) and are kept.

---

## Features

### 📰 News intelligence
- **21 sources** (The Hacker News, BleepingComputer, The Record, CISA, Turkish outlets, Google News searches…), editable
- **Importance score (0–100):** zero-day, active exploitation, ransomware, data breach, APT, critical infrastructure (Turkish + English rules), brand and CVE bonus, number of outlets, time decay
- **Clustering:** articles about the same incident merge into one card · separate **Instagram potential** score

### 🖼️ Instagram posts and stories
- **4 formats:** Post 4:5 (1080×1350), Post 3:4 (1080×1440), Square 1:1, **Story 9:16** — 2026 safe zones (story top 250 / bottom 340 px, 3:4 grid crop) with a preview-only **safe-area overlay**
- **News image background:** RSS → article page (`og:image`, JSON-LD) → Bing News match for Google-News-only stories; otherwise a matching **topic background** (12 topics, made for KageBot, no text/logos) or **your own image**
- Clean layout, 6 colour themes, blur control · caption counter for Instagram's **2,200 characters / 5 hashtags** · one-click PNG

### 📣 Telegram and Discord
- **Telegram bot:** image notifications to a channel, group or yourself; commands `/son` `/tr` `/kritik` `/ara` `/cve` `/durum` (authorised chats only)
- **Discord webhook:** coloured embeds with image
- **Manual** (from the list or with the card from the post editor) or **automatic** (severity, region, keyword rules); never sends the same story twice

### 🧬 CVE tracking
- Only the **vendors/products you pick** (Fortinet, Microsoft, Cisco IOS XE…) · **NVD 2.0 + CISA KEV + FIRST EPSS**
- CVSS, affected products, CWE, **actively exploited** and **ransomware** badges, EPSS · incremental scan every 2 hours · notifications for new CVEs
- Vendor matching uses the CNA "affected" data and CPEs, so third-party plugins that merely mention a vendor are excluded

<table><tr>
<td><img src="docs/img/post.jpg" alt="Post builder"></td>
<td><img src="docs/img/story.jpg" alt="Story format and safe-area overlay"></td>
</tr><tr>
<td><img src="docs/img/cve.jpg" alt="CVE tracking"></td>
<td><img src="docs/img/entegrasyon.jpg" alt="Telegram and Discord integration"></td>
</tr></table>

---

## Privacy and security

KageBot connects only to the news sources, Bing News RSS (image matching), NVD / CISA / FIRST (CVE data), api.github.com (once-a-day update check, can be disabled) and the
Telegram / Discord targets you enable. Bot tokens and webhook URLs stay in your data folder, are masked in the UI and
are never sent anywhere else. The web UI listens on `127.0.0.1` only, with CSRF and DNS-rebinding protection, a strict CSP and SSRF-safe image fetching — see [SECURITY.md](SECURITY.md). News images belong to their publishers.

## Architecture

Layered, one-way dependencies, zero third-party packages (Python standard library + vanilla JavaScript).
Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

```
kagebot/
├── domain/      pure logic: text, rules, clustering, scoring
├── ingest/      HTTP client, RSS/Atom parser, source fetcher
├── storage/     SQLite repository
├── services/    sync, ranking, posts, images, notifications (Telegram/Discord), CVE tracking, live state
├── api/         router, REST endpoints, static server
├── web/         UI: ES modules (core · views · post · ui · fx) + CSS layers
├── control.py   background start/stop (kage ac / kapat / durum)
└── app.py       composition root
```

85 tests (unit + end-to-end against a real server), CI on macOS / Windows / Linux × Python 3.9 / 3.13.

## Contributing

Issues and pull requests are welcome: [github.com/basriakkaya/kagebot/issues](https://github.com/basriakkaya/kagebot/issues)
