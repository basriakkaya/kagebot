"""Telegram / Discord bildirimleri: biçim, ayar doğrulama, tekrar gönderim engeli, otomatik kural, komutlar."""
import json
import tempfile
import time
import unittest
from pathlib import Path

from kagebot.config import IntegrationStore, SettingsStore
from kagebot.services import notify as N
from kagebot.services.notify import NotifyService, discord_news, telegram_news
from kagebot.storage import ItemRepository

N.GAP = {"telegram": 0, "discord": 0}

ITEM = {"id": "a1", "ids": ["a1", "a2"], "region": "world", "title": "Fortinet <FortiOS> zero-day exploited",
        "link": "https://ex.com/a", "summary": "Attackers exploit a critical flaw & more.", "severity": "KRİTİK",
        "score": 88, "sources": ["BleepingComputer", "The Hacker News"], "labels": ["ZERO-DAY", "AKTİF İSTİSMAR"],
        "brands": ["fortinet"], "cves": ["CVE-2026-1234"], "published": time.time() - 600, "status": "new", "tr": False}


class FakeHttp:
    def __init__(self):
        self.calls = []

    def send_json(self, url, payload, timeout=30):
        self.calls.append(("json", url, payload))
        if "api.telegram.org" in url:
            if "/getMe" in url:
                return 200, json.dumps({"ok": True, "result": {"username": "kagetest_bot"}}).encode()
            if "/getUpdates" in url:
                return 200, b'{"ok": true, "result": []}'
            return 200, b'{"ok": true, "result": {}}'
        return 200, b"{}"

    def send_multipart(self, url, fields, files, timeout=60):
        self.calls.append(("multipart", url, fields, {k: (v[0], len(v[1])) for k, v in files.items()}))
        return 200, b'{"ok": true, "result": {}}'


class Ranking:
    def __init__(self, items):
        self.items = items

    def ranked(self, region, days):
        return [i for i in self.items if i["region"] == region]


class Images:
    def get(self, item):
        return b"\x89PNG\r\n\x1a\nfake", "image/png"


