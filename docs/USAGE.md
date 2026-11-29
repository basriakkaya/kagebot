# KageBot User Guide

KageBot collects cyber-security news from around the world and Turkey, merges articles about the same event,
ranks them, builds Instagram posts and stories, sends news to Telegram and Discord, and tracks CVEs for the
vendors you choose. Everything runs on your own computer.

> Türkçe: [KULLANIM.md](KULLANIM.md) · Install with an AI assistant: [AI_KURULUM.md](AI_KURULUM.md)
>
> The interface is in Turkish. Tab and button names are given below in Turkish with an English gloss.

## 1. Install (once)

| OS | Do this |
|---|---|
| **macOS** | Open Terminal and paste: `curl -fsSL https://raw.githubusercontent.com/basriakkaya/kagebot/main/scripts/install.sh \| bash` |
| **Windows 10/11** | Open PowerShell (no admin needed) and paste: `irm https://raw.githubusercontent.com/basriakkaya/kagebot/main/scripts/install.ps1 \| iex` |
| **Linux** | Same as macOS (Python 3.9+ required) |

The installer finds Python (installs it with `winget` on Windows if missing), downloads KageBot, runs a
self-check, adds the `kagebot` command and its short form `kage`, and creates a desktop shortcut.
Open a **new** terminal afterwards. Prefer an AI assistant? Paste the block from [AI_KURULUM.md](AI_KURULUM.md).

## 2. Start / stop from the terminal

| Command | Alias | What it does |
|---|---|---|
| `kagebot ac` | `start` | Starts in the background and opens the browser. Keeps running after you close the terminal. |
| `kagebot kapat` | `stop` | Stops KageBot (also one started from the shortcut). |
| `kagebot durum` | `status` | Running or not, address, uptime. |
| `kagebot yeniden` | `restart` | Restart (use after updating). |
| `kagebot log` | `logs` | Last 40 log lines. |
| `kagebot guncelle` | `update` | Download, verify (SHA-256) and install the latest release; restarts if running. Data is kept. |
| `kagebot help` | `yardim` | All commands and options. |
| `kagebot` | — | Runs in the foreground until the window is closed. |

Options: `--port 1338`, `--no-browser`, `--home DIR`, `--check`, `--version`. Exit codes: `0` ok, `1` error, `3` not running.

## 3. Daily flow

1. `kage ac` — news is fetched on start and every 20 minutes (**Shift + R** to refresh now).
2. In **01 Dünya** (world) / **02 Türkiye** pick stories → **Kuyruğa ekle** (add to queue).
3. **03 Post kuyruğu** (queue) → **Post oluştur** (create post). Choose a format, edit headline and caption.
4. **PNG indir** (download) + **Açıklamayı kopyala** (copy caption) → post on Instagram. Optionally
   **Telegram'a gönder** / **Discord'a gönder** to push the same card to your channels.
5. **Paylaşıldı olarak işaretle** (mark as posted).

## 4. Tabs

01 World · 02 Turkey · 03 Post queue · 04 Posted · **05 CVE takip** (CVE tracking) · 06 Sources ·
**07 Entegrasyonlar** (integrations) · 08 Settings · 09 Setup. Keys `1`–`9` switch tabs, `/` searches.

## 5. Post & story builder

| Format | Size | Rule |
|---|---|---|
| Post 4:5 | 1080×1350 | Recommended. The profile grid shows 3:4, cropping ~34 px per side; text stays inside the safe area. |
| Post 3:4 | 1080×1440 | Not cropped on the grid. |
| Square 1:1 | 1080×1080 | Shown letterboxed on the grid. |
| Story 9:16 | 1080×1920 | Top 250 px (profile bar) and bottom 340 px (reply box, link sticker) are kept clear. |

**Güvenli alanı göster** (show safe area) overlays those zones in the preview only. Background options:
the news image (automatic), one of 12 topic backgrounds (ransomware, data breach, vulnerability, APT,
critical infrastructure, phishing, malware, DDoS, police operation, crypto, AI, generic) or your own file.
The caption counter enforces Instagram's 2,200-character and **5-hashtag** limits (in force since Dec 2025).

