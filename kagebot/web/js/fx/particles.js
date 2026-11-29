/* ═══════════════════════════════════════════════════════════════
   KAGEBOT · parçacık motoru (WebGL)
   Logo binlerce parçacıktan oluşur. Fizik CPU'da tipli dizilerle,
   çizim tek draw call ile GPU'da yapılır. Dış kütüphane yok.
   ═══════════════════════════════════════════════════════════════ */
export const KageParticles = (() => {
  const VS = `
attribute vec3 aPos; attribute vec3 aCol; attribute float aSize; attribute float aKind;
uniform vec2 uRes; uniform vec2 uCenter; uniform float uDpr, uRotY, uRotX, uProc, uGlow;
uniform float uGY, uGH, uGX;
varying vec3 vCol; varying float vA;
void main(){
  vec3 p = aPos;
  float cy = cos(uRotY), sy = sin(uRotY), cx = cos(uRotX), sx = sin(uRotX);
  p = vec3(p.x*cy + p.z*sy, p.y, -p.x*sy + p.z*cy);
  p = vec3(p.x, p.y*cx - p.z*sx, p.y*sx + p.z*cx);
  float s = 900.0 / (900.0 + p.z);
  vec2 sp = p.xy * s + uCenter;
  if (abs(sp.y - uGY) < uGH) sp.x += uGX;
  gl_Position = vec4(sp / (uRes * 0.5) * vec2(1.0, -1.0), 0.0, 1.0);
  float k = aKind > 0.5 ? uProc : 1.0;
  gl_PointSize = aSize * s * uDpr * k * mix(1.0, 4.2, uGlow);
  vCol = aCol; vA = k * mix(1.0, 0.075, uGlow);
}`;
  const FS = `
precision mediump float;
varying vec3 vCol; varying float vA;
void main(){
  vec2 d = gl_PointCoord - 0.5; float r = dot(d, d);
  if (r > 0.25) discard;
  float a = smoothstep(0.25, 0.0, r);
  gl_FragColor = vec4(vCol * a * vA, a * vA);
}`;

  let cv, gl, prog, U = {}, B = {}, stage;
  let N = 0, RING = 0, T = 0;
  let pos, vel, home, col, base, size, kind, ring;
  let W = 0, H = 0, dpr = 1, raf = null, visible = true, wanted = false, ready = false;
  let t = 0, last = 0, intro = 1, proc = 0, procT = 0, pulse = 0, heat = 0;
  let rotY = 0, rotX = 0, scanY = 0, scanOn = false;
  let gY = -9999, gH = 0, gX = 0, nextGlitch = 2;
  let lw = 0, lh = 0;                       // logo boyutu (px)
  const M = {x: -9999, y: -9999, on: false};
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let img = null, samples = null;
  // otomatik kalite: ilk saniyelerde FPS düşükse ışıma katmanı kapanır, çözünürlük düşer
  let glow = true, fpsN = 0, fpsT = 0, tuned = false, maxDpr = 2;

  /* ── logo örnekleme ── */
  function sample(image) {
    const sw = 420, sh = Math.round(sw * image.height / image.width);
    const c = document.createElement("canvas"); c.width = sw; c.height = sh;
    const x = c.getContext("2d", {willReadFrequently: true}); x.drawImage(image, 0, 0, sw, sh);
    const d = x.getImageData(0, 0, sw, sh).data, pts = [];
    for (let y = 0; y < sh; y++) for (let xx = 0; xx < sw; xx++) {
      const i = (y * sw + xx) * 4, r = d[i], g = d[i + 1], b = d[i + 2], m = Math.max(r, g, b);
      if (m < 70) continue;
      pts.push(xx / sw, y / sh, r > 140 && g < 110 ? 1 : 0, m / 255);
    }
    return {pts, ratio: sh / sw};
  }

  function build() {
    const small = W < 760 || (navigator.hardwareConcurrency || 8) <= 4;
    const target = small ? 11000 : 20000;
    const P = samples.pts, cand = P.length / 4;
    N = Math.min(target, cand); RING = small ? 700 : 1600; T = N + RING;
    pos = new Float32Array(T * 3); vel = new Float32Array(T * 3); home = new Float32Array(T * 3);
    col = new Float32Array(T * 3); base = new Float32Array(T * 3); size = new Float32Array(T); kind = new Float32Array(T);
    ring = new Float32Array(RING * 3);
    // logo, sahne yüksekliğine sığacak şekilde ölçeklenir
    lh = Math.min(H * 0.9, W * 0.92 * samples.ratio); lw = lh / samples.ratio;
    const step = cand / N;
    for (let i = 0; i < N; i++) {
      const j = Math.floor((i + Math.random()) * step) * 4;
      const u = P[j], v = P[j + 1], red = P[j + 2], br = P[j + 3];
      const jit = 1 / 420;
      const hx = (u + (Math.random() - .5) * jit - .5) * lw, hy = (v + (Math.random() - .5) * jit - .5) * lh;
      // kafatası bölgesine hafif 3B şişkinlik (dönerken derinlik hissi)
      const skull = v < .62, dx = (u - .5) / .2, dy = (v - .3) / .32, rr = dx * dx + dy * dy;
      const hz = skull ? -Math.max(0, 1 - rr) * 46 : (Math.random() - .5) * 6;
      home.set([hx, hy, hz], i * 3);
      // giriş: geniş bir küreden içeri akış
      const a = Math.random() * Math.PI * 2, e = Math.acos(2 * Math.random() - 1), R = (reduced ? 0 : 1) * (lw * .7 + Math.random() * lw * 1.2);
      pos.set(reduced ? [hx, hy, hz] : [hx + Math.cos(a) * Math.sin(e) * R, hy + Math.sin(a) * Math.sin(e) * R * .6, hz + Math.cos(e) * R], i * 3);
      const accent = !red && Math.random() < .018;
      const c = red ? [1, .1 + Math.random() * .08, .2] : accent ? [1, .15, .25] : [.82 * br + .1, .82 * br + .1, .86 * br + .12];
      base.set(c, i * 3); col.set(c, i * 3);
      size[i] = red ? 3 + Math.random() * 1.6 : 1.7 + Math.random() * 1.4;
    }
    // işlem halkası (sadece senkron sırasında görünür)
    for (let r = 0; r < RING; r++) {
      const i = N + r;
      ring[r * 3] = Math.random() * Math.PI * 2;                 // açı
      ring[r * 3 + 1] = lw * (.52 + Math.random() * .16);         // yarıçap
      ring[r * 3 + 2] = (.4 + Math.random() * .9) * (Math.random() < .5 ? 1 : -1); // hız
      kind[i] = 1; size[i] = 1.2 + Math.random() * 1.6;
      const c = Math.random() < .35 ? [1, .12, .24] : [.6, .6, .65];
      base.set(c, i * 3); col.set(c, i * 3);
    }
    for (const [k, arr, n] of [["pos", pos, 3], ["col", col, 3], ["size", size, 1], ["kind", kind, 1]]) {
      gl.bindBuffer(gl.ARRAY_BUFFER, B[k]); gl.bufferData(gl.ARRAY_BUFFER, arr, k === "pos" || k === "col" ? gl.DYNAMIC_DRAW : gl.STATIC_DRAW);
    }
    intro = reduced ? 0 : 1; ready = true;
  }

  /* ── WebGL kurulum ── */
  function sh(type, src) { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; }
  function init(stageEl, canvasEl, src) {
    stage = stageEl; cv = canvasEl;
    gl = cv.getContext("webgl", {antialias: false, alpha: true, premultipliedAlpha: true, powerPreference: "high-performance"});
    if (!gl) { stage.classList.add("no-gl"); return false; }
    prog = gl.createProgram(); gl.attachShader(prog, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, FS));
    gl.linkProgram(prog); gl.useProgram(prog);
    for (const u of ["uRes", "uCenter", "uDpr", "uRotY", "uRotX", "uProc", "uGY", "uGH", "uGX", "uGlow"]) U[u] = gl.getUniformLocation(prog, u);
    for (const [k, a, n] of [["pos", "aPos", 3], ["col", "aCol", 3], ["size", "aSize", 1], ["kind", "aKind", 1]]) {
      B[k] = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, B[k]);
      const loc = gl.getAttribLocation(prog, a); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, n, gl.FLOAT, false, 0, 0);
    }
    gl.disable(gl.DEPTH_TEST); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);

    stage.addEventListener("pointermove", e => { const r = cv.getBoundingClientRect(); M.x = e.clientX - r.left - W / 2; M.y = e.clientY - r.top - H / 2; M.on = true; });
    stage.addEventListener("pointerleave", () => { M.on = false; M.x = M.y = -9999; });
    const release = e => { if (e.pointerType !== "mouse") { M.on = false; M.x = M.y = -9999; } };   // dokunmatik: parmak kalkınca itmeyi bırak
    stage.addEventListener("pointerup", release); stage.addEventListener("pointercancel", release);
    stage.addEventListener("pointerdown", e => { const r = cv.getBoundingClientRect(); shock(e.clientX - r.left - W / 2, e.clientY - r.top - H / 2, 1); });
    let rsT; new ResizeObserver(() => { if (!samples) return; clearTimeout(rsT); rsT = setTimeout(() => { const ow = W, oh = H; resize(); if (Math.abs(ow - W) > 2 || Math.abs(oh - H) > 2) build(); }, 120); }).observe(stage);
    new IntersectionObserver(es => { visible = es[0].isIntersecting; loop(); }).observe(stage);
    document.addEventListener("visibilitychange", loop);

    load(src);
    return true;
  }
  function load(src) {
    const next = new Image();
    next.onload = () => { img = next; samples = sample(img); resize(); build(); loop(); };
    next.src = src;
  }
  function resize() {
    const r = stage.getBoundingClientRect(); dpr = Math.min(maxDpr, devicePixelRatio || 1);
    W = Math.max(1, r.width); H = Math.max(1, r.height);
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); cv.style.width = W + "px"; cv.style.height = H + "px";
    gl.viewport(0, 0, cv.width, cv.height);
  }

  /* ── fizik ── */
  function step(dt) {
    t += dt;
    intro = Math.max(0, intro - dt / 2.4);
    proc += (procT - proc) * Math.min(1, dt * 3);
    pulse *= Math.pow(.04, dt); heat *= Math.pow(.25, dt);
    const ease = 1 - intro;
    const k = .010 + .065 * ease * ease, damp = Math.pow(.86, dt * 60), f60 = dt * 60;
    const R = Math.max(70, lw * .16), R2 = R * R;
    const mx = M.x, my = M.y, mon = M.on;
    // tarama ışını (işlem sırasında aşağı doğru süpürür)
    scanOn = proc > .05;
    if (scanOn) { scanY += dt * lh * .55; if (scanY > lh * .6) scanY = -lh * .6; }
    const amp = reduced ? 0 : .9 + proc * 2.2, sc = 1 + pulse * .045;
    for (let i = 0, i3 = 0; i < N; i++, i3 += 3) {
      const hx = home[i3], hy = home[i3 + 1], hz = home[i3 + 2];
      const tx = hx * sc + Math.sin(t * .9 + hy * .035) * amp;
      const ty = hy * sc + Math.cos(t * 1.1 + hx * .04) * amp;
      const tz = hz + Math.sin(t * .8 + (hx + hy) * .02) * (4 + proc * 10);
      let px = pos[i3], py = pos[i3 + 1], pz = pos[i3 + 2];
      let ax = (tx - px) * k, ay = (ty - py) * k, az = (tz - pz) * k;
      if (mon) {
        const dx = px - mx, dy = py - my, d2 = dx * dx + dy * dy;
        if (d2 < R2) { const s = (1 - d2 / R2) * 3.2, inv = 1 / Math.sqrt(d2 + 1); ax += dx * inv * s; ay += dy * inv * s; az -= s * 4; }
      }
      let boost = 0;
      if (scanOn) { const ds = Math.abs(py - scanY); if (ds < 16) { boost = (1 - ds / 16) * proc; ax += (Math.random() - .5) * 3 * boost; az -= 10 * boost; } }
      let vx = (vel[i3] + ax * f60) * damp, vy = (vel[i3 + 1] + ay * f60) * damp, vz = (vel[i3 + 2] + az * f60) * damp;
      vel[i3] = vx; vel[i3 + 1] = vy; vel[i3 + 2] = vz;
      pos[i3] = px + vx * f60; pos[i3 + 1] = py + vy * f60; pos[i3 + 2] = pz + vz * f60;
      // renk: tarama ışını kırmızıya boyar, nabız parlatır, hız parıltı verir
      const sp = Math.min(1, (vx * vx + vy * vy) * .02), g = 1 + pulse * .5 + sp * .6 + heat * .3;
      const br = base[i3], bg = base[i3 + 1], bb = base[i3 + 2];
      col[i3] = Math.min(1.4, (br + (1 - br) * boost) * g);
      col[i3 + 1] = Math.min(1.4, bg * (1 - boost * .85) * g);
      col[i3 + 2] = Math.min(1.4, bb * (1 - boost * .7) * g);
    }
    // halka
    const tilt = .34;
    for (let r = 0, i3 = N * 3; r < RING; r++, i3 += 3) {
      const a = (ring[r * 3] += ring[r * 3 + 2] * dt * (.35 + proc * 1.4)), rad = ring[r * 3 + 1] * (1 + pulse * .08);
      pos[i3] = Math.cos(a) * rad; pos[i3 + 1] = Math.sin(a) * rad * tilt - lh * .08; pos[i3 + 2] = Math.sin(a) * rad;
    }
    // glitch dilimi
    nextGlitch -= dt;
    if (nextGlitch < 0 && !reduced) { gY = (Math.random() - .5) * H * .8 + H / 2 - H / 2; gH = 3 + Math.random() * 14; gX = (Math.random() - .5) * 40; nextGlitch = 2.5 + Math.random() * 4 - proc * 2; setTimeout(() => { gY = -9999; }, 70 + Math.random() * 90); }
    // kamera: fareye göre hafif paralaks + yavaş salınım
    const tY = (mon ? mx / W * .55 : 0) + Math.sin(t * .35) * .1, tX = (mon ? -my / H * .35 : 0) + Math.sin(t * .27) * .04;
    rotY += (tY - rotY) * Math.min(1, dt * 3); rotX += (tX - rotX) * Math.min(1, dt * 3);
  }

  function draw() {
    gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    gl.bindBuffer(gl.ARRAY_BUFFER, B.pos); gl.bufferSubData(gl.ARRAY_BUFFER, 0, pos);
    gl.bindBuffer(gl.ARRAY_BUFFER, B.col); gl.bufferSubData(gl.ARRAY_BUFFER, 0, col);
    gl.uniform2f(U.uRes, W, H); gl.uniform2f(U.uCenter, 0, 0); gl.uniform1f(U.uDpr, dpr);
    gl.uniform1f(U.uRotY, rotY); gl.uniform1f(U.uRotX, rotX); gl.uniform1f(U.uProc, proc);
    gl.uniform1f(U.uGY, gY - H / 2 + H / 2); gl.uniform1f(U.uGH, gH); gl.uniform1f(U.uGX, gX);
    if (glow) { gl.uniform1f(U.uGlow, 1); gl.drawArrays(gl.POINTS, 0, T); }   // ışıma katmanı
    gl.uniform1f(U.uGlow, 0); gl.drawArrays(gl.POINTS, 0, T);   // net parçacıklar
  }

  function frame(now) {
    raf = null;
    const dt = Math.min(.05, last ? (now - last) / 1000 : .016); last = now;
    if (ready) {
      step(dt); draw();
      if (!tuned && intro < .6) { fpsN++; fpsT += dt;
        if (fpsT > 1.5) { tuned = true; const fps = fpsN / fpsT;
          if (fps < 48) { glow = false; maxDpr = 1; resize(); }
          console.info(`[kagebot] parçacık: ${T}, fps≈${fps.toFixed(0)}, ışıma ${glow ? "açık" : "kapalı (performans)"}`); } }
    }
    loop();
  }
  function loop() {
    const go = wanted && visible && !document.hidden && gl;
    if (go && !raf) raf = requestAnimationFrame(frame);
    if (!go) { if (raf) cancelAnimationFrame(raf); raf = null; last = 0; }
  }

  /* ── dış kontroller ── */
  function shock(x, y, power) {
    if (!ready) return;
    const p = 9 * power;
    for (let i = 0, i3 = 0; i < N; i++, i3 += 3) {
      const dx = pos[i3] - x, dy = pos[i3 + 1] - y, d = Math.sqrt(dx * dx + dy * dy) + 20;
      const s = p * Math.exp(-d / (lw * .35));
      vel[i3] += dx / d * s; vel[i3 + 1] += dy / d * s; vel[i3 + 2] -= s * 2 * Math.random();
    }
    heat = 1;
  }
  return {
    init,
    start() { wanted = true; loop(); },
    stop() { wanted = false; loop(); },
    setProcessing(on) { procT = on ? 1 : 0; },
    pulse(kind) {
      pulse = Math.min(1.2, pulse + (kind === "crit" ? 1 : kind === "err" ? .3 : .55));
      if (kind === "crit" || kind === "store") shock(0, -lh * .15, kind === "crit" ? .9 : .5);
    },
    explode() { shock(0, 0, 2.2); intro = Math.max(intro, .45); },
    setSource(src) { if (gl) load(src); },
    get count() { return T; },
    get quality() { return {glow, dpr}; },
  };
})();
