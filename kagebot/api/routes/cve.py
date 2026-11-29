"""CVE takibi: liste, izleme listesi, tarama, görüldü, bildirim."""
from __future__ import annotations

import threading

from ..router import HttpError, Request, Router


def register(r: Router, app) -> None:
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
