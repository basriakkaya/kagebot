"""Yeniden deneyen, sertifika sorunlarına dayanıklı küçük HTTP istemcisi (yalnızca stdlib)."""
from __future__ import annotations

import json
import ssl
import time
import urllib.error
import urllib.request

from .. import __version__

USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0 Safari/537.36 KageBot/" + __version__)


def _ssl_context() -> ssl.SSLContext:
    try:
        import certifi  # kuruluysa kullan (özellikle python.org macOS kurulumlarında sertifika sorununu çözer)
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


class HttpClient:
    def __init__(self, timeout: float = 20, tries: int = 2, backoff: float = 2.0):
        self.timeout, self.tries, self.backoff = timeout, tries, backoff
        self.ctx = _ssl_context()

    def get(self, url: str, accept: str = "application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.8") -> bytes:
        last = None
        for attempt in range(self.tries):
            try:
                req = urllib.request.Request(url, headers={
                    "User-Agent": USER_AGENT, "Accept": accept,
                    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8"})
                with urllib.request.urlopen(req, timeout=self.timeout, context=self.ctx) as r:
                    return r.read()
            except urllib.error.HTTPError as e:
                if e.code < 500:          # 4xx: tekrar denemenin anlamı yok
                    raise
                last = e
            except (urllib.error.URLError, TimeoutError) as e:
                last = e
            if attempt < self.tries - 1:
                time.sleep(self.backoff)
        raise last

    def post_json(self, url: str, payload: dict, timeout: float = 180) -> dict:
        req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())

    def get_json(self, url: str, timeout: float = 5) -> dict:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read())
