"""CVE kayıtları için SQLite deposu. CVE ile ilgili SQL yalnızca bu dosyada bulunur."""
from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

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
_COLS = ("id", "watch", "vendor", "products", "published", "modified", "cvss", "severity", "vector",
         "summary", "cwe", "refs", "kev", "kev_date", "ransomware")


class CveRepository:
    def __init__(self, path: Path):
        self.path = str(path)
        with self._conn() as con:
            con.executescript(_SCHEMA)

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        con = sqlite3.connect(self.path, timeout=30)
        con.row_factory = sqlite3.Row
        try:
            with con:
                yield con
        finally:
            con.close()

    @staticmethod
    def _row(r: sqlite3.Row) -> dict:
        d = dict(r)
        d["refs"] = json.loads(d.get("refs") or "[]")
        d["kev"], d["seen"], d["ransomware"] = bool(d["kev"]), bool(d["seen"]), bool(d["ransomware"])
        return d

    # ── yazma ──
    def upsert(self, rows: list[dict]) -> tuple[list[str], int]:
        """rows: _COLS alanlarını taşıyan sözlükler. Dönüş: (yeni kimlikler, güncellenen sayısı).
        Var olan kayıt yalnızca NVD'de değiştiyse (modified daha yeni) güncellenir; 'görüldü' korunur."""
        new, updated, now = [], 0, time.time()
        with self._conn() as con:
            for r in rows:
                vals = [json.dumps(r["refs"]) if k == "refs" else r.get(k) for k in _COLS]
                old = con.execute("SELECT modified FROM cves WHERE id=?", (r["id"],)).fetchone()
                if old is None:
                    con.execute(f"INSERT INTO cves({','.join(_COLS)},first_seen) VALUES({','.join('?' * len(_COLS))},?)",
                                vals + [now])
                    new.append(r["id"])
                elif (old["modified"] or 0) < (r.get("modified") or 0):
                    con.execute(f"UPDATE cves SET {','.join(c + '=?' for c in _COLS[1:])} WHERE id=?", vals[1:] + [r["id"]])
                    updated += 1
        return new, updated

    def mark_kev(self, kev: dict[str, dict]) -> None:
        """CISA KEV kataloğundaki kayıtları 'aktif istismar' olarak işaretle."""
        with self._conn() as con:
            con.executemany("UPDATE cves SET kev=1, kev_date=?, ransomware=? WHERE id=? AND kev=0",
                            [(v.get("dateAdded", ""), 1 if v.get("knownRansomwareCampaignUse") == "Known" else 0, cid)
                             for cid, v in kev.items()])

    def exists(self, cid: str) -> bool:
        with self._conn() as con:
            return con.execute("SELECT 1 FROM cves WHERE id=?", (cid,)).fetchone() is not None

    def all_brief(self) -> list[dict]:
        with self._conn() as con:
            return [dict(r) for r in con.execute("SELECT id, watch, vendor, products, summary FROM cves")]

    def delete(self, ids: list[str]) -> None:
        with self._conn() as con:
            con.executemany("DELETE FROM cves WHERE id=?", [(i,) for i in ids])

    def recent_ids(self, since: float, limit: int = 600) -> list[str]:
        with self._conn() as con:
            return [r[0] for r in con.execute("SELECT id FROM cves WHERE published > ? ORDER BY published DESC LIMIT ?",
                                              (since, limit))]

    def set_epss(self, scores: dict[str, tuple[float, float]]) -> None:
        with self._conn() as con:
            con.executemany("UPDATE cves SET epss=?, epss_pct=? WHERE id=?",
                            [(e, p, cid) for cid, (e, p) in scores.items()])

    def mark_seen(self, ids: list[str] | None = None) -> None:
        with self._conn() as con:
            if ids:
                con.executemany("UPDATE cves SET seen=1 WHERE id=?", [(i,) for i in ids])
            else:
                con.execute("UPDATE cves SET seen=1")

    # ── okuma ──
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

    def stats(self) -> dict:
        with self._conn() as con:
            r = con.execute("SELECT COUNT(*) n, SUM(seen=0) unseen, SUM(kev) kev, SUM(cvss>=9) crit FROM cves").fetchone()
        return {k: r[k] or 0 for k in ("n", "unseen", "kev", "crit")}
