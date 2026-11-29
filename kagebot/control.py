"""
Arka plan kontrolü:  kagebot ac | kapat | durum | yeniden | log

Çalışan sunucu, veri klasörüne bir "çalışma kaydı" (kagebot.run) yazar:
pid, adres, port ve rastgele bir kapatma anahtarı. Komutlar bu kayda bakarak
sunucuyu bulur. Kapatma isteği bu anahtarı ister; anahtar yalnızca kullanıcının
veri klasöründe durduğu için tarayıcıdaki bir web sayfası KageBot'u kapatamaz.
"""
from __future__ import annotations

import json
import os
import secrets
import signal
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

from .config import PKG_DIR, Paths

RUN_FILE = "kagebot.run"
LOG_FILE = "kagebot.log"
START_TIMEOUT = 20.0

COMMANDS = {
    "ac": "ac", "aç": "ac", "start": "ac", "open": "ac",
    "kapat": "kapat", "stop": "kapat", "close": "kapat",
    "durum": "durum", "status": "durum",
    "yeniden": "yeniden", "restart": "yeniden",
    "log": "log", "logs": "log",
    "guncelle": "guncelle", "güncelle": "guncelle", "update": "guncelle", "upgrade": "guncelle",
    "help": "yardim", "yardim": "yardim", "yardım": "yardim", "komutlar": "yardim",
}

HELP = """\
{R}KageBot{X} {D}— yerel siber güvenlik haber terminali{X}

{B}KULLANIM{X}
  kagebot <komut>        {D}(kısa hali: kage <komut>){X}

{B}AÇ / KAPAT{X}
  {R}kagebot ac{X}          Arka planda açar, tarayıcıyı getirir.
                      Terminali kapatsan da çalışmaya devam eder.
                      Zaten açıksa yeni kopya açmaz, sadece tarayıcıyı açar.
  {R}kagebot kapat{X}       Çalışan KageBot'u kapatır (kısayolla açılanı da).
  {R}kagebot durum{X}       Açık mı kapalı mı, adresi ve ne zamandır açık olduğu.
  {R}kagebot yeniden{X}     Kapatıp yeniden açar (güncellemeden sonra kullan).
  {R}kagebot log{X}         Arka plan kayıtlarının son 40 satırı.
  {R}kagebot guncelle{X}    Son sürümü indirir (SHA-256 doğrulamalı), kurar ve açıksa
                      yeniden açar. Verilerin ve ayarların korunur.
  {R}kagebot{X}             Ön planda çalıştırır; pencereyi kapatınca durur.
  {R}kagebot help{X}        Bu yardım.

  İngilizce karşılıkları: start, stop, status, restart, logs, update

{B}SEÇENEKLER{X} {D}(her komutla birlikte kullanılabilir){X}
  --port 1338         Başka port kullan (1337 doluysa)
  --no-browser        Tarayıcıyı otomatik açma
  --home KLASOR       Verileri başka klasörde tut
  --check             Kurulumu doğrula ve çık
  --version           Sürümü göster

{B}ÖRNEKLER{X}
  kage ac                   {D}# sabah aç, tarayıcıda haberleri gör{X}
  kage durum                {D}# açık mı?{X}
  kage ac --port 1338       {D}# farklı portta aç{X}
  kage kapat                {D}# işin bitince kapat{X}

{B}ÇIKIŞ KODLARI{X} {D}(betiklerde kullanmak için){X}
  0 başarılı · 1 hata · 3 KageBot kapalı (durum komutunda)

{B}DAHA FAZLA{X}
  Arayüz:   http://127.0.0.1:1337   (07 Kurulum sekmesi)
  Rehber:   https://github.com/basriakkaya/kagebot/blob/main/docs/KULLANIM.md
"""


def cmd_help() -> int:
    color = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
    codes = {"R": "\033[91m", "B": "\033[1m", "D": "\033[2m", "X": "\033[0m"} if color else \
        {"R": "", "B": "", "D": "", "X": ""}
    print(HELP.format(**codes))
    return 0


# ── çalışma kaydı ───────────────────────────────────────────────────────────
def run_path(paths: Paths) -> Path:
    return paths.home / RUN_FILE


