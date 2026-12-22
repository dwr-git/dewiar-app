/* Студия → «Заметки» (отзыв 11.10: «заметки — мозг системы, должны быть под рукой»): все заметки папки ассистента
   (и с телефона), новые сверху; поиск на лету по названию, тексту и папке с подсветкой; заметка открывается для чтения
   (текст, фото, файлы), «Изменить» — правка на месте с автосохранением, фото и файлы: кнопкой, перетаскиванием или
   Ctrl+V. Вложения лежат рядом с заметкой («Вложения/<заметка>/…», core/workspace.py note_attach), в тексте — строка-
   ссылка в конце. Ядро: notes_list, ws_read, ws_write, ws_rename, ws_new_note, ws_delete, note_attach, note_file. */
const NT = { cur: "", list: [], edit: false, doc: null, t: 0, saveT: 0, imgs: {} };
// строка вложений: одна ссылка или несколько подряд (1.1.92 — ряд миниатюр Пульта «![a](Вложения/…) ![b](Вложения/…)»)
const NT_LINK = /^\s*(?:(?:📎\s*)?!?\[[^\]\n]*\]\(Вложения\/[^)\s]+\)\s*)+$/;
const NT_ONE = /(?:📎\s*)?(!?)\[([^\]\n]*)\]\((Вложения\/[^)\s]+)\)/g;
const ntDate = (s) => { const d = new Date(s * 1000), now = new Date();
  return d.toDateString() === now.toDateString() ? "сегодня, " + d.toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" })
    : d.toLocaleDateString("ru-RU", { day: "numeric", month: "short", year: d.getFullYear() === now.getFullYear() ? undefined : "numeric" }); };
function ntMark(t, q) {                                    // подсветить найденные слова (текст экранируется здесь)
  let h = escH(t); for (const w of String(q || "").toLowerCase().split(/\s+/).filter(x => x.length > 1))
    h = h.replace(new RegExp("(" + w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/[её]/g, "[её]") + ")", "gi"), "<mark>$1</mark>");
  return h; }
const ntDir = (path) => path.split("/").slice(0, -1).join("/");
const ntAbs = (path, link) => ntDir(path) + "/" + decodeURIComponent(link);   // ссылка вложения → путь в папке ассистента

/* Шапка заметки «---» / «--» со строками «ключ: значение» (Obsidian, перенос из Google Keep) — как core/workspace.py
   note_front: не показывается, при правке сохраняется как была; метки (tags) и цвет — чипами (28.10, пользователь:
   «source: Google Keep, id: … — это не то»). */
const NT_FRONT = /^\ufeff?(-{2,3})[ \t]*\n((?:[ \t]*(?:[\w\-а-яёА-ЯЁ]+[ \t]*:.*|-[ \t].*|)\n)*?)\1[ \t]*(?:\n|$)/;
const NT_COLORS = { RED: "#e8505b", ORANGE: "#f2994a", YELLOW: "#e2b93b", GREEN: "#3fb27f", TEAL: "#2bb3a8", BLUE: "#4f8cf0", CERULEAN: "#3a7bd5",
  DARK_BLUE: "#3557a8", PURPLE: "#9b6bf2", PINK: "#ee6fae", BROWN: "#a77b5a", GRAY: "#8a93a6", GREY: "#8a93a6" };
