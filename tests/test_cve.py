"""CVE takibi: NVD kaydını çözme, firma eşleştirme, kayıt/güncelleme, KEV, izleme listesi."""
import json
import tempfile
import unittest
from pathlib import Path

from kagebot.services import cve as C
from kagebot.services.cve import CveService, match_watch, parse_nvd

C.GAP_NOKEY = C.GAP_KEY = 0

NVD_VULN = {"cve": {
    "id": "CVE-2026-0001", "published": "2026-11-20T10:00:00.000", "lastModified": "2026-11-21T10:00:00.000",
    "vulnStatus": "Analyzed",
    "descriptions": [{"lang": "en", "value": "Heap overflow in FortiOS SSL-VPN allows RCE."}],
    "affected": [{"affectedData": [{"vendor": "Fortinet", "product": "FortiOS"}]}],
    "metrics": {"cvssMetricV31": [{"type": "Primary", "cvssData": {"baseScore": 9.8, "baseSeverity": "CRITICAL",
                                                                   "vectorString": "CVSS:3.1/AV:N"}}]},
    "weaknesses": [{"description": [{"value": "CWE-122"}]}],
    "configurations": [{"nodes": [{"cpeMatch": [{"vulnerable": True, "criteria": "cpe:2.3:o:fortinet:fortios:7.4:*:*:*:*:*:*:*"}]}]}],
    "references": [{"url": "https://fortiguard.com/psirt/1"}],
    "cisaExploitAdd": "2026-11-22",
}}
OTHER = {"cve": {"id": "CVE-2026-0002", "published": "2026-11-20T10:00:00.000", "lastModified": "2026-11-20T10:00:00.000",
                 "descriptions": [{"lang": "en", "value": "Plugin with Fortinet integration XSS."}],
                 "affected": [{"affectedData": [{"vendor": "acme", "product": "fortinet-sso-plugin"}]}], "metrics": {}}}


class FakeHttp:
    def __init__(self, vulns):
        self.vulns, self.calls = vulns, []

    def send(self, url, data=None, headers=None, timeout=30, method=None):
        self.calls.append(url)
        return 200, json.dumps({"totalResults": len(self.vulns), "vulnerabilities": self.vulns}).encode()

    def get(self, url, accept="", max_bytes=0, public_only=False):
        if "cisa.gov" in url:
            return json.dumps({"vulnerabilities": [{"cveID": "CVE-2025-9999", "vendorProject": "Fortinet", "product": "FortiWeb",
                                                    "dateAdded": "2099-01-01", "shortDescription": "old but in KEV",
                                                    "knownRansomwareCampaignUse": "Known"}]}).encode()
        if "first.org" in url:
            return b'{"data":[{"cve":"CVE-2026-0001","epss":"0.91","percentile":"0.99"}]}'
        raise OSError("yok")


class ParseTests(unittest.TestCase):
    def test_parse(self):
        r = parse_nvd(NVD_VULN)
        self.assertEqual((r["cvss"], r["severity"], r["kev"]), (9.8, "CRITICAL", 1))
        self.assertIn(("Fortinet", "FortiOS"), r["pairs"])
        self.assertIn(("fortinet", "fortios"), r["pairs"])
        self.assertEqual(r["cwe"], "CWE-122")

    def test_match_vendor_not_third_party(self):
        self.assertTrue(match_watch("Fortinet", parse_nvd(NVD_VULN)))
        self.assertTrue(match_watch("fortinet fortios", parse_nvd(NVD_VULN)))
        self.assertFalse(match_watch("Fortinet", parse_nvd(OTHER)))
        self.assertFalse(match_watch("Cisco", parse_nvd(NVD_VULN)))


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        home = Path(self.tmp.name)
        self.http = FakeHttp([NVD_VULN, OTHER])
        self.svc = CveService(home / "db.sqlite", home / "w.json", self.http)

    def tearDown(self):
        self.tmp.cleanup()

    def test_watchlist_dedupes_and_validates(self):
        cfg = self.svc.update_config({"items": [{"term": "Fortinet"}, {"term": " fortinet "}, {"term": "x"}], "days": 999})
        self.assertEqual([w["term"] for w in cfg["items"]], ["Fortinet"])
        self.assertEqual(cfg["days"], C.MAX_WINDOW_DAYS)
        self.assertNotIn("nvd_key", cfg)

    def test_scan_store_kev_epss_and_incremental(self):
        self.svc.update_config({"items": [{"term": "Fortinet"}], "days": 30})
        st = self.svc.scan()
        self.assertEqual(st["new"], 1)                          # üçüncü taraf eklenti alınmadı
        rows = self.svc.list(days=365)
        ids = {r["id"] for r in rows}
        self.assertIn("CVE-2026-0001", ids)
        self.assertIn("CVE-2025-9999", ids)                     # izlenen firmaya ait KEV kaydı
        main = next(r for r in rows if r["id"] == "CVE-2026-0001")
        self.assertTrue(main["kev"])
        self.assertAlmostEqual(main["epss"], 0.91)
        self.assertIn("pubStartDate", self.http.calls[0])
        self.assertEqual(self.svc.scan()["new"], 0)              # ikinci tarama: tekrar eklemez
        self.assertIn("lastModStartDate", self.http.calls[-1])   # ve yalnızca değişenleri ister
        self.svc.mark_seen()
        self.assertEqual(self.svc.stats()["unseen"], 0)

    def test_filters(self):
        self.svc.update_config({"items": [{"term": "Fortinet"}]})
        self.svc.scan()
        self.assertEqual(len(self.svc.list(days=365, min_cvss=9)), 2)     # 9.8 + KEV (puansız)
        self.assertEqual([r["id"] for r in self.svc.list(days=365, q="SSL-VPN")], ["CVE-2026-0001"])


if __name__ == "__main__":
    unittest.main()
