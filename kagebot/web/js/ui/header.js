// Üst bilgi: sunucu durumu döngüsü, canlı işlem paneli, tehdit seviyesi, kayan bant, sayaçlar
import {api} from "../core/api.js";
import {emit} from "../core/bus.js";
import {$, $$, esc} from "../core/dom.js";
import {SEV_TXT, THREAT, agoLong, threatLevel} from "../core/format.js";
import {S} from "../core/store.js";
import {countTo} from "../fx/effects.js";
import {KageParticles} from "../fx/particles.js";
import {toast} from "./toast.js";

const PHASE = {idle: "Beklemede", fetch: "Kaynaklar taranıyor", store: "Veritabanına yazılıyor", score: "Puanlama ve kümeleme"};
const EVTAG = {ok: "OK", err: "HATA", store: "KAYIT", score: "ANALİZ", crit: "KRİTİK", start: "SENKRON", info: "BİLGİ"};
const MAX_LOG = 7;
let lastEvent = 0;

function renderPipeline(st) {
  const busy = st.refreshing, pr = st.progress || {done: 0, total: 0};
  $("#pipe").classList.toggle("busy", busy);
  $("#pPhase").textContent = PHASE[st.phase] || PHASE.idle;
  $("#pCount").textContent = busy && st.phase === "fetch" ? `${pr.done}/${pr.total}`
    : busy ? "" : st.last_refresh ? "son senkron " + agoLong(st.last_refresh) : "";
  const pct = busy ? (st.phase === "fetch" ? 70 * pr.done / Math.max(1, pr.total) : st.phase === "store" ? 82 : 94) : st.last_refresh ? 100 : 0;
  $("#pBar").style.width = pct + "%";

  const first = lastEvent === 0, log = $("#pLog");
  for (const e of st.events || []) {
    lastEvent = Math.max(lastEvent, e.id);
    const d = document.createElement("div");
    d.className = e.k;
    d.innerHTML = `<b>${EVTAG[e.k] || "BİLGİ"}</b>${esc(e.msg)}`;
    log.appendChild(d);
    if (!first && S.ui === "karanlik") KageParticles.pulse(e.k);   // her gerçek adım logoda nabız atar
  }
  while (log.children.length > MAX_LOG) log.firstChild.remove();
  KageParticles.setProcessing(busy);
}

function renderStatus(st) {
  $("#hDot").className = "dot " + (st.refreshing ? "busy" : "ok");
  $("#hState").textContent = st.refreshing ? "Senkronize ediliyor" : "Çevrimiçi";
  $("#syncBtn").disabled = st.refreshing;
  $("#hLast").textContent = st.last_refresh ? agoLong(st.last_refresh) : "–";
  if (st.next_refresh && !st.refreshing) {
    const s = Math.max(0, Math.round(st.next_refresh - st.now));
    $("#hNext").textContent = String(Math.floor(s / 60)).padStart(2, "0") + ":" + String(s % 60).padStart(2, "0");
  } else $("#hNext").textContent = "–";
  const ss = Object.values(st.source_status || {}), ok = ss.filter(s => s.ok).length;
  $("#hSrc").innerHTML = ss.length ? `${ok}<span style="color:var(--dim);font-size:13px">/${ss.length}</span>` : "–";
}

async function poll() {
  try {
    const st = await api("/api/status?since=" + lastEvent);
    S.busy = st.refreshing;
    S.srcStatus = st.source_status || {};
    renderPipeline(st);
    renderStatus(st);
    if (st.last_refresh && st.last_refresh !== S.lastRefresh) {
      const first = S.lastRefresh === null;
      S.lastRefresh = st.last_refresh;
      if (!first) toast("Yeni haberler alındı");
      emit("refresh:done");
    }
  } catch {
    $("#hDot").className = "dot err";
    $("#hState").textContent = "Sunucuya ulaşılamıyor";
  }
}

export async function loadTicker() {
  try {
    const [w, t] = await Promise.all([api("/api/news?region=world&days=1&status=all"), api("/api/news?region=tr&days=1&status=all")]);
    const all = [...w.items, ...t.items];
    const nk = all.filter(x => x.severity === "KRİTİK").length, nh = all.filter(x => x.severity === "YÜKSEK").length;
    countTo($("#kKrit"), nk);
    countTo($("#kHigh"), nh);
    const lvl = threatLevel(nk, nh);
    $("#threat").style.setProperty("--lc", THREAT[lvl][0]);
    $$(".threat-row span").forEach(s => s.classList.toggle("on", +s.dataset.l === lvl));
    $("#threatTxt").textContent = THREAT[lvl][1];
    const top = all.filter(x => x.status !== "hidden").sort((a, b) => b.score - a.score).slice(0, 14);
    if (top.length) $("#ticker").innerHTML = top.map(x =>
      `<span><i class="s-${x.severity}" style="color:var(--c)">${SEV_TXT[x.severity]}</i>${x.region === "tr" ? "TR · " : ""}${esc(x.title)}</span>`).join("");
  } catch { /* bant opsiyonel */ }
}

export async function loadQueueCount() {
  try {
    const n = (await api("/api/queue?status=queued")).items.length;
    $("#qCount").textContent = n || "";
    countTo($("#kQueue"), n);
  } catch { /* yok say */ }
}

export function initHeader() {
  $("#today").textContent = new Date().toLocaleDateString("tr-TR", {weekday: "long", day: "numeric", month: "long", year: "numeric"});
  $("#syncBtn").addEventListener("click", async () => {
    const r = await api("/api/refresh", {});
    if (r.ok && S.ui === "karanlik") KageParticles.explode();
    toast(r.ok ? "Senkron başlatıldı" : (r.msg || "Senkron şu an başlatılamadı"));
    poll();
  });
  // senkron sırasında daha sık sor (canlı panel akıcı olsun), boşta saniyede bir
  (async function loop() { await poll(); setTimeout(loop, S.busy ? 350 : 1000); })();
}
