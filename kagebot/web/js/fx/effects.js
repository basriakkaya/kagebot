// Küçük arayüz efektleri: sayı sayma, şifre çözme yazısı, kaydırınca belirme, imleç ışığı
import {$$} from "../core/dom.js";

export function countTo(el, n) {
  const from = parseInt(el.textContent) || 0;
  if (from === n) { el.textContent = n; return; }
  const t0 = performance.now(), d = 700;
  const step = t => {
    const p = Math.min(1, (t - t0) / d), e = 1 - Math.pow(1 - p, 3);
    el.textContent = Math.round(from + (n - from) * e);
    if (p < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

const GLYPHS = "!<>-_\\/[]{}—=+*^?#01ABCDEF▓▒░█";
export function scramble(el, text, speed = 28) {
  if (!el || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const len = text.length, total = Math.min(36, 10 + len / 3);
  let frame = 0;
  clearInterval(el._scr);
  el._scr = setInterval(() => {
    const done = Math.floor((frame / total) * len);
    el.textContent = text.slice(0, done) + [...text.slice(done)].map(c => c === " " ? " " : GLYPHS[Math.floor(Math.random() * GLYPHS.length)]).join("");
    if (++frame > total) { clearInterval(el._scr); el.textContent = text; }
  }, speed);
}

let io;
export function reveal(root) {
  io?.disconnect();
  io = new IntersectionObserver(entries => entries.forEach(e => {
    if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
  }), {rootMargin: "0px 0px -40px 0px"});
  $$(".rv", root).forEach(el => io.observe(el));
}

export function initSpotlight() {
  let pending = false, cx = 0, cy = 0;
  addEventListener("pointermove", e => {
    cx = e.clientX; cy = e.clientY;
    if (pending) return;
    pending = true;
    requestAnimationFrame(() => {             // kare başına en fazla bir stil güncellemesi
      document.documentElement.style.setProperty("--mx", cx + "px");
      document.documentElement.style.setProperty("--my", cy + "px");
      pending = false;
    });
  }, {passive: true});
}
