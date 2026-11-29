// Kurulum sekmesi: işletim sistemine göre doğru talimatı öne çıkar, komut kopyalama
import {api} from "../core/api.js";
import {$, $$} from "../core/dom.js";
import {toast} from "../ui/toast.js";

function detectOS() {
  const p = (navigator.userAgentData?.platform || navigator.platform || navigator.userAgent || "").toLowerCase();
  if (p.includes("win")) return "win";
  if (p.includes("mac") || p.includes("iphone") || p.includes("ipad")) return "mac";
  return "linux";
}

function showOS(os) {
  $$("#osSwitch button").forEach(b => b.classList.toggle("on", b.dataset.os === os));
  $$("#helpView .os-pane").forEach(p => p.classList.toggle("on", p.dataset.os === os));
}

let loaded = false;
export async function loadHelp() {
  if (loaded) return;
  loaded = true;
  try {
    const info = await api("/api/info");
    $("#dataDir").textContent = info.data_dir;
    $("#appVersion").textContent = "v" + info.version;
    $("#appPlatform").textContent = info.platform;
    $("#aiPrompt").textContent = (await api("/api/ai-prompt")).text;
  } catch { /* bilgi yoksa sessiz geç */ }
}

async function copyText(text) {
  try { await navigator.clipboard.writeText(text); }
  catch {                                       // http üzerinde clipboard API kapalı olabilir
    const ta = Object.assign(document.createElement("textarea"), {value: text});
    document.body.appendChild(ta); ta.select(); document.execCommand("copy"); ta.remove();
  }
}

export function initHelp() {
  showOS(detectOS());
  $("#aiCopy").addEventListener("click", async () => {
    await copyText($("#aiPrompt").textContent);
    toast("Kurulum metni kopyalandı. Yapay zekâ asistanına yapıştır.");
  });
  $("#osSwitch").addEventListener("click", e => { const b = e.target.closest("button"); if (b) showOS(b.dataset.os); });
  $("#helpView").addEventListener("click", async e => {
    const b = e.target.closest("[data-copy]");
    if (!b) return;
    const text = b.parentElement.querySelector("code").textContent;
    try { await navigator.clipboard.writeText(text); }
    catch {                                     // http üzerinde clipboard API kapalı olabilir
      const ta = Object.assign(document.createElement("textarea"), {value: text});
      document.body.appendChild(ta); ta.select(); document.execCommand("copy"); ta.remove();
    }
    b.textContent = "Kopyalandı";
    setTimeout(() => (b.textContent = "Kopyala"), 1500);
    toast("Komut panoya kopyalandı");
  });
}
