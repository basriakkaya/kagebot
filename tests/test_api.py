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

    def call(self, path, body=None):
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json"})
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
