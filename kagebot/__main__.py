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
    p.add_argument("--version", action="version", version=f"KageBot {__version__}")
    return p.parse_args(argv)


def main(argv=None) -> None:
    if sys.version_info < (3, 9):
        sys.exit("KageBot için Python 3.9 veya üstü gerekiyor.")
    from .app import App
    from .log import setup_console

    setup_console()
    args = parse_args(argv)
    try:
        print("\033[91m" + BANNER + "\033[0m")
    except Exception:
        print("KAGEBOT")
    App(home=args.home).serve(host=args.host, port=args.port, open_browser=False if args.no_browser else None)


if __name__ == "__main__":
    main()
