"""
Bildirimler: Telegram (bot) ve Discord (webhook).

  · Elle gönderim   → haber listesinden ya da post düzenleyiciden (kart PNG'si ile)
  · Otomatik        → her senkrondan sonra kurala uyan yeni haberler (seviye, bölge, anahtar kelime)
  · CVE takibi      → izlenen firmalarda yeni CVE (bkz. services/cve.py)
  · Telegram komut  → /son /kritik /tr /cve /ara /durum (yalnızca ayarlı sohbetten)

Aynı haber/CVE aynı hedefe ikinci kez gönderilmez (deliveries tablosu). Hiçbir veri
Telegram/Discord dışında bir yere gitmez; token ve webhook yalnızca kullanıcının veri klasöründe durur.
"""
from __future__ import annotations

import html
import json
import threading
import time
from datetime import datetime, timezone

from ..config import SEVERITY_ORDER, IntegrationStore
from ..domain.text import fold
from ..ingest.http import HttpClient
from ..log import log
from ..storage import ItemRepository

TG_API = "https://api.telegram.org/bot{token}/{method}"
SEV_EMOJI = {"KRİTİK": "🚨", "YÜKSEK": "⚠️", "ORTA": "🛡️", "DÜŞÜK": "📡"}
SEV_COLOR = {"KRİTİK": 0xFF1F3D, "YÜKSEK": 0xFFB000, "ORTA": 0x00E5FF, "DÜŞÜK": 0x6B7280}
REGION = {"world": "Dünya", "tr": "Türkiye"}
TG_TEXT, TG_CAPTION = 4096, 1024          # Telegram sınırları
GAP = {"telegram": 1.1, "discord": 0.6}   # hız sınırına takılmamak için gönderimler arası bekleme


class NotifyError(Exception):
    pass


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


# ───────────────────────── istemciler ─────────────────────────
class Telegram:
    def __init__(self, http: HttpClient, token: str):
        self.http, self.token = http, token

    def call(self, method: str, payload: dict | None = None, files: dict | None = None, timeout: float = 30) -> dict:
        if not self.token:
            raise NotifyError("Telegram bot token girilmemiş")
        url = TG_API.format(token=self.token, method=method)
        if files:
            code, body = self.http.send_multipart(url, payload or {}, files, timeout)
        else:
            code, body = self.http.send_json(url, payload or {}, timeout)
        try:
            j = json.loads(body or b"{}")
        except ValueError:
            j = {}
        if code != 200 or not j.get("ok"):
            desc = j.get("description") or f"HTTP {code}"
            if code == 401:
                desc = "token geçersiz (BotFather'dan aldığın token'ı kontrol et)"
            elif "chat not found" in desc.lower():
                desc = "sohbet bulunamadı (bota /start yaz ya da botu kanala yönetici olarak ekle)"
            raise NotifyError("Telegram: " + desc)
        return j.get("result")

    def send(self, chat_id: str, text: str, image: bytes | None = None) -> None:
        if image:
            cap = text if len(text) <= TG_CAPTION else None
            self.call("sendPhoto", {"chat_id": chat_id, "caption": cap or "", "parse_mode": "HTML"},
                      {"photo": ("kagebot.png", image, "image/png")}, timeout=90)
            if cap is None:                      # uzun metin: görselin ardından ayrı mesaj
                self.call("sendMessage", {"chat_id": chat_id, "text": text, "parse_mode": "HTML",
                                          "disable_web_page_preview": True})
        else:
            self.call("sendMessage", {"chat_id": chat_id, "text": text, "parse_mode": "HTML",
                                      "disable_web_page_preview": False})


