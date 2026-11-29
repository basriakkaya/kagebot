// Instagram kartı çizici (Canvas 2D). Saf fonksiyon: DOM'a değil, verilen canvas'a çizer.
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

const MONO = "'JetBrains Mono','Cascadia Code',Consolas,'Courier New',monospace";
const HEAVY = "'Arial Black','Segoe UI Black','Helvetica Neue',Impact,sans-serif";
const SANS = "'Segoe UI','Helvetica Neue',Arial,sans-serif";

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

function background(x, W, H, T, rnd, square) {
  x.fillStyle = "#040405"; x.fillRect(0, 0, W, H);
  const g = x.createRadialGradient(W * .85, H * .1, 10, W * .85, H * .1, W * .9);
  g.addColorStop(0, T.a + "33"); g.addColorStop(1, "transparent"); x.fillStyle = g; x.fillRect(0, 0, W, H);
  x.strokeStyle = "rgba(255,255,255,.035)"; x.lineWidth = 1;
  for (let i = 0; i < W; i += 54) { x.beginPath(); x.moveTo(i + .5, 0); x.lineTo(i + .5, H); x.stroke(); }
  for (let i = 0; i < H; i += 54) { x.beginPath(); x.moveTo(0, i + .5); x.lineTo(W, i + .5); x.stroke(); }
  for (let i = 0; i < 1600; i++) { x.fillStyle = `rgba(255,255,255,${rnd() * .05})`; x.fillRect(rnd() * W, rnd() * H, 2, 2); }
  x.save(); x.globalAlpha = .07; x.fillStyle = T.a; x.font = `bold 34px ${MONO}`; x.textAlign = "center";
  SKULL.forEach((l, i) => x.fillText(l.replace(/@/g, " "), W * .72, H - 520 + i * 36 - (square ? 40 : 0)));
  x.restore();
  for (let i = 0; i < 6; i++) { x.fillStyle = T.a + (rnd() < .5 ? "22" : "11"); x.fillRect(rnd() * W * .6, rnd() * H, 80 + rnd() * 380, 2 + rnd() * 6); }
  x.strokeStyle = T.a; x.lineWidth = 6; const L = 70, m = 28;
  [[m, m, 1, 1], [W - m, m, -1, 1], [m, H - m, 1, -1], [W - m, H - m, -1, -1]].forEach(([cx, cy, dx, dy]) => {
    x.beginPath(); x.moveTo(cx, cy + dy * L); x.lineTo(cx, cy); x.lineTo(cx + dx * L, cy); x.stroke(); });
  x.fillStyle = "rgba(0,0,0,.18)"; for (let i = 0; i < H; i += 4) x.fillRect(0, i, W, 1);
}

/**
 * @param canvas  hedef canvas (1080×1350 | 1080×1080 | 1080×1920)
 * @param item    haber kaydı
 * @param opts    {headline, summary, theme, brand}
 */
