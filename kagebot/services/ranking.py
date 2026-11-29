"""Haberleri analiz eder, kümeler, puanlar ve sonuçları önbellekte tutar."""
from __future__ import annotations

import time

from ..config import SourceStore
from ..domain import clustering, scoring
from ..domain.rules import analyze
from ..domain.text import tokens
from ..storage import ItemRepository
from .state import AppState

CACHE_TTL = 300


class RankingService:
    def __init__(self, repo: ItemRepository, sources: SourceStore, state: AppState):
        self.repo, self.sources, self.state = repo, sources, state
        self._cache: dict[tuple, tuple] = {}

    def _compute(self, region: str, days: int) -> list[dict]:
        now = time.time()
        rows = self.repo.recent(region, now - days * 86400)
        smap = self.sources.by_name()
        prepared = []
        for r in rows:
            src = smap.get(r["source"], {})
            a = analyze(r["title"] + " " + (r["summary"] or ""))
            if src.get("filter") and not a.security_hit:
                continue                                  # filtreli kaynakta güvenlik dışı (eski kayıtlar dahil)
            r.update(labels=a.labels, brands=a.brands, cves=a.cves, tr=a.tr, tok=tokens(r["title"]),
                     w=float(src.get("weight", 1.0)), igw=float(src.get("ig", 1.0)))
            prepared.append(r)
        return [scoring.summarize(g, region, now) for g in clustering.cluster(prepared)]

    def ranked(self, region: str, days: int) -> list[dict]:
        key = (region, days)
        hit = self._cache.get(key)
        if hit and hit[0] == self.state.version and time.time() - hit[1] < CACHE_TTL:
            return hit[2]
        data = self._compute(region, days)
        self._cache[key] = (self.state.version, time.time(), data)
        return data

    def find(self, item_id: str) -> dict | None:
        for region in ("world", "tr"):
            for it in self.ranked(region, 14):
                if item_id in it["ids"]:
                    return it
        return None

    def by_status(self, status: str) -> list[dict]:
        items = [d for r in ("world", "tr") for d in self.ranked(r, 14) if d["status"] == status]
        if status == "queued":
            items.sort(key=lambda d: (-d["ig"], -d["score"]))
        else:
            items.sort(key=lambda d: -d["published"])
        return items
