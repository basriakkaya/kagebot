import json
import tempfile
import unittest
from pathlib import Path

from kagebot.app import App

FEED = b"""<rss><channel>
<item><title>Fresh ransomware attack</title><link>https://ex.com/new</link></item>
<item><title>Ancient breach story</title><link>https://ex.com/old</link><pubDate>Mon, 06 Jan 2020 10:00:00 GMT</pubDate></item>
</channel></rss>"""


class Http:
    def get(self, url, **kw):
        return FEED


class SyncTests(unittest.TestCase):
    def test_expired_items_are_not_counted_as_new(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "sources.json").write_text(json.dumps([{"name": "T", "url": "https://ex.com/f", "region": "world"}]))
            app = App(home=tmp, http=Http())
            self.assertTrue(app.sync.refresh())
            self.assertEqual(sum(app.repo.counts_by_region().values()), 1)
            self.assertTrue(any("+1 yeni haber" in e["msg"] for e in app.state.snapshot()["events"]))
            app.sync.refresh()                                   # ikinci senkron: hiçbir şey "yeni" değil
            self.assertTrue(any("+0 yeni haber" in e["msg"] for e in app.state.snapshot()["events"]))


if __name__ == "__main__":
    unittest.main()
