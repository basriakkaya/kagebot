// Entegrasyonlar: Telegram botu, Discord webhook, otomatik haber ve CVE bildirimi kuralları
import {api} from "../core/api.js";
import {$, esc} from "../core/dom.js";
import {agoLong} from "../core/format.js";
import {S} from "../core/store.js";
import {toast} from "../ui/toast.js";

let cfg = null;

export async function loadIntegrations() {
  try {
    cfg = await api("/api/integrations");
    S.integrations = cfg;
    fill();
  } catch (e) { toast("Entegrasyon ayarları alınamadı: " + e.message, true); }
}

function fill() {
  const t = cfg.telegram, d = cfg.discord, a = cfg.auto, c = cfg.cve;
  $("#tgOn").checked = t.enabled; $("#tgCmd").checked = t.commands; $("#tgImg").checked = t.send_image;
  $("#tgToken").value = ""; $("#tgToken").placeholder = t.token ? `Kayıtlı ${t.token}` : "123456789:AA…";
  $("#tgChat").value = t.chat_id;
  $("#dcOn").checked = d.enabled; $("#dcImg").checked = d.send_image; $("#dcName").value = d.username;
  $("#dcHook").value = ""; $("#dcHook").placeholder = d.webhook ? `Kayıtlı ${d.webhook}` : "https://discord.com/api/webhooks/…";
  $("#auOn").checked = a.enabled; $("#auSev").value = a.min_severity;
  $("#auWorld").checked = a.regions.includes("world"); $("#auTr").checked = a.regions.includes("tr");
  $("#auKw").value = a.keywords.join(", "); $("#auMax").value = a.max_per_sync;
  $("#cvOn").checked = c.enabled; $("#cvMin").value = c.min_cvss; $("#cvKev").checked = c.kev_always;
  renderChats(cfg.chats || []);
  const v = cfg.vault || {};
  $("#vaultNote").className = "vault-note " + (v.encrypted ? "ok" : "warn");
  $("#vaultNote").textContent = v.encrypted
    ? `🔒 Token ve webhook adresleri bu bilgisayarda şifreli saklanıyor: ${v.label}. Arayüzde maskeli görünür, başka yere gönderilmez.`
    : `⚠ Bu sistemde şifreli kasa bulunamadı; token ve webhook yalnızca senin okuyabileceğin bir dosyada (0600) duruyor. Linux'ta GNOME Keyring / KWallet kurulursa otomatik şifrelenir.`;
  $("#deliveries").innerHTML = (cfg.deliveries || []).length
    ? cfg.deliveries.map(x => `<div><span class="t">${esc(x.target)}</span><span class="${x.ok ? "" : "err"}" title="${esc(x.info || "")}">${x.ok ? "" : "✕ "}${esc(x.title)}</span><span class="ago">${agoLong(x.at)}</span></div>`).join("")
    : `<div><span></span><span class="hint" style="margin:0">Henüz gönderim yok.</span></div>`;
  sendButtons();
}

function renderChats(chats) {
  $("#tgChatList").innerHTML = chats.map(c => `<button type="button" data-id="${esc(c.id)}" title="${esc(c.type)}">${esc(c.title || c.type)} · ${esc(c.id)}</button>`).join("");
}

/** Post düzenleyicideki gönder düğmeleri yalnızca açık hedefler için görünür */
export function sendButtons() {
  const t = S.integrations;
  const tg = !!(t && t.telegram.enabled && t.telegram.token && t.telegram.chat_id);
  const dc = !!(t && t.discord.enabled && t.discord.webhook);
  $("#sendTg").hidden = !tg; $("#sendDc").hidden = !dc; $("#sendRow").hidden = !tg && !dc;
}

async function save(patch, msg) {
  try {
    cfg = {...cfg, ...(await api("/api/integrations", patch))};
    S.integrations = cfg; fill(); toast(msg);
    return true;
  } catch (e) { toast(e.message, true); return false; }
}

async function test(target) {
  const r = await api("/api/integrations-test", {target});
  toast(r.msg, !r.ok);
  loadIntegrations();
}

export function initIntegrations() {
  const tgPatch = () => {
    const p = {enabled: $("#tgOn").checked, chat_id: $("#tgChat").value.trim(), commands: $("#tgCmd").checked, send_image: $("#tgImg").checked};
    if ($("#tgToken").value.trim()) p.token = $("#tgToken").value.trim();
    return {telegram: p};
  };
  const dcPatch = () => {
    const p = {enabled: $("#dcOn").checked, username: $("#dcName").value.trim() || "KageBot", send_image: $("#dcImg").checked};
    if ($("#dcHook").value.trim()) p.webhook = $("#dcHook").value.trim();
    return {discord: p};
  };
  $("#tgSave").addEventListener("click", () => save(tgPatch(), "Telegram ayarları kaydedildi"));
  $("#dcSave").addEventListener("click", () => save(dcPatch(), "Discord ayarları kaydedildi"));
  $("#tgTest").addEventListener("click", async () => { if (await save(tgPatch(), "Kaydedildi, test gönderiliyor…")) test("telegram"); });
  $("#dcTest").addEventListener("click", async () => { if (await save(dcPatch(), "Kaydedildi, test gönderiliyor…")) test("discord"); });
  $("#tgChats").addEventListener("click", async () => {
    const d = await api("/api/integrations");
    renderChats(d.chats || []);
    toast(d.chats?.length ? "Sohbete tıklayınca kimliği yazılır" : "Henüz kimse bota yazmadı: botuna /start yaz, birkaç saniye sonra tekrar bas.", !d.chats?.length);
  });
  $("#tgChatList").addEventListener("click", e => {
    const b = e.target.closest("button[data-id]");
    if (!b) return;
    const cur = $("#tgChat").value.split(",").map(x => x.trim()).filter(Boolean);
    if (!cur.includes(b.dataset.id)) cur.push(b.dataset.id);
    $("#tgChat").value = cur.join(", ");
  });
  $("#auSave").addEventListener("click", () => save({
    auto: {enabled: $("#auOn").checked, min_severity: $("#auSev").value,
      regions: [$("#auWorld").checked && "world", $("#auTr").checked && "tr"].filter(Boolean),
      keywords: $("#auKw").value, max_per_sync: +$("#auMax").value || 5},
    cve: {enabled: $("#cvOn").checked, min_cvss: +$("#cvMin").value || 0, kev_always: $("#cvKev").checked},
  }, "Bildirim kuralları kaydedildi"));
  api("/api/integrations").then(d => { cfg = d; S.integrations = d; sendButtons(); }).catch(() => {});
}
