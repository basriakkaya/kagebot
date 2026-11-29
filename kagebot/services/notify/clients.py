"""Telegram Bot API ve Discord webhook istemcileri (yalnızca stdlib HTTP)."""
from __future__ import annotations

import json
import time

from ...ingest.http import HttpClient
from .format import TG_CAPTION

TG_API = "https://api.telegram.org/bot{token}/{method}"


class NotifyError(Exception):
    pass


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


