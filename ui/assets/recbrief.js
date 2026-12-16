/* Выжимка записи — карточка (1.1.93, владелец 16.12: «одним нажатием получить транскрибацию + выжимку, краткую суть,
   с возможностью добавить в заметки»). Одна и та же в виджете (панель «Ответ целиком»), в «Облаке Лиры» студии и на телефоне.

   DewiarBrief.html(item) -> разметка по записи расшифровки (core/transcribe.py _pub / телефон 21-rec.js):
     state wait|run (pct, place) — «Расшифровываю…» с полосой; bstate run — «Делаю выжимку…»; bstate done — суть, главное,
     договорились, задачи (галочками, срок — плашкой), кнопки «В заметки» (есть — «Открыть заметку»), «Напомнить о задачах»
     (у задач есть срок), «Весь текст»; ошибка — что случилось и «Ещё раз».
   DewiarBrief.bind(el, handlers) — нажатия: {note(), open_note(), remind(), text(), retry(), brief()} (кнопка data-act). */
(function () {
  const CSS = `
.dwb { display: flex; flex-direction: column; gap: 14px; font-size: inherit; line-height: 1.5; color: var(--ink, inherit); }
.dwb-head { display: flex; flex-direction: column; gap: 2px; }
.dwb-head b { font-size: 1.18em; line-height: 1.3; letter-spacing: -.01em; }
.dwb-head small { color: var(--muted, #9aa0b4); font-size: .86em; }
.dwb-prog { display: flex; flex-direction: column; gap: 8px; padding: 14px; border-radius: 16px; background: color-mix(in srgb, var(--ink, #fff) 6%, transparent); }
.dwb-prog span { font-weight: 600; }
.dwb-prog small { color: var(--muted, #9aa0b4); }
.dwb-bar { height: 6px; border-radius: 6px; overflow: hidden; background: color-mix(in srgb, var(--ink, #fff) 10%, transparent); }
.dwb-bar i { display: block; height: 100%; width: var(--p, 8%); border-radius: 6px; background: linear-gradient(90deg, var(--accent, #8B8CF7), #ff8a5c); transition: width .6s ease; }
.dwb-bar.flow i { width: 38%; animation: dwb-flow 1.4s ease-in-out infinite; }
@keyframes dwb-flow { 0% { transform: translateX(-100%); } 100% { transform: translateX(270%); } }
.dwb-sum { position: relative; padding: 14px 16px 14px 18px; border-radius: 18px; overflow: hidden;
  background: linear-gradient(135deg, color-mix(in srgb, var(--accent, #8B8CF7) 16%, transparent), color-mix(in srgb, #ff8a5c 10%, transparent)); }
.dwb-sum::before { content: ""; position: absolute; left: 0; top: 12px; bottom: 12px; width: 4px; border-radius: 0 4px 4px 0;
  background: linear-gradient(180deg, var(--accent, #8B8CF7), #ff8a5c); }
.dwb-sec h5 { margin: 0 0 8px; font-size: .86em; color: var(--muted, #9aa0b4); font-weight: 700; }
.dwb-sec ul { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 6px; }
.dwb-sec ul:not(.dwb-tasks) li { position: relative; padding-left: 16px; }
.dwb-sec ul:not(.dwb-tasks) li::before { content: ""; position: absolute; left: 2px; top: .62em; width: 6px; height: 6px; border-radius: 50%; background: var(--accent, #8B8CF7); opacity: .85; }
.dwb-tasks li { display: flex; gap: 10px; align-items: flex-start; padding: 9px 12px; border-radius: 14px; background: color-mix(in srgb, var(--ink, #fff) 5%, transparent); }
.dwb-tasks li::before { content: ""; flex: none; width: 16px; height: 16px; margin-top: .18em; border-radius: 50%;
  background: color-mix(in srgb, var(--accent, #8B8CF7) 22%, transparent); }
.dwb-tasks li > span { flex: 1; min-width: 0; }
.dwb-tasks em { font-style: normal; font-size: .86em; padding: 1px 9px; border-radius: 9px; margin-left: 6px; white-space: nowrap;
  background: color-mix(in srgb, #ffb44d 22%, transparent); color: inherit; }
.dwb-tasks .dwb-who { color: var(--muted, #9aa0b4); }
.dwb-acts { display: flex; flex-wrap: wrap; gap: 8px; }
.dwb-acts button { border: 0; cursor: pointer; font: inherit; font-weight: 600; font-size: .95em; border-radius: 13px; padding: 10px 14px; color: inherit;
  background: color-mix(in srgb, var(--ink, #fff) 9%, transparent); transition: background .2s; }
.dwb-acts button:hover { background: color-mix(in srgb, var(--ink, #fff) 15%, transparent); }
.dwb-acts button.main { color: #fff; background: linear-gradient(135deg, var(--accent, #8B8CF7), color-mix(in srgb, var(--accent, #8B8CF7) 60%, #ff8a5c)); }
.dwb-acts button.done { background: color-mix(in srgb, #3ccf8e 22%, transparent); }
.dwb-acts button:disabled { opacity: .55; cursor: default; }
.dwb-err { padding: 12px 14px; border-radius: 14px; background: color-mix(in srgb, #e5484d 16%, transparent); }
.dwb-msg { color: var(--muted, #9aa0b4); font-size: .86em; }

@media (prefers-reduced-motion: reduce) { .dwb-bar.flow i { animation: none; width: 100%; opacity: .5; } }`;
  function css() {
    if (document.getElementById("dwb-css")) return;
    const s = document.createElement("style"); s.id = "dwb-css"; s.textContent = CSS; document.head.appendChild(s);
  }
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const mins = (s) => { const m = Math.round((+s || 0) / 60); return m < 1 ? "меньше минуты" : m + " мин"; };
  const list = (a) => (a || []).map(x => `<li>${esc(x)}</li>`).join("");

  function html(x, msg) {
    css();
    if (!x) return "";
    const b = x.brief || null, title = (b && b.title) || x.name || "Запись";
    const head = `<div class="dwb-head"><b>${esc(title)}</b><small>${esc([x.name && b && b.title && x.name !== b.title ? x.name : "", x.dur ? mins(x.dur) : ""].filter(Boolean).join(" · "))}</small></div>`;
    let body = "";
    if (x.state === "new") {                               // отложили («Позже») — одна кнопка
      body = `<div class="dwb-acts"><button type="button" class="main" data-act="retry">Расшифровать и сделать выжимку</button></div>`;
    } else if (x.state === "wait" || x.state === "run") {
      const pct = x.state === "run" && x.pct != null ? Math.max(4, x.pct) : null;
      body = `<div class="dwb-prog"><span>Расшифровываю запись${pct != null ? " — " + pct + " %" : "…"}</span>
        <div class="dwb-bar${pct == null ? " flow" : ""}"><i style="--p:${pct || 8}%"></i></div>
        <small>${x.place > 1 ? `В очереди: перед ней ещё ${x.place - 1}. ` : ""}Потом сделаю выжимку — можно закрыть, я сохраню.</small></div>`;
    } else if (x.state === "err") {
      body = `<div class="dwb-err">Расшифровать не получилось: ${esc(x.err || "ошибка")}.</div>
        <div class="dwb-acts"><button type="button" class="main" data-act="retry">Ещё раз</button></div>`;
    } else if (x.bstate === "run") {
      body = `<div class="dwb-prog"><span>Делаю выжимку…</span><div class="dwb-bar flow"><i></i></div>
        <small>Текст уже готов${x.dur ? ` (${mins(x.dur)})` : ""}: выбираю суть, договорённости и задачи.</small></div>
        <div class="dwb-acts"><button type="button" data-act="text">Весь текст</button></div>`;
    } else if (x.bstate === "err") {
      body = `<div class="dwb-err">Выжимка не получилась: ${esc(x.berr || "ошибка")}.</div>
        <div class="dwb-acts"><button type="button" class="main" data-act="brief">Ещё раз</button><button type="button" data-act="text">Весь текст</button></div>`;
    } else if (b) {
      const tasks = (b.tasks || []).map(t => `<li><span>${esc(t.what)}${t.who ? ` <span class="dwb-who">— ${esc(t.who)}</span>` : ""}${t.when ? ` <em>${esc(t.when)}</em>` : ""}</span></li>`).join("");
      const dated = (b.tasks || []).filter(t => t.when).length, reminded = (x.reminded || []).length;
      body = (b.summary ? `<div class="dwb-sum">${esc(b.summary)}</div>` : "")
        + (b.points && b.points.length ? `<div class="dwb-sec"><h5>Главное</h5><ul>${list(b.points)}</ul></div>` : "")
        + (b.decisions && b.decisions.length ? `<div class="dwb-sec"><h5>Договорились</h5><ul>${list(b.decisions)}</ul></div>` : "")
        + (tasks ? `<div class="dwb-sec"><h5>Задачи</h5><ul class="dwb-tasks">${tasks}</ul></div>` : "")
        + `<div class="dwb-acts">${x.note ? `<button type="button" class="done" data-act="open_note">✓ В заметках — открыть</button>` : `<button type="button" class="main" data-act="note">В заметки</button>`}`
        + (dated ? `<button type="button" data-act="remind"${reminded >= dated ? " disabled" : ""}>${reminded >= dated ? "✓ Напоминания поставлены" : "Напомнить о задачах"}</button>` : "")
        + `<button type="button" data-act="text">Весь текст</button></div>`;
    } else if (x.state === "done" || x.state === "stop") {
      body = `<div class="dwb-acts"><button type="button" class="main" data-act="brief">Сделать выжимку</button><button type="button" data-act="text">Весь текст</button></div>`;
    }
    return `<div class="dwb">${head}${body}${msg ? `<div class="dwb-msg">${esc(msg)}</div>` : ""}</div>`;
  }
  function bind(el, h) {
    el.addEventListener("click", (e) => {
      const b = e.target.closest && e.target.closest(".dwb [data-act]");
      if (!b || b.disabled || !el.contains(b)) return;
      e.preventDefault(); e.stopPropagation();
      const f = h && h[b.dataset.act]; if (!f) return;
      if (b.dataset.act === "text") { f(b); return; }
      b.disabled = true;                          // двойное нажатие — не два напоминания и не две заметки
      Promise.resolve().then(() => f(b)).catch(() => {}).then(() => setTimeout(() => { b.disabled = false; }, 600));
    });
  }
  window.DewiarBrief = { html, bind, esc };
})();
