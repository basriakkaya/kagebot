// Sekmeler, görünüm teması ve klavye kısayolları
import {api} from "../core/api.js";
import {emit} from "../core/bus.js";
import {$, $$} from "../core/dom.js";
import {NEWS_TABS, S, TABS, UI_THEMES, prefs} from "../core/store.js";
import {closePost, isPostOpen} from "../post/editor.js";

const VIEWS = {news: "#newsView", sources: "#sourcesView", settings: "#settingsView", help: "#helpView"};
let loaders = {};

/** loaders: {news, sources, settings, help} → her biri ilgili görünümü yükleyen fonksiyon */
export function registerLoaders(map) { loaders = map; }

export function setTab(tab) {
  if (!TABS.includes(tab)) tab = "world";
  S.tab = tab;
  const view = NEWS_TABS.includes(tab) ? "news" : tab;
  $$("#nav > button").forEach(b => b.classList.toggle("on", b.dataset.tab === tab));
  for (const [k, sel] of Object.entries(VIEWS)) $(sel).hidden = k !== view;
  const regional = tab === "world" || tab === "tr";
  $("#sort").hidden = $("#days").hidden = !regional;
  if (view === "news") { S.items = []; $("#list").innerHTML = ""; $("#resCount").textContent = ""; }
  $(`#nav > button[data-tab="${tab}"]`)?.scrollIntoView({block: "nearest", inline: "nearest"});
  loaders[view]?.();
}

export function setUI(ui, {save = true} = {}) {
  if (!UI_THEMES.includes(ui)) ui = "karanlik";
  S.ui = ui;
  document.documentElement.dataset.ui = ui;
  prefs.set("ui", ui);
  $$("#uiSwitch button, #uiCards .ui-card").forEach(b => b.classList.toggle("on", b.dataset.ui === ui));
  if (save) api("/api/settings", {ui}).catch(() => {});
  emit("ui:changed", ui);
}

export function initNavigation() {
  $("#nav").addEventListener("click", e => { const b = e.target.closest("button[data-tab]"); if (b) setTab(b.dataset.tab); });
  $("#uiSwitch").addEventListener("click", e => { const b = e.target.closest("button"); if (b) setUI(b.dataset.ui); });
  $("#uiCards").addEventListener("click", e => { const b = e.target.closest(".ui-card"); if (b) setUI(b.dataset.ui); });

  addEventListener("keydown", e => {
    if (e.key === "Escape") { closePost(); document.activeElement?.blur(); return; }
    const typing = /INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName);
    if (typing || isPostOpen() || e.metaKey || e.ctrlKey || e.altKey) return;
    if (/^[1-7]$/.test(e.key)) setTab(TABS[+e.key - 1]);
    else if (e.key === "/") { e.preventDefault(); if ($("#newsView").hidden) setTab("world"); $("#q").focus(); }
    else if (e.key === "R" && e.shiftKey) $("#syncBtn").click();      // Shift+R: yanlışlıkla tetiklenmesin
  });
}
