"""Haberler: listeler, kuyruk, durum değişikliği, post taslağı, görsel, senkron."""
from __future__ import annotations

from ...config import WEB_DIR
from ...services.images import TOPICS, topic_for
from ...storage.repository import STATUSES
from ..router import HttpError, RawResponse, Request, Router


SORTS = {
    "ig": lambda d: (-d["ig"], -d["score"]),
    "time": lambda d: -d["published"],
    "score": lambda d: (-d["score"], -d["published"]),
}


def register(r: Router, app) -> None:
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
