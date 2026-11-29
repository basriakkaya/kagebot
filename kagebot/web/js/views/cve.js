// CVE takibi: izleme listesi (firma/ürün), tarama, filtreler, tablo, görüldü / bildir
import {api} from "../core/api.js";
import {$, esc} from "../core/dom.js";
import {agoLong} from "../core/format.js";
import {toast} from "../ui/toast.js";

const C = {items: [], config: null, kev: false, timer: null, loading: false};

const cvssColor = s => s == null ? "var(--dim)" : s >= 9 ? "var(--crit)" : s >= 7 ? "var(--high)" : s >= 4 ? "var(--med)" : "var(--low)";
const cvssTxt = s => s == null ? "YOK" : s >= 9 ? "KRİTİK" : s >= 7 ? "YÜKSEK" : s >= 4 ? "ORTA" : "DÜŞÜK";

export async function loadCve() {
  if (C.loading) return;
  C.loading = true;
  try {
    const q = new URLSearchParams({days: $("#cveRange").value, min_cvss: $("#cveMin").value, kev: C.kev ? "1" : "0",
      vendor: $("#cveVendor").value, q: $("#cveQ").value.trim()});
    const d = await api("/api/cve?" + q);
    C.items = d.items; C.config = d.config;
    renderWatch(); renderStats(d.stats); renderList();
    $("#cveCount").textContent = d.stats.unseen ? d.stats.unseen : "";
    clearTimeout(C.timer);
    if (d.config.scanning) C.timer = setTimeout(loadCve, 2500);       // tarama sürerken canlı izle
  } catch (e) { toast("CVE listesi alınamadı: " + e.message, true); }
  finally { C.loading = false; }
}

export async function loadCveCount() {
  try { const d = await api("/api/cve?days=120&min_cvss=0"); $("#cveCount").textContent = d.stats.unseen || ""; } catch { /* yok say */ }
}

function renderWatch() {
  const cfg = C.config;
  $("#watchChips").innerHTML = cfg.items.length
    ? cfg.items.map((w, i) => `<span class="wchip ${w.enabled ? "" : "off"}" data-i="${i}"><b>◆</b>${esc(w.term)}
        <button type="button" data-a="toggle" title="${w.enabled ? "Duraklat" : "Devam et"}">${w.enabled ? "Ⅱ" : "▶"}</button>
        <button type="button" data-a="del" title="Kaldır">×</button></span>`).join("")
    : `<span class="hint" style="margin:0">Henüz firma yok. Aşağıdan seç ya da yaz.</span>`;
  const have = new Set(cfg.items.map(w => w.term.toLowerCase()));
  $("#watchPopular").innerHTML = cfg.popular.filter(p => !have.has(p.toLowerCase()))
    .map(p => `<button type="button" class="pop" data-p="${esc(p)}">+ ${esc(p)}</button>`).join("");
  const sel = $("#cveVendor"), cur = sel.value;
  sel.innerHTML = `<option value="">Tüm firmalar</option>` + cfg.items.map(w => `<option ${w.term === cur ? "selected" : ""}>${esc(w.term)}</option>`).join("");
  if (document.activeElement !== $("#cveDays")) $("#cveDays").value = String(cfg.days);
  $("#cveKey").placeholder = cfg.nvd_key_set ? "Kayıtlı (değiştirmek için yaz)" : "Boş bırakabilirsin";
  const st = $("#cveScanState");
  st.className = "cve-scanst" + (cfg.scanning ? " busy" : cfg.error ? " err" : "");
  st.textContent = cfg.scanning ? `Taranıyor · ${cfg.progress || "başlıyor"}` :
    cfg.error ? `Son hata: ${cfg.error}` :
    cfg.last_scan ? `Son tarama ${agoLong(cfg.last_scan)} · sonraki en geç 2 saat içinde` : "Henüz tarama yapılmadı";
  $("#cveScan").disabled = cfg.scanning;
}

function renderStats(s) {
  $("#cveStats").innerHTML = `<div><span>Toplam</span><b>${s.n}</b></div><div><span>Yeni</span><b>${s.unseen}</b></div>
    <div class="k"><span>CVSS 9+</span><b>${s.crit}</b></div><div class="k"><span>Aktif istismar</span><b>${s.kev}</b></div>`;
}

