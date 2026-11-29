"""kagebot ac / kapat / durum: gerçek bir arka plan süreciyle uçtan uca."""
import io
import os
import socket
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from kagebot import control  # noqa: E402
from kagebot.config import Paths  # noqa: E402


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def quiet(fn, *a, **kw):
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = fn(*a, **kw)
    return rc, buf.getvalue()


class ControlTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = self.tmp.name
        self.paths = Paths.at(Path(self.home))
        self.port = free_port()
        # testte gerçek kaynaklara bağlanılmasın
        Path(self.home, "sources.json").write_text("[]", encoding="utf-8")
        os.environ["KAGEBOT_TRACE"] = "6"

    def tearDown(self):
        quiet(control.cmd_stop, self.paths, quiet=True)
        import shutil
        import time
        for _ in range(20):  # Windows dosyayı süreç bittikten kısa süre sonra bırakır
            shutil.rmtree(self.home, ignore_errors=True)
            if not os.path.exists(self.home):
                break
            time.sleep(0.25)

    def test_status_when_closed(self):
        rc, out = quiet(control.cmd_status, self.paths)
        self.assertEqual(rc, 3)
        self.assertIn("kapalı", out)

    def test_start_status_stop_cycle(self):
        rc, out = quiet(control.cmd_start, self.paths, self.home, "127.0.0.1", self.port, browser=False)
        self.assertEqual(rc, 0, out)
        rec = control.read_run(self.paths)
        self.assertTrue(rec and rec["port"] == self.port)

        rc, out = quiet(control.cmd_status, self.paths)
        self.assertEqual(rc, 0)
        self.assertIn("ÇALIŞIYOR", out)

        # ikinci 'ac' yeni süreç açmaz
        rc, out = quiet(control.cmd_start, self.paths, self.home, "127.0.0.1", self.port, browser=False)
        self.assertIn("zaten açık", out)
        self.assertEqual(control.read_run(self.paths)["pid"], rec["pid"])

        # anahtarsız kapatma isteği reddedilir
        self.assertIsNone(control._request(f"http://127.0.0.1:{self.port}/api/shutdown", {"token": "yanlis"}))
        self.assertTrue(control.running(self.paths)[1])

        rc, out = quiet(control.cmd_stop, self.paths)
        self.assertEqual(rc, 0, out)
        self.assertFalse(control._pid_alive(rec["pid"]))
        self.assertIsNone(control.read_run(self.paths))

    def test_stale_run_file_is_cleared(self):
        control.run_path(self.paths).write_text(
            '{"pid": 999999, "host": "127.0.0.1", "port": %d, "token": "x"}' % self.port, encoding="utf-8")
        self.assertEqual(control.running(self.paths), (None, None))
        self.assertFalse(control.run_path(self.paths).exists())

    def test_help_lists_all_commands(self):
        rc, out = quiet(control.dispatch, "help", self.home, None, None, False)
        self.assertEqual(rc, 0)
        for word in ("kagebot ac", "kagebot kapat", "kagebot durum", "kagebot yeniden", "kagebot log", "kage "):
            self.assertIn(word, out)
        self.assertNotIn("\033[", out)  # terminal değilse renk kodu yok

    def test_unknown_command_is_friendly(self):
        import subprocess
        r = subprocess.run([sys.executable, "-m", "kagebot", "foo"], cwd=str(ROOT), capture_output=True,
                           text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 2)
        self.assertIn("kagebot help", r.stdout + r.stderr)

    def test_command_aliases(self):
        for word, want in (("aç", "ac"), ("start", "ac"), ("stop", "kapat"), ("status", "durum"),
                           ("restart", "yeniden"), ("help", "yardim"), ("yardım", "yardim")):
            self.assertEqual(control.COMMANDS[word], want)


if __name__ == "__main__":
    unittest.main()
