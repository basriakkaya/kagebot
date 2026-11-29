"""HTTP sunucusu: JSON API + arayüz dosyaları."""
from __future__ import annotations

import json
import mimetypes
import socketserver
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .. import __version__
from ..log import log
from .router import HttpError, RawResponse, Request, Router

MIME = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
        ".js": "text/javascript; charset=utf-8", ".json": "application/json",
        ".png": "image/png", ".svg": "image/svg+xml", ".ico": "image/x-icon",
        ".webmanifest": "application/manifest+json"}
# Arayüzün kendi isteklerini işaretleyen başlık. Başka bir sitenin tarayıcıdan bu başlıkla istek atabilmesi
# için CORS ön kontrolünden (preflight) geçmesi gerekir; KageBot hiçbir CORS izni vermediği için geçemez.
CLIENT_HEADER = "X-KageBot"
LOOPBACK_NAMES = {"127.0.0.1", "localhost", "::1", "[::1]"}
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
       "connect-src 'self'; font-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'self'; "
       "frame-ancestors 'none'")
MAX_BODY = 24 * 1024 * 1024        # kart PNG'si (base64) Telegram/Discord'a gönderilirken


def make_handler(router: Router, web_dir: Path):
    web_dir = web_dir.resolve()

    class Handler(BaseHTTPRequestHandler):
        server_version = "KageBot/" + __version__
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):  # sessiz
            pass

        def _send(self, status: int, body: bytes, ctype: str, cache: str = "no-store", extra: dict | None = None):
            self.send_response(status)
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Frame-Options", "DENY")                    # başka sitede çerçeveleme yok
            self.send_header("Cross-Origin-Resource-Policy", "same-origin") # başka site <img>/<script> ile okuyamaz
            self.send_header("Cross-Origin-Opener-Policy", "same-origin")
            if ctype.startswith("text/html"):
                self.send_header("Content-Security-Policy", CSP)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _json(self, obj, status: int = 200):
            self._send(status, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def _static(self, path: str):
            rel = "index.html" if path in ("", "/") else urllib.parse.unquote(path.lstrip("/"))
            full = (web_dir / rel).resolve()
            if web_dir not in full.parents and full != web_dir or not full.is_file():
                return self._send(404, b"not found", "text/plain; charset=utf-8")
            ctype = MIME.get(full.suffix.lower()) or mimetypes.guess_type(full.name)[0] or "application/octet-stream"
            self._send(200, full.read_bytes(), ctype, "no-cache")

        # ── istek güvenliği ──
        def _host_ok(self) -> bool:
            """DNS rebinding'e karşı: Host başlığı yalnızca bu sunucunun kendi adı olabilir."""
            host = (self.headers.get("Host") or "").strip().lower()
            if not host:
                return False
            name = host.rsplit(":", 1)[0] if not host.endswith("]") else host
            return name in self.server.allowed_hosts

        def _origin_ok(self) -> bool:
            """CSRF'ye karşı: yazma isteği yalnızca KageBot arayüzünden (aynı köken) gelebilir."""
            if self.headers.get(CLIENT_HEADER) != "1":
                return False
            if (self.headers.get("Sec-Fetch-Site") or "same-origin") not in ("same-origin", "none"):
                return False
            origin = self.headers.get("Origin")
            if origin:
                o = urllib.parse.urlparse(origin)
                if (o.hostname or "").lower() not in self.server.allowed_hosts:
                    return False
                if (o.port or (443 if o.scheme == "https" else 80)) != self.server.server_port:
                    return False                    # aynı bilgisayardaki başka bir uygulama (ör. localhost:3000)
            ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            return ctype in ("", "application/json")

        def _reject(self, status: int, body: bytes, ctype: str):
            """İsteği okumadan reddet: gövde bağlantıda kalırsa aynı bağlantıdaki sonraki istek bozulur,
            bu yüzden bağlantı kapatılır."""
            self.close_connection = True
            self._send(status, body, ctype, extra={"Connection": "close"})

        def _dispatch(self, method: str):
            if not self._host_ok():
                return self._reject(421, "geçersiz Host başlığı".encode(), "text/plain; charset=utf-8")
            u = urllib.parse.urlparse(self.path)
            if method == "POST" and not self._origin_ok():
                return self._reject(403, json.dumps({"error": "izin verilmeyen istek (yalnızca KageBot arayüzünden)"},
                                                    ensure_ascii=False).encode(), "application/json; charset=utf-8")
            if not u.path.startswith("/api/"):
                if method in ("GET", "HEAD"):
                    return self._static(u.path)
                return self._json({"error": "yok"}, 404)
            handler = router.match(method, u.path)
            if not handler:
                return self._json({"error": "uç nokta bulunamadı"}, 404)
            try:
                body = {}
                if method == "POST":
                    n = int(self.headers.get("Content-Length") or 0)
                    if n > MAX_BODY:
                        self.close_connection = True          # okunmayan gövde bağlantıda kalmasın
                        raise HttpError(413, "istek çok büyük")
                    if n:
                        body = json.loads(self.rfile.read(n).decode("utf-8"))
                        if not isinstance(body, dict):
                            raise HttpError(400, "JSON nesnesi bekleniyor")
                req = Request(method, u.path, dict(urllib.parse.parse_qsl(u.query)), body)
                result = handler(req)
                if isinstance(result, RawResponse):
                    self._send(200, result.body, result.content_type, result.cache, result.headers)
                else:
                    self._json(result)
            except HttpError as e:
                self._json({"error": e.message}, e.status)
            except json.JSONDecodeError:
                self._json({"error": "geçersiz JSON"}, 400)
            except (ValueError, TypeError) as e:                      # geçersiz girdi (ör. sayı beklenen alan)
                self._json({"error": f"geçersiz değer: {e}"[:200]}, 400)
            except Exception as e:
                log(method, u.path, "hata:", type(e).__name__, e)
                self._json({"error": "sunucu hatası: " + type(e).__name__}, 500)   # iç ayrıntı sızdırma

        def do_GET(self):
            self._dispatch("GET")

        def do_HEAD(self):
            self._dispatch("HEAD")

        def do_POST(self):
            self._dispatch("POST")

    return Handler


class _Server(ThreadingHTTPServer):
    def server_bind(self):
        # HTTPServer burada socket.getfqdn() ile ters DNS sorgusu yapar; macOS'ta bu saniyelerce,
        # bazen dakikalarca sürer. Yerel bir uygulamada sunucu adına gerek yok.
        socketserver.TCPServer.server_bind(self)
        host, port = self.server_address[:2]
        self.server_name = str(host)
        self.server_port = port


def is_loopback(host: str) -> bool:
    return (host or "").strip("[]").lower() in {"127.0.0.1", "localhost", "::1"}


def create_server(host: str, port: int, router: Router, web_dir: Path) -> ThreadingHTTPServer:
    srv = _Server((host, port), make_handler(router, web_dir))
    # Host başlığında kabul edilen adlar: yerel adlar + (bilerek açıldıysa) bağlanılan adres
    srv.allowed_hosts = set(LOOPBACK_NAMES) | ({host.lower()} if host and host not in ("0.0.0.0", "::") else set())
    srv.daemon_threads = True
    return srv
