// Instagram kartı çizici (Canvas 2D). Saf fonksiyon: DOM'a değil, verilen canvas'a çizer.
//
// İki düzen:
//   sade    (varsayılan) → tekrar eden marka/etiket/slogan yok, tek etiket, "N kaynak doğruladı"
//   klasik               → ilk sürümün dolu düzeni
// İsteğe bağlı arka plan: habere ait fotoğraf, hafif bulanık + karartılmış + tema rengiyle tonlanmış.
import {SKULL, upAuto, upTR} from "../core/format.js";

export const CARD_THEMES = {
  red:    {a: "#ff1f3d", b: "#ff6b81", name: "Kırmızı alarm"},
  green:  {a: "#00ff6a", b: "#7dffb0", name: "Matrix"},
  purple: {a: "#b14cff", b: "#d9a3ff", name: "Neon mor"},
  amber:  {a: "#ffb000", b: "#ffd77a", name: "Amber"},
  cyan:   {a: "#00e5ff", b: "#8af3ff", name: "Buz"},
  white:  {a: "#f2f2f2", b: "#9a9a9a", name: "Mono"},
};
export const THEME_BY_SEVERITY = {"KRİTİK": "red", "YÜKSEK": "amber", "ORTA": "cyan", "DÜŞÜK": "green"};

// Instagram kalıpları (2026 kuralları):
//  · Profil ızgarası her gönderiyi 3:4 gösterir → 4:5 gönderide her yandan ~34 px kırpılır (1:1 boşlukla gösterilir).
//  · Story'de üstteki ~250 px (profil, ilerleme çubuğu) ve alttaki ~340 px (yanıt kutusu,
//    bağlantı çıkartması) Instagram arayüzünün altında kalır.
// safe: metnin girmeyeceği kenar payları (px). grid: profil ızgarasında kırpılan yan pay.
export const FORMATS = {
  post:   {w: 1080, h: 1350, name: "Post 4:5", hint: "Önerilen gönderi boyutu", safe: {t: 72, b: 72, x: 72}, grid: 34},
  tall:   {w: 1080, h: 1440, name: "Post 3:4", hint: "Profil ızgarasında kırpılmaz", safe: {t: 72, b: 72, x: 72}, grid: 0},
  square: {w: 1080, h: 1080, name: "Kare 1:1", hint: "Izgarada üst-alt boşlukla görünür", safe: {t: 64, b: 64, x: 72}, grid: 0},
  story:  {w: 1080, h: 1920, name: "Story 9:16", hint: "Üst 250 px ve alt 340 px Instagram arayüzü", safe: {t: 270, b: 380, x: 72}, grid: 0},
};
export const formatOf = canvas => Object.entries(FORMATS).find(([, f]) => f.h === canvas.height)?.[0] || "post";

// Sade düzende kartta gösterilmeyen etiketler: her habere uyan genel ifadeler ya da rozeti tekrar edenler
const GENERIC_TAGS = new Set(["SALDIRI", "ZAFİYET", "KRİTİK SEVİYE", "MİLYON", "MİLYAR"]);

const MONO = "'JetBrains Mono','Cascadia Code',Consolas,'Courier New',monospace";
const HEAVY = "'Arial Black','Segoe UI Black','Helvetica Neue',Impact,sans-serif";
const SANS = "'Segoe UI','Helvetica Neue',Arial,sans-serif";

/** "Başlık. Devamı…" → ["Başlık", "Devamı…"] (ilk cümle başlık, kalanı alt başlık olur) */
export function splitHeadline(text) {
  const t = (text || "").trim();
  const m = t.match(/^(.{12,}?)(?:([.!?:])|\s[-–—|]\s)\s+(.{15,})$/);
  if (!m) return [t, ""];
  return [m[1].trim() + (m[2] === "!" || m[2] === "?" ? m[2] : ""), m[3].trim()];
}

