"""RSS 2.0 / Atom / RDF ayrıştırıcı. Bozuk akışlara karşı toleranslıdır."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

_BAD_AMP = re.compile(rb"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)")
_IMG_RE = re.compile(r"""<img[^>]+src=["']([^"'>]+)["']""", re.I)


def _local(tag) -> str:
    return tag.rsplit("}", 1)[-1].lower() if isinstance(tag, str) else ""


def _prepare(raw: bytes) -> bytes:
    raw = raw.lstrip(b"\xef\xbb\xbf \r\n\t")
    # bazı siteler </rss> sonrasına HTML/script ekliyor -> kes
    for end in (b"</rss>", b"</feed>", b"</rdf:RDF>"):
        i = raw.rfind(end)
        if i != -1:
            return raw[:i + len(end)]
    return raw


_ENTITY_RE = re.compile(rb"<!ENTITY", re.I)


def safe_xml(raw: bytes) -> bytes:
    """Entity tanımlı XML'i reddeder (billion laughs / quadratic blowup saldırıları). RSS'te gerekmez."""
    if _ENTITY_RE.search(raw[:200_000]):
        raise ValueError("XML entity tanımı içeriyor; güvenlik nedeniyle ayrıştırılmadı")
    return raw


def parse_feed(raw: bytes) -> list[dict]:
    """Akıştaki girdileri {title, link, summary, content, date, outlet, guid} sözlükleri olarak döner."""
    raw = safe_xml(_prepare(raw))
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        root = ET.fromstring(_BAD_AMP.sub(b"&amp;", raw))   # kaçışsız & karakterleri
    out = []
    for el in root.iter():
        if _local(el.tag) not in ("item", "entry"):
            continue
        d: dict = {}
        for c in el:
            n = _local(c.tag)
            txt = "".join(c.itertext()).strip()
            if n == "title" and "title" not in d:
                d["title"] = txt
            elif n == "link":
                href = c.get("href")
                if href:
                    if c.get("rel", "alternate") == "alternate" and "link" not in d:
                        d["link"] = href
                elif txt and "link" not in d:
                    d["link"] = txt
            elif n in ("description", "summary"):
                d.setdefault("summary", txt)
            elif n in ("encoded", "content") and not c.get("url"):
                d.setdefault("content", txt)
            elif n in ("pubdate", "published", "issued"):
                d["date"] = txt
            elif n in ("updated", "date") and "date" not in d:
                d["date"] = txt
            elif n == "source":
                d["outlet"] = txt
            elif n == "guid":
                d["guid"] = txt
            elif n in ("content", "thumbnail") and c.get("url"):          # media:content / media:thumbnail
                if (c.get("medium") or "image") == "image" and not (c.get("type") or "image").startswith(("video", "audio")):
                    d.setdefault("image", c.get("url"))
            elif n == "enclosure" and (c.get("type") or "").startswith("image") and c.get("url"):
                d.setdefault("image", c.get("url"))
        if "image" not in d:                                   # açıklamanın içindeki ilk <img>
            m = _IMG_RE.search(d.get("content", "") + " " + d.get("summary", ""))
            if m:
                d["image"] = m.group(1)
        if d.get("title"):
            out.append(d)
    return out