class Discord:
    def __init__(self, http: HttpClient, webhook: str, username: str = "KageBot"):
        self.http, self.webhook, self.username = http, webhook, username or "KageBot"

    def send(self, embed: dict, content: str = "", image: bytes | None = None, image_name: str = "kagebot.png") -> None:
        if not self.webhook:
            raise NotifyError("Discord webhook adresi girilmemiş")
        payload = {"username": self.username, "content": content, "embeds": [embed],
                   "allowed_mentions": {"parse": []}}
        url = self.webhook + ("&" if "?" in self.webhook else "?") + "wait=true"
        if image:
            code, body = self.http.send_multipart(url, {"payload_json": json.dumps(payload, ensure_ascii=False)},
                                                  {"files[0]": (image_name, image, "image/png")}, 90)
        else:
            code, body = self.http.send_json(url, payload)
        if code == 429:
            try:
                time.sleep(min(5.0, float(json.loads(body).get("retry_after", 1))))
            except ValueError:
                time.sleep(2)
            return self.send(embed, content, image, image_name)
        if code not in (200, 204):
            msg = body.decode("utf-8", "replace")[:200]
            if code in (401, 404):
                msg = "webhook geçersiz ya da silinmiş"
            raise NotifyError(f"Discord: {msg} (HTTP {code})")


