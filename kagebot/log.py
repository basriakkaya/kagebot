"""Basit, bağımlılıksız konsol günlükleyici."""
import os
import sys
import threading
import time

_lock = threading.Lock()


def log(*parts) -> None:
    line = " ".join([time.strftime("[%H:%M:%S]"), *map(str, parts)])
    try:
        with _lock:  # iş parçacıkları satırları birbirine karıştırmasın
            print(line, flush=True)
    except Exception:  # konsol kodlaması sorunlu olabilir (eski Windows konsolları)
        pass


def setup_console() -> None:
    """Windows konsolunda Türkçe karakterlerin düzgün görünmesi için UTF-8'e geç."""
    if os.name == "nt" and sys.stdout and sys.stdout.isatty():
        os.system("")          # Windows konsolunda ANSI renk kodlarını etkinleştirir
    for stream in (sys.stdout, sys.stderr):
        if stream and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except Exception:
                pass