function ntFront(text) {
  const m = NT_FRONT.exec(String(text || "")); if (!m || !m[2].trim()) return { raw: "", meta: {}, rest: String(text || "") };
  const meta = {}; let key = "";
  m[2].split("\n").forEach(l => { const li = /^\s*-\s+(.*)/.exec(l); if (li && key) { (meta[key + "[]"] = meta[key + "[]"] || []).push(li[1].trim()); return; }
    const kv = /^\s*([\w\-а-яёА-ЯЁ]+)\s*:\s*(.*)/.exec(l); if (kv) { key = kv[1].toLowerCase(); meta[key] = kv[2].trim(); } });
  let tags = [];
  ["tags", "tag", "labels", "метки"].forEach(k => { tags = tags.concat(meta[k + "[]"] || String(meta[k] || "").replace(/^\[|\]$/g, "").split(/[,;]/)); });
  tags = [...new Set(tags.map(x => String(x).trim().replace(/^["'#]+|["']+$/g, "")).filter(Boolean))];
  const col = /^([A-Za-z_]+)$/.exec(String(meta.color || "").trim()) || /(?:^|\b)(?:colou?r|цвет)\s*:?\s*([A-Za-zА-Яа-яЁё_]+)/i.exec(Object.entries(meta).filter(([, v]) => typeof v === "string").map(([k, v]) => k + ": " + v).join(" "));
  const yes = (v) => /^(true|yes|1|да)$/i.test(String(v || "").trim());
  return { raw: m[0].replace(/\n?$/, "\n"), meta: { tags, color: col && !/^(DEFAULT|NONE|WHITE)$/i.test(col[1]) ? col[1].toUpperCase() : "", source: meta.source || "",
    pinned: yes(meta.pinned), archived: yes(meta.archived), locked: yes(meta.locked) }, rest: String(text).slice(m[0].length) };
}
const ntColor = (c) => NT_COLORS[String(c || "").toUpperCase()] || "";
const ntChips = (tags, source) => (source ? `<i class="nt-chip">${escH(source)}</i>` : "") + (tags || []).map(t => `<i class="nt-chip nt-tag">#${escH(t)}</i>`).join("");

/* текст заметки → {title, date, body, att: [{img, name, link, line}], fm, src}; обратно — ntCompose. Вложениями считаются
   только строки в конце заметки; фото и файл посреди текста — часть текста и остаются на своём месте. src — как было в файле
   до и после текста: что не меняли, возвращается байт в байт (1.2.11). */
const ntCrop = (t) => t.replace(/^(?:[ \t]*\n)+/, "").trimEnd();
function ntParse(path, text) {
  const all = String(text || "").replace(/\r\n/g, "\n"), F = ntFront(all);
  const lines = F.rest.split("\n"), att = [];
  let i = 0, title = path.split("/").pop().replace(/\.md$/, ""), date = "";
  const skip = () => { while (i < lines.length && !lines[i].trim()) i++; };
  skip(); if (/^#\s+/.test(lines[i] || "")) { title = lines[i].replace(/^#\s+/, "").trim() || title; i++; }
  skip(); if (/^\*[^*\n]+\*$/.test((lines[i] || "").trim())) { date = lines[i].trim(); i++; }
  skip();
  let z = lines.length, k = z;                             // с конца: пустые строки и строки-вложения
  while (k > i && (!lines[k - 1].trim() || NT_LINK.test(lines[k - 1]))) { k--; if (lines[k].trim()) z = k; }
  let e = z; while (e > i && !lines[e - 1].trim()) e--;       // конец самого текста
  for (let n = z; n < lines.length; n++) if (NT_LINK.test(lines[n])) for (const m of lines[n].matchAll(NT_ONE)) att.push({ img: !!m[1], name: m[2], link: m[3], line: m[0].trim(), g: n });   // g — своя строка
  const body = lines.slice(i, e).join("\n").trimEnd(), head = all.slice(0, all.length - F.rest.length) + lines.slice(0, i).map(x => x + "\n").join("");
  return { title, date, body, att, fm: F.raw, meta: F.meta,
    src: { title, att: ntAttLines(att).join("\n"), pre: body ? head : null, post: body ? (e < lines.length ? "\n" + lines.slice(e).join("\n") : "") : null } };
}
const ntAttLines = (att) => att.reduce((out, a, k) => { const p = att[k - 1];
  if (p && a.g != null && p.g === a.g) out[out.length - 1] += " " + a.line; else out.push(a.line); return out; }, []);   // ряд — одной строкой
function ntCompose(d) {
  const s = d.src || {}, att = ntAttLines(d.att).join("\n"), body = ntCrop(d.body);
  const pre = body && s.pre != null && s.title === d.title ? s.pre : `${d.fm ? d.fm + "\n" : ""}# ${d.title}\n\n${d.date ? d.date + "\n\n" : ""}`;
  return pre + body + (body && s.post != null && s.att === att ? s.post || "\n" : "\n" + (att ? "\n" + att + "\n" : ""));
}

/* Заметка — как в блокноте (25.10, владелец: «в заметках диаграммы сырые и нет цветовых схем»): полный Markdown
   (PadMD — общий с блокнотом и правкой: заголовки, цитаты, таблицы, код, задачи), схемы Mermaid картинкой (rich.js), ссылки — во внешнем браузере;
   цвета — та же схема, что выбрана в блокноте (ui.pad_colors, классы .nt-body[data-cs] в studio.css). */
/* Ссылки — по готовому дереву, а не регуляркой по разметке (третья рецензия выпуска 5: в блокноте голая ссылка внутри
   уже собранного атрибута выводила из него и давала onerror=…): голые https://… ищутся только в текстовых узлах вне
   <a>, <code>, <pre>, адрес ставится свойством. */
const NT_URL = /(^|[\s(«])(https?:\/\/[^\s<>"]+[^\s<>".,;:!?)»])/g;
function ntRender(text) {
  if (!String(text || "").trim()) return "";
  const tpl = document.createElement("template");
  tpl.innerHTML = PadMD.load(text, DewiarRich.code.ranges(text));          // тот же вид, что в правке; №1558: код без ``` — тоже блоком
  tpl.content.querySelectorAll("a[href]").forEach(a => {
    const h = a.getAttribute("href") || "";
    if (/^https?:/i.test(h)) { a.setAttribute("href", "#"); a.dataset.ext = h; }
  });
  const walk = document.createTreeWalker(tpl.content, NodeFilter.SHOW_TEXT, {
    acceptNode: (n) => n.parentElement && n.parentElement.closest("a, code, pre") ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT });
  const texts = []; for (let n = walk.nextNode(); n; n = walk.nextNode()) if (/https?:\/\//.test(n.nodeValue)) texts.push(n);
  for (const n of texts) {                                // голые ссылки — тоже ссылками
    const frag = document.createDocumentFragment(), s = n.nodeValue; let last = 0;
    s.replace(NT_URL, (m, pre, u, at) => {
      frag.appendChild(document.createTextNode(s.slice(last, at) + pre));
      const a = document.createElement("a"); a.setAttribute("href", "#"); a.dataset.ext = u; a.textContent = u; frag.appendChild(a);
      last = at + m.length; return m;
    });
    frag.appendChild(document.createTextNode(s.slice(last)));
    n.replaceWith(frag);
  }
  // [[Заметка|имя]] из Obsidian — именем, щелчок открывает эту заметку
  const w2 = document.createTreeWalker(tpl.content, NodeFilter.SHOW_TEXT, { acceptNode: (n) => n.nodeValue.includes("[[") && !n.parentElement?.closest("a, code, pre") ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP });
  const wl = []; for (let n = w2.nextNode(); n; n = w2.nextNode()) wl.push(n);
  for (const n of wl) {
    const frag = document.createDocumentFragment(), s = n.nodeValue; let last = 0;
    for (const m of s.matchAll(/\[\[([^\]|\n]+)(?:\|([^\]\n]+))?\]\]/g)) {
      if (s[m.index - 1] === "!") continue;                 // ![[картинка]] — как написана
      const a = document.createElement("a"); a.setAttribute("href", "#"); a.dataset.wl = m[1].split("#")[0].trim(); a.textContent = (m[2] || m[1]).trim();
      frag.append(s.slice(last, m.index), a); last = m.index + m[0].length;
    }
    if (last) { frag.append(s.slice(last)); n.replaceWith(frag); }
  }
  return tpl.innerHTML;
}
/* Правка — как в блокноте Пульта (1.2.11; №1370, №1558: «сырым текстом ставлю, решётка в комментариях превращается в
   заголовок»): заметка правится сразу оформленной, тем же редактором (ui/assets/sheet.js), в файле остаётся обычный Markdown
   (PadMD). Второго редактора — поля с разметкой — больше нет. Кнопки — команды листа (cmd), ↶ ↷ — его история. */
const NT_SVG = (d) => `<svg viewBox="0 0 24 24">${d}</svg>`;
const NT_FMT = [
  ["undo", "Шаг назад (Ctrl+Z)", NT_SVG('<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>')],
  ["redo", "Шаг вперёд (Ctrl+Y)", NT_SVG('<path d="m15 14 5-5-5-5"/><path d="M20 9H9.5a5.5 5.5 0 0 0 0 11H13"/>')], null,
  ["h1", "Заголовок (# пробел)", "<b>H1</b>"], ["h2", "Подзаголовок (## пробел)", "<b>H2</b>"], ["h3", "Малый заголовок (### пробел)", "<b>H3</b>"],
  ["clear", "Обычный текст — снять оформление", "<b>T</b>"], null,
  ["bold", "Жирный (Ctrl+B)", "<b>B</b>"], ["italic", "Курсив (Ctrl+I)", "<i>I</i>"], ["strike", "Зачеркнуть", "<s>S</s>"],
  ["mark", "Выделить цветом", NT_SVG('<path d="M5 19h14"/><path d="M8 15l7-9 3 3-7 9H8z"/>')], null,
  ["ul", "Список (- пробел)", NT_SVG('<circle cx="5" cy="7" r="1"/><circle cx="5" cy="12" r="1"/><circle cx="5" cy="17" r="1"/><path d="M9 7h11M9 12h11M9 17h11"/>')],
  ["ol", "Нумерованный список (1. пробел)", NT_SVG('<path d="M4 6h2v4M4 10h3M4 14h3l-3 4h3M10 7h10M10 12h10M10 17h10"/>')],
  ["task", "Дела с галочками ([] пробел)", NT_SVG('<rect x="3.5" y="4.5" width="6" height="6" rx="1.5"/><path d="m5 7.5 1.2 1.2L8.5 6M3.5 14.5h6v6h-6zM13 7.5h7M13 17.5h7"/>')],
  ["quote", "Цитата (> пробел)", NT_SVG('<path d="M7 7H4v5h3v-1a3 3 0 0 1-3 3M17 7h-3v5h3v-1a3 3 0 0 1-3 3"/>')],
  ["code", "Код", NT_SVG('<path d="m9 7-5 5 5 5M15 7l5 5-5 5"/>')], null,
  ["link", "Ссылка", NT_SVG('<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>')],
  ["table", "Таблица", NT_SVG('<rect x="3.5" y="4.5" width="17" height="15" rx="2.5"/><path d="M3.5 9.5h17M3.5 14.5h17M10 9.5v10"/>')],
];
const NT_FMT_HTML = `<div class="nt-fmt" role="toolbar" aria-label="Оформление текста">${NT_FMT.map(x => x ? `<button type="button" data-f="${x[0]}" title="${escH(x[1])}" aria-label="${escH(x[1])}">${x[2]}</button>` : '<i aria-hidden="true"></i>').join("")}</div>`;
function ntSheet(ed, d, path) {
  const btn = (f) => $(`#nt-view .nt-fmt [data-f="${f}"]`);
  ed.innerHTML = PadMD.load(d.body, DewiarRich.code.ranges(d.body));                    // «голый» код старых заметок — блоком, как при чтении; в файле он прежний, пока его не правили
  const sh = DewiarSheet.make(ed, {
    key: () => path, pics: {}, save: () => ntFlush(), ask: (t, v, o) => askText(t, v, o), open: (u) => openExt(u),
    changed: () => ntDirty(),                              // в Markdown — перед записью (NT.pull), а не на каждую букву
    status: (t, cls) => { if (t && !/^(Шаг|Назад|Вперёд)/.test(t)) toast(t, cls === "bad" ? 4000 : 3200); },
    steps: (back, fwd) => { btn("undo").disabled = !back; btn("redo").disabled = !fwd; },
    files: (l) => ntAdd(l), image: () => $("#nt-file").click(),
    picture: (link) => /^[a-z]+:/i.test(link) ? "" : ntImg(ntAbs(path, link)),
  });
  NT.pull = () => { if (NT.doc === d) d.body = ntCrop(PadMD.html2md(ed)); };
  sh.paint(); sh.histReset();
  $$("#nt-view .nt-fmt button").forEach(b => { b.onmousedown = (e) => e.preventDefault();
    b.onclick = () => { const f = b.dataset.f; if (f === "undo" || f === "redo") { ed.focus(); sh.histGo(f === "undo" ? -1 : 1); } else sh.cmd(f); }; });
  ed.addEventListener("dragover", (e) => { if ([...(e.dataTransfer.types || [])].some(t => t === "Files" || t === "text/uri-list")) e.preventDefault(); });
  ed.addEventListener("drop", (e) => {
    const f = [...(e.dataTransfer.files || [])], types = [...(e.dataTransfer.types || [])];
    if (!f.length && !(types.includes("Files") || /^file:/im.test(e.dataTransfer.getData("text/uri-list")))) return;       // перетащили текст или ссылку — обычным путём
    e.preventDefault(); if (f.length) ntAdd(f); else toast("Файл не дошёл — нажмите «Добавить фото или файл» под текстом", 4000);
  });
  return sh;
}
/* Строка-превью в списке — без значков Markdown: «**НА ПОНЕДЕЛЬНИК**» → «НА ПОНЕДЕЛЬНИК» */
function ntPlain(t) {
  return String(t || "").replace(/```\s*mermaid[\s\S]*?(```|$)/g, " ◇ схема ").replace(/```[\s\S]*?(```|$)/g, " ")
    .replace(/!\[[^\]]*\]\([^)]*\)/g, "").replace(/\[([^\]]+)\]\([^)]*\)/g, "$1").replace(/(^|\s)#{1,6}\s+/g, "$1")
    .replace(/(^|\s)>\s?/g, "$1").replace(/\[[ xXх]\]\s*/g, "").replace(/\*\*|__|`|==/g, "").replace(/(^|\s)[*_](\S[^*_]*?)[*_](?=\s|$|[.,!?:;])/g, "$1$2")
    .replace(/\s{2,}/g, " ").trim();
}
const ntCs = () => { try { return ((S && S.ui) || {}).pad_colors || ""; } catch (e) { return ""; } };

/* «Заметки» 1.1.89 (владелец 15.12: «никогда в заметки не захожу… всё в кучу смешано, все однородные, скучные»): три
   зоны, как в Obsidian. Слева — разделы: все заметки, закреплённые, папки, метки; отдельно — Блокнот Пульта (вкладки
   блокнота — «Заметки/Блокнот») и «Разобрать» (что Лира записала, но не поняла: core/notekind.py inbox_of — трата, дело,
   пустая заготовка; одно нажатие — записать тратой, поставить делом, оставить, удалить). Посередине — короткий список:
   значок вида (список, ссылка, команды, фото), название, одна строка, время. Справа — лист заметки. Плиток больше нет
   (ломали раскладку: окно поверх списка и кнопок). Метки, цвет, «закрепить», «в архив» — в шапке заметки (note_meta). */
NT.f = ""; NT.sort = (() => { try { return ["az", "color"].includes(localStorage.getItem("nt_sort")) ? localStorage.getItem("nt_sort") : "new"; } catch (e) { return "new"; } })();
const NT_PAD = "Блокнот";
const ntPad = (n) => n.folder === NT_PAD || String(n.folder || "").startsWith(NT_PAD + "/");
const ntTop = (n) => String(n.folder || "").split("/")[0];
const NT_KIND = {      // значок вида в списке (core/notekind.py kind_of): у каждого вида — свой цвет, как в макете
  list: ['<path d="m4 7 2 2 3-3M4 14l2 2 3-3M12 8h8M12 15h8"/>', "Список"],
  link: ['<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>', "Ссылка"],
  code: ['<path d="m8 7-5 5 5 5M16 7l5 5-5 5"/>', "Команды"],
  photo: ['<rect x="3" y="5" width="18" height="14" rx="3"/><circle cx="9" cy="10" r="1.6"/><path d="m21 15-5-4-9 8"/>', "С фото"],
  text: ['<path d="M6 3.5h9l3 3V20.5H6z"/><path d="M9 11h6M9 15h6"/>', "Заметка"] };
const ntIco = (n) => { const k = NT_KIND[n.kind] ? n.kind : "text";
  return `<i class="nt-ico k-${k}" title="${NT_KIND[k][1]}"${ntColor(n.color) ? ` style="--nc:${ntColor(n.color)}"` : ""}><svg viewBox="0 0 24 24">${NT_KIND[k][0]}</svg></i>`; };
function ntSide(all) {
  const box = $("#nt-side"); if (!box) return;
  const live = all.filter(n => !n.archived), mine = live.filter(n => !ntPad(n) && !ntAway(n)), cnt = {}, dirs = {};
  mine.forEach(n => { (n.tags || []).forEach(t => { cnt[t] = (cnt[t] || 0) + 1; }); const d = ntTop(n); if (d) dirs[d] = (dirs[d] || 0) + 1; });
  const tags = Object.keys(cnt).sort((x, y) => cnt[y] - cnt[x] || x.localeCompare(y, "ru")).slice(0, 12);
  const pins = mine.filter(n => n.pinned).length, pad = live.filter(ntPad).length, inbox = live.filter(n => n.inbox && !ntPad(n)).length, arch = all.length - live.length;
  const it = (f, label, n, cls = "") => `<button type="button" class="nt-sec${cls ? " " + cls : ""}${NT.f === f ? " on" : ""}" data-f="${escH(f)}"${NT.f === f ? ' aria-current="true"' : ""}><span>${label}</span>${n != null ? `<small>${n}</small>` : ""}</button>`;
  const h = (t) => `<p class="nt-sh">${t}</p>`;
  box.innerHTML = it("", "Все заметки", mine.length) + (pins ? it("@pin", "Закреплённые", pins) : "")
    + (Object.keys(dirs).length ? h("Папки") + Object.keys(dirs).sort((x, y) => x.localeCompare(y, "ru")).map(d => it("/" + d, escH(d), dirs[d])).join("") : "")
    + ((pad || inbox || arch) ? h("Отдельно") : "") + (pad ? it("@pad", "Блокнот Пульта", pad) : "")
    + (inbox ? it("@inbox", "Разобрать", null, "inbox").replace("</button>", `<b class="nt-badge">${inbox}</b></button>`) : "")
    + (arch ? it("@arch", "Архив", arch) : "")
    + (tags.length ? h("Метки") + `<div class="nt-stags">${tags.map(t => `<button type="button" class="nt-chip nt-tag${NT.f === "#" + t ? " on" : ""}" data-f="#${escH(t)}">#${escH(t)}</button>`).join("")}</div>` : "")
    + `<button type="button" class="nt-keep" id="nt-keep" title="Перенести заметки из Google Keep — архив Google Takeout">Перенести из Google Keep</button>`;
  $$("#nt-side [data-f]").forEach(b => b.onclick = async () => { if (!await ntLeave()) return; NT.f = b.dataset.f === NT.f && b.dataset.f.startsWith("#") ? "" : b.dataset.f; NT.cur = ""; NT.doc = null; ntLoad(); });
  $("#nt-keep").onclick = ntKeep;
}
async function ntLoad() {
  const q = $("#nt-q").value.trim(); let all = [];
  try { all = await core.call("notes_list", { q }); } catch (e) { $("#nt-list").innerHTML = `<p class="hint">${escH(e.message)}</p>`; return; }
  if (!Array.isArray(all)) all = [];
  if (!q) NT.all = all;
  ntSide(NT.all || all);
  const f = NT.f;
  const l = all.filter(n => f === "@arch" ? n.archived : !n.archived && (f === "@pad" ? ntPad(n) : f === "@inbox" ? n.inbox && !ntPad(n)
    : f === "@pin" ? n.pinned && !ntPad(n) && !ntAway(n) : f.startsWith("/") ? ntTop(n) === f.slice(1) && !ntAway(n)
    : f.startsWith("#") ? (n.tags || []).includes(f.slice(1)) : q ? true : !ntPad(n) && !ntAway(n)));   // поиск — по всем, кроме архива
  NT.list = l;
  $$("#nt-sort [data-s]").forEach(b => { const on = b.dataset.s === NT.sort; b.classList.toggle("on", on); b.setAttribute("aria-pressed", on); });
  const cols = $(".nt-cols"); cols.classList.toggle("inbox", f === "@inbox" && !q);
  if (f === "@inbox" && !q) { ntInbox(l); return; }
  const lk = (n) => n.locked ? '<i class="nt-lock" title="Заперта: не изменить и не удалить, пока не откроете замок"></i>' : "";
  const row = (n) => `<button type="button" class="nt-row ${n.path === NT.cur ? "cur" : ""}" data-p="${escH(n.path)}">${ntIco(n)}
      <span class="nt-rt"><span class="nt-r1"><b>${n.pinned ? '<i class="nt-pin" title="Закреплено"></i>' : ""}${ntMark(n.title, q)}${lk(n)}</b><small>${ntWhen(n.mtime)}</small></span>
      <em>${ntMark(ntPlain(n.snippet), q) || (n.att ? "вложения: " + n.att : "без текста")}</em></span></button>`;
  const day0 = new Date(); day0.setHours(0, 0, 0, 0); const t0 = day0.getTime() / 1000;
  /* Порядок (29.10, владелец: «сортировка заметок или раскидывание по разделам»): «Новые» — по дням, «А–Я» — по названию,
     «По цвету» — цвет становится разделом. Закреплённые — всегда сверху. */
  const ci = (n) => { const i = NT_CORDER.indexOf(ntCkey(n.color)); return i < 0 ? 99 : i; };
  if (NT.sort === "az") l.sort((a, b) => (b.pinned - a.pinned) || a.title.localeCompare(b.title, "ru", { numeric: true, sensitivity: "base" }));
  else if (NT.sort === "color") l.sort((a, b) => (b.pinned - a.pinned) || ci(a) - ci(b) || (b.mtime || 0) - (a.mtime || 0));
  else l.sort((a, b) => (b.pinned - a.pinned) || (b.mtime || 0) - (a.mtime || 0));
  const pinH = (n) => n.pinned && f !== "@pin" ? "Закреплённые" : "";
  const bucket = NT.sort === "az" ? (n) => pinH(n) || (l.some(x => x.pinned) && f !== "@pin" ? "Остальные" : "")
    : NT.sort === "color" ? (n) => pinH(n) || (ntCkey(n.color) ? NT_CNAME2[ntCkey(n.color)] : "Без цвета")
    : (n) => pinH(n) || (m => m >= t0 ? "Сегодня" : m >= t0 - 86400 ? "Вчера" : m >= t0 - 6 * 86400 ? "На этой неделе" : "Раньше")(n.mtime || 0);
  let html = "", last = "";
  l.forEach(n => { const b = q ? "" : bucket(n); if (b && b !== last) { html += `<div class="nt-gh">${b}</div>`; last = b; } html += row(n); });
  $("#nt-list").innerHTML = l.length ? (q ? `<div class="nt-gh">Найдено: ${l.length}</div>` : "") + html
    : `<div class="nt-none">${q || f ? "Ничего не нашлось — попробуйте другое слово или «Все заметки»." : "Заметок пока нет. Скажите помощнице: «запиши в заметки…» — или нажмите «Новая заметка»."}</div>`;
  $$("#nt-list .nt-row").forEach(b => b.onclick = () => ntOpen(b.dataset.p));
  if (!NT.cur && l.length) ntOpen(l[0].path);
  else if (!l.length && !NT.cur) $("#nt-view").innerHTML = "";
}
/* время в списке — коротко: «19:29» сегодня, «вчера», день недели на этой неделе, дальше — дата */
function ntWhen(s) {
  const d = new Date((s || 0) * 1000), now = new Date(), day0 = new Date(now), lc = document.documentElement.lang || "ru"; day0.setHours(0, 0, 0, 0);
  if (d >= day0) return d.toLocaleTimeString(lc, { hour: "2-digit", minute: "2-digit" });
  const days = Math.ceil((day0 - d) / 86400000);
  if (days <= 1) return "вчера";
  if (days < 7) return d.toLocaleDateString(lc, { weekday: "short" });
  return d.toLocaleDateString(lc, { day: "numeric", month: "short", year: d.getFullYear() === now.getFullYear() ? undefined : "numeric" });
}
/* Ревью 1.1.89: из общего списка уходит только то, что записала Лира (n.lira — core/workspace.py lira_notes) и не поняла;
   свои заметки человека остаются на месте, а в «Разобрать» — лишь подсказкой */
function ntAway(n) { return !!(n.inbox && n.lira); }
/* «Разобрать»: карточка на запись — что Лира в ней узнала и одно нажатие, что с ней сделать (note_inbox) */
const NT_INBOX_ACTS = { money: [["money", "Записать тратой"], ["delete", "Удалить"], ["keep", "Оставить заметкой"]],
  money_ask: [["delete", "Удалить"], ["keep", "Оставить заметкой"]], dela: [["dela", "Поставить делом"], ["keep", "Оставить заметкой"], ["delete", "Удалить"]],
  empty: [["delete", "Удалить"], ["keep", "Оставить"]] };
function ntInbox(l) {
  NT.cur = ""; NT.doc = null; $("#nt-view").innerHTML = "";
  const card = (n) => `<div class="nt-ib" data-p="${escH(n.path)}"><div class="nt-ibt"><b>«${escH(n.inbox.text || n.title)}»</b>
      <small>${escH(n.inbox.say)} · ${escH(ntWhen(n.mtime))}${n.folder ? " · " + escH(n.folder) : ""}</small></div>
      <span class="nt-iba">${(NT_INBOX_ACTS[n.inbox.what] || NT_INBOX_ACTS.empty).map(([a, t], i) => `<button type="button" class="btn${i ? "" : " primary"}" data-a="${a}">${t}</button>`).join("")}</span></div>`;
  $("#nt-list").innerHTML = `<p class="nt-iblead">Похоже на траты и дела — решите одним нажатием. Что записала Лира, лежит только здесь; ваши заметки остаются и в общем списке.</p>`
    + (l.length ? l.map(card).join("") : `<div class="nt-none">Разбирать нечего — всё на своих местах.</div>`);
  $$("#nt-list .nt-ib [data-a]").forEach(b => b.onclick = async () => {
    const c = b.closest(".nt-ib"), p = c.dataset.p; c.querySelectorAll("button").forEach(x => { x.disabled = true; });   // вся карточка — одно действие
    try { const r = await core.call("note_inbox", { path: p, act: b.dataset.a }); toast(r.say, 2600); }
    catch (e) { toast(e.message, 4000); }
    ntLoad();
  });
}
/* Ctrl+K — открыть любую заметку по паре букв (как в Obsidian): названия — сразу, по тексту — поиском ядра */
const NTK = { hits: [], sel: 0, t: 0, seq: 0 };
function ntKOpen() {
  const d = $("#nt-k"); if (!d || d.open) return;
  $("#nt-kq").value = ""; NTK.hits = []; NTK.sel = 0; ntKShow(); d.showModal(); setTimeout(() => $("#nt-kq").focus(), 20);
}
function ntKRank(q) {
  const w = q.toLowerCase().replace(/ё/g, "\u0435").split(/\s+/).filter(Boolean), nm = (t) => String(t || "").toLowerCase().replace(/ё/g, "\u0435");
  return (NT.all || []).filter(n => !n.archived).map(n => { const t = nm(n.title), s = nm(n.snippet);
    const sc = w.every(x => t.includes(x)) ? (t.startsWith(w[0]) ? 3 : 2) : w.every(x => (t + " " + s).includes(x)) ? 1 : 0; return [sc, n]; })
    .filter(x => x[0]).sort((a, b) => b[0] - a[0] || (b[1].mtime || 0) - (a[1].mtime || 0)).slice(0, 8).map(x => x[1]);
}
function ntKShow() {
  const q = $("#nt-kq").value.trim(), box = $("#nt-kres");
  const where = (n) => ntPad(n) ? "Блокнот Пульта" : ntAway(n) ? "Разобрать" : n.folder || "";
  box.innerHTML = NTK.hits.map((n, i) => `<button type="button" role="option" class="nt-kh${i === NTK.sel ? " on" : ""}" data-i="${i}" aria-selected="${i === NTK.sel}">${ntIco(n)}<span><b>${ntMark(n.title, q)}</b>${where(n) ? `<small>${escH(where(n))}</small>` : ""}</span></button>`).join("")
    + (q ? `<button type="button" class="nt-kh nt-knew${NTK.sel === NTK.hits.length ? " on" : ""}" data-i="${NTK.hits.length}"><i class="nt-ico"><svg viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg></i><span><b>Создать заметку «${escH(q)}»</b></span></button>`
      : NTK.hits.length ? "" : `<p class="nt-khint">Начните набирать название или слово из заметки</p>`);
  $$("#nt-kres .nt-kh").forEach(b => b.onclick = () => ntKGo(+b.dataset.i));
}
async function ntKGo(i) {
  const n = NTK.hits[i], q = $("#nt-kq").value.trim(); $("#nt-k").close();
  if (!n) { if (q) ntNew(q); return; }
  NT.f = ntPad(n) ? "@pad" : ntAway(n) ? "@inbox" : ""; $("#nt-q").value = "";
  if (NT.f === "@inbox") { ntLoad(); return; }
  await ntOpen(n.path); ntLoad();
}
$("#nt-kq").addEventListener("input", () => {
  const q = $("#nt-kq").value.trim(), seq = ++NTK.seq;   // ревью: и пустой ввод сбрасывает запоздавший ответ
  NTK.sel = 0; NTK.hits = q ? ntKRank(q) : []; ntKShow();
  clearTimeout(NTK.t); if (NTK.done) NTK.done(); NTK.wait = null; if (!q) return;
  NTK.wait = new Promise(res => { NTK.done = res; });
  NTK.t = setTimeout(async () => {                // по тексту заметок — ядро ищет во всём тексте, не только в строке-превью
    let more = []; try { more = await core.call("notes_list", { q }); } catch (e) { more = []; }
    if (seq === NTK.seq) {
      const have = new Set(NTK.hits.map(n => n.path));
      NTK.hits = NTK.hits.concat((more || []).filter(n => !n.archived && !have.has(n.path))).slice(0, 8); ntKShow();
      NTK.wait = null;
    }
    if (NTK.done) NTK.done();
  }, 160);
});
$("#nt-kq").addEventListener("keydown", (e) => {
  const n = NTK.hits.length + ($("#nt-kq").value.trim() ? 1 : 0);
  if (e.key === "ArrowDown") { e.preventDefault(); if (n) { NTK.sel = (NTK.sel + 1) % n; ntKShow(); } }
  else if (e.key === "ArrowUp") { e.preventDefault(); if (n) { NTK.sel = (NTK.sel - 1 + n) % n; ntKShow(); } }
  else if (e.key === "Enter") {                   // ревью: Enter раньше поиска по тексту — дождаться его, а не создать двойника
    e.preventDefault();
    if (NTK.wait && !NTK.hits.length) { const w = NTK.wait; w.then(() => { if ($("#nt-k").open) ntKGo(NTK.hits.length ? 0 : NTK.sel); }); return; }
    ntKGo(NTK.sel);
  }
});
$("#nt-k").addEventListener("click", (e) => { if (e.target === $("#nt-k")) $("#nt-k").close(); });   // щелчок мимо окна — закрыть
document.addEventListener("keydown", (e) => {
  const on = $("#p-notes") && $("#p-notes").classList.contains("cur");
  if (!on || $("#nt-k").open || document.querySelector("dialog[open]")) return;
  if ((e.ctrlKey || e.metaKey) && !e.altKey && ((e.key || "").toLowerCase() === "k" || e.code === "KeyK")) { e.preventDefault(); e.stopImmediatePropagation(); ntKOpen(); return; }
  /* стрелки — по списку, когда фокус в списке (как в Obsidian); щёлкнули по листу — стрелки листают заметку (ревью 1.1.89) */
  if ((e.key === "ArrowDown" || e.key === "ArrowUp") && !NT.edit && e.target.closest && e.target.closest("#nt-list")) {
    const rows = $$("#nt-list .nt-row"); if (!rows.length) return;
    const i = rows.findIndex(r => r.dataset.p === NT.cur), j = Math.max(0, Math.min(rows.length - 1, i + (e.key === "ArrowDown" ? 1 : -1)));
    if (j !== i) { e.preventDefault(); ntOpen(rows[j].dataset.p); rows[j].scrollIntoView({ block: "nearest" }); rows[j].focus(); }
  }
}, true);
/* Под названием — «закрепить», цвет, метки и «в архив» (как в Keep); всё — в шапку заметки (note_meta) */
const NT_CNAMES = { RED: "Красный", ORANGE: "Оранжевый", YELLOW: "Жёлтый", GREEN: "Зелёный", TEAL: "Бирюзовый", BLUE: "Синий", DARK_BLUE: "Тёмно-синий",
  PURPLE: "Фиолетовый", PINK: "Розовый", BROWN: "Коричневый", GRAY: "Серый" };
const NT_CORDER = ["RED", "ORANGE", "YELLOW", "GREEN", "TEAL", "BLUE", "CERULEAN", "DARK_BLUE", "PURPLE", "PINK", "BROWN", "GRAY"];
const NT_CNAME2 = Object.assign({ CERULEAN: "Голубой" }, NT_CNAMES);
const ntCkey = (c) => { c = String(c || "").toUpperCase(); c = c === "GREY" ? "GRAY" : c; return NT_COLORS[c] ? c : ""; };
function ntMetaHtml(d) {
  const m = d.meta || {}, own = new Set(m.tags || []);
  const inline = [...new Set([...(d.body || "").replace(/```[\s\S]*?```|https?:\/\/\S+/g, " ").matchAll(/(?:^|[^\w\/#&=-])#([A-Za-zА-Яа-яЁё][\wА-Яа-яЁё\-\/]{1,40})/g)].map(x => x[1]))].filter(t => !own.has(t));
  const known = [...new Set((NT.all || []).flatMap(n => n.tags || []))].sort((x, y) => x.localeCompare(y, "ru"));
  return `<div class="nt-meta">
    <button type="button" class="nt-mb${m.pinned ? " on" : ""}" id="nt-pinb" aria-pressed="${!!m.pinned}" title="${m.pinned ? "Открепить" : "Закрепить сверху"}"><i class="nt-pin"></i>${m.pinned ? "Закреплено" : "Закрепить"}</button>
    <span class="nt-colw"><button type="button" class="nt-mb" id="nt-colb" aria-haspopup="true" aria-expanded="false" title="Цвет заметки"><i class="nt-dot"${ntColor(m.color) ? ` style="background:${ntColor(m.color)}"` : ""}></i>Цвет</button>
      <span class="nt-pal" id="nt-pal" hidden><button type="button" data-c="" title="Без цвета" class="none${!m.color ? " on" : ""}"></button>${Object.keys(NT_CNAMES).map(c => `<button type="button" data-c="${c}" title="${NT_CNAMES[c]}" style="background:${NT_COLORS[c]}"${m.color === c ? ' class="on"' : ""}></button>`).join("")}</span></span>
    <span class="nt-tags">${[...own].map(t => `<span class="nt-chip nt-tag">#${escH(t)}<button type="button" data-rt="${escH(t)}" aria-label="Убрать метку ${escH(t)}">×</button></span>`).join("")}${inline.map(t => `<span class="nt-chip nt-tag" title="метка в тексте">#${escH(t)}</span>`).join("")}
      <button type="button" class="nt-mb nt-tbtn" id="nt-tbtn" title="Добавить метку — по ней заметка найдётся в фильтре над списком"><i class="nt-hash">#</i>Метка</button>
      <input id="nt-tadd" class="nt-tin" list="nt-tlist" placeholder="название метки" maxlength="40" aria-label="Добавить метку" hidden><datalist id="nt-tlist">${known.map(t => `<option value="${escH(t)}">`).join("")}</datalist></span>
    <span class="nt-msp"></span>
    <button type="button" class="nt-mb${m.locked ? " on" : ""}" id="nt-lockb" aria-pressed="${!!m.locked}" title="${m.locked ? "Открыть замок — заметку снова можно менять и удалять" : "Запереть — заметку нельзя будет ни изменить, ни удалить: ни здесь, ни голосом, ни с телефона"}"><i class="nt-lock"></i>${m.locked ? "Заперта" : "Запереть"}</button>
    <button type="button" class="nt-mb" id="nt-archb" title="${m.archived ? "Вернуть из архива" : "Убрать в архив — с глаз долой, поиск находит"}">${m.archived ? "Из архива" : "В архив"}</button></div>`;
}
async function ntMetaSet(patch, msg) {
  if (NT.ren) await NT.ren;
  if (!await ntFlush()) return;                      // сначала набранный текст: иначе он лёг бы поверх со старой шапкой
  const keep = NT.cur, d = NT.doc, ed = NT.edit && !patch.locked;
  // пока шапка пишется, набранное ждёт (NT.busy): иначе запись текста вернула бы старую шапку
  const run = (async () => { await core.call("note_meta", { path: keep, patch });
    if (ed) { const n = ntParse(keep, (await core.call("ws_read", { path: keep })).text); d.fm = n.fm; d.meta = n.meta; if (d.src) { d.src.pre = n.src.pre; d.src.title = n.src.title; } } })();
  NT.busy = run.catch(() => { });
  try { await run; } catch (e) { toast(e.message); return; } finally { NT.busy = null; }
  if (msg) toast(msg, 2200);
  if (!ed) await ntOpen(keep);                       // заперли — к чтению
  else if (NT.doc === d && $("#nt-view .nt-meta")) { $("#nt-view .nt-meta").outerHTML = ntMetaHtml(d); ntMetaBind(d); }   // в правке — остаёмся, курсор на месте
  ntLoad();
}
/* Замок (владелец 05.11: «важное — не сотру ли случайно»): 🔒 у названия и «Заперта» в строке меток — одним нажатием.
   Запертую не изменить и не удалить — ни здесь, ни голосом, ни с телефона; открыть замок — только этой кнопкой. */
function ntLockToggle(m) {
  return ntMetaSet({ locked: !m.locked }, m.locked ? "Замок открыт — заметку можно менять и удалять" : "Заперта — не изменится и не удалится, пока не откроете замок");
}
function ntLockedNudge() {
  toast("Заметка заперта — сначала откройте замок 🔒", 3600);
  const b = $("#nt-lockh") || $("#nt-lockb"); if (b) { b.classList.remove("nt-nudge"); void b.offsetWidth; b.classList.add("nt-nudge"); b.focus(); }
}
function ntMetaBind(d) {
  const m = d.meta || {};
  $("#nt-pinb").onclick = () => ntMetaSet({ pinned: !m.pinned }, m.pinned ? "Откреплено" : "Закреплено — теперь сверху");
  $("#nt-lockb").onclick = () => ntLockToggle(m);
  if ($("#nt-lockh")) $("#nt-lockh").onclick = () => ntLockToggle(m);
  $("#nt-archb").onclick = () => ntMetaSet({ archived: !m.archived, pinned: false }, m.archived ? "Вернула из архива" : "В архиве — найти можно в «Архиве» над списком");
  const pal = $("#nt-pal"), cb = $("#nt-colb");
  cb.onclick = (e) => { e.stopPropagation(); pal.hidden = !pal.hidden; cb.setAttribute("aria-expanded", !pal.hidden); };
  $$("#nt-pal [data-c]").forEach(b => b.onclick = () => { pal.hidden = true; ntMetaSet({ color: b.dataset.c }); });
  $$("#nt-view [data-rt]").forEach(b => b.onclick = () => ntMetaSet({ tags: (m.tags || []).filter(t => t !== b.dataset.rt) }));
  const ti = $("#nt-tadd");
  const add = () => { const t = ti.value.trim().replace(/^#+/, "").replace(/[,;\[\]]/g, " ").trim(); if (!t) return; if ((m.tags || []).includes(t)) { ti.value = ""; return; }
    ntMetaSet({ tags: (m.tags || []).concat([t]) }); };
  /* «Метка» — кнопкой, как «Закрепить» и «Цвет» (28.10, владелец: «„метка“ выглядит грубо»): нажали — на её месте
     поле-пилюля, Enter — добавить, Esc или ушли пустым — снова кнопка */
  const tb = $("#nt-tbtn"), tOff = () => { ti.value = ""; ti.hidden = true; tb.hidden = false; };
  tb.onclick = () => { tb.hidden = true; ti.hidden = false; ti.focus(); };
  ti.onblur = () => setTimeout(() => { if (document.activeElement !== ti && !ti.value.trim()) tOff(); }, 150);
  ti.onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); add(); } else if (e.key === "Escape") { e.preventDefault(); tOff(); tb.focus(); } };
  ti.onchange = () => { if ([...$("#nt-tlist").options].some(o => o.value === ti.value)) add(); };
}
document.addEventListener("click", (e) => { const p = $("#nt-pal"); if (p && !p.hidden && !e.target.closest(".nt-colw")) p.hidden = true;
  const m = $("#nt-menu"); if (m && !m.hidden && !e.target.closest(".nt-morew")) { m.hidden = true; const b = $("#nt-more"); if (b) b.setAttribute("aria-expanded", "false"); } });
document.addEventListener("keydown", (e) => { const m = $("#nt-menu"); if (e.key === "Escape" && m && !m.hidden) { m.hidden = true; const b = $("#nt-more"); if (b) { b.setAttribute("aria-expanded", "false"); b.focus(); } } });

/* Ссылка отдельной строкой — карточкой: картинка, название, сайт (ядро: link_meta, с кэшем). YouTube — с обложкой. */
function ntCards() {
  $$("#nt-view .nt-body p").forEach(pp => {
    const a = pp.querySelector("a[data-ext]");
    if (!a || pp.children.length !== 1 || pp.textContent.trim() !== a.textContent.trim()) return;
    const url = a.dataset.ext, host = (() => { try { return new URL(url).host.replace(/^www\./, ""); } catch (e) { return url; } })();
    const card = document.createElement("a"); card.href = "#"; card.className = "nt-card"; card.dataset.ext = url;
    card.innerHTML = `<i class="nt-cimg"></i><span><b>${escH(a.textContent.trim() === url ? host : a.textContent.trim())}</b><small>${escH(host)}</small></span>`;
    card.onclick = (e) => { e.preventDefault(); openExt(url); };
    pp.replaceWith(card);
    core.call("link_meta", { url }).then(r => {
      if (!r) return;
      if (r.title) { $("b", card).textContent = r.title; $("small", card).textContent = (r.site || host) + (r.desc && r.video ? " · " + r.desc : ""); }
      if (r.image) { const i = $(".nt-cimg", card); i.style.backgroundImage = `url("${r.image.replace(/"/g, "%22")}")`; i.classList.add("on"); card.classList.toggle("vid", !!r.video); }
    }).catch(() => { });
  });
}
function ntCloseTile() { NT.cur = ""; NT.doc = null; $("#nt-view").innerHTML = ""; $$("#nt-list .cur").forEach(x => x.classList.remove("cur")); }

