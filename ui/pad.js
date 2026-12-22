/* Блокнот у виджета: вкладки, правка «как выглядит», сохранение само (core/pad.py — команды pad_*), правки с других
   устройств — событие pad_changed (sync.py). Окно — ui/app.py (pad_open / pad_hide / pad_toggle). */
const $ = (s) => document.querySelector(s), $$ = (s) => [...document.querySelectorAll(s)];
const Q = dwQuery();
if (Q.get("tw") === "1") document.documentElement.classList.add("tw");
const ED = $("#ed");
const P = { tabs: [], active: "", base: null, dirty: false, saving: false, loaded: false, t: 0, imgCache: {}, edits: 0, openSeq: 0, saveP: null, failed: "", locked: false };

/* ---------- тема и «выезд» ---------- */
// «Тема — каждый день новая» (ui.skin_auto, владелец 29.11: «не меняется текстовый редактор рядом… без этого эффект не
// такой удобный») — блокнот берёт ту же тему дня, что виджет (skins.js dewiarSkinPick), и меняет её утром и вечером сам
let padSkinId = "", padSkinAuto = false;
function skin(id, auto) {
  padSkinId = id || ""; padSkinAuto = auto === true;
  const sk = window.dewiarSkinPick ? dewiarSkinPick(padSkinId, padSkinAuto) : window.dewiarSkin ? dewiarSkin(id) : { id: "brand" };
  document.body.className = document.body.className.replace(/\b(skin-\S+|light|neu|vivid)\b/g, "").trim();
  document.body.classList.add("skin-" + sk.id);
  if (sk.light) document.body.classList.add("light");
  if (sk.neu) document.body.classList.add("neu");
  if (sk.vivid) document.body.classList.add("vivid");
  // окно прозрачное (Mac, &tw=1) — фон только у листа (#wrap), зазор до виджета пустой; иначе — фон окна под цвет листа
  document.documentElement.style.background = Q.get("tw") === "1" ? "transparent"
    : getComputedStyle(document.body).getPropertyValue("--paper").trim() || (sk.light ? "#e7edf6" : "#12131b");
}
skin(Q.get("skin") || "", Q.get("skin_auto") === "1");
setInterval(() => { if (padSkinAuto && window.dewiarSkinAuto && !document.body.classList.contains("skin-" + dewiarSkinAuto())) skin(padSkinId, true); }, 60000);
window.padSide = (side) => { document.body.classList.toggle("side-left", side !== "right"); document.body.classList.toggle("side-right", side === "right"); };
/* окно = лист + зазор до виджета; в зазоре — защёлки (ui/app.py _pad_geom: side, gap, clips [[y, высота]]) */
window.padCfg = (c) => {
  c = c || {}; padSide(c.side || "left");
  const gap = +c.gap || 0, st = document.documentElement.style;
  st.setProperty("--gap-l", (c.side === "right" ? gap : 0) + "px"); st.setProperty("--gap-r", (c.side === "right" ? 0 : gap) + "px");
  $("#clips").innerHTML = (c.clips || []).map(([y, h]) => `<i class="clip" style="top:${y}px;height:${h}px;width:${gap + 10}px"></i>`).join("");
};
try { padCfg(JSON.parse(Q.get("cfg") || "null") || { side: Q.get("side") || "left" }); } catch (e) { padCfg({ side: Q.get("side") || "left" }); }
window.padShown = (side) => { if (side) padSide(side); document.body.classList.remove("snap"); $("#wrap").classList.add("away");
  requestAnimationFrame(() => requestAnimationFrame(() => { $("#wrap").classList.remove("away"); document.body.classList.add("snap"); }));
  setTimeout(() => { if (!document.body.classList.contains("play")) ED.focus(); }, 280); refresh();
  setTimeout(() => { if (window.padSnipTake) padSnipTake(); }, 300); };   // вернулись из «Вырезать с экрана» — вставить вырезанное
window.padClose = async () => { gameStop(); await saveNow(); document.body.classList.remove("snap"); setTimeout(() => $("#wrap").classList.add("away"), 90);
  setTimeout(() => { const a = api(); if (a && a.pad_hide) a.pad_hide(); }, 320); };
$("#b-close").onclick = () => { core.call("settings_save", { patch: { ui: { pad_open: false } } }).catch(() => { }); padClose(); };   // закрыли сами — в следующий раз не открывать
/* ⇄ — лист на другую сторону от виджета; выбор запоминается (ui.pad_side). Владелец 24.10: «раньше был слева — можно
   переключать на одну или другую сторону?» Не помещается с той стороны (виджет у края экрана) — остаётся, где был. */
$("#b-side").onclick = async () => { const a = api(); if (!a || !a.pad_flip) return;
  const before = document.body.classList.contains("side-right") ? "right" : "left";
  try { const s = await a.pad_flip(); if (s === before) { const h = $("#hint"); h.textContent = "С той стороны не хватает места на экране — отодвиньте виджет от края"; setTimeout(() => { if (/места на экране/.test(h.textContent)) h.textContent = ""; }, 6000); }
    core.call("settings_save", { patch: { ui: { pad_side: s } } }).catch(() => { }); } catch (e) { } };

/* ---------- состояние внизу ---------- */
function status(t, cls) { $("#st").textContent = t; $("#foot").className = cls || ""; }

/* ---------- вкладки ---------- */
function drawTabs() {
  const box = $("#tabs");
  box.innerHTML = "";
  for (const t of P.tabs) {
    const el = document.createElement("div");
    el.className = "tab" + (t.name === P.active ? " on" : ""); el.setAttribute("role", "tab"); el.setAttribute("aria-selected", t.name === P.active);
    el.draggable = true; el.dataset.name = t.name; el.title = t.name + " — двойной щелчок: переименовать; перетащите, чтобы переставить";
    el.innerHTML = `<span></span>${t.locked ? '<i class="lk" aria-label="заперта">🔒</i>' : ""}<button class="x" title="Удалить вкладку" aria-label="Удалить вкладку"><svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6 6 18"/></svg></button>`;
    el.querySelector("span").textContent = t.name;
    el.onclick = (e) => { if (!e.target.closest(".x") && t.name !== P.active) openTab(t.name); };
    el.ondblclick = () => t.locked ? lockedSay(t.name) : rename(el, t.name);
    el.querySelector(".x").onclick = (e) => { e.stopPropagation(); t.locked ? lockedSay(t.name) : askDelete(t.name); };
    el.onauxclick = (e) => { if (e.button === 1) (t.locked ? lockedSay(t.name) : askDelete(t.name)); };
    el.ondragstart = (e) => { e.dataTransfer.setData("text/x-pad-tab", t.name); e.dataTransfer.effectAllowed = "move"; };
    el.ondragover = (e) => { if ([...e.dataTransfer.types].includes("text/x-pad-tab")) { e.preventDefault(); el.classList.add("drop"); } };
    el.ondragleave = () => el.classList.remove("drop");
    el.ondrop = (e) => { e.preventDefault(); el.classList.remove("drop"); const from = e.dataTransfer.getData("text/x-pad-tab"); if (!from || from === t.name) return;
      const names = P.tabs.map(x => x.name).filter(n => n !== from); names.splice(names.indexOf(t.name), 0, from);
      P.tabs = names.map(n => P.tabs.find(x => x.name === n)); drawTabs(); core.call("pad_order", { names }).catch(() => {}); };
    box.appendChild(el);
  }
  const on = box.querySelector(".tab.on"); if (on) on.scrollIntoView({ block: "nearest", inline: "nearest" });
  tabsFit();
}
/* Не все вкладки влезли (24.10, владелец: «перед „Щитом“ ещё вкладка, но её не вижу и не понимаю, как на неё промотать…
   может, возле плюсика выпадающий список с вкладками»): край ряда тает там, где есть ещё вкладки, колёсико листает ряд,
   а у «+» появляется «⌄» — список всех вкладок; выбрали — она открылась и видна в ряду. */
function tabsFit() {
  const box = $("#tabs"), over = box.scrollWidth > box.clientWidth + 1;
  box.classList.toggle("more-l", over && box.scrollLeft > 1);
  box.classList.toggle("more-r", over && box.scrollLeft + box.clientWidth < box.scrollWidth - 1);
  $("#b-list").hidden = !over; $("#b-list").title = `Все вкладки (${P.tabs.length})`;
  if (!over) tlOpen(false);
}
function tlOpen(on) {
  const m = $("#tl"); m.classList.toggle("on", on); $("#b-list").classList.toggle("on", on); $("#b-list").setAttribute("aria-expanded", String(on));
  if (!on) return;
  m.innerHTML = "";
  for (const t of P.tabs) {
    const b = document.createElement("button"); b.setAttribute("role", "menuitem"); b.setAttribute("aria-current", String(t.name === P.active));
    b.innerHTML = "<i></i><span></span>"; b.querySelector("span").textContent = t.name; b.title = t.name;
    b.onmousedown = (e) => e.preventDefault();
    b.onclick = () => { tlOpen(false); if (t.name !== P.active) openTab(t.name); else ED.focus(); };
    m.appendChild(b);
  }
  const cur = m.querySelector('[aria-current="true"]'); if (cur) cur.scrollIntoView({ block: "nearest" });
}
$("#b-list").onmousedown = (e) => e.preventDefault();
$("#b-list").onclick = () => tlOpen(!$("#tl").classList.contains("on"));
$("#tl").addEventListener("keydown", (e) => {
  const items = [...$("#tl").querySelectorAll("button")], i = items.indexOf(document.activeElement);
  if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); const n = items[(i + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length]; if (n) n.focus(); }
  if (e.key === "Escape") { e.stopPropagation(); tlOpen(false); $("#b-list").focus(); }
});
document.addEventListener("mousedown", (e) => { if ($("#tl").classList.contains("on") && !e.target.closest("#tl, #b-list")) tlOpen(false); });
$("#tabs").addEventListener("scroll", () => tabsFit(), { passive: true });
$("#tabs").addEventListener("wheel", (e) => {                 // колёсико над вкладками листает их вбок
  const box = $("#tabs"); if (box.scrollWidth <= box.clientWidth + 1 || e.ctrlKey) return;
  const d = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY; if (!d) return;
  e.preventDefault(); box.scrollLeft += d;
}, { passive: false });
try { new ResizeObserver(() => tabsFit()).observe($("#tabs")); } catch (e) { window.addEventListener("resize", () => tabsFit()); }
/* Что писать под листом: правду о синхронизации (№216, 23.10: «блокнот говорит, что синхронизировался с устройствами, а на
   андроиде ни блокнота, ни записей» — телефон был на своём ключе, в синхронизации компьютер был один). -> строка. */
