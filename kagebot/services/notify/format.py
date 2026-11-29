"""Bildirim biçimlendirme: Telegram (HTML) ve Discord (embed) metinleri. Saf fonksiyonlar."""
from __future__ import annotations

import html
import time
from datetime import datetime, timezone

SEV_EMOJI = {"KRİTİK": "🚨", "YÜKSEK": "⚠️", "ORTA": "🛡️", "DÜŞÜK": "📡"}
SEV_COLOR = {"KRİTİK": 0xFF1F3D, "YÜKSEK": 0xFFB000, "ORTA": 0x00E5FF, "DÜŞÜK": 0x6B7280}
REGION = {"world": "Dünya", "tr": "Türkiye"}
TG_TEXT, TG_CAPTION = 4096, 1024          # Telegram sınırları
NVD_URL = "https://nvd.nist.gov/vuln/detail/{}"


def _cut(s: str, n: int) -> str:
    s = (s or "").strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def _tags(item: dict) -> str:
    out = ["#" + l.replace(" ", "").replace("-", "").lower() for l in item.get("labels", [])[:3]]
    return " ".join(out)


# ───────────────────────── biçimlendirme ─────────────────────────
def telegram_news(item: dict, brand: str, limit: int = TG_TEXT) -> str:
    e = html.escape
    srcs = item.get("sources") or []
    lines = [
        f"{SEV_EMOJI.get(item['severity'], '📡')} <b>{e(item['severity'])}</b> · {REGION.get(item.get('region'), '')}"
        f" · önem {item.get('score', 0)}",
        "",
        f"<b>{e(item['title'])}</b>",
    ]
    if item.get("summary"):
        lines += ["", e(_cut(item["summary"], 600))]
    if item.get("cves"):
        lines += ["", "🧬 " + ", ".join(f"<code>{e(c)}</code>" for c in item["cves"][:5])]
    src = f'<a href="{e(item["link"])}">{e(srcs[0] if srcs else "Haber")}</a>'
    if len(srcs) > 1:
        src += f" +{len(srcs) - 1} kaynak"
    lines += ["", f"🔗 {src}"]
    tags = _tags(item)
    lines += ["", (tags + " " if tags else "") + e(brand)]
    text = "\n".join(lines)
    if len(text) > limit:                    # özet kısaltılarak sınıra sığdırılır
        return telegram_news({**item, "summary": _cut(item.get("summary", ""), max(0, 600 - (len(text) - limit) - 20))},
                             brand, limit) if item.get("summary") else text[:limit]
    return text


def discord_news(item: dict, brand: str, image_name: str | None = None) -> dict:
    srcs = item.get("sources") or []
    fields = [
        {"name": "Seviye", "value": f"{SEV_EMOJI.get(item['severity'], '')} {item['severity']}", "inline": True},
        {"name": "Önem", "value": f"{item.get('score', 0)}/100", "inline": True},
        {"name": "Bölge", "value": REGION.get(item.get("region"), "-"), "inline": True},
        {"name": "Kaynaklar", "value": _cut(", ".join(srcs[:6]) + (f" +{len(srcs) - 6}" if len(srcs) > 6 else ""), 1000) or "-",
         "inline": False},
    ]
    if item.get("cves"):
        fields.append({"name": "CVE", "value": " ".join(f"`{c}`" for c in item["cves"][:6]), "inline": False})
    emb = {
        "title": _cut(item["title"], 256), "url": item["link"],
        "description": _cut(item.get("summary") or "", 1500),
        "color": SEV_COLOR.get(item["severity"], 0xFF1F3D), "fields": fields,
        "footer": {"text": f"KageBot · {brand}"},
        "timestamp": datetime.fromtimestamp(item.get("published") or time.time(), timezone.utc).isoformat(),
    }
    if image_name:
        emb["image"] = {"url": f"attachment://{image_name}"}
    return emb




def telegram_cve(c: dict, brand: str) -> str:
    e = html.escape
    sev = c.get("severity") or "-"
    return (f"{'🔥 <b>AKTİF İSTİSMAR</b> · ' if c.get('kev') else ''}🧬 <b>{e(c['id'])}</b> · CVSS {c.get('cvss') or '-'} {e(sev)}\n"
            f"🏢 {e(c.get('vendor') or c.get('watch') or '')}"
            + (f" · {e(_cut(c.get('products') or '', 120))}" if c.get("products") else "") + "\n\n"
            f"{e(_cut(c.get('summary') or '', 700))}\n\n"
            + (f"📈 EPSS %{round((c.get('epss') or 0) * 100, 1)}\n" if c.get("epss") is not None else "")
            + f'🔗 <a href="{NVD_URL.format(e(c["id"]))}">NVD</a> · {e(brand)}')


def discord_cve(c: dict, brand: str) -> dict:
    cvss = c.get("cvss") or 0
    color = 0xFF1F3D if (c.get("kev") or cvss >= 9) else 0xFFB000 if cvss >= 7 else 0x00E5FF
    fields = [{"name": "Firma", "value": _cut(c.get("vendor") or c.get("watch") or "-", 200), "inline": True},
              {"name": "Önem", "value": c.get("severity") or "-", "inline": True},
              {"name": "CISA KEV", "value": "Evet, aktif istismar" if c.get("kev") else "Hayır", "inline": True}]
    if c.get("products"):
        fields.append({"name": "Ürünler", "value": _cut(c["products"], 900), "inline": False})
    return {"title": f"{'🔥 ' if c.get('kev') else ''}{c['id']} · CVSS {c.get('cvss') or '-'}", "url": NVD_URL.format(c["id"]),
            "description": _cut(c.get("summary") or "", 1200), "color": color, "fields": fields,
            "footer": {"text": f"KageBot CVE takibi · {brand}"}}
