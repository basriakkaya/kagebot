"""Haber görseli servisi: post kartının arka planı için habere ait görseli bulur, indirir ve önbellekler.

Sıra:  1) RSS akışındaki görsel (media:content, enclosure, açıklamadaki <img>)
       2) Kümedeki haber sayfalarının og:image / twitter:image / JSON-LD görseli
       3) Yalnızca Google News bağlantısı olan haberler: başlık Bing News RSS'te aranır, aynı haberin
          gerçek adresi bulunur (Google News bağlantıları yönlendirme sayfasıdır, görsel vermez)
Görsel aynı kaynaktan (bu sunucudan) verildiği için tarayıcıdaki canvas PNG olarak dışa aktarılabilir.
"""
from __future__ import annotations

import hashlib
import html
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import parse_qs, quote, urljoin, urlparse

from ..domain.text import tokens
from ..ingest.feeds import safe_xml
from ..ingest.http import HttpClient, is_public_http_url
from ..log import log
from ..storage import ItemRepository

MAX_IMAGE = 8 * 1024 * 1024
MAX_PAGE = 1536 * 1024
NONE = "-2"                     # "aradık, görsel yok" işareti (tekrar tekrar aranmasın); sürüm değişince yeniden aranır
SKIP_PAGE_HOSTS = ("news.google.com",)   # yönlendirme sayfaları: og:image haberin değil, Google'ın
MAX_PAGES = 5                   # bir haber için en fazla kaç sayfa denenir
BING_RSS = "https://www.bing.com/news/search?q={q}&format=rss&setlang={lang}&cc={cc}"
MATCH_MIN = 0.6                 # Bing sonucunun aynı haber sayılması için başlık benzerliği
GOOD_WIDTH = 600                # bundan küçük görsel bulunursa daha iyisi aranmaya devam edilir
MIN_WIDTH = 200                 # bundan küçüğü (ikon, logo) hiç kullanılmaz
_LD_RE = re.compile(r'"image"\s*:\s*(?:\{[^{}]*?"url"\s*:\s*|\[\s*(?:\{[^{}]*?"url"\s*:\s*)?)?"(https?:[^"]+)"', re.I)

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


def image_size(data: bytes) -> tuple[int, int]:
    """Başlıktan genişlik × yükseklik (JPEG/PNG/GIF/WEBP); okunamazsa (0, 0)."""
    import struct
    try:
        if data.startswith(b"\x89PNG"):
            return struct.unpack(">II", data[16:24])
        if data.startswith(b"GIF8"):
            return struct.unpack("<HH", data[6:10])
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            kind = data[12:16]
            if kind == b"VP8 ":
                w, h = struct.unpack("<HH", data[26:30])
                return w & 0x3FFF, h & 0x3FFF
            if kind == b"VP8L":
                b = data[21:25]
                return 1 + (((b[1] & 0x3F) << 8) | b[0]), 1 + (((b[3] & 0xF) << 10) | (b[2] << 2) | ((b[1] & 0xC0) >> 6))
            if kind == b"VP8X":
                return 1 + int.from_bytes(data[24:27], "little"), 1 + int.from_bytes(data[27:30], "little")
        if data.startswith(b"\xff\xd8"):
            i = 2
            while i + 9 < len(data):
                if data[i] != 0xFF:
                    i += 1
                    continue
                marker = data[i + 1]
                if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                    i += 2
                    continue
                length = struct.unpack(">H", data[i + 2:i + 4])[0]
                if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    h, w = struct.unpack(">HH", data[i + 5:i + 9])
                    return w, h
                i += 2 + length
    except Exception:
        pass
    return 0, 0


def find_meta_image(page: str, base_url: str) -> str:
    head = page[:300_000]
    for rx in _META_RE:
        m = rx.search(head)
        if m:
            return urljoin(base_url, html.unescape(m.group(1).strip()))
    m = _LD_RE.search(page[:600_000])     # JSON-LD (schema.org NewsArticle)
    if m:
        return m.group(1).replace("\\/", "/")
    return ""


def similarity(a: str, b: str) -> float:
    """İki başlığın kök kümesi örtüşmesi (küçük kümeye göre): 1.0 = aynı haber."""
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / min(len(ta), len(tb))


_WORD_RE = re.compile(r"[\w'’.-]+", re.U)


def short_query(title: str, n: int = 7) -> str:
    """Başlıktan arama için ilk n anlamlı kelime (noktalama ve tırnaksız)."""
    words = [w.strip("'’.-") for w in _WORD_RE.findall(title)]
    words = [w for w in words if len(w) > 2]
    q = " ".join(words[:n])
    return q if q and q != title[:150] else ""


def parse_bing_rss(data: bytes) -> list[dict]:
    """Bing News RSS → [{title, url, image, source}]. Bağlantılar apiclick yönlendirmesi; asıl adres url= içinde."""
    try:
        root = ET.fromstring(safe_xml(data))
    except (ET.ParseError, ValueError):
        return []
    out = []
    for it in root.iter("item"):
        row = {"title": "", "url": "", "image": "", "source": ""}
        for el in it:
            tag = el.tag.rsplit("}", 1)[-1].lower()
            text = (el.text or "").strip()
            if tag == "title":
                row["title"] = html.unescape(text)
            elif tag == "link":
                q = parse_qs(urlparse(text).query)
                row["url"] = q.get("url", [text])[0]
            elif tag == "image":   # Bing küçük resmi; w/h ile büyük hali istenir
                row["image"] = text.replace("http://", "https://", 1) + "&w=1200&h=800&c=7"
            elif tag == "source":
                row["source"] = text
        if row["title"] and row["url"]:
            out.append(row)
    return out