let syncSt = null, syncAt = 0;
async function syncLine() {
  if (Date.now() - syncAt > 60000) { try { syncSt = await core.call("sync_status"); syncAt = Date.now(); } catch (e) { syncSt = null; } }
  const st = syncSt;
  if (!st) return "синхронизируется с вашими устройствами";
  if (!st.available || !st.on) return "только на этом компьютере — синхронизация выключена (студия → «Устройства»)";
  const devs = st.devices || [], phone = devs.some(d => !d.pc);
  if (!devs.length) return "других устройств пока нет — телефон подключается кодом: студия → «Устройства»";
  return phone ? "на телефоне — «Мой день» → «Заметки», с пометкой «Блокнот»" : "синхронизируется с вашими устройствами";
}
async function refresh() {
  try {
    const r = await core.call("pad_tabs");
    P.tabs = r.tabs; if (!P.active || !P.tabs.some(t => t.name === P.active)) P.active = r.active;
    drawTabs();
    if (!P.loaded) await openTab(P.active, true);
  } catch (e) { status("Нет связи с Dewiar — " + e.message, "bad"); }
}
/* GitHub №34: несохранённую правку ничто не затирает. Перед сменой вкладки (и перед перечитыванием после
   переподключения) — сначала записать; не записалось — остаёмся на месте с текстом и ошибкой. Ответ чтения, пришедший
   после того, как человек продолжил печатать или открыл другую вкладку, — выбрасываем. */
