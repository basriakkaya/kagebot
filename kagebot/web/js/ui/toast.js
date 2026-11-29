import {$} from "../core/dom.js";

export function toast(message, isError = false) {
  const d = document.createElement("div");
  d.textContent = message;
  if (isError) d.className = "e";
  $("#toast").appendChild(d);
  setTimeout(() => d.remove(), 3800);
}
