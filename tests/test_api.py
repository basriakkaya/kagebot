"""Uçtan uca test: sahte ağ ile gerçek sunucu, gerçek SQLite (geçici klasörde)."""
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from kagebot.api.server import create_server
from kagebot.app import App
from kagebot.config import WEB_DIR

FEED = b"""<rss><channel>
<item><title>Ransomware gang leaks Turkcell customer data</title><link>https://ex.com/1</link></item>
<item><title>Zero-day in Chrome actively exploited, Google warns</title><link>https://ex.com/2</link></item>
</channel></rss>"""


class FakeHttp:
    def get(self, url, **kw):
        if "broken" in url:
            raise urllib.error.URLError("offline")
        return FEED

    def get_json(self, url, timeout=5):
        raise urllib.error.URLError("no ollama")

    def post_json(self, url, payload, timeout=180):
        raise urllib.error.URLError("no ollama")


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        home = Path(cls.tmp.name)
        (home / "sources.json").write_text(json.dumps([
            {"name": "Test", "url": "https://ex.com/feed", "region": "world", "weight": 1, "enabled": True},
            {"name": "Bozuk", "url": "https://broken.ex/feed", "region": "tr", "weight": 1, "enabled": True},
        ]), encoding="utf-8")
        cls.app = App(home=home, http=FakeHttp())
        cls.srv = create_server("127.0.0.1", 0, cls.app.router, WEB_DIR)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        assert cls.app.sync.refresh()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.tmp.cleanup()

    def call(self, path, body=None, headers=None):
        h = {"Content-Type": "application/json", "X-KageBot": "1", **(headers or {})}
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode() if body is not None else None,
                                     headers={k: v for k, v in h.items() if v is not None})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def test_news_ranked_and_labeled(self):
        code, data = self.call("/api/news?region=world")
        self.assertEqual(code, 200)
        self.assertEqual(data["total"], 2)
        top = data["items"][0]
        self.assertIn(top["severity"], ("KRİTİK", "YÜKSEK", "ORTA", "DÜŞÜK"))
        self.assertTrue(any(i["tr"] for i in data["items"]))       # Turkcell -> Türkiye bağlantısı

    def test_status_reports_events_and_broken_source(self):
        code, st = self.call("/api/status")
        self.assertEqual(code, 200)
        self.assertFalse(st["source_status"]["Bozuk"]["ok"])
        self.assertTrue(any(e["k"] == "score" for e in st["events"]))

    def test_queue_flow(self):
        _, data = self.call("/api/news?region=world")
        it = data["items"][0]
        self.assertEqual(self.call("/api/status-set", {"ids": it["ids"], "status": "queued"})[0], 200)
        _, q = self.call("/api/queue?status=queued")
        self.assertIn(it["id"], [x["id"] for x in q["items"]])
        self.assertEqual(self.call("/api/status-set", {"ids": it["ids"], "status": "kötü"})[0], 400)

    def test_post_template(self):
        _, data = self.call("/api/news?region=world")
        code, r = self.call("/api/post", {"id": data["items"][0]["id"]})
        self.assertEqual(code, 200)
        self.assertIn("#siberguvenlik", r["post"]["caption"])

    def test_settings_validation(self):
        _, s = self.call("/api/settings", {"refresh_minutes": 1, "ui": "yok-boyle-tema"})
        self.assertEqual(s["refresh_minutes"], 5)
        self.assertNotIn("ui", s)  # tek tema: görünüm ayarı yok

    def test_sources_sanitized(self):
        _, r = self.call("/api/sources", {"sources": [{"name": "ok", "url": "https://a.b"}, {"name": "kötü", "url": "file:///etc/passwd"}]})
        self.assertEqual([s["name"] for s in r["sources"]], ["ok"])
        self.call("/api/sources-reset", {})

    def test_static_and_traversal(self):
        with urllib.request.urlopen(self.base + "/", timeout=5) as r:
            self.assertIn(b"KAGEBOT", r.read())
        with self.assertRaises(urllib.error.HTTPError) as cm:
            urllib.request.urlopen(self.base + "/%2e%2e/%2e%2e/config.py", timeout=5)
        self.assertEqual(cm.exception.code, 404)

    def test_every_get_endpoint_answers_without_server_error(self):
        """Her GET ucu çağrılabilir olmalı (ör. fonksiyon içi yanlış import 500 verir)."""
        for path in ("/api/news?region=world", "/api/queue?status=queued", "/api/status", "/api/sources", "/api/settings",
                     "/api/info", "/api/ai-prompt", "/api/integrations", "/api/cve", "/api/update"):
            code, _ = self.call(path)
            self.assertLess(code, 500, path)

    def test_all_endpoints_registered(self):
        want = {("GET", p) for p in ("/api/news", "/api/queue", "/api/status", "/api/sources", "/api/settings", "/api/info",
                                     "/api/ai-prompt", "/api/image", "/api/integrations", "/api/cve", "/api/update")}
        want |= {("POST", p) for p in ("/api/shutdown", "/api/refresh", "/api/status-set", "/api/post", "/api/post-save",
                                      "/api/sources", "/api/sources-reset", "/api/settings", "/api/ollama-test",
                                      "/api/integrations", "/api/integrations-test", "/api/send", "/api/cve-config",
                                      "/api/cve-scan", "/api/cve-seen", "/api/cve-send", "/api/update-check")}
        self.assertEqual(set(self.app.router._routes), want)

    # ── istek güvenliği ──
    def test_csrf_write_requests_blocked(self):
        """Başka bir siteden gelen yazma istekleri reddedilir (CSRF)."""
        body = {"refresh_minutes": 99}
        self.assertEqual(self.call("/api/settings", body, {"X-KageBot": None})[0], 403)          # başlıksız
        self.assertEqual(self.call("/api/settings", body, {"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.call("/api/settings", body, {"Origin": "http://localhost:3000"})[0], 403)  # başka yerel uygulama
        self.assertEqual(self.call("/api/settings", body, {"Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertEqual(self.call("/api/settings", body, {"Content-Type": "text/plain"})[0], 403)   # "basit" istek
        self.assertNotEqual(self.call("/api/settings")[1].get("refresh_minutes"), 99)
        code, _ = self.call("/api/settings", {"refresh_minutes": 20}, {"Origin": self.base, "Sec-Fetch-Site": "same-origin"})
        self.assertEqual(code, 200)

    def test_rejected_request_does_not_poison_keepalive_connection(self):
        """Reddedilen POST'un okunmayan gövdesi aynı bağlantıdaki sonraki isteği bozmamalı."""
        import http.client
        port = int(self.base.rsplit(":", 1)[1])
        con = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        con.request("POST", "/api/settings", body="{}", headers={"Content-Type": "application/json"})
        r1 = con.getresponse(); r1.read()
        self.assertEqual(r1.status, 403)
        con.close()
        con = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        con.request("POST", "/api/settings", body="{}", headers={"Content-Type": "application/json"})
        con.getresponse().read()
        try:                                      # sunucu bağlantıyı kapattıysa istemci yeniden bağlanır
            con.request("GET", "/api/settings")
            r2 = con.getresponse()
        except (http.client.HTTPException, ConnectionError):
            con.close(); con = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            con.request("GET", "/api/settings"); r2 = con.getresponse()
        self.assertEqual(r2.status, 200)
        con.close()

    def test_dns_rebinding_host_check(self):
        for path in ("/", "/api/news?region=world"):
            req = urllib.request.Request(self.base + path, headers={"Host": "evil.example:1337"})
            with self.assertRaises(urllib.error.HTTPError) as cm:
                urllib.request.urlopen(req, timeout=5)
            self.assertEqual(cm.exception.code, 421)
        req = urllib.request.Request(self.base + "/", headers={"Host": "localhost"})
        with urllib.request.urlopen(req, timeout=5) as r:
            self.assertEqual(r.status, 200)

    def test_security_headers(self):
        with urllib.request.urlopen(self.base + "/", timeout=5) as r:
            h = r.headers
            self.assertIn("frame-ancestors 'none'", h["Content-Security-Policy"])
            self.assertIn("script-src 'self'", h["Content-Security-Policy"])
            self.assertEqual(h["X-Frame-Options"], "DENY")
            self.assertEqual(h["X-Content-Type-Options"], "nosniff")
            self.assertIsNone(h.get("Access-Control-Allow-Origin"))

    def test_bad_value_is_400_not_500(self):
        code, r = self.call("/api/settings", {"refresh_minutes": "abc"})
        self.assertEqual(code, 400)

    def test_sources_reset_restores_defaults(self):
        code, r = self.call("/api/sources-reset", {})
        self.assertEqual(code, 200)
        self.assertGreater(len(r["sources"]), 10)

    def test_manual_refresh_has_cooldown(self):
        code, r = self.call("/api/refresh", {})
        self.assertEqual(code, 200)
        self.assertFalse(r["ok"])            # setUpClass az önce senkron yaptı
        self.assertTrue(r["msg"])

    def test_bad_input(self):
        self.assertEqual(self.call("/api/news?region=mars")[0], 400)
        self.assertEqual(self.call("/api/nope")[0], 404)


if __name__ == "__main__":
    unittest.main()
