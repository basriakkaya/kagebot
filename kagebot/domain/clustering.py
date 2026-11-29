"""Aynı olayı anlatan haberleri tek kümede birleştirme.

Benzerlik, nadir kelimelere daha çok ağırlık veren (IDF) ortak kök oranıdır.
Ortak CVE numarası olan haberler doğrudan aynı kümeye girer.
"""
from __future__ import annotations

import math
from typing import Sequence

MAX_GAP = 4 * 86400        # 4 günden uzak haberler birleşmez
COMPARE_MEMBERS = 6        # bir kümenin ilk 6 üyesiyle karşılaştır
STRONG = 0.72              # tek başına yeterli benzerlik
WEAK = 0.5                 # en az 3 ortak kökle birlikte yeterli benzerlik


def _idf(rows: Sequence[dict]) -> dict[str, float]:
    df: dict[str, int] = {}
    for r in rows:
        for t in r["tok"]:
            df[t] = df.get(t, 0) + 1
    n = max(1, len(rows))
    return {t: math.log((n + 1) / (c + 0.5)) for t, c in df.items()}


def cluster(rows: list[dict]) -> list[list[dict]]:
    """rows: her biri 'tok' (set), 'cves' (list), 'published' (float), 'w' (float) içerir.
    Dönen her kümenin ilk elemanı en güvenilir kaynaktan gelen 'lider' haberdir."""
    idf = _idf(rows)

    def sim(a: set, b: set) -> float:
        shared = a & b
        if len(shared) < 2:
            return 0.0
        wa = sum(idf[t] for t in a)
        wb = sum(idf[t] for t in b)
        return sum(idf[t] for t in shared) / max(1e-9, min(wa, wb))

    ordered = sorted(rows, key=lambda r: (-r["w"], r["published"]))
    clusters: list[list[dict]] = []
    for r in ordered:
        best, best_s, best_n = None, 0.0, 0
        rc = set(r["cves"])
        for c in clusters:
            if rc and any(rc & set(m["cves"]) for m in c[:COMPARE_MEMBERS]):
                best, best_s, best_n = c, 1.0, 99
                break
            if abs(r["published"] - c[0]["published"]) > MAX_GAP:
                continue
            for m in c[:COMPARE_MEMBERS]:
                s = sim(r["tok"], m["tok"])
                if s > best_s:
                    best, best_s, best_n = c, s, len(r["tok"] & m["tok"])
        if best is not None and (best_s >= STRONG or (best_s >= WEAK and best_n >= 3)):
            best.append(r)
        else:
            clusters.append([r])
    return clusters
