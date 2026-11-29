"""Senkron servisi: kaynakları paralel tarar, kaydeder, puanlar ve her adımı olay olarak yayınlar."""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from ..config import SettingsStore, SourceStore
from ..ingest.fetcher import fetch_source
from ..ingest.http import HttpClient
from ..log import log
from ..storage import ItemRepository
from .ranking import RankingService
from .state import AppState

WORKERS = 8
MIN_GAP = 60            # elle senkron için en kısa aralık (sn)


class SyncService:
    def __init__(self, repo: ItemRepository, sources: SourceStore, settings: SettingsStore,
                 ranking: RankingService, state: AppState, http: HttpClient):
        self.repo, self.sources, self.settings = repo, sources, settings
        self.ranking, self.state, self.http = ranking, state, http
        self._wake = threading.Event()
        self.after_refresh: list = []          # senkron sonrası çağrılır (ör. otomatik bildirim)

    # ── tek senkron ──
    def refresh(self) -> bool:
        st = self.state
        if not st.try_begin_refresh():
            return False
        try:
            srcs = self.sources.enabled()
            log(f"senkron başladı: {len(srcs)} kaynak")
            st.phase, st.progress = "fetch", {"done": 0, "total": len(srcs)}
            st.push_event(f"Senkron başladı · {len(srcs)} kaynak taranacak", "start")

            results = []
            with ThreadPoolExecutor(max_workers=WORKERS) as ex:
                for fut in as_completed([ex.submit(fetch_source, s, self.http) for s in srcs]):
                    r = fut.result()
                    results.append(r)
                    st.source_status[r.name] = {"ok": r.ok, "count": len(r.items), "error": r.error, "at": time.time()}
                    st.progress["done"] += 1
                    if r.ok:
                        st.push_event(f"{r.name} · {len(r.items)} haber · {r.ms} ms", "ok")
                    else:
                        st.push_event(f"{r.name} · erişilemedi ({r.error.split(':')[0]})", "err")

            st.phase = "store"
            cutoff = time.time() - self.settings.get()["keep_days"] * 86400
            # saklama süresinden eski haberleri hiç ekleme (eklenip aynı turda silinip "yeni" sayılmasın)
            new = self.repo.insert_many(it for r in results for it in r.items if it["published"] >= cutoff)
            self.repo.purge(cutoff)
            st.push_event(f"Veritabanı · +{new} yeni haber kaydedildi", "store" if new else "info")

            st.phase = "score"
            t0 = time.time()
            st.bump()
            world, tr = self.ranking.ranked("world", 3), self.ranking.ranked("tr", 3)
            st.push_event(f"Puanlama + kümeleme · {len(world)} dünya, {len(tr)} TR olay · "
                          f"{int((time.time() - t0) * 1000)} ms", "score")
            crit = sum(1 for x in world + tr if x["severity"] == "KRİTİK")
            if crit:
                st.push_event(f"{crit} kritik seviye olay tespit edildi", "crit")
            bad = sum(1 for r in results if not r.ok)
            log(f"senkron bitti: +{new} yeni haber, {bad} kaynak hatalı")
            st.last_refresh = time.time()
            started = st.last_refresh
            for hook in self.after_refresh:
                threading.Thread(target=hook, args=(started,), daemon=True).start()
            return True
        except Exception as e:
            st.push_event(f"Senkron hatası · {e}", "err")
            log("senkron hatası:", e)
            return False
        finally:
            st.phase = "idle"
            st.refreshing = False

    def refresh_async(self) -> tuple[bool, str | None]:
        """Elle başlatılan senkron. Kaynak sitelere yük bindirmemek için iki senkron arası en az MIN_GAP saniye."""
        if self.state.refreshing:
            return False, "senkron zaten sürüyor"
        last = self.state.last_refresh or 0
        if time.time() - last < MIN_GAP:
            return False, f"son senkron {int(time.time() - last)} sn önce yapıldı, biraz bekle"
        threading.Thread(target=self.refresh, daemon=True, name="kagebot-sync").start()
        return True, None

    # ── zamanlayıcı ──
    def wake(self) -> None:
        """Ayarlar değiştiğinde zamanlayıcıyı uyandırır (yeni aralık hemen geçerli olur)."""
        self._wake.set()

    def _loop(self) -> None:
        while True:
            self.refresh()
            minutes = max(5, int(self.settings.get()["refresh_minutes"]))
            self.state.next_refresh = time.time() + minutes * 60
            self._wake.wait(minutes * 60)
            self._wake.clear()

    def start_scheduler(self) -> None:
        threading.Thread(target=self._loop, daemon=True, name="kagebot-scheduler").start()
