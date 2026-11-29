# Güvenlik / Security

KageBot yalnızca senin bilgisayarında çalışan, hesapsız ve buluta bağlanmayan bir uygulamadır. Bu belge neyi
nasıl koruduğunu, bilinen sınırları ve bir açığı nasıl bildireceğini anlatır. (English summary at the end.)

## Tehdit modeli

| Saldırgan | Ne yapmaya çalışır | Koruma |
|---|---|---|
| Tarayıcıda açtığın **kötü niyetli bir site** | `127.0.0.1:1337`'ye arka planda istek atıp ayarlarını değiştirmek, Telegram'ına mesaj attırmak, kaynak listeni bozmak (CSRF) | Yazma istekleri (POST) yalnızca `X-KageBot: 1` başlığıyla, `application/json` olarak, aynı kökenden (`Origin` ve port eşleşmeli, `Sec-Fetch-Site: same-origin`) kabul edilir. Özel başlık tarayıcıda CORS ön kontrolü gerektirir; KageBot hiçbir CORS izni vermez. |
| **DNS rebinding** (kendi alan adını 127.0.0.1'e çeviren site) | API yanıtlarını okumak | `Host` başlığı yalnızca `127.0.0.1`, `localhost`, `::1` olabilir; aksi halde `421`. |
| Başka sitenin KageBot'u **çerçeve içine alması** (clickjacking) ya da `<img>/<script>` ile veri okuması | Seni kandırıp tıklatmak, veri sızdırmak | `Content-Security-Policy: frame-ancestors 'none'`, `X-Frame-Options: DENY`, `Cross-Origin-Resource-Policy: same-origin`. |
| **Kötü niyetli bir RSS akışı** | `javascript:` bağlantısıyla XSS, HTML enjeksiyonu, XML entity bombası | Bağlantılar sunucuda ve arayüzde yalnızca `http(s)` ise kabul edilir. Arayüzde dış metin her zaman kaçışlanır (`esc`), CSP `script-src 'self'` (satır içi script yok). Entity tanımı (`<!ENTITY`) içeren XML ayrıştırılmaz. |
| **Haber sayfası / görsel adresi** üzerinden SSRF ve **DNS rebinding** | KageBot'a yerel ağdaki bir adrese (modem, `169.254.169.254` bulut meta verisi, `127.0.0.1` servisleri) istek attırmak | Habere bağlı her istekte ad **bir kez** çözülür, dönen adreslerin hiçbiri özel/loopback/link-local/rezerve olamaz ve bağlantı **tam o doğrulanan IP'ye** kurulur (HTTPS'te sertifika yine alan adına göre doğrulanır). Denetim ile bağlantı arasında DNS değişse bile etkisi olmaz. **Her yönlendirme adımı** aynı denetimden geçer. Görsel yanıtları imza baytlarıyla doğrulanır, boyut sınırlıdır. |
| **Yerel ağdaki** başka bir cihaz | Parolasız API'ye erişmek | Sunucu yalnızca `127.0.0.1`'e bağlanır. Ayarlardan ya da `--host` ile başka bir adres verilse bile `KAGEBOT_ALLOW_REMOTE=1` olmadan yine `127.0.0.1` kullanılır. |
| Bilgisayardaki **başka bir kullanıcı** ya da diski kopyalayan biri | Telegram token'ını, Discord webhook'unu, NVD anahtarını, kapatma anahtarını okumak | Gizli bilgiler işletim sisteminin kasasında **şifreli** durur: Windows **DPAPI** (kullanıcıya bağlı), macOS **Anahtar Zinciri**, Linux **Secret Service** (GNOME Keyring / KWallet). Gizli değer hiçbir komut satırı argümanında geçmez (stdin). Kasa yoksa (masaüstü oturumu olmayan Linux) `0600` izinli dosyaya düşülür ve arayüz bunu açıkça gösterir. Eski sürümün düz metin değerleri ilk açılışta kasaya taşınır, ayar dosyasından silinir. `kagebot.run` ve diğer ayar dosyaları `0600`. |
| **Kurulum paketinin değiştirilmesi** (aktarım sırasında, sahte ayna, deponun ana dalına kötü kod) | Bilgisayarına değiştirilmiş KageBot kurdurmak | Kurulum betikleri ana daldan değil, **yayımlanmış sürümden** kurar. Her sürüm GitHub Actions'ta testlerden geçip derlenir; `SHA256SUMS` yayımlanır ve **Sigstore kaynak kanıtı** (build provenance) eklenir. Betik paketi indirip **SHA-256'yı doğrular**, eşleşmezse durur; `gh` kuruluysa kaynak kanıtını da doğrular. Her sürümden sonra CI, kurulumu Windows / macOS / Linux'ta gerçekten çalıştırıp doğrular. |
| **Telegram'da bota yazan yabancı** | Komutlarla haber/CVE listesi almak | Komutlara yalnızca ayarlı sohbet kimlikleri yanıt alır; yabancılara sadece kendi sohbet kimlikleri söylenir. |

## Diğer önlemler

- **SQL enjeksiyonu:** bütün sorgular parametreli; SQL yalnızca `kagebot/storage/` içinde.
- **Dosya yolu kaçışı:** statik dosyalar `web/` klasörünün dışına çıkamaz.
- **Gizli bilgiler:** token ve webhook API yanıtlarında maskelenir (`••••••abcd`); maskeli değer geri gelirse eskisi korunur. Discord webhook ve Telegram token biçimi kaydetmeden önce doğrulanır.
- **Hata mesajları:** beklenmeyen hatalarda istemciye iç ayrıntı (yığın, yol) gönderilmez.
- **Bağımlılık yok:** yalnızca Python standart kütüphanesi ve düz JavaScript; tedarik zinciri saldırı yüzeyi minimum.
- **Kapatma:** `kagebot kapat` isteği, yalnızca veri klasöründeki rastgele anahtarı bilen tarafından yapılabilir (sabit zamanlı karşılaştırma).
- **Güncelleme denetimi:** günde bir kez yalnızca `api.github.com`'a kimlik bilgisi içermeyen bir GET gider. Yanıttan sadece `x.y.z` biçimindeki sürüm etiketi ve bu deponun sürüm sayfası alınır; başka her şey yok sayılır. `kage guncelle` aynı doğrulamalı kurulum betiğini çalıştırır, kendi başına hiçbir şey indirip çalıştırmaz. Kapatmak için: Ayarlar → Güncellemeler ya da `KAGEBOT_NO_UPDATE_CHECK=1`.
- **Testler:** `tests/test_security.py` ve `tests/test_api.py` (CSRF, DNS rebinding, başlıklar, SSRF yönlendirme, XML, izinler) her değişiklikte macOS / Windows / Linux CI'da çalışır.

## Kalan risk ve senin yapabileceklerin

Yazılımla tamamen kapatılamayan, ama etkisi en aza indirilmiş noktalar:

- **İlk güven (bootstrap):** Tek satırlık komut kurulum betiğini GitHub'dan indirir. Betik paketi doğrular, ama betiğin
  kendisine GitHub'ın TLS'i üzerinden güvenilir. Daha sıkı istersen betiği de doğrulayarak kur:
  ```bash
  curl -fsSLO https://github.com/basriakkaya/kagebot/releases/latest/download/install.sh
  curl -fsSLO https://github.com/basriakkaya/kagebot/releases/latest/download/SHA256SUMS
  sha256sum -c --ignore-missing SHA256SUMS          # macOS: shasum -a 256 -c --ignore-missing SHA256SUMS
  gh attestation verify install.sh -R basriakkaya/kagebot   # isteğe bağlı: GitHub Actions'ta derlendiğinin kanıtı
  bash install.sh
  ```
- **GitHub hesabı:** Deponun sahibi hesabın ele geçirilmesi her yazılım için en büyük tedarik zinciri riskidir.
  GitHub'da **iki adımlı doğrulama** (tercihen güvenlik anahtarı / passkey) açık olmalı.
- **Linux'ta kasa:** Masaüstü oturumu yoksa (sunucu) gizli bilgiler şifresiz ama `0600` dosyada kalır; arayüz bunu uyarır.
- **Vekil sunucu (proxy):** Sistem proxy'si tanımlıysa adı proxy çözdüğü için IP sabitleme yapılamaz; adres ve
  yönlendirme denetimi yine yapılır.
- **Haber veritabanı** (haber başlıkları, CVE'ler) şifrelenmez; gizli bilgi içermez. Disk şifrelemesi önerilir.
- **Yerel yapay zekâ (Ollama)** adresi bilerek yerel bir servise gider; kullanıcı ayarıdır.
- **Haber görselleri** haber sitelerine aittir; paylaşım hakkı kullanıcının sorumluluğundadır.

## Açık bildirme

Bir güvenlik açığı bulursan lütfen herkese açık issue açmadan önce GitHub'da
**Security → Report a vulnerability** (özel bildirim) ile bildir:
https://github.com/basriakkaya/kagebot/security/advisories/new

---

## English summary

KageBot is a local-only app (UI on `127.0.0.1`). Protections: CSRF (custom `X-KageBot` header + same-origin
`Origin`/`Sec-Fetch-Site` + JSON only, no CORS), DNS-rebinding (`Host` allow-list → 421), clickjacking/CORP/CSP
(`script-src 'self'`, `frame-ancestors 'none'`), SSRF for news pages/images (public addresses only, every redirect
re-validated, image magic-byte check), XML entity rejection, `http(s)`-only links, loopback-only binding unless
`KAGEBOT_ALLOW_REMOTE=1`, secrets in the OS vault (Windows DPAPI, macOS Keychain, Linux Secret Service; `0600` file
fallback), DNS-pinned connections for article/image fetches (no rebinding/TOCTOU), installers that install only
published releases and verify SHA-256 (+ Sigstore build provenance with `gh`), post-release install tests on all three
OSes, a daily update check against api.github.com that accepts only a `x.y.z` tag and this repo's release URL (opt-out:
`KAGEBOT_NO_UPDATE_CHECK=1`; `kage guncelle` re-runs the verified installer), masked secrets in the API, parameterised SQL, no third-party dependencies. Residual: bootstrap trust in GitHub TLS
for the one-liner (verify `install.sh` manually if you prefer) and the maintainer's GitHub account (2FA).
Report vulnerabilities privately via GitHub Security Advisories.
