"""Bir haber kümesinden önem puanı, Instagram potansiyeli ve seviye üretir."""
from __future__ import annotations

import json
import math

from .text import tidy_summary
from .rules import LABEL_WEIGHT, SCALE_LABELS, SECURITY_LABELS, TECHNICAL_ONLY

HALF_LIFE_H = 48           # önem puanı 48 saatte yarıya iner
MIN_RECENCY = 0.3


def severity(score: int) -> str:
    return "KRİTİK" if score >= 72 else "YÜKSEK" if score >= 50 else "ORTA" if score >= 30 else "DÜŞÜK"


def importance(labels, brands, cves, tr, region, n_sources, weight, age_h) -> int:
    raw = min(sum(LABEL_WEIGHT.get(lbl, 0) for lbl in labels), 80)
    if any(lbl in SECURITY_LABELS for lbl in labels) or cves:
        raw += 12
    raw += min(15, 6 * len(brands)) + min(10, 4 * len(cves))
    if region == "world" and tr:
        raw += 10
    if n_sources > 1:
        raw += min(36, 13 * math.log2(n_sources))   # çok kaynak = büyük olay
    recency = max(MIN_RECENCY, 0.5 ** (max(0.0, age_h) / HALF_LIFE_H))
    return min(100, round(raw * weight * recency))


def ig_potential(imp, labels, brands, tr, region, n_sources, ig_weight) -> int:
    ig = 0.55 * imp + min(25, 8 * len(brands))
    if SCALE_LABELS & set(labels):
        ig += 10
    if "OPERASYON" in labels:
        ig += 8
    if "YAPAY ZEKA" in labels:
        ig += 6
    if "KRİPTO" in labels:
        ig += 4
    if tr:
        ig += 15 if region == "world" else 8
    if not brands and set(labels) <= TECHNICAL_ONLY:
        ig -= 12                                       # sadece teknik yama/CVE haberi
    ig += min(10, 3 * (n_sources - 1))
    return max(0, min(100, round(ig * ig_weight)))


def summarize(group: list[dict], region: str, now: float) -> dict:
    """Kümeyi arayüze gidecek tek bir 'olay' kaydına dönüştürür."""
    lead = group[0]
    summary = tidy_summary(lead["summary"] or next((x["summary"] for x in group if x["summary"]), ""))
    sources: list[str] = []
    for x in group:
        name = x["outlet"] or x["source"]
        if name not in sources:
            sources.append(name)
    labels = list(dict.fromkeys(lbl for x in group for lbl in x["labels"]))
    brands = list(dict.fromkeys(b for x in group for b in x["brands"]))
    cves = sorted({cv for x in group for cv in x["cves"]})
    tr = any(x["tr"] for x in group)
    status = next((st for st in ("posted", "queued", "hidden") if any(x["status"] == st for x in group)), "new")
    newest = max(x["published"] for x in group)

    imp = importance(labels, brands, cves, tr, region, len(sources), lead["w"], (now - newest) / 3600)
    ig = ig_potential(imp, labels, brands, tr, region, len(sources), lead["igw"])
    return {
        "id": lead["id"], "ids": [x["id"] for x in group], "region": region,
        "title": lead["title"], "link": lead["link"], "summary": summary,
        "source": sources[0], "sources": sources,
        "links": [{"s": x["outlet"] or x["source"], "u": x["link"]} for x in group][:8],
        "published": newest, "first_seen": min(x["published"] for x in group),
        "labels": labels, "brands": brands, "cves": cves, "tr": tr,
        "score": imp, "ig": ig, "severity": severity(imp), "status": status,
        "post": json.loads(lead["post_json"]) if lead.get("post_json") else None,
        "image": next((x.get("image") for x in group if x.get("image")), ""),
    }