# ───────────────────────── servis ─────────────────────────
class NotifyService:
    def __init__(self, store: IntegrationStore, repo: ItemRepository, http: HttpClient, settings, ranking, images,
                 state=None):
        self.store, self.repo, self.http, self.settings = store, repo, http, settings
        self.ranking, self.images, self.state = ranking, images, state
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._poller: threading.Thread | None = None
        self.seen_chats: dict[str, dict] = {}     # bota yazan sohbetler (chat id bulmak için)
        self.cve = None                           # CveService, App bağlar

    # ── hedefler ──
    def targets(self, only: list[str] | None = None) -> list[str]:
        c = self.store.get()
        out = []
        if c["telegram"]["enabled"] and c["telegram"]["token"] and c["telegram"]["chat_id"]:
            out.append("telegram")
        if c["discord"]["enabled"] and c["discord"]["webhook"]:
            out.append("discord")
        return [t for t in out if not only or t in only]

    def _brand(self) -> str:
        return self.settings.get().get("brand") or "@kagehaber"

    def _news_image(self, item: dict, cfg_key: str) -> bytes | None:
        if not self.store.get()[cfg_key].get("send_image", True):
            return None
        try:
            got = self.images.get(item)
            return got[0] if got else None
        except Exception:
            return None

    def send_to(self, target: str, *, text_tg: str, embed: dict, image: bytes | None, cfg: dict) -> None:
        if target == "telegram":
            Telegram(self.http, cfg["telegram"]["token"]).send(cfg["telegram"]["chat_id"], text_tg, image)
        elif target == "discord":
            if image:
                embed = {**embed, "image": {"url": "attachment://kagebot.png"}}
            Discord(self.http, cfg["discord"]["webhook"], cfg["discord"]["username"]).send(embed, image=image)

    def send_item(self, item: dict, only: list[str] | None = None, card_png: bytes | None = None,
                  force: bool = False) -> dict:
        """Bir haberi hedeflere gönderir. Dönüş: {hedef: "ok" | "zaten gönderildi" | hata metni}"""
        cfg, brand = self.store.get(), self._brand()
        result = {}
        targets = self.targets(only)
        if not targets:
            raise NotifyError("Açık ve ayarlı bir bildirim hedefi yok (Entegrasyonlar sekmesi)")
        for t in targets:
            if not force and self.repo.delivered(t, item["ids"]):
                result[t] = "zaten gönderildi"
                continue
            img = card_png or self._news_image(item, t)
            try:
                with self._lock:
                    self.send_to(t, text_tg=telegram_news(item, brand, TG_CAPTION if img else TG_TEXT),
                                 embed=discord_news(item, brand), image=img, cfg=cfg)
                    time.sleep(GAP[t])
                self.repo.mark_delivered(t, item["ids"], item["title"])
                result[t] = "ok"
            except Exception as e:
                self.repo.mark_delivered(t, item["ids"][:1], item["title"], ok=False, info=str(e))
                result[t] = str(e)
                log("bildirim hatası:", t, e)
        return result

    def test(self, target: str) -> str:
        cfg = self.store.get()
        if target == "telegram":
            tg = Telegram(self.http, cfg["telegram"]["token"])
            me = tg.call("getMe")
            if not cfg["telegram"]["chat_id"]:
                return f"Bot bağlandı: @{me.get('username')}. Şimdi sohbet kimliğini gir (bota /start yaz, “Sohbetleri bul”a bas)."
            tg.send(cfg["telegram"]["chat_id"], f"✅ <b>KageBot bağlandı</b>\nBu sohbete siber haber bildirimleri gelecek.\n{html.escape(self._brand())}")
            return f"Test mesajı gönderildi (@{me.get('username')})"
        if target == "discord":
            Discord(self.http, cfg["discord"]["webhook"], cfg["discord"]["username"]).send(
                {"title": "✅ KageBot bağlandı", "description": "Bu kanala siber haber bildirimleri gelecek.",
                 "color": 0xFF1F3D, "footer": {"text": f"KageBot · {self._brand()}"}})
            return "Test mesajı gönderildi"
        raise NotifyError("bilinmeyen hedef")

    # ── CVE bildirimi ──
    def cve_wanted(self, c: dict) -> bool:
        rule = self.store.get()["cve"]
        return rule["enabled"] and ((c.get("cvss") or 0) >= rule["min_cvss"] or (rule["kev_always"] and c.get("kev")))

    def send_cves(self, cves: list[dict], force: bool = False) -> dict:
        """Yeni CVE'leri gönderir (en fazla 10 tekil mesaj, kalanı özet). force: kuralları atla (elle gönderim)."""
        targets = self.targets()
        wanted = [c for c in cves if force or self.cve_wanted(c)]
        if not targets or not wanted:
            return {}
        cfg, brand, e = self.store.get(), self._brand(), html.escape
        wanted.sort(key=lambda c: (-(1 if c.get("kev") else 0), -(c.get("cvss") or 0)))
        result = {}
        for t in targets:
            todo = [c for c in wanted if force or not self.repo.delivered(t, ["cve:" + c["id"]])]
            for c in todo[:10]:
                sev = c.get("severity") or "-"
                tg = (f"{'🔥 <b>AKTİF İSTİSMAR</b> · ' if c.get('kev') else ''}🧬 <b>{e(c['id'])}</b> · CVSS {c.get('cvss') or '-'} {e(sev)}\n"
                      f"🏢 {e(c.get('vendor') or c.get('watch') or '')}" + (f" · {e(_cut(c.get('products') or '', 120))}" if c.get("products") else "") + "\n\n"
                      f"{e(_cut(c.get('summary') or '', 700))}\n\n"
                      + (f"📈 EPSS %{round((c.get('epss') or 0) * 100, 1)}\n" if c.get("epss") is not None else "")
                      + f'🔗 <a href="https://nvd.nist.gov/vuln/detail/{e(c["id"])}">NVD</a> · {e(brand)}')
                color = 0xFF1F3D if (c.get("kev") or (c.get("cvss") or 0) >= 9) else 0xFFB000 if (c.get("cvss") or 0) >= 7 else 0x00E5FF
                emb = {"title": f"{'🔥 ' if c.get('kev') else ''}{c['id']} · CVSS {c.get('cvss') or '-'}",
                       "url": f"https://nvd.nist.gov/vuln/detail/{c['id']}",
                       "description": _cut(c.get("summary") or "", 1200), "color": color,
                       "fields": [{"name": "Firma", "value": _cut(c.get("vendor") or c.get("watch") or "-", 200), "inline": True},
                                  {"name": "Önem", "value": sev or "-", "inline": True},
                                  {"name": "CISA KEV", "value": "Evet, aktif istismar" if c.get("kev") else "Hayır", "inline": True}]
                       + ([{"name": "Ürünler", "value": _cut(c["products"], 900), "inline": False}] if c.get("products") else []),
                       "footer": {"text": f"KageBot CVE takibi · {brand}"}}
                try:
                    with self._lock:
                        self.send_to(t, text_tg=tg, embed=emb, image=None, cfg=cfg)
                        time.sleep(GAP[t])
                    self.repo.mark_delivered(t, ["cve:" + c["id"]], c["id"] + " " + (c.get("summary") or "")[:120])
                    result[c["id"]] = "ok"
                except Exception as ex:
                    result[c["id"]] = str(ex)
                    log("CVE bildirimi:", t, ex)
            rest = todo[10:]
            if rest:
                ids = ", ".join(c["id"] for c in rest[:30])
                try:
                    self.send_to(t, text_tg=f"🧬 <b>{len(rest)} CVE daha</b>\n{e(ids)}",
                                 embed={"title": f"{len(rest)} CVE daha", "description": ids, "color": 0x6B7280}, image=None, cfg=cfg)
                    for c in rest:
                        self.repo.mark_delivered(t, ["cve:" + c["id"]], c["id"])
                except Exception as ex:
                    log("CVE özet bildirimi:", ex)
        return result

    # ── otomatik gönderim (senkron sonrası) ──
    def matches(self, item: dict, rule: dict) -> bool:
        if SEVERITY_ORDER.index(item["severity"]) < SEVERITY_ORDER.index(rule["min_severity"]):
            return False
        if item.get("region") not in rule["regions"]:
            return False
        kws = [fold(k) for k in rule.get("keywords") or [] if k.strip()]
        if kws:
            hay = fold(" ".join([item["title"], item.get("summary") or "", " ".join(item.get("brands", [])),
                                 " ".join(item.get("cves", []))]))
            if not any(k in hay for k in kws):
                return False
        return item.get("status") != "hidden"

    def auto_after_sync(self, since: float) -> int:
        cfg = self.store.get()
        rule = cfg["auto"]
        if not rule["enabled"] or not self.targets():
            return 0
        # yalnızca son 12 saatte yayımlanmış haberler (açılışta geçmiş haberlerle sel olmasın)
        fresh = [it for r in rule["regions"] for it in self.ranking.ranked(r, 1)
                 if it.get("published", 0) >= time.time() - 12 * 3600 and self.matches(it, rule)]
        fresh.sort(key=lambda it: -it["score"])
        sent = 0
        for it in fresh:
            if sent >= rule["max_per_sync"]:
                break
            if all(self.repo.delivered(t, it["ids"]) for t in self.targets()):
                continue
            res = self.send_item(it)
            if any(v == "ok" for v in res.values()):
                sent += 1
        if sent:
            log(f"otomatik bildirim: {sent} haber gönderildi")
            if self.state:
                self.state.push_event(f"Bildirim · {sent} haber Telegram/Discord'a gönderildi", "ok")
        return sent

    # ── Telegram komutları (uzun yoklama) ──
    def start_bot(self) -> None:
        if self._poller and self._poller.is_alive():
            return
        self._stop.clear()
        self._poller = threading.Thread(target=self._poll, daemon=True, name="kagebot-telegram")
        self._poller.start()

    def stop_bot(self) -> None:
        self._stop.set()

    def _poll(self) -> None:
        offset, backoff = 0, 2
        while not self._stop.is_set():
            cfg = self.store.get()["telegram"]
            if not (cfg["enabled"] and cfg["token"] and cfg["commands"]):
                self._stop.wait(15)
                continue
            try:
                tg = Telegram(self.http, cfg["token"])
                ups = tg.call("getUpdates", {"offset": offset, "timeout": 25, "allowed_updates": ["message", "channel_post"]},
                              timeout=35) or []
                backoff = 2
                for u in ups:
                    offset = max(offset, u["update_id"] + 1)
                    msg = u.get("message") or u.get("channel_post") or {}
                    chat = msg.get("chat") or {}
                    if chat.get("id") is not None:
                        self.seen_chats[str(chat["id"])] = {"id": str(chat["id"]), "type": chat.get("type"),
                                                            "title": chat.get("title") or chat.get("username") or chat.get("first_name") or ""}
                    text = (msg.get("text") or "").strip()
                    if text.startswith("/"):
                        self._command(tg, str(chat.get("id")), text, cfg)
            except Exception as e:
                log("telegram komut döngüsü:", type(e).__name__, str(e)[:120])
                self._stop.wait(backoff)
                backoff = min(60, backoff * 2)

    def _command(self, tg: Telegram, chat_id: str, text: str, cfg: dict) -> None:
        allowed = {c.strip() for c in str(cfg["chat_id"]).split(",") if c.strip()}
        cmd, _, arg = text.partition(" ")
        cmd = cmd.split("@")[0].lower()
        if chat_id not in allowed:
            if cmd in ("/start", "/id"):
                tg.call("sendMessage", {"chat_id": chat_id, "text": f"Bu sohbetin kimliği: {chat_id}\n"
                                        "KageBot'ta Entegrasyonlar → Telegram → Sohbet kimliği alanına yaz."})
            return
        reply = self.command_reply(cmd, arg.strip())
        for part in [reply[i:i + TG_TEXT] for i in range(0, len(reply), TG_TEXT)] or ["-"]:
            tg.call("sendMessage", {"chat_id": chat_id, "text": part, "parse_mode": "HTML", "disable_web_page_preview": True})

    def command_reply(self, cmd: str, arg: str) -> str:
        e = html.escape

        def news_list(items, n=5):
            if not items:
                return "Bu ölçüte uyan haber yok."
            out = []
            for i, it in enumerate(items[:n], 1):
                out.append(f"{i}. {SEV_EMOJI.get(it['severity'], '')} <b>{e(it['title'])}</b>\n"
                           f"   {it['severity']} · önem {it['score']} · <a href=\"{e(it['link'])}\">{e(it['sources'][0])}</a>")
            return "\n\n".join(out)

        n = max(1, min(10, int(arg))) if arg.isdigit() else 5
        if cmd in ("/start", "/yardim", "/help"):
            return ("<b>KageBot komutları</b>\n"
                    "/son [n] — en önemli dünya haberleri\n/tr [n] — Türkiye haberleri\n"
                    "/kritik — kritik seviye haberler\n/ara kelime — haberlerde ara\n"
                    "/cve [firma] — izlenen firmalardaki son CVE'ler\n/durum — KageBot durumu\n/id — bu sohbetin kimliği")
        if cmd == "/son":
            return "<b>Dünya · en önemli</b>\n\n" + news_list(self.ranking.ranked("world", 1) or self.ranking.ranked("world", 3), n)
        if cmd == "/tr":
            return "<b>Türkiye · en önemli</b>\n\n" + news_list(self.ranking.ranked("tr", 1) or self.ranking.ranked("tr", 3), n)
        if cmd == "/kritik":
            items = [it for r in ("world", "tr") for it in self.ranking.ranked(r, 3) if it["severity"] == "KRİTİK"]
            return "<b>Kritik seviye</b>\n\n" + news_list(sorted(items, key=lambda x: -x["score"]), 8)
        if cmd == "/ara":
            if not arg:
                return "Kullanım: /ara fidye"
            k = fold(arg)
            items = [it for r in ("world", "tr") for it in self.ranking.ranked(r, 7)
                     if k in fold(it["title"] + " " + (it.get("summary") or ""))]
            return f"<b>“{e(arg)}” araması</b>\n\n" + news_list(sorted(items, key=lambda x: -x["score"]), 8)
        if cmd == "/cve":
            if not self.cve:
                return "CVE takibi kapalı."
            rows = self.cve.list(vendor=arg or None, limit=8)
            if not rows:
                return "İzlenen firmalarda son dönemde CVE yok." if not arg else f"“{e(arg)}” için CVE yok."
            return "<b>Son CVE'ler</b>\n\n" + "\n\n".join(
                f"{'🔥 ' if r['kev'] else ''}<code>{e(r['id'])}</code> · CVSS {r['cvss'] or '-'} · {e(r['vendor'])}\n"
                f"   {e(_cut(r['summary'], 160))}" for r in rows)
        if cmd == "/durum":
            from .. import __version__
            last = getattr(self.state, "last_refresh", None)
            ago = f"{int((time.time() - last) / 60)} dk önce" if last else "henüz yok"
            return f"KageBot {__version__} çalışıyor\nSon senkron: {ago}"
        if cmd == "/id":
            return "Bu sohbet zaten yetkili."
        return "Bilinmeyen komut. /yardim yaz."