class FormatTests(unittest.TestCase):
    def test_telegram_html_is_escaped_and_within_limits(self):
        t = telegram_news(ITEM, "@kagehaber")
        self.assertIn("&lt;FortiOS&gt;", t)
        self.assertIn("<code>CVE-2026-1234</code>", t)
        self.assertIn('<a href="https://ex.com/a">BleepingComputer</a> +1 kaynak', t)
        long = {**ITEM, "summary": "x " * 3000}
        self.assertLessEqual(len(telegram_news(long, "@k", N.TG_CAPTION)), N.TG_CAPTION)

    def test_discord_embed(self):
        e = discord_news(ITEM, "@kagehaber")
        self.assertEqual(e["color"], 0xFF1F3D)
        self.assertEqual(e["url"], "https://ex.com/a")
        self.assertTrue(any(f["name"] == "CVE" for f in e["fields"]))


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = IntegrationStore(Path(self.tmp.name) / "i.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_secrets_are_masked_and_kept(self):
        self.store.update({"telegram": {"token": "123456789:AAbbccddeeffgghhiijjkkllmm", "chat_id": "42"}})
        pub = self.store.public()
        self.assertTrue(pub["telegram"]["token"].startswith(N.__dict__.get("MASK", "••••••")))
        self.assertNotIn("AAbbcc", json.dumps(pub))
        self.store.update({"telegram": {"token": pub["telegram"]["token"]}})   # maskeli değer geri gelirse korunur
        self.assertEqual(self.store.get()["telegram"]["token"], "123456789:AAbbccddeeffgghhiijjkkllmm")

    def test_validation(self):
        with self.assertRaises(ValueError):
            self.store.update({"discord": {"webhook": "https://evil.example/hook"}})
        with self.assertRaises(ValueError):
            self.store.update({"telegram": {"token": "not-a-token"}})
        d = self.store.update({"auto": {"min_severity": "YOK", "regions": ["mars"], "keywords": "fidye, e-devlet ,"}})
        self.assertEqual(d["auto"]["min_severity"], "YÜKSEK")
        self.assertEqual(d["auto"]["regions"], ["world", "tr"])
        self.assertEqual(d["auto"]["keywords"], ["fidye", "e-devlet"])


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        home = Path(self.tmp.name)
        self.store = IntegrationStore(home / "i.json")
        self.store.update({"telegram": {"enabled": True, "token": "123456789:AAbbccddeeffgghhiijjkkllmm", "chat_id": "42"},
                           "discord": {"enabled": True, "webhook": "https://discord.com/api/webhooks/1/abc-DEF"}})
        self.http = FakeHttp()
        self.repo = ItemRepository(home / "db.sqlite")
        self.svc = NotifyService(self.store, self.repo, self.http, SettingsStore(home / "s.json"),
                                 Ranking([ITEM]), Images())

    def tearDown(self):
        self.tmp.cleanup()

    def test_send_once_then_dedupe(self):
        r = self.svc.send_item(ITEM)
        self.assertEqual(r, {"telegram": "ok", "discord": "ok"})
        kinds = [(c[0], "telegram" if "telegram" in c[1] else "discord") for c in self.http.calls]
        self.assertIn(("multipart", "telegram"), kinds)          # görselli gönderim
        self.assertIn(("multipart", "discord"), kinds)
        r2 = self.svc.send_item({**ITEM, "ids": ["a2"]})          # aynı kümenin başka kimliği
        self.assertEqual(set(r2.values()), {"zaten gönderildi"})
        r3 = self.svc.send_item(ITEM, only=["discord"], force=True)
        self.assertEqual(r3, {"discord": "ok"})

    def test_card_png_overrides_news_image(self):
        self.svc.send_item(ITEM, only=["telegram"], card_png=b"\x89PNG" + b"0" * 5000)
        mp = [c for c in self.http.calls if c[0] == "multipart"][0]
        self.assertEqual(mp[3]["photo"][1], 5004)

    def test_auto_rules(self):
        self.store.update({"auto": {"enabled": True, "min_severity": "KRİTİK", "keywords": ["fortinet"]}})
        self.assertEqual(self.svc.auto_after_sync(time.time()), 1)
        self.assertEqual(self.svc.auto_after_sync(time.time()), 0)          # ikinci kez gönderilmez
        rule = self.store.get()["auto"]
        self.assertFalse(self.svc.matches({**ITEM, "severity": "ORTA"}, rule))
        self.assertFalse(self.svc.matches({**ITEM, "title": "Başka bir haber", "summary": "", "brands": [], "cves": []}, rule))

    def test_commands(self):
        self.assertIn("Fortinet", self.svc.command_reply("/son", ""))
        self.assertIn("/kritik", self.svc.command_reply("/yardim", ""))
        self.assertIn("Fortinet", self.svc.command_reply("/ara", "fortios"))
        self.assertIn("çalışıyor", self.svc.command_reply("/durum", ""))

    def test_unauthorized_chat_gets_only_its_id(self):
        tg = N.Telegram(self.http, "123456789:AAbbccddeeffgghhiijjkkllmm")
        self.svc._command(tg, "999", "/son", self.store.get()["telegram"])
        self.assertEqual(self.http.calls, [])                                # yetkisiz: haber yok
        self.svc._command(tg, "999", "/start", self.store.get()["telegram"])
        self.assertIn("999", self.http.calls[-1][2]["text"])

    def test_cve_notification_rules(self):
        cves = [{"id": "CVE-1", "cvss": 9.8, "kev": False, "summary": "x", "vendor": "Fortinet", "severity": "CRITICAL"},
                {"id": "CVE-2", "cvss": 5.0, "kev": True, "summary": "y", "vendor": "Fortinet", "severity": "MEDIUM"},
                {"id": "CVE-3", "cvss": 4.0, "kev": False, "summary": "z", "vendor": "Fortinet", "severity": "MEDIUM"}]
        r = self.svc.send_cves(cves)
        self.assertEqual(set(r), {"CVE-1", "CVE-2"})                         # CVSS ≥ 7 ya da KEV
        self.assertEqual(self.svc.send_cves(cves), {})                       # tekrar gönderilmez


if __name__ == "__main__":
    unittest.main()
