import unittest

from kagebot.ingest.feeds import parse_feed
from kagebot.ingest.fetcher import normalize

RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel>
<item><title>Ransomware hits hospital</title><link>https://ex.com/a</link>
<description>&lt;p&gt;Details &amp; more&lt;/p&gt;</description><pubDate>Sun, 29 Nov 2026 10:00:00 GMT</pubDate></item>
<item><title>New phone launched</title><link>https://ex.com/b</link></item>
</channel></rss><script>junk()</script>"""

ATOM = b"""<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom">
<entry><title>Zero-day in browser</title><link rel="alternate" href="https://ex.com/z"/>
<summary>Exploited</summary><updated>2026-11-29T09:00:00Z</updated></entry></feed>"""


class FeedTests(unittest.TestCase):
    def test_rss_with_trailing_junk(self):
        items = parse_feed(RSS)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["link"], "https://ex.com/a")

    def test_atom(self):
        items = parse_feed(ATOM)
        self.assertEqual(items[0]["link"], "https://ex.com/z")
        self.assertEqual(items[0]["date"], "2026-11-29T09:00:00Z")

    def test_unescaped_ampersand(self):
        raw = b"<rss><channel><item><title>A & B hacked</title></item></channel></rss>"
        self.assertEqual(parse_feed(raw)[0]["title"], "A & B hacked")


class NormalizeTests(unittest.TestCase):
    def test_filter_keeps_only_security(self):
        src = {"name": "Tech", "url": "https://ex.com/feed", "region": "tr", "filter": True}
        items = normalize(parse_feed(RSS), src)
        self.assertEqual([i["title"] for i in items], ["Ransomware hits hospital"])
        self.assertEqual(items[0]["summary"], "Details & more")
        self.assertEqual(items[0]["region"], "tr")

    def test_google_news_title_split(self):
        src = {"name": "GN", "url": "https://news.google.com/rss/search?q=x", "region": "tr"}
        entries = [{"title": "Bankaya siber saldırı - Haber Sitesi", "link": "https://n.g/1"}]
        it = normalize(entries, src)[0]
        self.assertEqual((it["title"], it["outlet"], it["summary"]), ("Bankaya siber saldırı", "Haber Sitesi", ""))


if __name__ == "__main__":
    unittest.main()
