/* Small helpers for building the page. */
export const $ = id => document.getElementById(id);
export function make(tag, cls = "", ...inside) { const e = document.createElement(tag); if (cls) e.className = cls; e.append(...inside.filter(x => x !== null && x !== undefined && x !== "")); return e; }
export const put = (e, text) => { if (e.textContent !== text) e.textContent = text; };
export function button(cls, text, act) { const b = make("button", cls, text); b.type = "button"; b.addEventListener("click", act); return b; }
const NS = "http://www.w3.org/2000/svg";
export function svg(tag, attributes = {}, text) { const e = document.createElementNS(NS, tag); for (const k in attributes) e.setAttribute(k, attributes[k]); if (text !== undefined) e.textContent = text; return e; }
export const reduced = matchMedia("(prefers-reduced-motion: reduce)");
export function load(key, otherwise) { try { return JSON.parse(localStorage.getItem(`dipstick.${key}`)) ?? otherwise; } catch { return otherwise; } }
export function keep(key, value) { try { localStorage.setItem(`dipstick.${key}`, JSON.stringify(value)); } catch { /* private browsing: it is only not remembered */ } }