function unsaved() {
  return `правка во вкладке «${P.active}» ${P.failed === "lost" ? "— не знаю, сохранилась ли: нет связи с Dewiar" : "не сохранилась"}. Текст на месте; Ctrl+S — повторить`;
}
async function openTab(name, first) {
  if ((P.dirty || P.saveP) && !(await saveNow())) { P.loaded = true; status((name === P.active ? "Не перечитываю: " : "Не переключаю: ") + unsaved(), "bad"); return false; }
  const seq = ++P.openSeq, edits = P.edits;
  try {
    const r = await core.call("pad_read", { name });
    if (seq !== P.openSeq) return false;                                  // уже открывают другую вкладку
    if (P.edits !== edits || P.dirty || P.saveP) {                        // пока читали, человек печатал — его текст важнее
      P.loaded = true; status(`Остаюсь во вкладке «${P.active}» — вы продолжили писать`, "busy"); return false; }
    P.active = r.name; P.base = r.mtime; P.dirty = false; P.failed = ""; P.loaded = true; P.locked = !!r.locked;
    ED.innerHTML = PadMD.md2html(r.text); paint(); drawTabs(); lockShow();
    if (!H.tabs[r.name]) histReset(); else { H.kind = "ext"; histPush(); histBtns(); }   // с диска пришло другое — тоже шаг
    status(P.locked ? lockLine() : `${P.tabs.length > 1 ? `«${r.name}» · сохраняется` : "Сохраняется"} само · ${await syncLine()}`);
    if (!first) ED.focus();
    return true;
  } catch (e) { if (seq === P.openSeq) { status(e.message, "bad"); P.loaded = true; } return false; }
}
$("#b-new").onclick = () => newTab();
async function newTab() {
  if (!(await saveNow())) return status("Новую вкладку не открываю: " + unsaved(), "bad");
  try { const r = await core.call("pad_new", {}); P.tabs = r.tabs; P.active = r.created; drawTabs(); await openTab(r.created, true); ED.focus(); const el = $(`.tab.on`); if (el) rename(el, r.created); }
  catch (e) { status(e.message, "bad"); }
}
function rename(el, name) {
  const sp = el.querySelector("span"); const inp = document.createElement("input"); inp.value = name; sp.replaceWith(inp); inp.focus(); inp.select();
  let done = false;
  const fin = async (ok) => { if (done) return; done = true; const to = inp.value.trim();
    if (ok && to && to !== name) { try { await saveNow(); const r = await core.call("pad_rename", { name, to }); P.tabs = r.tabs;
        const nn = r.tabs.find(t => t.name === to.replace(/[\\/:*?"<>|#\[\]^]/g, " ").replace(/\s+/g, " ").trim().slice(0, 60))?.name || (P.active === name ? r.active : "");
        // GitHub №27 (29.10): история «назад/вперёд» хранится по названию вкладки — переносим её на новое название
        if (nn && nn !== name && H.tabs[name]) { H.tabs[nn] = H.tabs[name]; delete H.tabs[name]; }
        if (P.active === name) P.active = nn || r.active; }
      catch (e) { status(e.message, "bad"); } }
    drawTabs(); };
  inp.onkeydown = (e) => { if (e.key === "Enter") fin(true); if (e.key === "Escape") fin(false); e.stopPropagation(); };
  inp.onblur = () => fin(true);
}
let askFn = null;
function askDelete(name) {
  $("#ask-t").textContent = P.tabs.length > 1 ? `Удалить вкладку «${name}»? Она уйдёт в корзину Dewiar.` : `Очистить «${name}»? Последнюю вкладку не удаляю.`;
  $("#ask").classList.add("on"); $("#ask-yes").focus();
  askFn = async () => { $("#ask").classList.remove("on");
    try { const r = await core.call("pad_delete", { name }); P.tabs = r.tabs;
      if (P.active === name) { clearTimeout(P.t); P.dirty = false; P.failed = ""; }   // правка удалённой вкладки ушла вместе с ней
      if (P.active === name || !P.tabs.some(t => t.name === P.active)) { P.loaded = false; P.active = r.active; } drawTabs();
      if (!P.loaded || P.active !== name) await openTab(P.active, true); } catch (e) { status(e.message, "bad"); } };
}
$("#ask-yes").onclick = () => askFn && askFn();
$("#ask-no").onclick = () => $("#ask").classList.remove("on");

/* ---------- замок (05.11, владелец: «информация настолько важная, что переживаю — не сотру ли случайно») ----------
   🔒 на панели — запереть / открыть вкладку одним нажатием (core/pad.py lock; «locked: true» в шапке файла уходит
   синхронизацией). Запертую нельзя ни править, ни переименовать, ни удалить — ни здесь, ни голосом, ни с телефона. */
const lockLine = () => `«${P.active}» заперта — правка и удаление выключены. Открыть — 🔒 вверху`;
function lockedSay(name) { status(`«${name}» заперта — сначала откройте замок 🔒`, "bad"); const b = $("#b-lock"); if (b && name === P.active) b.focus(); }
function lockShow() {
  ED.contentEditable = P.locked ? "false" : "true";
  document.body.classList.toggle("locked", P.locked);
  const b = $("#b-lock"); b.classList.toggle("on", P.locked); b.setAttribute("aria-pressed", String(P.locked));
  b.title = P.locked ? "Заперта — нажмите, чтобы открыть замок" : "Запереть вкладку: не изменить и не удалить случайно";
  b.setAttribute("aria-label", P.locked ? "Открыть замок вкладки" : "Запереть вкладку");
  const t = P.tabs.find(x => x.name === P.active); if (t && !!t.locked !== P.locked) { t.locked = P.locked; drawTabs(); }
}
$("#b-lock").onclick = async () => {
  if (!P.active) return;
  if (!P.locked && !(await saveNow())) return status("Не запираю: " + unsaved(), "bad");
  try { const r = await core.call("pad_lock", { name: P.active, on: !P.locked }); P.locked = !!r.locked; P.base = r.mtime; lockShow();
    status(P.locked ? lockLine() : "Замок открыт — можно править · " + await syncLine()); }
  catch (e) { status(e.message, "bad"); }
};

/* ---------- сохранение ---------- */
function changed() {
  if (P.locked) { status(lockLine(), "bad"); openTab(P.active, true); return; }   // вставка, вырезанное с экрана — не в запертую
  histPush(); P.edits++; later(); }
function later() { P.dirty = true; clearTimeout(P.t); P.t = setTimeout(saveNow, 700); status("Сохраняю…", "busy"); }

/* ---------- шаг назад и шаг вперёд (25.10, владелец: «удалил часть текста, захватил лишнее, жал Ctrl+Z — не
   возвращается… фактически потерял важную информацию»). Своя история листа: Markdown на лету, уборка tidy() и
   ensureP() меняют страницу кодом — у WebKit от этого рвётся встроенная отмена. Здесь каждое изменение — снимок
   (HTML без самих картинок — они берутся снова по data-src — и место курсора); набор подряд склеивается в один шаг до
   паузы или пробела, удаление выделенного, вставка, оформление, ИИ-правка — всегда отдельный шаг. Ctrl+Z — назад,
   Ctrl+Shift+Z и Ctrl+Y — вперёд, и кнопки ↶ ↷ на панели. У каждой вкладки — своя история (до 300 шагов). ---------- */
const H = { tabs: {}, kind: "", restoring: false };
const hist = () => (H.tabs[P.active] = H.tabs[P.active] || { s: [], i: -1, at: 0, kind: "" });
function histSnap() {
  const c = ED.cloneNode(true);
  c.querySelectorAll("img[data-src]").forEach(i => i.removeAttribute("src"));
  c.querySelectorAll("img.sel, .dw-diagram.sel").forEach(i => i.classList.remove("sel"));
  let caret = -1;
  const sel = getSelection();
  if (sel.rangeCount && ED.contains(sel.anchorNode)) { const r = sel.getRangeAt(0).cloneRange(); const pre = document.createRange(); pre.selectNodeContents(ED); pre.setEnd(r.endContainer, r.endOffset); caret = pre.toString().length; }
  return { html: c.innerHTML, caret };
}
function histReset() { const h = H.tabs[P.active] = { s: [], i: -1, at: 0, kind: "" }; h.s.push(histSnap()); h.i = 0; histBtns(); }
function histPush() {
  if (H.restoring || !P.active) return;
  const h = hist(), now = performance.now(), snap = histSnap(), kind = H.kind || "edit";
  H.kind = "";
  if (h.i >= 0 && h.s[h.i].html === snap.html) { h.s[h.i].caret = snap.caret; return; }
  const glue = h.i > 0 && h.i === h.s.length - 1 && kind === h.kind && (kind === "type" || kind === "del1") && now - h.at < 1500;
  if (glue) h.s[h.i] = snap;
  else { h.s.length = h.i + 1; h.s.push(snap); if (h.s.length > 300) h.s.shift(); h.i = h.s.length - 1; }
  h.at = now; h.kind = kind; histBtns();
}
function histGo(d) {
  if (P.locked) { lockedSay(P.active); return false; }
  const h = hist(), j = h.i + d;
  if (j < 0 || j >= h.s.length) { status(d < 0 ? "Назад больше некуда" : "Вперёд больше некуда", ""); return false; }
  h.i = j; h.kind = ""; const s = h.s[j];
  H.restoring = true;
  try {
    ED.innerHTML = s.html; paint(); imgSel(null);
    if (s.caret >= 0) {                                   // курсор — туда, где он был
      let left = s.caret, node = null, off = 0; const w = document.createTreeWalker(ED, NodeFilter.SHOW_TEXT);
      while (w.nextNode()) { const n = w.currentNode; if (left <= n.nodeValue.length) { node = n; off = left; break; } left -= n.nodeValue.length; }
      const r = document.createRange(); if (node) r.setStart(node, off); else { r.selectNodeContents(ED); r.collapse(false); }
      r.collapse(true); const sel = getSelection(); sel.removeAllRanges(); sel.addRange(r);
      const el = node && node.parentElement; if (el && el.scrollIntoView) el.scrollIntoView({ block: "nearest" });
    }
  } finally { H.restoring = false; }
  P.edits++; P.dirty = true; clearTimeout(P.t); P.t = setTimeout(saveNow, 700);
  status(d < 0 ? "Шаг назад" : "Шаг вперёд", ""); histBtns();
  return true;
}
function histBtns() {
  const h = H.tabs[P.active], u = $("#b-undo"), r = $("#b-redo"); if (!u || !r) return;
  u.disabled = !h || h.i <= 0; r.disabled = !h || h.i >= h.s.length - 1;
}
ED.addEventListener("beforeinput", (e) => {
  const t = e.inputType || "";
  if (t === "historyUndo" || t === "historyRedo") { e.preventDefault(); histGo(t === "historyUndo" ? -1 : 1); return; }   // меню «Правка» и т. п.
  const sel = getSelection(), one = sel && sel.isCollapsed;
  H.kind = t === "insertText" && one && !/\s/.test(e.data || "") ? "type" : /^delete(Content)?(Backward|Forward)$/.test(t) && one ? "del1" : t || "edit";
});
/* Записать лист. -> true, если несохранённого не осталось. Идёт запись — сначала дождаться её (раньше вторую просто
   пропускали, и смена вкладки шла, не дождавшись). Отказ (GitHub №34) — правка остаётся «несохранённой», ошибка видна,
   сами не повторяем: повтор — Ctrl+S или следующая правка; оборвалась связь посреди записи — честно «не знаю,
   сохранилось ли», и запись ещё раз, когда ядро вернётся (hello). */
async function saveNow() {
  clearTimeout(P.t);
  while (P.saveP) await P.saveP;
  if (!P.dirty || !P.active) return !P.dirty;
  const run = (async () => {
    P.saving = true; P.dirty = false;
    const name = P.active, md = PadMD.html2md(ED);
    let ok = false;
    try {
      const r = await core.call("pad_write", { name, text: md, base: P.base });
      P.base = r.mtime; P.failed = ""; ok = true;
      if (r.conflict) { status(`Её правили и на другом устройстве — их вариант сохранён во вкладке «${r.conflict}»`, "busy"); refresh(); }
      else if (!P.dirty) status("Сохранено · " + await syncLine());
    } catch (e) {
      P.dirty = true; P.failed = e && e.lost ? "lost" : "no";
      status(P.failed === "lost" ? "Связь с Dewiar оборвалась во время записи — не знаю, сохранилось ли. Текст на месте: запишу ещё раз, когда связь вернётся (Ctrl+S — сейчас)"
        : `Не сохранилось: ${e && e.message || "ошибка"}. Текст на месте — Ctrl+S или следующая правка повторит запись`, "bad");
    }
    P.saving = false;
    if (ok && P.dirty) later();                    // печатали, пока шла запись, — дописать
  })();
  P.saveP = run;
  try { await run; } finally { if (P.saveP === run) P.saveP = null; }
  return !P.dirty;
}
ED.addEventListener("input", () => { P.lastInput = performance.now(); tidy(); ensureP(); changed(); });
ED.addEventListener("focus", ensureP);
window.addEventListener("beforeunload", () => { if (P.dirty) saveNow(); });
core.on("pad_changed", async (e) => {                 // правка с другого устройства
  if (e.deleted || e.name !== P.active) return refresh();
  if (P.dirty || P.saveP || document.activeElement === ED && Date.now() - lastKey < 4000) return;   // сейчас печатают — их вариант не перетирает
  const name = P.active, edits = P.edits, seq = P.openSeq;
  const r = await core.call("pad_read", { name }).catch(() => null);
  if (P.active !== name || P.edits !== edits || P.openSeq !== seq || P.dirty || P.saveP) return;   // пока читали — печатали или сменили вкладку
  if (r && r.mtime !== P.base) { P.base = r.mtime; ED.innerHTML = PadMD.md2html(r.text); paint(); H.kind = "ext"; histPush();
    const was = P.locked; P.locked = !!r.locked; lockShow();
    status(was !== P.locked ? (P.locked ? "Заперта на другом устройстве — " + lockLine() : "Замок открыт на другом устройстве") : "Обновлено с другого устройства"); }
});
core.on("hello", (d) => { try { const u = (d && d.settings && d.settings.ui) || {}; if (u.skin || u.skin_auto) skin(u.skin, u.skin_auto === true); textSize(u.pad_text, true); colorScheme(u.pad_colors, true); gamesOn((d.settings || {}).features); } catch (e) { }
  // ядро перезапустилось — перечитать; и если первое чтение не удалось (окно застало прежнее ядро на выходе — обновление
  // 08.12: Пульт оставался пустым с «Нет связи с Dewiar», хотя новое ядро уже работало)
  P.loaded = false; refresh(); });
core.on("settings", (e) => { try { const st = (e && e.settings) || e || {}, u = st.ui || {}; if (u.skin || "skin_auto" in u) skin(u.skin || padSkinId, u.skin_auto === true); textSize(u.pad_text, true); colorScheme(u.pad_colors, true); gamesOn(st.features); } catch (x) { } });   // тему сменили в студии        // ядро перезапустилось — перечитать

/* ---------- картинки ---------- */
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
function paint() {
  ensureP();
  for (const img of ED.querySelectorAll("img[data-src]:not([src])")) {
    const link = img.getAttribute("data-src");
    if (/^https?:/i.test(link)) { img.src = link; continue; }
    if (P.imgCache[link]) { img.src = P.imgCache[link]; continue; }
    core.call("pad_file", { link }).then(r => { P.imgCache[link] = r.url; img.src = r.url; }).catch(() => { img.alt = "картинка не найдена: " + link; });
  }
  if (window.padDiagrams) padDiagrams();                       // схемы Mermaid — картинкой (padai.js, assets/rich.js)
  fileSizes();
}
/* ---------- файлы во вкладке (1.1.92, владелец: «прикреплять архивы прямо внутри редактора… нажимаем и скачиваем») ----------
   Файл лежит рядом с картинками («Заметки/Блокнот/Вложения/»), в тексте — плашка «📎 имя · размер» (PadMD: «📎 [имя](…)»).
   Щелчок — открыть программой системы (исполняемое — только в папке), правая кнопка — меню (17.12: «Открыть», «Показать в
   папке», «Удалить файл»). */
const kb = (n) => n < 1024 ? n + " Б" : n < 1048576 ? Math.round(n / 1024) + " КБ" : (n / 1048576).toFixed(n < 10485760 ? 1 : 0).replace(".", ",") + " МБ";
// файла ещё нет (едет с другого устройства) — спрашиваем снова не чаще раза в 20 с; ошибка — тоже повторим (ревью 1.1.92)
function fileSizes() {
  const now = Date.now(), todo = [...ED.querySelectorAll(".pfile")].filter(x => !x.hasAttribute("data-sz") || (x.classList.contains("far") && now - (+x.getAttribute("data-sz") || 0) > 20000));
  if (!todo.length) return;
  todo.forEach(x => x.setAttribute("data-sz", now));
  core.call("pad_info", { links: todo.map(x => x.getAttribute("data-file")) }).then(r => {
    todo.forEach(x => { const f = (r || {})[x.getAttribute("data-file")];
      x.classList.toggle("far", !f); x.querySelector(".pf-s").textContent = !f ? "ещё не здесь" : kb(f.size);
      x.title = !f ? "Файл ещё едет с другого устройства — появится, когда то будет на связи" : `${f.name} — открыть · правая кнопка — меню: в папке, удалить`; });
  }).catch(() => todo.forEach(x => x.removeAttribute("data-sz")));
}
async function fileOpen(el, folder) {
  try { await core.call("pad_open", { link: el.getAttribute("data-file"), folder: !!folder }); }
  catch (e) { status(String(e.message || e), "bad"); }
}
// двойной щелчок (привычка файлового менеджера) — открыть один раз, а не два (ревью 1.1.92)
ED.addEventListener("click", (e) => { const f = e.target.closest && e.target.closest(".pfile"); if (f) { e.preventDefault(); if (e.detail < 2) fileOpen(f, false); } });
/* 17.12, владелец: «добавил архив — не понимаю, как удалить: правой клавишей сразу открывает папку; у картинок — скачать,
   удалить, во весь экран». Файл — как картинка: правая кнопка — меню «Открыть», «Показать в папке», «Удалить файл» (padai.js,
   PadFile); Delete/Backspace рядом с плашкой — как с любой буквой (плашка — один знак). Сам файл во «Вложениях» остаётся
   до уборки — Ctrl+Z вернёт плашку. */
function fileRemove(el) {
  if (!el || !ED.contains(el)) return false;
  const p = el.closest("p, div:not(#ed), li, td, th");
  el.remove();
  if (p && ED.contains(p) && p.tagName === "P" && !p.textContent.trim() && !p.querySelector("img, .pfile")) { p.innerHTML = "<br>"; caretIn(p); }
  ensureP(); blank(); changed(); status("Файл убран из текста — Ctrl+Z вернёт", "");
  return true;
}
// щелчок ниже последнего блока (пустое поле листа под фото) — курсор в конец, в строку после них
$("#sheet").addEventListener("mousedown", (e) => {
  if (e.button !== 0 || (e.target !== ED && e.target !== $("#sheet"))) return;
  const last = ED.lastElementChild; if (!last || e.clientY <= last.getBoundingClientRect().bottom) return;
  e.preventDefault(); tail();
  const end = ED.lastElementChild; ED.focus({ preventScroll: true }); caretIn(end); if (end.textContent) { const s = getSelection(); s.collapseToEnd(); }
});
window.PadFile = { open: (el) => fileOpen(el, false), folder: (el) => fileOpen(el, true), remove: fileRemove };
/* куда вставить (1.1.93, владелец 16.12: «не понятно, куда вставляется, — должно туда, где стоит курсор»): курсор
   запоминаем, когда открывают выбор файла (кнопка, меню правой кнопки, «Из «Облака Лиры»»), и при броске — точка броска;
   перед вставкой возвращаем его (окно выбора файла и долгая загрузка уводят фокус из листа) */
let fileAt = null;
function curRange() { const s = getSelection(); if (!s || !s.rangeCount) return null; const r = s.getRangeAt(0); return ED.contains(r.commonAncestorContainer) ? r.cloneRange() : null; }
function here() {
  const r = fileAt; fileAt = null;
  ED.focus({ preventScroll: true });
  if (r && ED.contains(r.commonAncestorContainer)) { const s = getSelection(); s.removeAllRanges(); r.collapse(false); s.addRange(r); }
  else if (!curRange()) { const s = getSelection(), e = document.createRange(); e.selectNodeContents(ED); e.collapse(false); s.removeAllRanges(); s.addRange(e); }
}
function pickFile(r) { fileAt = r || curRange(); $("#file").click(); }
/* «Из «Облака Лиры»»: список файлов облака, что уже здесь, с поиском; выбранный — копией во «Вложения» вкладки */
const KIND_L = { pdf: "PDF", doc: "DOC", sheet: "XLS", slides: "PPT", image: "IMG", text: "TXT", archive: "ZIP", audio: "AUDIO" };
async function pickCloud(r, x, y) {
  fileAt = r || curRange();
  let box = $("#cldp");
  if (!box) {
    box = document.createElement("div"); box.id = "cldp"; box.setAttribute("role", "dialog"); box.setAttribute("aria-label", "Из «Облака Лиры»");
    box.innerHTML = `<div class="cph"><b>Из «Облака Лиры»</b><button class="cpx" type="button" aria-label="Закрыть">✕</button></div>
      <input class="cpq" type="search" placeholder="Найти файл…" aria-label="Найти файл"><div class="cpl" role="listbox"></div><small class="cpf"></small>`;
    document.body.appendChild(box);
    box.querySelector(".cpx").onclick = () => { box.hidden = true; };
    box.querySelector(".cpq").oninput = () => cloudDraw();
    box.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.preventDefault(); box.hidden = true; ED.focus(); } });
    box.querySelector(".cpl").addEventListener("click", async (e) => {
      const b = e.target.closest("[data-f]"); if (!b) return;
      box.hidden = true; const f = b.dataset.f;
      status(`Кладу «${f}» из «Облака Лиры»…`, "busy");
      try {
        const r2 = await core.call("pad_attach_cloud", { name: P.active, file: f });
        if (r2.image) { const link = r2.line.match(/\]\(([^)]+)\)/)[1]; here(); insertHtml(`<p><img alt="" data-src="${link.replace(/"/g, "&quot;")}"></p><p><br></p>`); paint(); }
        else { here(); insertHtml(PadMD.md2html(r2.line) + "<p><br></p>"); fileSizes(); }
        changed(); status(`«${f}» — во вкладке`, "");
      } catch (er) { status(String(er.message || er), "bad"); }
    });
    document.addEventListener("mousedown", (e) => { if (!box.hidden && !box.contains(e.target)) box.hidden = true; });
  }
  box.hidden = false; box.querySelector(".cpq").value = "";
  box.style.left = Math.max(8, Math.min(x || 60, innerWidth - 340)) + "px"; box.style.top = Math.max(8, Math.min(y || 80, innerHeight - 380)) + "px";
  box.querySelector(".cpl").innerHTML = `<p class="cpe">Открываю облако…</p>`;
  try { box._list = await core.call("pad_cloud_list", {}); } catch (e) { box._list = []; }
  cloudDraw(); setTimeout(() => box.querySelector(".cpq").focus(), 30);
}
function cloudDraw() {
  const box = $("#cldp"); if (!box) return;
  const q = box.querySelector(".cpq").value.trim().toLowerCase(), l = (box._list || []).filter(f => !q || f.name.toLowerCase().includes(q));
  box.querySelector(".cpl").innerHTML = l.length ? l.map(f => `<button type="button" role="option" data-f="${f.name.replace(/"/g, "&quot;")}" class="k-${f.kind}"><i>${KIND_L[f.kind] || "FILE"}</i><span>${f.name.replace(/</g, "&lt;")}</span><small>${kb(f.size)}</small></button>`).join("")
    : `<p class="cpe">${(box._list || []).length ? "Ничего не нашлось" : "В «Облаке Лиры» пока пусто — положите файл в «Мои файлы», и он появится здесь и на всех устройствах."}</p>`;
  box.querySelector(".cpf").textContent = (box._list || []).length ? "Файл встанет туда, где курсор, — копией во вкладке" : "";
}
window.PadFiles = { pick: pickFile, cloud: pickCloud,
  // пути от окна (Linux): бросили на лист, а страница файла не получила — кладём сюда; уже положила сама — ничего
  native: (paths) => { if (!edDrop && Date.now() - edDone < 3000) return true; if (Date.now() - edDrop > 3000) return false; edDrop = 0; edDone = Date.now(); addPaths(paths); return true; } };