async function ntImg(path) {
  if (!NT.imgs[path]) NT.imgs[path] = core.call("note_file", { path }).then(r => r.url).catch(() => "");
  return NT.imgs[path];
}
/* Уйти от заметки можно, когда её текст записан. Не записался (диск полон, файл занят) — остаёмся, либо человек сам решает уйти */
async function ntLeave() {
  while (NT.ren || NT.busy) await (NT.ren || NT.busy);        // переименование и цвет — до конца, иначе их хвост достался бы другой заметке
  while (NT.saveT && NT.doc && NT.cur) {
    if (await ntFlush()) continue;
    if (!await ask(`Заметка «${NT.doc.title}» не записалась: ${NT.err || "ошибка"}. Уйти и потерять последнюю правку?`, { ok: "Уйти", danger: true })) return false;
    clearTimeout(NT.saveT); NT.saveT = 0;
  }
  return true;
}
async function ntOpen(path, edit) {
  if (!await ntLeave()) return;
  let d; try { d = await core.call("ws_read", { path }); }
  catch (e) {                     // №633: заметку убрали мимо студии (Лира, корзина, другой компьютер) — карточку прочь, без «файла нет»
    if (/файла нет|не найден/i.test(e.message || "")) { if (NT.cur === path) NT.cur = ""; toast("Этой заметки уже нет — список обновлён", 3000); ntLoad().catch(() => { }); return; }
    toast(e.message); return; }
  if (!await ntLeave()) return;                              // дописали, пока открывалась следующая
  // показать целиком или без потерь не можем — значит, и записывать обратно нельзя (конец файла или буквы пропали бы)
  const ro = d.truncated ? "Заметка очень большая — здесь показано только начало. Править её можно в своей программе: «⋯» → «В программе»"
    : d.lossy ? "Заметка в старой кодировке — здесь её не изменить, буквы бы испортились. Откройте её в своей программе и сохраните в UTF-8" : "";
  NT.cur = path; NT.edit = !!edit && !ro; NT.doc = Object.assign(ntParse(path, d.text), { mtime: d.mtime, ro });
  $$("#nt-list .nt-row").forEach(b => b.classList.toggle("cur", b.dataset.p === path));
  ntShow();
}
function ntAttHtml(d, path, edit) {
  const pics = d.att.filter(a => a.img), files = d.att.filter(a => !a.img);
  return `${pics.length ? `<div class="nt-pics">${pics.map(a => `<figure data-i="${d.att.indexOf(a)}"><i data-img="${escH(ntAbs(path, a.link))}"></i>${edit ? `<button class="nt-x" title="Убрать">×</button>` : ""}</figure>`).join("")}</div>` : ""}
    ${files.length ? `<div class="nt-files">${files.map(a => `<span class="nt-f" data-i="${d.att.indexOf(a)}"><svg viewBox="0 0 24 24"><path d="M6 3.5h8.5L19 8v12.5H6z"/><path d="M14 3.5V8h5"/></svg>${escH(a.name)}${edit ? `<button class="nt-x" title="Убрать">×</button>` : ""}</span>`).join("")}</div>` : ""}`;
}
function ntShow() {
  const d = NT.doc, path = NT.cur, v = $("#nt-view"); if (!d) { v.innerHTML = ""; return; }
  if (!NT.edit) {
    const lkd = !!(d.meta || {}).locked; NT.pull = null;
    v.innerHTML = `<div class="nt-top nt-read"><small class="nt-when">${ntDate(d.mtime)}${ntDir(path) !== "Заметки" ? `<i class="nt-chip">${escH(ntDir(path).replace(/^Заметки\//, ""))}</i>` : ""}${ntChips((d.meta || {}).tags, (d.meta || {}).source && (d.meta || {}).source !== ntDir(path).replace(/^Заметки\//, "") ? d.meta.source : "")}</small>
        <div class="nt-htl"><h2 class="nt-h">${escH(d.title)}</h2><button type="button" class="nt-lockh${lkd ? " on" : ""}" id="nt-lockh" aria-pressed="${lkd}" aria-label="${lkd ? "Открыть замок" : "Запереть заметку"}" title="${lkd ? "Заперта — нажмите, чтобы открыть замок" : "Запереть: не изменить и не удалить случайно"}">${lkd ? "🔒" : "🔓"}</button></div>
        <span class="nt-act"><button class="btn primary${lkd ? " nt-locked" : ""}" id="nt-edit"${lkd ? ' title="Заметка заперта — сначала откройте замок"' : ""}>${lkd ? '<i class="nt-lock"></i>' : ""}Изменить</button>
          <span class="nt-morew"><button type="button" class="btn nt-more" id="nt-more" aria-haspopup="true" aria-expanded="false" aria-label="Ещё: закрепить, цвет, метка, замок, архив, удалить" title="Ещё"><svg viewBox="0 0 24 24"><circle cx="5" cy="12" r="1.7"/><circle cx="12" cy="12" r="1.7"/><circle cx="19" cy="12" r="1.7"/></svg></button>
          <span class="nt-menu" id="nt-menu" hidden>${ntMetaHtml(d)}<span class="nt-mrow"><button class="btn" id="nt-open" title="Открыть файл заметки в своей программе">В программе</button><button class="btn danger${(d.meta || {}).locked ? " nt-locked" : ""}" id="nt-del"${(d.meta || {}).locked ? ' title="Заметка заперта — сначала откройте замок"' : ""}>${(d.meta || {}).locked ? '<i class="nt-lock"></i>' : ""}Удалить</button></span></span></span></span></div>
      <div class="nt-body" translate="no"${ntCs() ? ` data-cs="${escH(ntCs())}"` : ""}>${ntRender(d.body) || `<p class="hint">${escH(window.dwTx ? dwTx("Пустая заметка — нажмите «Изменить».") : "Пустая заметка — нажмите «Изменить».")}</p>`}</div>${ntAttHtml(d, path, false)}`;
    if (window.DewiarRich) DewiarRich.diagrams($("#nt-view .nt-body")).catch(() => { });   // ```mermaid — схемой
    $("#nt-edit").onclick = () => { if (lkd) return ntLockedNudge(); if (d.ro) return toast(d.ro, 6000); NT.edit = true; ntShow(); setTimeout(() => $("#nt-text") && $("#nt-text").focus(), 50); };
    /* 1.1.89: закрепить, цвет, метки, замок, архив, «в программе», «удалить» — под «⋯», чтобы лист был для чтения (макет) */
    const mb = $("#nt-more"), mn = $("#nt-menu");
    mb.onclick = (e) => { e.stopPropagation(); mn.hidden = !mn.hidden; mb.setAttribute("aria-expanded", !mn.hidden); };
    ntMetaBind(d); ntCards(); ntReadBind(d, path);
    $("#nt-open").onclick = () => core.call("ws_open", { path }).catch(e => toast(e.message));
    $("#nt-del").onclick = ntDelete;
  } else {
    /* цвет, метку, «закрепить» и замок — сразу, и у новой заметки (29.10, владелец: «сразу присвоить цвет или тип») */
    v.innerHTML = `<div class="nt-top"><input id="nt-title" class="nt-tedit" value="${escH(d.title)}" maxlength="80" placeholder="Название" aria-label="Название заметки">
        <span class="nt-act"><span class="res" id="nt-res"></span><button class="btn primary" id="nt-done">Готово</button></span></div>
      ${ntMetaHtml(d)}
      ${NT_FMT_HTML}
      <div id="nt-text" class="nt-body nt-ed" translate="no" contenteditable="true" spellcheck="true" role="textbox" aria-multiline="true" aria-label="Текст заметки"${ntCs() ? ` data-cs="${escH(ntCs())}"` : ""} data-ph="${["Текст заметки.", "- пробел — список, [] пробел — дело, # пробел — заголовок"].map(x => escH(window.dwTx ? dwTx(x) : x)).join("&#10;")}"></div>
      <div id="nt-atts">${ntAttHtml(d, path, true)}</div>
      <label class="nt-drop" id="nt-drop"><input type="file" id="nt-file" multiple hidden>
        <svg viewBox="0 0 24 24"><path d="m20.5 11.5-8.6 8.6a5.5 5.5 0 0 1-7.8-7.8l8.6-8.6a3.7 3.7 0 0 1 5.2 5.2l-8.6 8.6a1.8 1.8 0 0 1-2.6-2.6l8-8"/></svg>
        <span><b>Добавить фото или файл</b> — нажмите, перетащите сюда или вставьте снимок Ctrl+V</span></label>`;
    const t = $("#nt-text"); NT.sheet = ntSheet(t, d, path);
    $("#nt-title").onchange = ntRename;
    $("#nt-title").onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); t.focus(); } };      // Enter — к тексту
    ntMetaBind(d);
    $("#nt-done").onclick = async () => { if (!await ntLeave()) return; NT.edit = false; ntShow(); ntLoad(); };
    $("#nt-file").onchange = () => { ntAdd([...$("#nt-file").files]); $("#nt-file").value = ""; };
    const drop = $("#nt-drop");
    drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("over"); };
    drop.ondragleave = () => drop.classList.remove("over");
    drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove("over"); ntAdd([...(e.dataTransfer.files || [])]); };
  }
  ntAttBind(d, path);
}
/* Фото и файлы под текстом: в правке перерисовываются отдельно — курсор и Ctrl+Z листа остаются на месте */
function ntAtts() { const d = NT.doc, box = $("#nt-atts"); if (!d || !box) return ntShow(); box.innerHTML = ntAttHtml(d, NT.cur, true); ntAttBind(d, NT.cur); }
function ntAttBind(d, path) {
  $$("#nt-view .nt-x").forEach(b => b.onclick = (e) => { e.preventDefault(); e.stopPropagation(); const i = +b.parentElement.dataset.i; d.att.splice(i, 1); ntDirty(); ntAtts(); });
  $$("#nt-view .nt-pics i").forEach(async (el) => { const u = await ntImg(el.dataset.img); if (u) el.style.backgroundImage = `url("${u}")`; });
  $$("#nt-view .nt-pics figure, #nt-view .nt-f").forEach(el => el.addEventListener("click", (e) => {
    if (e.target.closest(".nt-x")) return; const a = d.att[+el.dataset.i]; if (a) core.call("ws_open", { path: ntAbs(path, a.link) }).catch(x => toast(x.message)); }));
}
function ntDirty() { const r = $("#nt-res"); if (r) { r.className = "res"; r.textContent = "…"; } clearTimeout(NT.saveT); NT.saveT = setTimeout(ntFlush, 700); }
/* Чтение: галочка у дела — одним нажатием, как на телефоне (без «Изменить»); фото и файлы посреди текста — на месте */
const NT_TASK = /^([\s>]*(?:[-*+]|\d+[.)])\s+\[)([ xXхХ])(\]\s+)/;
function ntReadBind(d, path) {
  const box = $("#nt-view .nt-body"); if (!box) return;
  $$("img[data-src]:not([src])", box).forEach(async (im) => { const l = im.dataset.src; const u = /^https?:/i.test(l) ? l : l === "#" ? im.dataset.url || "" : await ntImg(ntAbs(path, l)); if (/^(https?:|data:image\/)/i.test(u)) im.src = u; });
  $$(".pfile", box).forEach(f => f.onclick = () => core.call("ws_open", { path: ntAbs(path, f.dataset.file) }).catch(x => toast(x.message)));
  // ссылка из заметки никогда не уводит само окно студии: сайт и почта — наружу, заметка — здесь, файл рядом — своей программой
  box.addEventListener("click", (e) => { const a = e.target.closest("a"); if (!a || a.classList.contains("nt-card")) return; e.preventDefault(); ntLink(a, path); });
  $$("li.task[data-ln]", box).forEach(el => { el.classList.add("tap"); el.addEventListener("click", (e) => {
    if (e.target.closest("li") !== el || e.clientX - el.getBoundingClientRect().left > 24) return;
    if ((d.meta || {}).locked) return ntLockedNudge(); if (d.ro) return toast(d.ro, 6000);
    NT.tick = (NT.tick || Promise.resolve()).then(() => ntTick(el, d, path)).catch(x => toast(x.message, 4000));      // по одной: двойной щелчок и две подряд
  }); });
}
function ntLink(a, path) {
  const h = a.dataset.ext || a.dataset.url || a.getAttribute("href") || "", wl = a.dataset.wl;
  const byName = (t) => { const k = t.toLowerCase().replace(/\.md$/, "").split("/").pop(); return (NT.all || []).find(n => n.title.toLowerCase() === k || n.path.toLowerCase().endsWith("/" + k + ".md")); };
  if (wl) { const n = byName(wl); return n ? void ntOpen(n.path) : toast(`Заметки «${wl}» нет`, 3000); }
  if (/^(https?|mailto|tg|obsidian):/i.test(h)) return openExt(h);
  if (/^www\./i.test(h)) return openExt("https://" + h);
  if (!h || /^(#|[\\/]|[a-z][\w+.-]*:)/i.test(h)) return toast("Такую ссылку отсюда не открыть — заметку можно открыть «В программе»", 3600);
  const to = []; for (const p of (ntDir(path) + "/" + (() => { try { return decodeURIComponent(h.split("#")[0]); } catch (e) { return h; } })()).split("/")) { if (p === "..") to.pop(); else if (p && p !== ".") to.push(p); }
  const file = to.join("/"); if (/\.md$/i.test(file)) return void ntOpen(file);
  core.call("ws_open", { path: file }).catch(x => toast(x.message));
}
/* Галочка меняет в файле ровно одну строку — в том, что в нём сейчас, а не в том, что было при открытии (заметку могли
   дописать в Obsidian или с телефона) */
async function ntTick(el, d, path) {
  const ln = +el.dataset.ln, B = d.body.split("\n"), line = B[ln]; if (!NT_TASK.test(line || "")) return;
  const nth = B.slice(0, ln).filter(x => x.trimEnd() === line.trimEnd()).length, r = await core.call("ws_read", { path }), F = String(r.text || "").replace(/\r\n/g, "\n").split("\n");
  if (r.truncated || r.lossy) return;
  const eq = (x) => x.trimEnd() === line.trimEnd();            // у последней строки текста пробелы в конце не показываем
  let at = -1, c = 0; for (let i = 0; i < F.length && at < 0; i++) if (eq(F[i]) && c++ === nth) at = i;
  if (at < 0) { toast("Заметка с тех пор изменилась — показываю новую", 3200); if (NT.cur === path) await ntOpen(path); return; }
  const was = ntParse(path, r.text).body, on = !/[xх]/i.test(NT_TASK.exec(line)[2]); F[at] = F[at].replace(NT_TASK, `$1${on ? "x" : " "}$3`);
  await core.call("ws_write", { path, text: F.join("\n") });
  const same = was === d.body; Object.assign(d, ntParse(path, F.join("\n"))); el.dataset.done = on ? "1" : "0";
  if (!same && NT.doc === d && !NT.edit) ntShow();
}
/* Сохранить, если есть несохранённое (автосохранение) -> false, если не записалось: правка тогда остаётся несохранённой, и
   её запишет следующая правка, «Готово» или переход. Записи идут по одной. */
async function ntFlush() {
  while (NT.busy) await NT.busy;
  if (!NT.saveT || !NT.doc || !NT.cur) return true;
  clearTimeout(NT.saveT); NT.saveT = 0; if (NT.edit && NT.pull) NT.pull();
  const d = NT.doc, r = () => NT.doc === d && $("#nt-res"); let ok = false;
  const run = core.call("ws_write", { path: NT.cur, text: ntCompose(d) }).then(() => { ok = true; }, (e) => { NT.err = e.message; });
  NT.busy = run; await run; if (NT.busy === run) NT.busy = null;
  const box = r();
  if (ok) { if (box && !NT.saveT) { box.className = "res ok"; box.textContent = "Сохранено"; } return true; }
  if (NT.doc === d && !NT.saveT) NT.saveT = 1;
  if (box) { box.className = "res bad"; box.textContent = "Не сохранилось: " + NT.err; } else toast("Не сохранилось: " + NT.err, 4000);
  return false;
}
function ntRename() { NT.ren = ntRename0().finally(() => { NT.ren = null; }); return NT.ren; }   // «Цвет» сразу после названия — дождётся
async function ntRename0() {
  const t = $("#nt-title").value.trim(); if (!t || t === NT.doc.title) return;
  const d = NT.doc; if (!await ntFlush() || NT.doc !== d) return;
  try { const go = core.call("ws_rename", { path: NT.cur, title: t }); NT.busy = go.catch(() => { }); let r; try { r = await go; } finally { NT.busy = null; }
    if (NT.doc !== d) return void ntLoad();
    NT.cur = r.path; d.title = r.path.split("/").pop().replace(/\.md$/, ""); NT.saveT = 1; await ntFlush(); ntLoad(); }
  catch (e) { toast(e.message); if (NT.doc === d && $("#nt-title")) $("#nt-title").value = d.title; }
}
async function ntAdd(files) {
  const d = NT.doc, path = NT.cur; if (!d) return;            // пока файл едет, могли открыть другую заметку — он ляжет в свою
  let put = 0;
  for (const f of files) {
    if (f.size > 20 * 1048576) { toast(`«${f.name}» больше 20 МБ`); continue; }
    const b64 = await new Promise(res => { const fr = new FileReader(); fr.onload = () => res(String(fr.result).split(",")[1] || ""); fr.readAsDataURL(f); });
    try { const r = await core.call("note_attach", { path, name: f.name || "снимок.png", b64 });
      const a = { img: r.kind === "image", name: r.name, link: (/\]\(([^)]+)\)/.exec(r.line) || [])[1], line: r.line };
      if (NT.doc && NT.cur === path) { NT.doc.att.push(a); put++; ntDirty(); ntAtts(); }      // и если за это время ушли и вернулись
      else { const n = ntParse(path, (await core.call("ws_read", { path })).text); n.att.push(a); await core.call("ws_write", { path, text: ntCompose(n) }); } }
    catch (e) { toast(e.message); }
  }
  if (put) await ntFlush();
}
async function ntDelete() {
  const d = NT.doc;
  if (d && (d.meta || {}).locked) return ntLockedNudge();     // замок: не спрашиваем «удалить?» — подсказываем, где открыть
  if (!d || !await ask(`Удалить заметку «${d.title}»${d.att.length ? " вместе с вложениями" : ""}? Она уйдёт в корзину — оттуда её можно вернуть.`)) return;
  try { await core.call("ws_delete", { path: NT.cur }); ntCloseTile(); ntLoad(); } catch (e) { toast(e.message); }   // №1269: плитками — закрыть и окно поверх, а не оставить пустым
}
async function ntNew(title) {
  if (!await ntLeave()) return;
  const named = typeof title === "string" && title.trim();
  if (NT.f.startsWith("@")) NT.f = "";                    // новая — в «Все заметки» (не в Блокнот и не в «Разобрать»)
  try { const r = await core.call("ws_new_note", { title: named || "Новая заметка", folder: NT.f.startsWith("/") ? "Заметки" + "/" + NT.f.slice(1) : "Заметки", text: "" }); $("#nt-q").value = "";
    if (NT.f.startsWith("#")) await core.call("note_meta", { path: r.path, patch: { tags: [NT.f.slice(1)] } }).catch(() => { });   // открыта метка — новая заметка сразу с ней
    await ntOpen(r.path, true); ntLoad();
    setTimeout(() => { const t = named ? $("#nt-text") : $("#nt-title"); if (t) { t.focus(); if (!named) t.select(); } }, 80); } catch (e) { toast(e.message); }
}
function loadNotesPage() { ntLoad(); setTimeout(() => $("#nt-q").focus(), 60); }
/* открыть конкретную заметку (окно напоминания с картинками → ui/app.py open_note, или адрес ?note=…) */
async function ntGoto(path) {
  if (!await ntLeave()) return; NT.cur = path; NT.doc = null; NT.edit = false;        // до перехода: список не откроет первую заметку вместо этой
  const b = $('nav button[data-p="notes"]'); if (b && !b.classList.contains("cur")) b.click();
  $("#nt-q").value = ""; await ntOpen(path); ntLoad();
}
window.ntGoto = ntGoto;
$("#nt-q").oninput = () => { clearTimeout(NT.t); NT.t = setTimeout(ntLoad, 180); };
$("#nt-add").onclick = () => ntNew();
$$("#nt-sort [data-s]").forEach(b => b.onclick = () => { NT.sort = b.dataset.s; try { localStorage.setItem("nt_sort", NT.sort); } catch (e) { } ntLoad(); });
/* Перенос из Google Keep: архив Google Takeout (zip) или распакованная папка — core/keep_import.py */
async function ntKeep() {
  const a = window.pywebview && window.pywebview.api; let path = "";
  if (a && a.pick_file) path = await a.pick_file("Архив Google Takeout (*.zip)");
  if (!path && !(a && a.pick_file)) path = await askText("Путь к архиву Google Takeout (.zip) или к распакованной папке:") || "";
  if (!path) return;
  toast("Переношу заметки из Keep…", 4000);
  try { const r = await core.call("notes_import_keep", { path }); NT.f = ""; await ntLoad();
    toast(r.added ? `Перенесено заметок: ${r.added}${r.skipped ? `, уже были: ${r.skipped}` : ""} — с метками, цветом и закреплёнными` : r.skipped ? `Все заметки уже перенесены (${r.skipped})` : "Заметок в архиве не нашлось", 6000); }
  catch (e) { toast(e.message, 6000); }
}
core.on("keep_import", (e) => toast(`Переношу из Keep: ${e.i} из ${e.n}…`, 2500));
document.addEventListener("paste", (e) => {                 // снимок из буфера — к открытой на правку заметке
  if (e.defaultPrevented || !NT.edit || !$("#p-notes").classList.contains("cur")) return;      // в сам лист — берёт лист
  const fs = [...(e.clipboardData && e.clipboardData.files || [])].filter(f => /^image\//.test(f.type));
  if (fs.length) { e.preventDefault(); ntAdd(fs); }
});
/* голосом записали заметку, пока открыта эта страница, — список освежается сам и видно, что записано (пакет 22.10, №179:
   «непонятно, выполнена ли команда — страница не обновляется»). Правку на месте не перебиваем. */
let ntBump = 0;
function ntLive(e) {
  if (!$("#p-notes") || !$("#p-notes").classList.contains("cur") || NT.edit) return;
  if (e && e.title && e.kind !== "reminder") toast(`Заметка «${e.title}» сохранена`, 2600);
  clearTimeout(ntBump); ntBump = setTimeout(() => { NT.cur = (e && e.path) || NT.cur; ntLoad().then(() => { if (e && e.path) ntOpen(e.path); }).catch(() => { }); }, 300);
}
core.on("note_saved", ntLive);
core.on("notes_changed", () => ntLive(null));
