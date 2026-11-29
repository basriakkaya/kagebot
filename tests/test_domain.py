import time
import unittest

from kagebot.domain import clustering, scoring
from kagebot.domain.rules import analyze
from kagebot.domain.text import clean_text, fold, parse_date, tokens


class TextTests(unittest.TestCase):
    def test_fold_turkish(self):
        self.assertEqual(fold("Veri SIZINTISI İstanbul'da"), "veri sizintisi istanbul'da")

    def test_clean_text_strips_html_and_limits(self):
        self.assertEqual(clean_text("<p>Merhaba&nbsp;<b>dünya</b></p>"), "Merhaba dünya")
        self.assertTrue(clean_text("kelime " * 300, 50).endswith("…"))

    def test_parse_date_rss_and_atom(self):
        self.assertAlmostEqual(parse_date("Sun, 29 Nov 2026 10:00:00 GMT"), parse_date("2026-11-29T10:00:00Z"))
        self.assertIsNone(parse_date("dün"))

    def test_tokens_drop_turkish_suffixes(self):
        # "Xiaomi'den" ve "Türkiye'den" ortak "den" kökünü paylaşmamalı (eski kümeleme hatası)
        self.assertNotIn("den", tokens("Xiaomi'den yeni tablet"))
        self.assertIn("xiaomi", tokens("Xiaomi'den yeni tablet"))


class TidyTests(unittest.TestCase):
    def test_removes_feed_boilerplate(self):
        from kagebot.domain.text import tidy_summary
        self.assertEqual(tidy_summary("Hackers breached the platform, including the FBI. [...]"), "Hackers breached the platform, including the FBI.")
        self.assertEqual(tidy_summary("Flight bookings … More → The post Flight Centre warns appeared first on Help Net Security."),
                         "Flight bookings …")
        self.assertEqual(tidy_summary("Bankaya saldırı yapıldı"), "Bankaya saldırı yapıldı")
        self.assertEqual(tidy_summary("Saldırganlar sisteme girdi, ardından Read more"), "Saldırganlar sisteme girdi, ardından…")
        self.assertEqual(tidy_summary(""), "")


class RuleTests(unittest.TestCase):
    def test_labels_tr_and_en(self):
        a = analyze("Fidye yazılımı çetesi e-Devlet verilerini sızdırdı")
        self.assertIn("FİDYE YAZILIMI", a.labels)
        self.assertIn("VERİ SIZINTISI", a.labels)
        self.assertTrue(a.tr)
        self.assertTrue(a.security_hit)

    def test_product_leak_is_not_data_breach(self):
        a = analyze("Sızıntıya göre yeni Xiaomi tablet iPad mini'ye rakip olacak")
        self.assertNotIn("VERİ SIZINTISI", a.labels)
        self.assertFalse(a.security_hit)

    def test_brands_and_cves(self):
        a = analyze("Microsoft patches CVE-2026-12345 zero-day exploited in the wild; X hesapları hedefte")
        self.assertIn("microsoft", a.brands)
        self.assertIn("x", a.brands)
        self.assertEqual(a.cves, ["CVE-2026-12345"])
        self.assertIn("ZERO-DAY", a.labels)


def _row(i, title, cves=(), w=1.0, published=None):
    return {"id": str(i), "title": title, "tok": tokens(title), "cves": list(cves), "w": w,
            "published": published or time.time()}


class ClusteringTests(unittest.TestCase):
    def test_same_story_merges(self):
        rows = [_row(1, "College Board data breach exposes millions of student records"),
                _row(2, "College Board confirms data breach affecting student records", w=0.9),
                _row(3, "Fortinet patches critical FortiOS flaw")]
        groups = clustering.cluster(rows)
        self.assertEqual(sorted(len(g) for g in groups), [1, 2])

    def test_unrelated_short_titles_do_not_merge(self):
        rows = [_row(1, "Türkiye'den ABD'ye uzanan siber saldırı iddiası"),
                _row(2, "Xiaomi'den iPad mini'ye rakip tablet iddiası")]
        self.assertEqual(len(clustering.cluster(rows)), 2)

    def test_shared_cve_merges(self):
        rows = [_row(1, "Vendor A fixes bug", ["CVE-2026-1"]), _row(2, "Totally different words here", ["CVE-2026-1"])]
        self.assertEqual(len(clustering.cluster(rows)), 1)


class ScoringTests(unittest.TestCase):
    def test_severity_thresholds(self):
        self.assertEqual([scoring.severity(s) for s in (90, 60, 35, 10)], ["KRİTİK", "YÜKSEK", "ORTA", "DÜŞÜK"])

    def test_more_sources_and_fresher_scores_higher(self):
        base = dict(labels=["FİDYE YAZILIMI"], brands=[], cves=[], tr=False, region="world", weight=1.0)
        one = scoring.importance(n_sources=1, age_h=1, **base)
        many = scoring.importance(n_sources=6, age_h=1, **base)
        old = scoring.importance(n_sources=1, age_h=96, **base)
        self.assertGreater(many, one)
        self.assertGreater(one, old)

    def test_technical_only_news_has_low_ig(self):
        tech = scoring.ig_potential(60, ["ZAFİYET", "RCE"], [], False, "world", 1, 1.0)
        brand = scoring.ig_potential(60, ["VERİ SIZINTISI"], ["whatsapp"], False, "world", 1, 1.0)
        self.assertLess(tech, brand)


if __name__ == "__main__":
    unittest.main()
