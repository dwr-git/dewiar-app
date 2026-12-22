/* Орбита задачи — карта идущей большой задачи в кружке персонажа (Лира 2, глубокая дорожка; владелец 06.12: «на телефоне…
   в кружочке… нечто подобное»; «а если Пульт скрыт и только виджет — показывать вместо аватарки, как на телефоне»).
   Один файл для телефона (android/www-src/app/25-taskorb.js, сборка копирует его как и entities.js) и виджета (ui/hud.html):
   шаги плана узлами по кругу, пройденные — зелёные с бегущим сигналом, текущий — тёплый янтарь с волнами, в середине
   «3 из 5», что сейчас и сколько идёт. Цвета — как у карты на Пульте (ui/padpult.js). Без обводок: у «мягкой» темы под
   картой — её же выпуклый кружок с тенью (владелец 06.12).

   TaskOrb.pick(tasks, maxAgeMs?) -> идущая задача (running / waiting / paused; свежее maxAgeMs по полю u, если оно есть) или null
   TaskOrb.paint(box, task, {lite}) -> перерисовать, если изменилось (возвращает true, если перерисовал); часы — TaskOrb.tick(box)
   Ведущий элемент (кружок) получает класс "tasking": .taskorb проявляется, лицо прячет сам хозяин (своими стилями). */
