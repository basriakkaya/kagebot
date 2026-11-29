// Modüller arası basit olay yolu: modüller birbirini doğrudan çağırmak yerine olay yayınlar.
//   "data:changed"  → bir haberin durumu/taslağı değişti (listeler ve başlık yenilenir)
//   "ui:changed"    → görünüm teması değişti
//   "status"        → sunucudan yeni durum geldi
//   "refresh:done"  → bir senkron tamamlandı
const handlers = new Map();

export function on(event, fn) {
  if (!handlers.has(event)) handlers.set(event, new Set());
  handlers.get(event).add(fn);
  return () => handlers.get(event).delete(fn);
}

export function emit(event, payload) {
  for (const fn of handlers.get(event) || []) {
    try { fn(payload); } catch (e) { console.error(`[bus:${event}]`, e); }
  }
}
