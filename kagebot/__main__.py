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
    p = argparse.ArgumentParser(
        prog="kagebot", description="KageBot — yerel siber güvenlik haber terminali",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "komutlar:\n"
            "  kagebot            ön planda çalıştır (pencereyi kapatınca durur)\n"
            "  kagebot ac         arka planda aç ve tarayıcıyı getir   (start)\n"
            "  kagebot kapat      arka plandaki KageBot'u kapat        (stop)\n"
            "  kagebot durum      açık mı kapalı mı                    (status)\n"
            "  kagebot yeniden    kapatıp yeniden aç                   (restart)\n"
            "  kagebot log        son kayıtları göster                 (logs)\n"
            "  kagebot help       ayrıntılı yardım                     (yardim)\n"
            "\nkısa hali: kage ac | kage kapat | kage help"
        ))
    from .control import COMMANDS
    p.add_argument("komut", nargs="?", metavar="komut",
                   help="ac | kapat | durum | yeniden | log | help  (boş bırakırsan ön planda çalışır)")
    p.add_argument("--host", help="dinlenecek adres (varsayılan 127.0.0.1)")
    p.add_argument("--port", type=int, help="port (varsayılan 1337)")
    p.add_argument("--home", help="veri klasörü (varsayılan: işletim sisteminin uygulama veri klasörü)")
    p.add_argument("--no-browser", action="store_true", help="tarayıcıyı otomatik açma")
    p.add_argument("--check", action="store_true", help="kurulumu doğrula (geçici klasörde açılış testi) ve çık")
    p.add_argument("--version", action="version", version=f"KageBot {__version__}")
    args = p.parse_args(argv)
    if args.komut:
        args.komut = args.komut.lower()
        if args.komut not in COMMANDS:
            p.exit(2, f"bilinmeyen komut: '{args.komut}'. Komutları görmek için:  kagebot help\n")
    return args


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
    import os
    if os.environ.get("KAGEBOT_TRACE"):  # tanılama: takılırsa yığın dökümü
        import faulthandler
        faulthandler.dump_traceback_later(int(os.environ["KAGEBOT_TRACE"]), repeat=True)
        print("trace: başlangıç", args, flush=True)
    if args.check:
        sys.exit(self_check())
    if args.komut:
        from .control import dispatch
        sys.exit(dispatch(args.komut, args.home, args.host, args.port, browser=not args.no_browser))
    import os
    from .control import cmd_start, running
    from .config import Paths
    paths = Paths.at(args.home)
    rec, info = running(paths)
    if rec and info:  # arka planda zaten açık: ikinci kopya yerine onu göster
        sys.exit(cmd_start(paths, args.home, args.host, args.port, browser=not args.no_browser))
    if os.environ.get("KAGEBOT_BACKGROUND") != "1":
        try:
            print("\033[91m" + BANNER + "\033[0m")
        except Exception:
            print("KAGEBOT")
    App(home=args.home).serve(host=args.host, port=args.port, open_browser=False if args.no_browser else None)


if __name__ == "__main__":
    main()
