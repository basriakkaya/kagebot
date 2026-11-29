#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────
#  KageBot kurulum betiği · macOS & Linux
#  curl -fsSL https://raw.githubusercontent.com/basriakkaya/kagebot/main/scripts/install.sh | bash
#
#  Ne yapar:
#   1. Python 3.9+ var mı bakar (macOS'ta yoksa Apple'ın geliştirici araçlarını açar)
#   2. Son SÜRÜMÜ (GitHub Releases) indirir, SHA-256 özetini doğrular → ~/.kagebot/app
#      (gh kuruluysa ve oturum açıksa Sigstore kaynak kanıtını da doğrular)
#   3. "kagebot" komutunu ekler                 → ~/.local/bin/kagebot
#   4. macOS'ta masaüstüne KageBot.command kısayolu koyar
#  Verilerin (haberler, ayarlar) ayrı klasördedir; tekrar çalıştırmak güvenli günceller.
# ─────────────────────────────────────────────────────────────
set -euo pipefail

REPO="basriakkaya/kagebot"
DEST="${KAGEBOT_DIR:-$HOME/.kagebot}"
BIN_DIR="$HOME/.local/bin"
# Varsayılan: en son yayımlanmış sürüm. Belirli sürüm: KAGEBOT_VERSION=3.2.0
# Geliştirme dalı (doğrulanmaz, önerilmez): KAGEBOT_BRANCH=main
if [ -n "${KAGEBOT_BRANCH:-}" ]; then
  ZIP_URL="https://github.com/$REPO/archive/refs/heads/$KAGEBOT_BRANCH.zip"; SUMS_URL=""
elif [ -n "${KAGEBOT_VERSION:-}" ]; then
  BASE="https://github.com/$REPO/releases/download/v${KAGEBOT_VERSION#v}"; ZIP_URL="$BASE/kagebot.zip"; SUMS_URL="$BASE/SHA256SUMS"
else
  BASE="https://github.com/$REPO/releases/latest/download"; ZIP_URL="$BASE/kagebot.zip"; SUMS_URL="$BASE/SHA256SUMS"
fi
RED=$'\033[91m'; GRN=$'\033[92m'; DIM=$'\033[2m'; RST=$'\033[0m'

say()  { printf "%s▸%s %s\n" "$RED" "$RST" "$*"; }
ok()   { printf "%s✓%s %s\n" "$GRN" "$RST" "$*"; }
die()  { printf "%s✗ %s%s\n" "$RED" "$*" "$RST" >&2; exit 1; }

printf "\n%s  KAGEBOT · kurulum%s\n%s  yerel siber güvenlik haber terminali%s\n\n" "$RED" "$RST" "$DIM" "$RST"

# ── 1. Python ──
find_python() {
  for c in python3 python; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' 2>/dev/null; then
      echo "$c"; return 0
    fi
  done
  return 1
}
PY="$(find_python || true)"
if [ -z "$PY" ]; then
  if [ "$(uname)" = "Darwin" ]; then
    say "Python bulunamadı. Apple'ın 'Komut satırı geliştirici araçları' penceresi açılıyor…"
    say "Pencerede 'Yükle'ye bas, kurulum bitince bu komutu tekrar çalıştır."
    xcode-select --install 2>/dev/null || true
    say "Alternatif: https://www.python.org/downloads/ adresinden Python kur (ya da: brew install python)"
  else
    say "Python 3.9+ bulunamadı. Kur:  sudo apt install python3   (Fedora: sudo dnf install python3)"
  fi
  exit 1
fi
PY="$(command -v "$PY")"
ok "Python: $("$PY" --version 2>&1)"

# ── 2. indir ──
command -v curl >/dev/null 2>&1 || die "curl gerekli."
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
if [ -n "${KAGEBOT_BRANCH:-}" ]; then WHAT="dal: $KAGEBOT_BRANCH"
elif [ -n "${KAGEBOT_VERSION:-}" ]; then WHAT="v${KAGEBOT_VERSION#v}"
else WHAT="son sürüm"; fi
say "KageBot indiriliyor ($WHAT)…"
curl -fsSL --proto '=https' --tlsv1.2 "$ZIP_URL" -o "$TMP/kagebot.zip" || die "İndirme başarısız. İnternet bağlantını kontrol et."

# ── bütünlük: SHA-256 (+ varsa Sigstore kaynak kanıtı) ──
if [ -n "$SUMS_URL" ]; then
  curl -fsSL --proto '=https' --tlsv1.2 "$SUMS_URL" -o "$TMP/SHA256SUMS" || die "Özet dosyası (SHA256SUMS) indirilemedi."
  "$PY" - "$TMP/kagebot.zip" "$TMP/SHA256SUMS" <<'PYEOF' || die "SHA-256 doğrulaması BAŞARISIZ: paket değiştirilmiş olabilir, kurulum durduruldu."
