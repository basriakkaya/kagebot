"""
Kompozisyon kökü: tüm bağımlılıklar burada bir kez kurulur ve birbirine bağlanır.

  config  ─┐
  storage ─┼─► services (ranking, sync, posts, state) ─► api (routes, server)
  ingest  ─┘          ▲
  domain  ────────────┘   (saf iş mantığı; hiçbir şeye bağımlı değil)
"""
from __future__ import annotations

import os
import platform
import threading
import webbrowser
from pathlib import Path

from .api.routes import build_router
from .api.server import create_server, is_loopback
from . import control
from .config import WEB_DIR, IntegrationStore, Paths, SettingsStore, SourceStore
from .ingest.http import HttpClient
from .log import log
from .services.cve import CveService
from .services.images import ImageService
from .services.notify import NotifyService
from .services.posts import PostService
from .services.ranking import RankingService
from .services.state import AppState
from .services.updates import UpdateService
from .services.sync import SyncService
from .storage import ItemRepository
from .storage.secret_store import SecretStore


class App:
    def __init__(self, home: Path | None = None, http: HttpClient | None = None):
        self.paths = Paths.at(home)
        self.platform = f"{platform.system()} {platform.release()}"
        self.settings = SettingsStore(self.paths.settings)
        self.sources = SourceStore(self.paths.sources)
        self.repo = ItemRepository(self.paths.db)
        self.state = AppState()
        self.http = http or HttpClient()
        self.ranking = RankingService(self.repo, self.sources, self.state)
        self.posts = PostService(self.settings, self.http)
        self.images = ImageService(self.repo, self.http, self.paths.images)
        self.sync = SyncService(self.repo, self.sources, self.settings, self.ranking, self.state, self.http)
        self.secrets = SecretStore(self.paths.home)              # token/webhook/anahtar: işletim sistemi kasası
        self.integrations = IntegrationStore(self.paths.integrations, self.secrets)
        self.notify = NotifyService(self.integrations, self.repo, self.http, self.settings, self.ranking,
                                    self.images, self.state)
        self.cve = CveService(self.paths.db, self.paths.watchlist, self.http, self.state, self.secrets)
        self.cve.notify, self.notify.cve = self.notify, self.cve
        self.updates = UpdateService(self.http, self.paths.home / "update.json", self.settings)
        self.sync.after_refresh.append(self._after_sync)
        self.router = build_router(self)
        self._server = None
        self._run: dict | None = None

    def _after_sync(self, started: float) -> None:
        try:
            self.notify.auto_after_sync(started)
        except Exception as e:
            log("otomatik bildirim hatası:", e)

    def shutdown_token_ok(self, token: str) -> bool:
        import hmac
        return bool(self._run and token) and hmac.compare_digest(str(token), self._run.get("token", ""))

    def shutdown(self) -> None:
        """'kagebot kapat' bunu tetikler: sunucu döngüsünü ayrı iş parçacığından durdurur."""
        if self._server:
            threading.Thread(target=self._server.shutdown, daemon=True).start()

    def serve(self, host: str | None = None, port: int | None = None, open_browser: bool | None = None,
              scheduler: bool = True) -> None:
        s = self.settings.get()
        host = host or s["host"]
        port = port or int(s["port"])
        # API'de parola yok: yalnızca bu bilgisayardan erişilebilir olmalı. Yerel ağa açmak bilinçli bir
        # tercih olmalı (KAGEBOT_ALLOW_REMOTE=1); aksi halde 127.0.0.1'e dönülür.
        if not is_loopback(host) and os.environ.get("KAGEBOT_ALLOW_REMOTE") != "1":
            log(f"güvenlik: '{host}' adresi yerel ağa açık olurdu; 127.0.0.1 kullanılıyor "
                "(bilerek açmak için KAGEBOT_ALLOW_REMOTE=1)")
            host = "127.0.0.1"
        try:
            srv = create_server(host, port, self.router, WEB_DIR)
        except OSError as e:
            log(f"{host}:{port} kullanılamıyor ({e}). Başka bir port deneyin: kagebot --port 1338")
            raise SystemExit(1)
        self._server = srv
        self._run = control.write_run(self.paths, host, port)
        added = control.ensure_windows_cli()
        if added:
            log("terminal komutu eklendi -> yeni bir terminalde 'kagebot durum' yazabilirsin")
        if scheduler:
            self.sync.start_scheduler()
            self.cve.start_scheduler()
            self.notify.start_bot()
            self.updates.start(lambda st: self.state.push_event(
                f"Yeni sürüm var: v{st['latest']} · terminalde 'kage guncelle'", "info"))
        shown = "127.0.0.1" if host in ("0.0.0.0", "") else host
        url = f"http://{shown}:{port}"
        log(f"veri klasörü   ->  {self.paths.home}")
        log(f"arayüz hazır   ->  {url}   (kapatmak için Ctrl+C ya da 'kagebot kapat')")
        if s["open_browser"] if open_browser is None else open_browser:
            threading.Timer(1.0, lambda: webbrowser.open(url)).start()
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            log("kapatılıyor… görüşürüz.")
        finally:
            srv.server_close()
            control.clear_run(self.paths, pid=self._run["pid"])
            self._server = None
            log("KageBot durdu.")
