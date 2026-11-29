"""
Gizli bilgi kasası: Telegram token, Discord webhook, NVD API anahtarı.

Değerler işletim sisteminin kendi kasasında, kullanıcı hesabına bağlı olarak şifreli saklanır:

  Windows  → DPAPI (CryptProtectData, kullanıcı kapsamı). Şifreli veri secrets.json'da; yalnızca aynı
             Windows kullanıcısı, aynı bilgisayarda çözebilir.
  macOS    → Anahtar Zinciri (login keychain), `security -i` ile; gizli değer komut satırı argümanı olarak
             geçmez (işlem listesinde görünmez), stdin'den verilir.
  Linux    → Secret Service (GNOME Keyring / KWallet), `secret-tool` ile; değer stdin'den verilir.
  Yedek    → Yukarıdakiler yoksa (ör. masaüstü oturumu olmayan Linux): secrets.json, 0600 izinli düz dosya.
             Bu durum arayüzde ve /api/info'da açıkça belirtilir.

KAGEBOT_SECRET_BACKEND=file|dpapi|keychain|secret-service ile seçim zorlanabilir (testler için).
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from ..log import log

SERVICE = "KageBot"
ENTROPY = b"kagebot-secret-v1"
LABELS = {"file": "dosya (0600, şifresiz)", "dpapi": "Windows DPAPI (şifreli)",
          "keychain": "macOS Anahtar Zinciri (şifreli)", "secret-service": "Linux Secret Service (şifreli)"}


# ───────────────────────── Windows DPAPI ─────────────────────────
def _dpapi(data: bytes, protect: bool) -> bytes:
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    def blob(b: bytes):
        buf = ctypes.create_string_buffer(b, len(b))
        return BLOB(len(b), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf

    crypt32, kernel32 = ctypes.windll.crypt32, ctypes.windll.kernel32
    src, _k1 = blob(data)
    ent, _k2 = blob(ENTROPY)
    out = BLOB()
    flags = 0x1                                   # CRYPTPROTECT_UI_FORBIDDEN
    if protect:
        ok = crypt32.CryptProtectData(ctypes.byref(src), "KageBot", ctypes.byref(ent), None, None, flags, ctypes.byref(out))
    else:
        ok = crypt32.CryptUnprotectData(ctypes.byref(src), None, ctypes.byref(ent), None, None, flags, ctypes.byref(out))
    if not ok:
        raise OSError(f"DPAPI hatası ({ctypes.GetLastError()})")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        kernel32.LocalFree(out.pbData)


# ───────────────────────── macOS / Linux yardımcıları ─────────────────────────
def _run(args: list[str], stdin: str | None = None, timeout: float = 10) -> subprocess.CompletedProcess:
    return subprocess.run(args, input=stdin, capture_output=True, text=True, timeout=timeout)


def _sq(s: str) -> str:
    """`security -i` satırı için çift tırnaklı argüman."""
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


class SecretStore:
    def __init__(self, home: Path):
        self.file = Path(home) / "secrets.json"
        self._lock = threading.Lock()
        self._backend: str | None = None

    # ── dosya (DPAPI şifreli veri de burada durur) ──
    def _read_file(self) -> dict:
        try:
            return json.loads(self.file.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            return {}

    def _write_file(self, d: dict) -> None:
        from ..config import private_write
        private_write(self.file, json.dumps(d, ensure_ascii=False, indent=2))

    # ── arka uç seçimi ──
    @property
    def backend(self) -> str:
        if self._backend is None:
            self._backend = self._detect()
        return self._backend

    @property
    def label(self) -> str:
        return LABELS.get(self.backend, self.backend)

    @property
    def encrypted(self) -> bool:
        return self.backend != "file"

    def _detect(self) -> str:
        forced = os.environ.get("KAGEBOT_SECRET_BACKEND", "").strip().lower()
        if forced in LABELS:
            return forced
        try:
            if os.name == "nt":
                if _dpapi(_dpapi(b"probe", True), False) == b"probe":
                    return "dpapi"
            elif sys.platform == "darwin" and shutil.which("security"):
                if self._probe("keychain"):
                    return "keychain"
            elif shutil.which("secret-tool") and os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
                if self._probe("secret-service"):
                    return "secret-service"
        except Exception as e:
            log("güvenli kasa kullanılamadı, dosyaya dönülüyor:", type(e).__name__)
        return "file"

    def _probe(self, backend: str) -> bool:
        name = "__probe__"
        try:
            self._backend = backend
            self._os_set(name, "ok")
            ok = self._os_get(name) == "ok"
            self._os_del(name)
            return ok
        except Exception:
            return False
        finally:
            self._backend = None

    # ── işletim sistemi kasaları ──
    def _os_set(self, name: str, value: str) -> None:
        if self.backend == "keychain":
            r = _run(["security", "-i"], f"add-generic-password -U -s {_sq(SERVICE)} -a {_sq(name)} -w {_sq(value)}\n")
            if r.returncode != 0 or "error" in (r.stderr or "").lower():
                raise OSError("Anahtar Zinciri'ne yazılamadı")
        elif self.backend == "secret-service":
            r = _run(["secret-tool", "store", f"--label={SERVICE} {name}", "app", "kagebot", "name", name], value)
            if r.returncode != 0:
                raise OSError("Secret Service'e yazılamadı")

    def _os_get(self, name: str) -> str:
        if self.backend == "keychain":
            r = _run(["security", "find-generic-password", "-s", SERVICE, "-a", name, "-w"])
            return r.stdout.rstrip("\n") if r.returncode == 0 else ""
        if self.backend == "secret-service":
            r = _run(["secret-tool", "lookup", "app", "kagebot", "name", name])
            return r.stdout if r.returncode == 0 else ""
        return ""

    def _os_del(self, name: str) -> None:
        if self.backend == "keychain":
            _run(["security", "delete-generic-password", "-s", SERVICE, "-a", name])
        elif self.backend == "secret-service":
            _run(["secret-tool", "clear", "app", "kagebot", "name", name])

    # ── genel arayüz ──
    def get(self, name: str) -> str:
        with self._lock:
            b = self.backend
            if b in ("keychain", "secret-service"):
                return self._os_get(name)
            v = self._read_file().get(name, "")
            if b == "dpapi" and v.startswith("dpapi:"):
                try:
                    return _dpapi(base64.b64decode(v[6:]), False).decode("utf-8")
                except Exception as e:
                    log("gizli bilgi çözülemedi:", name, type(e).__name__)
                    return ""
            return v if not v.startswith("dpapi:") else ""

    def set(self, name: str, value: str) -> None:
        value = value or ""
        with self._lock:
            b = self.backend
            if not value:
                self._delete_locked(name)
                return
            if b in ("keychain", "secret-service"):
                self._os_set(name, value)
                d = self._read_file()
                if d.pop(name, None) is not None:
                    self._write_file(d)
                return
            d = self._read_file()
            d[name] = ("dpapi:" + base64.b64encode(_dpapi(value.encode("utf-8"), True)).decode()) if b == "dpapi" else value
            self._write_file(d)

    def delete(self, name: str) -> None:
        with self._lock:
            self._delete_locked(name)

    def _delete_locked(self, name: str) -> None:
        if self.backend in ("keychain", "secret-service"):
            self._os_del(name)
        d = self._read_file()
        if d.pop(name, None) is not None:
            self._write_file(d)