def write_run(paths: Paths, host: str, port: int) -> dict:
    rec = {"pid": os.getpid(), "host": host, "port": port,
           "token": secrets.token_urlsafe(24), "started": int(time.time()),
           "spawn": os.environ.get("KAGEBOT_SPAWN_ID", "")}
    from .config import private_write
    private_write(run_path(paths), json.dumps(rec))       # kapatma anahtarı: yalnızca kullanıcı okuyabilir
    return rec


def read_run(paths: Paths) -> dict | None:
    try:
        rec = json.loads(run_path(paths).read_text(encoding="utf-8"))
        return rec if isinstance(rec, dict) and rec.get("port") else None
    except (OSError, ValueError):
        return None


def clear_run(paths: Paths, pid: int | None = None) -> None:
    rec = read_run(paths)
    if pid is not None and rec and rec.get("pid") != pid:
        return  # başka bir örneğin kaydı, dokunma
    try:
        run_path(paths).unlink()
    except OSError:
        pass


# ── yardımcılar ─────────────────────────────────────────────────────────────
def _url(rec: dict) -> str:
    host = rec.get("host") or "127.0.0.1"
    if host in ("0.0.0.0", "", "::"):
        host = "127.0.0.1"
    return f"http://{host}:{rec['port']}"


def _request(url: str, data: dict | None = None, timeout: float = 2.0) -> dict | None:
    try:
        body = json.dumps(data).encode() if data is not None else None
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json", "X-KageBot": "1"})
        # yerel adres: sistem proxy ayarları devreye girmesin
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return None


def _pid_alive(pid: int) -> bool:
    if not pid or pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        ok = k32.GetExitCodeProcess(h, ctypes.byref(code))
        k32.CloseHandle(h)
        return bool(ok) and code.value == 259  # STILL_ACTIVE
    try:  # bizim çocuğumuzsa ve bittiyse topla (yoksa "zombi" canlı görünür)
        if os.waitpid(pid, os.WNOHANG)[0] == pid:
            return False
    except ChildProcessError:
        pass
    except OSError:
        pass
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def running(paths: Paths) -> tuple[dict | None, dict | None]:
    """(kayıt, /api/info) — sunucu yanıt veriyorsa ikisi de dolu; eski kayıt temizlenir."""
    rec = read_run(paths)
    if not rec:
        return None, None
    info = _request(_url(rec) + "/api/info")
    if info:
        return rec, info
    if not _pid_alive(int(rec.get("pid") or 0)):
        clear_run(paths)
        return None, None
    return rec, None  # süreç var ama yanıt yok (açılıyor ya da takıldı)


# ── komutlar ────────────────────────────────────────────────────────────────
def cmd_status(paths: Paths) -> int:
    rec, info = running(paths)
    if rec and info:
        up = int(time.time() - rec.get("started", time.time()))
        print(f"KageBot {info.get('version', '?')} ÇALIŞIYOR  ->  {_url(rec)}   (pid {rec['pid']}, {up // 60} dk)")
        return 0
    if rec:
        print(f"KageBot süreci var (pid {rec['pid']}) ama yanıt vermiyor. 'kagebot yeniden' dene.")
        return 1
    print("KageBot kapalı. Açmak için:  kagebot ac")
    return 3


def cmd_stop(paths: Paths, quiet: bool = False) -> int:
    rec, info = running(paths)
    if not rec:
        if not quiet:
            print("KageBot zaten kapalı.")
        return 0
    pid = int(rec.get("pid") or 0)
    if info:
        _request(_url(rec) + "/api/shutdown", {"token": rec.get("token", "")})
    for _ in range(50):
        if not _pid_alive(pid):
            break
        time.sleep(0.1)
    if _pid_alive(pid):  # nazik kapatma işe yaramadı
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
        for _ in range(30):
            if not _pid_alive(pid):
                break
            time.sleep(0.1)
    if _pid_alive(pid):
        print(f"KageBot kapatılamadı (pid {pid}).")
        return 1
    clear_run(paths)
    if not quiet:
        print("KageBot kapatıldı.")
    return 0


