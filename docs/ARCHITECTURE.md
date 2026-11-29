# KageBot mimarisi

## İlkeler

1. **Katmanlar ve tek yönlü bağımlılık.** Üst katman alttakini kullanır, tersi olmaz.
2. **Saf çekirdek.** `domain/` hiçbir dosyaya, ağa ya da veritabanına dokunmaz; bu yüzden hızlı ve kolay test edilir.
3. **Tek kompozisyon kökü.** Bütün nesneler `app.py` içindeki `App` sınıfında bir kez kurulur ve birbirine verilir (bağımlılık enjeksiyonu). Testler sahte bir HTTP istemcisi verip gerçek sunucuyu ağsız çalıştırır.
4. **Sıfır harici bağımlılık.** Python standart kütüphanesi + düz JavaScript (ES modülleri). Kurulum = Python.
5. **Kullanıcı verisi uygulamadan ayrı.** Güncelleme veriyi silmez.

## Katmanlar

```
                ┌──────────────── web/ (tarayıcı) ────────────────┐
                │  core · views · post · ui · fx  (ES modülleri)  │
                └───────────────────────┬─────────────────────────┘
                                        │ JSON / HTTP  (POST: X-KageBot + aynı köken)
┌───────────────────────────────────────▼───────────────────────────────────────┐
│ api/        server.py (güvenlik katmanı) · router.py · routes/ (konu modülleri) │
├───────────────────────────────────────────────────────────────────────────────┤
│ services/   sync · ranking · posts · images · cve · notify/ · state            │
├───────────────────┬───────────────────────┬───────────────────────────────────┤
│ ingest/           │ storage/              │ config.py                          │
│ http · feeds ·    │ repository.py         │ Paths · SettingsStore · SourceStore │
│ fetcher           │ cve_repository.py     │ IntegrationStore · JsonFile         │
├───────────────────┴───────────────────────┴───────────────────────────────────┤
│ domain/     text.py · rules.py · clustering.py · scoring.py   (saf)            │
└───────────────────────────────────────────────────────────────────────────────┘
  control.py  arka plan aç/kapat (kagebot ac | kapat | durum)    app.py  kompozisyon kökü
```

| Modül | Sorumluluk |
|---|---|
| `domain/text.py` | Türkçe sadeleştirme, HTML temizleme, tarih ayrıştırma, kök çıkarma |
| `domain/rules.py` | Anahtar kavram kuralları, marka/CVE/Türkiye tespiti → `Analysis` |
| `domain/clustering.py` | IDF ağırlıklı benzerlikle aynı olayı anlatan haberleri kümeleme |
| `domain/scoring.py` | Önem puanı, Instagram potansiyeli, seviye; kümeyi olaya dönüştürme |
| `ingest/http.py` | Yeniden deneyen HTTP istemcisi; `public_only` ile SSRF korumalı istek (her yönlendirme doğrulanır) |
| `ingest/feeds.py` | RSS / Atom / RDF ayrıştırma (bozuk akışlara toleranslı, entity içeren XML reddedilir) |
| `ingest/fetcher.py` | Kaynağı indirip normalize edilmiş kayıtlara dönüştürme (yalnızca http(s) bağlantılar) |
| `storage/repository.py` | Haber ve gönderim kaydı SQL'i |
| `storage/cve_repository.py` | CVE SQL'i |
| `services/state.py` | Çalışma anı durumu + canlı işlem günlüğü (thread-safe) |
| `services/ranking.py` | Analiz → kümeleme → puanlama zinciri ve önbellek |
| `services/sync.py` | Paralel senkron, zamanlayıcı, olay yayını, `after_refresh` kancaları |
| `services/posts.py` | Şablon ve yerel AI (Ollama) ile post üretimi |
| `services/images.py` | Haber görseli bulma, indirme, önbellek; konu görselleri |
| `services/cve.py` | NVD/KEV/EPSS'ten çekme, firma eşleştirme, tarama zamanlayıcısı (SQL yok → `CveRepository`) |
| `services/notify/` | `format` (metin) · `clients` (Telegram/Discord) · `service` (gönderim kuralları) · `bot` (komutlar) |
| `api/server.py` | HTTP sunucusu + güvenlik katmanı: Host denetimi, CSRF, güvenlik başlıkları, hata gizleme |
| `api/routes/` | `news` · `sources` · `integrations` · `cve` · `system`; doğrulama + yanıt, iş mantığı içermez |

Güvenlik modeli ve tehdit tablosu: [SECURITY.md](../SECURITY.md)

## Senkron akışı

```
zamanlayıcı / "Şimdi senkronla"
   └─► SyncService.refresh()
         phase=fetch  → 8 iş parçacığında fetch_source()  ── her kaynak: olay "ok"/"err"
         phase=store  → repository.insert_many() + purge()  ── olay "store"
         phase=score  → ranking.ranked("world"/"tr")          ── olay "score", "crit"
   arayüz /api/status?since=<son olay> ile olayları çeker:
         canlı panel günlüğü yazar, parçacık logosu her olayda nabız atar
```

