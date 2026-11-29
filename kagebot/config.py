"""
Yapılandırma katmanı: dosya yolları, ayarlar ve kaynak listesi.

Kullanıcı verisi (veritabanı, ayarlar, kaynaklar) uygulama klasöründen ayrı,
işletim sisteminin standart veri klasöründe tutulur. Böylece güncelleme yapmak
(yeni sürümü indirmek) verileri silmez.

  macOS   : ~/Library/Application Support/KageBot
  Windows : %APPDATA%\\KageBot
  Linux   : ~/.local/share/kagebot
  Özel    : KAGEBOT_HOME ortam değişkeni veya --home parametresi
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .log import log

PKG_DIR = Path(__file__).resolve().parent
WEB_DIR = PKG_DIR / "web"
DEFAULT_SOURCES_FILE = PKG_DIR / "data" / "sources.default.json"

DEFAULT_SETTINGS: dict[str, Any] = {
    "host": "127.0.0.1",
    "port": 1337,
    "refresh_minutes": 20,
    "keep_days": 14,
    "open_browser": True,
    "brand": "@kagehaber",
    "ollama_enabled": False,
    "ollama_url": "http://127.0.0.1:11434",
    "ollama_model": "llama3.1",
    "update_check": True,
}


def default_home() -> Path:
    env = os.environ.get("KAGEBOT_HOME")
    if env:
        return Path(env).expanduser()
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / "KageBot"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "KageBot"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "kagebot"


@dataclass(frozen=True)
class Paths:
    home: Path
    db: Path
    settings: Path
    sources: Path
    images: Path

    @classmethod
    def at(cls, home: Path | None = None) -> "Paths":
        home = Path(home) if home else default_home()
        home.mkdir(parents=True, exist_ok=True)
        (home / "images").mkdir(exist_ok=True)
        return cls(home=home, db=home / "kagebot.db", settings=home / "settings.json",
                   sources=home / "sources.json", images=home / "images")

    @property
    def integrations(self) -> Path:
        return self.home / "integrations.json"

    @property
    def watchlist(self) -> Path:
        return self.home / "cve_watchlist.json"


# ───────────────────────── JSON dosya deposu ─────────────────────────
def private_write(path: Path, text: str) -> None:
    """Atomik ve yalnızca kullanıcının okuyabileceği (POSIX 0600) dosya yazımı. Windows'ta kullanıcı
    profilindeki klasörler zaten yalnızca o kullanıcıya açıktır."""
    path = Path(path)
    tmp = path.with_suffix(path.suffix + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    if os.name != "nt":
        os.chmod(tmp, 0o600)
    os.replace(tmp, path)


class JsonFile:
    """Atomik yazan (önce .tmp, sonra yer değiştir) küçük JSON deposu."""

    def __init__(self, path: Path, private: bool = False):
        self.path = Path(path)
        self.private = private
        self._lock = threading.Lock()

    def read(self, default):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return default
        except Exception as e:
            log("JSON okunamadı:", self.path, e)
            return default

    def write(self, obj) -> None:
        if self.private:
            with self._lock:
                private_write(self.path, json.dumps(obj, ensure_ascii=False, indent=2))
            return
        with self._lock:
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(obj, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)


# ───────────────────────── ayarlar ─────────────────────────
class SettingsStore:
    INT_FIELDS = {"refresh_minutes": 5, "keep_days": 1, "port": 1}
    STR_FIELDS = ("brand", "ollama_url", "ollama_model", "host")
    BOOL_FIELDS = ("ollama_enabled", "open_browser", "update_check")

    def __init__(self, path: Path):
        self.file = JsonFile(path)
        if not self.file.path.exists():
            self.file.write(dict(DEFAULT_SETTINGS))

    def get(self) -> dict:
        s = dict(DEFAULT_SETTINGS)
        s.update({k: v for k, v in self.file.read({}).items() if k in DEFAULT_SETTINGS})
        return s

    def update(self, patch: dict) -> dict:
        s = self.get()
        for k, minimum in self.INT_FIELDS.items():
            if k in patch:
                s[k] = max(minimum, int(patch[k]))
        for k in self.STR_FIELDS:
            if k in patch:
                s[k] = str(patch[k]).strip()[:200]
        for k in self.BOOL_FIELDS:
            if k in patch:
                s[k] = bool(patch[k])
        self.file.write(s)
        return s


# ───────────────────────── kaynaklar ─────────────────────────
class SourceStore:
    def __init__(self, path: Path):
        self.file = JsonFile(path)
        if not self.file.path.exists():
            shutil.copyfile(DEFAULT_SOURCES_FILE, self.file.path)

    def all(self) -> list[dict]:
        return self.file.read([])

    def enabled(self) -> list[dict]:
        return [s for s in self.all() if s.get("enabled", True)]

    def by_name(self) -> dict[str, dict]:
        return {s["name"]: s for s in self.all()}

    @staticmethod
    def sanitize(sources: list) -> list[dict]:
        clean = []
        for s in sources:
            if not isinstance(s, dict) or not s.get("name"):
                continue
            url = str(s.get("url", ""))
            if not url.startswith(("http://", "https://")):
                continue
            clean.append({
                "name": str(s["name"])[:60],
                "url": url,
                "region": "tr" if s.get("region") == "tr" else "world",
                "weight": float(s.get("weight", 1.0) or 1.0),
                "ig": float(s.get("ig", 1.0) or 1.0),
                "filter": bool(s.get("filter")),
                "enabled": bool(s.get("enabled", True)),
            })
        return clean

    def save(self, sources: list) -> list[dict]:
        clean = self.sanitize(sources)
        self.file.write(clean)
        return clean

    def reset(self) -> list[dict]:
        shutil.copyfile(DEFAULT_SOURCES_FILE, self.file.path)
        return self.all()


# ───────────────────────── entegrasyonlar (Telegram / Discord) ─────────────────────────
SEVERITY_ORDER = ["DÜŞÜK", "ORTA", "YÜKSEK", "KRİTİK"]
DEFAULT_INTEGRATIONS: dict[str, Any] = {
    "telegram": {"enabled": False, "token": "", "chat_id": "", "commands": True, "send_image": True},
    "discord": {"enabled": False, "webhook": "", "username": "KageBot", "send_image": True},
    # otomatik haber bildirimi: her senkrondan sonra kurala uyan YENİ haberler gönderilir
    "auto": {"enabled": False, "min_severity": "YÜKSEK", "regions": ["world", "tr"], "keywords": [],
             "max_per_sync": 5},
    # CVE takibi bildirimi
    "cve": {"enabled": True, "min_cvss": 7.0, "kev_always": True},
}
SECRET_FIELDS = {("telegram", "token"), ("discord", "webhook")}
MASK = "••••••"


def _mask(v: str) -> str:
    return (MASK + v[-4:]) if v else ""


class IntegrationStore:
    """Bildirim ayarları. Gizli alanlar (bot token, webhook) işletim sistemi kasasında (SecretStore) durur;
    integrations.json'da yalnızca ayarlar kalır. API'den maskeli döner. Eski sürümün dosyaya yazdığı düz
    metin değerler ilk okumada kasaya taşınıp dosyadan silinir."""

    def __init__(self, path: Path, secrets=None):
        self.file = JsonFile(path, private=True)
        self.secrets = secrets                     # None: eski davranış (dosyada, 0600) — testler için

    @staticmethod
    def _key(sec: str, key: str) -> str:
        return f"{sec}.{key}"

    def _migrate(self, raw: dict) -> dict:
        moved = False
        for sec, key in SECRET_FIELDS:
            val = (raw.get(sec) or {}).get(key) if isinstance(raw.get(sec), dict) else None
            if val and not str(val).startswith(MASK):
                self.secrets.set(self._key(sec, key), str(val))
                raw[sec][key] = ""
                moved = True
        if moved:
            self.file.write(raw)
            log("gizli bilgiler güvenli kasaya taşındı:", self.secrets.label)
        return raw

    def get(self) -> dict:
        raw = self.file.read({})
        if self.secrets is not None:
            raw = self._migrate(raw)
        out = {}
        for sec, defaults in DEFAULT_INTEGRATIONS.items():
            cur = raw.get(sec) if isinstance(raw.get(sec), dict) else {}
            out[sec] = {k: cur.get(k, v) for k, v in defaults.items()}
        if self.secrets is not None:
            for sec, key in SECRET_FIELDS:
                out[sec][key] = self.secrets.get(self._key(sec, key))
        return out

    def public(self) -> dict:
        d = self.get()
        for sec, key in SECRET_FIELDS:
            d[sec][key] = _mask(d[sec][key])
        return d

    def update(self, patch: dict) -> dict:
        d = self.get()
        for sec, defaults in DEFAULT_INTEGRATIONS.items():
            p = patch.get(sec)
            if not isinstance(p, dict):
                continue
            for k, default in defaults.items():
                if k not in p:
                    continue
                v = p[k]
                if (sec, k) in SECRET_FIELDS:
                    v = str(v or "").strip()
                    if v.startswith(MASK):        # maskeli değer geri geldi: değiştirme
                        continue
                    if sec == "discord" and v and not re.match(r"^https://(ptb\.|canary\.)?discord(app)?\.com/api/webhooks/\d+/[\w-]+$", v):
                        raise ValueError("Discord webhook adresi geçersiz (https://discord.com/api/webhooks/… olmalı)")
                    if sec == "telegram" and v and not re.match(r"^\d{5,}:[\w-]{20,}$", v):
                        raise ValueError("Telegram bot token biçimi geçersiz (123456:ABC… olmalı)")
                elif isinstance(default, bool):
                    v = bool(v)
                elif isinstance(default, float):
                    v = max(0.0, min(10.0, float(v)))
                elif isinstance(default, int):
                    v = max(1, min(50, int(v)))
                elif isinstance(default, list):
                    if isinstance(v, str):
                        v = [x for x in re.split(r"[,\n]", v)]
                    v = [str(x).strip()[:60] for x in v if str(x).strip()][:50]
                else:
                    v = str(v or "").strip()[:200]
                d[sec][k] = v
        if d["auto"]["min_severity"] not in SEVERITY_ORDER:
            d["auto"]["min_severity"] = "YÜKSEK"
        d["auto"]["regions"] = [r for r in d["auto"]["regions"] if r in ("world", "tr")] or ["world", "tr"]
        if self.secrets is not None:               # gizli alanlar kasaya, dosyada boş
            for sec, key in SECRET_FIELDS:
                self.secrets.set(self._key(sec, key), d[sec][key])
                d[sec][key] = ""
        self.file.write(d)
        return self.public()
