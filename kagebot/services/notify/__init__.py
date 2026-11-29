"""
Bildirimler: Telegram (bot) ve Discord (webhook).

  format.py   → Telegram HTML / Discord embed metinleri (saf fonksiyonlar)
  clients.py  → Telegram Bot API ve Discord webhook istemcileri
  service.py  → hedef seçimi, elle/otomatik gönderim, tekrar gönderim engeli, CVE bildirimi
  bot.py      → Telegram komutları (/son /tr /kritik /ara /cve /durum), yalnızca ayarlı sohbet

Hiçbir veri Telegram/Discord dışında bir yere gitmez; token ve webhook yalnızca kullanıcının veri klasöründe durur.
"""
from .clients import Discord, NotifyError, Telegram
from .format import TG_CAPTION, TG_TEXT, discord_news, telegram_news
from .service import NotifyService

__all__ = ["Discord", "NotifyError", "NotifyService", "TG_CAPTION", "TG_TEXT", "Telegram", "discord_news", "telegram_news"]
