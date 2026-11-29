"""Güncelleme denetimi: günde bir kez GitHub'daki son sürüme bakar.

Gizlilik: yalnızca api.github.com'a sıradan bir GET isteği gider (haber, ayar ya da kimlik
bilgisi gönderilmez). KAGEBOT_NO_UPDATE_CHECK=1 ya da Ayarlar'daki "update_check" ile kapatılır.
Sonuç veri klasöründe önbelleğe alınır; uygulama her açıldığında GitHub'a gitmez.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from pathlib import Path

from .. import __version__
from ..config import JsonFile
from ..log import log

REPO = "basriakkaya/kagebot"
API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASE_PREFIX = f"https://github.com/{REPO}/releases/"
INTERVAL = 24 * 3600
FIRST_DELAY = 45          # açılışta haber senkronuyla çakışmasın
RETRY = 3 * 3600          # ağ hatasında daha erken yeniden dene
_TAG = re.compile(r"^v?(\d{1,4})\.(\d{1,4})\.(\d{1,4})$")


def parse_version(v: str) -> tuple[int, int, int] | None:
    m = _TAG.match((v or "").strip())
    return tuple(int(x) for x in m.groups()) if m else None   # type: ignore[return-value]


def is_newer(latest: str, current: str) -> bool:
    a, b = parse_version(latest), parse_version(current)
    return bool(a and b and a > b)


def parse_release(raw: bytes) -> dict | None:
    """GitHub yanıtından yalnızca doğrulanmış alanları al: sürüm etiketi ve bu deponun sürüm sayfası."""
    try:
        d = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(d, dict) or d.get("draft") or d.get("prerelease"):
        return None
    tag = str(d.get("tag_name") or "")
    if not parse_version(tag):
        return None
    url = str(d.get("html_url") or "")
    if not url.startswith(RELEASE_PREFIX):
        url = RELEASE_PREFIX + "latest"
    return {"latest": tag.lstrip("v"), "url": url, "published": str(d.get("published_at") or "")[:10]}


class UpdateService:
    def __init__(self, http, cache_path: Path, settings=None, current: str = __version__):
        self.http, self.settings, self.current = http, settings, current
        self.file = JsonFile(cache_path)
        self._lock = threading.Lock()
        self._stop = threading.Event()

    # ── durum ──
    def enabled(self) -> bool:
        if os.environ.get("KAGEBOT_NO_UPDATE_CHECK") == "1":
            return False
        return bool(self.settings.get().get("update_check", True)) if self.settings else True

    def status(self) -> dict:
        c = self.file.read({}) or {}
        latest = c.get("latest") if parse_version(str(c.get("latest") or "")) else None
        return {
            "current": self.current, "latest": latest,
            "available": bool(latest and is_newer(latest, self.current)),
            "url": c.get("url") if str(c.get("url") or "").startswith(RELEASE_PREFIX) else RELEASE_PREFIX + "latest",
            "published": c.get("published") or "", "checked": c.get("checked"),
            "error": c.get("error") or "", "enabled": self.enabled(),
            "command": "kage guncelle",
        }

    def due(self) -> bool:
        c = self.file.read({}) or {}
        last = float(c.get("checked") or 0)
        wait = RETRY if c.get("error") else INTERVAL
        return time.time() - last >= wait

    # ── denetim ──
    def check(self) -> dict:
        with self._lock:
            prev = self.file.read({}) or {}
            rec = {k: prev.get(k) for k in ("latest", "url", "published")}
            try:
                raw = self.http.get(API_URL, accept="application/vnd.github+json", max_bytes=256 * 1024,
                                    public_only=True)
                rel = parse_release(raw)
                if not rel:
                    raise ValueError("beklenmeyen yanıt")
                rec.update(rel, error="")
            except Exception as e:   # ağ yoksa uygulama etkilenmez, sadece sonra tekrar denenir
                rec["error"] = type(e).__name__
                log("güncelleme denetimi başarısız:", e)
            rec["checked"] = time.time()
            self.file.write(rec)
        return self.status()

    # ── zamanlayıcı ──
    def start(self, on_new=None) -> None:
        def loop():
            if self._stop.wait(FIRST_DELAY):
                return
            while not self._stop.is_set():
                if self.enabled() and self.due():
                    before = self.status()
                    st = self.check()
                    if st["available"] and st["latest"] != before.get("latest") and on_new:
                        on_new(st)
                self._stop.wait(600)
        threading.Thread(target=loop, name="kagebot-updates", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()