function wrap(ctx, text, maxW) {
  const lines = []; let line = "";
  for (const w of text.split(/\s+/).filter(Boolean)) {
    const test = line ? line + " " + w : w;
    if (ctx.measureText(test).width > maxW && line) { lines.push(line); line = w; } else line = test;
  }
  if (line) lines.push(line);
  return lines;
}

// Aynı haber her çizimde aynı "rastgele" süslemeleri alsın
function seeded(str) {
  let h = 2166136261;
  for (const c of str) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619); }
  return () => { h ^= h << 13; h ^= h >>> 17; h ^= h << 5; return ((h >>> 0) % 10000) / 10000; };
}

const supportsFilter = (() => {
  try { const c = document.createElement("canvas").getContext("2d"); c.filter = "blur(2px)"; return c.filter === "blur(2px)"; }
  catch { return false; }
})();

/* ───────── arka plan katmanları ───────── */
function photoLayer(x, W, H, img, T, blur) {
  // kapla (cover) + bulanıklık kenarları boş kalmasın diye biraz taşır
  const s = Math.max(W / img.naturalWidth, H / img.naturalHeight) * 1.08;
  const w = img.naturalWidth * s, h = img.naturalHeight * s, dx = (W - w) / 2, dy = (H - h) / 2;
  const px = 1 + blur * 20;
  if (supportsFilter) {
    x.filter = `blur(${px}px) saturate(0.85) brightness(0.9)`;
    x.drawImage(img, dx, dy, w, h);
    x.filter = "none";
  } else {                                   // eski tarayıcı: küçült-büyüt ile bulanıklaştır
    const f = 1 + Math.round(px / 2.5), off = document.createElement("canvas");
    off.width = Math.ceil(W / f); off.height = Math.ceil(H / f);
    off.getContext("2d").drawImage(img, dx / f, dy / f, w / f, h / f);
    x.imageSmoothingEnabled = true; x.imageSmoothingQuality = "high";
    x.drawImage(off, 0, 0, W, H);
  }
  // okunabilirlik: genel karartma + üst/alt ve sol taraf gradyanları
  x.fillStyle = "rgba(0,0,0,.22)"; x.fillRect(0, 0, W, H);
  let g = x.createLinearGradient(0, 0, 0, H);
  g.addColorStop(0, "rgba(0,0,0,.72)"); g.addColorStop(.22, "rgba(0,0,0,.12)");
  g.addColorStop(.62, "rgba(0,0,0,.30)"); g.addColorStop(1, "rgba(0,0,0,.9)");
  x.fillStyle = g; x.fillRect(0, 0, W, H);
  g = x.createLinearGradient(0, 0, W, 0);
  g.addColorStop(0, "rgba(0,0,0,.45)"); g.addColorStop(.75, "rgba(0,0,0,0)");
  x.fillStyle = g; x.fillRect(0, 0, W, H);
  // tema rengiyle hafif tonlama (fotoğraf temanın parçası gibi dursun)
  x.save(); x.globalCompositeOperation = "soft-light"; x.globalAlpha = .3; x.fillStyle = T.a; x.fillRect(0, 0, W, H); x.restore();
}

