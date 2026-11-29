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


class HttpClient:
    def __init__(self, timeout: float = 20, tries: int = 2, backoff: float = 2.0):
        self.timeout, self.tries, self.backoff = timeout, tries, backoff
        self.ctx = _ssl_context()

    def get(self, url: str, accept: str = "application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.8",
            max_bytes: int = 20 * 1024 * 1024) -> bytes:
        last = None
        for attempt in range(self.tries):
            try:
                req = urllib.request.Request(url, headers={
                    "User-Agent": USER_AGENT, "Accept": accept,
                    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8"})
                with urllib.request.urlopen(req, timeout=self.timeout, context=self.ctx) as r:
                    data = r.read(max_bytes + 1)
                    if len(data) > max_bytes:
                        raise ValueError(f"yanıt çok büyük (> {max_bytes // 1024} KB)")
                    return data
            except urllib.error.HTTPError as e:
                if e.code < 500:          # 4xx: tekrar denemenin anlamı yok
                    raise
                last = e
            except (urllib.error.URLError, TimeoutError) as e:
                last = e
            if attempt < self.tries - 1:
                time.sleep(self.backoff)
        raise last

    def post_json(self, url: str, payload: dict, timeout: float = 180) -> dict:
        req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())

    def get_json(self, url: str, timeout: float = 5) -> dict:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read())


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
