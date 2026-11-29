"""Basit, bağımlılıksız konsol günlükleyici."""
import sys
import time


def log(*parts) -> None:
    try:
        print(time.strftime("[%H:%M:%S]"), *parts, flush=True)
    except Exception:  # konsol kodlaması sorunlu olabilir (eski Windows konsolları)
        pass


def setup_console() -> None:
    """Windows konsolunda Türkçe karakterlerin düzgün görünmesi için UTF-8'e geç."""
    for stream in (sys.stdout, sys.stderr):
        if stream and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except Exception:
                pass
