// Post oluşturucu penceresi: taslak al, düzenle, PNG indir, açıklamayı kopyala, paylaşıldı işaretle
import {api} from "../core/api.js";
import {emit} from "../core/bus.js";
import {$, $$, esc, safeUrl} from "../core/dom.js";
import {S, prefs} from "../core/store.js";
import {toast} from "../ui/toast.js";
import {sendButtons} from "../views/integrations.js";
import {CARD_THEMES, FORMATS, THEME_BY_SEVERITY, cardFileName, drawCard, drawGuides, splitHeadline} from "./card.js";

export const TOPIC_NAMES = {
  fidye: "Fidye yazılımı", sizinti: "Veri sızıntısı", zafiyet: "Zafiyet / zero-day", apt: "APT / devlet destekli",
  altyapi: "Kritik altyapı", oltalama: "Oltalama / dolandırıcılık", malware: "Zararlı yazılım", ddos: "DDoS",
  operasyon: "Operasyon / gözaltı", kripto: "Kripto", yapayzeka: "Yapay zekâ", genel: "Genel siber saldırı",
};
const MAX_CAPTION = 2200, MAX_TAGS = 5, FOLD = 125;   // Instagram açıklama kuralları

// Kart seçenekleri tarayıcıda hatırlanır
const OPT = {
  clean: prefs.get("card_clean", "1") === "1",
  photo: prefs.get("card_photo", "1") === "1",
  blur: Number(prefs.get("card_blur", "0.2")),
  fmt: FORMATS[prefs.get("card_fmt", "post")] ? prefs.get("card_fmt", "post") : "post",
  guides: prefs.get("card_guides", "0") === "1",
};
const E = {cur: null, post: null, theme: "red", photo: null, photoFor: null, bg: "auto", upload: null, token: 0, objUrl: null};

function draw() {
  if (!E.cur) return;
  drawCard($("#cardCanvas"), E.cur, {
    headline: $("#eHead").value, summary: $("#eSum").value, theme: E.theme, brand: S.settings.brand,
    clean: OPT.clean, photo: OPT.photo && E.photo ? {img: E.photo, blur: OPT.blur} : null,
  });
}

function setTheme(t) {
  E.theme = t;
  $$("#themes .sw").forEach(x => x.classList.toggle("on", x.dataset.t === t));
}

function photoStatus(text, state = "") {
  const el = $("#photoState");
  el.textContent = text;
  el.dataset.state = state;
}

function useImage(src, token, status, state) {
  const img = new Image();
  img.onload = () => {
    if (token !== E.token) return;          // bu arada başka habere geçildiyse yok say
    E.photo = img; E.photoFor = E.cur.id;
    photoStatus(status, state);
    draw();
  };
  img.onerror = () => { if (token === E.token) photoStatus("Görsel açılamadı", "none"); };
  img.src = src;
}

// Arka plan görseli: haber görseli (sunucu bulur; yoksa konuya uygun hazır görsel), seçilen konu görseli
// ya da kullanıcının yüklediği dosya. Görsel blob olarak alınır → canvas PNG dışa aktarılabilir kalır.
async function loadPhoto(item) {
  const token = ++E.token;
  E.photo = null;
  if (!OPT.photo) { photoStatus(""); draw(); return; }
  if (E.bg === "upload") {
    if (!E.upload) { photoStatus("“Görsel yükle” ile bir dosya seç", "none"); draw(); return; }
    return useImage(E.upload, token, "Kendi görselin kullanılıyor", "ok");
  }
  photoStatus(E.bg === "auto" ? "Haber görseli aranıyor…" : "Görsel yükleniyor…", "busy");
  const q = `/api/image?id=${encodeURIComponent(item.id)}` + (E.bg !== "auto" ? `&topic=${E.bg}` : "");
  try {
    const r = await fetch(q);
    if (token !== E.token) return;
    if (!r.ok) throw new Error();
    const kind = r.headers.get("X-Kage-Image") || "news";
    if (E.objUrl) URL.revokeObjectURL(E.objUrl);
    E.objUrl = URL.createObjectURL(await r.blob());
    if (kind === "news") return useImage(E.objUrl, token, "Haber görseli kullanılıyor", "ok");
    const topic = kind.split(":")[1] || "genel";
    const msg = E.bg === "auto" ? `Haber görseli bulunamadı · hazır görsel: ${TOPIC_NAMES[topic] || topic}` : `Hazır görsel: ${TOPIC_NAMES[topic] || topic}`;
    useImage(E.objUrl, token, msg, E.bg === "auto" ? "topic" : "ok");
  } catch {
    if (token === E.token) { photoStatus("Görsel alınamadı", "none"); draw(); }
  }
}

