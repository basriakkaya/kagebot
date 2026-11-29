// Karanlık görünümü başlık arka planı: perspektif ızgara + düşen veri parçacıkları (Canvas 2D)
export function createGrid(canvas) {
  const x = canvas.getContext("2d");
  let raf = null, wanted = false, t = 0, W = 0, H = 0, parts = [];
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;

  function size() {
    const r = canvas.getBoundingClientRect(), dpr = Math.min(2, devicePixelRatio || 1);
    W = r.width; H = r.height;
    canvas.width = W * dpr; canvas.height = H * dpr; x.setTransform(dpr, 0, 0, dpr, 0, 0);
    parts = Array.from({length: Math.round(W / 14)}, () => ({x: Math.random() * W, y: Math.random() * H, v: .2 + Math.random() * .8, s: Math.random() < .15}));
  }

  function frame() {
    t += 1; x.clearRect(0, 0, W, H);
    const hz = H * .42, cx = W * .62;
    const g = x.createLinearGradient(0, hz - 60, 0, hz + 40);
    g.addColorStop(0, "rgba(255,31,61,0)"); g.addColorStop(.6, "rgba(255,31,61,.10)"); g.addColorStop(1, "rgba(255,31,61,0)");
    x.fillStyle = g; x.fillRect(0, hz - 60, W, 100);
    for (let i = 0; i < 18; i++) {                          // öne doğru akan yatay çizgiler
      const p = (i + (t * .012) % 1) / 18, y = hz + Math.pow(p, 2.2) * (H - hz);
      x.strokeStyle = `rgba(255,31,61,${.04 + p * .32})`; x.lineWidth = 1; x.beginPath(); x.moveTo(0, y); x.lineTo(W, y); x.stroke();
    }
    for (let i = -24; i <= 24; i++) {                       // ufukta birleşen dikey çizgiler
      x.strokeStyle = `rgba(255,31,61,${.18 - Math.abs(i) * .005})`; x.beginPath(); x.moveTo(cx + i * 8, hz); x.lineTo(cx + i * 150, H); x.stroke();
    }
    for (const p of parts) {
      p.y += p.v; if (p.y > hz) { p.y = -10; p.x = Math.random() * W; }
      x.fillStyle = p.s ? "rgba(255,31,61,.8)" : `rgba(255,255,255,${.06 + p.v * .12})`;
      x.fillRect(p.x, p.y, 1.5, p.s ? 10 : 4);
    }
    if (Math.random() < .02) { x.fillStyle = "rgba(255,31,61,.18)"; x.fillRect(0, Math.random() * H, W, 2 + Math.random() * 12); }
    const v = x.createLinearGradient(0, 0, W, 0);
    v.addColorStop(0, "rgba(0,0,0,.95)"); v.addColorStop(.45, "rgba(0,0,0,.55)"); v.addColorStop(1, "rgba(0,0,0,.2)");
    x.fillStyle = v; x.fillRect(0, 0, W, H);
    raf = requestAnimationFrame(frame);
  }

  function sync() {
    const go = wanted && !document.hidden && !reduced;
    if (go && !raf) { size(); raf = requestAnimationFrame(frame); }
    if (!go && raf) { cancelAnimationFrame(raf); raf = null; }
  }
  addEventListener("resize", () => raf && size());
  document.addEventListener("visibilitychange", sync);

  return {
    start() { wanted = true; sync(); },
    stop() { wanted = false; sync(); x.clearRect(0, 0, W, H); },
  };
}
