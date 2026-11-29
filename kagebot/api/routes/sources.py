"""Haber kaynakları listesi."""
from __future__ import annotations

from ..router import HttpError, Request, Router


def register(r: Router, app) -> None:
    @r.get("/api/sources")
    def sources(req: Request):
        return {"sources": app.sources.all(), "status": app.state.snapshot()["source_status"]}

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