def _spawn(home: str | None, host: str | None, port: int | None, log_path: Path,
           spawn_id: str) -> subprocess.Popen:
    args = [sys.executable, "-m", "kagebot", "--no-browser"]
    if home:
        args += ["--home", str(home)]
    if host:
        args += ["--host", host]
    if port:
        args += ["--port", str(port)]
    # macOS'ta framework Python kendi içinde ikinci bir süreç açar: pid yerine bu kimlikle eşleşilir
    env = dict(os.environ, PYTHONIOENCODING="utf-8", KAGEBOT_BACKGROUND="1", KAGEBOT_SPAWN_ID=spawn_id)
    kw: dict = {"cwd": str(PKG_DIR.parent), "env": env, "stdin": subprocess.DEVNULL, "close_fds": True}
    if os.name == "nt":
        # konsolsuz, terminali kapatsan da yaşayan ayrı süreç
        kw["creationflags"] = 0x00000008 | 0x00000200 | 0x08000000  # DETACHED | NEW_GROUP | NO_WINDOW
    else:
        kw["start_new_session"] = True
    try:  # log dosyası şişmesin
        if log_path.stat().st_size > 1_000_000:
            log_path.unlink()
    except OSError:
        pass
    out = open(log_path, "ab")
    try:
        return subprocess.Popen(args, stdout=out, stderr=subprocess.STDOUT, **kw)
    finally:
        out.close()


def cmd_start(paths: Paths, home: str | None = None, host: str | None = None, port: int | None = None,
              browser: bool = True) -> int:
    rec, info = running(paths)
    if rec and info:
        print(f"KageBot zaten açık  ->  {_url(rec)}")
        if browser:
            webbrowser.open(_url(rec))
        return 0
    if rec:
        print("Önceki KageBot yanıt vermiyor, yeniden başlatılıyor…")
        cmd_stop(paths, quiet=True)
    log_path = paths.home / LOG_FILE
    spawn_id = secrets.token_hex(8)
    proc = _spawn(home, host, port, log_path, spawn_id)
    print("KageBot arka planda açılıyor…", end="", flush=True)
    deadline = time.time() + START_TIMEOUT
    while time.time() < deadline:
        time.sleep(0.4)
        if proc.poll() is not None:
            print(" başarısız.")
            print(f"Ayrıntı: {log_path}")
            _tail(log_path, 12)
            return 1
        rec, info = running(paths)
        if rec and info and rec.get("spawn") == spawn_id:
            print(f" hazır  ->  {_url(rec)}")
            print("Kapatmak için:  kagebot kapat")
            if browser:
                webbrowser.open(_url(rec))
            return 0
        print(".", end="", flush=True)
    print(" zaman aşımı.")
    print(f"Ayrıntı: {log_path}")
    _tail(log_path, 12)
    return 1


def _tail(path: Path, n: int) -> None:
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()[-n:]
    except OSError:
        print("(henüz log yok)")
        return
    for ln in lines:
        print("  " + ln)


def cmd_log(paths: Paths) -> int:
    p = paths.home / LOG_FILE
    print(f"{p}")
    _tail(p, 40)
    return 0


def dispatch(command: str, home: str | None, host: str | None, port: int | None, browser: bool) -> int:
    c = COMMANDS[command]
    if c == "yardim":
        return cmd_help()
    paths = Paths.at(Path(home) if home else None)
    if c == "durum":
        return cmd_status(paths)
    if c == "kapat":
        return cmd_stop(paths)
    if c == "log":
        return cmd_log(paths)
    if c == "guncelle":
        return cmd_update(paths, home)
    if c == "yeniden":
        if cmd_stop(paths, quiet=True):
            return 1
    return cmd_start(paths, home, host, port, browser)


# ── güncelleme ──────────────────────────────────────────────────────────────
RELEASE_DL = "https://github.com/basriakkaya/kagebot/releases/latest/download"


def install_layout() -> str | None:
    """Kurulum betiğiyle mi kuruldu? 'win' | 'posix' | None (git klonu / elle kurulum)."""
    app = PKG_DIR.parent.resolve()
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA")
        return "win" if base and app == (Path(base) / "KageBot" / "app").resolve() else None
    dest = Path(os.environ.get("KAGEBOT_DIR") or Path.home() / ".kagebot")
    return "posix" if app == (dest / "app").resolve() else None


