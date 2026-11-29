"""Yeniden deneyen, sertifika sorunlarına dayanıklı küçük HTTP istemcisi (yalnızca stdlib)."""
from __future__ import annotations

import http.client
import ipaddress
import json
import os
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse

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


def _public_ip(ip: str) -> bool:
    a = ipaddress.ip_address(ip.split("%")[0])
    return not (a.is_private or a.is_loopback or a.is_link_local or a.is_reserved or a.is_multicast or a.is_unspecified)


def resolve_public(host: str, port: int) -> list[tuple]:
    """Adı bir kez çözer; dönen adreslerden biri bile yerel/özel ise reddeder. Bağlantı yalnızca bu
    listedeki adreslere kurulur → denetim ile bağlantı arasında DNS değişse de (rebinding) etkisi olmaz."""
    if not host or host == "localhost" or host.endswith(".local"):
        raise BlockedURL(f"yerel ad engellendi: {host}")
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not infos:
        raise BlockedURL(f"çözülemedi: {host}")
    for info in infos:
        if not _public_ip(info[4][0]):
            raise BlockedURL(f"yerel adrese çözülen ad engellendi: {host} → {info[4][0]}")
    return [(info[0], info[4]) for info in infos]


def _pinned_socket(host: str, port: int, timeout, source_address) -> socket.socket:
    last: Exception | None = None
    for family, addr in resolve_public(host, port):
        try:
            sock = socket.socket(family, socket.SOCK_STREAM)
            if timeout is not None and timeout is not socket._GLOBAL_DEFAULT_TIMEOUT:
                sock.settimeout(timeout)
            if source_address:
                sock.bind(source_address)
            sock.connect(addr)
            return sock
        except OSError as e:
            last = e
            try:
                sock.close()
            except Exception:
                pass
    raise last or OSError("bağlanılamadı")


class _PinnedHTTPConnection(http.client.HTTPConnection):
    def connect(self):
        self.sock = _pinned_socket(self.host, self.port, self.timeout, self.source_address)


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def connect(self):
        sock = _pinned_socket(self.host, self.port, self.timeout, self.source_address)
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)   # sertifika alan adına göre


class _PinnedHTTPHandler(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(_PinnedHTTPConnection, req)


class _PinnedHTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_PinnedHTTPSConnection, req, context=self._context)


def _public_opener(ctx: ssl.SSLContext) -> urllib.request.OpenerDirector:
    """Haberden gelen adresler için açıcı. Sistem vekil sunucusu (proxy) tanımlıysa ad çözümlemesini vekil yapar;
    o durumda bağlantı sabitlenemez, yalnızca adres ve her yönlendirme doğrulanır."""
    proxies = urllib.request.getproxies()
    if proxies.get("http") or proxies.get("https"):
        return urllib.request.build_opener(_PublicOnlyRedirect(), urllib.request.HTTPSHandler(context=ctx))
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), _PinnedHTTPHandler(),
                                       _PinnedHTTPSHandler(context=ctx), _PublicOnlyRedirect())


class HttpClient:
    def __init__(self, timeout: float = 20, tries: int = 2, backoff: float = 2.0):
        self.timeout, self.tries, self.backoff = timeout, tries, backoff
        self.ctx = _ssl_context()
        self._public = _public_opener(self.ctx)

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
    try:
        u = urlparse(url)
        if u.scheme not in ("http", "https") or not u.hostname:
            return False
        resolve_public(u.hostname, u.port or (443 if u.scheme == "https" else 80))
        return True
    except Exception:
        return False
