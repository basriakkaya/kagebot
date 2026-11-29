// Uygulama durumu (tek kaynak) ve tarayıcıda saklanan küçük tercihler
import {SEVERITIES} from "./format.js";

export const NEWS_TABS = ["world", "tr", "queue", "posted"];
export const TABS = ["world", "tr", "queue", "posted", "cve", "sources", "integrations", "settings", "help"];

export const S = {
  tab: "world",
  items: [],
  sev: new Set(SEVERITIES),
  settings: {},
  srcStatus: {},
  lastRefresh: null,
  busy: false,
};

// localStorage bazı ortamlarda kapalı olabilir; hata vermeden çalış
export const prefs = {
  get(key, fallback) { try { return localStorage.getItem("kage_" + key) ?? fallback; } catch { return fallback; } },
  set(key, value) { try { localStorage.setItem("kage_" + key, value); } catch { /* yok say */ } },
};