def cmd_update(paths: Paths, home: str | None = None) -> int:
    """Kurulum betiğini yeniden çalıştırır: son sürümü indirir, SHA-256 (ve varsa Sigstore) ile doğrular,
    uygulama klasörünü değiştirir. Veri klasörü (haberler, ayarlar, kasa) dokunulmadan kalır."""
    layout = install_layout()
    if not layout:
        print("Bu kopya kurulum betiğiyle kurulmamış (git klonu ya da elle kurulum).")
        print("Güncellemek için klasöründe:  git pull   (ya da kurulum komutunu yeniden çalıştır)")
        return 1
    rec, info = running(paths)
    was_running = bool(rec and info)
    if rec:
        print("Çalışan KageBot kapatılıyor…")
        if cmd_stop(paths, quiet=True):
            return 1
    restart = f' --home "{home}"' if home else ""
    if layout == "win":
        # Bu pencere uygulama klasöründen çalışıyor (Windows açık klasörü sildirmez): kurulum,
        # bu komut bittikten sonra ayrı bir pencerede başlar.
        launcher = Path(os.environ["LOCALAPPDATA"]) / "KageBot" / "kage.cmd"
        script = (
            "$env:KAGEBOT_NO_START='1'; Start-Sleep -Seconds 2; "
            f"irm '{RELEASE_DL}/install.ps1' | iex; "
            + (f"& '{launcher}' ac{restart}; " if was_running else "")
            + "Write-Host ''; Write-Host 'Bu pencereyi kapatabilirsin.'; Start-Sleep -Seconds 8"
        )
        subprocess.Popen(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
            cwd=str(paths.home), creationflags=0x00000010)  # CREATE_NEW_CONSOLE
        print("Güncelleme yeni bir pencerede başladı (indir → SHA-256 doğrula → kur"
              + (" → yeniden aç" if was_running else "") + ").")
        return 0
    os.chdir(paths.home)
    env = dict(os.environ, KAGEBOT_NO_START="1")
    rc = subprocess.call(["bash", "-c", f"curl -fsSL --proto '=https' --tlsv1.2 '{RELEASE_DL}/install.sh' | bash"], env=env)
    if rc != 0:
        print("Güncelleme başarısız; mevcut sürüm yerinde duruyor.")
        return 1
    if was_running:
        bin_ = Path.home() / ".local" / "bin" / "kagebot"
        return subprocess.call([str(bin_), "ac", *(["--home", home] if home else [])])
    return 0


# ── Windows: 'kagebot' komutunu terminale tanıt ─────────────────────────────
def ensure_windows_cli() -> str | None:
    """install.ps1 düzeninde kuruluysa (%LOCALAPPDATA%\\KageBot\\app) başlatıcı klasörünü kullanıcı PATH'ine
    ekler; böylece her yeni terminalde 'kagebot' yazmak yeter. Zaten ekliyse hiçbir şey yapmaz."""
    if os.name != "nt":
        return None
    try:
        import winreg
        base = Path(os.environ.get("LOCALAPPDATA", "")) / "KageBot"
        if not (base / "KageBot.cmd").is_file() or PKG_DIR.parent.resolve() != (base / "app").resolve():
            return None
        alias = base / "kage.cmd"  # kısa komut: kage ac / kage kapat / kage help
        if not alias.is_file():
            alias.write_bytes(b'@call "%~dp0KageBot.cmd" %*\r\n')
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0,
                            winreg.KEY_READ | winreg.KEY_WRITE) as key:
            try:
                cur, _ = winreg.QueryValueEx(key, "Path")
            except FileNotFoundError:
                cur = ""
            parts = [x for x in cur.split(";") if x]
            want = r"%LOCALAPPDATA%\KageBot"
            norm = {os.path.normcase(os.path.expandvars(x)).rstrip("\\") for x in parts}
            if os.path.normcase(str(base)).rstrip("\\") in norm:
                return None
            winreg.SetValueEx(key, "Path", 0, winreg.REG_EXPAND_SZ, ";".join(parts + [want]))
        try:  # açık programlara ortamın değiştiğini bildir
            import ctypes
            ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x1A, 0, "Environment", 2, 2000, None)
        except Exception:
            pass
        return str(base)
    except Exception:
        return None
