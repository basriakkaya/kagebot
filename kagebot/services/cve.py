"""
CVE takibi: yalnızca izleme listesindeki firma/ürünlerin CVE'leri.

Kaynaklar (hepsi resmi ve herkese açık; hesap gerekmez):
  · NVD API 2.0        — CVE kaydı, CVSS, etkilenen firma/ürün (CNA "affected" + CPE), referanslar
  · CISA KEV kataloğu  — "aktif olarak istismar ediliyor" işareti (günde bir indirilir)
  · FIRST EPSS         — önümüzdeki 30 günde istismar olasılığı

Tarama:  ilk taramada son N gün (varsayılan 30), sonrakilerde yalnızca son taramadan beri
değişenler (lastMod penceresi) alınır. NVD anahtarsız 30 sn'de 5 istek kabul eder; istekler arası
beklenir. İsteğe bağlı NVD API anahtarı (ücretsiz) ile ~10 kat hızlı.
"""
from __future__ import annotations

import json
import re
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

from ..config import JsonFile
from ..domain.text import fold
from ..ingest.http import HttpClient
from ..log import log

NVD = "https://services.nvd.nist.gov/rest/json/cves/2.0"
KEV = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
EPSS = "https://api.first.org/data/v1/epss"
PAGE = 2000
MAX_WINDOW_DAYS = 119                      # NVD tarih aralığı en fazla 120 gün
GAP_NOKEY, GAP_KEY = 6.5, 0.8              # NVD hız sınırı (istekler arası saniye)
SCAN_EVERY = 2 * 3600

POPULAR = ["Microsoft", "Google", "Apple", "Cisco", "Fortinet", "Palo Alto Networks", "Ivanti", "VMware",
           "Citrix", "Atlassian", "Oracle", "SAP", "Adobe", "Linux Kernel", "Apache", "WordPress",
           "Mozilla", "SonicWall", "Juniper", "Zyxel", "Check Point", "F5", "Veeam", "GitLab"]

