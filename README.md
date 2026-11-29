<div align="center">

<img src="assets/brand/kagebot-logo-kurukafa.png" width="220" alt="KageBot">

# KageBot

**Türkçe** · [English](README.en.md)

**Yerel siber güvenlik haber istihbarat terminali**

Dünya ve Türkiye siber güvenlik haberlerini toplar, aynı olayı anlatan haberleri birleştirir, önem sırasına koyar;
haber görselli **Instagram post ve story** kartı üretir, haberleri **Telegram** ve **Discord**'a gönderir,
izlediğin firmaların **CVE**'lerini takip eder.

Tamamen **senin bilgisayarında** çalışır · hesap ve bulut yok · yalnızca Python

[![Yıldız](https://img.shields.io/github/stars/basriakkaya/kagebot?style=flat-square&color=e63946&label=y%C4%B1ld%C4%B1z)](https://github.com/basriakkaya/kagebot/stargazers)
[![Fork](https://img.shields.io/github/forks/basriakkaya/kagebot?style=flat-square&color=e63946)](https://github.com/basriakkaya/kagebot/forks)
[![Takipçi](https://img.shields.io/github/watchers/basriakkaya/kagebot?style=flat-square&color=e63946&label=takip%C3%A7i)](https://github.com/basriakkaya/kagebot/watchers)
[![Testler](https://img.shields.io/github/actions/workflow/status/basriakkaya/kagebot/ci.yml?style=flat-square&label=testler)](https://github.com/basriakkaya/kagebot/actions)

<img src="docs/img/karanlik.jpg" alt="KageBot · Karanlık görünüm">

</div>

---

## ⚡ Hızlı kurulum

> 🔒 Kurulum betikleri yalnızca **yayımlanmış sürümü** kurar ve paketin **SHA-256** özetini doğrular (`gh` kuruluysa
> Sigstore kaynak kanıtını da). Belirli sürüm: `KAGEBOT_VERSION=3.2.0`. Betiği de doğrulayarak kurmak: [SECURITY.md](SECURITY.md#kalan-risk-ve-senin-yapabileceklerin)
>
> 🤖 **Yapay zekâ ile kur:** [docs/AI_KURULUM.md](docs/AI_KURULUM.md) içindeki metni kopyalayıp komut çalıştırabilen
> bir asistana (Claude, ChatGPT, Gemini, Copilot, Cursor…) yapıştır; kurar, doğrular, sonucu söyler.

### macOS

1. **Terminal**'i aç (⌘ + Boşluk → "Terminal" → Enter)
2. Şu komutu yapıştır, Enter'a bas:

```bash
curl -fsSL https://raw.githubusercontent.com/basriakkaya/kagebot/main/scripts/install.sh | bash
```

3. Terminal'de `kagebot ac` yaz (ya da masaüstündeki **KageBot.command** dosyasına çift tıkla). Tarayıcı kendiliğinden açılır.

> Python yoksa Apple'ın "Komut satırı geliştirici araçları" penceresi açılır. **Yükle**'ye bas, bitince komutu tekrar çalıştır.

### Windows 11 / 10

1. **PowerShell**'i aç (Başlat → "PowerShell" → Enter; yönetici olmana gerek yok)
2. Şu komutu yapıştır, Enter'a bas:

```powershell
irm https://raw.githubusercontent.com/basriakkaya/kagebot/main/scripts/install.ps1 | iex
```

3. Yeni bir terminalde `kagebot ac` yaz ya da masaüstündeki **KageBot** kısayoluna çift tıkla.

> Python yoksa `winget` ile otomatik kurulur. Windows onay sorarsa **Evet** de.

### Linux

```bash
curl -fsSL https://raw.githubusercontent.com/basriakkaya/kagebot/main/scripts/install.sh | bash
kagebot ac
```

### ▶ Aç / kapat — bir kez kur, sonra hep terminalden

Kurulum `kagebot` komutunu ekler (macOS/Linux: `~/.local/bin`, Windows: kullanıcı PATH'i). Her yeni terminalde:

| Komut | Ne yapar |
|---|---|
| `kagebot ac` | Arka planda açar, tarayıcıyı getirir. Terminali kapatsan da çalışır. Zaten açıksa yalnızca tarayıcıyı açar. |
| `kagebot kapat` | Arka plandaki (ya da kısayolla açılmış) KageBot'u kapatır |
| `kagebot durum` | Açık mı kapalı mı, hangi adreste, ne zamandır |
| `kagebot yeniden` | Kapatıp yeniden açar |
| `kagebot log` | Son kayıtları gösterir |
| `kagebot guncelle` | Son sürüme günceller (doğrulamalı), verileri korur |
| `kagebot help` | Bütün komutları ve seçenekleri gösterir |
| `kagebot` | Ön planda çalışır; pencereyi kapatınca durur |

Kısa hali: `kage ac`, `kage kapat`, `kage help`… İngilizce karşılıkları da çalışır: `start`, `stop`, `status`, `restart`, `logs`.

📖 **Ayrıntılı kullanım rehberi:** [docs/KULLANIM.md](docs/KULLANIM.md) — günlük akış, post/story, Telegram, Discord, CVE takibi, sorun giderme · English: [docs/USAGE.md](docs/USAGE.md)

### Kurulumsuz (zip)

**Code → Download ZIP** ile indir, klasörü aç; macOS'ta `KageBot.command`, Windows'ta `KageBot.bat` dosyasına çift tıkla. (Python 3.9+ gerekir.)

> macOS internetten indirilen dosyaları ilk açılışta engelleyebilir: `KageBot.command` dosyasına **sağ tık → Aç → Aç** de (yalnızca ilk seferde). Tek satırlık kurulum komutunda bu adım gerekmez.

### Geliştiriciler

```bash
git clone https://github.com/basriakkaya/kagebot && cd kagebot
python3 -m kagebot                 # http://127.0.0.1:1337
python3 -m unittest discover -s tests -t .   # testler
pipx install git+https://github.com/basriakkaya/kagebot   # 'kagebot' komutu olarak kur
```

Komut satırı seçenekleri: `kagebot --port 1338 --no-browser --home /baska/klasor`

---

## 🔄 Güncelleme ve kaldırma

| | macOS / Linux | Windows |
|---|---|---|
| **Güncelle** | `kage guncelle` | `kage guncelle` |
| **Uygulama** | `~/.kagebot/app` | `%LOCALAPPDATA%\KageBot\app` |
| **Verilerin** | `~/Library/Application Support/KageBot` (Linux: `~/.local/share/kagebot`) | `%APPDATA%\KageBot` |
| **Kaldır** | `~/.kagebot`, `~/.local/bin/kagebot` ve masaüstü kısayolunu sil | `%LOCALAPPDATA%\KageBot` ve kısayolları sil |

Haberler, post kuyruğu, CVE'ler, ayarlar ve entegrasyonlar uygulamadan ayrı tutulur; güncellemede silinmez. `kage guncelle` son sürümü indirir, SHA-256 ile doğrular, kurar ve KageBot açıksa yeniden açar. Yeni bir sürüm çıktığında arayüzün üstünde sarı bir **GÜNCELLEME** bandı belirir (günde bir kez GitHub'a bakılır; Ayarlar'dan kapatılabilir). Uygulamanın içindeki **09 Kurulum** sekmesi de aynı adımları, bulunduğun işletim sistemine göre gösterir.

---

## Ne yapar?

### 📰 Haber istihbaratı
- **21 kaynak** (The Hacker News, BleepingComputer, The Record, CISA, Siber Bülten, Google News TR aramaları…), düzenlenebilir
- **Önem puanı (0–100):** zero-day, aktif istismar, fidye yazılımı, veri sızıntısı, APT, kritik altyapı (TR + EN), marka ve CVE bonusu, kaynak sayısı, zamanla sönme
- **Kümeleme:** aynı olayı anlatan haberler tek kartta birleşir · **Instagram potansiyeli** ayrı puanlanır

### 🖼️ Instagram post ve story
- **4 kalıp:** Post 4:5 (1080×1350), Post 3:4 (1080×1440), Kare 1:1, **Story 9:16** — 2026 kurallarına göre güvenli alanlar (story'de üst 250 / alt 340 px, ızgarada 3:4 kırpma), önizlemede **güvenli alan kılavuzu**
- **Haber görseli arka planda:** RSS → haber sayfası → Google News haberleri için Bing News eşleştirmesi; bulunamazsa konuya uygun **hazır arka plan** (12 konu, KageBot için üretildi) ya da **kendi görselin**
- **Sade görünüm**, 6 renk teması, bulanıklık ayarı · açıklamada **2.200 karakter / 5 hashtag** sayacı · tek tıkla PNG

### 📣 Telegram ve Discord
- **Telegram botu:** kanal / grup / kişiye görselli bildirim; `/son` `/tr` `/kritik` `/ara` `/cve` `/durum` komutları (yalnızca yetkili sohbet)
- **Discord webhook:** renkli embed + görsel
- **Elle** (haber listesinden ya da post düzenleyicideki kartla) veya **otomatik** (seviye, bölge, anahtar kelime kuralı); aynı haber iki kez gitmez

### 🧬 CVE takibi
- Yalnızca **seçtiğin firma/ürünler** (Fortinet, Microsoft, Cisco IOS XE…) · **NVD 2.0 + CISA KEV + FIRST EPSS**
- CVSS, etkilenen ürünler, CWE, **aktif istismar** ve **fidye** işaretleri, EPSS · iki saatte bir artımlı tarama · yeni CVE'de bildirim

### ⌨️ Kullanım kolaylığı
- `kage ac` / `kage kapat` / `kage durum` / `kage help` · tek tema (Karanlık, parçacık logolu WebGL başlık) · telefon, tablet, masaüstü
- **Yerel AI (isteğe bağlı):** [Ollama](https://ollama.com) ile Türkçe başlık ve açıklama

<table><tr>
<td><img src="docs/img/post.jpg" alt="Post oluşturucu"></td>
<td><img src="docs/img/story.jpg" alt="Story kalıbı ve güvenli alan kılavuzu"></td>
</tr><tr>
<td><img src="docs/img/cve.jpg" alt="CVE takibi"></td>
<td><img src="docs/img/entegrasyon.jpg" alt="Telegram ve Discord entegrasyonu"></td>
</tr></table>

<img src="docs/img/telefon.jpg" alt="Telefon görünümü">

---

## Mimari

Katmanlı yapı; bağımlılıklar tek yönlü akar. Ayrıntılar: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

```
kagebot/
├── domain/      saf iş mantığı: metin, kurallar, kümeleme, puanlama (dosya/ağ yok)
├── ingest/      HTTP istemcisi, RSS/Atom ayrıştırıcı, kaynak okuyucu
├── storage/     SQLite deposu (SQL yalnızca burada)
├── services/    senkron, sıralama, post, görsel, bildirim (Telegram/Discord), CVE takibi, canlı durum
├── api/         yönlendirici, REST uç noktaları, statik sunucu
├── web/         arayüz: ES modülleri (core · views · post · ui · fx) + CSS katmanları
├── config.py    yollar, ayarlar, kaynak listesi
└── app.py       kompozisyon kökü: her şey burada birbirine bağlanır
```

- Sıfır harici bağımlılık (Python standart kütüphanesi + düz JavaScript)
- Güvenlik: CSRF ve DNS rebinding koruması, CSP, IP sabitlemeli SSRF koruması, gizli bilgiler işletim sistemi kasasında
  (DPAPI / Anahtar Zinciri / Secret Service), yalnızca 127.0.0.1, kurulumda SHA-256 + Sigstore doğrulaması — [SECURITY.md](SECURITY.md)
- 85 test (birim + gerçek sunucuyla uçtan uca), GitHub Actions ile macOS / Windows / Linux × Python 3.9 / 3.13

## Sorun giderme

| Sorun | Çözüm |
|---|---|
| Port meşgul | `kagebot --port 1338` |
| macOS'ta SSL / sertifika hatası | `/Applications/Python 3.x/Install Certificates.command` dosyasını çalıştır |
| Bir kaynak kırmızı (403) | Site bot koruması kullanıyor olabilir; Kaynaklar sekmesinden kapat |
| Telegram / Discord hatası | Ayrıntı: [KULLANIM.md → Sorun giderme](docs/KULLANIM.md#16-sorun-giderme) |
| `kagebot` komutu bulunamadı | Yeni bir terminal penceresi aç. macOS/Linux: `~/.local/bin/kagebot`, Windows: `%LOCALAPPDATA%\KageBot\KageBot.cmd` ile de çalışır |
| Windows'ta "betik çalıştırma devre dışı" | Komutu `irm … \| iex` biçiminde, PowerShell'e yapıştırarak çalıştır (dosya olarak değil) |
