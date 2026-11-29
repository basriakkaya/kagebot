"""Komut satırı girişi:  python -m kagebot  |  kagebot  (pipx/pip ile kurulduysa)"""
from __future__ import annotations

import argparse
import sys

from . import __version__

BANNER = r"""
   ▄█   ▄█▄    ▄████████    ▄██████▄     ▄████████ ▀█████████▄   ▄██████▄      ███
  ███ ▄███▀   ███    ███   ███    ███   ███    ███   ███    ███ ███    ███ ▀█████████▄
  ███▐██▀     ███    ███   ███    █▀    ███    █▀    ███    ███ ███    ███    ▀███▀▀██
 ▄█████▀      ███    ███  ▄███         ▄███▄▄▄      ▄███▄▄▄██▀  ███    ███     ███   ▀
▀▀█████▄    ▀███████████ ▀▀███ ████▄  ▀▀███▀▀▀     ▀▀███▀▀▀██▄  ███    ███     ███
  ███▐██▄     ███    ███   ███    ███   ███    █▄    ███    ██▄ ███    ███     ███
  ███ ▀███▄   ███    ███   ███    ███   ███    ███   ███    ███ ███    ███     ███
  ███   ▀█▀   ███    █▀    ████████▀    ██████████ ▄█████████▀   ▀██████▀     ▄████▀
  ▀                                    // yerel siber istihbarat terminali
"""


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="kagebot", description="KageBot — yerel siber güvenlik haber terminali")
    p.add_argument("--host", help="dinlenecek adres (varsayılan 127.0.0.1)")
    p.add_argument("--port", type=int, help="port (varsayılan 1337)")
    p.add_argument("--home", help="veri klasörü (varsayılan: işletim sisteminin uygulama veri klasörü)")
    p.add_argument("--no-browser", action="store_true", help="tarayıcıyı otomatik açma")
    p.add_argument("--check", action="store_true", help="kurulumu doğrula (geçici klasörde açılış testi) ve çık")
    p.add_argument("--version", action="version", version=f"KageBot {__version__}")
    return p.parse_args(argv)


def self_check() -> int:
    """Kurulum betikleri bunu çağırır: paket dosyaları eksiksiz mi, uygulama açılabiliyor mu?"""
    import tempfile
    from .app import App
    from .config import DEFAULT_SOURCES_FILE, WEB_DIR
    missing = [str(p) for p in (DEFAULT_SOURCES_FILE, WEB_DIR / "index.html", WEB_DIR / "js" / "main.js") if not p.is_file()]
    if missing:
        print("EKSIK DOSYA:", ", ".join(missing))
        return 1
    try:
        with tempfile.TemporaryDirectory() as tmp:
            app = App(home=tmp)
            n = len(app.sources.all())
            app.repo.counts_by_region()
    except Exception as e:
        print("ACILIS HATASI:", type(e).__name__, e)
        return 1
    print(f"KageBot {__version__} kurulumu saglam - {n} varsayilan kaynak")
    return 0


def main(argv=None) -> None:
    if sys.version_info < (3, 9):
        sys.exit("KageBot için Python 3.9 veya üstü gerekiyor.")
    from .app import App
    from .log import setup_console

    setup_console()
    args = parse_args(argv)
    if args.check:
        sys.exit(self_check())
    try:
        print("\033[91m" + BANNER + "\033[0m")
    except Exception:
        print("KAGEBOT")
    App(home=args.home).serve(host=args.host, port=args.port, open_browser=False if args.no_browser else None)


if __name__ == "__main__":
    main()
