"""Haber kayıtları için SQLite deposu. SQL yalnızca bu dosyada bulunur."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterable, Iterator

STATUSES = ("new", "queued", "posted", "hidden")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS items(
    id TEXT PRIMARY KEY,
    region TEXT, source TEXT, outlet TEXT,
    title TEXT, link TEXT, summary TEXT,
    published REAL, fetched REAL,
    status TEXT DEFAULT 'new',
    post_json TEXT,
    image TEXT
);
CREATE INDEX IF NOT EXISTS ix_region_pub ON items(region, published);
CREATE INDEX IF NOT EXISTS ix_status ON items(status);
"""


class ItemRepository:
    def __init__(self, path: Path):
        self.path = str(path)
        with self._conn() as con:
            con.executescript(_SCHEMA)
            con.execute("PRAGMA journal_mode=WAL")
            cols = {r[1] for r in con.execute("PRAGMA table_info(items)")}
            if "image" not in cols:                       # 2.0 veritabanlarını yükselt
                con.execute("ALTER TABLE items ADD COLUMN image TEXT")

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        con = sqlite3.connect(self.path, timeout=30)
        con.row_factory = sqlite3.Row
        try:
            with con:
                yield con
        finally:
            con.close()

    def insert_many(self, items: Iterable[dict]) -> int:
        """Yeni haberleri ekler, zaten var olanları atlar. Eklenen sayısını döner."""
        new = 0
        with self._conn() as con:
            for it in items:
                cur = con.execute(
                    "INSERT OR IGNORE INTO items(id,region,source,outlet,title,link,summary,published,fetched,image)"
                    " VALUES(:id,:region,:source,:outlet,:title,:link,:summary,:published,:fetched,:image)",
                    {"image": "", **it})
                new += cur.rowcount
        return new

    def purge(self, older_than: float) -> int:
        """Eski ve işlenmemiş (yeni/gizli) haberleri siler. Kuyruk ve paylaşılanlar korunur."""
        with self._conn() as con:
            return con.execute("DELETE FROM items WHERE published < ? AND status IN ('new','hidden')",
                               (older_than,)).rowcount

    def recent(self, region: str, since: float, limit: int = 1500) -> list[dict]:
        with self._conn() as con:
            return [dict(r) for r in con.execute(
                "SELECT * FROM items WHERE region=? AND published>=? ORDER BY published DESC LIMIT ?",
                (region, since, limit))]

    def set_status(self, ids: list[str], status: str) -> None:
        if status not in STATUSES:
            raise ValueError(f"geçersiz durum: {status}")
        with self._conn() as con:
            con.executemany("UPDATE items SET status=? WHERE id=?", [(status, i) for i in ids])

    def save_post(self, item_id: str, post: dict) -> None:
        with self._conn() as con:
            con.execute("UPDATE items SET post_json=? WHERE id=?", (json.dumps(post, ensure_ascii=False), item_id))

    def set_image(self, ids: list[str], url: str) -> None:
        with self._conn() as con:
            con.executemany("UPDATE items SET image=? WHERE id=?", [(url, i) for i in ids])

    def counts_by_region(self) -> dict[str, int]:
        with self._conn() as con:
            return {r[0]: r[1] for r in con.execute("SELECT region, COUNT(*) FROM items GROUP BY region")}
