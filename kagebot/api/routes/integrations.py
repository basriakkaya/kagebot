"""Telegram / Discord entegrasyonu ve haber gönderimi."""
from __future__ import annotations

import base64

from ..router import HttpError, Request, Router


def register(r: Router, app) -> None:
    @r.get("/api/integrations")
    def integrations(req: Request):
        return {**app.integrations.public(), "deliveries": app.repo.recent_deliveries(25),
                "chats": list(app.notify.seen_chats.values()),
                "vault": {"label": app.secrets.label, "encrypted": app.secrets.encrypted}}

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