class ImageService:
    def __init__(self, repo: ItemRepository, http: HttpClient, cache_dir: Path):
        self.repo, self.http, self.cache_dir = repo, http, Path(cache_dir)

    def _cache_path(self, url: str) -> Path:
        return self.cache_dir / hashlib.sha1(url.encode("utf-8")).hexdigest()

    def _page_image(self, url: str) -> str:
        host = urlparse(url).hostname or ""
        if not url or any(host.endswith(h) for h in SKIP_PAGE_HOSTS) or not is_public_http_url(url):
            return ""
        try:
            page = self.http.get(url, accept="text/html,application/xhtml+xml", max_bytes=MAX_PAGE, public_only=True)
            return find_meta_image(page.decode("utf-8", "replace"), url)
        except Exception as e:
            log("görsel aranamadı:", host, type(e).__name__)
            return ""

    def _bing(self, item: dict) -> list[str]:
        """Aynı haberi Bing News RSS'te bul: önce haber sayfası (tam boy görsel), sonra Bing küçük resmi."""
        title = item.get("title") or ""
        if len(title) < 12:
            return []
        lang, cc = ("tr-TR", "TR") if item.get("region") == "tr" else ("en-US", "US")
        out = []
        for query in (title[:150], short_query(title)):   # uzun başlık sonuç vermezse anahtar kelimeler
            if not query:
                continue
            try:
                data = self.http.get(BING_RSS.format(q=quote(query), lang=lang, cc=cc), max_bytes=MAX_PAGE)
            except Exception as e:
                log("bing araması başarısız:", type(e).__name__)
                continue
            rows = sorted(parse_bing_rss(data), key=lambda r: similarity(title, r["title"]), reverse=True)
            for r in rows[:2]:
                if similarity(title, r["title"]) < MATCH_MIN:
                    break
                found = self._page_image(r["url"])
                out += [u for u in (found, r["image"]) if u]
            if out:
                break
        return out

    def _candidates(self, item: dict):
        """Görsel adayları, en iyiden kötüye (tembel: ilk iyi sonuçta durulur)."""
        tried = 0
        direct = [l.get("u") or "" for l in item.get("links", [])
                  if not any((urlparse(l.get("u") or "").hostname or "").endswith(h) for h in SKIP_PAGE_HOSTS)]
        for url in direct:
            if tried >= MAX_PAGES:
                break
            tried += 1
            found = self._page_image(url)
            if found:
                yield found
        yield from self._bing(item)

    def _discover(self, item: dict) -> str:
        best, best_w = "", 0
        for found in self._candidates(item):
            got = self._download(found)
            if not got:
                continue
            w = image_size(got[0])[0] or GOOD_WIDTH   # boyut okunamazsa yeterli say
            if w >= GOOD_WIDTH:
                return found
            if w >= MIN_WIDTH and w > best_w:
                best, best_w = found, w
        return best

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
            data = self.http.get(url, accept="image/avif,image/webp,image/png,image/jpeg,image/*;q=0.8",
                                 max_bytes=MAX_IMAGE, public_only=True)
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
        if url.startswith("-"):           # eski sürümün "yok" işareti: yeni yöntemlerle tekrar dene
            url = ""
        result = self._download(url) if url else None
        if result is None:
            found = self._discover(item)
            result = self._download(found) if found else None   # önbellekten gelir
            self.repo.set_image(item["ids"], found if result else NONE)
        return result


# ── konu görselleri: haber görseli bulunamazsa kartın arkası boş kalmasın ──
# web/assets/topics/<ad>.jpg — KageBot için üretilmiş, yazısız/logosuz arka planlar (telifsiz)
TOPICS = ["fidye", "sizinti", "zafiyet", "apt", "altyapi", "oltalama", "malware", "ddos",
          "operasyon", "kripto", "yapayzeka", "genel"]
_TOPIC_BY_LABEL = [
    ("FİDYE YAZILIMI", "fidye"), ("VERİ SIZINTISI", "sizinti"), ("KRİTİK ALTYAPI", "altyapi"),
    ("OPERASYON", "operasyon"), ("DDOS", "ddos"), ("OLTALAMA", "oltalama"), ("APT", "apt"),
    ("TEDARİK ZİNCİRİ", "apt"), ("KRİPTO", "kripto"), ("MALWARE", "malware"), ("BOTNET", "malware"),
    ("BACKDOOR", "malware"), ("ZERO-DAY", "zafiyet"), ("AKTİF İSTİSMAR", "zafiyet"), ("RCE", "zafiyet"),
    ("ACİL YAMA", "zafiyet"), ("CISA KEV", "zafiyet"), ("KRİTİK SEVİYE", "zafiyet"), ("ZAFİYET", "zafiyet"),
    ("YAPAY ZEKA", "yapayzeka"),
]


def topic_for(labels) -> str:
    """Haberin etiketlerine en uygun konu görseli (öncelik sırasıyla)."""
    have = set(labels or [])
    for label, topic in _TOPIC_BY_LABEL:
        if label in have:
            return topic
    return "genel"
