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

UI_THEMES = ("karanlik", "konsol", "bulten", "komuta")

DEFAULT_SETTINGS: dict[str, Any] = {
    "host": "127.0.0.1",
    "port": 1337,
    "refresh_minutes": 20,
    "keep_days": 14,
    "open_browser": True,
    "brand": "@kagehaber",
    "ui": "karanlik",
    "ollama_enabled": False,
    "ollama_url": "http://127.0.0.1:11434",
    "ollama_model": "llama3.1",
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


# ───────────────────────── JSON dosya deposu ─────────────────────────
class JsonFile:
    """Atomik yazan (önce .tmp, sonra yer değiştir) küçük JSON deposu."""

    def __init__(self, path: Path):
        self.path = Path(path)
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
        with self._lock:
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(obj, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)


# ───────────────────────── ayarlar ─────────────────────────
class SettingsStore:
    INT_FIELDS = {"refresh_minutes": 5, "keep_days": 1, "port": 1}
    STR_FIELDS = ("brand", "ollama_url", "ollama_model", "ui", "host")
    BOOL_FIELDS = ("ollama_enabled", "open_browser")

    def __init__(self, path: Path):
        self.file = JsonFile(path)
        if not self.file.path.exists():
            self.file.write(dict(DEFAULT_SETTINGS))

    def get(self) -> dict:
        s = dict(DEFAULT_SETTINGS)
        s.update(self.file.read({}))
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
        if s["ui"] not in UI_THEMES:
            s["ui"] = DEFAULT_SETTINGS["ui"]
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
