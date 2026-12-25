/* Поиск по студии на «Главной» (30.10, владелец: «Лира у нас большая очень, много настроек и разделов. Может быть на
   „Главной“ добавить такую поисковую форму, чтобы прямо моментально можно было найти любой раздел или настройку? …где-то
   под слепком знаний»).
   Указатель собирается из самой студии — без ручных списков, новые настройки находятся сами:
   • разделы меню (название и подсказка у кнопки);
   • внутри раздела — заголовки, подписи полей, «раскрывашки» (h2/h3/summary/label) — переход к ним с подсветкой;
   • слова, которыми люди ищут (FD_SYN: «письма» → «Почта», «будильник» → «Дела»…);
   • статьи «Вопрос — ответ» (guide.json) — второй строкой;
   • 22.12 (пользователь: «как активировать режим суфлёр? Я не нашёл… столько возможностей, что теряешься»): выключенное в
     «Возможностях» тоже находится — «выключено, включить и открыть», одним нажатием. Поле — вверху меню, из любого раздела;
   • скрытые в «Что показывать» или на «Главной» разделы тоже находятся — с подписью «раздел скрыт — показать?»: нажали —
     раздел снова в меню и открыт (03.11, show.js shShow).
   Ctrl+K (⌘K) — из любого места студии; стрелки и Enter — без мыши; Esc — закрыть. */
