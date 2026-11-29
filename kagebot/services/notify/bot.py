"""Telegram komutları: uzun yoklama (getUpdates) ile /son /tr /kritik /ara /cve /durum.
Yalnızca ayarlı sohbet kimlikleri yanıt alır; yabancı sohbetlere sadece kendi kimliği söylenir."""
from __future__ import annotations

import html
import threading
import time

from ...config import IntegrationStore
from ...domain.text import fold
from ...ingest.http import HttpClient
from ...log import log
from .clients import Telegram
from .format import SEV_EMOJI, TG_TEXT, _cut


class TelegramBot:
    def __init__(self, store: IntegrationStore, http: HttpClient, ranking, state=None):
        self.store, self.http, self.ranking, self.state = store, http, ranking, state
        self.cve = None                           # CveService, App bağlar
        self.seen_chats: dict[str, dict] = {}     # bota yazan sohbetler (chat id bulmak için)
        self._stop = threading.Event()
        self._poller: threading.Thread | None = None

    def start(self) -> None:
        if self._poller and self._poller.is_alive():
            return
        self._stop.clear()
        self._poller = threading.Thread(target=self._poll, daemon=True, name="kagebot-telegram")
        self._poller.start()

    def stop(self) -> None:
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
            from ... import __version__
            last = getattr(self.state, "last_refresh", None)
            ago = f"{int((time.time() - last) / 60)} dk önce" if last else "henüz yok"
            return f"KageBot {__version__} çalışıyor\nSon senkron: {ago}"
        if cmd == "/id":
            return "Bu sohbet zaten yetkili."
        return "Bilinmeyen komut. /yardim yaz."