import hashlib, sys
got = hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest()
want = next((l.split()[0] for l in open(sys.argv[2]) if l.strip().endswith("kagebot.zip")), "")
sys.exit(0 if want and got == want else 1)
PYEOF
  ok "SHA-256 doğrulandı"
  if command -v gh >/dev/null 2>&1 && gh auth status >/dev/null 2>&1; then
    if gh attestation verify "$TMP/kagebot.zip" -R "$REPO" >/dev/null 2>&1; then
      ok "Kaynak kanıtı doğrulandı (GitHub Actions, $REPO)"
    else
      die "Kaynak kanıtı doğrulanamadı: paket bu depodan derlenmemiş olabilir, kurulum durduruldu."
    fi
  fi
else
  say "Uyarı: geliştirme dalı kuruluyor; paket doğrulanmadı."
fi

"$PY" - "$TMP/kagebot.zip" "$TMP/x" <<'PYEOF'
import sys, zipfile
zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])
PYEOF
SRC="$(find "$TMP/x" -mindepth 1 -maxdepth 1 -type d | head -1)"
[ -f "$SRC/kagebot/__main__.py" ] || die "İndirilen paket beklenen yapıda değil."
mkdir -p "$DEST"
rm -rf "$DEST/app.new" && mv "$SRC" "$DEST/app.new"
rm -rf "$DEST/app" && mv "$DEST/app.new" "$DEST/app"
VER="$("$PY" -c "import sys; sys.path.insert(0, '$DEST/app'); import kagebot; print(kagebot.__version__)")"
ok "KageBot v$VER kuruldu → $DEST/app"
CHECK="$(cd "$DEST/app" && "$PY" -m kagebot --check 2>&1)" || die "Kurulum doğrulanamadı: $CHECK"
ok "$CHECK"

# ── 3. komut ──
mkdir -p "$BIN_DIR"
cat > "$BIN_DIR/kagebot" <<EOF
#!/usr/bin/env bash
# KageBot başlatıcı (install.sh tarafından oluşturuldu)
cd "$DEST/app" && exec "$PY" -m kagebot "\$@"
EOF
chmod +x "$BIN_DIR/kagebot"
ln -sf "$BIN_DIR/kagebot" "$BIN_DIR/kage"   # kısa hali: kage ac / kage kapat / kage help
ok "Komut eklendi → kagebot (kısa hali: kage). Yardım: kagebot help"

case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *)
    for rc in "$HOME/.zshrc" "$HOME/.bashrc"; do
      if [ -f "$rc" ] || [ "$rc" = "$HOME/.zshrc" -a "$(uname)" = "Darwin" ]; then
        grep -q 'KageBot PATH' "$rc" 2>/dev/null || printf '\n# KageBot PATH\nexport PATH="$HOME/.local/bin:$PATH"\n' >> "$rc"
      fi
    done
    say "Yeni terminal pencerelerinde 'kagebot' komutu çalışacak."
    ;;
esac

# ── 4. masaüstü kısayolu (macOS) ──
if [ "$(uname)" = "Darwin" ] && [ -d "$HOME/Desktop" ]; then
  cat > "$HOME/Desktop/KageBot.command" <<EOF
#!/usr/bin/env bash
# Çift tıkla → KageBot başlar, tarayıcı açılır. Kapatmak için bu pencereyi kapat.
exec "$BIN_DIR/kagebot"
EOF
  chmod +x "$HOME/Desktop/KageBot.command"
  ok "Masaüstü kısayolu → ~/Desktop/KageBot.command"
fi

printf "\n%s  Hazır.%s Arka planda aç/kapat:  %skagebot ac%s  /  %skagebot kapat%s  /  %skagebot durum%s\n" "$GRN" "$RST" "$RED" "$RST" "$RED" "$RST" "$RED" "$RST"
printf "  Ön planda çalıştırmak için:  %skagebot%s" "$RED" "$RST"
[ "$(uname)" = "Darwin" ] && printf "   veya masaüstündeki %sKageBot.command%s" "$RED" "$RST"
printf "\n  Arayüz: http://127.0.0.1:1337\n\n"

if [ "${KAGEBOT_NO_START:-0}" != "1" ] && [ -r /dev/tty ]; then
  printf "Şimdi başlatılsın mı? [E/h] "
  read -r ans < /dev/tty || ans="h"
  case "$ans" in h|H|n|N) ;; *) exec "$BIN_DIR/kagebot" ;; esac
fi