(function () {
  "use strict";
  const ACTIVE = ["running", "waiting", "paused"];
  const isDone = (x) => x.status === "done" || x.status === "completed";
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const hex = (x, y, r) => [0, 1, 2, 3, 4, 5].map(i => { const a = Math.PI / 6 + i * Math.PI / 3; return (x + r * Math.cos(a)).toFixed(1) + "," + (y + r * Math.sin(a)).toFixed(1); }).join(" ");

  const CSS = `
.taskorb { --tko-bg: #070b1c; --tko-ink: #e9f1ff; --tko-mut: #8b98c4; --tko-dim: #34417a; --tko-done: #45f0c2; --tko-cur: #ffb547;
  position: absolute; left: 50%; top: 50%; width: 72%; aspect-ratio: 1; transform: translate(-50%, -50%) scale(.92); border-radius: 50%;
  opacity: 0; pointer-events: none; transition: opacity .45s ease, transform .45s ease; overflow: hidden; container-type: inline-size; }
body.light .taskorb { --tko-bg: #f6f8fc; --tko-ink: #1b2433; --tko-mut: #66728a; --tko-dim: #c9d2e6; --tko-done: #14a38b; --tko-cur: #e8890c; }
body.neu.light .taskorb { --tko-dim: #b3bed2; }
body.neu:not(.light) .taskorb { width: 63%; }
.tasking > .taskorb { opacity: 1; transform: translate(-50%, -50%) scale(1); }
.taskorb svg { position: absolute; inset: 0; width: 100%; height: 100%; display: block; }
.taskorb svg * { stroke: none; }
.taskorb .tko-bg { fill: var(--tko-bg); }
body.neu .taskorb .tko-bg { fill: transparent; }
.taskorb .tko-orbit { fill: none; stroke: var(--tko-dim); stroke-width: .8; opacity: .55; }
.taskorb .tko-plan { fill: none; stroke: var(--tko-done); stroke-width: 2; stroke-dasharray: 6 10; stroke-linecap: round; transform-origin: 0 0; animation: tko-spin 6s linear infinite; }
.taskorb .tko-wait { fill: none; stroke: var(--tko-dim); stroke-width: 1.6; stroke-dasharray: 1.5 5; stroke-linecap: round; }
.taskorb .tko-done { fill: none; stroke: var(--tko-done); stroke-width: 2.6; stroke-linecap: round; opacity: .35; }
.taskorb .tko-flow { fill: none; stroke: var(--tko-done); stroke-width: 2.6; stroke-linecap: round; stroke-dasharray: 10 8; animation: tko-flow 1.4s linear infinite; }
.taskorb .tko-pulse { fill: var(--tko-ink); }
.taskorb .tko-n.done { fill: var(--tko-done); }
.taskorb .tko-n.cur { fill: var(--tko-cur); }
.taskorb .tko-n.todo { fill: var(--tko-dim); }
.taskorb .tko-wave { fill: none; stroke: var(--tko-cur); stroke-width: 1.4; transform-box: fill-box; transform-origin: center; animation: tko-wave 2.4s ease-out infinite; }
.taskorb .tko-wave.w2 { animation-delay: 1.2s; }
.taskorb .tko-mid { position: absolute; inset: 26%; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; gap: 2px; color: var(--tko-ink); }
.taskorb .tko-title { font-size: clamp(9px, 4.6cqw, 12px); color: var(--tko-mut); max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.taskorb .tko-head { font-size: clamp(16px, 10.5cqw, 28px); font-weight: 650; letter-spacing: -.01em; line-height: 1.1; font-variant-numeric: tabular-nums; }
.taskorb .tko-step { font-size: clamp(9.5px, 5cqw, 13px); line-height: 1.25; color: var(--tko-cur); display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.taskorb .tko-clock { font-size: clamp(9px, 4.4cqw, 11.5px); color: var(--tko-mut); font-variant-numeric: tabular-nums; }
@keyframes tko-spin { to { transform: rotate(360deg); } }
@keyframes tko-flow { to { stroke-dashoffset: -18; } }
@keyframes tko-wave { from { transform: scale(1); opacity: .8; } to { transform: scale(2.6); opacity: 0; } }
body.lite-ui .taskorb .tko-flow, body.lite-ui .taskorb .tko-plan { animation: none; }
@media (prefers-reduced-motion: reduce) { .taskorb .tko-flow, .taskorb .tko-plan, .taskorb .tko-wave { animation: none; } }`;
  function style() {
    if (document.getElementById("taskorb-css")) return;
    const s = document.createElement("style"); s.id = "taskorb-css"; s.textContent = CSS;
    (document.head || document.documentElement).appendChild(s);
  }

  function pick(tasks, maxAge) {
    const now = Date.now();
    const ts = Object.entries(tasks || {}).map(([id, t]) => Object.assign({ id }, t))
      .filter(t => ACTIVE.includes(t.status) && !t.parent && (!maxAge || !t.u || now - (+t.u || 0) < maxAge)
        && !(t.status === "paused" && stale(t, now)));
    ts.sort((a, b) => (+b.u || 0) - (+a.u || 0) || String(b.updated || "").localeCompare(String(a.updated || "")));
    return ts[0] || null;
  }

  /* 22.12 (№1541: «постоянно крутится такое фото, не знаю, как убрать» — «На паузе · 590:45:47» вместо облика три недели):
     поставленная на паузу задача держится на облике час, дальше — только в «Задачах» */
  function stale(t, now) {
    const at = +t.u || Date.parse(String(t.updated || "").replace(" ", "T")) || 0;
    return at > 0 && now - at > 3600000;
  }

  function parts(t, lite) {
    const todos = (Array.isArray(t.todos) ? t.todos : []).slice(0, 12), n = todos.length, R = 74;
    let cur = todos.findIndex(x => x.status === "in_progress");
    if (cur < 0) cur = todos.findIndex(x => !isDone(x));
    const done = todos.filter(isDone).length;
    const ang = (i) => (n > 1 ? -70 + i * (320 / (n - 1)) : -90) * Math.PI / 180;
    const pt = (i) => [R * Math.cos(ang(i)), R * Math.sin(ang(i))];
    const arc = (i, j) => { if (j <= i) return ""; const [x0, y0] = pt(i), [x1, y1] = pt(j), big = (ang(j) - ang(i)) > Math.PI ? 1 : 0;
      return `M${x0.toFixed(1)},${y0.toFixed(1)} A${R},${R} 0 ${big} 1 ${x1.toFixed(1)},${y1.toFixed(1)}`; };
    const lit = cur < 0 ? n - 1 : cur;
    let g = `<circle class="tko-bg" r="99"/><circle class="tko-orbit" r="${R}"/>`;
    if (!n) g += `<circle class="tko-plan" r="${R}"/>`;                       // плана ещё нет — орбита собирается
    else {
      if (n > 1) g += `<path class="tko-wait" d="${arc(Math.max(0, lit), n - 1)}"/>`;
      if (lit > 0) { const d = arc(0, lit); g += `<path class="tko-done" d="${d}"/><path class="tko-flow" d="${d}"/>`
        + (lite ? "" : `<circle class="tko-pulse" r="2.6"><animateMotion dur="${(1.2 + lit * 0.35).toFixed(1)}s" repeatCount="indefinite" path="${d}"/></circle>`); }
      todos.forEach((x, i) => { const [px, py] = pt(i), st = i === cur ? "cur" : isDone(x) ? "done" : "todo", xy = `cx="${px.toFixed(1)}" cy="${py.toFixed(1)}"`;
        if (st === "cur" && !lite) g += `<circle class="tko-wave" ${xy} r="7"/><circle class="tko-wave w2" ${xy} r="7"/>`;
        g += `<polygon class="tko-n ${st}" points="${hex(px, py, st === "cur" ? 8 : 6)}"/>`; });
    }
    const step = cur >= 0 ? todos[cur].text : "";
    const head = t.status === "waiting" ? "Ждёт ответа" : t.status === "paused" ? "На паузе" : n ? `${Math.min(n, done + (cur >= 0 ? 1 : 0))} из ${n}` : "Составляю план";
    const sub = t.status === "waiting" ? String(t.question || step || "") : step;
    return { g, head, sub, label: `Задача «${t.title || ""}»: ${head}${sub ? ", сейчас — " + sub : ""}` };
  }

  function paint(box, t, opt) {
    style();
    const lite = !!(opt && opt.lite);
    box.classList.add("taskorb");
    const sig = JSON.stringify([t.id, t.title, t.status, t.todos || [], t.question || "", lite]);
    if (box._tkoSig === sig) return false;
    box._tkoSig = sig;
    const c = Date.parse(t.created || "");
    box._tkoT0 = isFinite(c) && c <= Date.now() + 60e3 ? c : 0;
    const v = parts(t, lite);
    box.innerHTML = `<svg viewBox="-100 -100 200 200" aria-hidden="true">${v.g}</svg><div class="tko-mid"><small class="tko-title">${esc(t.title || "Задача")}</small>`
      + `<b class="tko-head">${esc(v.head)}</b>` + (v.sub ? `<span class="tko-step">${esc(v.sub)}</span>` : "") + `<small class="tko-clock"></small></div>`;
    box.setAttribute("role", "img"); box.setAttribute("aria-label", v.label);
    tick(box);
    return true;
  }

  function tick(box) {
    const el = box && box.querySelector(".tko-clock"); if (!el || !box._tkoT0) return;
    const s = Math.max(0, Math.round((Date.now() - box._tkoT0) / 1000)), h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60;
    el.textContent = h ? `${h}:${String(m).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}` : `${m}:${String(s % 60).padStart(2, "0")}`;
  }

  window.TaskOrb = { pick, paint, tick, style };
})();
