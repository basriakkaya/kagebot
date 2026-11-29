"""Kural tabanlı haber analizi: etiketler, markalar, CVE'ler ve Türkiye bağlantısı."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .text import fold

# (regex, puan, etiket) — regex'ler fold() edilmiş metinde çalışır
_RULES_SRC = [
    (r"zero[- ]?day|\b0[- ]?day|sifirinci gun|sifir gun", 26, "ZERO-DAY"),
    (r"actively exploited|exploited in the wild|active exploitation|aktif olarak (istismar|somur)|istismar edil", 22, "AKTİF İSTİSMAR"),
    (r"ransomware|fidye yazilim|fidye saldir|fidye cete", 18, "FİDYE YAZILIMI"),
    (r"data breach|data leak|leaked (data|database|records|credentials|files)|breach|veri\w* (ihlal|sizint|sizdir|calin|ele gecir)|kisisel veri|bilgiler\w* (sizdir|calin|ele gecir)|sizdirildi|sizdird|hacklendi", 16, "VERİ SIZINTISI"),
    (r"nation[- ]state|state[- ]sponsored|state[- ]backed|\bapt ?\d*\b|devlet destekli", 14, "APT"),
    (r"critical infrastructure|power grid|water (utility|facility)|kritik altyapi|enerji (santral|sebeke)", 15, "KRİTİK ALTYAPI"),
    (r"supply[- ]chain|tedarik zinciri", 14, "TEDARİK ZİNCİRİ"),
    (r"remote code execution|\brce\b|uzaktan kod", 14, "RCE"),
    (r"cvss (score of |v3 )?(9\.\d|10(\.0)?)\b|critical[- ](severity|flaw|vulnerab)|kritik (seviye|onem|guvenlik acig|zafiyet)", 14, "KRİTİK SEVİYE"),
    (r"emergency (patch|update|fix)|out[- ]of[- ]band|acil (yama|guncelle)", 14, "ACİL YAMA"),
    (r"\bkev\b|known exploited", 10, "CISA KEV"),
    (r"backdoor|arka kapi", 12, "BACKDOOR"),
    (r"botnet", 8, "BOTNET"),
    (r"\bddos\b|hizmet engelleme", 8, "DDOS"),
    (r"phishing|smishing|vishing|oltalama|dolandiric", 6, "OLTALAMA"),
    (r"malware|infostealer|stealer|trojan|spyware|wiper|casus yazilim|zararli yazilim|truva", 8, "MALWARE"),
    (r"arrest|charged|sentenced|extradit|indicted|takedown|seized|dismantl|tutuklan|gozalti|yakalandi|siber operasyon|cokertil", 8, "OPERASYON"),
    (r"vulnerabilit|\bflaw|\bbug\b|zafiyet|guvenlik acig|acik bulundu", 5, "ZAFİYET"),
    (r"hacked|hacker|\bhack|siber saldiri|cyberattack|cyber[- ]attack|cyber incident|siber guvenlik olay", 6, "SALDIRI"),
    (r"\bbillion|milyar", 12, "MİLYAR"),
    (r"\bmillion|milyon", 9, "MİLYON"),
    (r"crypto|bitcoin|ethereum|kripto|wallet drain|cuzdan", 5, "KRİPTO"),
    (r"\bai\b|artificial intelligence|yapay zeka|chatgpt|\bllm|deepfake|openai|gemini|claude", 5, "YAPAY ZEKA"),
]
RULES = [(re.compile(p), w, label) for p, w, label in _RULES_SRC]
LABEL_WEIGHT = {label: w for _, w, label in RULES}
# Tek başına "siber güvenlik haberi" saymaya yetmeyen etiketler
NON_SECURITY = {"MİLYAR", "MİLYON", "YAPAY ZEKA", "KRİPTO"}
SECURITY_LABELS = set(LABEL_WEIGHT) - NON_SECURITY
SCALE_LABELS = {"MİLYAR", "MİLYON"}
TECHNICAL_ONLY = {"ZAFİYET", "KRİTİK SEVİYE", "RCE", "CISA KEV"}

BRANDS = [
    "microsoft", "windows", "google", "chrome", "android", "apple", "iphone", "ios", "macos",
    "whatsapp", "instagram", "facebook", "meta", "telegram", "tiktok", "amazon", "aws", "tesla",
    "openai", "chatgpt", "samsung", "nvidia", "netflix", "discord", "steam", "spotify", "paypal",
    "cisco", "fortinet", "ivanti", "vmware", "citrix", "palo alto", "crowdstrike", "okta", "github",
    "linkedin", "youtube", "x.com", "twitter", "uber", "visa", "mastercard", "fbi", "europol", "nato",
    "pentagon", "nasa", "playstation", "xbox", "roblox", "minecraft", "binance", "coinbase",
    # Türkiye
    "e-devlet", "edevlet", "turkcell", "turk telekom", "vodafone", "ziraat", "garanti", "is bankasi",
    "akbank", "yapi kredi", "halkbank", "vakifbank", "trendyol", "hepsiburada", "getir", "yemeksepeti",
    "papara", "mhrs", "osym", "sgk", "ptt", "thy", "turkish airlines", "aselsan", "baykar", "btk", "usom",
    "kvkk", "emniyet", "mit",
]
_BRAND_RE = re.compile(r"(?<![a-z0-9])(" + "|".join(re.escape(b) for b in BRANDS) + r")(?![a-z0-9])")
_X_RE = re.compile(r"(?<![a-z0-9])x(\.com| corp| platform| hesap| sosyal medya)")
_TR_RE = re.compile(
    r"turkiye|\bturkey\b|\bturkish\b|istanbul|ankara|izmir|e-?devlet|\busom\b|\bbtk\b|\bkvkk\b|"
    r"turkcell|turk telekom|ziraat|garanti bbva|is bankasi|akbank|yapi kredi|trendyol|hepsiburada|"
    r"yemeksepeti|\bmhrs\b|\bosym\b|\bsgk\b|\bptt\b|\bmit\b|emniyet genel")
_CVE_RE = re.compile(r"cve-\d{4}-\d{4,7}")


@dataclass
class Analysis:
    labels: list[str] = field(default_factory=list)
    brands: list[str] = field(default_factory=list)
    cves: list[str] = field(default_factory=list)
    tr: bool = False

    @property
    def security_hit(self) -> bool:
        return any(label in SECURITY_LABELS for label in self.labels) or bool(self.cves)


def analyze(text: str) -> Analysis:
    f = fold(text)
    labels = []
    for rx, _w, label in RULES:
        if label not in labels and rx.search(f):
            labels.append(label)
    brands = ["x"] if _X_RE.search(f) else []
    for m in _BRAND_RE.finditer(f):
        if m.group(1) not in brands:
            brands.append(m.group(1))
    cves = sorted({c.upper() for c in _CVE_RE.findall(f)})
    return Analysis(labels=labels, brands=brands, cves=cves, tr=bool(_TR_RE.search(f)))
