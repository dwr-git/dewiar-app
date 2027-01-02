/* Лист: правка «как выглядит» — один редактор на Пульт (ui/pad.js, вкладки блокнота) и «Заметки» студии (ui/studio/notes.js).
   1.2.11 (№1558, владелец 22.12): «Заметки» правились сырым Markdown, блокнот — оформленным, и каждая мелочь чинилась дважды.
   Здесь — всё, что про текст: абзацы, списки, задачи, заголовки, код, цитата, таблица, вставка, Markdown на лету, своя
   история Ctrl+Z, «обычный текст». Хранение, картинки, файлы, замок, ИИ-правка — у хозяина.

   DewiarSheet.make(ED, host) → { cmd, histGo, histReset, histPush, paint, pasteText, insertHtml, … }
     host.key()               чья история («» — листа нет)        host.changed()        текст изменился — сохранить
     host.locked()            true — менять шаг истории нельзя     host.deny()           true — правку отклонить (заперто)
     host.status(текст, вид)  строка состояния                     host.save()           Ctrl+S
     host.steps(назад, вперёд) кнопки ↶ ↷
     host.onKey(e, k, mod)    true — клавишу забрал хозяин (выделенная картинка)
     host.files(файлы, место) вставлены файлы или снимок           host.image(место)     кнопка «Картинка»
     host.picture(ссылка)     → адрес картинки (Promise)           host.pics             запас уже показанных
     host.painted()           лист перерисован                     host.open(адрес)      Ctrl+щелчок по ссылке
     host.ask(вопрос, было, настройки) → текст                     host.scroll           прокручиваемое поле вокруг листа */