function baseLayer(x, W, H, T, rnd, square, {photo, clean}) {
  x.fillStyle = "#040405"; x.fillRect(0, 0, W, H);
  if (photo) photoLayer(x, W, H, photo.img, T, photo.blur);
  else {
    const g = x.createRadialGradient(W * .85, H * .1, 10, W * .85, H * .1, W * .9);
    g.addColorStop(0, T.a + "33"); g.addColorStop(1, "transparent"); x.fillStyle = g; x.fillRect(0, 0, W, H);
  }
  x.strokeStyle = photo ? "rgba(255,255,255,.025)" : "rgba(255,255,255,.035)"; x.lineWidth = 1;
  for (let i = 0; i < W; i += 54) { x.beginPath(); x.moveTo(i + .5, 0); x.lineTo(i + .5, H); x.stroke(); }
  for (let i = 0; i < H; i += 54) { x.beginPath(); x.moveTo(0, i + .5); x.lineTo(W, i + .5); x.stroke(); }
  if (!photo) {
    for (let i = 0; i < 1600; i++) { x.fillStyle = `rgba(255,255,255,${rnd() * .05})`; x.fillRect(rnd() * W, rnd() * H, 2, 2); }
    x.save(); x.globalAlpha = .07; x.fillStyle = T.a; x.font = `bold 34px ${MONO}`; x.textAlign = "center";
    SKULL.forEach((l, i) => x.fillText(l.replace(/@/g, " "), W * .72, H - 520 + i * 36 - (square ? 40 : 0)));
    x.restore();
  }
  // glitch şeritleri: klasikte 6, sadede alt bölgede 2, fotoğraflıda yok
  const strips = photo ? 0 : clean ? 2 : 6;
  for (let i = 0; i < strips; i++) {
    const yy = clean ? H * (.7 + rnd() * .15) : rnd() * H;
    x.fillStyle = T.a + (rnd() < .5 ? "22" : "11"); x.fillRect(rnd() * W * .6, yy, 80 + rnd() * 380, 2 + rnd() * 4);
  }
  x.strokeStyle = T.a; x.lineWidth = 6; const L = 70, m = 28;
  [[m, m, 1, 1], [W - m, m, -1, 1], [m, H - m, 1, -1], [W - m, H - m, -1, -1]].forEach(([cx, cy, dx, dy]) => {
    x.beginPath(); x.moveTo(cx, cy + dy * L); x.lineTo(cx, cy); x.lineTo(cx + dx * L, cy); x.stroke(); });
  x.fillStyle = "rgba(0,0,0,.18)"; for (let i = 0; i < H; i += 4) x.fillRect(0, i, W, 1);
}

/* ───────── parçalar ───────── */
function badge(x, item, T, X, y) {
  const sevTxt = (item.severity === "KRİTİK" ? "⚠ " : "") + item.severity;
  x.font = `900 30px ${MONO}`;
  const sw = x.measureText(sevTxt).width + 36;
  x.fillStyle = T.a; x.fillRect(X, y - 36, sw, 52);
  x.fillStyle = "#000"; x.fillText(sevTxt, X + 18, y);
  return sw;
}

function tags(x, list, T, X, y, maxX) {
  x.font = `600 24px ${MONO}`;
  for (const t of list) {
    const s = "#" + t.replace(/\s+/g, ""), w = x.measureText(s).width + 24;
    if (X + w > maxX) break;
    x.strokeStyle = T.a + "aa"; x.lineWidth = 2; x.strokeRect(X, y - 33, w, 46);
    x.fillStyle = T.b; x.fillText(s, X + 12, y - 2); X += w + 10;
  }
}

function sourceLine(item, clean) {
  const n = item.sources.length;
  if (clean) return n >= 3 ? `${n} KAYNAK DOĞRULADI` : n === 2 ? `KAYNAK: ${item.sources.join(" · ")}` : `KAYNAK: ${item.sources[0]}`;
  return "KAYNAK: " + item.sources.slice(0, 2).join(", ") + (n > 2 ? ` +${n - 2}` : "");
}

/**
 * @param canvas  hedef canvas (1080×1350 | 1080×1080 | 1080×1920)
 * @param item    haber kaydı
 * @param opts    {headline, summary, theme, brand, clean=true, photo: {img, blur 0..1} | null}
 */
