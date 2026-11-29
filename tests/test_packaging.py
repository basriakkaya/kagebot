"""Paket bütünlüğü: GitHub'dan indirilen haliyle uygulamanın açılabildiğini doğrular.

Özellikle git'e girmeyen (ör. .gitignore yüzünden dışlanan) dosyaları yakalamak içindir.
"""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from kagebot.__main__ import self_check
from kagebot.app import App
from kagebot.config import DEFAULT_SOURCES_FILE

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = (
    "kagebot/data/sources.default.json",
    "kagebot/web/index.html",
    "kagebot/web/js/main.js",
    "kagebot/web/assets/logos/full1.png",
    "kagebot/web/assets/topics/genel.jpg",
    "kagebot/web/js/views/cve.js",
    "kagebot/web/js/views/integrations.js",
    "kagebot/data/ai_kurulum.txt",
    "scripts/install.sh",
    "scripts/install.ps1",
)


def git_tracked() -> set:
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        return set(out.split())
    except Exception:
        return set()


class PackagingTests(unittest.TestCase):
    def test_default_sources_exist_and_valid(self):
        data = json.loads(DEFAULT_SOURCES_FILE.read_text(encoding="utf-8"))
        self.assertGreater(len(data), 10)

    def test_required_files_are_tracked_by_git(self):
        tracked = git_tracked()
        if not tracked:
            self.skipTest("git deposu değil")
        for rel in REQUIRED:
            self.assertIn(rel, tracked, f"{rel} git'e eklenmemiş (.gitignore?)")

    def test_fresh_home_first_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = App(home=tmp)
            self.assertTrue((Path(tmp) / "sources.json").is_file())
            self.assertTrue((Path(tmp) / "kagebot.db").is_file())
            self.assertGreater(len(app.sources.all()), 10)

    def test_self_check(self):
        self.assertEqual(self_check(), 0)


if __name__ == "__main__":
    unittest.main()


class DocsTests(unittest.TestCase):
    def test_ai_prompt_matches_docs(self):
        """Uygulamadaki 'Yapay zekâ ile kur' metni docs/AI_KURULUM.md ile aynı kalmalı."""
        import re
        doc = (ROOT / "docs" / "AI_KURULUM.md").read_text(encoding="utf-8")
        block = re.search(r"```text\n(.*?)```", doc, re.S).group(1)
        self.assertEqual(block, (ROOT / "kagebot" / "data" / "ai_kurulum.txt").read_text(encoding="utf-8"))