const FD = { idx: null, at: 0, hits: [], sel: 0, qa: null };
/* слова людей → [куда, название, слова]: «раздел» или «раздел#селектор» (перейти и подсветить); mail — карточка «Почта» */
const FD_SYN = [
  ["mail#hm-mail", "Последние письма", "почта письма входящие inbox email gmail яндекс почта mail"],
  ["connect#mail-box", "Подключить почту", "почта gmail пароль приложения smtp imap письмо ящик"],
  ["vault", "Пароли и пин-коды", "пароль пароли пин код домофон логин сейф секрет вайфай wifi"],
  ["pay", "Платежи: коммунальные и счета", "оплата оплаты оплатить платеж платежи коммунальные коммуналка квартплата счета счет газ свет вода показания счетчик квитанция"],   // №1585
  ["reminders", "Будильник и напоминания", "будильник напомни напоминание таймер повтор дела"],
  // 30.10 (владелец: «нигде не могу звонки послушать… даже в поиске искал — ничего»)
  ["reminders#r-sound", "Звонок будильника — послушать и выбрать", "звук звуки звонок звонки мелодия мелодии рингтон сигнал послушать прослушать пульс будильник"],
  ["calendar", "Календарь и встречи", "календарь встреча событие дата день расписание"],
  ["calendar#cal-tabs [data-ct=money]", "Деньги: расходы и доходы", "деньги потратил потратила расход расходы трата траты доход доходы бюджет сколько потрачено"],
  ["voice", "Голос и скорость речи", "голос скорость речи быстрее медленнее громкость тембр озвучка"],
  ["ears", "Микрофон и распознавание", "микрофон слух распознавание не слышит имя обращение"],
  ["brain", "Модель ИИ и ключи", "модель мозг llm ключ api openai deepseek claude gpt ollama lm studio облако"],
  ["look", "Тема и оформление", "тема тёмная светлая оформление цвет фон шрифт виджет"],
  ["connect", "Telegram, умный дом, календари", "телеграм telegram бот умный дом алиса яндекс home assistant obsidian календарь ical"],
  ["dw", "Аккаунт dewiar.pro и баланс", "аккаунт вход баланс пополнить знания синхронизация dewiar.pro"],
  ["about", "Версия и обновление", "версия обновление обновить о программе отчёт ошибка"],
  ["home#sn", "Слепок знаний — копия всего", "слепок резервная копия бэкап перенести восстановить новый компьютер"],
  ["features", "Возможности: включить и выключить", "возможности включить выключить функции"],
  ["personas", "Персонажи", "персонаж лира патрик характер имя создать"],
  ["lessons", "Видеоуроки", "уроки видео обучение академия как пользоваться"],
  ["devices", "Устройства и телефон", "телефон устройство подключить код синхронизация android iphone"],
  // вычитание 28.11: разделы «на раз» спрятаны в «Ещё» — находятся словами людей
  ["tricks", "Что я умею — короткие фразы", "что ты умеешь умеешь команды фразы возможности примеры что сказать подсказки"],
  ["soul", "Душа Лиры — автопортрет", "душа характер личность автопортрет кто ты какая ты"],
  ["me", "Что Лира знает обо мне", "обо мне знает про меня факты профиль личное"],
  ["ref", "Пригласить друга — рефералы", "пригласить друга рефералы приглашение ссылка награда бонус"],
  ["kids", "Режим «Для ребёнка»", "ребенок ребёнку дети детский режим сын дочь школьник"],
  ["senior", "Режим «Для старших»", "пожилые старшие бабушка дедушка мама папа крупно лекарства мошенники"],
];
const fdNorm = (s) => String(s || "").toLowerCase().replace(/ё/g, "е").replace(/[«»"“”„()]/g, " ").replace(/\s+/g, " ").trim();
/* слова людей к выключенному (FT, brain.js) — и пока выключено, и когда включено */
const FD_FEAT = { prompter: "суфлёр телесуфлёр подсказки встреча созвон переговоры собеседование zoom телемост шпаргалка", games: "игры досуг поиграть аркады головоломки сказки",
  clients: "клиенты crm црм продажи сделки заказчики", sites: "сайт сайты лендинг страница создать сайт", team: "поручения сотрудники команда работники персонал",
  family: "семья семейный бюджет общие траты", near: "рядом карта где близкие геолокация радар место", meet: "встречи знакомства люди рядом" };
const FD_FILLER = /^(?:как|где|а|и|в|на|мне|ли|есть|это|тут|здесь|можно|хочу|надо|нужно|найти|найди|открыть|открой|включить|включи|выключить|отключить|активировать|активируй|запустить|запусти|настроить|режим|функци[яюи]|раздел|пожалуйста)$/;
const FD_FILL_EN = /^(?:how|to|the|a|an|i|do|can|where|is|find|open|turn|on|off|enable|disable|activate|start|launch|set|up|mode|feature|please|my)$/;
/* грубое русское «по корню»: «письма» ~ «письмо», «пароли» ~ «пароль» — первые 4–5 букв длинного слова */
const fdStem = (w) => w.length >= 6 ? w.slice(0, 5) : w.length >= 4 ? w.slice(0, 4) : w;
function fdNavText(b) { return [...b.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(" ").replace(/\s+/g, " ").trim() || b.textContent.trim(); }
function fdIndex() {
  const cat = typeof PLP !== "undefined" ? PLP.cat : null;
  if (FD.idx && FD.cat === cat && Date.now() - FD.at < 30000) return FD.idx;      // каталог плагинов приходит позже — указатель заново
  const out = [], seen = new Set();
  const tx = (x) => window.dwTx ? dwTx(x || "") : x || "";                 // английский: ищем и по-английски, и по-русски
  const add = (o) => { o.t = tx(o.t); o.s = tx(o.s); if (o.words) o.words += " " + tx(o.words); const k = o.p + "|" + fdNorm(o.t); if (seen.has(k) || !o.t || o.t.length < 3) return; seen.add(k); if (hid.has(o.p)) { o.hid = true; o.w *= 0.85; } out.push(o); };
  const hidBy = (b) => typeof shHiddenBy === "function" ? shHiddenBy(b.dataset.p) : "";
  const navs = $$("nav button[data-p]").filter(b => b.dataset.p !== "home" && ((!b.hidden && !b.classList.contains("nh")) || hidBy(b) === "user"));
  const hid = new Set(navs.filter(b => hidBy(b) === "user").map(b => b.dataset.p));
  const names = {};
  navs.forEach(b => { names[b.dataset.p] = fdNavText(b); });
  names.home = "Главная";
  if (typeof FT !== "undefined") for (const f of FT) {                    // «Возможности»: включённая — своим разделом и словами людей, выключенная — «включить и открыть»
    const off = ftState(f) === "off", page = f.k === "near" || f.k === "meet" ? "close" : f.app && f.app !== "play" ? f.app : "home", t = f.name.split(" — ")[0];
    if (off) add({ k: "feat", f: f.k, p: page, t, s: f.sub, words: FD_FEAT[f.k], w: 3 });
    else add({ k: "syn", p: page, tab: page === "close" ? f.k : "", sel: "", t, s: f.sub, words: FD_FEAT[f.k], w: 2.6 });
  }
  // плагины («Диктофон», «Курсы и цены»): стоит — своя страница, не стоит — она же, с кнопкой «Добавить» (проверяющий 1.2.12)
  if (typeof PLP !== "undefined") for (const p of PLP.cat) if (p.installed || !p.business) add({ k: "plg", id: p.id, p: "plg:" + p.id, t: p.name, s: p.tagline || "", words: (p.words || []).join(" "), off: !p.installed, w: p.installed ? 2.8 : 2.2 });
  navs.forEach(b => add({ k: "sec", p: b.dataset.p, t: names[b.dataset.p], s: b.title || "", w: 3 }));
  for (const [go, t, words] of FD_SYN) {
    const p = go.split("#")[0], real = p === "mail" ? "home" : p;
    if (real !== "home" && !names[real]) continue;                       // раздел скрыт или выключен — не ведём туда
    if (p === "mail" && !(typeof HM !== "undefined" && HM.mail && HM.mail.on)) continue;
    add({ k: "syn", p: real, sel: go.includes("#") ? "#" + go.split("#")[1] : "", t, s: names[real] || "", words, w: 2 });
  }
  navs.forEach(b => {
    const sec = $("#p-" + b.dataset.p); if (!sec) return;
    $$("h2, h3, summary, label", sec).forEach(el => {
      if (el.closest("[hidden]:not(#br-change), dialog, .hm-apps, #hm-today, .dwq-back")) return;   // способы «Мозга» — свёрнуты, но ищутся (1.1.83)
      let t = el.tagName === "LABEL" ? ([...el.childNodes].find(n => n.nodeType === 3 && n.textContent.trim()) || el.querySelector("span") || {}).textContent : el.textContent;
      t = String(t || "").replace(/\s+/g, " ").trim().replace(/[:：]$/, "");
      if (!t || t.length > 70 || /^[\d\s.,:—-]+$/.test(t)) return;
      if (fdNorm(t) === fdNorm(names[b.dataset.p]) || fdNorm(names[b.dataset.p]).startsWith(fdNorm(t))) return;   // «Сейф» в разделе «Сейф паролей» — уже есть сам раздел
      add({ k: "set", p: b.dataset.p, el, t, s: names[b.dataset.p], w: el.tagName === "LABEL" ? 1 : 1.5 });
    });
  });
  FD.idx = out; FD.at = Date.now(); FD.cat = cat;
  return out;
}
function fdScore(o, q, qs) {
  const t = fdNorm(o.t), extra = fdNorm((o.words || "") + " " + o.s);
  let sc = 0;
  if (t === q) sc += 100;
  else if (t.startsWith(q)) sc += 60;
  else if (t.includes(q)) sc += 40;
  const tw = t.split(" "), ew = extra.split(" ");
  let all = true;
  for (const w of qs) {
    const st = fdStem(w);
    if (tw.some(x => x.startsWith(w))) sc += 14;
    else if (tw.some(x => x.startsWith(st))) sc += 10;
    else if (ew.includes(w)) sc += 25;                         // слово из словаря людей ровно такое («звуки», «мелодия»)
    else if (ew.some(x => x.startsWith(st))) sc += 6;
    else all = false;
  }
  if (!all) return 0;                                            // каждое слово запроса где-то должно найтись
  return sc * o.w;
}
async function fdQA() {
  if (FD.qa) return FD.qa;
  try { const a = await core.call("guide"); FD.qa = Array.isArray(a) ? a : []; } catch (e) { FD.qa = []; }
  return FD.qa;
}
function fdMark(t, q) {
  const n = fdNorm(t), i = q ? n.indexOf(q) : -1;
  if (i < 0 || n.length !== t.length) return escH(t);
  return escH(t.slice(0, i)) + "<mark>" + escH(t.slice(i, i + q.length)) + "</mark>" + escH(t.slice(i + q.length));
}
function fdIcon(p) {
  const b = $(`nav button[data-p="${p}"]`), s = b && b.querySelector("svg");
  return s ? s.outerHTML : '<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.4-4.4"/></svg>';
}
async function fdRun() {
  const inp = $("#fd-q"), box = $("#fd-res"); if (!inp || !box) return;
  const raw = inp.value; let q = fdNorm(raw);
  { const c = q.replace(/[?!.,]/g, " ").split(" ").filter(w => w && !FD_FILLER.test(w) && !FD_FILL_EN.test(w)).join(" "); if (c) q = c; }      // «как включить режим суфлёр?» → «суфлёр»
  if (!q) { fdClose(); return; }
  const qs = q.split(" ").filter(Boolean);
  const hits = fdIndex().map(o => [fdScore(o, q, qs), o]).filter(x => x[0] > 0).sort((a, b) => b[0] - a[0]).map(x => x[1]);
  const top = []; const per = {};
  for (const h of hits) {                                        // не больше трёх строк из одного раздела — чтобы видеть разные
    per[h.p] = (per[h.p] || 0) + 1; if (per[h.p] > 3) continue;
    top.push(h); if (top.length >= 7) break;
  }
  const qa = (await fdQA()).map(x => [fdScore({ t: x.title || "", s: x.lead || "", words: (x.keywords || []).concat(x.how || []).join(" "), w: 1 }, q, qs), x]).filter(x => x[0] > 0)
    .sort((a, b) => b[0] - a[0]).slice(0, 2).map(x => ({ k: "qa", p: "qa", id: x[1].id, t: x[1].title, s: "Вопрос — ответ" }));
  if ($("#fd-q").value !== raw) return;                    // пока ждали — набрали дальше
  FD.hits = top.concat(qa); FD.sel = 0; FD.q = raw;
  box.hidden = false; $("#fd-q").setAttribute("aria-expanded", "true"); fdPlace();
  box.innerHTML = FD.hits.length ? FD.hits.map((h, i) => `<button type="button" class="fd-row${i === 0 ? " on" : ""}${h.k === "qa" ? " qa" : h.k === "feat" ? " off" : ""}" role="option" id="fd-o${i}" aria-selected="${i === 0}" data-i="${i}">
      <i class="fd-ic" aria-hidden="true">${h.k === "qa" ? '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M9.6 9.7a2.5 2.5 0 0 1 4.9.6c0 1.7-2.5 1.9-2.5 3.6"/><circle cx="12" cy="16.6" r=".6"/></svg>' : fdIcon(h.p)}</i>
      <span class="fd-t"><b>${fdMark(h.t, q)}</b><small>${h.k === "feat" ? `<em class="fd-hid">выключено — включить и открыть</em> ${escH(h.s)}` : h.k === "plg" && h.off ? `<em class="fd-hid">плагин — добавить?</em> ${escH(h.s)}` : h.hid ? `<em class="fd-hid">раздел скрыт — показать?</em> ${escH(h.k === "sec" ? "" : h.s)}` : escH(h.k === "sec" ? (h.s || "раздел") : h.k === "qa" ? "Вопрос — ответ" : h.s)}</small></span>
      <span class="fd-go" aria-hidden="true">↵</span></button>`).join("")
    + `<p class="fd-foot"><span>↑↓ — выбрать · Enter — открыть · Esc — закрыть</span></p>`
    : `<div class="fd-none"><b>Ничего не нашлось по «${escH(raw.trim())}»</b><span>Попробуйте другое слово — или спросите Лиру, она знает всё о программе.</span>
       <button type="button" class="btn small" id="fd-ask">Спросить Лиру</button></div>`;
  $("#fd-q").setAttribute("aria-activedescendant", FD.hits.length ? "fd-o0" : "");
  $$("#fd-res .fd-row").forEach(b => { b.onmousedown = (e) => e.preventDefault(); b.onclick = () => fdOpen(FD.hits[+b.dataset.i]); });
  if ($("#fd-ask")) { $("#fd-ask").onmousedown = (e) => e.preventDefault(); $("#fd-ask").onclick = () => { const t = raw.trim(); fdClose(true); if (typeof qaAsk === "function") qaAsk(`Где в программе: ${t}?`); }; }
}
/* найденное — под полем, поверх страницы: меню слева узкое и прокручивается само */
function fdPlace() {
  const r = $("#fd-q").closest(".fd-box").getBoundingClientRect(), box = $("#fd-res"), w = Math.min(460, innerWidth - 24);
  box.style.width = w + "px"; box.style.left = Math.max(12, Math.min(r.left, innerWidth - w - 12)) + "px"; box.style.top = (r.bottom + 8) + "px";
}
addEventListener("resize", () => { if ($("#fd-res") && !$("#fd-res").hidden) fdPlace(); });
function fdSel(d) {
  if (!FD.hits.length) return;
  FD.sel = (FD.sel + d + FD.hits.length) % FD.hits.length;
  $$("#fd-res .fd-row").forEach((b, i) => { b.classList.toggle("on", i === FD.sel); b.setAttribute("aria-selected", String(i === FD.sel)); });
  $("#fd-q").setAttribute("aria-activedescendant", "fd-o" + FD.sel);
  const r = $(`#fd-o${FD.sel}`); if (r) r.scrollIntoView({ block: "nearest" });
}
function fdClose(clear) {
  const box = $("#fd-res"); if (box) { box.hidden = true; box.innerHTML = ""; }
  const q = $("#fd-q"); if (q) { q.setAttribute("aria-expanded", "false"); if (clear) q.value = ""; }
  FD.hits = []; FD.q = "";
}
/* открыть найденное: раздел; настройку — с прокруткой к ней и мягкой подсветкой (раскрыть <details>, если она внутри) */
function fdOpen(h) {
  if (!h) return;
  fdClose(true); $("#fd-q").blur();
  if (h.k === "qa") {
    hmGo("qa");
    setTimeout(async () => { if (typeof qaLoad === "function") await qaLoad(); if (typeof qaOpen === "function") qaOpen(h.id); }, 120);
    return;
  }
  if (h.k === "plg") {
    if (!h.off) { plpOpen(h.id); return; }
    hmGo("skills"); plgOpen = h.id; if (!PLG.length) loadPlugins(); setTimeout(() => plgDrawer(h.id), PLG.length ? 60 : 400); return;   // не стоит — его карточка с «Добавить»
  }
  if (h.k === "feat") {                                  // выключено — включаем, ставим в меню и открываем
    const f = FT.find(x => x.k === h.f);
    ftSet(f, "home").then(() => { toast(dwTx(f.app ? `«${h.t}» включено и теперь в меню. Выключить — «Возможности»` : `«${h.t}» включено. Выключить — «Возможности»`), 3600);
      if (h.f === "games") { hmGo("home"); return; } hmGo(h.p); if (h.p === "close") fdTab(h.f); }).catch(e => toast(e.message));
    return;
  }
  if (h.tab) { hmGo(h.p); fdTab(h.tab); return; }
  if (h.hid && typeof shShow === "function") {           // скрытый раздел — снова в меню и открыть
    shShow(h.p);
    const b = $(`nav button[data-p="${h.p}"]`);
    toast(`«${b ? fdNavText(b) : h.t}» снова в меню. Скрыть — «Оформление» → «Что показывать»`, 3200);
  }
  if (h.p !== "home") hmGo(h.p);
  setTimeout(() => {
    let el = h.el || (h.sel && $(h.sel));
    if (!el) return;
    for (let d = el.closest("details"); d; d = d.parentElement && d.parentElement.closest("details")) d.open = true;   // и вложенные (1.1.83)
    if (el.matches("#cal-tabs button")) el.click();
    if (el.closest("#br-change") && typeof brNowShow === "function") {   // «Мозг»: способы подключения и панель своего способа
      BN.open = true; brNowShow();
      const wp = el.closest(".wpanel"), t = wp && !wp.classList.contains("on") && $(`#wz [data-w="${wp.id.slice(2)}"]`); if (t) t.click();
    }
    if (el.tagName === "SUMMARY" && el.parentElement) el.parentElement.open = true;
    const box = el.closest(".prof, .card, .hm-mail, .sn-wrap, details, .f, label") || el;
    box.scrollIntoView({ block: "center", behavior: "smooth" });
    box.classList.remove("fd-hl"); void box.offsetWidth; box.classList.add("fd-hl");
    setTimeout(() => box.classList.remove("fd-hl"), 2200);
    // курсор — только в поле ввода: на флажке или переключателе случайный пробел или стрелка меняли бы настройку
    // (30.10: «Текстовый режим» включился незаметно — голос пропал)
    const TXT = "input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=range]), select, textarea";
    const f = box.matches(TXT) ? box : box.querySelector(TXT);
    if (f && h.k === "set" && el.tagName === "LABEL") setTimeout(() => f.focus({ preventScroll: true }), 350);
  }, h.p === "home" ? 0 : 260);
}
function fdTab(t) { setTimeout(() => { const b = $(`#cl-tabs button[data-t="${t}"]`); if (b && !b.hidden) b.click(); }, 260); }
function fdWire() {
  const q = $("#fd-q"); if (!q || q._fd) return; q._fd = 1;
  let t = 0;
  q.addEventListener("input", () => { clearTimeout(t); t = setTimeout(fdRun, 60); });
  q.addEventListener("focus", () => { FD.at = 0;
    if (typeof PLP !== "undefined" && !PLP.cat.length && typeof plpCatalog === "function") plpCatalog().then(() => { if (PLP.cat.length && document.activeElement === q && q.value.trim()) fdRun(); }); if (q.value.trim()) fdRun(); });
  q.addEventListener("blur", () => setTimeout(() => { if (document.activeElement !== q) fdClose(); }, 120));
  const nav = q.closest("nav"); if (nav) nav.addEventListener("scroll", () => { if (!$("#fd-res").hidden) fdPlace(); }, { passive: true });
  q.addEventListener("keydown", async (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); fdSel(1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); fdSel(-1); }
    else if (e.key === "Enter") { e.preventDefault(); clearTimeout(t); if (FD.q !== q.value) await fdRun();      // Enter сразу за последней буквой — по набранному, а не по прошлому
      if (FD.hits.length) fdOpen(FD.hits[FD.sel]); else if ($("#fd-ask")) $("#fd-ask").click(); }
    else if (e.key === "Escape") { e.preventDefault(); if (q.value) { q.value = ""; fdClose(); } else q.blur(); }
  });
}
document.addEventListener("keydown", (e) => {                   // Ctrl+K / ⌘K — найти из любого места студии
  if (!((e.ctrlKey || e.metaKey) && !e.altKey && (e.key || "").toLowerCase() === "k" || (e.ctrlKey || e.metaKey) && e.code === "KeyK")) return;
  if ($(".dwq-back") || $("dialog[open]")) return;
  e.preventDefault();
  if (document.documentElement.classList.contains("nav-off") && typeof navToggle === "function") navToggle(false);   // меню спрятано — показать: поле в нём
  setTimeout(() => { const q = $("#fd-q"); if (q) { q.scrollIntoView({ block: "nearest" }); q.focus(); q.select(); } }, 30);
});
fdWire();
window.fdWire = fdWire;
