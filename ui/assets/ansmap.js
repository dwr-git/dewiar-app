/* Схема ответа (владелец 06.12: «сложные вопросы — там, где нужно пояснять логику, рисовать красивыми и стильными схемами…
   на Пульте при пошаговых объяснениях; когда Пульт закрыт — на самой Лире вместо фото в момент объяснений; на телефоне так же»).
   Один файл для Пульта (ui/padpult.js), виджета (ui/hud.html, capSet) и телефона (android/www-src/app/05-talk.js, showBot).
   Схему находит программа, а не просьба к модели: блок ```mermaid в ответе — как есть; нет его, а ответ — шаги
   «1. … 2. … 3. …» (3–8) — поток шагов; пункты «— Термин — пояснение» (4–8) — карта разума. Иначе схемы нет.

   AnsMap.of(text, q) -> {kind: "model"|"steps"|"points", src, items, title} или null
   AnsMap.full(box, map) -> Promise: схема Mermaid целиком (через DewiarRich — те же цвета и скругления, что в «Чате»)
   AnsMap.split(text, ask) -> {kind, items, before, after} — список шагов/пунктов в ответе; AnsMap.steps(sp) -> элемент «узлы и линия»
   AnsMap.follow(ol, фраза) -> какой шаг звучит (подсвечен); AnsMap.mark(ol, i) — подсветить i-й (-1 — снять)
   Где видно: Пульт — схема целиком на сцене; виджет и телефон — шаги и пункты узлами прямо в ответе (лицо говорит как обычно). */
