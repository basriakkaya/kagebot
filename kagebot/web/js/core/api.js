// Sunucu API istemcisi: GET için api(path), POST için api(path, body)
export async function api(path, body) {
  // X-KageBot: sunucu yazma isteklerini yalnızca bu başlıkla kabul eder (başka sitelerden CSRF'ye karşı)
  const opts = body === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json", "X-KageBot": "1"}, body: JSON.stringify(body)};
  const r = await fetch(path, opts);
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}