DEFAULT_WATCH = {"items": [], "days": 30, "nvd_key": "", "last_scan": 0, "cursor": {}}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS cves(
    id TEXT PRIMARY KEY, watch TEXT, vendor TEXT, products TEXT,
    published REAL, modified REAL, cvss REAL, severity TEXT, vector TEXT,
    summary TEXT, cwe TEXT, refs TEXT,
    kev INTEGER DEFAULT 0, kev_date TEXT, ransomware INTEGER DEFAULT 0,
    epss REAL, epss_pct REAL,
    first_seen REAL, seen INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_cve_pub ON cves(published);
"""


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000")


def _ts(s: str | None) -> float:
    if not s:
        return 0.0
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")[:26]).replace(tzinfo=timezone.utc).timestamp()
    except ValueError:
        return 0.0


def _norm(s: str) -> str:
    return re.sub(r"[\s_\-./]+", " ", fold(s or "")).strip()


def _uniq(names) -> list[str]:
    """Büyük/küçük harf ve alt çizgi farkını yok sayarak tekilleştir (CNA yazımı tercih edilir)."""
    out: dict[str, str] = {}
    for n in names:
        if not n:
            continue
        k = _norm(n)
        if k not in out or (out[k].islower() and not n.islower()):
            out[k] = n
    return sorted(out.values(), key=str.lower)


def parse_nvd(vuln: dict) -> dict:
    """NVD 2.0 kaydını sade bir sözlüğe çevirir."""
    c = vuln.get("cve", vuln)
    desc = next((d["value"] for d in c.get("descriptions", []) if d.get("lang") == "en"), "")
    score, sev, vector = None, "", ""
    m = c.get("metrics", {})
    for key in ("cvssMetricV40", "cvssMetricV31", "cvssMetricV30", "cvssMetricV2"):
        rows = m.get(key) or []
        if rows:
            row = next((r for r in rows if r.get("type") == "Primary"), rows[0])
            d = row.get("cvssData", {})
            score, vector = d.get("baseScore"), d.get("vectorString", "")
            sev = d.get("baseSeverity") or row.get("baseSeverity") or ""
            break
    pairs = set()                           # (vendor, product)
    for a in c.get("affected", []) or []:
        for x in a.get("affectedData", []) or []:
            pairs.add((x.get("vendor") or "", x.get("product") or ""))
    for cfg in c.get("configurations", []) or []:
        for node in cfg.get("nodes", []) or []:
            for cm in node.get("cpeMatch", []) or []:
                parts = (cm.get("criteria") or "").split(":")
                if len(parts) > 4 and cm.get("vulnerable", True):
                    pairs.add((parts[3].replace("_", " "), parts[4].replace("_", " ")))
    cwe = sorted({d["value"] for w in c.get("weaknesses", []) or [] for d in w.get("description", [])
                  if d.get("value", "").startswith("CWE-")})
    refs = [r["url"] for r in c.get("references", []) or []][:8]
    return {
        "id": c.get("id"), "published": _ts(c.get("published")), "modified": _ts(c.get("lastModified")),
        "cvss": score, "severity": (sev or "").upper(), "vector": vector, "summary": desc,
        "pairs": sorted(pairs), "cwe": ",".join(cwe), "refs": refs,
        "kev": 1 if c.get("cisaExploitAdd") else 0, "kev_date": c.get("cisaExploitAdd") or "",
        "status": c.get("vulnStatus", ""),
    }


_UNKNOWN = {"", "unknown", "n a", "na", "none", "-"}


def match_watch(term: str, rec: dict) -> bool:
    """İzleme terimi (ör. 'Fortinet', 'Cisco IOS XE') bu CVE'yi kapsıyor mu?

    · Tek kelime (firma adı): etkilenen firma alanına bakılır — adında "Microsoft" geçen
      üçüncü taraf eklentiler Microsoft CVE'si sayılmaz.
    · Çok kelime (firma + ürün): firma ve ürün birlikte aranır.
    · Firma/ürün bilgisi yoksa (çok yeni kayıt): açıklamaya bakılır."""
    words = _norm(term).split()
    if not words:
        return False
    pairs = [(_norm(v), _norm(p)) for v, p in rec.get("pairs", [])]
    known = [(v, p) for v, p in pairs if v not in _UNKNOWN]

    def has(hay: str) -> bool:
        hay = f" {hay} "
        return all(f" {w} " in hay or (len(w) > 3 and w in hay) for w in words)

    if len(words) == 1 and known:
        return any(has(v) for v, _ in known)
    if pairs:
        return any(has(v + " " + p) for v, p in pairs if v not in _UNKNOWN or len(words) > 1)
    hay = " " + _norm(rec.get("summary", "")) + " "
    return all(f" {w} " in hay for w in words)


class CveService:
    def __init__(self, db_path: Path, watch_path: Path, http: HttpClient, state=None):
        self.db, self.http, self.state = str(db_path), http, state
        self.file = JsonFile(watch_path)
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self.scanning = False
        self.progress = ""
        self.last_error = ""
        self.notify = None                        # NotifyService, App bağlar
        self._kev: dict[str, dict] = {}
        self._kev_at = 0.0
        with self._conn() as con:
            con.executescript(_SCHEMA)

    @contextmanager
    def _conn(self):
        con = sqlite3.connect(self.db, timeout=30)
        con.row_factory = sqlite3.Row
        try:
            with con:
                yield con
        finally:
            con.close()

    # ── izleme listesi ──
    def config(self) -> dict:
        d = {**DEFAULT_WATCH, **self.file.read({})}
        d["items"] = [w for w in d["items"] if isinstance(w, dict) and w.get("term")]
        return d

    def public_config(self) -> dict:
        d = self.config()
        key = d.pop("nvd_key", "")
        d.pop("cursor", None)
        return {**d, "nvd_key_set": bool(key), "popular": POPULAR, "scanning": self.scanning,
                "progress": self.progress, "error": self.last_error}

    def update_config(self, patch: dict) -> dict:
        d = self.config()
        if "items" in patch:
            seen, items = set(), []
            for w in patch["items"]:
                term = re.sub(r"\s+", " ", str(w.get("term") if isinstance(w, dict) else w)).strip()[:60]
                if len(term) >= 2 and _norm(term) not in seen:
                    seen.add(_norm(term))
                    items.append({"term": term, "enabled": bool(w.get("enabled", True)) if isinstance(w, dict) else True})
            # yeni eklenen terim için ilk tarama baştan yapılsın
            d["cursor"] = {k: v for k, v in d.get("cursor", {}).items() if k in seen}
            d["items"] = items[:60]
            self.prune(d["items"])
        if "days" in patch:
            d["days"] = max(1, min(MAX_WINDOW_DAYS, int(patch["days"])))
        if "nvd_key" in patch and not str(patch["nvd_key"]).startswith("•"):
            d["nvd_key"] = str(patch["nvd_key"]).strip()[:80]
        self.file.write(d)
        return self.public_config()

    # ── tarama ──
    def _nvd(self, params: dict, key: str) -> dict:
        headers = {"apiKey": key} if key else {}
        for attempt in range(4):
            code, body = self.http.send(NVD + "?" + urlencode(params), headers=headers, timeout=90)
            if code == 200:
                return json.loads(body)
            if code in (403, 429, 503):           # hız sınırı / geçici: bekle ve tekrar dene
                time.sleep((GAP_KEY if key else GAP_NOKEY) * (attempt + 2))
                continue
            raise RuntimeError(f"NVD HTTP {code}")
        raise RuntimeError("NVD yanıt vermiyor (hız sınırı). Biraz sonra tekrar dene ya da ücretsiz NVD API anahtarı gir.")

    def _load_kev(self) -> None:
        if time.time() - self._kev_at < 12 * 3600 and self._kev:
            return
        try:
            data = json.loads(self.http.get(KEV, accept="application/json", max_bytes=30 * 1024 * 1024))
            self._kev = {v["cveID"]: v for v in data.get("vulnerabilities", [])}
            self._kev_at = time.time()
        except Exception as e:
            log("CISA KEV alınamadı:", type(e).__name__)

    def _epss(self, ids: list[str]) -> dict[str, tuple[float, float]]:
        out = {}
        for i in range(0, len(ids), 100):
            chunk = ids[i:i + 100]
            try:
                j = json.loads(self.http.get(EPSS + "?cve=" + ",".join(chunk), accept="application/json"))
                for r in j.get("data", []):
                    out[r["cve"]] = (float(r["epss"]), float(r["percentile"]))
            except Exception as e:
                log("EPSS alınamadı:", type(e).__name__)
        return out

    def scan(self) -> dict:
        """İzleme listesindeki her terim için NVD'yi tarar. Dönüş: {new, updated, errors}"""
        if not self._lock.acquire(blocking=False):
            return {"busy": True}
        self.scanning, self.last_error = True, ""
        stats = {"new": 0, "updated": 0, "errors": 0}
        new_ids: list[str] = []
        try:
            cfg = self.config()
            items = [w for w in cfg["items"] if w.get("enabled", True)]
            if not items:
                return stats
            key, gap = cfg.get("nvd_key", ""), (GAP_KEY if cfg.get("nvd_key") else GAP_NOKEY)
            self._load_kev()
            now = time.time()
            cursor = dict(cfg.get("cursor", {}))
            for n, w in enumerate(items, 1):
                term = w["term"]
                self.progress = f"{n}/{len(items)} · {term}"
                start = cursor.get(_norm(term))
                if start:                                   # sonraki taramalar: son taramadan beri değişenler
                    params = {"lastModStartDate": _iso(start - 3600), "lastModEndDate": _iso(now)}
                else:                                       # ilk tarama: son N gün yayımlananlar
                    params = {"pubStartDate": _iso(now - cfg["days"] * 86400), "pubEndDate": _iso(now)}
                if now - (start or now - cfg["days"] * 86400) > MAX_WINDOW_DAYS * 86400:
                    params = {"pubStartDate": _iso(now - MAX_WINDOW_DAYS * 86400), "pubEndDate": _iso(now)}
                params.update(keywordSearch=term, resultsPerPage=PAGE)
                try:
                    idx = 0
                    while True:
                        params["startIndex"] = idx
                        data = self._nvd(params, key)
                        recs = [parse_nvd(v) for v in data.get("vulnerabilities", [])]
                        n_new, n_upd, ids = self._store([r for r in recs if match_watch(term, r)], term)
                        stats["new"] += n_new
                        stats["updated"] += n_upd
                        new_ids += ids
                        idx += len(recs)
                        time.sleep(gap)
                        if idx >= data.get("totalResults", 0) or not recs:
                            break
                    cursor[_norm(term)] = now
                except Exception as e:
                    stats["errors"] += 1
                    self.last_error = f"{term}: {e}"
                    log("CVE taraması:", term, e)
            self.prune(cfg["items"])
            # KEV kataloğundan izlenen firmalara ait son eklenenler (NVD penceresi dışında kalsa bile)
            self._kev_watch(items, cfg["days"])
            self._refresh_epss()
            d = self.config()
            d["cursor"], d["last_scan"] = cursor, now
            self.file.write(d)
            log(f"CVE taraması bitti: +{stats['new']} yeni, {stats['updated']} güncellendi")
            if self.state and stats["new"]:
                self.state.push_event(f"CVE takibi · +{stats['new']} yeni CVE (izlenen firmalar)", "crit")
            if self.notify and new_ids:
                self.notify.send_cves(self.get_many(new_ids))
            return stats
        finally:
            self.scanning, self.progress = False, ""
            self._lock.release()

    def _store(self, recs: list[dict], term: str) -> tuple[int, int, list[str]]:
        n_new = n_upd = 0
        ids = []
        now = time.time()
        with self._conn() as con:
            for r in recs:
                kev = self._kev.get(r["id"])
                vendors = _uniq(v for v, _ in r["pairs"])[:4]
                products = _uniq(p for _, p in r["pairs"])[:12]
                row = (r["id"], term, ", ".join(vendors) or term, ", ".join(products), r["published"], r["modified"],
                       r["cvss"], r["severity"], r["vector"], r["summary"][:2000], r["cwe"], json.dumps(r["refs"]),
                       1 if (r["kev"] or kev) else 0, r["kev_date"] or (kev or {}).get("dateAdded", ""),
                       1 if (kev or {}).get("knownRansomwareCampaignUse") == "Known" else 0)
                old = con.execute("SELECT modified FROM cves WHERE id=?", (r["id"],)).fetchone()
                if old is None:
                    con.execute("INSERT INTO cves(id,watch,vendor,products,published,modified,cvss,severity,vector,summary,cwe,refs,"
                                "kev,kev_date,ransomware,first_seen) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", row + (now,))
                    n_new += 1
                    ids.append(r["id"])
                elif (old["modified"] or 0) < r["modified"]:
                    con.execute("UPDATE cves SET watch=?,vendor=?,products=?,published=?,modified=?,cvss=?,severity=?,vector=?,"
                                "summary=?,cwe=?,refs=?,kev=?,kev_date=?,ransomware=? WHERE id=?", row[1:] + (r["id"],))
                    n_upd += 1
        return n_new, n_upd, ids

    def prune(self, items: list[dict]) -> int:
        """İzleme listesinden çıkarılan terimlerin ve artık eşleşmeyen (ör. eski sürümde yanlış eşleşmiş
        üçüncü taraf) kayıtların CVE'lerini siler."""
        terms = {_norm(w["term"]): w["term"] for w in items}
        gone = []
        with self._conn() as con:
            for r in con.execute("SELECT id, watch, vendor, products, summary FROM cves"):
                term = terms.get(_norm(r["watch"] or ""))
                if not term:
                    gone.append(r["id"])
                    continue
                vendors = [v.strip() for v in (r["vendor"] or "").split(",") if v.strip()]
                pairs = [(v, p.strip()) for v in vendors for p in ((r["products"] or "").split(",") or [""])] or []
                if vendors and vendors != [term] and not match_watch(term, {"pairs": pairs, "summary": r["summary"] or ""}):
                    gone.append(r["id"])
            con.executemany("DELETE FROM cves WHERE id=?", [(i,) for i in gone])
        return len(gone)

    def _kev_watch(self, items: list[dict], days: int) -> None:
        if not self._kev:
            return
        since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
        with self._conn() as con:
            for cid, v in self._kev.items():
                con.execute("UPDATE cves SET kev=1, kev_date=?, ransomware=? WHERE id=? AND kev=0",
                            (v.get("dateAdded", ""), 1 if v.get("knownRansomwareCampaignUse") == "Known" else 0, cid))
            for cid, v in self._kev.items():
                if v.get("dateAdded", "") < since:
                    continue
                rec = {"pairs": [(v.get("vendorProject", ""), v.get("product", ""))], "summary": v.get("shortDescription", "")}
                term = next((w["term"] for w in items if match_watch(w["term"], rec)), None)
                if not term or con.execute("SELECT 1 FROM cves WHERE id=?", (cid,)).fetchone():
                    continue
                con.execute("INSERT INTO cves(id,watch,vendor,products,published,modified,summary,kev,kev_date,ransomware,first_seen,refs)"
                            " VALUES(?,?,?,?,?,?,?,1,?,?,?,?)",
                            (cid, term, v.get("vendorProject", ""), v.get("product", ""), _ts(v.get("dateAdded")),
                             _ts(v.get("dateAdded")), v.get("shortDescription", ""), v.get("dateAdded", ""),
                             1 if v.get("knownRansomwareCampaignUse") == "Known" else 0, time.time(),
                             json.dumps([f"https://nvd.nist.gov/vuln/detail/{cid}"])))

    def _refresh_epss(self) -> None:
        with self._conn() as con:
            ids = [r[0] for r in con.execute("SELECT id FROM cves WHERE published > ? ORDER BY published DESC LIMIT 600",
                                             (time.time() - 120 * 86400,))]
        scores = self._epss(ids)
        if scores:
            with self._conn() as con:
                con.executemany("UPDATE cves SET epss=?, epss_pct=? WHERE id=?",
                                [(e, p, cid) for cid, (e, p) in scores.items()])

    # ── okuma ──
    @staticmethod
    def _row(r: sqlite3.Row) -> dict:
        d = dict(r)
        d["refs"] = json.loads(d.get("refs") or "[]")
        d["kev"], d["seen"], d["ransomware"] = bool(d["kev"]), bool(d["seen"]), bool(d["ransomware"])
        return d

    def list(self, vendor: str | None = None, min_cvss: float = 0, kev_only: bool = False, days: int = 120,
             q: str = "", limit: int = 500) -> list[dict]:
        sql, args = "SELECT * FROM cves WHERE published >= ?", [time.time() - days * 86400]
        if vendor:
            sql += " AND (watch = ? OR vendor LIKE ?)"
            args += [vendor, f"%{vendor}%"]
        if min_cvss:
            sql += " AND (cvss >= ? OR kev = 1)"
            args.append(min_cvss)
        if kev_only:
            sql += " AND kev = 1"
        if q:
            sql += " AND (id LIKE ? OR summary LIKE ? OR products LIKE ?)"
            args += [f"%{q}%"] * 3
        sql += " ORDER BY published DESC LIMIT ?"
        args.append(limit)
        with self._conn() as con:
            return [self._row(r) for r in con.execute(sql, args)]

    def get_many(self, ids: list[str]) -> list[dict]:
        if not ids:
            return []
        with self._conn() as con:
            q = ",".join("?" * len(ids))
            return [self._row(r) for r in con.execute(f"SELECT * FROM cves WHERE id IN ({q}) ORDER BY cvss DESC", ids)]

    def mark_seen(self, ids: list[str] | None = None) -> None:
        with self._conn() as con:
            if ids:
                con.executemany("UPDATE cves SET seen=1 WHERE id=?", [(i,) for i in ids])
            else:
                con.execute("UPDATE cves SET seen=1")

    def stats(self) -> dict:
        with self._conn() as con:
            r = con.execute("SELECT COUNT(*) n, SUM(seen=0) unseen, SUM(kev) kev, SUM(cvss>=9) crit FROM cves").fetchone()
        return {k: r[k] or 0 for k in ("n", "unseen", "kev", "crit")}

    # ── zamanlayıcı ──
    def wake(self) -> None:
        """Yeni terim eklendiğinde ya da elle tarama istendiğinde döngüyü hemen uyandır."""
        self._wake.set()

    def start_scheduler(self) -> None:
        threading.Thread(target=self._loop, daemon=True, name="kagebot-cve").start()

    def _loop(self) -> None:
        time.sleep(20)                                       # haber senkronu önce bitsin
        while True:
            cfg = self.config()
            fresh_terms = any(_norm(w["term"]) not in cfg.get("cursor", {}) for w in cfg["items"] if w.get("enabled", True))
            due = time.time() - cfg.get("last_scan", 0) >= SCAN_EVERY or fresh_terms
            if cfg["items"] and due:
                try:
                    self.scan()
                except Exception as e:
                    log("CVE zamanlayıcı:", e)
            self._wake.wait(300)
            self._wake.clear()
