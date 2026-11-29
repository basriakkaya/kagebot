// Haber listesi şablonu: saf HTML üretici (yan etkisiz)
import {esc, safeUrl} from "../core/dom.js";
import {LABEL, SEV_TXT, SEV_VAR, ago} from "../core/format.js";
import {S} from "../core/store.js";

const canSend = () => { const t = S.integrations; return !!t && ((t.telegram.enabled && t.telegram.chat_id) || (t.discord.enabled && t.discord.webhook)); };
const sendBtn = () => canSend() ? `<button class="btn sm" data-a="send" title="Telegram/Discord'a gönder">Bildir</button>` : "";

const sevHTML = it => `<span class="sev s-${it.severity}">${SEV_TXT[it.severity]}</span>`;
const srcTxt = it => esc(it.sources[0]) + (it.sources.length > 1 ? ` <span class="multi">+${it.sources.length - 1}</span>` : "");
const titleLink = it => `<a href="${safeUrl(it.link)}" target="_blank" rel="noopener noreferrer">${esc(it.title)}</a>`;

function tagsHTML(it, max = 4) {
  return [
    it.tr ? `<span class="tag tr">Türkiye</span>` : "",
    ...it.labels.filter(l => LABEL[l]).slice(0, max).map(l => `<span class="tag">${LABEL[l]}</span>`),
    ...it.brands.slice(0, 2).map(b => `<span class="tag brand" lang="en">${esc(b)}</span>`),
    ...it.cves.slice(0, 2).map(c => `<span class="tag cve" lang="en">${esc(c)}</span>`),
    it.post ? `<span class="tag draft">Taslak hazır</span>` : "",
  ].join("");
}

function actsHTML(it, tab) {
  if (tab === "queue") return `<button class="btn primary sm" data-a="post">Post oluştur</button>${sendBtn()}
    <button class="btn sm" data-a="posted">Paylaşıldı</button><button class="btn ghost sm" data-a="new">Çıkar</button>`;
  if (tab === "posted") return `<button class="btn sm" data-a="post">Postu aç</button><button class="btn ghost sm" data-a="queued">Kuyruğa al</button>`;
  return `<button class="btn primary sm" data-a="post">Post oluştur</button>
    ${it.status === "queued" ? `<button class="btn sm" data-a="new">Kuyruktan çıkar</button>` : `<button class="btn sm" data-a="queued">Kuyruğa ekle</button>`}${sendBtn()}
    <button class="btn ghost sm" data-a="hidden" title="Listeden gizle">Gizle</button>`;
}

// kuyrukta birincil ölçü Instagram potansiyeli, diğer sekmelerde önem puanı
const metrics = (it, tab) => tab === "queue"
  ? {main: it.ig, mainLbl: "IG", alt: it.score, altLbl: "Önem"}
  : {main: it.score, mainLbl: "Önem", alt: it.ig, altLbl: "IG potansiyeli"};

const AREA = {world: "Dünya", tr: "Türkiye", queue: "Post kuyruğu", posted: "Paylaşılan"};

/* ═════ KARANLIK: büyük manşet + efektli kartlar ═════ */
function karanlik(items, tab) {
  const [h, ...rest] = items;
  const m = metrics(h, tab);
  const hero = `<article class="k-hero item rv ${h.status}" data-id="${esc(h.id)}" style="--c:var(--${SEV_VAR[h.severity]})">
    <div class="main"><div class="bignum">01</div>
      <div class="k-label"><b>${SEV_TXT[h.severity]}</b><span>${AREA[tab]}</span><span>${ago(h.published)} önce</span><span>${h.sources.length} kaynak</span></div>
      <h2>${titleLink(h)}</h2>
      ${h.summary ? `<p>${esc(h.summary)}</p>` : ""}
      <div class="tags" style="margin-bottom:22px">${tagsHTML(h, 5)}</div>
      <div class="acts">${actsHTML(h, tab)}</div></div>
    <aside>
      <div class="k-stat"><div class="l">${tab === "queue" ? "Instagram potansiyeli" : "Önem puanı"}</div><div class="v">${m.main}</div></div>
      <div class="k-stat"><div class="l">${m.altLbl} · ${m.alt}/100</div><div class="k-bar"><i style="width:${m.alt}%"></i></div></div>
      <div class="k-stat"><div class="l">Kaynaklar</div><div class="k-srcs">${h.sources.slice(0, 7).map(esc).join(" · ")}${h.sources.length > 7 ? " …" : ""}</div></div>
    </aside></article>`;
  const cards = rest.map((it, i) => `<article class="k-card item rv ${it.status}" data-id="${esc(it.id)}" style="--c:var(--${SEV_VAR[it.severity]});transition-delay:${Math.min(i, 12) * 35}ms">
    <div class="rn">${String(i + 2).padStart(2, "0")}</div>
    <div class="top-l"><span class="scr">${metrics(it, tab).main}</span>${sevHTML(it)}<span>${ago(it.published)}</span></div>
    <h3>${titleLink(it)}</h3>
    ${it.summary ? `<p>${esc(it.summary)}</p>` : ""}
    <div class="tags">${tagsHTML(it, 3)}</div>
    <div class="ft"><span>${srcTxt(it)}</span><div class="acts">${actsHTML(it, tab)}</div></div></article>`).join("");
  return hero + (rest.length ? `<div class="k-head"><b>//</b> ${rest.length} haber daha</div><div class="k-grid">${cards}</div>` : "");
}

export const listHTML = karanlik;
