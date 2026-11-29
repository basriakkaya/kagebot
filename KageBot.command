#!/usr/bin/env bash
# KageBot başlatıcı (macOS: çift tıkla · Linux: ./KageBot.command)
# Depoyu zip olarak indirip açtıysan bu dosya yeterli; kurulum gerekmez.
cd "$(dirname "$0")"
for py in python3 python; do
  if command -v "$py" >/dev/null 2>&1 && "$py" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' 2>/dev/null; then
    exec "$py" -m kagebot "$@"
  fi
done
echo "Python 3.9+ bulunamadı."
[ "$(uname)" = "Darwin" ] && { echo "Apple geliştirici araçları açılıyor; kurulum bitince tekrar çift tıkla."; xcode-select --install 2>/dev/null; }
echo "Alternatif: https://www.python.org/downloads/"
read -r -p "Kapatmak için Enter…" _
