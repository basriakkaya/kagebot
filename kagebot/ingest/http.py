"""Yeniden deneyen, sertifika sorunlarına dayanıklı küçük HTTP istemcisi (yalnızca stdlib)."""
from __future__ import annotations

import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request

from .. import __version__

USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0 Safari/537.36 KageBot/" + __version__)


def _ssl_context() -> ssl.SSLContext:
    try:
        import certifi  # kuruluysa kullan
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        ctx = ssl.create_default_context()
    # python.org'un macOS kurulumu sistem sertifikalarını görmez ("Install Certificates" çalıştırılmadıysa).
    # macOS'un kendi sertifika dosyasını da ekle; böylece ek kurulum gerekmez.
    if sys.platform == "darwin":
        for cafile in ("/etc/ssl/cert.pem", "/private/etc/ssl/cert.pem"):
            if os.path.exists(cafile):
                try:
                    ctx.load_verify_locations(cafile)
                    break
                except Exception:
                    pass
    return ctx


class BlockedURL(urllib.error.URLError):
    """Yerel ağa / bu bilgisayara giden adres ya da yönlendirme (SSRF koruması)."""


class _PublicOnlyRedirect(urllib.request.HTTPRedirectHandler):
    """Her yönlendirme adımını doğrular: dışarıdaki bir sayfa 302 ile 127.0.0.1, 192.168.x.x,
    169.254.169.254 (bulut meta verisi) gibi yerel adreslere yönlendiremez."""
    max_redirections = 5

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not is_public_http_url(newurl):
            raise BlockedURL(f"yerel adrese yönlendirme engellendi: {newurl[:80]}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class HttpClient:
    def __init__(self, timeout: float = 20, tries: int = 2, backoff: float = 2.0):
        self.timeout, self.tries, self.backoff = timeout, tries, backoff
        self.ctx = _ssl_context()
        self._public = urllib.request.build_opener(_PublicOnlyRedirect(), urllib.request.HTTPSHandler(context=self.ctx))

    def get(self, url: str, accept: str = "application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.8",
            max_bytes: int = 20 * 1024 * 1024, public_only: bool = False) -> bytes:
        """public_only: adres haber sitelerinden geldiyse (görsel, sayfa) yalnızca dış dünyaya izin ver."""
        if public_only and not is_public_http_url(url):
            raise BlockedURL(f"yerel adres engellendi: {url[:80]}")
        last = None
        for attempt in range(self.tries):
            try:
                req = urllib.request.Request(url, headers={
                    "User-Agent": USER_AGENT, "Accept": accept,
                    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8"})
                opener = self._public.open if public_only else (lambda r, timeout: urllib.request.urlopen(r, timeout=timeout, context=self.ctx))
                with opener(req, timeout=self.timeout) as r:
                    data = r.read(max_bytes + 1)
                    if len(data) > max_bytes:
                        raise ValueError(f"yanıt çok büyük (> {max_bytes // 1024} KB)")
                    return data
            except urllib.error.HTTPError as e:
                if e.code < 500:          # 4xx: tekrar denemenin anlamı yok
                    raise
                last = e
            except BlockedURL:
                raise
            except (urllib.error.URLError, TimeoutError) as e:
                last = e
            if attempt < self.tries - 1:
                time.sleep(self.backoff)
        raise last

    def send(self, url: str, data: bytes | None = None, headers: dict | None = None,
             timeout: float = 30, method: str | None = None) -> tuple[int, bytes]:
        """Genel istek (Telegram, Discord, NVD): HTTP hata kodunda istisna atmaz, (durum, gövde) döner."""
        req = urllib.request.Request(url, data=data, method=method,
                                     headers={"User-Agent": USER_AGENT, **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=self.ctx) as r:
                return r.status, r.read(MAX_API_BYTES)
        except urllib.error.HTTPError as e:
            return e.code, e.read(MAX_API_BYTES) if e.fp else b""

    def send_json(self, url: str, payload: dict, timeout: float = 30) -> tuple[int, bytes]:
        return self.send(url, json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                         {"Content-Type": "application/json"}, timeout)

    def send_multipart(self, url: str, fields: dict, files: dict, timeout: float = 60) -> tuple[int, bytes]:
        """files: {alan: (dosya_adı, bayt, içerik_türü)}"""
        body, ctype = multipart(fields, files)
        return self.send(url, body, {"Content-Type": ctype}, timeout)

    def post_json(self, url: str, payload: dict, timeout: float = 180) -> dict:
        req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())

    def get_json(self, url: str, timeout: float = 5) -> dict:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read())


MAX_API_BYTES = 64 * 1024 * 1024


def multipart(fields: dict, files: dict) -> tuple[bytes, str]:
    import uuid
    boundary = "kagebot" + uuid.uuid4().hex
    out = []
    for k, v in fields.items():
        out += [f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n".encode(),
                str(v).encode("utf-8"), b"\r\n"]
    for k, (name, data, ctype) in files.items():
        out += [f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"; filename=\"{name}\"\r\n"
                f"Content-Type: {ctype}\r\n\r\n".encode(), data, b"\r\n"]
    out.append(f"--{boundary}--\r\n".encode())
    return b"".join(out), f"multipart/form-data; boundary={boundary}"


def is_public_http_url(url: str) -> bool:
    """Yalnızca dış dünyadaki http(s) adreslerine izin ver (yerel ağ / localhost'a istek atma)."""
    import ipaddress
    import socket
    from urllib.parse import urlparse
    try:
        u = urlparse(url)
        if u.scheme not in ("http", "https") or not u.hostname:
            return False
        host = u.hostname
        if host in ("localhost",) or host.endswith(".local"):
            return False
        for info in socket.getaddrinfo(host, None):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return False
        return True
    except Exception:
        return False
