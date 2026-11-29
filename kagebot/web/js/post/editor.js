// Post oluşturucu penceresi: taslak al, düzenle, PNG indir, açıklamayı kopyala, paylaşıldı işaretle
import {api} from "../core/api.js";
import {emit} from "../core/bus.js";
import {$, $$, esc} from "../core/dom.js";
import {S, prefs} from "../core/store.js";
import {toast} from "../ui/toast.js";
import {CARD_THEMES, THEME_BY_SEVERITY, cardFileName, drawCard, splitHeadline} from "./card.js";

// Kart seçenekleri tarayıcıda hatırlanır
const OPT = {
  clean: prefs.get("card_clean", "1") === "1",
  photo: prefs.get("card_photo", "1") === "1",
  blur: Number(prefs.get("card_blur", "0.2")),
};
const E = {cur: null, post: null, theme: "red", photo: null, photoFor: null, token: 0};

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

// Habere ait görseli sunucudan iste (sunucu RSS'ten ya da haber sayfasından bulur, önbellekler)
function loadPhoto(item) {
  const token = ++E.token;
  E.photo = null;
  if (!OPT.photo) { photoStatus(""); return; }
  if (item.image === "-") { photoStatus("Bu haber için görsel yok", "none"); return; }
  photoStatus("Görsel aranıyor…", "busy");
  const img = new Image();
  img.onload = () => {
    if (token !== E.token) return;          // bu arada başka habere geçildiyse yok say
    E.photo = img; E.photoFor = item.id;
    photoStatus("Haber görseli kullanılıyor", "ok");
    draw();
  };
  img.onerror = () => { if (token === E.token) photoStatus("Bu haber için görsel bulunamadı", "none"); };
  img.src = `/api/image?id=${encodeURIComponent(item.id)}`;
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
  $("#aiBadge").innerHTML = E.post.ai ? '<span class="tag draft">AI taslağı</span>' : "";
  $("#aiBtn").hidden = !S.settings.ollama_enabled;
  $("#mLinks").innerHTML = "Kaynaklar: " + item.links.map(l => `<a href="${esc(l.u)}" target="_blank" rel="noopener noreferrer">${esc(l.s)}</a>`).join("");
  $("#modal").classList.add("on");
  document.body.style.overflow = "hidden";
  if (switching || E.photoFor !== item.id) loadPhoto(item);
  draw();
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
    const a = Object.assign(document.createElement("a"), {href: URL.createObjectURL(b), download: cardFileName(E.cur)});
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }, "image/png");
  toast("PNG indiriliyor");
}

function initOptions() {
  $("#optClean").checked = OPT.clean;
  $("#optPhoto").checked = OPT.photo;
  $("#optBlur").value = Math.round(OPT.blur * 100);
  $("#optBlurRow").hidden = !OPT.photo;
  $("#optClean").addEventListener("change", e => {
    OPT.clean = e.target.checked; prefs.set("card_clean", OPT.clean ? "1" : "0");
    if (E.cur) openPost(E.cur, {regen: !E.cur.post, keepTheme: true});
  });
  $("#optPhoto").addEventListener("change", e => {
    OPT.photo = e.target.checked; prefs.set("card_photo", OPT.photo ? "1" : "0");
    $("#optBlurRow").hidden = !OPT.photo;
    if (OPT.photo && E.cur && E.photoFor !== E.cur.id) loadPhoto(E.cur);
    if (!OPT.photo) photoStatus("");
    draw();
  });
  $("#optBlur").addEventListener("input", e => {
    OPT.blur = e.target.value / 100; prefs.set("card_blur", String(OPT.blur));
    draw();
  });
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
  $("#fmt").addEventListener("change", () => {
    const h = +$("#fmt").value;
    $("#cardCanvas").height = h;
    $("#dlPng").textContent = `PNG indir · 1080×${h}`;
    draw();
  });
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
  $("#markPosted").addEventListener("click", async () => {
    await api("/api/post-save", {id: E.cur.id, post: current()});
    await api("/api/status-set", {ids: E.cur.ids, status: "posted"});
    toast("Paylaşıldı olarak işaretlendi");
    closePost();
    emit("data:changed");
  });
}
