// Kaynaklar görünümü: RSS listesini düzenle, kaydet, varsayılanlara dön
import {api} from "../core/api.js";
import {$, esc} from "../core/dom.js";
import {S} from "../core/store.js";
import {toast} from "../ui/toast.js";

let sources = [];

export async function loadSources() {
  const d = await api("/api/sources");
  sources = d.sources;
  S.srcStatus = d.status;
  render();
}

function statusCell(s) {
  const st = S.srcStatus[s.name];
  if (!st) return `<span style="color:var(--dim)">Bekliyor</span>`;
  if (st.ok) return `<span class="st-ok">● ${st.count} haber</span>`;
  return `<span class="st-err" title="${esc(st.error)}">● ${esc(st.error)}</span>`;
}

function render() {
  $("#srcBody").innerHTML = sources.map((s, i) => `<tr data-i="${i}">
      <td style="color:var(--dim)">${i + 1}</td>
      <td><input type="checkbox" data-k="enabled" ${s.enabled !== false ? "checked" : ""} aria-label="Açık"></td>
      <td><input type="text" data-k="name" value="${esc(s.name)}" aria-label="Ad"></td>
      <td><select data-k="region" aria-label="Bölge"><option value="world" ${s.region !== "tr" ? "selected" : ""}>Dünya</option><option value="tr" ${s.region === "tr" ? "selected" : ""}>Türkiye</option></select></td>
      <td><input type="text" data-k="url" value="${esc(s.url)}" aria-label="RSS adresi"></td>
      <td style="width:80px"><input type="number" step="0.05" data-k="weight" value="${s.weight ?? 1}" aria-label="Ağırlık"></td>
      <td style="width:80px"><input type="number" step="0.05" data-k="ig" value="${s.ig ?? 1}" aria-label="IG çarpanı"></td>
      <td><input type="checkbox" data-k="filter" ${s.filter ? "checked" : ""} aria-label="Filtre"></td>
      <td style="white-space:nowrap">${statusCell(s)}</td>
      <td><button class="btn ghost sm" data-del>Kaldır</button></td></tr>`).join("");
}

export function initSources() {
  $("#srcBody").addEventListener("input", e => {
    const k = e.target.dataset.k;
    if (!k) return;
    const s = sources[+e.target.closest("tr").dataset.i];
    s[k] = e.target.type === "checkbox" ? e.target.checked : e.target.type === "number" ? parseFloat(e.target.value) : e.target.value;
  });
  $("#srcBody").addEventListener("click", e => {
    if (!e.target.matches("[data-del]")) return;
    sources.splice(+e.target.closest("tr").dataset.i, 1);
    render();
  });
  $("#srcAdd").addEventListener("click", () => {
    sources.push({name: "Yeni kaynak", url: "https://", region: "tr", weight: 1, ig: 1, filter: false, enabled: true});
    render();
  });
  $("#srcSave").addEventListener("click", async () => {
    try {
      sources = (await api("/api/sources", {sources})).sources;
      render();
      toast("Kaynaklar kaydedildi. Yeni kaynaklar bir sonraki senkronda çekilir.");
    } catch (e) { toast(e.message, true); }
  });
  $("#srcReset").addEventListener("click", async () => {
    if (!confirm("Kaynak listesi varsayılana dönsün mü? Eklediğin kaynaklar silinir.")) return;
    sources = (await api("/api/sources-reset", {})).sources;
    render();
    toast("Varsayılan kaynaklar geri yüklendi");
  });
}
