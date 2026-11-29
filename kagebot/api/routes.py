"""REST uç noktaları. İş mantığı servislerde; burada yalnızca giriş doğrulama ve yanıt biçimi var."""
from __future__ import annotations

import time

from .. import __version__
from ..config import WEB_DIR
from ..services.images import TOPICS, topic_for
from ..storage.repository import STATUSES
from .router import HttpError, RawResponse, Request, Router

SORTS = {
    "ig": lambda d: (-d["ig"], -d["score"]),
    "time": lambda d: -d["published"],
    "score": lambda d: (-d["score"], -d["published"]),
}


def build_router(app) -> Router:
    """app: kagebot.app.App (servis konteyneri)."""
    r = Router()

    # ── okuma ──
    @r.get("/api/news")
    def news(req: Request):
        region = req.query.get("region", "world")
        if region not in ("world", "tr"):
            raise HttpError(400, "region 'world' veya 'tr' olmalı")
        data = app.ranking.ranked(region, req.int("days", 3, 1, 14))
        status = req.query.get("status", "active")
        if status == "active":
            data = [d for d in data if d["status"] in ("new", "queued")]
        elif status != "all":
            data = [d for d in data if d["status"] == status]
        data = sorted(data, key=SORTS.get(req.query.get("sort", "score"), SORTS["score"]))
        return {"items": data[:300], "total": len(data)}

    @r.get("/api/queue")
    def queue(req: Request):
        return {"items": app.ranking.by_status(req.query.get("status", "queued"))}

    @r.get("/api/status")
    def status(req: Request):
        snap = app.state.snapshot(req.int("since", 0, 0))
        return {**snap, "counts": app.repo.counts_by_region(), "now": time.time(), "app": __version__}

    @r.get("/api/sources")
    def sources(req: Request):
        return {"sources": app.sources.all(), "status": app.state.snapshot()["source_status"]}

    @r.get("/api/settings")
    def settings(req: Request):
        return app.settings.get()

    @r.get("/api/info")
    def info(req: Request):
        return {"version": __version__, "data_dir": str(app.paths.home), "platform": app.platform}

    @r.post("/api/shutdown")
    def shutdown(req: Request):
        """'kagebot kapat' komutu: yalnızca veri klasöründeki anahtarı bilen kapatabilir."""
        if not app.shutdown_token_ok(str(req.body.get("token") or "")):
            raise HttpError(403, "yetkisiz")
        app.shutdown()
        return {"ok": True}

    @r.get("/api/image")
    def image(req: Request):
        """Post kartı arka planı için haberin görseli (aynı kaynaktan; canvas dışa aktarılabilsin)."""
        it = app.ranking.find(str(req.query.get("id")))
        if not it:
            raise HttpError(404, "haber bulunamadı")
        topic = str(req.query.get("topic") or "")
        got = None if topic else app.images.get(it)
        if got:
            app.state.bump()                 # bulunan görsel adresi kayda geçti
            return RawResponse(got[0], got[1], headers={"X-Kage-Image": "news"})
        # haber görseli yok (ya da konu görseli istendi): konuya uygun hazır arka plan
        if topic not in TOPICS:
            topic = topic_for(it.get("labels"))
        f = WEB_DIR / "assets" / "topics" / f"{topic}.jpg"
        if not f.is_file():
            raise HttpError(404, "bu haber için görsel bulunamadı")
        return RawResponse(f.read_bytes(), "image/jpeg", headers={"X-Kage-Image": "topic:" + topic})

    # ── yazma ──
    @r.post("/api/refresh")
    def refresh(req: Request):
        ok, msg = app.sync.refresh_async()
        return {"ok": ok, "msg": msg}

    @r.post("/api/status-set")
    def status_set(req: Request):
        st = req.body.get("status")
        if st not in STATUSES:
            raise HttpError(400, "geçersiz durum")
        app.repo.set_status([str(i) for i in req.body.get("ids") or []], st)
        app.state.bump()
        return {"ok": True}

    @r.post("/api/post")
    def post(req: Request):
        it = app.ranking.find(str(req.body.get("id")))
        if not it:
            raise HttpError(404, "haber bulunamadı")
        use_ai = bool(req.body.get("ai")) and app.settings.get()["ollama_enabled"]
        if it.get("post") and not req.body.get("regen") and not use_ai:
            return {"item": it, "post": it["post"]}
        if use_ai:
            try:
                return {"item": it, "post": app.posts.ai(it)}
            except Exception as e:
                raise HttpError(502, f"Ollama hatası: {e}")
        return {"item": it, "post": app.posts.template(it)}

    @r.post("/api/post-save")
    def post_save(req: Request):
        app.repo.save_post(str(req.body.get("id")), req.body.get("post") or {})
        app.state.bump()
        return {"ok": True}

    @r.post("/api/sources")
    def sources_save(req: Request):
        srcs = req.body.get("sources")
        if not isinstance(srcs, list):
            raise HttpError(400, "liste bekleniyor")
        clean = app.sources.save(srcs)
        app.state.bump()
        return {"ok": True, "sources": clean}

    @r.post("/api/sources-reset")
    def sources_reset(req: Request):
        srcs = app.sources.reset()
        app.state.bump()
        return {"ok": True, "sources": srcs}

    @r.post("/api/settings")
    def settings_save(req: Request):
        s = app.settings.update(req.body)
        app.sync.wake()
        return s

    @r.post("/api/ollama-test")
    def ollama_test(req: Request):
        return app.posts.test_ollama()

    return r
