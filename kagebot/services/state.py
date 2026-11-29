"""Uygulamanın çalışma anı durumu ve canlı işlem günlüğü (thread-safe)."""
from __future__ import annotations

import threading
import time

MAX_EVENTS = 80


class AppState:
    def __init__(self):
        self.lock = threading.RLock()
        self.refreshing = False
        self.last_refresh: float | None = None
        self.next_refresh: float | None = None
        self.phase = "idle"                     # idle | fetch | store | score
        self.progress = {"done": 0, "total": 0}
        self.source_status: dict[str, dict] = {}
        self.version = 0                        # veri değişince artar (önbellek anahtarı)
        self._events: list[dict] = []
        self._seq = 0

    def bump(self) -> None:
        with self.lock:
            self.version += 1

    def push_event(self, msg: str, kind: str = "info") -> None:
        with self.lock:
            self._seq += 1
            self._events.append({"id": self._seq, "t": time.time(), "msg": msg, "k": kind})
            del self._events[:-MAX_EVENTS]

    def try_begin_refresh(self) -> bool:
        with self.lock:
            if self.refreshing:
                return False
            self.refreshing = True
            return True

    def snapshot(self, since: int = 0) -> dict:
        with self.lock:
            return {
                "refreshing": self.refreshing, "last_refresh": self.last_refresh,
                "next_refresh": self.next_refresh, "phase": self.phase,
                "progress": dict(self.progress), "source_status": dict(self.source_status),
                "version": self.version,
                "events": [e for e in self._events if e["id"] > since][-30:],
            }
