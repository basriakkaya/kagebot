"""Bir kaynağı indirip normalize edilmiş haber kayıtlarına dönüştürür."""
from __future__ import annotations

import hashlib
import html
import time
from dataclasses import dataclass, field

from ..domain.rules import analyze
from ..domain.text import clean_text, parse_date, tidy_summary
from .feeds import parse_feed
from .http import HttpClient


@dataclass
class FetchResult:
    name: str
    items: list[dict] = field(default_factory=list)
    error: str | None = None
    ms: int = 0

    @property
    def ok(self) -> bool:
        return self.error is None


def _is_google_news(url: str) -> bool:
    return "news.google." in url


def _clean_url(u) -> str:
    u = html.unescape((u or "").strip())
    return u if u.startswith(("http://", "https://")) else ""


def normalize(entries: list[dict], src: dict, now: float | None = None) -> list[dict]:
    now = now or time.time()
    gn = _is_google_news(src["url"])
    items = []
    for e in entries:
        title = clean_text(e.get("title"), 300)
        outlet = e.get("outlet") or ""
        if gn and " - " in title:                       # "Başlık - Yayın Adı"
            t, o = title.rsplit(" - ", 1)
            if len(o) < 60:
                title, outlet = t.strip(), outlet or o.strip()
        summary = "" if gn else tidy_summary(clean_text(e.get("summary") or e.get("content") or ""))
        if src.get("filter") and not analyze(title + " " + summary).security_hit:
            continue                                     # genel teknoloji sitesi: güvenlik dışı haberi atla
        link = _clean_url(e.get("link")) or _clean_url(e.get("guid"))   # javascript:, data: vb. atılır
        items.append({
            "id": hashlib.sha1((link or title).encode("utf-8")).hexdigest()[:16],
            "region": src.get("region", "world"),
            "source": src["name"],
            "outlet": outlet,
            "title": title,
            "link": link,
            "summary": summary,
            "image": _clean_url(e.get("image")),
            "published": min(parse_date(e.get("date")) or now, now),
            "fetched": now,
        })
    return items


def fetch_source(src: dict, http: HttpClient) -> FetchResult:
    t0 = time.time()
    try:
        items = normalize(parse_feed(http.get(src["url"])), src)
        return FetchResult(src["name"], items, None, int((time.time() - t0) * 1000))
    except Exception as e:
        return FetchResult(src["name"], [], f"{type(e).__name__}: {str(e)[:160]}", int((time.time() - t0) * 1000))
