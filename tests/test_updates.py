"""Güncelleme denetimi: sürüm karşılaştırma, GitHub yanıtının doğrulanması, önbellek ve CLI."""
import io
import json
import os
import sys
import tempfile
import time
import unittest
import urllib.error
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from kagebot import control  # noqa: E402
from kagebot.config import Paths, SettingsStore  # noqa: E402
from kagebot.services import updates as U  # noqa: E402


def release(tag="v3.3.0", **kw):
    d = {"tag_name": tag, "html_url": f"https://github.com/basriakkaya/kagebot/releases/tag/{tag}",
         "published_at": "2026-12-01T10:00:00Z", "draft": False, "prerelease": False}
    d.update(kw)
    return json.dumps(d).encode()


class Http:
    def __init__(self, body=None, exc=None):
        self.body, self.exc, self.calls = body, exc, []

    def get(self, url, **kw):
        self.calls.append((url, kw))
        if self.exc:
            raise self.exc
        return self.body


class VersionTests(unittest.TestCase):
    def test_compare(self):
        self.assertTrue(U.is_newer("3.10.0", "3.9.9"))
        self.assertTrue(U.is_newer("v3.2.1", "3.2.0"))
        self.assertFalse(U.is_newer("3.2.0", "3.2.0"))
        self.assertFalse(U.is_newer("3.1.9", "3.2.0"))
        self.assertFalse(U.is_newer("latest", "3.2.0"))

    def test_parse_release_rejects_bad_data(self):
        self.assertEqual(U.parse_release(release())["latest"], "3.3.0")
        self.assertIsNone(U.parse_release(b"<html>"))
        self.assertIsNone(U.parse_release(release(tag="<script>")))
        self.assertIsNone(U.parse_release(release(prerelease=True)))
        self.assertIsNone(U.parse_release(release(draft=True)))
        # başka bir siteye işaret eden bağlantı arayüze geçmez
        r = U.parse_release(release(html_url="https://evil.example/x"))
        self.assertEqual(r["url"], U.RELEASE_PREFIX + "latest")


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def svc(self, http, current="3.2.0", settings=None):
        return U.UpdateService(http, self.home / "update.json", settings, current=current)

    def test_new_release_detected_and_cached(self):
        http = Http(release("v3.3.0"))
        s = self.svc(http)
        self.assertFalse(s.status()["available"])
        self.assertTrue(s.due())
        st = s.check()
        self.assertTrue(st["available"])
        self.assertEqual(st["latest"], "3.3.0")
        self.assertEqual(st["command"], "kage guncelle")
        url, kw = http.calls[0]
        self.assertEqual(url, U.API_URL)
        self.assertTrue(kw["public_only"])
        self.assertFalse(s.due())                       # 24 saat dolmadan tekrar sormaz
        self.assertTrue(self.svc(Http(), current="3.3.0").status()["latest"] == "3.3.0")
        self.assertFalse(self.svc(Http(), current="3.3.0").status()["available"])

    def test_network_error_keeps_last_result_and_retries_sooner(self):
        s = self.svc(Http(release("v3.3.0")))
        s.check()
        s.http = Http(exc=urllib.error.URLError("offline"))
        st = s.check()
        self.assertTrue(st["available"])
        self.assertEqual(st["error"], "URLError")
        data = json.loads((self.home / "update.json").read_text())
        data["checked"] = time.time() - U.RETRY - 1
        (self.home / "update.json").write_text(json.dumps(data))
        self.assertTrue(s.due())

    def test_tampered_cache_is_ignored(self):
        (self.home / "update.json").write_text(json.dumps(
            {"latest": "<img src=x>", "url": "javascript:alert(1)", "checked": time.time()}))
        st = self.svc(Http()).status()
        self.assertIsNone(st["latest"])
        self.assertFalse(st["available"])
        self.assertTrue(st["url"].startswith(U.RELEASE_PREFIX))

    def test_can_be_disabled(self):
        settings = SettingsStore(self.home / "settings.json")
        s = self.svc(Http(), settings=settings)
        self.assertTrue(s.enabled())
        settings.update({"update_check": False})
        self.assertFalse(s.enabled())
        settings.update({"update_check": True})
        with mock.patch.dict(os.environ, {"KAGEBOT_NO_UPDATE_CHECK": "1"}):
            self.assertFalse(s.enabled())


class CliTests(unittest.TestCase):
    def test_update_command_aliases(self):
        for w in ("guncelle", "güncelle", "update", "upgrade"):
            self.assertEqual(control.COMMANDS[w], "guncelle")
        self.assertIn("kagebot guncelle", control.HELP)

    def test_source_checkout_is_not_overwritten(self):
        """git klonundan çalışırken kurulum betiği çalıştırılmaz."""
        with tempfile.TemporaryDirectory() as d, mock.patch.object(control, "install_layout", return_value=None), \
                mock.patch.object(control.subprocess, "call") as call, mock.patch.object(control.subprocess, "Popen") as po:
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = control.cmd_update(Paths.at(Path(d)))
            self.assertEqual(rc, 1)
            self.assertIn("git pull", buf.getvalue())
            call.assert_not_called()
            po.assert_not_called()

    def test_posix_update_runs_verified_installer_from_release(self):
        if os.name == "nt":
            self.skipTest("POSIX yolu")
        with tempfile.TemporaryDirectory() as d, mock.patch.object(control, "install_layout", return_value="posix"), \
                mock.patch.object(control.subprocess, "call", return_value=0) as call, \
                mock.patch.object(control.os, "chdir"):
            with redirect_stdout(io.StringIO()):
                rc = control.cmd_update(Paths.at(Path(d)))
            self.assertEqual(rc, 0)
            args, kw = call.call_args
            self.assertIn("releases/latest/download/install.sh", args[0][2])
            self.assertEqual(kw["env"]["KAGEBOT_NO_START"], "1")


if __name__ == "__main__":
    unittest.main()