## Arayüz modülleri (`web/js`)

| Klasör | İçerik |
|---|---|
| `core/` | `api` (fetch istemcisi), `bus` (olay yolu), `store` (tek durum), `format`, `dom` |
| `views/` | `renderers` (4 görünüm için saf HTML üreticiler), `news`, `sources`, `settings`, `help` |
| `post/` | `card` (Canvas kart çizici, saf), `editor` (pencere) |
| `ui/` | `header` (durum döngüsü, canlı panel, tehdit seviyesi), `navigation`, `toast` |
| `fx/` | `particles` (WebGL parçacık motoru), `grid`, `effects` |

Modüller birbirini doğrudan çağırmak yerine `bus` üzerinden haberleşir (`data:changed`, `ui:changed`, `refresh:done`).

CSS katmanları: `tokens` (temalar) → `base` → `layout` → `news` → `modal` → `help` → `karanlik` → `responsive`.

## Responsive

| Genişlik | Düzen |
|---|---|
| > 1280 px | Tam masaüstü |
| ≤ 1280 px | Sayaçlar alt satıra, Bülten 2 sütun |
| ≤ 960 px (tablet) | Sekmeler yatay kaydırılır, Konsol tablosu kart satırına dönüşür, post penceresi tek sütun |
| ≤ 640 px (telefon) | Tek sütun, büyük dokunma alanları, tam ekran post penceresi, küçültülmüş parçacık sahnesi |

Parçacık motoru küçük ekranlarda ve zayıf işlemcilerde parçacık sayısını azaltır, ilk saniyelerde FPS düşükse ışıma katmanını kapatır, sekme gizliyken ya da sahne ekran dışındayken durur.

## Test

```bash
python -m unittest discover -s tests -t . -v
```

- `tests/test_domain.py` — metin, kurallar, kümeleme (bilinen hataların regresyon testleri dahil), puanlama
- `tests/test_ingest.py` — RSS/Atom ayrıştırma, filtre, Google News başlık ayrıştırma
- `tests/test_api.py` — sahte ağla gerçek sunucu ve geçici SQLite üzerinde uçtan uca akış, girdi doğrulama, dizin dışına çıkma koruması

## Arka plan kontrolü (`control.py`)

`kagebot ac | kapat | durum | yeniden | log` komutları burada. Çalışan sunucu veri klasörüne `kagebot.run`
dosyasını yazar (pid, adres, port, rastgele kapatma anahtarı) ve kapanırken siler. `kagebot kapat`,
`POST /api/shutdown` isteğini bu anahtarla gönderir; anahtar yalnızca kullanıcının veri klasöründe
durduğu için tarayıcıdaki bir sayfa KageBot'u kapatamaz. Sunucu yanıt vermezse süreç sonlandırılır,
süreci olmayan eski kayıtlar kendiliğinden temizlenir. `kagebot ac` sunucuyu ayrı, konsolsuz bir süreç
olarak başlatır (Windows: DETACHED_PROCESS, Unix: yeni oturum) ve çıktısını `kagebot.log` dosyasına yazar.

## Görsel, bildirim ve CVE servisleri (3.0)

- **`services/images.py`** — post kartının arka planı. Sıra: RSS görseli → kümedeki haber sayfalarının
  `og:image` / `twitter:image` / JSON-LD görseli → yalnızca Google News bağlantısı olan haberlerde başlık
  Bing News RSS'te aranır (başlık benzerliği ≥ 0,6), gerçek sayfanın görseli alınır → 600 px altı görseller
  yedekte tutulup daha büyüğü aranır. Hiçbiri yoksa `/api/image` haberin etiketine göre
  `web/assets/topics/<konu>.jpg` hazır arka planını döner (`X-Kage-Image: topic:<konu>` başlığıyla).
- **`services/notify.py`** — Telegram Bot API ve Discord webhook istemcileri, haber/CVE biçimlendirme
  (Telegram HTML, Discord embed), tekrar gönderim engeli (`deliveries` tablosu), senkron sonrası otomatik kural
  (`SyncService.after_refresh` kancası) ve Telegram komutları için uzun yoklama iş parçacığı. Komutlara yalnızca
  ayarlı sohbet kimlikleri yanıt alır.
- **`services/cve.py`** — izleme listesindeki her terim için NVD 2.0 (`keywordSearch` + ilk taramada
  `pubStartDate`, sonra `lastModStartDate` penceresi), sonuçlar CNA "affected" ve CPE firma/ürün bilgisiyle
  yerelde eşleştirilir (tek kelime → firma alanı; çok kelime → firma + ürün). CISA KEV kataloğu günde bir,
  FIRST EPSS her taramada. `cves` tablosu aynı SQLite dosyasında.
- **Ayar dosyaları** (veri klasörü): `integrations.json` (gizli alanlar API'de maskeli), `cve_watchlist.json`.