**Where the news image comes from:** RSS image → `og:image` / `twitter:image` / JSON-LD of the article pages →
for Google-News-only stories, the title is looked up in Bing News RSS to find the real article → images under
600 px are skipped → otherwise a matching topic background. News images belong to their publishers.

## 6. Telegram

**07 Entegrasyonlar → Telegram:** talk to **@BotFather** → `/newbot` → copy the token → paste it in **Bot token**,
enable, **Kaydet** (save). Send `/start` to your bot (or add it to a group; for a channel make it an **admin** and use
`@channelname`) → **Sohbetleri bul** (find chats) → click the chat → **Kaydet** → **Test mesajı gönder** (send test).

Bot commands (answered only in the configured chats): `/son [n]` top world news · `/tr [n]` Turkey ·
`/kritik` critical · `/ara word` search · `/cve [vendor]` latest tracked CVEs · `/durum` status · `/id` chat id · `/yardim` help.

## 7. Discord

Channel ⚙ → **Integrations** → **Webhooks** → **New Webhook** → **Copy Webhook URL** → paste in
**07 Entegrasyonlar → Discord**, enable, save, send a test. Messages arrive as coloured embeds with image.

## 8. Automatic notifications

Minimum severity, regions, keywords (empty = all) and a per-sync cap. After each sync, matching stories
published in the last 12 hours are sent; nothing is sent twice to the same target. CVE notifications go out for
new CVEs at or above the CVSS threshold and (optionally) any CISA KEV entry regardless of score.

## 9. CVE tracking

**05 CVE takip** shows CVEs **only for the vendors/products you add** (e.g. `Fortinet`, `Microsoft`,
`Cisco IOS XE`). A single word matches the vendor field, so third-party plugins that merely mention a vendor are
excluded; vendor + product narrows to that product. The first scan looks back 30 days (7–120 selectable), later
scans every 2 hours fetch only what changed. Columns: CVE (link to NVD), CVSS, vendor/products, description +
CWE, date, EPSS. Badges: **AKTİF İSTİSMAR** = in CISA KEV, **FİDYE** = used in ransomware campaigns.
Sources: NVD 2.0, CISA KEV, FIRST EPSS (all public, no account). A free NVD API key makes scans ~10× faster.

## 10. Data, privacy, update, uninstall

| | macOS / Linux | Windows |
|---|---|---|
| App | `~/.kagebot/app` | `%LOCALAPPDATA%\KageBot\app` |
| Data | `~/Library/Application Support/KageBot` (Linux `~/.local/share/kagebot`) | `%APPDATA%\KageBot` |

KageBot only talks to the news sources, Bing News RSS (image matching), NVD/CISA/FIRST (CVEs), api.github.com (daily update check, can be disabled in Settings) and the
Telegram/Discord targets you enable. Tokens and webhooks are masked in the UI and never sent elsewhere. The UI
listens on `127.0.0.1` only. **Update:** `kage guncelle`; a yellow bar in the UI tells you when a new version is out. **Uninstall:** `kage kapat`,
then delete the app folder, the `kagebot`/`kage` commands and shortcuts (and the data folder if you want).

## 11. Troubleshooting

| Problem | Fix |
|---|---|
| `kage` not found | Open a new terminal, or run `~/.local/bin/kagebot` / `%LOCALAPPDATA%\KageBot\KageBot.cmd` |
| `kage ac` fails | `kage log`; usually the port is busy → `kage ac --port 1338` |
| Telegram "token geçersiz" | Re-paste the token from BotFather |
| Telegram "sohbet bulunamadı" | Send `/start` to the bot, or make it an admin of the channel |
| Discord "webhook geçersiz" | The webhook was deleted; create a new one |
| Slow CVE scans | Add a free NVD API key |
| macOS SSL error | Run `/Applications/Python 3.x/Install Certificates.command` |
