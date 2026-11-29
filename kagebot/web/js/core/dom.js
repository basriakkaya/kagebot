// DOM yardımcıları
export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

const ESC = {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"};
export const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ESC[c]);

/** Yalnızca http(s) bağlantılara izin ver (javascript:, data: vb. → "#"). Döndürülen değer HTML'e kaçışlı. */
export const safeUrl = u => /^https?:\/\//i.test(String(u ?? "").trim()) ? esc(String(u).trim()) : "#";