export function drawCard(canvas, item, {headline, summary, theme, brand}) {
  const x = canvas.getContext("2d"), W = canvas.width, H = canvas.height, T = CARD_THEMES[theme] || CARD_THEMES.red;
  const P = 72, rnd = seeded(item.id), story = H > 1500, square = H < 1200;
  background(x, W, H, T, rnd, square);

  // üst bar
  let y = (story ? 230 : P) + 30;
  const brandUp = upTR((brand || "@kagehaber").replace(/^@/, ""));
  x.textBaseline = "alphabetic"; x.textAlign = "left";
  x.font = `800 36px ${MONO}`; x.fillStyle = T.a; x.fillText("☠ " + brandUp, P, y + 10);
  const bw = x.measureText("☠ " + brandUp).width;
  x.font = `500 24px ${MONO}`; x.fillStyle = "#777"; x.fillText("// SİBER BÜLTEN", P + bw + 18, y + 8);
  const ds = new Date(item.published * 1000).toLocaleDateString("tr-TR", {day: "2-digit", month: "long", year: "numeric"});
  x.textAlign = "right"; x.fillStyle = "#888"; x.fillText(upTR(ds), W - P, y + 8); x.textAlign = "left";
  y += 40; x.fillStyle = T.a + "66"; x.fillRect(P, y, W - 2 * P, 2);
  x.fillStyle = T.a; x.fillRect(P, y - 1, 120, 4);

  // önem rozeti + etiketler
  y += 62;
  const sevTxt = (item.severity === "KRİTİK" ? "⚠ " : "") + item.severity;
  x.font = `900 30px ${MONO}`;
  const sw = x.measureText(sevTxt).width + 36;
  x.fillStyle = T.a; x.fillRect(P, y - 36, sw, 52);
  x.fillStyle = "#000"; x.fillText(sevTxt, P + 18, y);
  let tx = P + sw + 16;
  x.font = `600 24px ${MONO}`;
  const tags = [...(item.tr ? ["TÜRKİYE"] : []), ...item.labels.filter(l => !["MİLYON", "MİLYAR"].includes(l))].slice(0, 3);
  for (const t of tags) {
    const s = "#" + t.replace(/\s+/g, ""), w = x.measureText(s).width + 24;
    if (tx + w > W - P) break;
    x.strokeStyle = T.a + "aa"; x.lineWidth = 2; x.strokeRect(tx, y - 33, w, 46);
    x.fillStyle = T.b; x.fillText(s, tx + 12, y - 2); tx += w + 10;
  }

  // başlık + özet bloğu (otomatik boyut, boş alanda dikey ortalanır)
  y += 46;
  const footTop = H - (story ? 340 : 210);
  const head = upAuto((headline || "").trim() || item.title);
  const maxLines = square ? 4 : story ? 7 : 5;
  let fs = 96, lines;
  do { x.font = `900 ${fs}px ${HEAVY}`; lines = wrap(x, head, W - 2 * P - 34); fs -= 4; } while (lines.length > maxLines && fs > 44);
  fs += 4;
  const lh = fs * 1.12;
  if (lines.length > maxLines) { lines = lines.slice(0, maxLines); lines[maxLines - 1] += "…"; }
  const sum = (summary || "").trim(), sfs = square ? 32 : 36, slh = sfs * 1.42;
  x.font = `400 ${sfs}px ${SANS}`;
  let sl = sum ? wrap(x, sum, W - 2 * P - 34) : [];
  const headH = lines.length * lh;
  const fit = Math.max(0, Math.floor((footTop - y - headH - 46) / slh));
  if (sl.length > fit) { sl = sl.slice(0, fit); if (sl.length) sl[sl.length - 1] = sl[sl.length - 1].replace(/\s+\S*$/, "") + "…"; }
  const blockH = headH + (sl.length ? 46 + sl.length * slh : 0);
  y += Math.max(0, (footTop - y - blockH) * 0.42) + fs * .82;
  x.font = `900 ${fs}px ${HEAVY}`;
  x.fillStyle = T.a; x.fillRect(P, y - fs * .82, 10, headH - fs * .18);
  lines.forEach((l, i) => {
    x.fillStyle = T.a + "55"; x.fillText(l, P + 34 + 3, y + i * lh + 2);   // kromatik kayma
    x.fillStyle = "#fff"; x.fillText(l, P + 34, y + i * lh);
  });
  y += headH + 20;
  x.font = `400 ${sfs}px ${SANS}`; x.fillStyle = "#c4c4c8";
  sl.forEach((l, i) => x.fillText(l, P + 34, y + 20 + i * slh));

  // alt bilgi
  const fy = H - (story ? 300 : 150);
  x.fillStyle = "#ffffff22"; x.fillRect(P, fy - 40, W - 2 * P, 2);
  x.font = `500 24px ${MONO}`; x.fillStyle = "#8a8a90";
  const src = "KAYNAK: " + item.sources.slice(0, 2).join(", ") + (item.sources.length > 2 ? ` +${item.sources.length - 2}` : "");
  x.fillText(src.length > 52 ? src.slice(0, 51) + "…" : src, P, fy + 6);
  if (item.cves.length) { x.fillStyle = T.b; x.fillText(item.cves.slice(0, 2).join("  "), P, fy + 44); }
  x.textAlign = "right"; x.font = `900 46px ${MONO}`; x.fillStyle = T.a;
  x.fillText("@" + brandUp.toLocaleLowerCase("tr-TR"), W - P, fy + 18);
  x.font = `500 22px ${MONO}`; x.fillStyle = "#777"; x.fillText("TAKİP ET › BİLGİDE KAL", W - P, fy + 54);
  x.textAlign = "left";
}

export function cardFileName(item) {
  const slug = item.title.toLocaleLowerCase("tr-TR").normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/ı/g, "i")
    .replace(/[^a-z0-9]+/g, "-").slice(0, 40).replace(/^-|-$/g, "");
  const d = new Date(), stamp = d.getFullYear() + String(d.getMonth() + 1).padStart(2, "0") + String(d.getDate()).padStart(2, "0");
  return `kagehaber-${stamp}-${slug}.png`;
}
