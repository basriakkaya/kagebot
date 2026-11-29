// Haber listesi görünümü: veri yükleme, filtreleme, çizim ve satır eylemleri
import {api} from "../core/api.js";
import {emit} from "../core/bus.js";
import {$} from "../core/dom.js";
import {S} from "../core/store.js";
import {reveal, scramble} from "../fx/effects.js";
import {openPost} from "../post/editor.js";
import {toast} from "../ui/toast.js";
import {listHTML} from "./renderers.js";

const STATUS_MSG = {queued: "Kuyruğa eklendi", new: "Kuyruktan çıkarıldı", hidden: "Haber gizlendi", posted: "Paylaşıldı olarak işaretlendi"};
let lastHero = "";

export async function loadNews() {
  const t = S.tab;
  try {
    const data = t === "world" || t === "tr"
      ? await api(`/api/news?region=${t}&sort=${$("#sort").value}&days=${$("#days").value}`)
      : await api(`/api/queue?status=${t === "queue" ? "queued" : "posted"}`);
    if (S.tab !== t) return;              // bu sırada sekme değiştiyse eski yanıtı çizme
    S.items = data.items;
    renderNews();
  } catch (e) {
    toast("Liste alınamadı: " + e.message, true);
  }
}

function filtered() {
  const q = $("#q").value.trim().toLocaleLowerCase("tr-TR");
  return S.items.filter(it => S.sev.has(it.severity) && (!q ||
    [it.title, it.summary, ...it.labels, ...it.cves, ...it.sources, ...it.brands].join(" ").toLocaleLowerCase("tr-TR").includes(q)));
}

function emptyText() {
  if (!S.lastRefresh) return "İlk senkron sürüyor, kaynaklar taranıyor…";
  if (S.tab === "queue") return "Kuyruk boş. Haber listesinden “Kuyruğa ekle” ile haber seçebilirsin.";
  if (S.tab === "posted") return "Henüz paylaşılan haber yok.";
  return "Bu filtreye uyan haber yok.";
}

export function renderNews() {
  const list = $("#list"), items = filtered();
  $("#resCount").textContent = items.length ? items.length + " haber" : "";
  if (!items.length) { list.innerHTML = `<div class="empty">${emptyText()}</div>`; return; }
  list.innerHTML = listHTML(items, S.tab);
  reveal(list);
  const h = list.querySelector(".k-hero h2 a");
  if (h && h.textContent !== lastHero) { lastHero = h.textContent; scramble(h, h.textContent, 18); }
}

export function initNews() {
  $("#list").addEventListener("click", async e => {
    const b = e.target.closest("[data-a]");
    if (!b) return;
    const it = S.items.find(x => x.id === b.closest(".item").dataset.id);
    if (!it) return;
    const action = b.dataset.a;
    if (action === "post") return openPost(it);
    if (action === "send") {
      b.disabled = true;
      try {
        const r = await api("/api/send", {id: it.id});
        const msg = Object.entries(r.result).map(([k, v]) => `${k}: ${v === "ok" ? "gönderildi" : v}`).join(" · ");
        toast(msg, !r.ok);
      } catch (err) { toast(err.message, true); }
      finally { b.disabled = false; }
      return;
    }
    try {
      await api("/api/status-set", {ids: it.ids, status: action});
      toast(STATUS_MSG[action]);
      emit("data:changed");
    } catch (err) { toast(err.message, true); }
  });
  $("#sort").addEventListener("change", loadNews);
  $("#days").addEventListener("change", loadNews);
  $("#q").addEventListener("input", renderNews);
  $("#sevChips").addEventListener("click", e => {
    const c = e.target.closest(".chip");
    if (!c) return;
    c.classList.toggle("on");
    c.classList.contains("on") ? S.sev.add(c.dataset.s) : S.sev.delete(c.dataset.s);
    renderNews();
  });
  // "x dk önce" yazıları güncel kalsın
  setInterval(() => { if (!$("#newsView").hidden && !$("#modal").classList.contains("on")) renderNews(); }, 60000);
}
