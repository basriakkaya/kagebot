"""Metin yardımcıları: Türkçe sadeleştirme, HTML temizleme, tarih ayrıştırma, kök çıkarma."""
from __future__ import annotations

import html
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_FOLD = str.maketrans({"ı": "i", "ğ": "g", "ü": "u", "ş": "s", "ö": "o", "ç": "c",
                       "â": "a", "î": "i", "û": "u", "̇": None})

# Kümelemede anlam taşımayan kelimeler ve kesme işaretinden sonra kopan Türkçe ekler
STOP = frozenset(
    "the a an of to in on for and or with by from at is are was be as new its it after over how why "
    "what this that into via says said can could will has have more than up out not about amid "
    "ve ile bir bu icin olarak yeni da de mi mu en cok son gibi daha kadar ise olan oldu "
    "den dan ten tan nin nun yin yun dir dur lar ler nda nde ndan nden yla yle iki uc".split())


def fold(s: str | None) -> str:
    """Küçük harf + Türkçe karakterleri sadeleştir (eşleştirme için): 'Sızıntı' -> 'sizinti'."""
    return (s or "").lower().translate(_FOLD)


def clean_text(s: str | None, limit: int = 700) -> str:
    s = html.unescape(_TAG_RE.sub(" ", s or ""))
    s = _WS_RE.sub(" ", s).strip()
    if len(s) > limit:
        s = s[:limit].rsplit(" ", 1)[0] + "…"
    return s


def parse_date(s: str | None) -> float | None:
    """RFC 822 (RSS) veya ISO 8601 (Atom) tarihini UNIX zamanına çevirir."""
    if not s:
        return None
    s = s.strip()
    try:
        dt = parsedate_to_datetime(s)
    except Exception:
        try:
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except Exception:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def tokens(title: str) -> set[str]:
    """Başlıktan kaba kök kümesi (ilk 6 harf) — Türkçe ekleri tolere eder."""
    out = set()
    for t in re.findall(r"[a-z0-9]{3,}", fold(title).replace("'", " ").replace("’", " ")):
        if t in STOP:
            continue
        out.add(t if t.isdigit() else t[:6])
    return out