const fileB64 = (f) => new Promise((ok, bad) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = bad; r.readAsDataURL(f); });
async function addFiles(files) {
  const list = [...files].filter(Boolean), pics = list.filter(f => /^image\//.test(f.type)), rest = list.filter(f => !/^image\//.test(f.type));
  if (pics.length) await addImages(pics);
  for (const f of rest) {
    if (f.size > 20 * 1048576) { status(`«${f.name}» больше 20 МБ — такой лучше положить в «Облако Лиры»`, "bad"); continue; }
    status(`Кладу «${f.name}»…`, "busy");
    try {
      const r = await core.call("pad_attach", { name: P.active, filename: f.name || "файл", b64: await fileB64(f) });
      here(); insertHtml(PadMD.md2html(r.line) + "<p><br></p>");
      fileSizes(); changed(); status(`Файл «${f.name}» во вкладке — щелчок по нему откроет`, "");
    } catch (e) { status(`«${f.name}» не лёг: ${e.message}`, "bad"); }
  }
}
window.padAfterAi = () => { paint(); tidy(); changed(); };     // ИИ-правка вставила текст (padai.js)
/* несколько картинок сразу (1.1.92, владелец: «изображения удобно кучей вставлять, маленькими миниатюрами») — одним рядом
   миниатюр (PadMD: картинки одной строкой), по щелчку — крупно; одна — во всю ширину, как раньше */
async function addImages(files) {
  const got = [];
  for (const f of files) {
    if (!/^image\//.test(f.type)) continue;
    status(files.length > 1 ? `Кладу картинки… ${got.length + 1} из ${files.length}` : "Кладу картинку…", "busy");
    try {
      const b64 = await fileB64(f);                 // не прочиталась одна — остальные всё равно лягут (ревью 1.1.92)
      const name = f.name && f.name !== "image.png" ? f.name : "Снимок " + new Date().toLocaleString("ru-RU").replace(/[:/]/g, "-").replace(",", "") + ".png";
      const r = await core.call("pad_attach", { name: P.active, filename: name, b64 });
      const link = r.line.match(/\]\(([^)]+)\)/)[1];
      P.imgCache[link] = b64;
      got.push(link);
    } catch (e) { status("Картинка не легла: " + e.message, "bad"); }
  }
  if (!got.length) return;
  const tag = (l) => `<img alt="" data-src="${l.replace(/"/g, "&quot;")}" src="${P.imgCache[l]}">`;
  here(); insertHtml(got.length > 1 ? `<p class="pgal">${got.map(tag).join(" ")}</p><p><br></p>` : `<p>${tag(got[0])}</p><p><br></p>`);
  const im = [...ED.querySelectorAll("img[data-src]")].find(i => i.getAttribute("data-src") === got[got.length - 1]);
  if (im) lastImg = { img: im, t: performance.now() };
  if (got.length > 1) status(`Картинок: ${got.length} — рядом миниатюр, щелчок по любой откроет крупно`, "");
  changed();
}
$("#file").onchange = (e) => { addFiles([...e.target.files]); e.target.value = ""; };

/* ---------- вставка: картинки, таблицы, ссылки, Markdown ---------- */
function insertHtml(html) { ED.focus(); document.execCommand("insertHTML", false, html); }
/* 24.10, владелец (Ubuntu): «вставить скриншот из буфера — не работает»: WebKitGTK отдаёт странице при вставке только
   текст, картинки нет. Как у виджета (hud: pasteImage) — берём её у окна (Api.clipboard_image: буфер GTK, на Windows —
   Pillow) и кладём как файл. */
