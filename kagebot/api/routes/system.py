"""Sistem: canlı durum, ayarlar, sürüm, Ollama testi, yapay zekâ kurulum metni, kapatma."""
from __future__ import annotations

import time

from ... import __version__
from ...config import PKG_DIR
from ..router import HttpError, Request, Router


def register(r: Router, app) -> None:
    @r.get("/api/status")
    def status(req: Request):
        snap = app.state.snapshot(req.int("since", 0, 0))
        return {**snap, "counts": app.repo.counts_by_region(), "now": time.time(), "app": __version__}

    @r.get("/api/settings")
    def settings(req: Request):
        return app.settings.get()

    @r.get("/api/info")
    def info(req: Request):
        return {"version": __version__, "data_dir": str(app.paths.home), "platform": app.platform,
                "secrets": {"backend": app.secrets.backend, "label": app.secrets.label, "encrypted": app.secrets.encrypted},
                "update": app.updates.status()}

    @r.get("/api/update")
    def update(req: Request):
        """Güncelleme durumu (önbellekten; GitHub'a gitmez)."""
        return app.updates.status()

    @r.get("/api/ai-prompt")
    def ai_prompt(req: Request):
        """Yapay zekâ asistanına yapıştırılacak kurulum metni (docs/AI_KURULUM.md ile aynı)."""
        return {"text": (PKG_DIR / "data" / "ai_kurulum.txt").read_text(encoding="utf-8")}

    @r.post("/api/shutdown")
    def shutdown(req: Request):
        """'kagebot kapat' komutu: yalnızca veri klasöründeki anahtarı bilen kapatabilir."""
        if not app.shutdown_token_ok(str(req.body.get("token") or "")):
            raise HttpError(403, "yetkisiz")
        app.shutdown()
        return {"ok": True}

    @r.post("/api/settings")
    def settings_save(req: Request):
        s = app.settings.update(req.body)
        app.sync.wake()
        return s

    @r.post("/api/update-check")
    def update_check(req: Request):
        """'Şimdi denetle' düğmesi: GitHub'daki son sürüme hemen bak."""
        return app.updates.check()

    @r.post("/api/ollama-test")
    def ollama_test(req: Request):
        return app.posts.test_ollama()

    # ── entegrasyonlar: Telegram / Discord ──
