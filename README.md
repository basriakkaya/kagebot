<div align="center">

<img src="assets/brand/kagebot-logo-kurukafa.png" width="220" alt="KageBot">

# KageBot

**Yerel siber güvenlik haber istihbarat terminali**

Dünya ve Türkiye siber güvenlik haberlerini toplar, aynı olayı anlatan haberleri birleştirir,
önem sırasına koyar, Instagram potansiyeline göre sıralar ve tek tıkla post görseli + açıklama üretir.

Tamamen **senin bilgisayarında** çalışır · hesap, API anahtarı, bulut yok · yalnızca Python

[![Yıldız](https://img.shields.io/github/stars/basriakkaya/kagebot?style=flat-square&color=e63946&label=y%C4%B1ld%C4%B1z)](https://github.com/basriakkaya/kagebot/stargazers)
[![Fork](https://img.shields.io/github/forks/basriakkaya/kagebot?style=flat-square&color=e63946)](https://github.com/basriakkaya/kagebot/forks)
[![Takipçi](https://img.shields.io/github/watchers/basriakkaya/kagebot?style=flat-square&color=e63946&label=takip%C3%A7i)](https://github.com/basriakkaya/kagebot/watchers)
[![Testler](https://img.shields.io/github/actions/workflow/status/basriakkaya/kagebot/ci.yml?style=flat-square&label=testler)](https://github.com/basriakkaya/kagebot/actions)

<img src="docs/img/karanlik.jpg" alt="KageBot · Karanlık görünüm">

</div>

---

## ⚡ Hızlı kurulum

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
| `kagebot help` | Bütün komutları ve seçenekleri gösterir |
| `kagebot` | Ön planda çalışır; pencereyi kapatınca durur |

Kısa hali: `kage ac`, `kage kapat`, `kage help`… İngilizce karşılıkları da çalışır: `start`, `stop`, `status`, `restart`, `logs`.

📖 **Ayrıntılı kullanım rehberi:** [docs/KULLANIM.md](docs/KULLANIM.md) — günlük akış, sekmeler, post düzenleyici, puanlama, kaynaklar, sorun giderme.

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
| **Güncelle** | Kurulum komutunu tekrar çalıştır | Kurulum komutunu tekrar çalıştır |
| **Uygulama** | `~/.kagebot/app` | `%LOCALAPPDATA%\KageBot\app` |
| **Verilerin** | `~/Library/Application Support/KageBot` (Linux: `~/.local/share/kagebot`) | `%APPDATA%\KageBot` |
| **Kaldır** | `~/.kagebot`, `~/.local/bin/kagebot` ve masaüstü kısayolunu sil | `%LOCALAPPDATA%\KageBot` ve kısayolları sil |

Haberler, post kuyruğu, ayarlar ve kaynak listesi uygulamadan ayrı tutulur; güncellemede silinmez. Uygulamanın içindeki **07 Kurulum** sekmesi de aynı adımları, bulunduğun işletim sistemine göre gösterir.

---

## Ne yapar?

- **21 kaynak** (The Hacker News, BleepingComputer, The Record, CISA, Siber Bülten, Google News TR aramaları…), Kaynaklar sekmesinden düzenlenebilir
- **Önem puanı (0–100):** zero-day, aktif istismar, fidye yazılımı, veri sızıntısı, APT, kritik altyapı… (TR + EN), marka ve CVE bonusu, kaç kaynağın yazdığı, zamanla sönme
- **Kümeleme:** aynı olayı anlatan haberler tek kartta birleşir (16 kaynağın yazdığı bir saldırı tek satır olur)
- **Instagram potansiyeli:** tanınan marka, milyon/milyar ölçeği, operasyon/gözaltı, Türkiye bağlantısı
- **Post oluşturucu:** 1080×1350 / 1080×1080 / 1080×1920 kart, 6 tema, hazır açıklama + hashtag, PNG indir
  - **Sade görünüm:** tekrar eden marka/etiket/slogan yok; uzun başlık otomatik başlık + alt başlığa bölünür; "N kaynak doğruladı"
  - **Haber görseli arka planda:** habere ait görsel (RSS ya da haberin sayfasındaki kapak görseli) hafif bulanık, karartılmış ve tema rengiyle tonlanmış arka plan olur; bulanıklık ayarlanabilir. Görseller haber sitelerine aittir; paylaşmadan önce kullanım hakkını göz önünde bulundur
- **Yerel AI (isteğe bağlı):** [Ollama](https://ollama.com) kuruluysa başlık ve açıklamayı Türkçeleştirir
- **4 görünüm:** Karanlık (parçacık logolu WebGL başlık), Konsol, Bülten, Komuta — telefon, tablet ve masaüstüne uyumlu

<table><tr>
<td><img src="docs/img/konsol.jpg" alt="Konsol"></td>
<td><img src="docs/img/bulten.jpg" alt="Bülten"></td>
</tr><tr>
<td><img src="docs/img/komuta.jpg" alt="Komuta"></td>
<td><img src="docs/img/post.jpg" alt="Post oluşturucu"></td>
</tr></table>

<img src="docs/img/telefon.jpg" alt="Telefon görünümleri">

---

## Mimari

Katmanlı yapı; bağımlılıklar tek yönlü akar. Ayrıntılar: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

```
kagebot/
├── domain/      saf iş mantığı: metin, kurallar, kümeleme, puanlama (dosya/ağ yok)
├── ingest/      HTTP istemcisi, RSS/Atom ayrıştırıcı, kaynak okuyucu
├── storage/     SQLite deposu (SQL yalnızca burada)
├── services/    senkron, sıralama, post üretimi, canlı durum
├── api/         yönlendirici, REST uç noktaları, statik sunucu
├── web/         arayüz: ES modülleri (core · views · post · ui · fx) + CSS katmanları
├── config.py    yollar, ayarlar, kaynak listesi
└── app.py       kompozisyon kökü: her şey burada birbirine bağlanır
```

- Sıfır harici bağımlılık (Python standart kütüphanesi + düz JavaScript)
- 47 test (birim + gerçek sunucuyla uçtan uca), GitHub Actions ile macOS / Windows / Linux × Python 3.9 / 3.13

## Sorun giderme

| Sorun | Çözüm |
|---|---|
| Port meşgul | `kagebot --port 1338` |
| macOS'ta SSL / sertifika hatası | `/Applications/Python 3.x/Install Certificates.command` dosyasını çalıştır |
| Bir kaynak kırmızı (403) | Site bot koruması kullanıyor olabilir; Kaynaklar sekmesinden kapat |
| `kagebot` komutu bulunamadı | Yeni bir terminal penceresi aç. macOS/Linux: `~/.local/bin/kagebot`, Windows: `%LOCALAPPDATA%\KageBot\KageBot.cmd` ile de çalışır |
| Windows'ta "betik çalıştırma devre dışı" | Komutu `irm … \| iex` biçiminde, PowerShell'e yapıştırarak çalıştır (dosya olarak değil) |