async function clipImage() {
  const a = window.pywebview && window.pywebview.api;
  const url = a && a.clipboard_image ? await a.clipboard_image().catch(() => "") : "";
  if (!url) { status("В буфере обмена нет картинки — скопируйте снимок экрана или фото и вставьте ещё раз.", "bad"); return false; }
  const blob = await (await fetch(url)).blob();
  addImages([new File([blob], "image.png", { type: blob.type || "image/png" })]);
  return true;
}
ED.addEventListener("paste", (e) => {
  const dt = e.clipboardData; if (!dt) return;
  const imgs = [...dt.files].filter(f => /^image\//.test(f.type))
    .concat([...(dt.items || [])].filter(x => x.kind === "file" && /^image\//.test(x.type)).map(x => x.getAsFile()).filter(Boolean));
  if (imgs.length) { e.preventDefault(); fileAt = curRange(); addFiles(dt.files.length ? [...dt.files] : imgs); return; }
  if (dt.files.length) { e.preventDefault(); fileAt = curRange(); addFiles([...dt.files]); return; }       // скопированный в файловом менеджере файл (1.1.92)
  const html = dt.getData("text/html"), text = dt.getData("text/plain");
  e.preventDefault();
  if (!text && (!(html && html.trim()) || /^\s*(?:<meta[^>]*>\s*)?<img[^>]*>\s*$/i.test(html))) { clipImage(); return; }   // ни текста — значит, картинка
  pasteText(html, text);
});
/* «Вставить» в меню правой кнопки (12.12, владелец на Mac: «скопировал текст, хотел вставить — в правой клавише нет
   вставки, там только ИИ-функции»): буфер читает окно (Api.clip_read — Windows, Linux, Mac), без окна — браузер;
   дальше — тот же путь, что у Ctrl+V: Markdown и ссылки — в наш вид, нет текста — картинка из буфера. */
async function pasteClip() {
  const a = api();
  let t = null;
  if (a && a.clip_read) { try { t = await a.clip_read(); } catch (e) { t = null; } }
  // окно читает буфер само — к navigator не идём (WebView2 спросил бы разрешение, №1363): нет текста — картинка из буфера
  else { try { t = await navigator.clipboard.readText(); } catch (e) { t = null; } }
  ED.focus({ preventScroll: true });
  if (t) { pasteText("", t); return true; }
  return clipImage();
}
window.PadClip = { paste: pasteClip };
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
  const after = (h) => /<\/(table|pre|ul|ol|blockquote)>$/.test(h) ? h + "<p><br></p>" : h;   // после таблицы и списка — дальше обычной строкой
  // №1558 (22.12): скопировали код — он ложится блоком «Код», а не заголовками из решёток-комментариев (правило общее с
  // «Заметками» и телефоном — rich.js). Из редактора кода приходит и html — смотрим на сам текст; внутри блока — как текст
  const at = getSelection(), inPre = at && at.anchorNode && (at.anchorNode.closest ? at.anchorNode : at.anchorNode.parentElement || ED).closest("pre");
  if (inPre && text) { document.execCommand("insertText", false, text); changed(); return; }
  const code = !/<table|<img/i.test(html || "") && window.DewiarRich && DewiarRich.code && (!/\S/.test(html || "") || DewiarRich.code.lang(text)) ? DewiarRich.code.pasted(text, "") : "";   // статья из браузера с кодом внутри — своим оформлением и ссылками
  if (code) { const h = after(PadMD.md2html(code)); outOfHeading(h); insertHtml(h); changed(); return; }
  if (html && !/^\s*$/.test(html)) { const h = after(PadMD.md2html(PadMD.html2md(html))); outOfHeading(h); insertHtml(h); }      // сайт, Word, таблица — в наш вид, лишнее прочь
  else if (/^\s*https?:\/\/\S+\s*$/.test(text)) {
    const sel = getSelection(); const u = text.trim();
    if (sel && !sel.isCollapsed) document.execCommand("createLink", false, u); else insertHtml(`<a href="${u.replace(/"/g, "%22")}">${u.replace(/</g, "&lt;")}</a>&nbsp;`);
  } else if (/(^|\n)\s*([-*+] |\d+[.)] |#{1,3} |\|.*\||```|> )/.test(text) || /\[[^\]]+\]\(|\*\*/.test(text)) { const h = after(PadMD.md2html(text)); outOfHeading(h); insertHtml(h); }
  else document.execCommand("insertText", false, text);
  changed();
}
/* брошенное (1.1.92–1.1.93): сами файлы — как есть; на Ubuntu файловый менеджер отдаёт только адреса file:// (владелец 16.12:
   «перетягиваю изображения, выделил, тяну — вставляется ссылка только на первое») — пути берёт ядро (pad_attach_path); ни
   того ни другого — следом пути отдаст само окно (ui/app.py _drop_hook → dwNativeDrop → PadFiles.native) */
let edDrop = 0, edDone = 0;
// только text/uri-list (так отдаёт файловый менеджер): текст «file:///…», перетащенный как текст, — не вложение; скрытые — мимо
const dropPaths = (dt) => String((dt && dt.getData && dt.getData("text/uri-list")) || "").split(/\r?\n/).map(u => u.trim())
  .filter(u => /^file:\/\//i.test(u)).map(u => { let p = u.replace(/^file:\/\/(localhost)?/i, ""); try { p = decodeURIComponent(p); } catch (e) { } return /^\/[A-Za-z]:\//.test(p) ? p.slice(1) : p; })
  .filter(p => !/(^|[\/\\])\.[^\/\\]*$/.test(p));
ED.addEventListener("drop", (e) => {
  const dt = e.dataTransfer, f = [...(dt?.files || [])], paths = f.length ? [] : dropPaths(dt), types = [...(dt?.types || [])];
  const outside = f.length || paths.length || types.includes("Files") || types.includes("text/uri-list");
  if (!outside) return;                                       // текст из самого листа — как обычно
  e.preventDefault();
  const at = document.caretRangeFromPoint ? document.caretRangeFromPoint(e.clientX, e.clientY) : null;           // туда, куда бросили (1.1.93)
  fileAt = at && ED.contains(at.commonAncestorContainer) ? at : curRange();
  if (f.length) { edDone = Date.now(); edDrop = 0; addFiles(f); }
  else if (paths.length) { edDone = Date.now(); edDrop = 0; addPaths(paths); }
  else { edDrop = Date.now(); edDone = 0; }                    // новый бросок, путей не видно — ждём их от окна
});
async function addPaths(paths) {
  const pics = [], rest = [];
  for (const p of paths) (/\.(png|jpe?g|webp|gif|bmp)$/i.test(p) ? pics : rest).push(p);
  const got = [];
  for (const p of pics) {
    status(pics.length > 1 ? `Кладу картинки… ${got.length + 1} из ${pics.length}` : "Кладу картинку…", "busy");
    try { const r = await core.call("pad_attach_path", { name: P.active, path: p }); got.push(r.line.match(/\]\(([^)]+)\)/)[1]); }
    catch (e) { status(`«${p.split(/[\\/]/).pop()}» не лёг: ${e.message}`, "bad"); }
  }
  if (got.length) {
    const tag = (l) => `<img alt="" data-src="${l.replace(/"/g, "&quot;")}">`;
    here(); insertHtml(got.length > 1 ? `<p class="pgal">${got.map(tag).join(" ")}</p><p><br></p>` : `<p>${tag(got[0])}</p><p><br></p>`);
    paint(); changed();
    if (got.length > 1) status(`Картинок: ${got.length} — рядом миниатюр, щелчок по любой откроет крупно`, "");
  }
  for (const p of rest) {
    const n = p.split(/[\\/]/).pop();
    status(`Кладу «${n}»…`, "busy");
    try { const r = await core.call("pad_attach_path", { name: P.active, path: p }); here(); insertHtml(PadMD.md2html(r.line) + "<p><br></p>"); fileSizes(); changed(); status(`Файл «${n}» во вкладке — щелчок по нему откроет`, ""); }
    catch (e) { status(`«${n}» не лёг: ${e.message}`, "bad"); }
  }
}

/* ---------- клавиши и Markdown на лету ---------- */
let lastKey = 0;
const block = () => { let n = getSelection().anchorNode; while (n && n !== ED && !(n.nodeType === 1 && /^(P|DIV|H[1-6]|LI|BLOCKQUOTE|PRE)$/.test(n.tagName))) n = n.parentNode; return n === ED ? null : n; };
ED.addEventListener("keydown", (e) => {
  lastKey = Date.now();
  const k = e.key, mod = e.ctrlKey || e.metaKey;
  const si = selImg();
  if (si && (k === "Delete" || k === "Backspace")) { e.preventDefault(); imgRemove(si); return; }
  if (mod && (k === "z" || k === "я" || k === "Z" || k === "Я" || e.code === "KeyZ")) { e.preventDefault(); histGo(e.shiftKey ? 1 : -1); return; }   // своя история (см. histGo)
  if (mod && (k === "y" || k === "н" || e.code === "KeyY")) { e.preventDefault(); histGo(1); return; }
  if (si && !mod && k.length === 1) imgSel(null);
  if (mod && (k === "b" || k === "и")) { e.preventDefault(); cmd("bold"); return; }
  if (mod && (k === "i" || k === "ш")) { e.preventDefault(); cmd("italic"); return; }
  if (mod && (k === "k" || k === "л")) { e.preventDefault(); cmd("link"); return; }
  if (mod && (k === "s" || k === "ы")) { e.preventDefault(); saveNow(); return; }
  if (mod && (k === "\\" || e.code === "Backslash") && !e.altKey) { e.preventDefault(); cmd("clear"); return; }   // как в Google Документах
  if (k === "Tab") { const b = block(); if (b && b.tagName === "LI") { e.preventDefault(); document.execCommand(e.shiftKey ? "outdent" : "indent"); changed(); } else { e.preventDefault(); document.execCommand("insertText", false, "    "); } return; }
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
document.addEventListener("keydown", (e) => {
  document.body.classList.toggle("ctrl", e.ctrlKey || e.metaKey);
  if (e.key === "Escape") { if ($("#tl").classList.contains("on")) tlOpen(false); else if ($("#ask").classList.contains("on")) $("#ask").classList.remove("on"); else padClose(); }
  if ((e.ctrlKey || e.metaKey) && (e.key === "t" || e.key === "е")) { e.preventDefault(); newTab(); }
  if ((e.ctrlKey || e.metaKey) && e.key === "Tab") { e.preventDefault(); const i = P.tabs.findIndex(t => t.name === P.active); const n = P.tabs[(i + (e.shiftKey ? -1 : 1) + P.tabs.length) % P.tabs.length]; if (n) openTab(n.name); }
});
document.addEventListener("keyup", (e) => document.body.classList.toggle("ctrl", e.ctrlKey || e.metaKey));
function caretIn(el) { if (!el) return; const r = document.createRange(); r.selectNodeContents(el); r.collapse(true); const s = getSelection(); s.removeAllRanges(); s.addRange(r); }
function makeTasks() {
  const b = block();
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
  if (a && (e.ctrlKey || e.metaKey)) { e.preventDefault(); const x = api(); const u = a.getAttribute("href"); if (/^https?:/i.test(u)) { if (x && x.open_url) x.open_url(u); else window.open(u, "_blank"); } }
  imgSel(e.target.tagName === "IMG" ? e.target : (e.target.closest && e.target.closest(".dw-diagram")) || null);
});
/* Картинка: щелчок — рамка и «×»; Delete, Backspace или «×» — убрать; Ctrl+Z сразу после вставки — тоже. 24.10, владелец:
   «вставил скриншот из буфера, пробовал убрать Ctrl+Z, пробовал Delete — не получается»: рамка была только видом, а
   клавиши работали с курсором; отмену WebKit теряет, потому что картинка встаёт после загрузки файла. */
let lastImg = null;
/* Схема Mermaid — так же (владелец 27.10: «диаграмму удалить не получается, с трудом каким-то чудом удалил — может,
   как у фото, крестик?»): щелчок — рамка и «×», Delete или Backspace — убрать; двойной щелчок — править, как раньше. */
const selImg = () => ED.querySelector("img.sel, .dw-diagram.sel");
function imgSel(img) {
  ED.querySelectorAll("img.sel, .dw-diagram.sel").forEach(i => { if (i !== img) i.classList.remove("sel"); });
  if (img) img.classList.add("sel");
  imgBtn();
}
function imgBtn() {
  const bar = $("#imgbar"), img = selImg();
  if (!img) { bar.hidden = true; return; }
  const dg = img.classList.contains("dw-diagram");
  $("#imgz").hidden = $("#imgd").hidden = dg;                           // у схемы «крупно» — своя кнопка (rich.js)
  $("#imgx").title = dg ? "Удалить схему (Delete)" : "Удалить картинку (Delete)";
  bar.hidden = false;
  const sh = $("#sheet"), r = img.getBoundingClientRect(), s = sh.getBoundingClientRect(), w = bar.offsetWidth;
  const right = r.right - (dg ? 46 : 8);                                // у схемы справа — её «крупно»
  bar.style.top = (r.top - s.top + sh.scrollTop + 8) + "px";
  bar.style.left = (Math.max(r.left + 4, right - w, s.left + 4) - s.left + sh.scrollLeft) + "px";
}
/* Картинка крупно и «Скачать» (12.12, владелец: «вставил изображение, захотел просмотреть в полный экран — никак; пытался
   скачать — тоже никак, есть только кнопка удаления»): двойной щелчок, «⤢» рядом с «×» или правая кнопка → «Открыть
   крупно» — тот же просмотр, что у схем и картинок студии (DewiarRich.picture), в нём «Скачать». */
const imgName = (img) => {
  let n = ""; try { n = decodeURIComponent(img.getAttribute("data-src") || "").split(/[?#]/)[0].split("/").pop(); } catch (e) { }
  return /\.\w{2,5}$/.test(n) ? n : "Картинка.png";
};
async function imgSave(img) {
  if (!img || !img.src) return;
  const a = api();
  if (/^https?:/i.test(img.src) && a && a.open_url) { a.open_url(img.src); status("Картинка из интернета — открыла её в браузере: сохраните оттуда", ""); return; }
  if (!a || !a.save_file_b64) { const l = document.createElement("a"); l.href = img.src; l.download = imgName(img); l.click(); return; }
  try {
    let b64 = img.src.startsWith("data:") ? img.src.slice(img.src.indexOf(",") + 1) : "";
    if (!b64) {
      const bl = await (await fetch(img.src)).blob();
      b64 = await new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(",")[1] || ""); r.onerror = no; r.readAsDataURL(bl); });
    }
    const path = await a.save_file_b64(b64, imgName(img));
    if (path) status("Картинка сохранена: " + path, "");
  } catch (e) { status("Картинка не сохранилась: " + (e.message || e), "bad"); }
}
/* 12.12, владелец: «открывается внутри блока редактора — это не просмотр во весь экран», «края перестают быть
   закруглёнными, исчезает разделение с виджетом»: картинка — в окне сцены (то же, что «Образы» во весь экран: настоящее
   полноэкранное на всех системах, Api.scene_pic), Пульт остаётся, как был. Без окна (браузер) — просмотр в листе. */
function imgView(img) {
  if (!img || !img.src) return;
  const a = api();
  if (a && a.scene_pic) { a.scene_pic(img.src, imgName(img)).catch(() => { }); return; }
  if (window.DewiarRich) DewiarRich.picture(img.src, { title: imgName(img).replace(/\.\w+$/, ""), save: () => imgSave(img) });
}
window.PadImg = { view: imgView, save: imgSave, remove: (img) => imgRemove(img), select: (img) => imgSel(img) };
$("#imgbar").addEventListener("mousedown", (e) => e.preventDefault());
$("#imgz").onclick = () => imgView(selImg());
$("#imgd").onclick = () => imgSave(selImg());
ED.addEventListener("dblclick", (e) => { if (e.target.tagName === "IMG") { e.preventDefault(); imgView(e.target); } });
function imgRemove(img) {
  if (!img || !ED.contains(img)) return false;
  const p = img.closest("p, div:not(#ed), li, td, th");
  const dg = img.classList.contains("dw-diagram");
  img.remove(); if (lastImg && lastImg.img === img) lastImg = null;
  if (p && p.classList.contains("pgal") && p.querySelectorAll("img").length < 2) p.classList.remove("pgal");   // в ряду осталась одна
  if (p && ED.contains(p) && p.tagName === "P" && !p.textContent.trim() && !p.querySelector("img")) {
    const nx = p.nextElementSibling;
    if (nx && nx.tagName === "P" && !nx.textContent.trim() && !nx.querySelector("img")) { p.remove(); caretIn(nx); }
    else { p.innerHTML = "<br>"; caretIn(p); }
  }
  ensureP(); blank(); imgBtn(); changed(); status(dg ? "Схема убрана — Ctrl+Z вернёт" : "Картинка убрана", "");
  return true;
}
$("#imgx").onclick = () => imgRemove(selImg());
$("#sheet").addEventListener("scroll", () => { if (selImg()) imgBtn(); }, { passive: true });
addEventListener("resize", () => { if (selImg()) imgBtn(); });
ED.addEventListener("mouseover", (e) => { $("#hint").textContent = e.target.closest && e.target.closest("a[href]") ? "Ctrl+щелчок — открыть ссылку" : ""; });

/* Заголовок (владелец 25.11: «выделить текст, нажать H1 — станет крупнее, и так сколько угодно, текст гигантский»).
   Выделение, начатое не внутри заголовка, давало formatBlock ещё раз — заголовок в заголовке, а размер в em растёт с
   каждым. Теперь: уже этот заголовок — снова обычный абзац; в пункте списка — сначала строка выходит из списка;
   вложенные заголовки после команды раскрываются. */
function heading(c) {
  const s = getSelection(), at = (n) => { while (n && n !== ED) { if (n.nodeType === 1 && /^H[1-6]$/.test(n.tagName)) return n; n = n.parentNode; } return null; };
  const h = at(s.anchorNode) || at(s.focusNode), b = block();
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

/* ---------- панель ---------- */
async function cmd(c) {
  ED.focus();
  if (c === "h1" || c === "h2") heading(c);
  else if (c === "bold" || c === "italic") document.execCommand(c);
  else if (c === "strike") document.execCommand("strikeThrough");
  else if (c === "ul") document.execCommand("insertUnorderedList");
  else if (c === "ol") document.execCommand("insertOrderedList");
  else if (c === "task") makeTasks();
  else if (c === "clear") clearStyle();
  else if (c === "link") {
    const s = getSelection(); const txt = s ? s.toString() : ""; const keep = s && s.rangeCount ? s.getRangeAt(0).cloneRange() : null;
    const u = await askText("Адрес ссылки", /^https?:\/\//.test(txt) ? txt : "https://", { ok: "Вставить" }); if (!u || u === "https://") return;
    ED.focus(); if (keep) { s.removeAllRanges(); s.addRange(keep); }              // окно вопроса забрало выделение — вернуть
    if (s && !s.isCollapsed) document.execCommand("createLink", false, u); else insertHtml(`<a href="${u.replace(/"/g, "%22")}">${u.replace(/</g, "&lt;")}</a>&nbsp;`);
  } else if (c === "table") insertHtml("<table><thead><tr><th>Столбец</th><th>Столбец</th></tr></thead><tbody><tr><td><br></td><td><br></td></tr><tr><td><br></td><td><br></td></tr></tbody></table><p><br></p>");
  else if (c === "image") { const b = document.querySelector('.tool[data-c="image"]').getBoundingClientRect();     // 1.1.93: с компьютера или из облака
    if (window.PadInsMenu) window.PadInsMenu(b.left, b.bottom + 6, curRange()); else pickFile(curRange()); return; }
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
    else if (t && !t.includes("\n")) insertHtml(`<code>${t.replace(/</g, "&lt;")}</code>&nbsp;`); else document.execCommand("formatBlock", false, "pre");
  }
  tidy(); changed();
}
$$("#tools .tool[data-c]").forEach(b => { b.onmousedown = (e) => e.preventDefault(); b.onclick = () => cmd(b.dataset.c); });
["#b-undo", "#b-redo"].forEach((id, i) => { const b = $(id); b.onmousedown = (e) => e.preventDefault(); b.onclick = () => { ED.focus(); histGo(i ? 1 : -1); }; });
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
function tidy() {
  headBlocks();
  for (const d of ED.querySelectorAll(":scope > div:not(.dw-diagram)")) {   // схема (padai.js) — своя, не трогать
  const p = document.createElement("p"); p.innerHTML = d.innerHTML; d.replaceWith(p); }
  for (const p of ED.querySelectorAll(":scope > p")) {          // список или таблица внутри абзаца (так делает Chrome) — наружу; курсор остаётся
    const k = p.firstElementChild;
    if (k && p.childNodes.length === 1 && /^(UL|OL|TABLE|PRE|BLOCKQUOTE|H[1-3])$/.test(k.tagName)) p.replaceWith(k);
  }
  for (const s of ED.querySelectorAll("span[style], font")) if (!s.closest(".dw-diagram")) s.replaceWith(...s.childNodes);
  for (const b of ED.querySelectorAll("b")) { if (b.closest(".dw-diagram")) continue; const n = document.createElement("strong"); n.innerHTML = b.innerHTML; b.replaceWith(n); }
  for (const i of ED.querySelectorAll("i")) { if (i.closest(".dw-diagram")) continue; const n = document.createElement("em"); n.innerHTML = i.innerHTML; i.replaceWith(n); }
  for (const s of ED.querySelectorAll("strike")) { if (s.closest(".dw-diagram")) continue; const n = document.createElement("s"); n.innerHTML = s.innerHTML; s.replaceWith(n); }
}

/* ---------- размер текста (22.10): «Aa» на панели — ползунок 80–170 %, Ctrl + колёсико, Ctrl+= / Ctrl+− / Ctrl+0;
   хранится в настройках (ui.pad_text) — одинаковый на этом компьютере после перезапуска ---------- */
let PZ = 1, pzT = 0;
function textSize(v, quiet) {
  const n = Math.round(Math.max(0.8, Math.min(1.7, +v || 1)) * 100) / 100;
  if (quiet && n === PZ) return;
  PZ = n; document.documentElement.style.setProperty("--pz", n);
  $("#sz-r").value = Math.round(n * 100); $("#sz-v").textContent = Math.round(n * 100) + " %";
  $("#sz-r").style.setProperty("--p", ((Math.round(n * 100) - 80) / 90 * 100) + "%");   // заливка дорожки до значения (80–170 %)
  if (!quiet) { clearTimeout(pzT); pzT = setTimeout(() => core.call("settings_save", { patch: { ui: { pad_text: n === 1 ? null : n } } }).catch(() => { }), 400); }
}
/* ---------- цвета текста (25.10, владелец: «выбор темы схемы цветовой… разные схемы под настроение»): палитра рядом с
   размером текста; схема — атрибут data-cs листа, оттенки — в pad.html; хранится в ui.pad_colors ---------- */
const CS = [["ink", "Чернила", "спокойная, по умолчанию"], ["forest", "Лес", "зелёная"], ["sea", "Море", "бирюзовая"],
            ["dusk", "Вечер", "сливовая"], ["editor", "Редактор", "яркая, как в редакторе кода"], ["vivid", "Витраж", "много цветов, по уровням"],
            ["carnival", "Карнавал", "разноцветная"], ["theme", "Как тема", "цвет оформления"], ["plain", "Без цвета", "только чёрное"]];
let CSV = "ink";
const CS_OLD = { monokai: "vivid" };          // 12.12: «Монокай» повторяла «Редактор» — её место заняла «Витраж»
function colorScheme(id, quiet) {
  id = CS_OLD[id] || id;
  const v = CS.some(c => c[0] === id) ? id : "ink";
  if (quiet && v === CSV) return;
  CSV = v; if (v === "ink") ED.removeAttribute("data-cs"); else ED.dataset.cs = v;
  $$("#cs button").forEach(b => b.setAttribute("aria-checked", String(b.dataset.cs === v)));
  if (!quiet) core.call("settings_save", { patch: { ui: { pad_colors: v === "ink" ? null : v } } }).catch(() => { });
}
$("#cs").innerHTML = CS.map(([id, name, note]) => `<button role="menuitemradio" aria-checked="${id === CSV}" data-cs="${id}">`
  + `<b>${name}</b><small><u>Заголовок</u> и <em>главное</em> · ${note}</small>`
  + `<span class="dots"><i style="background:var(--h1c)"></i><i style="background:var(--h2c)"></i><i style="background:var(--h3c, var(--warm))"></i><i style="background:var(--warm)"></i></span></button>`).join("");
const csOpen = (on) => {
  const m = $("#cs"), b = $("#b-cs");
  m.classList.toggle("on", on); b.setAttribute("aria-expanded", String(on)); b.classList.toggle("on", on);
  if (!on) return;
  const r = b.getBoundingClientRect(), w = m.offsetWidth, h = m.offsetHeight;
  m.style.left = Math.max(8, Math.min(innerWidth - w - 8, r.right - w)) + "px";
  m.style.top = (r.bottom + 6 + h < innerHeight ? r.bottom + 6 : Math.max(8, Math.min(innerHeight - h - 8, r.top - h - 6))) + "px";
  (m.querySelector('[aria-checked="true"]') || m.querySelector("button")).focus();
};
$("#b-cs").onmousedown = (e) => e.preventDefault();
$("#b-cs").onclick = () => csOpen(!$("#cs").classList.contains("on"));
$("#cs").onclick = (e) => { const b = e.target.closest("button[data-cs]"); if (b) { colorScheme(b.dataset.cs); csOpen(false); } };
$("#cs").onkeydown = (e) => {
  const bs = [...$$("#cs button")], i = bs.indexOf(document.activeElement);
  if (e.key === "Escape") { e.preventDefault(); csOpen(false); $("#b-cs").focus(); }
  else if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); bs[(i + (e.key === "ArrowDown" ? 1 : bs.length - 1)) % bs.length].focus(); }
};
document.addEventListener("mousedown", (e) => { if ($("#cs").classList.contains("on") && !e.target.closest("#cs, #b-cs")) csOpen(false); });
/* Панель не влезла в строку — размер и цвета второй строкой слева (а не прижатыми вправо): .wrapped */
function toolsWrap() {
  const t = $("#tools"), s = $("#sz"), f = t.querySelector(".tool"); if (!f) return;
  t.classList.remove("wrapped");
  if (getComputedStyle(s).position === "static" && s.offsetTop > f.offsetTop + 6) t.classList.add("wrapped");
}
if (window.ResizeObserver) new ResizeObserver(() => toolsWrap()).observe($("#tools"));
addEventListener("resize", toolsWrap); toolsWrap();
const szOpen = (on) => { $("#sz").classList.toggle("on", on); $("#b-size").classList.toggle("on", on); $("#b-size").setAttribute("aria-expanded", String(on)); };
$("#b-size").onmousedown = (e) => e.preventDefault();
$("#b-size").onclick = () => szOpen(!$("#sz").classList.contains("on"));
$("#sz-r").oninput = () => textSize($("#sz-r").value / 100);
$("#sz-m").onclick = () => textSize(PZ - 0.1);
$("#sz-p").onclick = () => textSize(PZ + 0.1);
$("#sz-v").onclick = () => textSize(1);
document.addEventListener("mousedown", (e) => { if ($("#sz").classList.contains("on") && !e.target.closest("#sz, #b-size, #cs")) szOpen(false); });
$("#sheet").addEventListener("wheel", (e) => { if (!(e.ctrlKey || e.metaKey)) return; e.preventDefault(); textSize(PZ + (e.deltaY < 0 ? 0.05 : -0.05)); }, { passive: false });
document.addEventListener("keydown", (e) => {
  if (!(e.ctrlKey || e.metaKey) || e.altKey) return;
  if (e.key === "=" || e.key === "+") { e.preventDefault(); textSize(PZ + 0.1); }
  else if (e.key === "-" || e.key === "_") { e.preventDefault(); textSize(PZ - 0.1); }
  else if (e.key === "0") { e.preventDefault(); textSize(1); }
}, true);
textSize(1, true);

/* ---------- размер листа (22.10: «как виджет — менять размер»): уголок внизу, дальний от виджета ----------
   Окно меняет размер на лету (Api.pad_resize), отпустили — размер в настройки (ui.pad_w, ui.pad_h при масштабе 100 %).
   Двойной щелчок — как задумано. */
(() => {
  const g = $("#grip"); let rs = null, raf = 0, last = null;
  g.addEventListener("pointerdown", async (ev) => {
    ev.preventDefault(); ev.stopPropagation();
    const a = api(); if (!a || !a.pad_resize) return;
    g.setPointerCapture(ev.pointerId); g.classList.add("on");
    rs = { sx: ev.screenX, sy: ev.screenY, left: document.body.classList.contains("side-left"), size: await a.pad_size() };
  });
  g.addEventListener("pointermove", (ev) => {
    if (!rs || !rs.size) return;
    const dx = ev.screenX - rs.sx;
    last = [Math.round(rs.size[0] + (rs.left ? -dx : dx)), Math.round(rs.size[1] + ev.screenY - rs.sy)];
    if (!raf) raf = requestAnimationFrame(() => { raf = 0; const a = api(); if (a && last) a.pad_resize(last[0], last[1], false); });
  });
  const save = (b) => { if (b) core.call("settings_save", { patch: { ui: { pad_w: b[0], pad_h: b[1] } } }).catch(() => { }); };
  const done = () => {
    if (!rs) return; rs = null; g.classList.remove("on");
    const a = api(); if (!a || !last) { last = null; return; }
    a.pad_resize(last[0], last[1], true).then(save).catch(() => { }); last = null;
  };
  g.addEventListener("pointerup", done); g.addEventListener("pointercancel", done);
  g.addEventListener("dblclick", (ev) => { ev.stopPropagation(); const a = api(); if (a && a.pad_resize) a.pad_resize(0, 0, true).then(save).catch(() => { }); });
})();

/* ---------- потянуть блокнот за пустое место наверху (вкладки, панель) — едет весь Dewiar ----------
   22.10, владелец: «можно всё перетягивать за виджет, но не за окошко блокнота, а интуитивно хочется». Двигаем карточку
   виджета (Api.move_to / на Windows drag_step — окно за курсором), блокнот едет за ней сам (_pad_follow_at). */
(() => {
  let mv = null, raf = 0;
  const free = (t) => !t.closest("button, input, select, a, .tab, [role=tab], #sz, #tl, #ed, #grip");
  for (const el of [$("#top"), $("#tools")]) {
    el.addEventListener("pointerdown", async (ev) => {
      if (ev.button !== 0 || !free(ev.target)) return;
      const a = api(); if (!a || !a.move_to || !a.get_pos) return;
      ev.preventDefault(); el.setPointerCapture(ev.pointerId);
      mv = { el, sx: ev.screenX, sy: ev.screenY, moved: false, pos: null, win: false };
      mv.pos = await a.get_pos("card").catch(() => null);
      if (a.drag_begin && /^Win/.test(navigator.platform)) mv.win = await a.drag_begin("card").catch(() => false);
    });
    el.addEventListener("pointermove", (ev) => {
      if (!mv || mv.el !== el) return;
      const dx = ev.screenX - mv.sx, dy = ev.screenY - mv.sy;
      if (!mv.moved && Math.hypot(dx, dy) > 4) { mv.moved = true; document.body.classList.add("moving"); }
      if (mv.moved && mv.pos && !raf) raf = requestAnimationFrame(() => { raf = 0; const a = api(); if (!a || !mv) return;
        if (mv.win) a.drag_step("card"); else a.move_to("card", mv.pos[0] + dx, mv.pos[1] + dy); });
    });
    const end = () => {
      if (!mv || mv.el !== el) return;
      const d = mv; mv = null; document.body.classList.remove("moving");
      const a = api();
      if (d.moved && a && a.save_pos) a.save_pos("card").then(p => core.call("settings_save", { patch: { ui: { hud_x: p[0], hud_y: p[1] } } })).catch(() => { });
    };
    el.addEventListener("pointerup", end); el.addEventListener("pointercancel", end);
  }
})();

try { document.execCommand("defaultParagraphSeparator", false, "p"); } catch (e) { }   // новый абзац — <p>, а не <div>
/* первое открытие */
const wait = setInterval(() => { if (core.connected) { clearInterval(wait); padShown(Q.get("side")); } }, 120);

/* ---------- «Досуг»: игры в том же листе (24.10, владелец: «людям нравится, как смотрится блокнот, — можно в него игры») ----------
   padMode('play') — полка игр (assets/arcade/shelf.js), выбрали — игра во фрейме; padMode('notes') — снова блокнот.
   Игра во фрейме не уходит со страницы: «Игры» в ней шлют {arcade: 'home'} — показываем полку. Ушли из «Досуга» или
   убрали лист — фрейм пустеет (музыка и игра останавливаются; рекорды игры хранит сама). Кнопка 🎮 — только если
   «Досуг» включён в «Возможностях» (features.games), сам режим открывают кнопка у виджета и «Лира, давай поиграем». */
const ARC = "assets/arcade/";
let GAMES_ON = true;
function gamesOn(f) { GAMES_ON = !(f && f.games === false); $("#b-play").hidden = !GAMES_ON; if (!GAMES_ON && document.body.classList.contains("play")) padMode("notes"); }
function shelfDraw() {
  if (!window.DewiarArcade) return;
  $("#shelf").innerHTML = DewiarArcade.html(ARC) + '<p class="tip">Стрелки или WASD — движение, пробел — действие, P — пауза, M — музыка. Геймпад подключается сам.</p>';
  $$("#shelf .ag").forEach(b => { b.onclick = () => gameOpen(b.dataset.game); });
}
/* «Морской бой» голосом (0.63): открыта игра — ядро знает (game_mark): «бэ пять» станет ходом (событие game -> игре
   {arcade: 'heard'}); игра просит слушать ({arcade: 'listen'} -> ptt) и говорит итог хода ({arcade: 'say'} -> game_say). */
let GAME_CUR = "";
function gameMark(id) { if (GAME_CUR === id) return; GAME_CUR = id; core.call("game_mark", { game: id }).catch(() => { }); }
core.on("game", (e) => { const f = $("#game"); if (e.game && e.game === GAME_CUR && f.contentWindow) f.contentWindow.postMessage({ arcade: "heard", text: e.text || "" }, "*"); });
function gameOpen(id) {
  gameMark(id);
  const f = $("#game"), light = document.body.classList.contains("light");
  f.src = DewiarArcade.url(ARC, id) + (light ? "?light=1" : "");
  $("#play").classList.add("in");
  f.onload = () => { try { f.focus(); f.contentWindow.focus(); const c = f.contentDocument && f.contentDocument.querySelector("canvas"); if (c) c.focus(); } catch (e) { } };
}
function gameStop() { gameMark(""); const f = $("#game"); if (f.getAttribute("src") && f.getAttribute("src") !== "about:blank") f.src = "about:blank"; $("#play").classList.remove("in"); }
window.padMode = (m) => {
  const play = m === "play" && GAMES_ON;
  if (play === document.body.classList.contains("play")) { if (play && $("#play").classList.contains("in")) { gameStop(); shelfDraw(); } return; }
  document.body.classList.toggle("play", play);
  $("#b-play").classList.toggle("on", play);
  if (play) { saveNow(); gameStop(); shelfDraw(); setTimeout(() => { const b = $("#shelf .ag"); if (b) b.focus(); }, 300); }
  else { gameStop(); setTimeout(() => ED.focus(), 120); }
  const a = window.pywebview && window.pywebview.api; if (a && a.pad_mode_mark) a.pad_mode_mark(play ? "play" : "notes");
};
/* игра «во весь экран» (24.10, владелец: «можно ли в играх на компьютере открыть на весь экран?»): лист «Досуг» — на весь
   экран без креплений и зазора, ещё раз (или Esc в игре) — обратно к виджету (Api.pad_full) */
function padFull(on) { document.body.classList.toggle("full", !!on); const a = api(); if (a && a.pad_full) a.pad_full(!!on).catch(() => { }); }
window.addEventListener("message", (e) => { if (!e.data || e.source !== $("#game").contentWindow) return;
  if (e.data.arcade === "home") { if (document.body.classList.contains("full")) padFull(false); gameStop(); shelfDraw(); }
  else if (e.data.arcade === "full") padFull(!!e.data.on);
  else if (e.data.arcade === "listen") core.call("ptt").catch(() => { });
  else if (e.data.arcade === "say" && e.data.text) core.call("game_say", { text: String(e.data.text).slice(0, 400) }).catch(() => { }); });
$("#b-play").onclick = () => padMode("play");
$("#b-notes").onclick = () => padMode("notes");
window.padGame = (id) => { padMode("play"); if (id && window.DewiarArcade && DewiarArcade.find(id) && GAMES_ON) gameOpen(id); };
if (Q.get("mode") === "play") padGame(Q.get("game") || "");

/* ---------- «Вырезать кусок экрана» (идея №83, 03.11) ----------
   Кнопка ✂ на панели (или голосом «вырежи кусок экрана») — окно выделения поверх экрана (ui/snip.html, Api.snip_open);
   лист на это время прячется. Ядро вырезает кусок и кладёт его во «Вложения» (snip_done), событие snip приходит дважды:
   state "image" — вставляем картинку в конец вкладки, state "text" — распознанный текст под ней, в буфер обмена и тост
   «Текст скопирован». Лист открылся позже события — забираем пропущенное сами (snip_take); вставили — snip_ack, иначе
   ядро через полминуты допишет вкладку само. */
const SNIP = { done: {} };
const escH = (t) => String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
function snipBtn() { const a = api(); $("#b-snip").hidden = !(a && a.snip_open); }
window.addEventListener("pywebviewready", snipBtn); setTimeout(snipBtn, 400);
$("#b-snip").onclick = async () => { const a = api(); if (!a || !a.snip_open) return; await saveNow(); a.snip_open("pad"); };
let toastT = 0;
function toast(t, kind, btn) {
  const el = $("#toast"); $("#toast-t").textContent = t; el.className = "on" + (kind ? " " + kind : "");
  const b = $("#toast-b"); b.hidden = !btn; if (btn) { b.textContent = btn.label; b.onclick = btn.fn; }
  clearTimeout(toastT); toastT = setTimeout(() => el.classList.remove("on"), btn ? 14000 : kind === "bad" ? 7000 : 3200);
}
async function snipTab(it) { if (it.tab && it.tab !== P.active && P.tabs.some(t => t.name === it.tab)) await openTab(it.tab); }
async function snipImage(it) {
  const d = SNIP.done[it.id] = SNIP.done[it.id] || {};
  if (d.image) return;
  d.image = true;
  await snipTab(it);
  const m = /\]\(([^)]+)\)/.exec(it.line || ""); if (!m) return;
  ensureP();
  const last = ED.lastElementChild;
  if (last && last.tagName === "P" && !last.textContent.trim() && !last.querySelector("img")) last.remove();   // пустая строка в конце — не копим
  ED.insertAdjacentHTML("beforeend", `<p><img alt="" data-src="${m[1].replace(/"/g, "&quot;")}"></p>`);
  paint(); blank(); changed();
  const im = [...ED.querySelectorAll("img[data-src]")].find(i => i.getAttribute("data-src") === m[1]);
  if (im) im.scrollIntoView({ block: "nearest", behavior: "smooth" });
  status("Вырезано · распознаю текст…", "busy");
  core.call("snip_ack", { id: it.id, stage: "image" }).catch(() => { });
}
async function snipText(it) {
  const d = SNIP.done[it.id] = SNIP.done[it.id] || {};
  if (d.text) return;
  if (!d.image) await snipImage(it);
  d.text = true;
  core.call("snip_ack", { id: it.id, stage: "text" }).catch(() => { });
  if (it.error) {
    const inst = it.install ? { label: "Поставить", fn: ocrInstall } : null;
    toast(it.install ? "Картинка в блокноте, но распознать текст нечем — поставьте распознавание (≈70 МБ, один раз)" : "Текст не распознан: " + it.error, "bad", inst);
    status("Картинка в блокноте; текст не распознан", "bad");
    return;
  }
  const text = String(it.text || "").trim();
  if (!text) { toast("Картинка в блокноте — текста на ней не нашлось"); status("Сохраняется само"); return; }
  const m = /\]\(([^)]+)\)/.exec(it.line || "");
  const im = m && [...ED.querySelectorAll("img[data-src]")].find(i => i.getAttribute("data-src") === m[1]);
  const html = text.split(/\n\s*\n/).map(par => `<p class="snip-new">${par.split("\n").map(escH).join("<br>")}</p>`).join("");
  const host = im ? im.closest("p") || im : null;
  if (host && host.parentNode === ED) host.insertAdjacentHTML("afterend", html); else ED.insertAdjacentHTML("beforeend", html);
  setTimeout(() => ED.querySelectorAll("p.snip-new").forEach(p => { p.classList.remove("snip-new"); if (!p.className) p.removeAttribute("class"); }), 1700);
  changed();
  const a = api(); let ok = false;
  try { ok = a && a.clip_text ? await a.clip_text(text) : false; } catch (e) { }
  if (!ok) try { await navigator.clipboard.writeText(text); ok = true; } catch (e) { }
  toast(ok ? "Текст скопирован" : "Текст в блокноте — скопировать не вышло, выделите его и Ctrl+C", ok ? "" : "bad");
}
async function ocrInstall() {
  $("#toast-b").hidden = true;
  try { const r = await core.call("ocr_install"); toast(r.text, "busy"); } catch (e) { toast(e.message, "bad"); }
}
core.on("ocr_install", (e) => { if (e.state === "busy") status(e.text, "busy"); else { toast(e.text, e.state === "done" ? "" : "bad"); status(e.text, e.state === "done" ? "" : "bad"); } });
core.on("snip", (it) => { if (!P.loaded) return; (it.state === "text" ? snipText(it) : snipImage(it)).catch(() => { }); });
window.padSnipTake = async () => {
  for (let k = 0; k < 20 && !P.loaded; k++) await new Promise(r => setTimeout(r, 150));
  const items = await core.call("snip_take").catch(() => []);
  for (const it of Array.isArray(items) ? items : []) {
    const d = SNIP.done[it.id] = SNIP.done[it.id] || {};
    for (const st of it.acked || []) d[st] = true;            // уже вставлено прежним листом (окно пересоздавали)
    if (it.state === "text") await snipText(it); else await snipImage(it);
  }
};
setTimeout(() => window.padSnipTake(), 900);
