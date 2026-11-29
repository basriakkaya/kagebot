"""Haber görseli: RSS'ten yakalama, sayfadan og:image bulma, güvenli indirme ve önbellek."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from kagebot.ingest.feeds import parse_feed
from kagebot.ingest.fetcher import normalize
from kagebot.ingest.http import is_public_http_url
from kagebot.services.images import NONE, ImageService, find_meta_image, sniff
from kagebot.storage import ItemRepository

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 64
RSS = b"""<rss xmlns:media="http://search.yahoo.com/mrss/"><channel>
<item><title>A ransomware story</title><link>https://ex.com/a</link><media:content url="https://cdn.ex.com/a.jpg" medium="image"/></item>
<item><title>B breach story</title><link>https://ex.com/b</link><enclosure url="https://cdn.ex.com/b.png" type="image/png"/></item>
<item><title>C hacked story</title><link>https://ex.com/c</link><description>&lt;img src="https://cdn.ex.com/c.webp"&gt; text</description></item>
<item><title>D malware story</title><link>https://ex.com/d</link><media:content url="https://cdn.ex.com/d.mp4" type="video/mp4"/></item>
</channel></rss>"""


class FeedImageTests(unittest.TestCase):
    def test_extracts_media_enclosure_and_inline_img(self):
        items = normalize(parse_feed(RSS), {"name": "T", "url": "https://ex.com/feed", "region": "world"})
        self.assertEqual([i["image"] for i in items],
                         ["https://cdn.ex.com/a.jpg", "https://cdn.ex.com/b.png", "https://cdn.ex.com/c.webp", ""])

    def test_find_meta_image_both_attribute_orders(self):
        a = '<meta property="og:image" content="/img/x.jpg">'
        b = '<meta content="https://ex.com/y.jpg" name="twitter:image">'
        self.assertEqual(find_meta_image(a, "https://ex.com/news/1"), "https://ex.com/img/x.jpg")
        self.assertEqual(find_meta_image(b, "https://ex.com/news/1"), "https://ex.com/y.jpg")
        self.assertEqual(find_meta_image("<html></html>", "https://ex.com"), "")

    def test_sniff_rejects_non_images(self):
        self.assertEqual(sniff(JPEG), "image/jpeg")
        self.assertIsNone(sniff(b"<!doctype html>"))
        self.assertIsNone(sniff(b"<svg xmlns=..."))

    def test_blocks_local_addresses(self):
        for u in ("http://127.0.0.1/x.jpg", "http://localhost/x", "file:///etc/passwd", "http://192.168.1.1/a", "ftp://ex.com/a"):
            self.assertFalse(is_public_http_url(u), u)


class FakeHttp:
    def __init__(self):
        self.calls = []

    def get(self, url, accept="", max_bytes=0, public_only=False):
        self.calls.append(url)
        if url == "https://news.ex.com/story":
            return b'<html><head><meta property="og:image" content="https://cdn.ex.com/og.jpg"></head></html>'
        if url.endswith(".jpg"):
            return JPEG
        raise OSError("yok")


class ImageServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        home = Path(self.tmp.name)
        self.repo = ItemRepository(home / "k.db")
        self.repo.insert_many([{"id": "1", "region": "world", "source": "S", "outlet": "", "title": "t", "link": "https://news.ex.com/story",
                                "summary": "", "published": 1, "fetched": 1}])
        self.http = FakeHttp()
        self.svc = ImageService(self.repo, self.http, home)
        self.public = __import__("kagebot.services.images", fromlist=["x"])
        self._orig = self.public.is_public_http_url
        self.public.is_public_http_url = lambda u: u.startswith("https://")   # testte DNS'e gitme

    def tearDown(self):
        self.public.is_public_http_url = self._orig
        self.tmp.cleanup()

    def item(self, image=""):
        return {"ids": ["1"], "image": image, "links": [{"s": "S", "u": "https://news.ex.com/story"}]}

    def test_discovers_og_image_downloads_and_caches(self):
        data, ctype = self.svc.get(self.item())
        self.assertEqual((data, ctype), (JPEG, "image/jpeg"))
        self.assertEqual(self.repo.recent("world", 0)[0]["image"], "https://cdn.ex.com/og.jpg")
        n = len(self.http.calls)
        self.svc.get(self.item("https://cdn.ex.com/og.jpg"))          # ikinci sefer önbellekten
        self.assertEqual(len(self.http.calls), n)

    def test_marks_none_when_missing(self):
        item = {"ids": ["1"], "image": "", "links": [{"s": "GN", "u": "https://news.google.com/rss/articles/x"}]}
        self.assertIsNone(self.svc.get(item))
        self.assertEqual(self.repo.recent("world", 0)[0]["image"], NONE)
        self.assertIsNone(self.svc.get({**item, "image": NONE}))


class MigrationTests(unittest.TestCase):
    def test_old_database_gets_image_column(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "old.db"
            con = sqlite3.connect(db)
            con.execute("CREATE TABLE items(id TEXT PRIMARY KEY, region TEXT, source TEXT, outlet TEXT, title TEXT, link TEXT,"
                        " summary TEXT, published REAL, fetched REAL, status TEXT DEFAULT 'new', post_json TEXT)")
            con.commit(); con.close()
            ItemRepository(db)
            con = sqlite3.connect(db)
            cols = {r[1] for r in con.execute("PRAGMA table_info(items)")}
            con.close()
            self.assertIn("image", cols)


if __name__ == "__main__":
    unittest.main()
