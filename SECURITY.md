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
| **Haber sayfası / görsel adresi** üzerinden SSRF | KageBot'a yerel ağdaki bir adrese (modem, `169.254.169.254` bulut meta verisi, `127.0.0.1` servisleri) istek attırmak | Habere bağlı her istek (sayfa, görsel) dış dünyadaki bir adrese gitmek zorunda: DNS çözümlemesi sonucu özel/loopback/link-local/rezerve adresler engellenir ve **her yönlendirme adımı** yeniden doğrulanır. Görsel yanıtları imza baytlarıyla doğrulanır (JPEG/PNG/GIF/WEBP), boyut sınırlıdır. |
| **Yerel ağdaki** başka bir cihaz | Parolasız API'ye erişmek | Sunucu yalnızca `127.0.0.1`'e bağlanır. Ayarlardan ya da `--host` ile başka bir adres verilse bile `KAGEBOT_ALLOW_REMOTE=1` olmadan yine `127.0.0.1` kullanılır. |
| Bilgisayardaki **başka bir kullanıcı** | Telegram token'ını, Discord webhook'unu, kapatma anahtarını okumak | `integrations.json`, `cve_watchlist.json`, `kagebot.run` dosyaları `0600` izinle yazılır (macOS/Linux). Windows'ta kullanıcı profil klasörü zaten yalnızca o kullanıcıya açıktır. |
| **Telegram'da bota yazan yabancı** | Komutlarla haber/CVE listesi almak | Komutlara yalnızca ayarlı sohbet kimlikleri yanıt alır; yabancılara sadece kendi sohbet kimlikleri söylenir. |

## Diğer önlemler

- **SQL enjeksiyonu:** bütün sorgular parametreli; SQL yalnızca `kagebot/storage/` içinde.
- **Dosya yolu kaçışı:** statik dosyalar `web/` klasörünün dışına çıkamaz.
- **Gizli bilgiler:** token ve webhook API yanıtlarında maskelenir (`••••••abcd`); maskeli değer geri gelirse eskisi korunur. Discord webhook ve Telegram token biçimi kaydetmeden önce doğrulanır.
- **Hata mesajları:** beklenmeyen hatalarda istemciye iç ayrıntı (yığın, yol) gönderilmez.
- **Bağımlılık yok:** yalnızca Python standart kütüphanesi ve düz JavaScript; tedarik zinciri saldırı yüzeyi minimum.
- **Kapatma:** `kagebot kapat` isteği, yalnızca veri klasöründeki rastgele anahtarı bilen tarafından yapılabilir (sabit zamanlı karşılaştırma).
- **Testler:** `tests/test_security.py` ve `tests/test_api.py` (CSRF, DNS rebinding, başlıklar, SSRF yönlendirme, XML, izinler) her değişiklikte macOS / Windows / Linux CI'da çalışır.

## Bilinen sınırlar

- **Kurulum komutu** (`curl … | bash`, `irm … | iex`) GitHub'daki `main` dalından indirir; GitHub hesabının ya da deponun ele geçirilmesi kurulumu etkiler. Daha sıkı güvenlik istiyorsan önce betiği indirip oku, sonra çalıştır.
- **Veriler şifrelenmez:** veri klasörü işletim sistemi kullanıcı izinleriyle korunur (disk şifrelemesi önerilir).
- **SSRF denetimi ile bağlantı arasında** kısa bir DNS yeniden çözümleme penceresi vardır (TOCTOU); saldırganın haber sitesinin DNS'ini kontrol etmesini gerektirir.
- **Yerel yapay zekâ (Ollama)** adresi kullanıcı tarafından ayarlanır ve bilerek yerel bir servise gider.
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
`KAGEBOT_ALLOW_REMOTE=1`, `0600` secret files, masked secrets in the API, parameterised SQL, no third-party
dependencies. Known limits: installer pulls from `main`; data at rest is not encrypted; small DNS TOCTOU window.
Report vulnerabilities privately via GitHub Security Advisories.
