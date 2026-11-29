// Güncelleme bandı: sunucunun önbelleğindeki son sürüm bilgisini gösterir (GitHub'a tarayıcı gitmez)
import {api} from "../core/api.js";
import {$} from "../core/dom.js";
import {prefs} from "../core/store.js";
import {toast} from "./toast.js";

const PREFIX = "https://github.com/basriakkaya/kagebot/releases/";
const RELEASES = PREFIX + "latest";

function agoDays(t) {
  if (!t) return "hiç denetlenmedi";
  const h = Math.round((Date.now() / 1000 - t) / 3600);
  return h < 1 ? "az önce denetlendi" : h < 24 ? `${h} saat önce denetlendi` : `${Math.round(h / 24)} gün önce denetlendi`;
}

function render(u) {
  const bar = $("#updateBar");
  const show = u.available && prefs.get("upd_hide", "") !== u.latest;
  bar.hidden = !show;
  if (show) {
    $("#updText").textContent = `KageBot v${u.latest} çıktı (sende v${u.current}). Terminalde çalıştır:`;
    $("#updCmd").textContent = u.command || "kage guncelle";
    $("#updLink").href = String(u.url || "").startsWith(PREFIX) ? u.url : RELEASES;
  }
  const st = $("#updState");
  if (st) st.textContent = !u.enabled ? "otomatik denetim kapalı"
    : u.available ? `yeni sürüm: v${u.latest}`
    : u.latest ? `güncel · ${agoDays(u.checked)}`
    : u.error ? "denetlenemedi (internet?)" : agoDays(u.checked);
}

async function refresh() {
  try { render(await api("/api/update")); } catch { /* opsiyonel */ }
}

export function initUpdate() {
  $("#updCopy").addEventListener("click", async () => {
    const t = $("#updCmd").textContent;
    try { await navigator.clipboard.writeText(t); toast("Kopyalandı: " + t); }
    catch { toast("Terminale yaz: " + t); }
  });
  $("#updHide").addEventListener("click", () => {
    prefs.set("upd_hide", $("#updText").textContent.match(/v([\d.]+) çıktı/)?.[1] || "");
    $("#updateBar").hidden = true;
  });
  $("#updCheck").addEventListener("click", async e => {
    e.target.disabled = true;
    try {
      const u = await api("/api/update-check", {});
      prefs.set("upd_hide", "");
      render(u);
      toast(u.available ? `Yeni sürüm var: v${u.latest}` : u.error ? "GitHub'a ulaşılamadı" : "KageBot güncel");
    } catch (err) { toast(err.message, true); }
    finally { e.target.disabled = false; }
  });
  refresh();
  setInterval(refresh, 30 * 60 * 1000);   // sunucu günde bir denetler; arayüz yarım saatte bir önbelleğe bakar
}
