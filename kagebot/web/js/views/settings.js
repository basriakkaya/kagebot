// Ayarlar görünümü: genel ayarlar, Ollama, logo seçimi
import {api} from "../core/api.js";
import {$, $$} from "../core/dom.js";
import {S, prefs} from "../core/store.js";
import {KageParticles} from "../fx/particles.js";
import {toast} from "../ui/toast.js";

export async function loadSettings() {
  const s = S.settings = await api("/api/settings");
  $("#sBrand").value = s.brand;
  $("#sRefresh").value = s.refresh_minutes;
  $("#sKeep").value = s.keep_days;
  $("#sOllama").checked = s.ollama_enabled;
  $("#sOUrl").value = s.ollama_url;
  $("#sOModel").value = s.ollama_model;
  $("#sUpdate").checked = s.update_check !== false;
}

async function save() {
  S.settings = await api("/api/settings", {
    brand: $("#sBrand").value, refresh_minutes: +$("#sRefresh").value, keep_days: +$("#sKeep").value,
    ollama_enabled: $("#sOllama").checked, ollama_url: $("#sOUrl").value, ollama_model: $("#sOModel").value,
    update_check: $("#sUpdate").checked,
  });
  toast("Ayarlar kaydedildi");
}

export function setLogo(n) {
  n = n === "2" ? "2" : "1";
  prefs.set("logo", n);
  const src = `/assets/logos/full${n}.png`;
  KageParticles.setSource(src);
  $("#pfallback").src = src;
  $$("#logoPick .lp").forEach(l => l.classList.toggle("on", l.dataset.logo === n));
}
export const currentLogoSrc = () => `/assets/logos/full${prefs.get("logo", "1") === "2" ? "2" : "1"}.png`;

export function initSettings() {
  $("#setSave").addEventListener("click", () => save().catch(e => toast(e.message, true)));
  $("#ollamaTest").addEventListener("click", async () => {
    await save();
    const r = await api("/api/ollama-test", {});
    if (r.ok) toast("Ollama bağlı. Modeller: " + (r.models.join(", ") || "yok (ollama pull ile indir)"));
    else toast("Ollama'ya ulaşılamadı: " + r.error, true);
  });
  $("#logoPick").addEventListener("click", e => {
    const l = e.target.closest(".lp");
    if (l) { setLogo(l.dataset.logo); toast("Logo değiştirildi"); }
  });
  $$("#logoPick .lp").forEach(l => l.classList.toggle("on", l.dataset.logo === prefs.get("logo", "1")));
}
