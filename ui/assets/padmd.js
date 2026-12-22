/* Markdown ⇄ HTML для блокнота у виджета (ui/pad.html): вкладка хранится как обычный Markdown (её читают Obsidian,
   телефон и синхронизация), а правится сразу «как выглядит» — без режима просмотра.
   Понимает: заголовки # … ######, абзацы (перевод строки внутри — как в Obsidian, строкой), списки - * + и 1. с
   вложенностью, задачи - [ ] / - [x], цитаты >, черту ---, блоки кода ```, таблицы | a | b |, картинки ![](…),
   ссылки [текст](адрес) и голые https://…, **жирный**, *курсив*, ~~зачёркнутый~~, ==выделенный==, `код`.
   html2md — обратно из того, что получилось в редакторе (contenteditable), и из вставленного HTML (сайты, Word,
   таблицы) — лишнее отбрасывается. Обе функции чистые: их проверяет tests/pad1020_test.py (туда-обратно без потерь). */
(function () {
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const safeUrl = (u) => /^(https?:|mailto:|tg:|obsidian:)/i.test(u) || (/^[^:]*$/.test(u) && !/^[\\/]{2}/.test(u)) ? u : "#";   // «//сайт» — тоже чужой адрес
  const JS_URL = /^\s*(?:java|vb)script:/i;             // такая «ссылка» — просто текстом, как написана
  // 1.2.11: адрес, который мы не открываем (file:, onenote:, вставленная картинка data:), в файле остаётся как был — рядом, в data-url
  const kept = (u) => safeUrl(u) === "#" && u !== "#" ? ` data-url="${esc(u)}"` : "";

  /* Строка Markdown → HTML. Третья рецензия выпуска 5 (05.11): голые ссылки превращались в <a> регуляркой уже ВНУТРИ
     собранной разметки — https://… в подписи картинки выходил из alt="…", и onerror=… исполнялся в окне блокнота (там
     ключ ядра в адресе). Теперь каждый готовый кусок (код, картинка, ссылка, голая ссылка) сразу уходит в «заглушку»
     \u0001N\u0001, атрибуты собираются только из экранированного текста, а регулярки дальше видят лишь текст и заглушки. */
  /* Четвёртая рецензия: заглушка картинки, попавшая в адрес ссылки ([x](![…](b))), раскрывалась уже внутри href="…" —
     и картинка с onanimationstart выходила из атрибута. Теперь: \u0001 из входа убран сразу; в адрес и alt заглушка не
     попадает (адрес — без \u0001, из alt они вырезаются); подпись ссылки раскрывается сразу при сборке (это содержимое,
     а не атрибут), и в конце заглушки раскрываются ОДИН раз — готовый кусок никогда не содержит заглушек. */
  function inline(t) {
    const parts = [], srcs = [], PH = /\u0001(\d+)\u0001/g;
    const put = (html, src) => { parts.push(html); srcs.push(src || ""); return "\u0001" + (parts.length - 1) + "\u0001"; };
    const open = (x) => x.replace(PH, (_, i) => parts[+i] || "");
    // «5 * 3 * 2», «x == 5 и y == 6» — не оформление: знак с пробелом внутри ничего не открывает и не закрывает; «my__init__file» — слово (1.2.11)
    const emph = (x) => x.replace(/\*\*(?![\s])((?:[^*\n]|\*(?!\*))+?)(?<!\s)\*\*(?!\*)/g, "<strong>$1</strong>").replace(/(?<![\p{L}\p{N}_])__(?!\s)([^_\n]+)(?<!\s)__(?![\p{L}\p{N}_])/gu, "<strong>$1</strong>")
      .replace(/(^|[^*\p{L}\p{N}_])\*(?!\s)([^*\n]+)(?<!\s)\*(?![*\p{L}\p{N}_])/gu, "$1<em>$2</em>").replace(/(^|[^_\p{L}\p{N}])_(?!\s)([^_\n]+)(?<!\s)_(?![_\p{L}\p{N}])/gu, "$1<em>$2</em>")
      .replace(/(?<!~)~~(?![\s~])([^~\n]+)(?<!\s)~~(?!~)/g, "<s>$1</s>").replace(/(?<!=)==(?![\s=])([^=\n]+)(?<!\s)==(?!=)/g, "<mark>$1</mark>");
    t = String(t == null ? "" : t).replace(/[\u0000-\u0002]/g, "");
    t = t.replace(/`([^`\n]+)`/g, (_, c) => put(`<code>${esc(c)}</code>`, "`" + c + "`"));
    t = t.replace(/!?\[\[[^\]\n\u0001]+\]\]/g, (m) => put(esc(m), m));              // [[ссылка Obsidian]] — как написана, «__» внутри — не жирный
    // 1.1.92: файл вкладки — плашкой (код в подписи — исходным текстом, ревью) («📎 [архив.zip](Вложения/…)», core/pad.py attach); адрес сети — обычной ссылкой
    t = t.replace(/📎\s*\[([^\]\n]+)\]\(([^)\s\u0001:]+)\)/g, (_, a, u) => { const n = a.replace(PH, (_, i) => srcs[+i] || "");
      return put(`<span class="pfile" contenteditable="false" data-file="${esc(u)}" data-name="${esc(n)}"><span class="pf-n">${esc(n)}</span><span class="pf-s"></span></span>`); });
    t = t.replace(/!\[([^\]\n]*)\]\(([^)\s\u0001]+)\)/g, (m, a, u) => JS_URL.test(u) ? m : put(`<img alt="${esc(a.replace(PH, ""))}" data-src="${esc(safeUrl(u))}"${kept(u)}>`));
    t = t.replace(/\[([^\]\n]+)\]\(([^)\s\u0001]+)\)/g, (m, a, u) => JS_URL.test(u) ? m : put(`<a href="${esc(safeUrl(u))}"${kept(u)}>${open(emph(esc(a)))}</a>`));
    t = t.replace(/(^|[\s(>])((?:https?:\/\/)[^\s<>()"\u0001]+[^\s<>()".,;:!?'\u0001])/g, (m, pre, u) => pre + put(`<a href="${esc(u)}">${esc(u)}</a>`));
    return open(emph(esc(t)));
  }
  const LI = /^(\s*)([-*+]|\d+[.)])\s+(?:\[([ xXхХ])\]\s+)?(.*)$/;
  const cells = (l) => l.trim().replace(/^\|/, "").replace(/\|$/, "").split(/(?<!\\)\|/).map(c => c.trim().replace(/\\\|/g, "|"));
  /* перевод строки в ячейке таблицы — «<br>», как в GitHub и Obsidian (№ пакета 17.11, владелец: «переношу каждую строку
     на новую, а потом оно опять слипается» — раньше переводы в ячейке при сохранении становились пробелами) */
  const cell = (c) => c.split(/<br\s*\/?>/i).map(inline).join("<br>");
  const isTableSep = (l) => /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/.test(l || "") && /\|/.test(l || "") || /^\s*\|\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/.test(l || "");

  /* Ограждение кода: ``` или ~~~ (три и больше), с отступом до трёх пробелов; закрывает такое же, не короче. С отступом,
     тильдами или подписью после языка («```js title=…») — только если есть чем закрыть, иначе это просто текст. */
  const FENCE = /^( {0,3})(`{3,}|~{3,})[ \t]*([\w+-]*)([^`~]*)$/;
  function fenceAt(L, i, strip) {                          // -> {lang, info, mark, code: [строки], next} | null; strip(l) — снять отступ пункта списка
    const m = FENCE.exec(strip ? strip(L[i]) : L[i]); if (!m) return null;
    const end = new RegExp(`^ {0,3}\\${m[2][0]}{${m[2].length},}\\s*$`), cut = new RegExp(`^ {0,${m[1].length}}`);
    let j = i + 1; while (j < L.length && !end.test(strip ? strip(L[j]) : L[j])) j++;
    if (j >= L.length && (m[4].trim() || m[1] || strip || m[2][0] === "~")) return null;
    return { lang: m[3], info: m[4].trim() ? m[4].trimEnd() : "", mark: m[2], next: j + 1, open: j >= L.length, code: L.slice(i + 1, j).map(l => (strip ? strip(l) : l).replace(cut, "")) };
  }
  const preHtml = (f) => `<pre data-lang="${esc(f.lang)}"${f.info ? ` data-info="${esc(f.info)}"` : ""}${f.mark && f.mark !== "```" ? ` data-fence="${f.mark}"` : ""}><code>${esc(f.code.join("\n"))}</code></pre>`;

  /* Пустые строки между абзацами (владелец 25.11: «если были переходы на следующую строку — после обновления Лиры они
     исчезают»). В Markdown пустые строки схлопываются, поэтому пустой абзац записываем строкой из одного неразрывного
     пробела: Obsidian и другие показывают её пустой строкой, а блокнот читает обратно как пустой абзац. */
  const EMPTY = "\u00a0";
  const GAL = /^\s*!\[[^\]\n]*\]\([^)\s]+\)(?:\s*!\[[^\]\n]*\]\([^)\s]+\)){1,}\s*$/;
  const lines = (md) => String(md || "").replace(/\r\n?/g, "\n").split("\n");
  const md2html = (md) => render(lines(md), {}).map(b => b.html).join("");

  /* Разбор по блокам -> [{html, from, to}] (строки исходного текста). o.bare — «голый» код [[с, по, язык]] (rich.js codeRanges);
     o.ln — номер первой строки: у пунктов списка — data-ln (галочка при чтении меняет ровно эту строку). */
  function render(L, o) {
    const out = [], bare = new Map((o.bare || []).map(r => [r[0], r]));
    let i = 0;
    const plain = (k) => L[k].trim() && !bare.has(k) && !/^(#{1,6}\s|\s*>)/.test(L[k]) && !fenceAt(L, k) && !/^```\s*[\w+-]*\s*$/.test(L[k]) && !LI.test(L[k])
      && !(/\|/.test(L[k]) && isTableSep(L[k + 1])) && !/^\s*(-{3,}|\*{3,}|_{3,})\s*$/.test(L[k]);
    const one = () => {
      const l = L[i]; let m;
      if (bare.has(i)) { const [a, z, lang] = bare.get(i); i = z + 1; return preHtml({ lang: lang === "text" ? "" : lang, code: L.slice(a, z + 1) }); }
      if (l === EMPTY) { i++; return "<p><br></p>"; }                             // пустая строка, которую человек оставил (25.11)
      const f = fenceAt(L, i);
      if (f) { i = Math.min(f.next, L.length); if (f.open) o.open = true; return preHtml(f); }      // блок кода; open — не закрыт до конца заметки
      if ((m = /^(#{1,6})\s+(.*)$/.exec(l))) { i++; return `<h${m[1].length}>${inline(m[2])}</h${m[1].length}>`; }
      if (/^\s*(-{3,}|\*{3,}|_{3,})\s*$/.test(l)) { i++; return "<hr>"; }
      if (/\|/.test(l) && isTableSep(L[i + 1])) {                                // таблица
        const head = cells(l), sep = cells(L[i + 1]), al = sep.some(c => /:/.test(c)) ? ` data-al="${esc(sep.map(c => (/^:/.test(c) ? ":" : "") + "---" + (/:$/.test(c) ? ":" : "")).join("|"))}"` : ""; i += 2;
        let rows = "";
        while (i < L.length && /\|/.test(L[i]) && L[i].trim()) { rows += "<tr>" + cells(L[i]).map(c => `<td>${cell(c)}</td>`).join("") + "</tr>"; i++; }
        return `<table${al}><thead><tr>${head.map(h => `<th>${cell(h)}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table>`;
      }
      if (/^\s*>/.test(l)) {                                                       // цитата
        const buf = [], at = i;
        while (i < L.length && /^\s*>/.test(L[i])) buf.push(L[i++].replace(/^\s*>\s?/, ""));
        return `<blockquote>${render(buf, { ln: o.ln == null ? null : o.ln + at }).map(b => b.html).join("")}</blockquote>`;
      }
      if (LI.test(l)) {                                                            // список (с вложенностью); другой вид или меньший отступ — уже следующий
        const items = [];
        while (i < L.length && !bare.has(i) && (m = LI.exec(L[i]))) {
          const ind = m[1].replace(/\t/g, "    ").length, ol = /\d/.test(m[2]);
          if (items.length && (ind < items[0].ind || (ind === items[0].ind && ol !== items[0].ol))) break;
          const it = { ind, ol, b: m[2][0], task: m[3] != null, done: /[xх]/i.test(m[3] || ""), text: [m[4]], start: parseInt(m[2], 10), par: /\)/.test(m[2]), ln: o.ln == null ? null : o.ln + i };
          items.push(it); i++;
          const own = ind + m[2].length + 1, strip = (x) => x.replace(/\t/g, "    ").replace(new RegExp(`^ {0,${own}}`), "");   // отступ кода внутри пункта — остаётся
          while (i < L.length && !bare.has(i) && L[i].trim() && /^(?: {2,}|\t)/.test(L[i])) {
            const f2 = fenceAt(L, i, strip);                                       // код внутри пункта — кодом: ни жирного, ни списков в нём
            if (f2) { it.text.push(f2); i = f2.next; continue; }
            if (LI.test(L[i])) break;
            it.text.push(strip(L[i++]).trimEnd());
          }
        }
        return list(items, 0, items[0].ind).html;
      }
      const buf = [];                                                              // абзац: строки — через перевод строки
      while (i < L.length && plain(i)) buf.push(L[i++]);
      if (!buf.length) buf.push(L[i++]);       // строку не взял никто («> ```[») — абзацем, иначе цикл без конца (рецензия 5e)
      // 1.1.92: строка из одних картинок (их две и больше) — рядом миниатюр; по щелчку — во весь экран
      return buf.length === 1 && GAL.test(buf[0]) ? `<p class="pgal">${inline(buf[0])}</p>` : `<p>${buf.map(inline).join("<br>")}</p>`;
    };
    while (i < L.length) {
      if (L[i] !== EMPTY && !L[i].trim()) { i++; continue; }
      const from = i, html = one(); out.push({ html, from, to: i });
    }
    return out;
  }
  function list(items, k, ind) {
    let html = "", j = k;
    const ol = items[k].ol, st = items[k].start;
    html += ol ? `<ol${st !== 1 ? ` start="${st}"` : ""}${items[k].par ? ' data-p="1"' : ""}>` : `<ul${items[k].b !== "-" ? ` data-b="${items[k].b}"` : ""}>`;
    while (j < items.length && items[j].ind >= ind) {
      const it = items[j];
      if (it.ind > ind) { const sub = list(items, j, it.ind); html = html.replace(/<\/li>$/, "") + sub.html + "</li>"; j = sub.next; continue; }
      if (it.ol !== ol && j > k) break;
      let body = "", nl = false;
      for (const x of it.text) { if (typeof x === "string") { body += (nl ? "<br>" : "") + inline(x); nl = true; } else { body += preHtml(x); nl = false; } }
      const ln = it.ln == null ? "" : ` data-ln="${it.ln}"`;
      html += it.task ? `<li class="task" data-done="${it.done ? 1 : 0}"${ln}>${body || "<br>"}</li>` : `<li${ln}>${body || "<br>"}</li>`;
      j++;
    }
    html += ol ? "</ol>" : "</ul>";
    if (j < items.length && items[j].ind >= ind && j > k) {                    // другой вид списка дальше — отдельным списком
      const rest = list(items, j, ind); return { html: html + rest.html, next: rest.next };
    }
    return { html, next: j };
  }

  /* ---------- нетронутое — как было (1.2.11) ----------
     Лист открывают на чужих заметках (Obsidian, Google Keep): у них своя разметка, и правка одного слова не должна
     переписывать весь файл. load() запоминает исходный текст каждого блока (data-k) и что из него получилось бы; html2md()
     видит, что блок не меняли, и отдаёт исходный текст байт в байт — вместе с пустыми строками вокруг. Меняется только то, что
     правил человек. Запас — на последние 60 открытий; нет его — обычная запись. */
  const SRC = new Map(); let gen = 0;
  function load(md, bare) {
    const L = lines(md), opt = { bare, ln: 0 }, B = render(L, opt), g = ++gen, t = document.createElement("template");
    t.innerHTML = B.map((b, n) => b.html.replace(/^<(\w+)/, `<$1 data-k="${g}-${n}"`)).join("");
    const list = B.map((b, n) => ({ raw: L.slice(b.from, b.to).join("\n"), gap: "\n" + (B[n + 1] ? L.slice(b.to, B[n + 1].from).map(x => x + "\n").join("") : "") }));
    if (opt.open && list.length) list[list.length - 1].open = true;
    for (const el of t.content.children) { const n = +(el.getAttribute("data-k") || "").split("-")[1]; if (list[n]) list[n].canon = block(el, 0); }
    SRC.set(g, list); if (SRC.size > 60) SRC.delete(SRC.keys().next().value);
    return t.innerHTML;
  }
  const known = (el) => { const m = /^(\d+)-(\d+)$/.exec(el.getAttribute("data-k") || ""), l = m && SRC.get(+m[1]); return l && l[+m[2]] ? { g: +m[1], n: +m[2], s: l[+m[2]] } : null; };

  /* ---------- обратно: DOM → Markdown ---------- */
  const BLOCK = /^(P|DIV|H[1-6]|UL|OL|LI|BLOCKQUOTE|PRE|TABLE|THEAD|TBODY|TR|HR|SECTION|ARTICLE|HEADER|FOOTER|FIGURE|MAIN|ASIDE|NAV|DL|DT|DD|ADDRESS|FIGCAPTION|DETAILS|SUMMARY)$/;
  const INNER = "p, div, h1, h2, h3, h4, h5, h6, ul, ol, blockquote, pre, table, hr, section, article, main, dl";
  // абзацы внутри строчной обёртки (Google Документы кладут весь текст в <b>, сайты — в <span>) — это блоки, а не одна строка
  const boxed = (n) => n.nodeType === 1 && !BLOCK.test(n.tagName) && !(n.classList && n.classList.contains("pfile")) && !!n.querySelector(INNER);
  function inl(n) {
    if (n.nodeType === 3) return n.nodeValue.replace(/\u00a0/g, " ").replace(/\u200b/g, "").replace(/\n+/g, " ");
    if (n.nodeType !== 1) return "";
    const t = n.tagName, kids = () => [...n.childNodes].map(inl).join("");
    if (t === "BR") return "\n";
    if (n.classList && n.classList.contains("pfile")) { const f = n.getAttribute("data-file") || ""; return f ? `📎 [${(n.getAttribute("data-name") || "файл").replace(/[\[\]]/g, "")}](${f.replace(/ /g, "%20")})` : ""; }
    if (t === "IMG") { const own = n.getAttribute("data-url"), s = own || n.getAttribute("data-src") || n.getAttribute("src") || ""; return s && (own || !/^data:/.test(s)) ? `![${(n.hasAttribute("data-alt") ? n.getAttribute("data-alt") : n.getAttribute("alt") || "").replace(/[\[\]]/g, "")}](${s})` : ""; }
    if (t === "A") { const h = n.getAttribute("data-url") || n.getAttribute("href") || "", x = kids(); return !h || h === "#" ? x : (x.trim() === h && /^https?:/i.test(h) ? h : `[${x.trim() || h}](${h.replace(/ /g, "%20")})`); }
    if (t === "STRONG" || t === "B") { const x = kids(); return x.trim() ? wrap(x, "**") : x; }
    if (t === "EM" || t === "I") { const x = kids(); return x.trim() ? wrap(x, "*") : x; }
    if (t === "S" || t === "DEL" || t === "STRIKE") { const x = kids(); return x.trim() ? wrap(x, "~~") : x; }
    if (t === "MARK") { const x = kids(); return x.trim() ? wrap(x, "==") : x; }
    if (t === "CODE") return "`" + n.textContent.replace(/\u200b/g, "") + "`";
    if (t === "SCRIPT" || t === "STYLE" || t === "TEMPLATE") return "";
    if (BLOCK.test(t)) return blocks(n).trim();                                  // блок внутри строки (вставка) — текстом
    return kids();
  }
  const wrap = (x, m) => { const a = x.match(/^\s*/)[0], b = x.match(/\s*$/)[0]; return a + m + x.trim() + m + b; };
  /* код: перевод строки в редакторе — и «\n», и <br> (их ставит сам движок по Enter и при вставке) */
  function codeText(n) {
    let o = "";
    const go = (x) => { for (const c of x.childNodes) {
      if (c.nodeType === 3) o += c.nodeValue;
      else if (c.nodeName === "BR") o += "\n";
      else if (c.nodeType === 1) { const bl = /^(P|DIV|LI)$/.test(c.tagName); if (bl && o && !o.endsWith("\n")) o += "\n"; go(c); if (bl && c.nextSibling && !o.endsWith("\n")) o += "\n"; } } };
    go(n); return o.replace(/\u200b/g, "").replace(/\n$/, "");
  }
  function pieces(root, depth, keepEmpty) {               // -> [{t, same, g, n, gap}] по блокам
    const parts = []; let line = "";
    const flush = () => { if (line.replace(/\n/g, "").trim()) parts.push({ t: tidyEnds(line.replace(/\n+$/, "")) }); line = ""; };
    for (const n of root.childNodes) {
      if (boxed(n)) { flush(); parts.push(...pieces(n, depth, false)); }
      else if (n.nodeType === 1 && BLOCK.test(n.tagName) && n.tagName !== "LI") {
        flush(); const b = block(n, depth), k = known(n);
        if (k && b === k.s.canon) parts.push({ t: k.s.raw, same: true, g: k.g, n: k.n, gap: k.s.gap, open: k.s.open, raw2: b });
        else if (b !== null && b !== "") parts.push({ t: b, g: k && k.g, n: k && k.n, gap: k && k.s.gap });
        else if (keepEmpty && /^(P|DIV)$/.test(n.tagName) && !n.querySelector("img,table,hr")) parts.push({ t: EMPTY });   // пустая строка — сохраняем
      }
      else line += inl(n);
    }
    flush();
    return parts;
  }
  const tidyEnds = (t) => t.replace(/[ \t]+$/gm, "").replace(/\n{3,}/g, "\n\n");
  const join = (P) => P.map((p, i) => { const q = P[i + 1]; if (!q) return p.t;
    if (p.open) return p.raw2 + "\n\n";                                           // код без закрывающих ```, а под ним что-то дописали — закрыть, иначе оно стало бы кодом
    // соседи остались соседями — между ними столько же пустых строк, сколько было; вплотную («# Тема» и сразу текст) — если так же верно
    const near = p.g && p.g === q.g && q.n === p.n + 1 && p.gap && (p.gap !== "\n" || (p.same && q.same) || /^#{1,6} [^\n]*$/.test(p.t));
    return p.t + (near ? p.gap : "\n\n"); }).join("");
  const blocks = (root, depth = 0) => join(pieces(root, depth, false));
  function block(n, depth) {
    const t = n.tagName;
    if (/^H[1-6]$/.test(t)) { const lv = +t[1]; const x = [...n.childNodes].map(inl).join("").replace(/\n/g, " ").trim(); return x ? "#".repeat(lv) + " " + x : ""; }
    if (t === "HR") return "---";
    if (n.classList && n.classList.contains("dw-diagram")) return "```mermaid\n" + (n.getAttribute("data-src") || "").trim() + "\n```";   // схема в блокноте (padai.js)
    if (t === "PRE") { const c = codeText(n); let f = n.getAttribute("data-fence") || "```"; while (new RegExp(`^ {0,3}\\${f[0]}{${f.length},}`, "m").test(c)) f += f[0];
      return f + (n.getAttribute("data-lang") || "") + (n.getAttribute("data-info") || "") + "\n" + c + "\n" + f; }
    if (t === "BLOCKQUOTE") return blocks(n, depth).split("\n").map(l => "> " + l).join("\n");
    if (t === "UL" || t === "OL") return lst(n, 0);
    if (t === "TABLE") return table(n);
    // ряд — только если в нём одни картинки: набранный между миниатюрами текст не теряется (ревью 1.1.92) — обычный абзац
    if (n.classList && n.classList.contains("pgal") && ![...n.childNodes].some(k => k.nodeType === 1 ? k.tagName !== "IMG" : k.nodeValue.trim()))
      return [...n.querySelectorAll("img")].map(inl).filter(Boolean).join(" ");
    return blocks(n, depth);                                                      // P, DIV и прочие — их содержимое
  }
  function lst(n, ind) {
    const ol = n.tagName === "OL", st = parseInt(n.getAttribute("start") || "1", 10); let k = Number.isNaN(st) ? 1 : st;
    const out = [], bul = /^[*+]$/.test(n.getAttribute("data-b") || "") ? n.getAttribute("data-b") : "-";
    for (const li of n.children) {
      if (li.tagName !== "LI") { if (li.tagName === "UL" || li.tagName === "OL") out.push(lst(li, ind + 2)); continue; }
      let text = "", subs = [], nl = false;
      // вложенное — под текстом пункта: два пробела под «1.» Obsidian вложенным не считает
      const num = ol ? `${k++}${n.getAttribute("data-p") ? ")" : "."}` : bul, deep = ind + num.length + 1;
      for (const c of li.childNodes) {
        if (c.nodeType === 1 && (c.tagName === "UL" || c.tagName === "OL")) subs.push(lst(c, deep));
        else if ((c.nodeType === 1 && BLOCK.test(c.tagName)) || boxed(c)) { const b = c.tagName === "PRE" ? block(c, 0) : blocks(c); if (b) { text += (text && !text.endsWith("\n") ? "\n" : "") + b; nl = true; } }
        else { const x = inl(c); if (x) { text += (nl && !x.startsWith("\n") ? "\n" : "") + x; nl = false; } }
      }
      const task = li.classList.contains("task");
      const mark = num + (task ? (li.getAttribute("data-done") === "1" ? " [x]" : " [ ]") : "");
      const L = text.replace(/\n+$/, "").split("\n");
      out.push(" ".repeat(ind) + mark + " " + (L[0] || "") + L.slice(1).map(l => "\n" + (l ? " ".repeat(deep) + l : "")).join(""));
      out.push(...subs);
    }
    return out.join("\n");
  }
  function table(n) {
    const rows = [...n.querySelectorAll("tr")].map(tr => [...tr.children].map(c => [...c.childNodes].map(k => k.nodeType === 1 && BLOCK.test(k.tagName) ? "\n" + inl(k) + "\n" : inl(k)).join("").trim().replace(/\n+/g, "<br>").replace(/\|/g, "\\|")));
    if (!rows.length) return "";
    const w = Math.max(...rows.map(r => r.length));
    rows.forEach(r => { while (r.length < w) r.push(""); });
    const al = (n.getAttribute("data-al") || "").split("|");                      // выравнивание столбцов — каким было
    return [rows[0], rows[0].map((_, k) => /^:?---:?$/.test(al[k] || "") ? al[k] : "---"), ...rows.slice(1)].map(r => "| " + r.join(" | ") + " |").join("\n");
  }
  function html2md(rootOrHtml) {
    let root = rootOrHtml;
    if (typeof rootOrHtml === "string") { root = document.createElement("div"); root.innerHTML = rootOrHtml; }
    const P = pieces(root, 0, true);
    while (P.length && P[0].t === EMPTY && !P[0].same) P.shift();                                 // в начале и в конце пустые строки не нужны
    while (P.length && P[P.length - 1].t === EMPTY) P.pop();
    return join(P).replace(/^(?:[ \t]*\n)+/, "").trimEnd() + "\n";
  }
  window.PadMD = { md2html, load, html2md, inline };
})();
