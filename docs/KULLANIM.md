# KageBot Kullanım Rehberi

KageBot dünyadaki ve Türkiye'deki siber güvenlik haberlerini toplar, aynı olayı yazan haberleri birleştirir,
önem sırasına koyar ve seçtiğin haberden Instagram postu (görsel + açıklama) hazırlar. Her şey kendi
bilgisayarında çalışır; hesap, bulut ya da API anahtarı gerekmez.

**İçindekiler**

1. [Kurulum (bir kez)](#1-kurulum-bir-kez)
2. [Aç / kapat: terminal komutları](#2-aç--kapat-terminal-komutları)
3. [Günlük akış: haberden posta 5 adım](#3-günlük-akış-haberden-posta-5-adım)
4. [Sekmeler](#4-sekmeler)
5. [Post düzenleyici](#5-post-düzenleyici)
6. [Puanlama nasıl çalışır?](#6-puanlama-nasıl-çalışır)
7. [Kaynak ekleme ve düzenleme](#7-kaynak-ekleme-ve-düzenleme)
8. [Ayarlar ve yerel yapay zekâ (Ollama)](#8-ayarlar-ve-yerel-yapay-zekâ-ollama)
9. [Klavye kısayolları](#9-klavye-kısayolları)
10. [Veriler, güncelleme, kaldırma](#10-veriler-güncelleme-kaldırma)
11. [Sorun giderme](#11-sorun-giderme)

---

## 1. Kurulum (bir kez)

| Sistem | Ne yapılır |
|---|---|
| **macOS** | Terminal'i aç (⌘ + Boşluk → "Terminal"), şunu yapıştır: `curl -fsSL https://raw.githubusercontent.com/basriakkaya/kagebot/main/scripts/install.sh \| bash` |
| **Windows 10/11** | PowerShell'i aç (Başlat → "PowerShell"), şunu yapıştır: `irm https://raw.githubusercontent.com/basriakkaya/kagebot/main/scripts/install.ps1 \| iex` |
| **Linux** | macOS komutunun aynısı (Python 3.9+ kurulu olmalı) |

Kurulum şunları yapar: Python'u bulur (Windows'ta yoksa `winget` ile kurar), KageBot'u indirir, açılışı
test eder, `kagebot` ve kısa hali `kage` komutlarını terminale tanıtır, masaüstüne kısayol koyar.

> Komut, kurulumdan sonra **yeni açılan** terminallerde çalışır. Kurulumun yapıldığı pencerede çalışmayabilir.

---

## 2. Aç / kapat: terminal komutları

Bir kez kurduktan sonra bir daha kurulum yapmana gerek yok. Her seferinde terminalde:

```text
kage ac        →  arka planda açar, tarayıcıda arayüzü getirir
kage kapat     →  kapatır
```

`kage` ile `kagebot` aynı şeydir; istediğini yaz.

### Tüm komutlar

| Komut | İngilizce | Ne yapar |
|---|---|---|
| `kagebot ac` | `start` | Arka planda açar ve tarayıcıyı getirir. Terminali kapatsan da çalışmaya devam eder. Zaten açıksa ikinci kopya açmaz, sadece tarayıcıyı açar. |
| `kagebot kapat` | `stop` | Çalışan KageBot'u kapatır. Masaüstü kısayoluyla açılmış olanı da kapatır. |
| `kagebot durum` | `status` | Açık mı kapalı mı, hangi adreste, kaç dakikadır açık. |
| `kagebot yeniden` | `restart` | Kapatıp yeniden açar. Güncellemeden sonra kullan. |
| `kagebot log` | `logs` | Arka planda çalışırken yazılan kayıtların son 40 satırı. Bir şey ters giderse ilk buraya bak. |
| `kagebot help` | `yardim` | Bütün komutları ve seçenekleri gösterir. |
| `kagebot` | — | Ön planda çalışır: pencere açık kaldıkça çalışır, pencereyi kapatınca durur. Masaüstü kısayolu bunu yapar. |

### Seçenekler

Her komutla birlikte kullanılabilir:

| Seçenek | Örnek | Ne işe yarar |
|---|---|---|
| `--port` | `kage ac --port 1338` | 1337 portu başka bir programdaysa farklı port kullanır |
| `--no-browser` | `kage ac --no-browser` | Tarayıcıyı otomatik açmaz |
| `--home` | `kage ac --home D:\kage-veri` | Verileri başka bir klasörde tutar (ikinci bir profil gibi) |
| `--check` | `kagebot --check` | Kurulumu doğrular ve çıkar |
| `--version` | `kagebot --version` | Sürümü gösterir |

### Örnek bir gün

```text
$ kage ac
KageBot arka planda açılıyor… hazır  ->  http://127.0.0.1:1337
Kapatmak için:  kagebot kapat

$ kage durum
KageBot 2.2.0 ÇALIŞIYOR  ->  http://127.0.0.1:1337   (pid 8412, 95 dk)

$ kage kapat
KageBot kapatıldı.
```

### Betiklerde kullanmak için çıkış kodları

`0` başarılı · `1` hata · `3` KageBot kapalı (`durum` komutunda). Örneğin bilgisayar açılınca
otomatik başlatmak için: Windows'ta `Win + R` → `shell:startup` klasörüne `kage ac --no-browser`
çalıştıran bir kısayol koy; macOS'ta Sistem Ayarları → Genel → Giriş Öğeleri'ne masaüstündeki
`KageBot.command` dosyasını ekle.

### Nasıl çalışıyor? (merak edenlere)

`kage ac` KageBot'u ayrı, penceresiz bir süreç olarak başlatır. Çalışan KageBot veri klasörüne
`kagebot.run` adında küçük bir dosya yazar (adres, port, süreç numarası, rastgele bir kapatma
anahtarı). `kage durum` ve `kage kapat` KageBot'u bu dosyadan bulur. Kapatma isteği bu anahtarı
ister; anahtar yalnızca senin veri klasöründe durduğu için tarayıcıda açtığın bir web sitesi
KageBot'u kapatamaz. KageBot kapanınca dosya silinir; elektrik kesintisi gibi bir durumda kalırsa
bir sonraki komut onu kendiliğinden temizler.

---

## 3. Günlük akış: haberden posta 5 adım

1. **Aç:** `kage ac`. Açılışta ve sonra her 20 dakikada bir haberler otomatik çekilir.
   Hemen yenilemek için arayüzde **Shift + R**'ye bas (dakikada en fazla bir kez).
2. **Seç:** **01 Dünya** ya da **02 Türkiye** sekmesinde haberler önem sırasıyla gelir.
   Üstteki büyük haber günün en önemlisidir. Paylaşmak istediklerinde **Kuyruğa ekle**'ye bas.
3. **Hazırla:** **03 Post kuyruğu**'nda bir habere tıkla → **Post oluştur**. Düzenleyicide kart
   başlığını, özeti ve Instagram açıklamasını düzenle.
4. **İndir:** **PNG İNDİR**'e bas (4:5 portre, 1:1 kare ya da 9:16 story). Açıklamayı
   **Açıklamayı kopyala** ile panoya al. Instagram'da görseli yükle, açıklamayı yapıştır.
5. **İşaretle:** **Paylaşıldı olarak işaretle**. Haber **04 Paylaşılanlar**'a taşınır, bir daha
   listede karşına çıkmaz.

---

## 4. Sekmeler

| Sekme | İçerik |
|---|---|
| **01 Dünya** | Uluslararası kaynaklardan haberler |
| **02 Türkiye** | Türkçe kaynaklar ve Türkiye ile ilgili haberler |
| **03 Post kuyruğu** | Paylaşmak için seçtiklerin |
| **04 Paylaşılanlar** | Paylaşıldı olarak işaretlediklerin |
| **05 Kaynaklar** | Haber kaynakları, durumları, ağırlıkları |
| **06 Ayarlar** | Görünüm, logo, Instagram hesabı, senkron aralığı, Ollama |
| **07 Kurulum** | Başka bilgisayara kurulum, komutlar, sorun giderme |

**Haber listesinde:**

- **Arama:** başlık, kaynak, marka ya da CVE numarası (`/` tuşu aramaya gider).
- **Sıralama:** Önem · Instagram potansiyeli · En yeni.
- **Zaman:** son 24 saat / 3 / 7 / 14 gün.
- **Seviye filtresi:** Kritik / Yüksek / Orta / Düşük çiplerine tıklayarak aç-kapat.
- **Her haberde:** kaç kaynağın yazdığı, etiketler (fidye yazılımı, veri sızıntısı, zero-day…),
  geçen markalar ve CVE'ler. **Gizle** haberi listeden kaldırır.

Aynı olayı birden fazla site yazdıysa bunlar **tek satırda birleşir**; "6 kaynak" gibi görürsün.
Çok kaynak = büyük olay demektir ve puanı yükseltir.

---

## 5. Post düzenleyici

| Alan | Açıklama |
|---|---|
| **Kart başlığı** | Görselde büyük yazan kısım. Sade görünümde uzun başlık otomatik olarak başlık + alt satıra bölünür. |
| **Kart özeti** | Görseldeki kısa açıklama (en fazla 3 satır gösterilir). |
| **Kart teması** | 6 renk. Varsayılan renk haberin önem seviyesinden gelir (kritik = kırmızı). |
| **Sade görünüm** | Görselde gereksiz yazı yok: tek satırda seviye, bir etiket ve tarih; altta kaynak sayısı ve hesabın. Kapatırsan klasik, daha yoğun düzen gelir. |
| **Haber görseli arka planda** | Haberin kendi fotoğrafı kartın tamamına, hafif bulanık ve karartılmış olarak yerleşir. Görsel bulunamazsa (çoğunlukla yalnızca Google News'ten gelen haberlerde) kart siyah tasarıma döner ve yanında "Bu haber için görsel bulunamadı" yazar. |
| **Bulanıklık** | Arka plan fotoğrafının ne kadar bulanık olacağı. |
| **Instagram açıklaması** | Başlık, özet, kaynaklar, önem seviyesi, hashtag'ler. Serbestçe düzenleyebilirsin. |
| **Yerel AI ile Türkçeleştir** | Ollama açıksa başlığı ve açıklamayı Türkçeye çevirip yeniden yazar. |
| **Şablona dön** | Yaptığın değişiklikleri silip otomatik şablona döner. |
| **Taslağı kaydet** | Düzenlemeni saklar; düzenleyiciyi tekrar açınca kaldığın yerden devam edersin. |

Kart seçeneklerin (sade görünüm, görsel, bulanıklık) tarayıcıda hatırlanır.

> **Telif:** Arka plandaki fotoğraflar haber sitelerine aittir. Paylaşmadan önce bunu göz önünde bulundur;
> gerekirse "Haber görseli arka planda" kutusunu kapatıp siyah tasarımı kullan.

---

## 6. Puanlama nasıl çalışır?

**Önem (0–100)** ve buna göre seviye: **Kritik** ≥ 72 · **Yüksek** ≥ 50 · **Orta** ≥ 30 · **Düşük** < 30.

Puanı yükseltenler:

- Başlık ve özetteki kavramlar (Türkçe ve İngilizce): zero-day, aktif istismar, fidye yazılımı,
  veri sızıntısı, APT / devlet destekli saldırı, kritik altyapı, uzaktan kod çalıştırma (RCE)…
- Tanınan markalar (Microsoft, Google, Apple, bankalar, operatörler…) ve CVE numaraları
- Dünya haberinde Türkiye bağlantısı
- Aynı olayı yazan kaynak sayısı
- Kaynağın **ağırlığı** (05 Kaynaklar'da ayarlanır)

Puan zamanla düşer: 48 saatte yarıya iner, böylece eski haberler yenilere yer açar.

**Instagram potansiyeli** ayrı bir puandır: önem + tanınan marka + milyon/milyar ölçeği +
operasyon/gözaltı + yapay zekâ + Türkiye bağlantısı. Yalnızca teknik yama/CVE haberleri düşük alır.
Paylaşılacak haberi seçerken sıralamayı **Instagram potansiyeli** yapmak işini kolaylaştırır.

---

## 7. Kaynak ekleme ve düzenleme

**05 Kaynaklar** sekmesinde:

- **Kaynak ekle** → ad, bölge (Dünya / Türkiye), RSS ya da Atom adresi gir → **Kaydet**.
  Yeni kaynak bir sonraki senkronda çekilir.
- **Açık** kutusu kaynağı geçici olarak kapatır.
- **Ağırlık** önem puanını, **IG** Instagram potansiyelini çarpar (1 = normal, 1.3 = %30 fazla).
- **Filtre** açıksa o kaynaktan yalnızca siber güvenlik haberleri alınır (genel teknoloji siteleri için).
- **Durum** son çekimin sonucunu gösterir. Kırmızıysa site bot koruması kullanıyor olabilir.
- **Varsayılanlara dön** listeyi ilk kurulumdaki haline getirir.

Google News'te istediğin bir aramayı kaynak yapmak için:

```text
https://news.google.com/rss/search?q=ARAMA+when:3d&hl=tr&gl=TR&ceid=TR:tr
```

`ARAMA` yerine örneğin `siber+saldırı+banka` yaz.

---

## 8. Ayarlar ve yerel yapay zekâ (Ollama)

**06 Ayarlar** sekmesinde:

- **Görünüm:** Karanlık (varsayılan, parçacık logolu), Konsol, Bülten, Komuta.
- **Logo:** Kuru kafa ya da monogram; Karanlık görünümdeki parçacık logosu buna göre oluşur.
- **Instagram hesabı:** kartlarda ve açıklamalarda yazan hesap (varsayılan `@kagehaber`).
- **Senkron aralığı:** haberlerin kaç dakikada bir çekileceği (varsayılan 20).
- **Haber saklama:** kaç gün geriye kadar haber tutulacağı (varsayılan 14).

**Ollama (isteğe bağlı):** açıklamaları Türkçeye çevirip yeniden yazmak için bilgisayarında
çalışan bir dil modeli. Kurmak için [ollama.com](https://ollama.com)'dan indir, sonra terminalde
`ollama pull qwen2.5:7b` yaz. Ayarlar'da **Yerel AI**'yı aç ve **Ollama bağlantı testi**ne bas.
Ollama yoksa KageBot şablonla çalışmaya devam eder.

---

## 9. Klavye kısayolları

| Tuş | İşlev |
|---|---|
| `1` – `7` | Sekmeler arasında geçiş |
| `/` | Aramaya git |
| `Shift + R` | Haberleri şimdi çek |
| `Esc` | Açık pencereyi kapat |

---

## 10. Veriler, güncelleme, kaldırma

| | macOS / Linux | Windows |
|---|---|---|
| **Uygulama** | `~/.kagebot/app` | `%LOCALAPPDATA%\KageBot\app` |
| **Verilerin** | `~/Library/Application Support/KageBot` (Linux: `~/.local/share/kagebot`) | `%APPDATA%\KageBot` |
| **Arka plan kaydı** | veri klasöründe `kagebot.log` | veri klasöründe `kagebot.log` |

- **Güncelleme:** kurulum komutunu tekrar çalıştır, ardından `kage yeniden`. Haberlerin, kuyruğun ve ayarların korunur.
- **Kaldırma:** önce `kage kapat`. Sonra macOS/Linux'ta `~/.kagebot`, `~/.local/bin/kagebot`, `~/.local/bin/kage`
  ve masaüstü kısayolunu; Windows'ta `%LOCALAPPDATA%\KageBot` klasörünü ve kısayolları sil.
  Verileri de silmek istersen veri klasörünü sil.

---

## 11. Sorun giderme

| Sorun | Çözüm |
|---|---|
| `kage` / `kagebot` komutu bulunamadı | Yeni bir terminal penceresi aç. Olmazsa macOS/Linux: `~/.local/bin/kagebot`, Windows: `%LOCALAPPDATA%\KageBot\KageBot.cmd` |
| `kage ac` "başarısız" diyor | `kage log` ile son satırlara bak. Çoğu zaman port doludur: `kage ac --port 1338` |
| `kage durum` "yanıt vermiyor" diyor | `kage yeniden` |
| Port meşgul | `kage ac --port 1338` |
| macOS'ta SSL / sertifika hatası | `/Applications/Python 3.x/Install Certificates.command` dosyasını çalıştır |
| Bir kaynak kırmızı (403) | Site bot koruması kullanıyor; 05 Kaynaklar'dan kapatabilirsin |
| Post kartında görsel yok | O haber için site görsel vermiyor (özellikle Google News). Kart siyah tasarımla çalışır. |
| Windows'ta "betik çalıştırma devre dışı" | Kurulum komutunu dosya olarak değil, `irm … \| iex` biçiminde PowerShell'e yapıştırarak çalıştır |

Hâlâ çözülmediyse: [github.com/basriakkaya/kagebot/issues](https://github.com/basriakkaya/kagebot/issues)