(function () {
  "use strict";
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const plain = (s) => String(s || "").replace(/\*\*|__|`/g, "").replace(/\[([^\]]+)\]\([^)]*\)/g, "$1").replace(/\s+/g, " ").trim();

  function label(s, max) {                     // «Термин — длинное пояснение» -> «Термин»; иначе первые слова
    s = plain(s).replace(/[.;]+$/, "");
    const head = s.split(/\s[—–-]\s|:\s/)[0];
    if (head.length >= 3 && head.length <= max) return head;
    if (s.length <= max) return s;
    const w = s.split(" "); let out = "";
    for (const x of w) { if ((out + " " + x).trim().length > max - 1) break; out = (out + " " + x).trim(); }
    return (out || s.slice(0, max - 1)) + "…";
  }
  const q = (s) => '"' + String(s).replace(/"/g, "'").replace(/[\[\]{}()<>#;|]/g, " ").replace(/\s+/g, " ").trim() + '"';

  /* Шаги — только последовательность (владелец 08.12: дайджест новостей на Пульте выглядел «последовательностью шагов»).
     Нумерованный список — шаги, если просили порядок («как…», «по шагам», «инструкция», «что делать») или пункты начинаются
     с действия («Откройте…», «Нажать…»). Новости, подборки, факты по номерам — просто список, без схемы. */
  // ВРЕМЕННО (правило 07.12; «Карта» → «Вид ответа — от того, кто его сделал»): вид угадывается по словам вопроса и пунктов.
  // Слой: ответ несёт свой вид (сводка, новости, инструкция) от того, кто его собрал, — тогда угадывать не нужно.
  // Шаги — по двум признакам (проверяющий 1.1.54: «любое „как“ и любые слова — бесконечная подгонка»):
  //  1) пункты сами говорят «делай»: ≥ 60 % начинаются с повелительного глагола («Откройте», «Нажмите», «Open») — шаги при
  //     любом вопросе; 2) вопрос просит способ: «как» + неопределённая форма («как посмотреть», «как мне настроить»),
  //     «как работает / устроен / происходит», «по шагам», «инструкция», «how to». Остальное — список: новости, дела,
  //     «что умеешь» («Ставить напоминания» — не приказ), «как называются», «как тебе».
  const SEQ_ASK = /(?:^|[^а-яё])(?:как\s+(?:(?:мне|нам|можно|правильно|лучше|быстро|бы|же|теперь|вообще)\s+){0,2}[а-яё]{2,}(?:ть|ться|ти|чь)(?![а-яё])|как\s+(?:работа\w*|устро\w*|происход\w*|проход\w*|действу\w*|функционир\w*|переводя\w*|переводи\w*|делают\w*|делается|начисля\w*|оформля\w*)|каким\s+образом|по\s*шагам|пошагов|шаг\s+за\s+шагом|инструкц|алгоритм|порядок\s+действ|с\s+чего\s+начать)|\b(?:how\s+(?:to|do\s+i|can\s+i|does)|step\s+by\s+step|instructions?)\b/i;
  const IMP_W = /^[а-яё]{3,}(?:ите|йте|ьте)$/;
  const EN_ACT = /^(?:open|click|go|install|download|add|select|choose|press|run|set|create|enter|type|check|wait|copy|paste|save|restart|sign|send|tap|turn|connect|remove|delete)$/;
  function acts(x) {
    const w = (plain(x).toLowerCase().replace(/^[^—–:]{2,40}\s[—–]\s/, "").match(/[a-zа-яё]+/) || [""])[0];
    return IMP_W.test(w) || EN_ACT.test(w);
  }
  function sequence(items, ask) {
    return items.filter(acts).length >= Math.ceil(items.length * 0.6) || SEQ_ASK.test(String(ask || ""));
  }

  function of(text, ask) {
    const t = String(text || "");
    const m = t.match(/```\s*mermaid\s*\n([\s\S]*?)```/i);
    const title = label(ask || "", 60);
    if (m && m[1].trim()) return { kind: "model", src: m[1].trim(), items: [], title };
    const lines = t.split("\n");
    // шаги: подряд идущие «1. …», «2) …» — от 3 до 8
    let best = [], cur = [], want = 1;
    for (const ln of lines) {
      const s = ln.match(/^\s*(\d{1,2})[.)]\s+(.{2,})$/);
      if (s && +s[1] === want) { cur.push(s[2]); want++; continue; }
      if (s && +s[1] === 1) { if (cur.length > best.length) best = cur; cur = [s[2]]; want = 2; continue; }
      if (!ln.trim() || /^\s{2,}\S/.test(ln)) continue;      // пустая строка и пояснение под шагом — шаги идут дальше
      if (cur.length > best.length) best = cur; cur = []; want = 1;
    }
    if (cur.length > best.length) best = cur;
    if (best.length >= 3 && best.length <= 8 && sequence(best, ask)) {
      const items = best.map(x => label(x, 42));
      const src = (items.length <= 5 ? "flowchart LR\n" : "flowchart TD\n") + items.map((x, i) => `  s${i}(${q((i + 1) + ". " + x)})`).join("\n") + "\n"
        + items.slice(1).map((_, i) => `  s${i} --> s${i + 1}`).join("\n");
      return { kind: "steps", src, items, title, raw: best };
    }
    // пункты «- **Термин** — пояснение» / «- Термин: пояснение» — от 4 до 8, у каждого свой короткий термин
    const pts = lines.map(ln => ln.match(/^\s*[-•*]\s+(.{2,})$/)).filter(Boolean).map(x => x[1]);
    const terms = pts.filter(x => /^\*\*[^*]{2,40}\*\*|^[^—–:]{2,40}\s?[—–:]\s/.test(x));
    if (terms.length >= 4 && terms.length <= 8 && terms.length === pts.length) {
      const items = terms.map(x => label(x, 32));
      const root = label(ask || "Главное", 30) || "Главное";
      const src = "mindmap\n  root((" + q(root) + "))\n" + items.map(x => "    " + q(x)).join("\n");
      return { kind: "points", src, items, title, raw: terms };
    }
    return null;
  }

  /* Список шагов или пунктов внутри ответа -> {before, items, after, kind} или null: виджет рисует его наглядно (узлы и линия)
     вместо строк «1. … 2. …» — текст тот же, только вид (владелец 06.12: «не обязательно в круге… более наглядно»). */
  function split(text, ask) {
    const lines = String(text || "").split("\n");
    const isStep = (ln, n) => { const m = ln.match(/^\s*(\d{1,2})[.)]\s+(.{2,})$/); return m && +m[1] === n ? m[2] : null; };
    for (let i = 0; i < lines.length; i++) {
      if (isStep(lines[i], 1) === null) continue;
      const items = [], at = i; let n = 1, j = i;
      for (; j < lines.length; j++) {
        const s = isStep(lines[j], n);
        if (s !== null) { items.push(s); n++; continue; }
        if (/^\s{2,}\S/.test(lines[j]) && items.length) { items[items.length - 1] += " " + lines[j].trim(); continue; }
        if (!lines[j].trim() && isStep(lines[j + 1] || "", n) !== null) continue;
        break;
      }
      if (items.length >= 3 && items.length <= 8 && sequence(items, ask))
        return { kind: "steps", items, before: lines.slice(0, at).join("\n").trim(), after: lines.slice(j).join("\n").trim() };
      i = j - 1;
    }
    const idx = lines.map((ln, k) => /^\s*[-•*]\s+\S/.test(ln) ? k : -1).filter(k => k >= 0);
    if (idx.length >= 4 && idx.length <= 8 && idx[idx.length - 1] - idx[0] === idx.length - 1) {
      const items = idx.map(k => lines[k].replace(/^\s*[-•*]\s+/, ""));
      if (items.every(x => /^\*\*[^*]{2,40}\*\*|^[^—–:]{2,40}\s?[—–:]\s/.test(x)))
        return { kind: "points", items, before: lines.slice(0, idx[0]).join("\n").trim(), after: lines.slice(idx[idx.length - 1] + 1).join("\n").trim() };
    }
    return null;
  }
  function steps(sp) {                         // -> элемент: узлы с номерами (или точками), тонкая линия, термин — жирным
    style();
    const ol = document.createElement("ol");
    ol.className = "am-steps" + (sp.kind === "points" ? " points" : "");
    sp.items.forEach((x, i) => {
      const t = plain(x), m = t.match(/^(.{2,48}?)(\s[—–-]\s|:\s)(.+)$/);
      const li = document.createElement("li"); li.style.animationDelay = (i * 0.08).toFixed(2) + "s";
      const b = document.createElement("i"); b.textContent = sp.kind === "points" ? "" : String(i + 1); li.appendChild(b);
      const sp_ = document.createElement("span");
      if (m) { const k = document.createElement("b"); k.textContent = m[1]; sp_.appendChild(k); sp_.appendChild(document.createTextNode(" — " + m[3])); }
      else sp_.textContent = t;
      li.appendChild(sp_); ol.appendChild(li);
    });
    return ol;
  }

  /* Шаг, который сейчас звучит (событие ядра «saying» — фраза голоса): подсветить его, прошедшие — отмечены, следующие —
     тише. -> номер шага или -1 (фраза не из шагов — подсветка прежняя). */
  const norm = (x) => plain(x).toLowerCase().replace(/ё/g, "\u0435").replace(/[^а-яa-z0-9 ]+/g, " ").replace(/\s+/g, " ").trim();
  function follow(ol, said) {
    if (!ol) return -1;
    const s = norm(said); if (s.length < 6) return -1;
    const li = [...ol.children];
    const i = li.findIndex(x => { const t = norm((x.querySelector("span") || x).textContent); const k = t.slice(0, Math.min(28, t.length));
      return k.length >= 6 && (s.includes(k) || t.includes(s.slice(0, Math.min(28, s.length)))); });
    if (i < 0) return -1;
    mark(ol, i);
    return i;
  }
  function mark(ol, i) {
    ol.classList.toggle("following", i >= 0);
    [...ol.children].forEach((x, k) => { x.classList.toggle("cur", k === i); x.classList.toggle("past", i >= 0 && k < i); });
  }

  function host(box, map) {
    return `<pre><code class="language-mermaid">${esc(map.src)}</code></pre>`;
  }
  async function full(box, map) {
    box.classList.add("ansmap-full");
    box.innerHTML = (map.title ? `<p class="am-t">${esc(map.title)}</p>` : "") + `<div class="am-d"></div>`;
    if (map.raw && map.raw.length) {               // свои шаги и пункты — крупно узлами (в ряд, если их до пяти), без Mermaid
      const ol = steps({ kind: map.kind, items: map.raw });
      ol.classList.add("big");
      if (map.raw.length <= 5) { ol.classList.add("row"); ol.style.setProperty("--n", map.raw.length); }
      box.querySelector(".am-d").appendChild(ol);
      return 1;
    }
    box.querySelector(".am-d").innerHTML = host(box, map);
    if (!window.DewiarRich) return 0;
    try { return await DewiarRich.diagrams(box); } catch (e) { return 0; }
  }

  const CSS = `
.ansmap-full .am-t { font-weight: 650; margin: 0 0 8px; }
.ansmap-full .am-d { overflow: auto; }
.am-steps { list-style: none; margin: 8px 0; padding: 0; display: flex; flex-direction: column; gap: 7px; position: relative; }
.am-steps::before { content: ""; position: absolute; left: 10px; top: 12px; bottom: 12px; width: 2px; border-radius: 2px;
  background: linear-gradient(var(--acc, #8b8cf7), color-mix(in srgb, var(--acc, #8b8cf7) 25%, transparent)); opacity: .45; }
.am-steps li { display: flex; align-items: flex-start; gap: 10px; animation: am-in .45s both; }
ol.am-steps, ol.am-steps > li { margin-left: 0 !important; padding-left: 0 !important; list-style: none !important; }
ol.am-steps > li::before, ol.am-steps > li::marker { content: none !important; }
.am-steps li > i { flex: none; width: 22px; height: 22px; border-radius: 50%; display: grid; place-items: center; font: 700 11px/1 inherit; font-style: normal;
  color: #fff; background: var(--acc, #8b8cf7); box-shadow: 0 2px 8px color-mix(in srgb, var(--acc, #8b8cf7) 45%, transparent); position: relative; z-index: 1; }
.am-steps li > span { min-width: 0; padding: 3px 10px 4px; border-radius: 10px; background: color-mix(in srgb, var(--acc, #8b8cf7) 9%, transparent); line-height: 1.4; }
.am-steps li > span b { font-weight: 650; }
.am-steps.points::before { display: none; }
.am-steps.points li > i { width: 8px; height: 8px; margin: 9px 7px 0; box-shadow: none; }
.am-steps li > span, .am-steps li > i { transition: background .35s, opacity .35s, box-shadow .35s, transform .35s; }
.am-steps.following li { opacity: .5; }
.am-steps.following li.past { opacity: .8; }
.am-steps.following li.cur { opacity: 1; }
.am-steps li.cur > i { transform: scale(1.12); box-shadow: 0 0 0 5px color-mix(in srgb, var(--acc, #8b8cf7) 22%, transparent), 0 2px 10px color-mix(in srgb, var(--acc, #8b8cf7) 55%, transparent); }
.am-steps li.cur > span { background: color-mix(in srgb, var(--acc, #8b8cf7) 22%, transparent); }
.am-steps.big { gap: 12px; font-size: 14px; }
.am-steps.big li > i { width: 30px; height: 30px; font-size: 13px; }
.am-steps.big::before { left: 14px; }
.am-steps.big li > span { padding: 8px 14px 9px; border-radius: 14px; line-height: 1.45; box-shadow: 0 8px 20px -14px rgba(0,0,0,.5); }
.am-steps.big.row { display: grid; grid-template-columns: repeat(var(--n), minmax(0, 1fr)); gap: 14px; align-items: start; }
.am-steps.big.row::before { left: 15px; right: calc((100% - (var(--n) - 1) * 14px) / var(--n) - 15px); top: 14px; bottom: auto; width: auto; height: 2px;
  background: linear-gradient(90deg, var(--acc, #8b8cf7), color-mix(in srgb, var(--acc, #8b8cf7) 25%, transparent)); }
.am-steps.big.row li { flex-direction: column; align-items: flex-start; gap: 12px; animation-name: am-up; }
.am-steps.big.row li > span { width: 100%; box-sizing: border-box; }
.am-steps.big.row.points::before { display: none; }
.am-steps.big.points li > i { width: 10px; height: 10px; margin: 10px 8px 0; }
@keyframes am-up { from { opacity: 0; transform: translateY(8px); } }
@keyframes am-in { from { opacity: 0; transform: translateX(-6px); } }
body.lite-ui .am-steps li { animation: none; }
@media (prefers-reduced-motion: reduce) { .am-steps li { animation: none; } }`;
  function style() {
    if (document.getElementById("ansmap-css")) return;
    const s = document.createElement("style"); s.id = "ansmap-css"; s.textContent = CSS;
    (document.head || document.documentElement).appendChild(s);
  }

  window.AnsMap = { of, full, style, split, steps, follow, mark };
})();