export function drawCard(canvas, item, {headline, summary, theme, brand, clean = true, photo = null}) {
  const x = canvas.getContext("2d"), W = canvas.width, H = canvas.height, T = CARD_THEMES[theme] || CARD_THEMES.red;
  const F = FORMATS[formatOf(canvas)], S = F.safe;
  const P = S.x, rnd = seeded(item.id), story = H > 1500, square = H < 1200;
  baseLayer(x, W, H, T, rnd, square, {photo, clean});
  x.textBaseline = "alphabetic"; x.textAlign = "left";

  const brandUp = upTR((brand || "@kagehaber").replace(/^@/, ""));
  const ds = upTR(new Date(item.published * 1000).toLocaleDateString("tr-TR", {day: "2-digit", month: "long", year: "numeric"}));
  let y = S.t + 30;

  if (clean) {
    // tek satır: önem rozeti + en fazla 1 anlamlı etiket · sağda tarih
    const sw = badge(x, item, T, P, y + 26);
    const tagList = [...(item.tr ? ["TÜRKİYE"] : []), ...item.labels.filter(l => !GENERIC_TAGS.has(l))].slice(0, 1);
    tags(x, tagList, T, P + sw + 16, y + 26, W - P - 260);
    x.font = `500 24px ${MONO}`; x.fillStyle = photo ? "#aaa" : "#888"; x.textAlign = "right";
    x.fillText(ds, W - P, y + 18); x.textAlign = "left";
    y += 76; x.fillStyle = T.a + "55"; x.fillRect(P, y, W - 2 * P, 2);
  } else {
    x.font = `800 36px ${MONO}`; x.fillStyle = T.a; x.fillText("☠ " + brandUp, P, y + 10);
    const bw = x.measureText("☠ " + brandUp).width;
    x.font = `500 24px ${MONO}`; x.fillStyle = "#777"; x.fillText("// SİBER BÜLTEN", P + bw + 18, y + 8);
    x.textAlign = "right"; x.fillStyle = "#888"; x.fillText(ds, W - P, y + 8); x.textAlign = "left";
    y += 40; x.fillStyle = T.a + "66"; x.fillRect(P, y, W - 2 * P, 2);
    x.fillStyle = T.a; x.fillRect(P, y - 1, 120, 4);
    y += 62;
    const sw = badge(x, item, T, P, y);
    tags(x, [...(item.tr ? ["TÜRKİYE"] : []), ...item.labels.filter(l => !["MİLYON", "MİLYAR"].includes(l))].slice(0, 3), T, P + sw + 16, y, W - P);
  }

  // başlık + alt başlık (otomatik boyut, boş alanda dikey ortalanır)
  y += 46;
  const footTop = H - S.b - 150;
  const head = upAuto((headline || "").trim() || item.title);
  const maxLines = square ? 4 : story ? 7 : 5;
  let fs = story ? 104 : square ? 84 : 96, lines;
  do { x.font = `900 ${fs}px ${HEAVY}`; lines = wrap(x, head, W - 2 * P - 34); fs -= 4; } while (lines.length > maxLines && fs > 44);
  fs += 4;
  const lh = fs * 1.12;
  if (lines.length > maxLines) { lines = lines.slice(0, maxLines); lines[maxLines - 1] += "…"; }
  const sum = (summary || "").trim(), sfs = square ? 32 : story ? 40 : 36, slh = sfs * 1.42;
  x.font = `400 ${sfs}px ${SANS}`;
  let sl = sum ? wrap(x, sum, W - 2 * P - 34) : [];
  const headH = lines.length * lh;
  const maxSub = clean ? (square ? 2 : story ? 4 : 3) : 99;
  const fit = Math.min(maxSub, Math.max(0, Math.floor((footTop - y - headH - 46) / slh)));
  if (sl.length > fit) { sl = sl.slice(0, fit); if (sl.length) sl[sl.length - 1] = sl[sl.length - 1].replace(/[\s,;:]+\S*$/, "") + "…"; }
  const blockH = headH + (sl.length ? 46 + sl.length * slh : 0);
  y += Math.max(0, (footTop - y - blockH) * (clean ? 0.5 : 0.42)) + fs * .82;
  x.font = `900 ${fs}px ${HEAVY}`;
  x.fillStyle = T.a; x.fillRect(P, y - fs * .82, 10, headH - fs * .18);
  if (photo) { x.shadowColor = "rgba(0,0,0,.85)"; x.shadowBlur = 26; }
  lines.forEach((l, i) => {
    if (!photo) { x.fillStyle = T.a + "55"; x.fillText(l, P + 34 + 3, y + i * lh + 2); }   // kromatik kayma
    x.fillStyle = "#fff"; x.fillText(l, P + 34, y + i * lh);
  });
  y += headH + 20;
  x.font = `400 ${sfs}px ${SANS}`; x.fillStyle = photo ? "#d8d8dc" : "#c4c4c8";
  sl.forEach((l, i) => x.fillText(l, P + 34, y + 20 + i * slh));
  x.shadowBlur = 0; x.shadowColor = "transparent";

  // alt bilgi
  const fy = H - S.b - 78;
  x.fillStyle = "#ffffff22"; x.fillRect(P, fy - 40, W - 2 * P, 2);
  x.font = `600 24px ${MONO}`; x.fillStyle = photo ? "#b5b5bb" : "#8a8a90";
  const src = sourceLine(item, clean);
  x.fillText(src.length > 46 ? src.slice(0, 45) + "…" : src, P, fy + (clean ? 18 : 6));
  if (item.cves.length) { x.fillStyle = T.b; x.font = `500 24px ${MONO}`; x.fillText(item.cves.slice(0, 2).join("  "), P, fy + (clean ? 54 : 44)); }
  x.textAlign = "right"; x.font = `900 46px ${MONO}`; x.fillStyle = T.a;
  x.fillText("@" + brandUp.toLocaleLowerCase("tr-TR"), W - P, fy + (clean ? 30 : 18));
  if (!clean) { x.font = `500 22px ${MONO}`; x.fillStyle = "#777"; x.fillText("TAKİP ET › BİLGİDE KAL", W - P, fy + 54); }
  x.textAlign = "left";
}

