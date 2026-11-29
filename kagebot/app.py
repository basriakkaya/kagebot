"""
Kompozisyon kökü: tüm bağımlılıklar burada bir kez kurulur ve birbirine bağlanır.

  config  ─┐
  storage ─┼─► services (ranking, sync, posts, state) ─► api (routes, server)
  ingest  ─┘          ▲
  domain  ────────────┘   (saf iş mantığı; hiçbir şeye bağımlı değil)
"""
from __future__ import annotations

import platform
import threading
import webbrowser
from pathlib import Path

from .api.routes import build_router
from .api.server import create_server
from .config import WEB_DIR, Paths, SettingsStore, SourceStore
from .ingest.http import HttpClient
from .log import log
from .services.images import ImageService
from .services.posts import PostService
from .services.ranking import RankingService
from .services.state import AppState
from .services.sync import SyncService
from .storage import ItemRepository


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
        self.router = build_router(self)

    def serve(self, host: str | None = None, port: int | None = None, open_browser: bool | None = None,
              scheduler: bool = True) -> None:
        s = self.settings.get()
        host = host or s["host"]
        port = port or int(s["port"])
        try:
            srv = create_server(host, port, self.router, WEB_DIR)
        except OSError as e:
            log(f"{host}:{port} kullanılamıyor ({e}). Başka bir port deneyin: kagebot --port 1338")
            raise SystemExit(1)
        if scheduler:
            self.sync.start_scheduler()
        shown = "127.0.0.1" if host in ("0.0.0.0", "") else host
        url = f"http://{shown}:{port}"
        log(f"veri klasörü   ->  {self.paths.home}")
        log(f"arayüz hazır   ->  {url}   (kapatmak için Ctrl+C)")
        if s["open_browser"] if open_browser is None else open_browser:
            threading.Timer(1.0, lambda: webbrowser.open(url)).start()
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            log("kapatılıyor… görüşürüz.")
        finally:
            srv.server_close()
