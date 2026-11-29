// Biçimlendirme ve sabit etiketler
export const ago = t => {
  const s = Date.now() / 1000 - t;
  if (s < 60) return "az önce";
  if (s < 3600) return Math.floor(s / 60) + " dk";
  if (s < 86400) return Math.floor(s / 3600) + " sa";
  return Math.floor(s / 86400) + " gün";
};
export const agoLong = t => { const a = ago(t); return a === "az önce" ? a : a + " önce"; };

export const upTR = s => (s || "").toLocaleUpperCase("tr-TR");
// Türkçe karakter varsa TR, yoksa EN büyük harf ("GIANT", "GİANT" değil)
export const upAuto = s => /[çğıöşüÇĞİÖŞÜ]/.test(s || "") ? upTR(s) : (s || "").toLocaleUpperCase("en-US");

export const SEV_TXT = {"KRİTİK": "Kritik", "YÜKSEK": "Yüksek", "ORTA": "Orta", "DÜŞÜK": "Düşük"};
export const SEV_VAR = {"KRİTİK": "crit", "YÜKSEK": "high", "ORTA": "med", "DÜŞÜK": "low"};
export const SEVERITIES = Object.keys(SEV_TXT);

export const LABEL = {
  "ZERO-DAY": "Zero-day", "AKTİF İSTİSMAR": "Aktif istismar", "FİDYE YAZILIMI": "Fidye yazılımı",
  "VERİ SIZINTISI": "Veri sızıntısı", "APT": "APT", "KRİTİK ALTYAPI": "Kritik altyapı",
  "TEDARİK ZİNCİRİ": "Tedarik zinciri", "RCE": "RCE", "KRİTİK SEVİYE": "Kritik açık", "ACİL YAMA": "Acil yama",
  "CISA KEV": "CISA KEV", "BACKDOOR": "Arka kapı", "BOTNET": "Botnet", "DDOS": "DDoS", "OLTALAMA": "Oltalama",
  "MALWARE": "Zararlı yazılım", "OPERASYON": "Operasyon", "ZAFİYET": "Zafiyet", "SALDIRI": "Saldırı",
  "KRİPTO": "Kripto", "YAPAY ZEKA": "Yapay zeka",
};

// Tehdit seviyesi (5 = normal … 1 = kritik), son 24 saatteki olay sayılarından
export function threatLevel(nCrit, nHigh) {
  return nCrit >= 3 ? 1 : nCrit >= 1 ? 2 : nHigh >= 4 ? 3 : nHigh >= 1 ? 4 : 5;
}
export const THREAT = {
  1: ["#ff1f3d", "Kritik · çok sayıda kritik olay"], 2: ["#ff3b1f", "Yüksek · kritik olay var"],
  3: ["#ff8a00", "Yükselmiş · çok sayıda yüksek olay"], 4: ["#ffd000", "Dikkat · yüksek olay var"], 5: ["#00ff6a", "Normal"],
};

export const SKULL = [
  "▄▄████████████▄▄", "▄██████████████████▄", "██████████████████████", "████████████████████████",
  "████▀▀▀▀▀▀████▀▀▀▀▀▀████", "███  @@@@  ██  @@@@  ███", "███  @@@@  ██  @@@@  ███", "█████▄▄▄▄█▀  ▀█▄▄▄▄█████",
  "▀████████▄  ▄████████▀", "████████████████", "█ █ █ █ █ █ █ █ █", "▀█▄█▄█▄█▄█▄█▄█▄█▀",
];