function setFormat(fmt) {
  OPT.fmt = fmt; prefs.set("card_fmt", fmt);
  const F = FORMATS[fmt], c = $("#cardCanvas");
  c.width = F.w; c.height = F.h;
  $$("#fmtTabs button").forEach(b => b.classList.toggle("on", b.dataset.f === fmt));
  $("#dlPng").textContent = `PNG indir · ${F.w}×${F.h}`;
  $("#fmtHint").textContent = F.hint + (fmt === "story" ? " — bu alanlara metin konmaz; bağlantı çıkartmasını alttaki boşluğa ekle." :
    fmt === "post" ? " — profil ızgarasında yanlardan ~34 px kırpılır, metin güvenli alanda kalır." : "");
  drawGuides($("#guideCanvas"), fmt);
  placeGuides();
  draw();
}

function placeGuides() {
  const c = $("#cardCanvas"), g = $("#guideCanvas");
  g.classList.toggle("on", OPT.guides);
  Object.assign(g.style, {left: c.offsetLeft + "px", top: c.offsetTop + "px", width: c.offsetWidth + "px", height: c.offsetHeight + "px"});
}

function updateMeter() {
  const t = $("#eCap").value, tags = (t.match(/(^|\s)#[\p{L}\p{N}_]+/gu) || []).length, m = $("#capMeter");
  m.textContent = `${t.length}/${MAX_CAPTION} karakter · ${tags}/${MAX_TAGS} hashtag`;
  m.classList.toggle("warn", t.length > MAX_CAPTION || tags > MAX_TAGS);
  m.title = "Instagram'da “devamı” demeden görünen kısım:\n" + t.slice(0, FOLD);
}

const current = () => ({headline: $("#eHead").value, summary: $("#eSum").value, caption: $("#eCap").value, theme: E.theme, ai: !!E.post?.ai});

export async function openPost(item, opts = {}) {
  const switching = E.cur?.id !== item.id;
  E.cur = item;
  if (!opts.keepTheme) setTheme(item.post?.theme || THEME_BY_SEVERITY[item.severity] || "red");
  try {
    if (!S.settings.brand) S.settings = await api("/api/settings");
    E.post = (await api("/api/post", {id: item.id, ai: !!opts.ai, regen: !!opts.regen})).post;
  } catch (e) { return toast(e.message, true); }
  let head = E.post.headline, sum = E.post.summary;
  // sade düzen: iki cümlelik başlığı böl (kayıtlı taslak ve AI çıktısı olduğu gibi kalır)
  if (OPT.clean && !E.post.ai && !(item.post && !opts.regen)) {
    const [h, rest] = splitHeadline(head);
    if (rest) { head = h; if (!sum) sum = rest; }
  }
  $("#eHead").value = head;
  $("#eSum").value = sum;
  $("#eCap").value = E.post.caption;
  updateMeter();
  $("#aiBadge").innerHTML = E.post.ai ? '<span class="tag draft">AI taslağı</span>' : "";
  $("#aiBtn").hidden = !S.settings.ollama_enabled;
  $("#mLinks").innerHTML = "Kaynaklar: " + item.links.map(l => `<a href="${safeUrl(l.u)}" target="_blank" rel="noopener noreferrer">${esc(l.s)}</a>`).join("");
  sendButtons();
  $("#modal").classList.add("on");
  document.body.style.overflow = "hidden";
  if (switching) { E.bg = "auto"; E.upload = null; $("#bgSel").value = "auto"; }
  if (switching || E.photoFor !== item.id) loadPhoto(item);
  draw();
  requestAnimationFrame(placeGuides);
}

export function closePost() {
  $("#modal").classList.remove("on");
  document.body.style.overflow = "";
}
export const isPostOpen = () => $("#modal").classList.contains("on");

async function copyCaption() {
  try { await navigator.clipboard.writeText($("#eCap").value); }
  catch { $("#eCap").select(); document.execCommand("copy"); }
  toast("Açıklama panoya kopyalandı");
}

function downloadPng() {
  $("#cardCanvas").toBlob(b => {
    const a = Object.assign(document.createElement("a"), {href: URL.createObjectURL(b), download: cardFileName(E.cur, OPT.fmt)});
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }, "image/png");
  toast("PNG indiriliyor");
}

function initOptions() {
  $("#fmtTabs").innerHTML = Object.entries(FORMATS).map(([k, f]) =>
    `<button type="button" role="tab" data-f="${k}">${f.name}<small>${f.w}×${f.h}</small></button>`).join("");
  $("#fmtTabs").addEventListener("click", e => { const b = e.target.closest("button[data-f]"); if (b) setFormat(b.dataset.f); });
  $("#bgTopics").innerHTML = Object.entries(TOPIC_NAMES).map(([k, n]) => `<option value="${k}">${n}</option>`).join("");
  $("#optClean").checked = OPT.clean;
  $("#optPhoto").checked = OPT.photo;
  $("#optGuides").checked = OPT.guides;
  $("#optBlur").value = Math.round(OPT.blur * 100);
  $("#optBlurRow").hidden = $("#bgRow").hidden = !OPT.photo;
  $("#optClean").addEventListener("change", e => {
    OPT.clean = e.target.checked; prefs.set("card_clean", OPT.clean ? "1" : "0");
    if (E.cur) openPost(E.cur, {regen: !E.cur.post, keepTheme: true});
  });
  $("#optPhoto").addEventListener("change", e => {
    OPT.photo = e.target.checked; prefs.set("card_photo", OPT.photo ? "1" : "0");
    $("#optBlurRow").hidden = $("#bgRow").hidden = !OPT.photo;
    if (E.cur) loadPhoto(E.cur);
  });
  $("#optGuides").addEventListener("change", e => {
    OPT.guides = e.target.checked; prefs.set("card_guides", OPT.guides ? "1" : "0"); placeGuides();
  });
  $("#bgSel").addEventListener("change", e => {
    E.bg = e.target.value;
    if (E.bg === "upload" && !E.upload) $("#bgFile").click();
    if (E.cur) loadPhoto(E.cur);
  });
  $("#bgUpload").addEventListener("click", () => $("#bgFile").click());
  $("#bgFile").addEventListener("change", e => {
    const f = e.target.files[0];
    if (!f) return;
    if (E.upload) URL.revokeObjectURL(E.upload);
    E.upload = URL.createObjectURL(f); E.bg = "upload"; $("#bgSel").value = "upload";
    e.target.value = "";
    if (E.cur) loadPhoto(E.cur);
  });
  $("#optBlur").addEventListener("input", e => {
    OPT.blur = e.target.value / 100; prefs.set("card_blur", String(OPT.blur));
    draw();
  });
  addEventListener("resize", placeGuides);
  setFormat(OPT.fmt);
}

export function initEditor() {
  $("#themes").innerHTML = Object.entries(CARD_THEMES).map(([k, t]) =>
    `<button class="sw" data-t="${k}" title="${t.name}" aria-label="${t.name}" style="background:${t.a};color:${t.a}"></button>`).join("");
  $("#themes").addEventListener("click", e => { const s = e.target.closest(".sw"); if (s) { setTheme(s.dataset.t); draw(); } });
  initOptions();
  $("#mClose").addEventListener("click", closePost);
  $("#modal").addEventListener("mousedown", e => { if (e.target.id === "modal") closePost(); });
  $("#eHead").addEventListener("input", draw);
  $("#eSum").addEventListener("input", draw);
  $("#eCap").addEventListener("input", updateMeter);
  $("#aiBtn").addEventListener("click", async () => {
    const b = $("#aiBtn");
    b.disabled = true; b.textContent = "Yerel AI çalışıyor…";
    try { await openPost(E.cur, {ai: true, keepTheme: true}); toast("AI taslağı hazır. Paylaşmadan önce kontrol et."); }
    finally { b.disabled = false; b.textContent = "Yerel AI ile Türkçeleştir"; }
  });
  $("#regenBtn").addEventListener("click", () => openPost(E.cur, {regen: true, keepTheme: true}));
  $("#copyCap").addEventListener("click", copyCaption);
  $("#dlPng").addEventListener("click", downloadPng);
  $("#saveDraft").addEventListener("click", async () => {
    await api("/api/post-save", {id: E.cur.id, post: current()});
    toast("Taslak kaydedildi");
    emit("data:changed");
  });
  for (const id of ["#sendTg", "#sendDc"]) $(id).addEventListener("click", async e => {
    const b = e.currentTarget, target = b.dataset.t;
    b.disabled = true; const old = b.textContent; b.textContent = "Gönderiliyor…";
    try {
      const r = await api("/api/send", {id: E.cur.id, targets: [target], force: true,
        card_png: $("#cardCanvas").toDataURL("image/png")});
      const v = r.result[target];
      toast(v === "ok" ? `Kart ${target === "telegram" ? "Telegram'a" : "Discord'a"} gönderildi` : v, v !== "ok");
    } catch (err) { toast(err.message, true); }
    finally { b.disabled = false; b.textContent = old; }
  });
  $("#markPosted").addEventListener("click", async () => {
    await api("/api/post-save", {id: E.cur.id, post: current()});
    await api("/api/status-set", {ids: E.cur.ids, status: "posted"});
    toast("Paylaşıldı olarak işaretlendi");
    closePost();
    emit("data:changed");
  });
}