/** Önizleme kılavuzu (dışa aktarılmaz): Instagram arayüzünün kapattığı ve ızgarada kırpılan alanlar. */
export function drawGuides(canvas, fmt) {
  const x = canvas.getContext("2d"), F = FORMATS[fmt] || FORMATS.post, W = canvas.width = F.w, H = canvas.height = F.h;
  x.clearRect(0, 0, W, H);
  x.font = `600 26px ${MONO}`; x.textBaseline = "middle";
  const zone = (y0, h, text) => {
    x.fillStyle = "rgba(255,40,70,.28)"; x.fillRect(0, y0, W, h);
    x.fillStyle = "#fff"; x.textAlign = "center"; x.fillText(text, W / 2, y0 + h / 2);
  };
  if (fmt === "story") {
    zone(0, 250, "PROFİL · İLERLEME ÇUBUĞU (250 px)");
    zone(H - 340, 340, "YANIT KUTUSU · BAĞLANTI ÇIKARTMASI (340 px)");
  }
  if (F.grid) {
    x.fillStyle = "rgba(255,176,0,.22)"; x.fillRect(0, 0, F.grid, H); x.fillRect(W - F.grid, 0, F.grid, H);
    x.save(); x.translate(W - F.grid / 2, H / 2); x.rotate(Math.PI / 2); x.fillStyle = "#ffd77a"; x.textAlign = "center";
    x.font = `600 ${Math.min(24, F.grid * .6)}px ${MONO}`; x.fillText("PROFİL IZGARASINDA KIRPILIR", 0, 0); x.restore();
  }
  x.setLineDash([14, 10]); x.strokeStyle = "rgba(0,229,255,.8)"; x.lineWidth = 3;
  const s = F.safe; x.strokeRect(s.x, s.t, W - 2 * s.x, H - s.t - s.b);
  x.setLineDash([]);
}

export function cardFileName(item, fmt = "post") {
  const slug = item.title.toLocaleLowerCase("tr-TR").normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/ı/g, "i")
    .replace(/[^a-z0-9]+/g, "-").slice(0, 40).replace(/^-|-$/g, "");
  const d = new Date(), stamp = d.getFullYear() + String(d.getMonth() + 1).padStart(2, "0") + String(d.getDate()).padStart(2, "0");
  return `kagehaber-${stamp}-${fmt}-${slug}.png`;
}