(function () {
"use strict";
window.DewiarSheet = { make: make };
function make(ED, host) {
const key = () => host.key(), status = (t, cls) => host.status(t, cls || "");
const esc = (t) => String(t).replace(/[&<>"]/g, c => "&#" + c.charCodeAt(0) + ";"), aHtml = (u) => `<a href="${esc(u)}">${esc(u)}</a>&nbsp;`;
const tr = (t) => window.dwTx ? window.dwTx(t) : t;    // слова, что лягут в сам лист, — на языке программы
let rawAt = 0;                                          // Ctrl+Shift+V — вставить без разбора
function changed() { if (host.deny && host.deny()) return; histPush(); host.changed(); }
ED.addEventListener("input", () => { tidy(); ensureP(); changed(); });
ED.addEventListener("focus", ensureP);

/* ---------- шаг назад и шаг вперёд (25.10, владелец: «удалил часть текста, захватил лишнее, жал Ctrl+Z — не
   возвращается… фактически потерял важную информацию»). Своя история листа: Markdown на лету, уборка tidy() и
   ensureP() меняют страницу кодом — у WebKit от этого рвётся встроенная отмена. Здесь каждое изменение — снимок
   (HTML без самих картинок — они берутся снова по data-src — и место курсора); набор подряд склеивается в один шаг до
   паузы или пробела, удаление выделенного, вставка, оформление, ИИ-правка — всегда отдельный шаг. Ctrl+Z — назад,
   Ctrl+Shift+Z и Ctrl+Y — вперёд, и кнопки ↶ ↷ на панели. У каждой вкладки — своя история (до 300 шагов). ---------- */
const H = { tabs: {}, kind: "", restoring: false };
const hist = () => (H.tabs[key()] = H.tabs[key()] || { s: [], i: -1, at: 0, kind: "" });
function histSnap() {
  const c = ED.cloneNode(true);
  c.querySelectorAll("img[data-src]").forEach(i => i.removeAttribute("src"));
  c.querySelectorAll("img.sel, .dw-diagram.sel").forEach(i => i.classList.remove("sel"));
  let caret = -1;
  const sel = getSelection();
  if (sel.rangeCount && ED.contains(sel.anchorNode)) { const r = sel.getRangeAt(0).cloneRange(); const pre = document.createRange(); pre.selectNodeContents(ED); pre.setEnd(r.endContainer, r.endOffset); caret = pre.toString().length; }
  return { html: c.innerHTML, caret };
}
const bare = (t) => t.replace(/ data-(?:k|ln)="[^"]*"/g, "");      // пометки «откуда блок» (PadMD.load) — не изменение
function histReset() { const h = H.tabs[key()] = { s: [], i: -1, at: 0, kind: "" }; h.s.push(histSnap()); h.i = 0; histBtns(); }
function histPush() {
  if (H.restoring || !key()) return;
  const h = hist(), now = performance.now(), snap = histSnap(), kind = H.kind || "edit";
  H.kind = "";
  if (h.i >= 0 && bare(h.s[h.i].html) === bare(snap.html)) { h.s[h.i] = snap; return; }      // то же самое (перечитали с диска) — не шаг
  const glue = h.i > 0 && h.i === h.s.length - 1 && kind === h.kind && (kind === "type" || kind === "del1") && now - h.at < 1500;
  if (glue) h.s[h.i] = snap;
  else { h.s.length = h.i + 1; h.s.push(snap); if (h.s.length > 300) h.s.shift(); h.i = h.s.length - 1; }
  h.at = now; h.kind = kind; histBtns();
}
function histGo(d) {
  if (host.locked && host.locked()) return false;
  const h = hist(), j = h.i + d;
  if (j < 0 || j >= h.s.length) { status(d < 0 ? "Назад больше некуда" : "Вперёд больше некуда", ""); return false; }
  h.i = j; h.kind = ""; const s = h.s[j];
  H.restoring = true;
  try {
    ED.innerHTML = s.html; paint(); host.unpick && host.unpick();
    if (s.caret >= 0) {                                   // курсор — туда, где он был
      let left = s.caret, node = null, off = 0; const w = document.createTreeWalker(ED, NodeFilter.SHOW_TEXT);
      while (w.nextNode()) { const n = w.currentNode; if (left <= n.nodeValue.length) { node = n; off = left; break; } left -= n.nodeValue.length; }
      const r = document.createRange(); if (node) r.setStart(node, off); else { r.selectNodeContents(ED); r.collapse(false); }
      r.collapse(true); const sel = getSelection(); sel.removeAllRanges(); sel.addRange(r);
      const el = node && node.parentElement; if (el && el.scrollIntoView) el.scrollIntoView({ block: "nearest" });
    }
  } finally { H.restoring = false; }
  host.changed();
  status(d < 0 ? "Шаг назад" : "Шаг вперёд", ""); histBtns();
  return true;
}
function histBtns() {
  const h = H.tabs[key()];
  if (host.steps) host.steps(!!h && h.i > 0, !!h && h.i < h.s.length - 1);
}
ED.addEventListener("beforeinput", (e) => {
  const t = e.inputType || "";
  if (t === "historyUndo" || t === "historyRedo") { e.preventDefault(); histGo(t === "historyUndo" ? -1 : 1); return; }   // меню «Правка» и т. п.
  const sel = getSelection(), one = sel && sel.isCollapsed;
  H.kind = t === "insertText" && one && !/\s/.test(e.data || "") ? "type" : /^delete(Content)?(Backward|Forward)$/.test(t) && one ? "del1" : t || "edit";
});

/* пустой лист — всегда с абзацем: иначе первая строка — голый текст без блока, и «- », «[] » не срабатывают (WebKitGTK) */
function ensureP() {
  if (!ED.firstElementChild || (ED.childNodes.length && [...ED.childNodes].every(n => n.nodeType === 3))) {
    const t = ED.textContent; ED.innerHTML = "<p>" + (t ? t.replace(/</g, "&lt;") : "<br>") + "</p>";
    if (document.activeElement === ED) { const r = document.createRange(); r.selectNodeContents(ED.firstChild); r.collapse(false); const sel = getSelection(); sel.removeAllRanges(); sel.addRange(r); }
  }
  tail();
  blank();
}
/* 17.12, владелец: «добавил кучу фото, потом хотел дальше печатать — до фото можно, а после нет; с трудом догадался Tab'ом
   перейти на последнее фото и нажать Enter». В конце листа после картинок, файла, таблицы, схемы или кода всегда есть
   пустая строка для курсора, а щелчок ниже последнего блока ставит курсор в конец (tail, ED mousedown). */
const NO_CARET = "table, pre, hr, .dw-diagram, figure";
function tailNeeded(el) {
  if (!el) return false;
  if (el.matches(NO_CARET)) return true;
  return /^(P|DIV)$/.test(el.tagName) && !el.textContent.replace(/\u200b/g, "").trim() && !!el.querySelector("img, .pfile, .dw-diagram");
}
function tail() {
  const last = ED.lastElementChild;
  if (tailNeeded(last)) { const p = document.createElement("p"); p.innerHTML = "<br>"; ED.appendChild(p); return true; }
  return false;
}
function blank() { ED.classList.toggle("blank", !ED.textContent.trim() && !ED.querySelector("li, img, table, hr, pre, .dw-diagram")); }
/* картинки — по ссылке из текста: адрес отдаёт хозяин листа (host.picture), уже показанные — из запаса host.pics */
function paint() {
  ensureP();
  for (const img of ED.querySelectorAll("img[data-src]:not([src])")) {
    const link = img.getAttribute("data-url") || img.getAttribute("data-src");
    if (/^(https?:|data:image\/)/i.test(link)) { img.src = link; continue; }
    if (host.pics[link]) { img.src = host.pics[link]; continue; }
    Promise.resolve(host.picture(link)).then(u => { if (!u) throw 0; host.pics[link] = u; img.src = u; }).catch(() => { if (!img.hasAttribute("data-alt")) img.setAttribute("data-alt", img.alt); img.alt = tr("картинка не найдена:") + " " + link; });   // своя подпись — в data-alt: в файл уйдёт она
  }
  if (host.painted) host.painted();
}
// щелчок ниже последнего блока (пустое поле листа под фото) — курсор в конец, в строку после них
(host.scroll || ED).addEventListener("mousedown", (e) => {
  if (e.button !== 0 || (e.target !== ED && e.target !== host.scroll)) return;
  const last = ED.lastElementChild; if (!last || e.clientY <= last.getBoundingClientRect().bottom) return;
  e.preventDefault(); tail();
  const end = ED.lastElementChild; ED.focus({ preventScroll: true }); caretIn(end); if (end.textContent) { const s = getSelection(); s.collapseToEnd(); }
});
function curRange() { const s = getSelection(); if (!s || !s.rangeCount) return null; const r = s.getRangeAt(0); return ED.contains(r.commonAncestorContainer) ? r.cloneRange() : null; }
function insertHtml(html) { ED.focus(); if (/<(?:pre|table)[\s>]/i.test(html)) return insertBlocks(html); document.execCommand("insertHTML", false, html); }
/* Код и таблица — своими блоками (1.2.11): insertHTML приклеивал первую строку кода к строке, где стоял курсор. Строку делим
   в месте курсора, пустую заменяем; в списке, цитате и таблице — блок встаёт под ними. */
function insertBlocks(html) {
  const s = getSelection(), topOf = (n) => { while (n && n !== ED && n.parentNode !== ED) n = n.parentNode; return n && n !== ED ? n : null; };
  let tail2 = null;                                    // выделяли через несколько строк — остаток последней идёт под вставленным
  if (s.rangeCount && !s.isCollapsed && ED.contains(s.anchorNode)) {
    const q = s.getRangeAt(0), a = topOf(q.startContainer), z = topOf(q.endContainer);
    q.deleteContents();
    if (a && z && a !== z && ED.contains(a)) { if (ED.contains(z)) tail2 = z; const c = document.createRange(); c.selectNodeContents(a); c.collapse(false); s.removeAllRanges(); s.addRange(c); }
  }
  ensureP();
  const r = s.rangeCount && ED.contains(s.anchorNode) ? s.getRangeAt(0) : null;
  let top = r ? r.startContainer : ED.lastElementChild;
  if (top === ED) top = ED.childNodes[r.startOffset] || ED.lastElementChild;
  while (top.parentNode !== ED) top = top.parentNode;
  const t = document.createElement("template"); t.innerHTML = html;
  const nodes = [...t.content.childNodes].filter(n => n.nodeType === 1 || n.nodeValue.trim());
  const has = (el) => !!el.textContent.replace(/\u200b/g, "").trim() || !!el.querySelector("img, .pfile");
  let rest = null;
  if (tail2) { if (has(tail2) || !/^(P|H[1-6])$/.test(tail2.tagName)) rest = tail2; else tail2.remove(); }
  else if (r && /^(P|H[1-6])$/.test(top.tagName) && top.contains(r.startContainer)) {
    const cut = document.createRange(); cut.setStart(r.startContainer, r.startOffset); cut.setEnd(top, top.childNodes.length);
    const el = document.createElement(top.tagName); el.appendChild(cut.extractContents()); if (has(el)) rest = el;
  }
  const last = nodes[nodes.length - 1], spare = last.nodeType === 1 && last.tagName === "P" && !has(last);
  if (rest) { if (spare) nodes.pop(); nodes.push(rest); }
  if (/^(P|H[1-6])$/.test(top.tagName) && !has(top)) top.replaceWith(...nodes); else top.after(...nodes);
  const end = nodes[nodes.length - 1]; caretIn(end); if (!rest && !spare) getSelection().selectAllChildren(end), getSelection().collapseToEnd();
  if (end.scrollIntoView) end.scrollIntoView({ block: "nearest" });
}
/* 24.10, владелец (Ubuntu): «вставить скриншот из буфера — не работает»: WebKitGTK отдаёт странице при вставке только
   текст, картинки нет. Как у виджета (hud: pasteImage) — берём её у окна (Api.clipboard_image: буфер GTK, на Windows —
   Pillow) и отдаём хозяину как файл. */
async function clipImage() {
  const a = window.pywebview && window.pywebview.api, at = curRange();
  const url = a && a.clipboard_image ? await a.clipboard_image().catch(() => "") : "";
  if (!url || typeof url !== "string") { status("В буфере обмена нет картинки — скопируйте снимок экрана или фото и вставьте ещё раз.", "bad"); return false; }
  const blob = await (await fetch(url)).blob();
  host.files([new File([blob], "image.png", { type: blob.type || "image/png" })], at);
  return true;
}
/* 02.01, владелец (Ubuntu): «перестал вставляться текст сочетанием Ctrl+V… а сейчас вот сработало». Проверено в настоящем WebKitGTK: курсор
   не в листе (нажали кнопку, вернулись из другого окна) — вставка приходила в пустоту и молчала. Теперь она идёт в лист, туда, где курсор
   был в последний раз (pasteOuter; зовёт хозяин листа). */
let lastAt = null;
document.addEventListener("selectionchange", () => { const r = curRange(); if (r) lastAt = r; });
function toLast() {
  ED.focus({ preventScroll: true });
  const s = getSelection();
  // лист перечитан (правка с другого устройства) — прежнее место съезжает на сам лист: тогда — в конец
  if (lastAt && lastAt.startContainer !== ED && lastAt.startContainer.isConnected && ED.contains(lastAt.startContainer)) { s.removeAllRanges(); s.addRange(lastAt); }
  else { tail(); s.selectAllChildren(ED.lastElementChild || ED); s.collapseToEnd(); }
}
function pasteOuter(e) {
  if (e.defaultPrevented || !ED.isContentEditable || !ED.getClientRects().length) return;
  if (document.querySelector(".dwq, #ask.on, dialog[open]")) return;      // открыт вопрос («Удалить вкладку?») — под ним ничего не меняем
  const t = e.target, a = document.activeElement, field = (n) => !!n && n.nodeType === 1 && (n.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(n.tagName));
  if (field(t) || field(a)) return;
  toLast(); onPaste(e);
}
ED.addEventListener("paste", onPaste);
function onPaste(e) {
  const dt = e.clipboardData; if (!dt) return;
  const imgs = [...dt.files].filter(f => /^image\//.test(f.type))
    .concat([...(dt.items || [])].filter(x => x.kind === "file" && /^image\//.test(x.type)).map(x => x.getAsFile()).filter(Boolean));
  if (imgs.length) { e.preventDefault(); host.files(dt.files.length ? [...dt.files] : imgs, curRange()); return; }
  if (dt.files.length) { e.preventDefault(); host.files([...dt.files], curRange()); return; }       // скопированный в файловом менеджере файл (1.1.92)
  const html = dt.getData("text/html"), text = dt.getData("text/plain");
  e.preventDefault();
  if (!text && (!(html && html.trim()) || /^\s*(?:<meta[^>]*>\s*)?<img[^>]*>\s*$/i.test(html))) { pasteClip(); return; }   // текста нет: спросим буфер у окна ещё раз, нет и там — значит, картинка
  pasteText(html, text);
}
/* «Вставить» в меню правой кнопки (12.12, владелец на Mac: «скопировал текст, хотел вставить — в правой клавише нет
   вставки, там только ИИ-функции»): буфер читает окно (Api.clip_read — Windows, Linux, Mac), без окна — браузер;
   дальше — тот же путь, что у Ctrl+V: Markdown и ссылки — в наш вид, нет текста — картинка из буфера. */
async function pasteClip() {
  const a = window.pywebview && window.pywebview.api;
  let t = null;
  const was = key();
  if (a && a.clip_read) { try { t = await a.clip_read(); } catch (e) { t = null; } }
  // окно читает буфер само — к navigator не идём (WebView2 спросил бы разрешение, №1363): нет текста — картинка из буфера
  else { try { t = await navigator.clipboard.readText(); } catch (e) { t = null; } }
  if (key() !== was) return false;                    // пока окно читало буфер, открыли другую вкладку — не туда
  ED.focus({ preventScroll: true });
  if (typeof t === "string" && t) { pasteText("", t); return true; }
  return clipImage();
}
/* 15.12, владелец (Ubuntu): «вставляю фрагмент туда, где был заголовок, — и оно гигантского размера, уменьшить не получается».
   Таблица и абзацы ложились ВНУТРЬ заголовка и брали его размер; кнопки панели этого не снимали. Теперь куски с абзацами,
   таблицами и списками в заголовок не входят: пустой заголовок становится абзацем, непустой — вставка идёт строкой ниже
   (и уже испорченное раньше tidy() раскладывает обратно — headBlocks). */
function outOfHeading(html) {
  if (!/<(?:p|table|ul|ol|pre|blockquote|h[1-6]|div)[\s>]/i.test(html)) return;
  const s = getSelection(); let h = s && s.anchorNode;
  while (h && h !== ED && !(h.nodeType === 1 && /^H[1-6]$/.test(h.tagName))) h = h.parentNode;
  if (!h || h === ED) return;
  if (!s.isCollapsed) s.deleteFromDocument();
  const p = document.createElement("p"); p.innerHTML = "<br>";
  if (!h.textContent.trim() && !h.querySelector("img")) h.replaceWith(p); else h.after(p);
  caretIn(p);
}
function pasteText(html, text) {
  if (text && Date.now() - rawAt < 1500) { rawAt = 0; document.execCommand("insertText", false, text); changed(); return; }   // Ctrl+Shift+V — как есть
  const after = (h) => /<\/(table|pre|ul|ol|blockquote)>$/.test(h) ? h + "<p><br></p>" : h;   // после таблицы и списка — дальше обычной строкой
  // №1558 (22.12): скопировали код — он ложится блоком «Код», а не заголовками из решёток-комментариев (правило общее с
  // «Заметками» и телефоном — rich.js). Из редактора кода приходит и html — смотрим на сам текст; внутри блока — как текст
  const at = getSelection(), inPre = at && at.anchorNode && (at.anchorNode.closest ? at.anchorNode : at.anchorNode.parentElement || ED).closest("pre");
  if (inPre && text) { document.execCommand("insertText", false, text); changed(); return; }
  const code = !/<table|<img/i.test(html || "") && window.DewiarRich && DewiarRich.code && (!/\S/.test(html || "") || DewiarRich.code.lang(text)) ? DewiarRich.code.pasted(text, "") : "";   // статья из браузера с кодом внутри — своим оформлением и ссылками
  if (code) { const h = after(PadMD.md2html(code)); outOfHeading(h); insertHtml(h); changed(); status("Код вставлен блоком. Обычным текстом — Ctrl+Shift+V", ""); return; }
  if (html && !/^\s*$/.test(html)) { const h = after(PadMD.md2html(PadMD.html2md(html))); outOfHeading(h); insertHtml(h); }      // сайт, Word, таблица — в наш вид, лишнее прочь
  else if (/^\s*https?:\/\/\S+\s*$/.test(text)) {
    const sel = getSelection(); const u = text.trim();
    if (sel && !sel.isCollapsed) document.execCommand("createLink", false, u); else insertHtml(aHtml(u));
  } else if (/(^|\n)\s*([-*+] |\d+[.)] |#{1,3} |\|.*\||```|> )/.test(text) || /\[[^\]]+\]\(|\*\*/.test(text)) { const h = after(PadMD.md2html(text)); outOfHeading(h); insertHtml(h); }
  else document.execCommand("insertText", false, text);
  changed();
}

/* ---------- клавиши и Markdown на лету ---------- */
const block = () => { let n = getSelection().anchorNode; while (n && n !== ED && !(n.nodeType === 1 && /^(P|DIV|H[1-6]|LI|BLOCKQUOTE|PRE)$/.test(n.tagName))) n = n.parentNode; return n === ED ? null : n; };
ED.addEventListener("keydown", (e) => {
  const k = e.key, mod = e.ctrlKey || e.metaKey, ru = (code) => k.length === 1 && k > "\u007f" && e.code === code;   // та же клавиша в русской раскладке
  if (host.onKey && host.onKey(e, k, mod)) return;            // выделенная картинка или схема
  if (mod && e.shiftKey && e.code === "KeyV") { rawAt = Date.now(); return; }
  if (mod && (/^z$/i.test(k) || e.code === "KeyZ")) { e.preventDefault(); histGo(e.shiftKey ? 1 : -1); return; }   // своя история (см. histGo)
  if (mod && (k === "y" || e.code === "KeyY")) { e.preventDefault(); histGo(1); return; }
  if (mod && (k === "b" || ru("KeyB"))) { e.preventDefault(); cmd("bold"); return; }
  if (mod && (k === "i" || ru("KeyI"))) { e.preventDefault(); cmd("italic"); return; }
  if (mod && (k === "k" || ru("KeyK"))) { e.preventDefault(); cmd("link"); return; }
  if (mod && (k === "s" || ru("KeyS"))) { e.preventDefault(); host.save(); return; }
  if (mod && (k === "\\" || e.code === "Backslash") && !e.altKey) { e.preventDefault(); cmd("clear"); return; }   // как в Google Документах
  if (k === "Tab" && !mod) { const b = block(); if (b && b.tagName === "LI") { e.preventDefault(); document.execCommand(e.shiftKey ? "outdent" : "indent"); changed(); } else { e.preventDefault(); document.execCommand("insertText", false, "    "); } return; }
  if ((k === "Backspace" || k === "Delete" || k === "Enter") && !mod && preKey(k, e)) return;
  if (k === "Enter" && !e.shiftKey) {
    const b = block();
    if (b && b.tagName === "LI" && b.classList.contains("task")) setTimeout(() => { const n = block(); if (n && n !== b && n.tagName === "LI") { n.classList.add("task"); n.setAttribute("data-done", "0"); } }, 0);
    if (b && b.tagName === "P" && /^```\s*$/.test(b.textContent)) { e.preventDefault(); b.outerHTML = "<pre><code>​</code></pre><p><br></p>"; changed(); return; }
    if (b && b.tagName === "P" && /^(-{3,}|\*{3,})$/.test(b.textContent.trim())) { e.preventDefault(); b.outerHTML = "<hr><p><br></p>"; const p = ED.querySelector("hr + p"); caretIn(p); changed(); return; }
  }
  if (k === " ") {                                   // «- », «1. », «[] », «# », «> » в начале строки
    ensureP();
    const b = block(); if (!b || b.tagName === "PRE") return;
    const sel = getSelection(); if (!sel.rangeCount) return;
    const r = sel.getRangeAt(0);
    const pre = r.cloneRange(); pre.selectNodeContents(b); pre.setEnd(r.endContainer, r.endOffset);
    const t = pre.toString();
    if (!/^(#{1,3}|[-*+]|1[.)]|\[\s?\]|-\s\[\s?\]|>)$/.test(t)) return;
    e.preventDefault();
    shortcut(b, t);
    changed();
  }
});
/* Блок «Код» (№466, 01.11: «добавил блок „Код“ — и его никак не удалить, он только двигается по странице»): Backspace в
   пустом блоке оставлял его на месте, а Delete втягивал в блок следующий абзац. Теперь как в привычных редакторах:
   Backspace в начале блока — снова обычный текст (строки — абзацами), Delete в пустом — блок убран, Enter на пустой
   последней строке — выход из блока абзацем ниже; кнопка «Код» в блоке — убирает его (preUnwrap). */
const preText = (el) => (el.innerText || el.textContent || "").replace(/\u200b/g, "");
function preUnwrap(pre) {
  const lines = preText(pre).replace(/\n$/, "").split("\n");
  const ps = lines.map(l => { const p = document.createElement("p"); if (l) p.textContent = l; else p.innerHTML = "<br>"; return p; });
  pre.replaceWith(...ps);
  caretIn(ps[0]); return ps[0];
}
function preKey(k, e) {
  const b = block(); if (!b || b.tagName !== "PRE") return false;
  const sel = getSelection(); if (!sel.rangeCount || !sel.isCollapsed) return false;
  const r = sel.getRangeAt(0);
  const before = r.cloneRange(); before.selectNodeContents(b); before.setEnd(r.startContainer, r.startOffset);
  const after = r.cloneRange(); after.selectNodeContents(b); after.setStart(r.endContainer, r.endOffset);
  const empty = !preText(b).trim();
  const atStart = !before.toString().replace(/\u200b/g, "") && !before.cloneContents().querySelector("br");
  const atEnd = !after.toString().replace(/\u200b/g, "").trim();
  if (k === "Backspace" && (empty || atStart)) {
    e.preventDefault();
    if (empty) { const p = document.createElement("p"); p.innerHTML = "<br>"; b.replaceWith(p); caretIn(p); status("Блок кода убран — Ctrl+Z вернёт", ""); }
    else { preUnwrap(b); status("Блок кода — снова обычный текст", ""); }
    ensureP(); blank(); changed(); return true;
  }
  if (k === "Delete" && empty) {
    e.preventDefault();
    const nx = b.nextElementSibling;
    if (nx) { b.remove(); caretIn(nx); } else { const p = document.createElement("p"); p.innerHTML = "<br>"; b.replaceWith(p); caretIn(p); }
    status("Блок кода убран — Ctrl+Z вернёт", ""); ensureP(); blank(); changed(); return true;
  }
  if (k === "Enter" && !e.shiftKey && atEnd && !empty && /\n\s*$/.test(before.toString() + (before.cloneContents().lastChild && before.cloneContents().lastChild.nodeName === "BR" ? "\n" : ""))) {
    e.preventDefault();                                // пустая последняя строка + Enter — выйти из блока
    while (b.lastChild && (b.lastChild.nodeName === "BR" || (b.lastChild.nodeType === 3 && !b.lastChild.nodeValue.replace(/[\n\u200b]/g, "")))) b.lastChild.remove();
    const last = b.lastChild; if (last && last.nodeType === 3) last.nodeValue = last.nodeValue.replace(/\n+$/, "");
    const p = document.createElement("p"); p.innerHTML = "<br>"; b.after(p); caretIn(p); changed(); return true;
  }
  return false;
}
/* Markdown на лету — сами, через DOM: execCommand в WebKitGTK (Ubuntu) ставил список не туда, а текст оставался рядом */
function shortcut(b, t) {
  let left = t.length;                                // убрать «- » из начала строки
  const tw = document.createTreeWalker(b, NodeFilter.SHOW_TEXT);
  while (left > 0 && tw.nextNode()) { const n = tw.currentNode, k = Math.min(left, n.nodeValue.length); n.nodeValue = n.nodeValue.slice(k); left -= k; }
  const kids = [...b.childNodes].filter(n => !(n.nodeType === 3 && !n.nodeValue) && n.nodeName !== "BR");
  const fill = (el) => { kids.forEach(n => el.appendChild(n)); if (!el.textContent && !el.querySelector("img")) el.appendChild(document.createElement("br")); return el; };
  let target;
  if (b.tagName === "LI") {                           // уже в списке: «[] » — сделать задачей
    if (/\[/.test(t)) { b.classList.add("task"); b.setAttribute("data-done", "0"); }
    target = b;
  } else if (/^#/.test(t)) { target = fill(document.createElement("h" + t.length)); b.replaceWith(target); }
  else if (t === ">") { const q = document.createElement("blockquote"); target = fill(document.createElement("p")); q.appendChild(target); b.replaceWith(q); }
  else {
    const ol = /^1/.test(t), task = /\[/.test(t), li = fill(document.createElement("li"));
    if (task) { li.className = "task"; li.setAttribute("data-done", "0"); }
    const prev = b.previousElementSibling;
    if (prev && prev.tagName === (ol ? "OL" : "UL")) { prev.appendChild(li); b.remove(); }
    else { const list = document.createElement(ol ? "ol" : "ul"); list.appendChild(li); b.replaceWith(list); }
    target = li;
  }
  const rr = document.createRange(), first = (() => { const w = document.createTreeWalker(target, NodeFilter.SHOW_TEXT); return w.nextNode(); })();
  if (first) rr.setStart(first, 0); else rr.setStart(target, 0);
  rr.collapse(true); const sel = getSelection(); sel.removeAllRanges(); sel.addRange(rr);
  blank();
}
function caretIn(el) { if (!el) return; const r = document.createRange(); r.selectNodeContents(el); r.collapse(true); const s = getSelection(); s.removeAllRanges(); s.addRange(r); }
/* выделено несколько строк — пункты и абзацы, которых оно касается (1.2.11: делом или заголовком становился только первый) */
function picked(sel) {
  const s = getSelection(); if (!s || !s.rangeCount || s.isCollapsed) return [];
  const r = s.getRangeAt(0); return [...ED.querySelectorAll(sel)].filter(x => r.intersectsNode(x) && !(r.endOffset === 0 && x.contains(r.endContainer) && !x.contains(r.startContainer)));
}
function pickAll(els) { if (!els.length) return; const r = document.createRange(), s = getSelection(); r.setStart(els[0], 0); r.setEnd(els[els.length - 1], els[els.length - 1].childNodes.length); s.removeAllRanges(); s.addRange(r); }
function makeTasks() {
  const b = block();
  const many = picked(":scope > p, :scope > h1, :scope > h2, :scope > h3, li").filter(x => x.textContent.trim());
  if (many.length > 1) {
    const off = many.every(x => x.tagName === "LI" && x.classList.contains("task")), done = [];
    for (const x of many) {
      let li = x;
      if (x.tagName !== "LI") { li = document.createElement("li"); li.append(...x.childNodes); const p = x.previousElementSibling;
        if (p && p.tagName === "UL" && done.length) { p.appendChild(li); x.remove(); } else { const ul = document.createElement("ul"); ul.appendChild(li); x.replaceWith(ul); } }
      li.classList.toggle("task", !off); if (off) li.removeAttribute("data-done"); else if (!li.hasAttribute("data-done")) li.setAttribute("data-done", "0");
      done.push(li);
    }
    return pickAll(done);
  }
  if (!b || b.tagName !== "LI") document.execCommand("insertUnorderedList");
  const li = block(); if (!li || li.tagName !== "LI") return;
  const list = li.parentNode;
  if (list.tagName === "OL") { const ul = document.createElement("ul"); ul.innerHTML = list.innerHTML; list.replaceWith(ul); }
  const cur = block(); if (cur && cur.tagName === "LI") { const on = cur.classList.contains("task"); cur.classList.toggle("task", !on); if (!on) cur.setAttribute("data-done", "0"); else cur.removeAttribute("data-done"); }
}
/* галочка: щелчок по квадратику слева от задачи; ссылка: Ctrl+щелчок — открыть */
ED.addEventListener("mousedown", (e) => {
  const li = e.target.closest && e.target.closest("li.task");
  if (li && e.clientX - li.getBoundingClientRect().left < 22) {
    e.preventDefault(); li.setAttribute("data-done", li.getAttribute("data-done") === "1" ? "0" : "1"); changed();
  }
});
ED.addEventListener("click", (e) => {
  const a = e.target.closest && e.target.closest("a[href]");
  if (a && (e.ctrlKey || e.metaKey)) { e.preventDefault(); const u = a.getAttribute("href"); if (/^https?:/i.test(u)) host.open(u); }
});

/* Заголовок (владелец 25.11: «выделить текст, нажать H1 — станет крупнее, и так сколько угодно, текст гигантский»).
   Выделение, начатое не внутри заголовка, давало formatBlock ещё раз — заголовок в заголовке, а размер в em растёт с
   каждым. Теперь: уже этот заголовок — снова обычный абзац; в пункте списка — сначала строка выходит из списка;
   вложенные заголовки после команды раскрываются. */
function heading(c) {
  const s = getSelection(), at = (n) => { while (n && n !== ED) { if (n.nodeType === 1 && /^H[1-6]$/.test(n.tagName)) return n; n = n.parentNode; } return null; };
  const h = at(s.anchorNode) || at(s.focusNode), b = block();
  const many = picked(":scope > p, :scope > h1, :scope > h2, :scope > h3, :scope > h4, :scope > h5, :scope > h6, :scope > ul > li, :scope > ol > li").filter(x => x.textContent.trim());
  if (many.length > 1) for (const [k, x] of many.entries()) if (x.tagName === "LI") {      // пункт списка — из списка наружу, список вокруг цел
    const list = x.parentNode, rest = list.cloneNode(false), p = document.createElement("p"), sub = [...x.children].filter(e => /^(UL|OL)$/.test(e.tagName));
    rest.removeAttribute("data-k"); while (x.nextSibling) rest.append(x.nextSibling); p.append(...[...x.childNodes].filter(e => !sub.includes(e))); x.remove();
    list.after(p, ...sub, ...(rest.children.length ? [rest] : [])); if (!list.children.length) list.remove(); many[k] = p;
  }
  if (many.length > 1) {                                // несколько строк — каждая своим заголовком, а не одна общая
    const off = many.every(x => x.tagName === c.toUpperCase());
    return pickAll(many.map(x => { const n = document.createElement(off ? "p" : c); n.append(...x.childNodes); x.replaceWith(n); return n; }));
  }
  if (h && h.tagName === c.toUpperCase()) { document.execCommand("formatBlock", false, "p"); flatHeads(); return; }
  const li = b && b.closest && b.closest("li");
  if (li) document.execCommand(li.parentNode && li.parentNode.tagName === "OL" ? "insertOrderedList" : "insertUnorderedList");
  document.execCommand("formatBlock", false, c);
  flatHeads();
}
function flatHeads() {
  ED.querySelectorAll("h1 h1, h1 h2, h1 h3, h2 h1, h2 h2, h2 h3, h3 h1, h3 h2, h3 h3, li h1, li h2, li h3").forEach(x => {
    if (x.closest("li") && !x.parentElement.closest("h1,h2,h3")) { const p = document.createElement("span"); p.append(...x.childNodes); x.replaceWith(p); return; }
    x.replaceWith(...x.childNodes);
  });
}

/* «Обычный текст» (15.12, владелец: «не хватает кнопки сброса стиля»): выделенное (или строка с курсором) — обычными
   абзацами: заголовки, цитата и код — прочь, жирный, курсив, зачёркнутый, моноширинный — тоже; ссылки, списки, таблицы и
   картинки — на месте (это не стиль, а содержание). Ctrl+\\ — то же (как в Google Документах). Ctrl+Z возвращает. */
function clearStyle() {
  const s = getSelection(); if (!s || !s.rangeCount) return;
  const r = s.getRangeAt(0);
  // курсор в пункте списка или в ячейке (без выделения) — только эта строка, а не весь список или таблица (ревью 1.1.85)
  let cell = s.isCollapsed ? r.startContainer : null;
  while (cell && cell !== ED && !(cell.nodeType === 1 && /^(LI|TD|TH)$/.test(cell.tagName))) cell = cell.parentNode;
  if (cell === ED) cell = null;
  const tops = cell ? [] : [...ED.children].filter(n => !n.classList.contains("dw-diagram") && (s.isCollapsed ? n.contains(r.startContainer) || n === r.startContainer : r.intersectsNode(n)));
  if (!tops.length && !cell) return;
  const touched = (n) => cell ? cell.contains(n) : s.isCollapsed || r.intersectsNode(n);
  const marks = [], heads = [];                // что снять — до перестройки блоков (после неё выделение уже другое)
  for (const t of cell ? [cell] : tops) {
    if (!t.querySelectorAll) continue;
    for (const h of t.querySelectorAll("h1, h2, h3, h4, h5, h6")) if (touched(h)) heads.push(h);   // заголовок в ячейке, в пункте
    for (const x of t.querySelectorAll("strong, b, em, i, s, strike, del, u, code, mark, font, span, sub, sup")) if (touched(x) && !x.closest(".dw-diagram")) marks.push(x);
  }
  const out = [];
  for (const t of tops) {
    if (/^H[1-6]$/.test(t.tagName)) { const p = document.createElement("p"); p.append(...t.childNodes); t.replaceWith(p); out.push(p); }
    else if (t.tagName === "BLOCKQUOTE") { const k = [...t.childNodes]; t.replaceWith(...k); out.push(...k.filter(x => x.nodeType === 1)); }
    else if (t.tagName === "PRE") {
      const p = document.createElement("p");
      t.textContent.replace(/\n$/, "").split("\n").forEach((ln, i) => { if (i) p.appendChild(document.createElement("br")); p.appendChild(document.createTextNode(ln)); });
      t.replaceWith(p); out.push(p);
    } else out.push(t);
  }
  for (const h of heads) if (ED.contains(h)) h.replaceWith(...h.childNodes);
  for (const x of marks) if (ED.contains(x)) x.replaceWith(...x.childNodes);
  if (cell) out.push(cell);
  const first = out.find(x => x.nodeType === 1 && ED.contains(x)), last = [...out].reverse().find(x => x.nodeType === 1 && ED.contains(x));
  if (first && last) { const nr = document.createRange(); nr.setStartBefore(first); nr.setEndAfter(last); s.removeAllRanges(); s.addRange(nr); }
  status("Обычный текст — Ctrl+Z вернёт оформление", "");
}

/* «Выделить цветом» (==…==, №1370): выделенное — в <mark>, внутри уже выделенного — снять */
function markText() {
  const s = getSelection(); if (!s || !s.rangeCount || s.isCollapsed) return;
  const r = s.getRangeAt(0), w = document.createTreeWalker(ED, NodeFilter.SHOW_TEXT), hit = [];
  while (w.nextNode()) { const n = w.currentNode; if (r.intersectsNode(n) && n.nodeValue.trim() && !n.parentElement.closest("pre, code, .pfile, .dw-diagram")) hit.push(n); }
  const on = [...new Set(hit.map(n => n.parentElement.closest("mark")).filter(Boolean))];
  if (on.length) { on.forEach(m => m.replaceWith(...m.childNodes)); return; }
  const { startContainer: a, startOffset: ao, endContainer: z, endOffset: zo } = r, made = [];
  for (let n of hit) {
    if (n === z && zo < n.nodeValue.length) { if (!zo) continue; n.splitText(zo); }
    if (n === a && ao) { if (ao >= n.nodeValue.length) continue; n = n.splitText(ao); }
    const m = document.createElement("mark"); n.replaceWith(m); m.appendChild(n); made.push(m);
  }
  if (made.length) { const nr = document.createRange(); nr.setStartBefore(made[0]); nr.setEndAfter(made[made.length - 1]); s.removeAllRanges(); s.addRange(nr); }
}
async function cmd(c) {
  ED.focus();
  if (/^h[1-3]$/.test(c)) heading(c);
  else if (c === "bold" || c === "italic") document.execCommand(c);
  else if (c === "strike") document.execCommand("strikeThrough");
  else if (c === "ul") document.execCommand("insertUnorderedList");
  else if (c === "ol") document.execCommand("insertOrderedList");
  else if (c === "task") makeTasks();
  else if (c === "mark") markText();
  else if (c === "clear") clearStyle();
  else if (c === "link") {
    const s = getSelection(); const txt = s ? s.toString() : ""; const keep = s && s.rangeCount ? s.getRangeAt(0).cloneRange() : null;
    const u = await host.ask("Адрес ссылки", /^https?:\/\//.test(txt) ? txt : "https://", { ok: "Вставить" }); if (!u || u === "https://") return;
    ED.focus(); if (keep) { s.removeAllRanges(); s.addRange(keep); }              // окно вопроса забрало выделение — вернуть
    if (s && !s.isCollapsed) document.execCommand("createLink", false, u); else insertHtml(aHtml(u));
  } else if (c === "table") insertHtml("<table><thead><tr>" + ("<th>" + tr("Столбец") + "</th>").repeat(2) + "</tr></thead><tbody><tr><td><br></td><td><br></td></tr><tr><td><br></td><td><br></td></tr></tbody></table><p><br></p>");
  else if (c === "image") { host.image(curRange()); return; }
  else if (c === "hr" || c === "quote") {            // 24.10, владелец: «не хватает разделителя-черты» — сами, через DOM (как shortcut)
    ensureP();
    const b = block(); let top = b; while (top && top.parentNode !== ED) top = top.parentNode;
    if (c === "hr") {
      const hr = document.createElement("hr"); let p = document.createElement("p"); p.innerHTML = "<br>";
      if (!top) { ED.appendChild(hr); ED.appendChild(p); }
      else {
        if (top.tagName === "P" && !top.textContent.trim() && !top.querySelector("img")) top.replaceWith(hr); else top.after(hr);
        const nx = hr.nextElementSibling;
        if (nx && nx.tagName === "P" && !nx.textContent.trim() && !nx.querySelector("img")) p = nx; else hr.after(p);
      }
      caretIn(p);
    } else if (b) {
      const q = b.closest("blockquote");
      if (q) { while (q.firstChild) q.parentNode.insertBefore(q.firstChild, q); q.remove(); }
      else { const t = b.tagName === "LI" ? b.parentNode : b; const nq = document.createElement("blockquote"); t.replaceWith(nq); nq.appendChild(t); caretIn(t.tagName === "P" ? t : b); }
    }
  }
  else if (c === "code") {
    const s = getSelection(); const t = s ? s.toString() : ""; const b = block(), pre = b && b.closest("pre");
    if (pre && ED.contains(pre)) { preUnwrap(pre); status("Блок кода — снова обычный текст", ""); }   // №466: «Код» в блоке — убрать блок
    else if (t && !t.includes("\n")) insertHtml("<code>" + esc(t) + "</code>&nbsp;"); else document.execCommand("formatBlock", false, "pre");
  }
  tidy(); changed();
}
/* Chrome/WebKit при правке иногда оставляют <div> вместо <p> и <span style> — приводим к нашему виду */
function headBlocks() {             // заголовок с абзацами, таблицами, списками внутри — блоки наружу, под заголовок
  for (const h of ED.querySelectorAll("h1, h2, h3, h4, h5, h6")) {
    if (h.closest(".dw-diagram") || !h.querySelector("p, div, table, ul, ol, pre, blockquote, h1, h2, h3, h4, h5, h6")) continue;
    const kids = [...h.childNodes], i = kids.findIndex(n => n.nodeType === 1 && /^(P|DIV|TABLE|UL|OL|PRE|BLOCKQUOTE|H[1-6])$/.test(n.tagName));
    if (i < 0) { h.replaceWith(...kids); continue; }                 // блок глубже (в span) — заголовок просто раскрываем
    let at = h, loose = null;
    for (const n of kids.slice(i)) {
      if (n.nodeType === 1 && /^(P|DIV|TABLE|UL|OL|PRE|BLOCKQUOTE|H[1-6])$/.test(n.tagName)) {
        const b = /^(DIV|H[1-6])$/.test(n.tagName) ? Object.assign(document.createElement("p"), { innerHTML: n.innerHTML }) : n;
        at.after(b); at = b; loose = null;
      } else if (n.nodeType === 3 && !n.textContent.trim()) n.remove();
      else { if (!loose) { loose = document.createElement("p"); at.after(loose); at = loose; } loose.appendChild(n); }
    }
    if (!h.textContent.trim() && !h.querySelector("img")) h.remove();
  }
}
/* Уборка не трогает курсор и выделение (1.2.11: после «Жирный» выделение пропадало — второй раз не снять, а набор после
   Ctrl+B выпадал из жирного): узлы переезжают, а не пересобираются из текста, границы выделения ставятся обратно. */
function tidy() {
  const s = getSelection(), on = s && s.rangeCount && ED.contains(s.anchorNode) && ED.contains(s.focusNode), a = on && [s.anchorNode, s.anchorOffset, s.focusNode, s.focusOffset], to = new Map();
  let moved = false;
  const rename = (x, tag) => { const n = document.createElement(tag); n.append(...x.childNodes); x.replaceWith(n); to.set(x, n); moved = true; };
  headBlocks();
  for (const d of ED.querySelectorAll(":scope > div:not(.dw-diagram)")) rename(d, "p");   // схема (padai.js) — своя, не трогать
  for (const p of ED.querySelectorAll(":scope > p")) {          // список или таблица внутри абзаца (так делает Chrome) — наружу; курсор остаётся
    const k = p.firstElementChild;
    if (k && p.childNodes.length === 1 && /^(UL|OL|TABLE|PRE|BLOCKQUOTE|H[1-6])$/.test(k.tagName)) { p.replaceWith(k); to.set(p, k); moved = true; }
  }
  for (const x of ED.querySelectorAll("span[style], font")) if (!x.closest(".dw-diagram")) { to.set(x, x.parentNode); x.replaceWith(...x.childNodes); moved = true; }
  for (const [from, tag] of [["b", "strong"], ["i", "em"], ["strike", "s"]]) for (const x of ED.querySelectorAll(from)) if (!x.closest(".dw-diagram")) rename(x, tag);
  if (!moved || !on) return;
  const at = (n) => { while (to.has(n)) n = to.get(n); return n; }, A = at(a[0]), F = at(a[2]), lim = (n, o) => Math.min(o, n.nodeType === 3 ? n.nodeValue.length : n.childNodes.length);
  if (ED.contains(A) && ED.contains(F)) try { s.setBaseAndExtent(A, lim(A, a[1]), F, lim(F, a[3])); } catch (e) { }
}
return { H, hist, histGo, histReset, histPush, histBtns, changed, ensureP, tail, blank, paint, caretIn, curRange, block, insertHtml, clipImage, pasteClip, pasteOuter,
  pasteText, preUnwrap, makeTasks, heading, clearStyle, markText, cmd, tidy };
}
})();
