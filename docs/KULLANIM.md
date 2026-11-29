# KageBot Kullanım Rehberi

KageBot dünyadaki ve Türkiye'deki siber güvenlik haberlerini toplar, aynı olayı yazan haberleri birleştirir,
önem sırasına koyar, seçtiğin haberden Instagram postu ve story'si hazırlar; haberleri Telegram ve Discord'a
gönderir, izlediğin firmaların CVE'lerini takip eder. Her şey kendi bilgisayarında çalışır.

> English: [USAGE.md](USAGE.md) · Yapay zekâ ile kurulum: [AI_KURULUM.md](AI_KURULUM.md)

**İçindekiler**

1. [Kurulum (bir kez)](#1-kurulum-bir-kez)
2. [Aç / kapat: terminal komutları](#2-aç--kapat-terminal-komutları)
3. [Günlük akış: haberden posta 5 adım](#3-günlük-akış-haberden-posta-5-adım)
4. [Sekmeler](#4-sekmeler)
5. [Post ve story oluşturucu](#5-post-ve-story-oluşturucu)
6. [Haber görseli nereden gelir?](#6-haber-görseli-nereden-gelir)
7. [Telegram](#7-telegram)
8. [Discord](#8-discord)
9. [Otomatik bildirim kuralları](#9-otomatik-bildirim-kuralları)
10. [CVE takibi](#10-cve-takibi)
11. [Puanlama nasıl çalışır?](#11-puanlama-nasıl-çalışır)
12. [Kaynaklar](#12-kaynaklar)
13. [Ayarlar ve yerel yapay zekâ (Ollama)](#13-ayarlar-ve-yerel-yapay-zekâ-ollama)
14. [Klavye kısayolları](#14-klavye-kısayolları)
15. [Veriler, gizlilik, güncelleme, kaldırma](#15-veriler-gizlilik-güncelleme-kaldırma)
16. [Sorun giderme](#16-sorun-giderme)

---

## 1. Kurulum (bir kez)

| Sistem | Ne yapılır |
|---|---|
| **macOS** | Terminal'i aç (⌘ + Boşluk → "Terminal"), yapıştır: `curl -fsSL https://raw.githubusercontent.com/basriakkaya/kagebot/main/scripts/install.sh \| bash` |
| **Windows 10/11** | PowerShell'i aç (Başlat → "PowerShell", yönetici gerekmez), yapıştır: `irm https://raw.githubusercontent.com/basriakkaya/kagebot/main/scripts/install.ps1 \| iex` |
| **Linux** | macOS komutunun aynısı (Python 3.9+ kurulu olmalı) |

Kurulum Python'u bulur (Windows'ta yoksa `winget` ile kurar), KageBot'u indirir, açılışı test eder,
`kagebot` ve kısa hali `kage` komutlarını terminale tanıtır, masaüstüne kısayol koyar.

> Komut, kurulumdan sonra **yeni açılan** terminallerde çalışır.
>
> **Yapay zekâ ile kurmak istersen:** [AI_KURULUM.md](AI_KURULUM.md) dosyasındaki metni kopyalayıp
> komut çalıştırabilen bir asistana yapıştır; kurar, doğrular, sonucu söyler. Aynı metin uygulamada
> **09 Kurulum** sekmesinde "Kopyala" düğmesiyle de var.

---

## 2. Aç / kapat: terminal komutları

```text
kage ac        →  arka planda açar, tarayıcıda arayüzü getirir
kage kapat     →  kapatır
kage help      →  bütün komutlar
```

| Komut | İngilizce | Ne yapar |
|---|---|---|
| `kagebot ac` | `start` | Arka planda açar ve tarayıcıyı getirir. Terminali kapatsan da çalışır. Zaten açıksa ikinci kopya açmaz. |
| `kagebot kapat` | `stop` | Çalışan KageBot'u kapatır (kısayolla açılanı da). |
| `kagebot durum` | `status` | Açık mı kapalı mı, hangi adreste, kaç dakikadır açık. |
| `kagebot yeniden` | `restart` | Kapatıp yeniden açar. Güncellemeden sonra kullan. |
| `kagebot log` | `logs` | Arka plan kayıtlarının son 40 satırı. |
| `kagebot guncelle` | `update` | Son sürümü indirir, SHA-256 ile doğrular, kurar; açıksa yeniden açar. Veriler korunur. |
| `kagebot help` | `yardim` | Bütün komutlar ve seçenekler. |
| `kagebot` | — | Ön planda çalışır; pencereyi kapatınca durur (masaüstü kısayolu bunu yapar). |

Seçenekler (her komutla): `--port 1338` · `--no-browser` · `--home KLASOR` · `--check` · `--version`.
Çıkış kodları: `0` başarılı · `1` hata · `3` KageBot kapalı (`durum`).

Bilgisayar açılınca otomatik başlasın: Windows'ta `Win + R` → `shell:startup` klasörüne `kage ac --no-browser`
çalıştıran bir kısayol koy; macOS'ta Sistem Ayarları → Genel → Giriş Öğeleri'ne `KageBot.command` dosyasını ekle.

---

## 3. Günlük akış: haberden posta 5 adım

1. **Aç:** `kage ac`. Haberler açılışta ve her 20 dakikada bir çekilir; hemen yenilemek için **Shift + R**.
2. **Seç:** **01 Dünya** / **02 Türkiye** sekmesinde haberler önem sırasıyla gelir. Paylaşmak istediğinde **Kuyruğa ekle**.
3. **Hazırla:** **03 Post kuyruğu** → **Post oluştur**. Kalıbı seç (post / story), başlığı ve açıklamayı düzenle.
4. **İndir / gönder:** **PNG indir** ve **Açıklamayı kopyala** → Instagram'a yükle. İstersen aynı kartı
   **Telegram'a gönder** / **Discord'a gönder** ile kanallarına at.
5. **İşaretle:** **Paylaşıldı olarak işaretle** → haber **04 Paylaşılanlar**'a taşınır.

---

## 4. Sekmeler

| Sekme | İçerik |
|---|---|
| **01 Dünya** | Uluslararası kaynaklardan haberler |
| **02 Türkiye** | Türkçe kaynaklar ve Türkiye ile ilgili haberler |
| **03 Post kuyruğu** | Paylaşmak için seçtiklerin (Instagram potansiyeline göre sıralı) |
| **04 Paylaşılanlar** | Paylaşıldı olarak işaretlediklerin |
| **05 CVE takip** | İzlediğin firmaların CVE'leri (sekme yanındaki sayı: görülmemiş CVE) |
| **06 Kaynaklar** | Haber kaynakları, durumları, ağırlıkları |
| **07 Entegrasyonlar** | Telegram, Discord, otomatik bildirim kuralları, son gönderimler |
| **08 Ayarlar** | Logo, Instagram hesabı, senkron aralığı, saklama süresi, Ollama |
| **09 Kurulum** | Başka bilgisayara kurulum, terminal komutları, yapay zekâ ile kurulum metni |

Haber listesinde arama (başlık, kaynak, marka, CVE), sıralama (önem / Instagram potansiyeli / en yeni),
zaman aralığı ve seviye filtresi var. Her haberde **Post oluştur**, **Kuyruğa ekle**, **Bildir**
(Telegram/Discord açıksa) ve **Gizle** düğmeleri bulunur. Aynı olayı birden fazla site yazdıysa tek satırda
birleşir ("6 kaynak").

---

## 5. Post ve story oluşturucu

### Kalıplar (Instagram 2026 kurallarına göre)

| Kalıp | Boyut | Ne zaman | Kural |
|---|---|---|---|
| **Post 4:5** | 1080×1350 | Varsayılan, önerilen | Profil ızgarası 3:4 gösterir → yanlardan ~34 px kırpılır; metin güvenli alanda tutulur |
| **Post 3:4** | 1080×1440 | Izgarada hiç kırpılmasın istiyorsan | — |
| **Kare 1:1** | 1080×1080 | Klasik kare | Izgarada üst-alt boşlukla görünür |
| **Story 9:16** | 1080×1920 | Story / Reels kapağı | Üstteki 250 px (profil, ilerleme çubuğu) ve alttaki 340 px (yanıt kutusu, bağlantı çıkartması) boş bırakılır |

**Güvenli alanı göster** kutusu önizlemede bu bölgeleri renkli gösterir; indirilen PNG'ye girmez.
Story'de bağlantı çıkartmasını (link sticker) alttaki boş bölgeye eklersin.

### Alanlar

| Alan | Açıklama |
|---|---|
| **Kart başlığı / özeti** | Görselde yazan metin. Sade görünümde uzun başlık otomatik başlık + alt satıra bölünür. |
| **Kart teması** | 6 renk; varsayılan haberin seviyesinden gelir (kritik = kırmızı). |
| **Sade görünüm** | Tek satırda seviye + bir etiket + tarih, altta kaynak sayısı ve hesabın. |
| **Arka plan görseli** | Açık/kapalı. Açıkken: **Haber görseli (otomatik)**, 12 **konu görseli** (fidye yazılımı, veri sızıntısı, zafiyet, APT, kritik altyapı, oltalama, zararlı yazılım, DDoS, operasyon, kripto, yapay zekâ, genel) ya da **Kendi görselim** (bilgisayarından yükle; sunucuya gönderilmez). |
| **Bulanıklık** | Arka planın ne kadar bulanık olacağı. |
| **Instagram açıklaması** | Sağ üstteki sayaç: karakter / 2.200 ve hashtag / 5 (Instagram Aralık 2025'ten beri en fazla 5 hashtag kabul ediyor). Üzerine gelince "devamı" demeden görünen ilk 125 karakter görünür. Hazır şablon en alakalı 5 hashtag'i seçer. |
| **Yerel AI ile Türkçeleştir** | Ollama açıksa başlığı ve açıklamayı Türkçeye çevirip yeniden yazar. |
| **Telegram'a / Discord'a gönder** | Ekrandaki kartı (seçtiğin kalıpta) açıklamayla birlikte gönderir. Yalnızca o hedef açıksa görünür. |

Kart seçeneklerin ve son seçtiğin kalıp tarayıcıda hatırlanır.

---

## 6. Haber görseli nereden gelir?

Sırayla denenir, ilk iyi sonuçta durulur:

1. Haber akışındaki (RSS) görsel
2. Haberi yazan sitelerin sayfasındaki kapak görseli (`og:image`, `twitter:image`, JSON-LD) — kümedeki en fazla 5 site
3. Yalnızca Google News bağlantısı olan haberlerde başlık **Bing News RSS**'te aranır, aynı haber bulunursa
   gerçek sayfasındaki görsel alınır (Google News bağlantıları yönlendirme sayfasıdır, görsel vermez)
4. 600 px'ten küçük görseller atlanıp daha büyüğü aranır
5. Hiçbiri yoksa haberin konusuna uygun **hazır arka plan** kullanılır (KageBot için üretildi, yazısız ve logosuz,
   telif sorunu yok). Düzenleyici bu durumda "Haber görseli bulunamadı · hazır görsel: …" yazar.

Bulunan görseller bilgisayarında önbelleğe alınır. **Telif:** haber görselleri haber sitelerine aittir;
paylaşmadan önce bunu göz önünde bulundur, gerekirse konu görselini ya da kendi görselini seç.

---

## 7. Telegram

**07 Entegrasyonlar → Telegram**

1. Telegram'da **@BotFather**'a yaz → `/newbot` → bota bir ad ve kullanıcı adı ver → verdiği **token**'ı kopyala.
2. KageBot'ta **Bot token** alanına yapıştır, **Telegram bildirimlerini aç**'ı işaretle, **Kaydet**.
3. Mesajların nereye gideceğini seç:
   - **Kendine:** botuna Telegram'da `/start` yaz → KageBot'ta **Sohbetleri bul** → çıkan sohbete tıkla.
   - **Grup:** botu gruba ekle, grupta `/start` yaz → **Sohbetleri bul**.
   - **Kanal:** botu kanala **yönetici** olarak ekle → sohbet kimliğine `@kanaladi` yaz
     (gizli kanalda kanala bir mesaj at → **Sohbetleri bul**).
   - Birden fazla sohbet: kimlikleri virgülle ayır.
4. **Kaydet** → **Test mesajı gönder**.

**Bot komutları** (yalnızca yukarıda yazdığın sohbetlerden yanıt verir; yabancı sohbetlere yalnızca kendi kimliğini söyler):

| Komut | Yanıt |
|---|---|
| `/son [n]` | En önemli dünya haberleri |
| `/tr [n]` | Türkiye haberleri |
| `/kritik` | Kritik seviye haberler |
| `/ara kelime` | Son 7 günde arama |
| `/cve [firma]` | İzlenen firmalardaki son CVE'ler |
| `/durum` | KageBot sürümü ve son senkron |
| `/id` | Bu sohbetin kimliği |
| `/yardim` | Komut listesi |

Komutlar KageBot açıkken çalışır (bilgisayarın açık ve `kage ac` yapılmış olmalı).

---

## 8. Discord

**07 Entegrasyonlar → Discord**

1. Discord'da kanalın yanındaki ⚙ **Kanalı düzenle** → **Entegrasyonlar** → **Webhook'lar** → **Yeni webhook**.
2. **Webhook URL'sini kopyala** → KageBot'ta **Webhook adresi**'ne yapıştır → **Discord bildirimlerini aç** → **Kaydet**.
3. **Test mesajı gönder**.

Bildirimler renkli kart (embed) olarak gelir: başlık, özet, seviye, önem, bölge, kaynaklar, CVE'ler ve görsel.
Renk seviyeyi gösterir (kırmızı kritik, amber yüksek, mavi orta).

---

## 9. Otomatik bildirim kuralları

**07 Entegrasyonlar → Otomatik haber bildirimi**

- **En düşük seviye:** yalnızca kritik / yüksek ve üstü / orta ve üstü / hepsi
- **Bölge:** Dünya, Türkiye ya da ikisi
- **Anahtar kelimeler:** boşsa hepsi; doluysa başlık, özet, marka ya da CVE'de geçenler (ör. `fidye, e-devlet, microsoft`)
- **Senkron başına en fazla:** bir senkronda en çok kaç haber gönderilsin (varsayılan 5)

Her senkrondan sonra kurala uyan ve **son 12 saatte yayımlanmış** haberler gönderilir. Bir haber aynı hedefe
ikinci kez gitmez (haber sonradan başka kaynaklarla birleşse bile). **Son gönderimler** listesi neyin ne zaman
gittiğini, hata olduysa nedenini gösterir.

**CVE bildirimi:** izlediğin firmalarda yeni CVE çıkınca gönderilir — CVSS sınırının üstündekiler ve
(işaretliyse) aktif istismar edilenler (CISA KEV) puandan bağımsız. Bir taramada en fazla 10 tekil mesaj, kalanı tek özet.

---

## 10. CVE takibi

**05 CVE takip** sekmesi yalnızca **eklediğin firma ve ürünlerin** CVE'lerini gösterir.

1. **İzlenen firmalar** kutusuna yaz ya da **Hızlı ekle**'den seç: `Fortinet`, `Microsoft`, `Cisco IOS XE`, `Palo Alto Networks`…
   - Tek kelime (firma adı) → o firmanın kendi ürünleri. Adında "Microsoft" geçen üçüncü taraf eklentiler gelmez.
   - Firma + ürün (`Microsoft Exchange`, `Cisco IOS XE`) → yalnızca o ürün.
2. Ekleyince ilk tarama kendiliğinden başlar (ilk taramada geriye **30 gün**; 7–120 gün seçilebilir).
   Sonra **iki saatte bir** yalnızca değişenler alınır. **Şimdi tara** ile hemen tarayabilirsin.
3. Tablo: CVE numarası (NVD'ye bağlantı), **CVSS** puanı ve seviyesi, firma/ürünler, açıklama ve CWE,
   yayın tarihi, **EPSS** (önümüzdeki 30 günde istismar olasılığı). **AKTİF İSTİSMAR** etiketi CISA KEV
   kataloğundakiler; **FİDYE** etiketi fidye yazılımı kampanyalarında kullanılanlar.
4. Filtreler: firma, en düşük CVSS, zaman, arama, **Yalnızca aktif istismar**.
5. **Görüldü** / **Hepsini görüldü say** → sekme yanındaki sayı sıfırlanır. **Bildir** → Telegram/Discord'a gönderir.
6. Bir firmayı geçici durdurmak için ‖, kaldırmak için × düğmesi.

**Kaynaklar:** NVD 2.0 (resmi CVE veritabanı), CISA KEV, FIRST EPSS — üçü de herkese açık, hesap gerekmez.
NVD anahtarsız 30 saniyede 5 istek kabul eder; çok firma izliyorsan ücretsiz **NVD API anahtarı**
([nvd.nist.gov/developers](https://nvd.nist.gov/developers/request-an-api-key)) taramayı ~10 kat hızlandırır.

---

## 11. Puanlama nasıl çalışır?

**Önem (0–100)** ve seviye: **Kritik** ≥ 72 · **Yüksek** ≥ 50 · **Orta** ≥ 30 · **Düşük** < 30.
Yükseltenler: zero-day, aktif istismar, fidye yazılımı, veri sızıntısı, APT, kritik altyapı, RCE (TR + EN);
tanınan markalar ve CVE'ler; dünya haberinde Türkiye bağlantısı; aynı olayı yazan kaynak sayısı; kaynak ağırlığı.
Puan 48 saatte yarıya iner.

**Instagram potansiyeli:** önem + tanınan marka + milyon/milyar ölçeği + operasyon/gözaltı + yapay zekâ +
Türkiye bağlantısı. Yalnızca teknik yama/CVE haberleri düşük alır.

---

## 12. Kaynaklar

**06 Kaynaklar:** **Kaynak ekle** (RSS/Atom adresi), **Açık** kutusu, **Ağırlık** (önem çarpanı),
**IG** (Instagram potansiyeli çarpanı), **Filtre** (genel teknoloji sitelerinden yalnızca güvenlik haberleri),
**Durum** (son çekim; kırmızıysa site bot koruması kullanıyor olabilir), **Varsayılanlara dön**.
Google News araması kaynak olarak: `https://news.google.com/rss/search?q=ARAMA+when:3d&hl=tr&gl=TR&ceid=TR:tr`

---

## 13. Ayarlar ve yerel yapay zekâ (Ollama)

**08 Ayarlar:** logo (kuru kafa / monogram), Instagram hesabı (varsayılan `@kagehaber`), senkron aralığı
(varsayılan 20 dk), haber saklama (varsayılan 14 gün). **Ollama** (isteğe bağlı): [ollama.com](https://ollama.com)'dan
kur, `ollama pull qwen2.5:7b`, Ayarlar'da **Yerel AI**'yı aç → **Ollama bağlantı testi**.

---

## 14. Klavye kısayolları

| Tuş | İşlev |
|---|---|
| `1` – `9` | Sekmeler |
| `/` | Aramaya git |
| `Shift + R` | Haberleri şimdi çek |
| `Esc` | Açık pencereyi kapat |

---

## 15. Veriler, gizlilik, güncelleme, kaldırma

| | macOS / Linux | Windows |
|---|---|---|
| **Uygulama** | `~/.kagebot/app` | `%LOCALAPPDATA%\KageBot\app` |
| **Verilerin** | `~/Library/Application Support/KageBot` (Linux: `~/.local/share/kagebot`) | `%APPDATA%\KageBot` |

Veri klasöründe: `kagebot.db` (haberler, CVE'ler, gönderim kaydı), `settings.json`, `sources.json`,
`integrations.json` (bildirim ayarları), `secrets.json` (Windows'ta DPAPI ile şifreli gizli bilgiler), `cve_watchlist.json`, `images/` (görsel önbelleği), `kagebot.log`.

**Gizli bilgiler:** Telegram token'ı, Discord webhook'u ve NVD anahtarı işletim sisteminin kasasında şifreli durur
(Windows DPAPI, macOS Anahtar Zinciri, Linux Secret Service). **07 Entegrasyonlar** sekmesinin üstündeki kilitli satır
hangi kasanın kullanıldığını gösterir.

**Gizlilik:** KageBot yalnızca haber kaynaklarına, Bing News RSS'e (görsel eşleştirme), NVD/CISA/FIRST'e (CVE), günde bir kez
api.github.com'a (güncelleme denetimi; Ayarlar'dan kapatılır) ve senin açtığın Telegram/Discord'a bağlanır. Token ve webhook arayüzde maskeli görünür, başka hiçbir yere gönderilmez.
Arayüz yalnızca `127.0.0.1` üzerinden açılır.

- **Güncelleme:** `kage guncelle`. Veriler korunur. Yeni sürüm çıkınca arayüzün üstünde sarı **GÜNCELLEME** bandı
  belirir; **09 Kurulum** sekmesinin altındaki **Güncellemeleri denetle** düğmesi hemen bakar. Komut kurulum betiğini
  çalıştırır: en son yayımlanmış sürümü indirir ve SHA-256 ile doğrular (Windows'ta ayrı bir pencerede); belirli bir sürüm için `KAGEBOT_VERSION=3.2.0`. Güvenlik ayrıntıları: [SECURITY.md](../SECURITY.md)
- **Kaldırma:** `kage kapat`; macOS/Linux'ta `~/.kagebot`, `~/.local/bin/kagebot`, `~/.local/bin/kage` ve masaüstü
  kısayolunu, Windows'ta `%LOCALAPPDATA%\KageBot` ve kısayolları sil. Verileri de silmek için veri klasörünü sil.

---

## 16. Sorun giderme

| Sorun | Çözüm |
|---|---|
| `kage` / `kagebot` bulunamadı | Yeni terminal aç. Olmazsa: macOS/Linux `~/.local/bin/kagebot`, Windows `%LOCALAPPDATA%\KageBot\KageBot.cmd` |
| `kage ac` başarısız | `kage log`; çoğu zaman port doludur → `kage ac --port 1338` |
| Telegram: "token geçersiz" | BotFather'dan aldığın token'ı tekrar yapıştır |
| Telegram: "sohbet bulunamadı" | Bota `/start` yaz ya da botu kanala **yönetici** olarak ekle |
| Telegram komutlarına yanıt yok | KageBot açık mı (`kage durum`)? Sohbet **Sohbet kimliği** alanında yazılı mı? |
| Discord: "webhook geçersiz" | Webhook silinmiş olabilir; yenisini oluşturup yapıştır |
| CVE taraması yavaş / "hız sınırı" | Ücretsiz NVD API anahtarı gir |
| Post kartında haber görseli yok | O haber için hiçbir yerde görsel bulunamadı; konu görseli kullanılır ya da kendi görselini yükle |
| macOS'ta SSL hatası | `/Applications/Python 3.x/Install Certificates.command` |
| Bir kaynak kırmızı (403) | Site bot koruması kullanıyor; 06 Kaynaklar'dan kapat |

Hâlâ çözülmediyse: [github.com/basriakkaya/kagebot/issues](https://github.com/basriakkaya/kagebot/issues)
