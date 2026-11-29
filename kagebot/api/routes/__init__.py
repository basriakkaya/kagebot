"""REST uç noktaları. Her modül kendi konusunun uçlarını register(r, app) ile ekler.

  news.py          /api/news /api/queue /api/image /api/refresh /api/status-set /api/post /api/post-save
  sources.py       /api/sources /api/sources-reset
  integrations.py  /api/integrations /api/integrations-test /api/send
  cve.py           /api/cve /api/cve-config /api/cve-scan /api/cve-seen /api/cve-send
  system.py        /api/status /api/settings /api/info /api/ai-prompt /api/ollama-test /api/shutdown

Yazma uçları (POST) yalnızca KageBot arayüzünden gelen isteklerle çalışır (bkz. api/server.py).
"""
from __future__ import annotations

from ..router import Router
from . import cve, integrations, news, sources, system


def build_router(app) -> Router:
    """app: kagebot.app.App (servis konteyneri)."""
    r = Router()
    for module in (news, sources, integrations, cve, system):
        module.register(r, app)
    return r
