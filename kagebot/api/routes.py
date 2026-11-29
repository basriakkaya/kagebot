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

    @r.get("/api/ai-prompt")
    def ai_prompt(req: Request):
        """Yapay zekâ asistanına yapıştırılacak kurulum metni (docs/AI_KURULUM.md ile aynı)."""
        from ..config import PKG_DIR
        return {"text": (PKG_DIR / "data" / "ai_kurulum.txt").read_text(encoding="utf-8")}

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

    # ── entegrasyonlar: Telegram / Discord ──
    @r.get("/api/integrations")
    def integrations(req: Request):
        return {**app.integrations.public(), "deliveries": app.repo.recent_deliveries(25),
                "chats": list(app.notify.seen_chats.values())}

    @r.post("/api/integrations")
    def integrations_save(req: Request):
        try:
            return app.integrations.update(req.body)
        except ValueError as e:
            raise HttpError(400, str(e))

    @r.post("/api/integrations-test")
    def integrations_test(req: Request):
        try:
            return {"ok": True, "msg": app.notify.test(str(req.body.get("target")))}
        except Exception as e:
            return {"ok": False, "msg": str(e)}

    @r.post("/api/send")
    def send(req: Request):
        """Haberi Telegram/Discord'a gönder. card_png: post düzenleyicideki kartın PNG'si (base64, isteğe bağlı)."""
        it = app.ranking.find(str(req.body.get("id")))
        if not it:
            raise HttpError(404, "haber bulunamadı")
        png = None
        if req.body.get("card_png"):
            import base64
            raw = str(req.body["card_png"]).split(",", 1)[-1]
            try:
                png = base64.b64decode(raw, validate=True)
            except Exception:
                raise HttpError(400, "kart görseli okunamadı")
            if not png.startswith(b"\x89PNG"):
                raise HttpError(400, "kart görseli PNG değil")
        targets = req.body.get("targets") or None
        try:
            res = app.notify.send_item(it, targets, png, force=bool(req.body.get("force")))
        except Exception as e:
            raise HttpError(400, str(e))
        return {"ok": any(v == "ok" for v in res.values()), "result": res}

    # ── CVE takibi ──
    @r.get("/api/cve")
    def cve_list(req: Request):
        rows = app.cve.list(vendor=req.query.get("vendor") or None, min_cvss=float(req.query.get("min_cvss") or 0),
                            kev_only=req.query.get("kev") == "1", days=req.int("days", 30, 1, 365),
                            q=(req.query.get("q") or "").strip()[:80])
        return {"items": rows, "config": app.cve.public_config(), "stats": app.cve.stats()}

    @r.post("/api/cve-config")
    def cve_config(req: Request):
        cfg = app.cve.update_config(req.body)
        app.cve.wake()
        return cfg

    @r.post("/api/cve-scan")
    def cve_scan(req: Request):
        if app.cve.scanning:
            return {"ok": False, "msg": "tarama zaten sürüyor"}
        if not app.cve.config()["items"]:
            return {"ok": False, "msg": "önce izlenecek bir firma ekle"}
        import threading
        threading.Thread(target=app.cve.scan, daemon=True, name="kagebot-cve-scan").start()
        return {"ok": True, "msg": "tarama başladı"}

    @r.post("/api/cve-seen")
    def cve_seen(req: Request):
        app.cve.mark_seen(req.body.get("ids") or None)
        return {"ok": True}

    @r.post("/api/cve-send")
    def cve_send(req: Request):
        rows = app.cve.get_many([str(x) for x in (req.body.get("ids") or [])][:20])
        if not rows:
            raise HttpError(404, "CVE bulunamadı")
        if not app.notify.targets():
            raise HttpError(400, "Açık ve ayarlı bir bildirim hedefi yok (Entegrasyonlar sekmesi)")
        res = app.notify.send_cves(rows, force=True)
        return {"ok": any(v == "ok" for v in res.values()), "result": res}

    return r
