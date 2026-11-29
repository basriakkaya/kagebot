"""Bildirim servisi: hedef seçimi, elle/otomatik gönderim, tekrar gönderim engeli, CVE bildirimi."""
from __future__ import annotations

import html
import threading
import time

from ...config import SEVERITY_ORDER, IntegrationStore
from ...domain.text import fold
from ...ingest.http import HttpClient
from ...log import log
from ...storage import ItemRepository
from .bot import TelegramBot
from .clients import Discord, NotifyError, Telegram
from .format import TG_CAPTION, TG_TEXT, discord_cve, discord_news, telegram_cve, telegram_news

GAP = {"telegram": 1.1, "discord": 0.6}   # hız sınırına takılmamak için gönderimler arası bekleme


class NotifyService:
    def __init__(self, store: IntegrationStore, repo: ItemRepository, http: HttpClient, settings, ranking, images,
                 state=None):
        self.store, self.repo, self.http, self.settings = store, repo, http, settings
        self.ranking, self.images, self.state = ranking, images, state
        self._lock = threading.Lock()
        self.bot = TelegramBot(store, http, ranking, state)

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
                tg, emb = telegram_cve(c, brand), discord_cve(c, brand)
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

    # ── Telegram komut botu (bot.py) ──
    @property
    def cve(self):
        return self.bot.cve

    @cve.setter
    def cve(self, value) -> None:
        self.bot.cve = value

    @property
    def seen_chats(self) -> dict:
        return self.bot.seen_chats

    def start_bot(self) -> None:
        self.bot.start()

    def stop_bot(self) -> None:
        self.bot.stop()

    def command_reply(self, cmd: str, arg: str) -> str:
        return self.bot.command_reply(cmd, arg)

    def _command(self, tg: Telegram, chat_id: str, text: str, cfg: dict) -> None:
        self.bot._command(tg, chat_id, text, cfg)