function renderList() {
  $("#cveResCount").textContent = C.items.length ? C.items.length + " CVE" : "";
  if (!C.config.items.length) {
    $("#cveList").innerHTML = `<div class="empty">İzlediğin firmaları yukarıdan ekle. Örnek: <b>Fortinet</b>, <b>Microsoft</b>, <b>Cisco IOS XE</b>.<br>
      Ekledikten sonra tarama kendiliğinden başlar.</div>`;
    return;
  }
  if (!C.items.length) {
    $("#cveList").innerHTML = `<div class="empty">${C.config.scanning ? "Taranıyor… sonuçlar birazdan gelecek." : "Bu filtreye uyan CVE yok. CVSS sınırını ya da zaman aralığını değiştirmeyi dene."}</div>`;
    return;
  }
  $("#cveList").innerHTML = `<div class="table-wrap"><table class="cve-tbl"><thead><tr><th>CVE</th><th>CVSS</th><th>Firma / ürün</th><th>Açıklama</th><th>Tarih · EPSS</th><th></th></tr></thead><tbody>` +
    C.items.map(c => `<tr class="${c.seen ? "" : "unseen"}" data-id="${esc(c.id)}">
      <td class="cve-id"><a href="https://nvd.nist.gov/vuln/detail/${esc(c.id)}" target="_blank" rel="noopener noreferrer">${esc(c.id)}</a><br>
        ${c.kev ? `<span class="kev" title="CISA KEV: ${esc(c.kev_date)}">AKTİF İSTİSMAR</span>` : ""}${c.ransomware ? `<span class="rw" title="Fidye yazılımı kampanyalarında kullanılıyor">FİDYE</span>` : ""}</td>
      <td><span class="cvss" style="--c:${cvssColor(c.cvss)}">${c.cvss ?? "–"}<small>${cvssTxt(c.cvss)}</small></span></td>
      <td class="cve-v"><b>${esc(c.vendor || c.watch)}</b><div>${esc((c.products || "").slice(0, 140))}</div></td>
      <td class="cve-d">${esc((c.summary || "").slice(0, 420))}${(c.summary || "").length > 420 ? "…" : ""}${c.cwe ? `<span class="cwe">${esc(c.cwe)}</span>` : ""}</td>
      <td class="cve-m">${c.published ? agoLong(c.published) : "-"}${c.epss != null ? `<span class="ep" title="Önümüzdeki 30 günde istismar olasılığı (FIRST EPSS)">EPSS %${(c.epss * 100).toFixed(c.epss < .01 ? 2 : 1)}</span>` : ""}</td>
      <td class="cve-a"><div class="acts"><button class="btn sm" data-a="send" title="Telegram/Discord'a gönder">Bildir</button>
        ${c.seen ? "" : `<button class="btn ghost sm" data-a="seen">Görüldü</button>`}</div></td></tr>`).join("") + `</tbody></table></div>`;
}

async function saveWatch(items) {
  C.config = {...C.config, ...(await api("/api/cve-config", {items}))};
  renderWatch();
  setTimeout(loadCve, 1500);
}

export function initCve() {
  $("#watchForm").addEventListener("submit", async e => {
    e.preventDefault();
    const t = $("#watchInput").value.trim();
    if (t.length < 2) return;
    $("#watchInput").value = "";
    await saveWatch([...C.config.items, {term: t, enabled: true}]);
    toast(`${t} izleniyor · ilk tarama başlıyor`);
  });
  $("#watchPopular").addEventListener("click", async e => {
    const b = e.target.closest("[data-p]");
    if (b) { await saveWatch([...C.config.items, {term: b.dataset.p, enabled: true}]); toast(`${b.dataset.p} izleniyor`); }
  });
  $("#watchChips").addEventListener("click", async e => {
    const b = e.target.closest("button[data-a]");
    if (!b) return;
    const i = +b.closest(".wchip").dataset.i, items = C.config.items.map(w => ({...w}));
    if (b.dataset.a === "del") items.splice(i, 1); else items[i].enabled = !items[i].enabled;
    await saveWatch(items);
  });
  $("#cveSaveCfg").addEventListener("click", async () => {
    const body = {days: +$("#cveDays").value};
    if ($("#cveKey").value.trim()) body.nvd_key = $("#cveKey").value.trim();
    await api("/api/cve-config", body); $("#cveKey").value = "";
    toast("CVE ayarları kaydedildi"); loadCve();
  });
  $("#cveScan").addEventListener("click", async () => {
    const r = await api("/api/cve-scan", {});
    toast(r.msg, !r.ok); setTimeout(loadCve, 800);
  });
  $("#cveSeenAll").addEventListener("click", async () => { await api("/api/cve-seen", {}); loadCve(); });
  $("#cveKev").addEventListener("click", () => { C.kev = !C.kev; $("#cveKev").classList.toggle("on", C.kev); loadCve(); });
  for (const id of ["#cveVendor", "#cveMin", "#cveRange"]) $(id).addEventListener("change", loadCve);
  let t; $("#cveQ").addEventListener("input", () => { clearTimeout(t); t = setTimeout(loadCve, 300); });
  $("#cveList").addEventListener("click", async e => {
    const b = e.target.closest("button[data-a]");
    if (!b) return;
    const id = b.closest("tr").dataset.id;
    if (b.dataset.a === "seen") { await api("/api/cve-seen", {ids: [id]}); loadCve(); }
    if (b.dataset.a === "send") {
      b.disabled = true;
      try { const r = await api("/api/cve-send", {ids: [id]}); toast(r.ok ? `${id} gönderildi` : "Gönderilemedi: " + Object.values(r.result).join(", "), !r.ok); }
      catch (err) { toast(err.message, true); }
      finally { b.disabled = false; }
    }
  });
}
