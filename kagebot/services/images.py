"""Haber görseli servisi: post kartının arka planı için habere ait görseli bulur, indirir ve önbellekler.

Sıra:  1) RSS akışındaki görsel (media:content, enclosure, açıklamadaki <img>)
       2) Haber sayfasının og:image / twitter:image etiketi (kümedeki ilk 3 bağlantı)
Görsel aynı kaynaktan (bu sunucudan) verildiği için tarayıcıdaki canvas PNG olarak dışa aktarılabilir.
"""
from __future__ import annotations

import hashlib
import html
import re
from pathlib import Path
from urllib.parse import urljoin, urlparse

from ..ingest.http import HttpClient, is_public_http_url
from ..log import log
from ..storage import ItemRepository

MAX_IMAGE = 8 * 1024 * 1024
MAX_PAGE = 1536 * 1024
NONE = "-"                      # "aradık, görsel yok" işareti (tekrar tekrar aranmasın)
SKIP_PAGE_HOSTS = ("news.google.com",)   # yönlendirme sayfaları: og:image haberin değil, Google'ın

_META_RE = [
    re.compile(r"""<meta[^>]+(?:property|name)\s*=\s*["'](?:og:image(?::secure_url)?|twitter:image(?::src)?)["'][^>]*?content\s*=\s*["']([^"']+)["']""", re.I),
    re.compile(r"""<meta[^>]+content\s*=\s*["']([^"']+)["'][^>]*?(?:property|name)\s*=\s*["'](?:og:image(?::secure_url)?|twitter:image(?::src)?)["']""", re.I),
]

_MAGIC = [
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"GIF8", "image/gif"),
]


def sniff(data: bytes) -> str | None:
    for magic, ctype in _MAGIC:
        if data.startswith(magic):
            return ctype
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def find_meta_image(page: str, base_url: str) -> str:
    head = page[:300_000]
    for rx in _META_RE:
        m = rx.search(head)
        if m:
            return urljoin(base_url, html.unescape(m.group(1).strip()))
    return ""


class ImageService:
    def __init__(self, repo: ItemRepository, http: HttpClient, cache_dir: Path):
        self.repo, self.http, self.cache_dir = repo, http, Path(cache_dir)

    def _cache_path(self, url: str) -> Path:
        return self.cache_dir / hashlib.sha1(url.encode("utf-8")).hexdigest()

    def _discover(self, item: dict) -> str:
        for link in item.get("links", [])[:3]:
            url = link.get("u") or ""
            host = urlparse(url).hostname or ""
            if not url or any(host.endswith(h) for h in SKIP_PAGE_HOSTS) or not is_public_http_url(url):
                continue
            try:
                page = self.http.get(url, accept="text/html,application/xhtml+xml", max_bytes=MAX_PAGE)
                found = find_meta_image(page.decode("utf-8", "replace"), url)
                if found:
                    return found
            except Exception as e:
                log("görsel aranamadı:", host, type(e).__name__)
        return ""

    def _download(self, url: str) -> tuple[bytes, str] | None:
        cached = self._cache_path(url)
        if cached.is_file():
            data = cached.read_bytes()
            ctype = sniff(data)
            if ctype:
                return data, ctype
        if not is_public_http_url(url):
            return None
        try:
            data = self.http.get(url, accept="image/avif,image/webp,image/png,image/jpeg,image/*;q=0.8", max_bytes=MAX_IMAGE)
        except Exception as e:
            log("görsel indirilemedi:", urlparse(url).hostname, type(e).__name__)
            return None
        ctype = sniff(data)
        if not ctype:                 # HTML hata sayfası, SVG vb. → kabul etme
            return None
        cached.write_bytes(data)
        return data, ctype

    def get(self, item: dict) -> tuple[bytes, str] | None:
        """Kümenin görselini döndürür; yoksa None. Sonuç veritabanına işlenir."""
        url = item.get("image") or ""
        if url == NONE:
            return None
        result = self._download(url) if url else None
        if result is None:
            found = self._discover(item)
            result = self._download(found) if found else None
            self.repo.set_image(item["ids"], found if result else NONE)
        return result
