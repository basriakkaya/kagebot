# KageBot'u yapay zekâ ile kur / Install KageBot with an AI assistant

Aşağıdaki kutunun **tamamını** kopyalayıp bilgisayarında komut çalıştırabilen bir yapay zekâ asistanına
(Claude, ChatGPT, Gemini, Copilot, Cursor vb.) yapıştır. Asistan işletim sistemini tanır, kurar, doğrular ve
sana sonucu söyler. Komut çalıştıramayan bir sohbet asistanına yapıştırırsan sana adım adım ne yazacağını söyler.

Copy the **whole** box below into any AI assistant that can run commands on your computer. It detects your
OS, installs, verifies and reports back. A chat-only assistant will walk you through the same steps.

```text
GÖREV / TASK: Install KageBot on this computer, verify it, and leave it ready to use.
KageBot is a local, open-source cyber-security news terminal: https://github.com/basriakkaya/kagebot
It runs only on this computer (Python standard library, no accounts, no cloud). Reply to me in Turkish.

RULES
- Do not send any of my files or personal data anywhere. Only download from github.com /
  raw.githubusercontent.com and (Windows only, if Python is missing) winget.
- Do not run anything as administrator/sudo unless a step below explicitly says so.
- If a step fails, read the error, fix the cause, and retry once. If it still fails, stop and tell me
  exactly what failed and what you tried.

1) DETECT THE OS and check Python (3.9 or newer is required):
   - macOS / Linux:  python3 --version
   - Windows:        py -3 --version   (or: python --version)

2) INSTALL with the official one-line installer:
   - macOS / Linux (Terminal):
       curl -fsSL https://raw.githubusercontent.com/basriakkaya/kagebot/main/scripts/install.sh | KAGEBOT_NO_START=1 bash
   - Windows (PowerShell, normal user, NOT admin):
       $env:KAGEBOT_NO_START="1"; irm https://raw.githubusercontent.com/basriakkaya/kagebot/main/scripts/install.ps1 | iex
     If Python is missing on Windows the installer uses winget; accept the prompt. On macOS, if the
     "command line developer tools" dialog appears, click Install and run the installer again afterwards.
   The installer downloads the latest published release, verifies its SHA-256 (it stops with
   "SHA-256 dogrulamasi BASARISIZ" if the package was tampered with — never bypass that), and prints
   "KageBot X.Y.Z kurulumu saglam - N varsayilan kaynak" when the self-check passes.

3) VERIFY (open a NEW terminal window first so the new command is on PATH):
       kagebot --version
       kagebot --check
       kagebot ac --no-browser
       kagebot durum
   Expected: "kurulumu saglam" and "ÇALIŞIYOR -> http://127.0.0.1:1337".
   If "kagebot" is not found in the new terminal, use the full path:
     macOS/Linux: ~/.local/bin/kagebot     Windows: %LOCALAPPDATA%\KageBot\KageBot.cmd
   If port 1337 is busy:  kagebot ac --port 1338

4) CONFIRM THE WEB UI answers:
   - macOS/Linux: curl -s http://127.0.0.1:1337/api/info
   - Windows:     Invoke-RestMethod http://127.0.0.1:1337/api/info
   It must return JSON with "version". Then open http://127.0.0.1:1337 in my browser.

5) REPORT to me (in Turkish): installed version, where the app and data folders are
   (macOS app ~/.kagebot/app, data ~/Library/Application Support/KageBot;
    Linux app ~/.kagebot/app, data ~/.local/share/kagebot;
    Windows app %LOCALAPPDATA%\KageBot\app, data %APPDATA%\KageBot),
   and these everyday commands:
     kage ac        open in background + browser
     kage kapat     stop
     kage durum     status
     kage yeniden   restart (after updates)
     kage log       recent log lines
     kage help      all commands
   To update later: run the same installer command again, then "kage yeniden".

OPTIONAL — only if I ask:
- Telegram: in Telegram talk to @BotFather -> /newbot -> copy the token. In KageBot open tab
  "07 Entegrasyonlar" -> paste token -> send /start to the bot -> "Sohbetleri bul" -> pick the chat
  -> Kaydet -> "Test mesajı gönder".
- Discord: channel settings -> Integrations -> Webhooks -> New Webhook -> Copy URL -> paste into
  "07 Entegrasyonlar" -> Kaydet -> "Test mesajı gönder".
- CVE tracking: tab "05 CVE takip" -> add vendors (e.g. Fortinet, Microsoft, Cisco IOS XE) -> "Şimdi tara".
  An NVD API key is optional (free: https://nvd.nist.gov/developers/request-an-api-key).
Never paste my tokens or webhook URLs into chat logs, issues or anywhere outside KageBot.
```

---

## Elle kurulum

Yapay zekâ kullanmak istemiyorsan: [README.md → Hızlı kurulum](../README.md#-hızlı-kurulum) ·
ayrıntılı kullanım: [KULLANIM.md](KULLANIM.md) · English: [USAGE.md](USAGE.md)
