"""Güvenlik: SSRF yönlendirme engeli, XML entity reddi, javascript: bağlantıları, gizli dosya izinleri,
yerel ağa açılma engeli."""
import os
import stat
import tempfile
import unittest
from pathlib import Path

from kagebot.api.server import is_loopback
from kagebot.config import IntegrationStore, private_write
from kagebot.ingest.feeds import parse_feed, safe_xml
from kagebot.ingest.fetcher import normalize
from kagebot.ingest.http import BlockedURL, HttpClient, _PublicOnlyRedirect, is_public_http_url

BOMB = b"""<?xml version="1.0"?><!DOCTYPE lolz [<!ENTITY lol "lol"><!ENTITY lol2 "&lol;&lol;&lol;&lol;">]>
<rss><channel><item><title>&lol2;</title></item></channel></rss>"""


class SsrfTests(unittest.TestCase):
    def test_local_targets_rejected(self):
        for u in ("http://127.0.0.1/", "http://localhost:1337/api/settings", "http://169.254.169.254/latest/meta-data",
                  "http://10.0.0.5/", "http://192.168.1.1/", "http://[::1]/", "file:///etc/passwd", "gopher://x"):
            self.assertFalse(is_public_http_url(u), u)

    def test_redirect_to_local_is_blocked(self):
        h = _PublicOnlyRedirect()
        with self.assertRaises(BlockedURL):
            h.redirect_request(None, None, 302, "Found", {}, "http://169.254.169.254/latest/meta-data")
        with self.assertRaises(BlockedURL):
            h.redirect_request(None, None, 301, "Moved", {}, "http://127.0.0.1:1337/api/integrations")

    def test_public_only_get_refuses_local_url(self):
        with self.assertRaises(BlockedURL):
            HttpClient(tries=1).get("http://127.0.0.1:9/x", public_only=True)


class ParsingTests(unittest.TestCase):
    def test_xml_entities_rejected(self):
        with self.assertRaises(ValueError):
            safe_xml(BOMB)
        with self.assertRaises(ValueError):
            parse_feed(BOMB)

    def test_non_http_links_dropped(self):
        rss = b"""<rss><channel>
          <item><title>Ransomware hits bank systems today</title><link>javascript:alert(document.cookie)</link></item>
          <item><title>Data breach exposes million records</title><link>https://ex.com/ok</link></item>
        </channel></rss>"""
        items = normalize(parse_feed(rss), {"name": "T", "url": "https://ex.com/feed", "region": "world"})
        links = {i["title"][:4]: i["link"] for i in items}
        self.assertEqual(links.get("Rans"), "")
        self.assertEqual(links.get("Data"), "https://ex.com/ok")


class SecretsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    @unittest.skipIf(os.name == "nt", "POSIX izinleri")
    def test_secret_files_are_private(self):
        p = Path(self.tmp.name) / "s.json"
        private_write(p, "{}")
        self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o600)
        store = IntegrationStore(Path(self.tmp.name) / "integrations.json")
        store.update({"telegram": {"token": "123456789:AAbbccddeeffgghhiijjkkllmm"}})
        self.assertEqual(stat.S_IMODE((Path(self.tmp.name) / "integrations.json").stat().st_mode), 0o600)

    def test_loopback_detection(self):
        for h in ("127.0.0.1", "localhost", "::1", "[::1]"):
            self.assertTrue(is_loopback(h), h)
        for h in ("0.0.0.0", "192.168.1.10", "::", "example.com"):
            self.assertFalse(is_loopback(h), h)


if __name__ == "__main__":
    unittest.main()
