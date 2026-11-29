"""Instagram postu üretimi: şablonla veya isteğe bağlı yerel AI (Ollama) ile."""
from __future__ import annotations

import json
import re

from ..config import SettingsStore
from ..ingest.http import HttpClient

HASHTAGS = {
    "FİDYE YAZILIMI": ["#fidyeyazılımı", "#ransomware"],
    "VERİ SIZINTISI": ["#verisızıntısı", "#databreach"],
    "ZERO-DAY": ["#zeroday", "#sıfırıncıgün"],
    "AKTİF İSTİSMAR": ["#exploit"],
    "APT": ["#APT", "#siberistihbarat"],
    "KRİTİK ALTYAPI": ["#kritikaltyapı"],
    "TEDARİK ZİNCİRİ": ["#supplychain"],
    "OLTALAMA": ["#oltalama", "#phishing", "#dolandırıcılık"],
    "MALWARE": ["#zararlıyazılım", "#malware"],
    "OPERASYON": ["#siberoperasyon"],
    "YAPAY ZEKA": ["#yapayzeka"],
    "KRİPTO": ["#kripto"],
    "DDOS": ["#ddos"],
    "BOTNET": ["#botnet"],
    "ACİL YAMA": ["#güncelleme", "#yama"],
}
EMOJI = {"KRİTİK": "🚨", "YÜKSEK": "⚠️", "ORTA": "🛡️", "DÜŞÜK": "📡"}


MAX_HASHTAGS = 5        # Instagram Aralık 2025'ten beri gönderi başına en fazla 5 hashtag kabul ediyor
MAX_CAPTION = 2200      # açıklama sınırı; ilk ~125 karakter "devamı" demeden görünür


def hashtags(item: dict, brand: str) -> list[str]:
    """En alakalı 5 hashtag: 1 genel + 1 marka hesabı + konu/şirket etiketleri (öncelik sırasıyla)."""
    topical = []
    for label in item["labels"]:
        topical += HASHTAGS.get(label, [])[:1]
    for b in item["brands"][:2]:
        topical.append("#" + re.sub(r"[^a-z0-9]", "", b))
    if item["tr"]:
        topical.append("#türkiye")
    tags = ["#siberguvenlik", "#" + brand.lstrip("@")] + topical + ["#cybersecurity"]
    return list(dict.fromkeys(t for t in tags if len(t) > 2))[:MAX_HASHTAGS]


def _sources_line(item: dict) -> str:
    s = item["sources"]
    return ", ".join(s[:3]) + (f" +{len(s) - 3}" if len(s) > 3 else "")


class PostService:
    def __init__(self, settings: SettingsStore, http: HttpClient):
        self.settings, self.http = settings, http

    def template(self, item: dict) -> dict:
        brand = self.settings.get()["brand"]
        summary = item.get("summary") or ""
        cves = ("\n🧬 " + ", ".join(item["cves"][:4])) if item["cves"] else ""
        body = (summary[:500] + cves).strip()
        caption = (f"{EMOJI.get(item['severity'], '📡')} {item['title']}\n\n"
                   + (body + "\n\n" if body else "")
                   + f"🔎 Kaynak: {_sources_line(item)}\n"
                   f"⚡ Önem seviyesi: {item['severity']}\n\n"
                   f"Daha fazla siber haber için {brand} takipte kal.\n.\n.\n"
                   + " ".join(hashtags(item, brand)))
        return {"headline": item["title"], "summary": summary[:320], "caption": caption[:MAX_CAPTION], "ai": False}

    def ai(self, item: dict) -> dict:
        s = self.settings.get()
        prompt = (
            f"Sen '{s['brand']}' adlı Türk siber güvenlik Instagram haber sayfasının editörüsün. "
            "Aşağıdaki haberi Türkçe Instagram postuna dönüştür. Sadece verilen bilgiyi kullan, "
            "uydurma rakam/isim ekleme. Sade, vurucu ve güvenilir bir dil kullan.\n"
            "Sadece şu JSON'u döndür:\n"
            '{"baslik": "en fazla 75 karakter vurucu Türkçe başlık", '
            '"ozet": "kart için 2 cümlelik sade Türkçe özet, en fazla 220 karakter", '
            '"aciklama": "Instagram açıklaması: 3-5 kısa paragraf, ölçülü emoji, sonunda soru ile etkileşim çağrısı, hashtag YOK"}\n\n'
            f"HABER BAŞLIĞI: {item['title']}\n"
            f"ÖZET: {item.get('summary') or '-'}\n"
            f"ETİKETLER: {', '.join(item['labels'])}\n"
            f"KAYNAKLAR: {', '.join(item['sources'][:4])}\n")
        resp = self.http.post_json(s["ollama_url"].rstrip("/") + "/api/generate", {
            "model": s["ollama_model"], "prompt": prompt, "stream": False,
            "format": "json", "options": {"temperature": 0.4}})
        j = json.loads(resp.get("response") or "{}")
        base = self.template(item)
        head = (j.get("baslik") or item["title"]).strip()
        caption = (f"{EMOJI.get(item['severity'], '📡')} {head}\n\n{(j.get('aciklama') or '').strip()}\n\n"
                   f"🔎 Kaynak: {', '.join(item['sources'][:3])}\n.\n.\n" + " ".join(hashtags(item, s["brand"])))
        return {"headline": head, "summary": (j.get("ozet") or base["summary"]).strip(), "caption": caption, "ai": True}

    def test_ollama(self) -> dict:
        s = self.settings.get()
        try:
            tags = self.http.get_json(s["ollama_url"].rstrip("/") + "/api/tags")
            return {"ok": True, "models": [m["name"] for m in tags.get("models", [])]}
        except Exception as e:
            return {"ok": False, "error": str(e)}
