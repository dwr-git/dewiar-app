/* Markdown ⇄ HTML для блокнота у виджета (ui/pad.html): вкладка хранится как обычный Markdown (её читают Obsidian,
   телефон и синхронизация), а правится сразу «как выглядит» — без режима просмотра.
   Понимает: заголовки # ## ###, абзацы (перевод строки внутри — как в Obsidian, строкой), списки - * + и 1. с
   вложенностью, задачи - [ ] / - [x], цитаты >, черту ---, блоки кода ```, таблицы | a | b |, картинки ![](…),
   ссылки [текст](адрес) и голые https://…, **жирный**, *курсив*, ~~зачёркнутый~~, ==выделенный==, `код`.
   html2md — обратно из того, что получилось в редакторе (contenteditable), и из вставленного HTML (сайты, Word,
   таблицы) — лишнее отбрасывается. Обе функции чистые: их проверяет tests/pad1020_test.py (туда-обратно без потерь). */
(function () {
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const safeUrl = (u) => /^(https?:|mailto:|tg:|obsidian:)/i.test(u) || /^[^:]*$/.test(u) ? u : "#";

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
    const emph = (x) => x.replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>").replace(/__([^_\n]+)__/g, "<strong>$1</strong>")
      .replace(/(^|[^*\w])\*([^*\n]+)\*(?![*\w])/g, "$1<em>$2</em>").replace(/(^|[^_\w])_([^_\n]+)_(?![_\w])/g, "$1<em>$2</em>")
      .replace(/~~([^~\n]+)~~/g, "<s>$1</s>").replace(/==([^=\n]+)==/g, "<mark>$1</mark>");
    t = String(t == null ? "" : t).replace(/[\u0000-\u0002]/g, "");
    t = t.replace(/`([^`\n]+)`/g, (_, c) => put(`<code>${esc(c)}</code>`, "`" + c + "`"));
    // 1.1.92: файл вкладки — плашкой (код в подписи — исходным текстом, ревью) («📎 [архив.zip](Вложения/…)», core/pad.py attach); адрес сети — обычной ссылкой
    t = t.replace(/📎\s*\[([^\]\n]+)\]\(([^)\s\u0001:]+)\)/g, (_, a, u) => { const n = a.replace(PH, (_, i) => srcs[+i] || "");
      return put(`<span class="pfile" contenteditable="false" data-file="${esc(u)}" data-name="${esc(n)}"><span class="pf-n">${esc(n)}</span><span class="pf-s"></span></span>`); });
    t = t.replace(/!\[([^\]\n]*)\]\(([^)\s\u0001]+)\)/g, (_, a, u) => put(`<img alt="${esc(a.replace(PH, ""))}" data-src="${esc(safeUrl(u))}">`));
    t = t.replace(/\[([^\]\n]+)\]\(([^)\s\u0001]+)\)/g, (_, a, u) => put(`<a href="${esc(safeUrl(u))}">${open(emph(esc(a)))}</a>`));
    t = t.replace(/(^|[\s(>])((?:https?:\/\/)[^\s<>()"\u0001]+[^\s<>()".,;:!?'\u0001])/g, (m, pre, u) => pre + put(`<a href="${esc(u)}">${esc(u)}</a>`));
    return open(emph(esc(t)));
  }
  const LI = /^(\s*)([-*+]|\d+[.)])\s+(?:\[([ xX])\]\s+)?(.*)$/;
  const cells = (l) => l.trim().replace(/^\|/, "").replace(/\|$/, "").split(/(?<!\\)\|/).map(c => c.trim().replace(/\\\|/g, "|"));
  /* перевод строки в ячейке таблицы — «<br>», как в GitHub и Obsidian (№ пакета 17.11, владелец: «переношу каждую строку
     на новую, а потом оно опять слипается» — раньше переводы в ячейке при сохранении становились пробелами) */
  const cell = (c) => c.split(/<br\s*\/?>/i).map(inline).join("<br>");

  /* Пустые строки между абзацами (владелец 25.11: «если были переходы на следующую строку — после обновления Лиры они
     исчезают»). В Markdown пустые строки схлопываются, поэтому пустой абзац записываем строкой из одного неразрывного
     пробела: Obsidian и другие показывают её пустой строкой, а блокнот читает обратно как пустой абзац. */
  const EMPTY = "\u00a0";
  const GAL = /^\s*!\[[^\]\n]*\]\([^)\s]+\)(?:\s*!\[[^\]\n]*\]\([^)\s]+\)){1,}\s*$/;
  function md2html(md) {
    const L = String(md || "").replace(/\r\n?/g, "\n").split("\n");
    let out = "", i = 0;
    const isTableSep = (l) => /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/.test(l || "") && /\|/.test(l || "");
    while (i < L.length) {
      const l = L[i];
      if (l === EMPTY) { out += "<p><br></p>"; i++; continue; }   // пустая строка, которую человек оставил (25.11)
      if (!l.trim()) { i++; continue; }
      let m;
      if ((m = /^```\s*([\w+-]*)\s*$/.exec(l))) {                                 // блок кода
        const buf = []; i++;
        while (i < L.length && !/^```\s*$/.test(L[i])) buf.push(L[i++]);
        i++;
        out += `<pre data-lang="${esc(m[1])}"><code>${esc(buf.join("\n"))}</code></pre>`;
        continue;
      }
      if ((m = /^(#{1,3})\s+(.*)$/.exec(l))) { out += `<h${m[1].length}>${inline(m[2])}</h${m[1].length}>`; i++; continue; }
      if (/^\s*(-{3,}|\*{3,}|_{3,})\s*$/.test(l)) { out += "<hr>"; i++; continue; }
      if (/\|/.test(l) && isTableSep(L[i + 1])) {                                // таблица
        const head = cells(l); i += 2;
        let rows = "";
        while (i < L.length && /\|/.test(L[i]) && L[i].trim()) { rows += "<tr>" + cells(L[i]).map(c => `<td>${cell(c)}</td>`).join("") + "</tr>"; i++; }
        out += `<table><thead><tr>${head.map(c => `<th>${cell(c)}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table>`;
        continue;
      }
      if (/^\s*>/.test(l)) {                                                       // цитата
        const buf = [];
        while (i < L.length && /^\s*>/.test(L[i])) buf.push(L[i++].replace(/^\s*>\s?/, ""));
        out += `<blockquote>${md2html(buf.join("\n"))}</blockquote>`;
        continue;
      }
      if (LI.test(l)) {                                                            // списки (с вложенностью)
        const items = [];
        while (i < L.length && (m = LI.exec(L[i]))) {
          const ind = m[1].replace(/\t/g, "    ").length;
          items.push({ ind, ol: /\d/.test(m[2]), task: m[3] != null, done: /x/i.test(m[3] || ""), text: m[4], start: parseInt(m[2], 10) });
          i++;
          while (i < L.length && L[i].trim() && !LI.test(L[i]) && /^\s{2,}/.test(L[i])) items[items.length - 1].text += "\n" + L[i++].trim();
        }
        out += list(items, 0, items.length ? items[0].ind : 0).html;
        continue;
      }
      const buf = [];                                                              // абзац: строки — через перевод строки
      while (i < L.length && L[i].trim() && !/^(#{1,3}\s|```|\s*>)/.test(L[i]) && !LI.test(L[i]) && !(/\|/.test(L[i]) && isTableSep(L[i + 1]))
             && !/^\s*(-{3,}|\*{3,}|_{3,})\s*$/.test(L[i])) buf.push(L[i++]);
      if (!buf.length) buf.push(L[i++]);       // строку не взял никто (```js {1,3}, «> ```[») — абзацем, иначе цикл без конца (рецензия 5e)
      // 1.1.92: строка из одних картинок (их две и больше) — рядом миниатюр; по щелчку — во весь экран
      out += buf.length === 1 && GAL.test(buf[0]) ? `<p class="pgal">${inline(buf[0])}</p>` : `<p>${buf.map(inline).join("<br>")}</p>`;
    }
    return out;
  }
  function list(items, k, ind) {
    let html = "", j = k;
    const ol = items[k].ol;
    html += ol ? `<ol${items[k].start > 1 ? ` start="${items[k].start}"` : ""}>` : "<ul>";
    while (j < items.length && items[j].ind >= ind) {
      const it = items[j];
      if (it.ind > ind) { const sub = list(items, j, it.ind); html = html.replace(/<\/li>$/, "") + sub.html + "</li>"; j = sub.next; continue; }
      if (it.ol !== ol && j > k) break;
      const body = it.text.split("\n").map(inline).join("<br>") || "<br>";
      html += it.task ? `<li class="task" data-done="${it.done ? 1 : 0}">${body}</li>` : `<li>${body}</li>`;
      j++;
    }
    html += ol ? "</ol>" : "</ul>";
    if (j < items.length && items[j].ind >= ind && j > k) {                    // другой вид списка дальше — отдельным списком
      const rest = list(items, j, ind); return { html: html + rest.html, next: rest.next };
    }
    return { html, next: j };
  }

  /* ---------- обратно: DOM → Markdown ---------- */
  const BLOCK = /^(P|DIV|H[1-6]|UL|OL|LI|BLOCKQUOTE|PRE|TABLE|THEAD|TBODY|TR|HR|SECTION|ARTICLE|HEADER|FOOTER|FIGURE)$/;
  function inl(n) {
    if (n.nodeType === 3) return n.nodeValue.replace(/ /g, " ").replace(/\n+/g, " ");
    if (n.nodeType !== 1) return "";
    const t = n.tagName, kids = () => [...n.childNodes].map(inl).join("");
    if (t === "BR") return "\n";
    if (n.classList && n.classList.contains("pfile")) { const f = n.getAttribute("data-file") || ""; return f ? `📎 [${(n.getAttribute("data-name") || "файл").replace(/[\[\]]/g, "")}](${f.replace(/ /g, "%20")})` : ""; }
    if (t === "IMG") { const s = n.getAttribute("data-src") || n.getAttribute("src") || ""; return s && !/^data:/.test(s) ? `![${(n.getAttribute("alt") || "").replace(/[\[\]]/g, "")}](${s})` : ""; }
    if (t === "A") { const h = n.getAttribute("href") || "", x = kids(); return !h || h === "#" ? x : (x.trim() === h ? h : `[${x.trim() || h}](${h.replace(/ /g, "%20")})`); }
    if (t === "STRONG" || t === "B") { const x = kids(); return x.trim() ? wrap(x, "**") : x; }
    if (t === "EM" || t === "I") { const x = kids(); return x.trim() ? wrap(x, "*") : x; }
    if (t === "S" || t === "DEL" || t === "STRIKE") { const x = kids(); return x.trim() ? wrap(x, "~~") : x; }
    if (t === "MARK") { const x = kids(); return x.trim() ? wrap(x, "==") : x; }
    if (t === "CODE") return "`" + n.textContent + "`";
    if (t === "SCRIPT" || t === "STYLE" || t === "TEMPLATE") return "";
    if (BLOCK.test(t)) return blocks(n).trim();                                  // блок внутри строки (вставка) — текстом
    return kids();
  }
  const wrap = (x, m) => { const a = x.match(/^\s*/)[0], b = x.match(/\s*$/)[0]; return a + m + x.trim() + m + b; };
  function blocks(root, depth = 0, keepEmpty = false) {
    const parts = [];
    let line = "";
    const flush = () => { if (line.replace(/\n/g, "").trim()) parts.push(line.replace(/\n+$/, "")); line = ""; };
    for (const n of root.childNodes) {
      if (n.nodeType === 1 && BLOCK.test(n.tagName) && n.tagName !== "LI") {
        flush(); const b = block(n, depth);
        if (b !== null && b !== "") parts.push(b);
        else if (keepEmpty && /^(P|DIV)$/.test(n.tagName) && !n.querySelector("img,table,hr")) parts.push(EMPTY);   // пустая строка — сохраняем
      }
      else line += inl(n);
    }
    flush();
    return parts.join("\n\n");
  }
  function block(n, depth) {
    const t = n.tagName;
    if (/^H[1-6]$/.test(t)) { const lv = Math.min(3, +t[1]); const x = [...n.childNodes].map(inl).join("").replace(/\n/g, " ").trim(); return x ? "#".repeat(lv) + " " + x : ""; }
    if (t === "HR") return "---";
    if (n.classList && n.classList.contains("dw-diagram")) return "```mermaid\n" + (n.getAttribute("data-src") || "").trim() + "\n```";   // схема в блокноте (padai.js)
    if (t === "PRE") { const c = n.textContent.replace(/\n$/, ""); return "```" + (n.getAttribute("data-lang") || "") + "\n" + c + "\n```"; }
    if (t === "BLOCKQUOTE") return blocks(n, depth).split("\n").map(l => "> " + l).join("\n");
    if (t === "UL" || t === "OL") return lst(n, 0);
    if (t === "TABLE") return table(n);
    // ряд — только если в нём одни картинки: набранный между миниатюрами текст не теряется (ревью 1.1.92) — обычный абзац
    if (n.classList && n.classList.contains("pgal") && ![...n.childNodes].some(k => k.nodeType === 1 ? k.tagName !== "IMG" : k.nodeValue.trim()))
      return [...n.querySelectorAll("img")].map(inl).filter(Boolean).join(" ");
    return blocks(n, depth);                                                      // P, DIV и прочие — их содержимое
  }
  function lst(n, ind) {
    const ol = n.tagName === "OL"; let k = parseInt(n.getAttribute("start") || "1", 10) || 1;
    const out = [];
    for (const li of n.children) {
      if (li.tagName !== "LI") { if (li.tagName === "UL" || li.tagName === "OL") out.push(lst(li, ind + 2)); continue; }
      let text = "", subs = [];
      for (const c of li.childNodes) {
        if (c.nodeType === 1 && (c.tagName === "UL" || c.tagName === "OL")) subs.push(lst(c, ind + 2));
        else if (c.nodeType === 1 && BLOCK.test(c.tagName)) text += (text ? "\n" : "") + blocks(c);
        else text += inl(c);
      }
      const task = li.classList.contains("task");
      const mark = (ol ? `${k++}.` : "-") + (task ? (li.getAttribute("data-done") === "1" ? " [x]" : " [ ]") : "");
      const lines = text.replace(/\n+$/, "").split("\n");
      out.push(" ".repeat(ind) + mark + " " + (lines[0] || "") + lines.slice(1).map(l => "\n" + " ".repeat(ind + 2) + l).join(""));
      out.push(...subs);
    }
    return out.join("\n");
  }
  function table(n) {
    const rows = [...n.querySelectorAll("tr")].map(tr => [...tr.children].map(c => [...c.childNodes].map(k => k.nodeType === 1 && BLOCK.test(k.tagName) ? "\n" + inl(k) + "\n" : inl(k)).join("").trim().replace(/\n+/g, "<br>").replace(/\|/g, "\\|")));
    if (!rows.length) return "";
    const w = Math.max(...rows.map(r => r.length));
    rows.forEach(r => { while (r.length < w) r.push(""); });
    return [rows[0], rows[0].map(() => "---"), ...rows.slice(1)].map(r => "| " + r.join(" | ") + " |").join("\n");
  }
  function html2md(rootOrHtml) {
    let root = rootOrHtml;
    if (typeof rootOrHtml === "string") { root = document.createElement("div"); root.innerHTML = rootOrHtml; }
    const parts = blocks(root, 0, true).split("\n\n");
    while (parts.length && parts[0] === EMPTY) parts.shift();                       // в начале и в конце пустые строки не нужны
    while (parts.length && parts[parts.length - 1] === EMPTY) parts.pop();
    return parts.join("\n\n").replace(/\n{3,}/g, "\n\n").replace(/[ \t]+$/gm, "").trim() + "\n";
  }
  window.PadMD = { md2html, html2md, inline };
})();
