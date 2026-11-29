"""Gizli bilgi kasası: işletim sistemi kasası gidiş-dönüş, düz metinden taşıma, dosyada iz kalmaması."""
import json
import os
import stat
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest import mock

from kagebot.config import IntegrationStore
from kagebot.services.cve import CveService
from kagebot.storage.secret_store import SecretStore

TOKEN = "123456789:AAsecretTOKENvalue_for_tests_only"
HOOK = "https://discord.com/api/webhooks/123/abcDEF-secret"


class FileBackendTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = mock.patch.dict(os.environ, {"KAGEBOT_SECRET_BACKEND": "file"})
        self.env.start()
        self.home = Path(self.tmp.name)
        self.secrets = SecretStore(self.home)

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def test_roundtrip_and_delete(self):
        self.secrets.set("a.b", "değer")
        self.assertEqual(self.secrets.get("a.b"), "değer")
        self.secrets.set("a.b", "")
        self.assertEqual(self.secrets.get("a.b"), "")
        self.assertFalse(self.secrets.encrypted)

    @unittest.skipIf(os.name == "nt", "POSIX izinleri")
    def test_file_is_private(self):
        self.secrets.set("x", "y")
        self.assertEqual(stat.S_IMODE((self.home / "secrets.json").stat().st_mode), 0o600)

    def test_integrations_migrate_plaintext_out_of_settings_file(self):
        f = self.home / "integrations.json"
        f.write_text(json.dumps({"telegram": {"enabled": True, "token": TOKEN, "chat_id": "42"},
                                 "discord": {"webhook": HOOK}}), encoding="utf-8")
        store = IntegrationStore(f, self.secrets)
        cfg = store.get()
        self.assertEqual(cfg["telegram"]["token"], TOKEN)
        self.assertEqual(cfg["discord"]["webhook"], HOOK)
        on_disk = f.read_text(encoding="utf-8")
        self.assertNotIn("AAsecret", on_disk)           # ayar dosyasında iz kalmadı
        self.assertNotIn("abcDEF", on_disk)
        self.assertEqual(self.secrets.get("telegram.token"), TOKEN)
        store.update({"telegram": {"token": ""}})      # silme
        self.assertEqual(store.get()["telegram"]["token"], "")

    def test_nvd_key_migrates(self):
        w = self.home / "w.json"
        w.write_text(json.dumps({"items": [], "nvd_key": "nvd-secret-key"}), encoding="utf-8")
        svc = CveService(self.home / "db.sqlite", w, http=None, secrets=self.secrets)
        self.assertEqual(svc.config()["nvd_key"], "nvd-secret-key")
        self.assertNotIn("nvd-secret-key", w.read_text(encoding="utf-8"))
        self.assertTrue(svc.public_config()["nvd_key_set"])
        self.assertNotIn("nvd_key", svc.public_config())


class PlatformBackendTests(unittest.TestCase):
    """Bu bilgisayardaki gerçek kasa (Windows DPAPI / macOS Anahtar Zinciri / Linux Secret Service)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        env = {k: v for k, v in os.environ.items() if k != "KAGEBOT_SECRET_BACKEND"}
        self.env = mock.patch.dict(os.environ, env, clear=True)
        self.env.start()
        self.secrets = SecretStore(Path(self.tmp.name))

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def test_os_vault_roundtrip(self):
        if os.name == "nt":
            self.assertEqual(self.secrets.backend, "dpapi")   # Windows'ta her zaman olmalı
        if self.secrets.backend == "file":
            self.skipTest("bu sistemde işletim sistemi kasası yok (dosya yedeği kullanılıyor)")
        name = "test." + uuid.uuid4().hex[:8]
        try:
            self.secrets.set(name, TOKEN)
            self.assertEqual(self.secrets.get(name), TOKEN)
            raw = (Path(self.tmp.name) / "secrets.json")
            if raw.exists():
                self.assertNotIn("AAsecret", raw.read_text(encoding="utf-8"))   # diskte şifreli
            self.assertTrue(self.secrets.encrypted)
        finally:
            self.secrets.delete(name)
        self.assertEqual(self.secrets.get(name), "")


if __name__ == "__main__":
    unittest.main()
