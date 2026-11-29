// Haber listesi şablonları: her görünüm teması için saf HTML üreticileri (yan etkisiz)
import {esc} from "../core/dom.js";
import {LABEL, SEV_TXT, SEV_VAR, ago} from "../core/format.js";

const sevHTML = it => `<span class="sev s-${it.severity}">${SEV_TXT[it.severity]}</span>`;
const srcTxt = it => esc(it.sources[0]) + (it.sources.length > 1 ? ` <span class="multi">+${it.sources.length - 1}</span>` : "");
const titleLink = it => `<a href="${esc(it.link)}" target="_blank" rel="noopener noreferrer">${esc(it.title)}</a>`;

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
  if (tab === "queue") return `<button class="btn primary sm" data-a="post">Post oluştur</button>
    <button class="btn sm" data-a="posted">Paylaşıldı</button><button class="btn ghost sm" data-a="new">Çıkar</button>`;
  if (tab === "posted") return `<button class="btn sm" data-a="post">Postu aç</button><button class="btn ghost sm" data-a="queued">Kuyruğa al</button>`;
  return `<button class="btn primary sm" data-a="post">Post oluştur</button>
    ${it.status === "queued" ? `<button class="btn sm" data-a="new">Kuyruktan çıkar</button>` : `<button class="btn sm" data-a="queued">Kuyruğa ekle</button>`}
    <button class="btn ghost sm" data-a="hidden" title="Listeden gizle">Gizle</button>`;
}

// kuyrukta birincil ölçü Instagram potansiyeli, diğer sekmelerde önem puanı
const metrics = (it, tab) => tab === "queue"
  ? {main: it.ig, mainLbl: "IG", alt: it.score, altLbl: "Önem"}
  : {main: it.score, mainLbl: "Önem", alt: it.ig, altLbl: "IG potansiyeli"};

const AREA = {world: "Dünya", tr: "Türkiye", queue: "Post kuyruğu", posted: "Paylaşılan"};

/* ═════ KONSOL: veri tablosu (tablette/telefonda kart satırına dönüşür) ═════ */
function konsol(items, tab) {
  const m0 = metrics(items[0], tab);
  return `<table class="grid"><thead><tr><th>#</th><th>${m0.mainLbl}</th><th>Seviye</th><th>Haber</th><th>Kaynak</th><th>Zaman</th><th>${m0.altLbl}</th><th></th></tr></thead><tbody>` +
    items.map((it, i) => {
      const m = metrics(it, tab);
      return `<tr class="item ${it.status} s-${it.severity}" data-id="${esc(it.id)}">
      <td class="n">${String(i + 1).padStart(2, "0")}</td>
      <td class="c-score"><span class="score">${m.main}</span></td>
      <td class="c-sev" style="white-space:nowrap">${sevHTML(it)}</td>
      <td class="ttl">${titleLink(it)}${it.summary ? `<div class="sm">${esc(it.summary)}</div>` : `<div style="height:6px"></div>`}<div class="tags">${tagsHTML(it)}</div></td>
      <td class="src"><b>${esc(it.sources[0])}</b>${it.sources.length > 1 ? `+${it.sources.length - 1} kaynak` : "tek kaynak"}</td>
      <td class="time">${ago(it.published)}</td>
      <td class="ig"><span class="meter"><i style="width:${m.alt}%"></i></span>${m.alt}</td>
      <td class="c-acts"><div class="acts">${actsHTML(it, tab)}</div></td></tr>`;
    }).join("") + `</tbody></table>`;
}

/* ═════ BÜLTEN: manşet + kartlar ═════ */
function bulten(items, tab) {
  const [h, ...rest] = items;
  const card = it => `<article class="card item ${it.status} s-${it.severity}" data-id="${esc(it.id)}">
    <div class="kicker">${sevHTML(it)}<span>${ago(it.published)} önce</span><span>Önem ${it.score}</span></div>
    <h3>${titleLink(it)}</h3>
    ${it.summary ? `<p>${esc(it.summary)}</p>` : ""}
    <div class="tags">${tagsHTML(it, 3)}</div>
    <div class="foot"><span>${srcTxt(it)}</span><div class="acts">${actsHTML(it, tab)}</div></div></article>`;
  const hero = `<article class="hero item ${h.status} s-${h.severity}" data-id="${esc(h.id)}">
    <div>
      <div class="kicker">${sevHTML(h)}<span>${AREA[tab]}</span><span>${ago(h.published)} önce</span></div>
      <h2>${titleLink(h)}</h2>
      ${h.summary ? `<p>${esc(h.summary)}</p>` : ""}
      <div class="tags" style="margin-bottom:16px">${tagsHTML(h, 5)}</div>
      <div class="acts">${actsHTML(h, tab)}</div>
    </div>
    <aside style="--c:var(--${SEV_VAR[h.severity]})">
      <div><div class="lbl">Önem puanı</div><div class="big">${h.score}</div></div>
      <div><div class="lbl">Instagram potansiyeli</div><span class="meter" style="width:120px"><i style="width:${h.ig}%"></i></span>${h.ig}/100</div>
      <div><div class="lbl">${h.sources.length} kaynak</div><div class="srcs">${h.sources.slice(0, 6).map(esc).join(", ")}${h.sources.length > 6 ? "…" : ""}</div></div>
    </aside></article>`;
  return hero + (rest.length ? `<div class="section-h">Diğer haberler</div><div class="cards">${rest.map(card).join("")}</div>` : "");
}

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

/* ═════ KOMUTA: sade terminal listesi ═════ */
function komuta(items, tab) {
  return `<div class="rows">` + items.map((it, i) => `<div class="row-i item ${it.status} s-${it.severity}" data-id="${esc(it.id)}">
    <div class="rk">${String(i + 1).padStart(2, "0")}</div>
    <div class="sc">${metrics(it, tab).main}<small>${tab === "queue" ? "IG" : "ÖNEM"}</small></div>
    <div>
      <h3>${titleLink(it)}</h3>
      ${it.summary ? `<p>${esc(it.summary)}</p>` : ""}
      <div class="meta">${sevHTML(it)}<span>${ago(it.published)} önce</span><span>${srcTxt(it)}</span>
        <span><span class="meter"><i style="width:${it.ig}%"></i></span>IG ${it.ig}</span></div>
      <div class="tags">${tagsHTML(it)}</div>
    </div>
    <div class="acts">${actsHTML(it, tab)}</div></div>`).join("") + `</div>`;
}

export const RENDERERS = {konsol, bulten, karanlik, komuta};
