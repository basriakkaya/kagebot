"""Minimal, bağımlılıksız istek yönlendirici."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


class HttpError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


@dataclass
class RawResponse:
    """JSON yerine ham bayt döndürmek için (ör. görsel)."""
    body: bytes
    content_type: str
    cache: str = "max-age=86400"
    headers: dict = field(default_factory=dict)


@dataclass
class Request:
    method: str
    path: str
    query: dict = field(default_factory=dict)
    body: dict = field(default_factory=dict)

    def int(self, key: str, default: int, lo: int | None = None, hi: int | None = None) -> int:
        try:
            v = int(self.query.get(key, default))
        except (TypeError, ValueError):
            raise HttpError(400, f"'{key}' sayı olmalı")
        if lo is not None:
            v = max(lo, v)
        if hi is not None:
            v = min(hi, v)
        return v


Handler = Callable[[Request], Any]


class Router:
    def __init__(self):
        self._routes: dict[tuple[str, str], Handler] = {}

    def route(self, method: str, path: str):
        def deco(fn: Handler) -> Handler:
            self._routes[(method.upper(), path)] = fn
            return fn
        return deco

    def get(self, path: str):
        return self.route("GET", path)

    def post(self, path: str):
        return self.route("POST", path)

    def match(self, method: str, path: str) -> Handler | None:
        return self._routes.get((method.upper(), path))
