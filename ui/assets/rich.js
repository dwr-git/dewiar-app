/* Богатые ответы — диаграммы и картинки в тексте ответа; один файл для виджета («Открыть целиком»), «Чата» студии и
   телефона (просьба 14.10: «может ли она показывать диаграммы, типа mermaid?», «пусть подтягивает изображения, о которых
   рассказывает»).
   Диаграммы: модель пишет ```mermaid … ```; любой наш Markdown превращает это в <pre><code>…</code></pre> — здесь такие
   блоки узнаются по первой строке (graph, flowchart, sequenceDiagram, mindmap…) и заменяются картинкой. Mermaid
   (vendor/mermaid.min.js, ~2,7 МБ, лицензия MIT) грузится только при первой диаграмме; готовые картинки кешируются по
   тексту, поэтому поток ответа их не перерисовывает. Не нарисовалось — остаётся текст схемы с подсказкой.
   Картинки: gallery(items) — HTML ленты миниатюр с подписью и ссылкой на источник (show_images: поисковик картинок,
   запасной — Wikimedia Commons). Миниатюра не загрузилась — убирается. */
(function () {
  const BASE = (() => { try { const s = document.currentScript && document.currentScript.src; return s ? s.replace(/[^/]*$/, "") : ""; } catch (e) { return ""; } })();
  const SRC = window.DEWIAR_MERMAID_SRC || BASE + "vendor/mermaid.min.js";
  const KW = /^\s*(?:%%[^\n]*\n\s*)*(?:graph|flowchart|sequenceDiagram|classDiagram|stateDiagram(?:-v2)?|erDiagram|gantt|pie|journey|gitGraph|mindmap|timeline|quadrantChart|xychart-beta|block-beta|sankey-beta|requirementDiagram|C4Context)\b/;
  const cache = new Map();
  let loading = null, n = 0, theme = "";
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  function darkAt(el) {                       // светлый текст вокруг — тёмная тема схемы
    try {
      const m = getComputedStyle(el).color.match(/\d+(\.\d+)?/g).map(Number);
      return (0.2126 * m[0] + 0.7152 * m[1] + 0.0722 * m[2]) / 255 > 0.5;
    } catch (e) { return true; }
  }
  /* Оформление схем (25.10, владелец: «смотрится нечитаемой… сделать более красивую, скруглить углы, небольшая тень…
     должно смотреться красиво и стильно»): своя палитра от цвета оформления вокруг (--acc) вместо жёлто-сиреневой
     по умолчанию, шрифт как у текста, плотнее отступы; блоки скруглены, с мягкой тенью (CSS ниже). */
  const hex = (c) => "#" + c.map(v => Math.round(Math.max(0, Math.min(255, v))).toString(16).padStart(2, "0")).join("");
  const mix = (a, b, k) => a.map((v, i) => v * k + b[i] * (1 - k));
  function rgbOf(el, expr, fb) {
    try {
      const s = document.createElement("span"); s.style.color = expr; s.style.display = "none"; el.appendChild(s);
      const m = getComputedStyle(s).color.match(/[\d.]+/g).map(Number); s.remove();
      if (m.length > 3 && m[3] === 0) return fb;
      return m.slice(0, 3);
    } catch (e) { return fb; }
  }
  function palette(el, dark) {
    const acc = rgbOf(el, "var(--acc, var(--accent, " + (dark ? "#8b8cf7" : "#4f6cf0") + "))", dark ? [139, 140, 247] : [79, 108, 240]);
    const ink = dark ? [234, 237, 245] : [36, 50, 74], bg = dark ? [30, 33, 45] : [255, 255, 255];
    const warm = [224, 137, 79], green = [63, 154, 106];
    const v = {
      darkMode: dark, background: hex(bg), fontFamily: "inherit", fontSize: "14px",
      primaryColor: hex(mix(acc, bg, dark ? 0.27 : 0.12)), primaryBorderColor: hex(mix(acc, bg, dark ? 0.6 : 0.45)), primaryTextColor: hex(ink),
      secondaryColor: hex(mix(warm, bg, dark ? 0.24 : 0.13)), secondaryBorderColor: hex(mix(warm, bg, 0.55)), secondaryTextColor: hex(ink),
      tertiaryColor: hex(mix(green, bg, dark ? 0.22 : 0.1)), tertiaryBorderColor: hex(mix(green, bg, 0.5)), tertiaryTextColor: hex(ink),
      lineColor: hex(mix(ink, bg, dark ? 0.5 : 0.42)), textColor: hex(ink), titleColor: hex(ink),
      mainBkg: hex(mix(acc, bg, dark ? 0.27 : 0.12)), nodeBorder: hex(mix(acc, bg, dark ? 0.6 : 0.45)), nodeTextColor: hex(ink),
      clusterBkg: hex(mix(acc, bg, dark ? 0.08 : 0.035)), clusterBorder: hex(mix(acc, bg, dark ? 0.3 : 0.22)),
      edgeLabelBackground: dark ? "#25283a" : "#f4f7fb",            // как подложка карточки (.dw-diagram) noteBkgColor: hex(mix(warm, bg, dark ? 0.24 : 0.13)), noteBorderColor: hex(mix(warm, bg, 0.55)), noteTextColor: hex(ink),
      actorBkg: hex(mix(acc, bg, dark ? 0.22 : 0.09)), actorBorder: hex(mix(acc, bg, dark ? 0.6 : 0.45)), actorTextColor: hex(ink), actorLineColor: hex(mix(ink, bg, 0.35)),
      signalColor: hex(mix(ink, bg, 0.75)), signalTextColor: hex(ink), labelBoxBkgColor: hex(mix(acc, bg, dark ? 0.22 : 0.09)), labelBoxBorderColor: hex(mix(acc, bg, 0.45)),
      labelTextColor: hex(ink), loopTextColor: hex(ink), activationBkgColor: hex(mix(acc, bg, 0.18)), activationBorderColor: hex(mix(acc, bg, 0.5)),
    };
    return v;
  }
  function load(dark, vars) {
    const want = (dark ? "dark|" : "light|") + (vars ? vars.primaryColor + vars.primaryBorderColor : "");
    if (!loading) {
      loading = new Promise((ok, bad) => {
        if (window.mermaid) return ok(window.mermaid);
        const s = document.createElement("script"); s.src = SRC; s.async = true;
        s.onload = () => (window.mermaid ? ok(window.mermaid) : bad(new Error("mermaid не загрузился")));
        s.onerror = () => bad(new Error("нет файла " + SRC));
        document.head.appendChild(s);
      });
    }
    return loading.then(m => {
      if (theme !== want) {
        theme = want;
        m.initialize({ startOnLoad: false, securityLevel: "strict", theme: "base", themeVariables: vars, fontFamily: "inherit",
                       flowchart: { htmlLabels: true, curve: "basis", padding: 12, nodeSpacing: 34, rankSpacing: 40, diagramPadding: 6 },
                       sequence: { actorMargin: 40, boxMargin: 8, noteMargin: 8, messageMargin: 30, mirrorActors: false },
                       mindmap: { padding: 12 } });
      }
      return m;
    });
  }
  function source(pre) {
    const code = pre.querySelector("code") || pre;
    const c2 = code.cloneNode(true); c2.querySelectorAll("br").forEach(b => b.replaceWith("\n"));     // Enter в редакторе ставит <br>
    let t = c2.textContent || "";
    const lang = /language-mermaid|lang-mermaid|\bmermaid\b/.test(code.className || "") || pre.getAttribute("data-lang") === "mermaid";
    if (/^\s*mermaid\s*\n/.test(t)) t = t.replace(/^\s*mermaid\s*\n/, "");   // Markdown оставил имя языка в тексте
    return (lang || KW.test(t)) ? t.trim() : "";
  }
  function isDiagram(text) { return KW.test(String(text || "").replace(/^\s*mermaid\s*\n/, "")); }

  /** Заменить схемы Mermaid внутри root картинками. -> Promise (сколько нарисовано). */
  async function diagrams(root) {
    if (!root) return 0;
    let done = 0;
    for (const pre of [...root.querySelectorAll("pre")]) {
      if (pre.dataset.mmd) continue;
      const src = source(pre);
      if (!src) continue;
      pre.dataset.mmd = "wait";
      const host = pre.parentNode || root, dark = darkAt(host), vars = palette(host, dark);
      const key = (dark ? "d:" : "l:") + vars.primaryColor + ":" + src;
      try {
        let svg = cache.get(key);
        if (!svg) {
          const m = await load(dark, vars);
          if (m.parse && (await m.parse(src, { suppressErrors: true })) === false) throw new Error("в схеме ошибка");
          svg = (await m.render("dwmmd" + (++n), src)).svg;
          cache.set(key, svg);
        }
        if (!pre.isConnected) continue;
        const fig = document.createElement("div");
        fig.className = "dw-diagram" + (dark ? " dark" : ""); fig.innerHTML = svg; fig.title = "Схема — двойной щелчок откроет крупно";
        fig.dataset.src = src;
        dress(fig);
        pre.replaceWith(fig);
        done++;
      } catch (e) {
        pre.dataset.mmd = "bad"; pre.title = "Схему не удалось нарисовать: " + (e && e.message || e);
        document.querySelectorAll('[id^="ddwmmd"], [id^="dwmmd"]').forEach(x => { if (!x.closest(".dw-diagram")) x.remove(); });   // мусор неудачной отрисовки
      }
    }
    return done;
  }

  /* Готовая картинка: блоки скруглить; размер — по смыслу: маленькая схема в натуральную величину, большая вписывается в
     ширину, но не мельче ~60 % (иначе текст не прочесть) — дальше листается вбок; «⤢» и двойной щелчок — смотреть крупно. */
  function dress(fig) {
    const svg = fig.querySelector("svg"); if (!svg) return;
    svg.querySelectorAll(".node rect, rect.basic, rect.label-container, .actor, rect.note, rect.labelBox").forEach(r => {
      if (!+r.getAttribute("rx")) { r.setAttribute("rx", 9); r.setAttribute("ry", 9); }
    });
    svg.querySelectorAll(".cluster rect").forEach(r => { r.setAttribute("rx", 12); r.setAttribute("ry", 12); });
    const vb = (svg.getAttribute("viewBox") || "").split(/[\s,]+/).map(Number), W = vb[2] || 0;
    if (W > 0) { svg.style.maxWidth = Math.round(W) + "px"; svg.style.minWidth = Math.round(Math.min(W, W * 0.6)) + "px"; }
    svg.removeAttribute("height");
    if (!fig.querySelector(".dw-zoom")) {
      const b = document.createElement("button");
      b.type = "button"; b.className = "dw-zoom"; b.title = "Смотреть крупно"; b.setAttribute("aria-label", "Смотреть схему крупно");
      b.setAttribute("contenteditable", "false");
      b.innerHTML = '<svg viewBox="0 0 24 24"><path d="M14 4h6v6M10 20H4v-6M20 4l-7 7M4 20l7-7"/></svg>';
      fig.appendChild(b);
    }
  }
  /* Крупный просмотр (владелец 25.10: «и во весь экран может быть даже просмотр»): на всё окно, колёсико и щипок —
     масштаб, перетаскивание — сдвиг, «По размеру», Esc — закрыть. */
  function view(fig) {
    const src = fig.querySelector("svg"); if (!src) return;
    const svg = src.cloneNode(true);
    svg.removeAttribute("style");
    const vb = (src.getAttribute("viewBox") || "0 0 400 300").split(/[\s,]+/).map(Number), W = vb[2] || 400, H = vb[3] || 300;
    svg.setAttribute("width", W); svg.setAttribute("height", H);
    stageOpen(svg, W, H, { dark: darkAt(fig.parentNode || document.body), label: "Схема крупно" });
  }
  /* Картинка на весь экран — тот же просмотр, что у схем (владелец 08.12: «в Личке сделанное изображение не увеличивается
     в полный просмотр кликом»). Одно место для всех картинок студии: чат, «Близкие», группы, нарисованное Лирой.
     opts: {title, open: () => …, save: () => …} — «В папке» (открыть файл в программе компьютера) и «Скачать» (12.12,
     владелец про Пульт: «хотел просмотреть в полный экран — никак, скачать — тоже никак»), только если переданы. */
  function picture(src, opts) {
    if (!src) return;
    opts = opts || {};
    const im = new Image();
    im.alt = opts.title || ""; im.decoding = "async"; im.draggable = false; im.referrerPolicy = "no-referrer";
    im.onload = () => {
      const W = im.naturalWidth || 800, H = im.naturalHeight || 600;
      im.width = W; im.height = H;
      stageOpen(im, W, H, { dark: true, label: opts.title || "Картинка", open: opts.open, save: opts.save, onclose: opts.onclose, fitMax: 1, title: opts.title });
    };
    im.onerror = () => { if (opts.fallback && im.src !== opts.fallback) im.src = opts.fallback; };
    im.src = src;
  }
  function stageOpen(node, W, H, o) {
    const ov = document.createElement("div");
    ov.className = "dw-view" + (o.dark ? " dark" : "") + (node.tagName === "IMG" ? " pic" : ""); ov.setAttribute("role", "dialog");
    ov.setAttribute("aria-label", o.label || ""); ov.tabIndex = -1;
    ov.innerHTML = '<div class="dw-stage"></div><div class="dw-vbar"><button type="button" data-z="-" aria-label="Мельче">−</button>'
      + '<button type="button" data-z="fit">По размеру</button><button type="button" data-z="+" aria-label="Крупнее">+</button>'
      + (o.open ? '<button type="button" data-z="open" title="Открыть файл в программе компьютера">В папке</button>' : '')
      + (o.save ? '<button type="button" data-z="save" title="Сохранить картинку на компьютер">Скачать</button>' : '')
      + '<button type="button" data-z="x" aria-label="Закрыть">✕</button></div>'
      + (o.title ? '<div class="dw-vt"></div>' : '');
    if (o.title) ov.querySelector(".dw-vt").textContent = o.title;
    const stage = ov.firstChild, svg = node;
    stage.appendChild(node);
    document.body.appendChild(ov);
    let k = 1, x = 0, y = 0;
    const put = () => { svg.style.transform = `translate(${x}px, ${y}px) scale(${k})`; };
    const fit = () => {
      const r = ov.getBoundingClientRect();
      k = Math.max(0.05, Math.min((r.width - 48) / W, (r.height - 110) / H, o.fitMax || 2.2));
      x = (r.width - W * k) / 2; y = Math.max(24, (r.height - 70 - H * k) / 2); put();
    };
    const zoom = (f, cx, cy) => {
      touched = true;
      const r = ov.getBoundingClientRect(); cx = cx == null ? r.width / 2 : cx - r.left; cy = cy == null ? r.height / 2 : cy - r.top;
      const nk = Math.max(0.15, Math.min(6, k * f)); x = cx - (cx - x) * nk / k; y = cy - (cy - y) * nk / k; k = nk; put();
    };
    let touched = false;                                      // сами крутили масштаб — окно меняется, а вид не трогаем
    const refit = () => { if (!touched) fit(); };
    const close = () => { ov.remove(); document.removeEventListener("keydown", key, true); removeEventListener("resize", refit);
      if (o.onclose) try { o.onclose(); } catch (e) { } };
    addEventListener("resize", refit);                       // окно выросло (Пульт — во весь экран) — вписать заново
    const key = (e) => {
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); }
      else if (e.key === "+" || e.key === "=") zoom(1.2); else if (e.key === "-") zoom(1 / 1.2); else if (e.key === "0") fit();
    };
    document.addEventListener("keydown", key, true);
    ov.querySelector(".dw-vbar").onclick = (e) => {
      const z = e.target.closest("button"); if (!z) return;
      if (z.dataset.z === "x") close(); else if (z.dataset.z === "fit") fit(); else if (z.dataset.z === "open") o.open(); else if (z.dataset.z === "save") o.save();
      else zoom(z.dataset.z === "+" ? 1.25 : 0.8);
    };
    ov.addEventListener("wheel", (e) => { e.preventDefault(); zoom(Math.exp(-e.deltaY * 0.0016), e.clientX, e.clientY); }, { passive: false });
    const pts = new Map(); let last = null, dist = 0, moved = false;
    stage.addEventListener("pointerdown", (e) => { stage.setPointerCapture(e.pointerId); pts.set(e.pointerId, [e.clientX, e.clientY]); last = [e.clientX, e.clientY]; moved = false;
      if (pts.size === 2) { const [a, b] = [...pts.values()]; dist = Math.hypot(a[0] - b[0], a[1] - b[1]); } });
    stage.addEventListener("pointermove", (e) => {
      if (!pts.has(e.pointerId)) return;
      pts.set(e.pointerId, [e.clientX, e.clientY]);
      if (pts.size === 2) {
        const [a, b] = [...pts.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]);
        if (dist) zoom(d / dist, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2); dist = d; return;
      }
      x += e.clientX - last[0]; y += e.clientY - last[1]; last = [e.clientX, e.clientY]; moved = true; put();
    });
    const up = (e) => { pts.delete(e.pointerId); dist = 0; if (pts.size === 1) last = [...pts.values()][0]; };
    stage.addEventListener("pointerup", up); stage.addEventListener("pointercancel", up);
    stage.addEventListener("click", (e) => { if (!moved && e.target === stage) close(); });
    fit(); ov.focus();
  }
  document.addEventListener("click", (e) => {
    const b = e.target.closest && e.target.closest(".dw-zoom"); if (!b) return;
    e.preventDefault(); e.stopPropagation(); view(b.closest(".dw-diagram"));
  }, true);
  document.addEventListener("dblclick", (e) => {
    const f = e.target.closest && e.target.closest(".dw-diagram"); if (!f || e.target.closest(".dw-zoom")) return;
    if (!f.isConnected || f.closest('[contenteditable="true"]')) return;   // блокнот: двойной щелчок — править текст схемы
    e.preventDefault(); view(f);
  });
  document.addEventListener("mousedown", (e) => { if (e.target.closest && e.target.closest(".dw-zoom")) e.preventDefault(); }, true);

  const isCommons = (x) => x.source ? x.source === "commons" : /commons\.wikimedia\.org/.test(x.page || "");
  const siteOf = (x) => x.site || (() => { try { return new URL(x.page || x.full || x.src).hostname.replace(/^www\./, ""); } catch (e) { return ""; } })();
  function credit(list) {
    if (list.every(isCommons))
      return "Картинки: Wikimedia Commons" + (list.some(x => x.license) ? " · " + [...new Set(list.map(x => x.license).filter(Boolean))].slice(0, 3).join(", ") : "");
    const sites = [...new Set(list.map(siteOf).filter(Boolean))].slice(0, 3);
    return "Картинки из поиска" + (sites.length ? " · " + sites.join(", ") : "") + " — нажмите, чтобы открыть";
  }
  /** Лента картинок: [{src, full, page, title, author, license, site, source}] -> HTML (миниатюра — ссылка на источник). */
  function gallery(items, opts) {
    const list = (items || []).filter(x => x && x.src).slice(0, (opts && opts.max) || 6);
    if (!list.length) return "";
    // своя картинка (Лира нарисовала — «Фото», 1.1.49: «на созданное нажимаю — ничего не происходит»): у неё путь в папке
    // ассистента — открывается, как приложенная (data-path → ws_open); ссылка на data: браузер в новой вкладке не открывает
    return `<div class="dw-gallery">${list.map(x => `<a class="dw-pic" ${x.path ? `data-path="${esc(x.path)}" role="button" tabindex="0"` : `href="${esc(x.page || x.full || x.src)}" target="_blank" rel="noopener"`} data-full="${esc(x.full || x.src)}" data-src="${esc(x.src)}" title="${esc(x.title || "")}${x.author ? " — " + esc(x.author) : siteOf(x) ? " — " + esc(siteOf(x)) : ""}">`
      + `<img src="${esc(x.src)}" alt="${esc(x.title || "картинка")}" loading="lazy" referrerpolicy="no-referrer" onerror="this.parentNode.remove()"><span>${esc(x.title || "")}</span></a>`).join("")}`
      + `<small class="dw-credit">${esc(credit(list))}</small></div>`;
  }

  // без обводок (владелец 06.12: «мермаид смотрятся красиво, когда обводок нет, а блоки отделяются оттенками и небольшой тенью»)
  const css = document.createElement("style");
  css.textContent = `.dw-diagram{position:relative;overflow-x:auto;margin:10px 0;padding:18px 16px;border-radius:16px;text-align:center;
background:rgba(255,255,255,.55);box-shadow:0 10px 28px -18px rgba(20,30,60,.35);scrollbar-width:thin}
.dw-diagram.dark{background:rgba(255,255,255,.04);box-shadow:0 12px 30px -20px rgba(0,0,0,.6)}
.dw-diagram .labelBkg{border-radius:6px}
.dw-diagram svg{width:100%;height:auto;display:block;margin:0 auto}
.dw-diagram .node rect,.dw-diagram .node polygon,.dw-diagram .node circle,.dw-diagram .node path.basic,.dw-diagram .actor,.dw-diagram rect.note,
.dw-view .node rect,.dw-view .node polygon,.dw-view .node circle,.dw-view .actor{filter:drop-shadow(0 3px 7px rgba(20,30,60,.16))}
.dw-diagram.dark .node rect,.dw-diagram.dark .node polygon,.dw-diagram.dark .node circle,.dw-diagram.dark .node path.basic,.dw-view.dark .node rect,
.dw-view.dark .node polygon,.dw-view.dark .node circle{filter:drop-shadow(0 4px 9px rgba(0,0,0,.38))}
:is(.dw-diagram,.dw-view) :is(.node rect,.node polygon,.node circle,.node ellipse,.node path,.actor,rect.note,.cluster rect,.mindmap-node path,
.mindmap-node rect,.mindmap-node circle,.section-root rect,.labelBox,rect.task,.timeline-node path){stroke:none!important}
:is(.dw-diagram,.dw-view) :is(.flowchart-link,.edgePath path,.messageLine0,.messageLine1,.relation){stroke-width:1.4px!important;stroke-opacity:.75}
:is(.dw-diagram,.dw-view) .nodeLabel{font-weight:550}
:is(.dw-diagram,.dw-view) :is(.labelBkg,.edgeLabel p,.edgeLabel span){background-color:transparent!important}
:is(.dw-diagram,.dw-view) .edgeLabel rect{fill:transparent!important}
:is(.dw-diagram,.dw-view) .edgeLabel .labelBkg{border-radius:6px;background:rgba(127,127,127,.18)!important}
.dw-zoom{position:absolute;top:8px;right:8px;width:30px;height:30px;border:0;border-radius:9px;display:grid;place-items:center;cursor:pointer;
color:inherit;background:rgba(127,127,127,.14);opacity:.45;transition:opacity .15s}
.dw-zoom svg{width:15px;height:15px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.dw-diagram:hover .dw-zoom,.dw-zoom:focus-visible{opacity:.85}.dw-zoom:hover{opacity:1;background:rgba(127,127,127,.24)}
@media (hover:none){.dw-zoom{opacity:.7}}
.dw-view{position:fixed;inset:0;z-index:2147483000;background:#eef2f8;color:#24324a;overflow:hidden;border-radius:var(--r,0);outline:none;
animation:dwIn .16s ease-out}.dw-view.dark{background:#161925;color:#eceef4}
@keyframes dwIn{from{opacity:0}}@media (prefers-reduced-motion:reduce){.dw-view{animation:none}}
.dw-stage{position:absolute;inset:0;cursor:grab;touch-action:none}.dw-stage:active{cursor:grabbing}
.dw-stage :is(svg,img){position:absolute;left:0;top:0;transform-origin:0 0;max-width:none!important;max-height:none!important}
.dw-view.pic{background:rgba(8,10,16,.94);color:#eceef4}.dw-view.pic .dw-stage img{border-radius:6px;box-shadow:0 20px 60px -20px rgba(0,0,0,.7);user-select:none}
.dw-vt{position:absolute;left:50%;top:14px;transform:translateX(-50%);max-width:min(80vw,720px);font-size:13px;opacity:.75;text-align:center;
white-space:nowrap;overflow:hidden;text-overflow:ellipsis;pointer-events:none}
.dw-vbar{position:absolute;left:50%;bottom:16px;transform:translateX(-50%);display:flex;gap:4px;padding:5px;border-radius:14px;
background:rgba(255,255,255,.86);box-shadow:0 10px 30px -10px rgba(20,30,60,.35),inset 0 0 0 1px rgba(36,50,74,.1);backdrop-filter:blur(10px)}
.dw-view.dark .dw-vbar{background:rgba(38,42,58,.9);box-shadow:0 10px 30px -10px rgba(0,0,0,.6),inset 0 0 0 1px rgba(255,255,255,.08)}
.dw-vbar button{min-width:34px;height:32px;padding:0 10px;border:0;border-radius:10px;background:none;color:inherit;font-family:inherit;font-size:13px;font-weight:600;line-height:1;cursor:pointer}
.dw-vbar button:hover,.dw-vbar button:focus-visible{background:rgba(127,127,127,.16);outline:none}
pre[data-mmd="bad"]{border-left:3px solid rgba(255,143,166,.7)}
.dw-gallery{display:grid;grid-template-columns:repeat(auto-fill,minmax(120px,1fr));gap:8px;margin:8px 0 4px}
.dw-pic{display:flex;flex-direction:column;gap:4px;text-decoration:none;color:inherit;border-radius:12px;overflow:hidden;background:rgba(127,127,127,.1)}
.dw-pic img{width:100%;aspect-ratio:4/3;object-fit:cover;display:block;background:rgba(127,127,127,.12)}
.dw-pic span{font-size:11.5px;line-height:1.3;padding:0 8px 7px;opacity:.8;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.dw-credit{grid-column:1/-1;font-size:11px;opacity:.6}`;
  (document.head || document.documentElement).appendChild(css);

  /* Код без ``` (№1558, 22.12, владелец: «сырым текстом ставлю, при сохранении решётка в комментариях к коду превращается в
     заголовок»). Одно место на блокнот, «Заметки» студии и телефон: вставили код — он ложится блоком; старая заметка с
     «голым» кодом показывается блоком, файл не меняем. Узнаём не по языку, а по виду строк: код — когда таких строк не
     меньше половины, а обычных фраз почти нет. */
  const C_COM = /^[ \t]*(?:#(?!!)|\/\/|--\s|\/\*|\*\/|\*\s|<!--|;)/, C_MD = /^[ \t]*(?:[-*+]\s|\d+[.)]\s|>\s|\||```)/;
  const C_ANY = /[=(){};<>]|^[ \t]*(?:#|sudo |\$ |git |npm |pip|docker )|:[ \t]*$/m;       // без этого — точно не код
  const C_RX = [
    ["", /^\s*[)}\]]+[;,]?\s*$/], ["", /^[^а-яё]*[{};]\s*(?:(?:\/\/|#).*)?$/i],
    ["python", /^\s*(?:def|class|async def)\s+\w+[^.]*:\s*(?:#.*)?$|^\s*(?:import\s+[\w.]+(?:\s*,\s*[\w.]+|\s+as\s+\w+)*|from\s+[\w.]+\s+import\s+.+)\s*(?:#.*)?$|^\s*for\s+[\w, ()]+\sin\s.+:\s*(?:#.*)?$|^\s*(?:if|elif|while)\s+(?:(?:not\s+)?[\w.]+|[^.!?]*[=<>()[\]][^!?]*):\s*(?:#.*)?$|^\s*(?:try|else|finally|except(?:\s+[\w.(), ]+)?|with\s.+\sas\s+\w+)\s*:\s*(?:#.*)?$/],
    ["javascript", /^\s*(?:export\s+)?(?:const|let|var)\s+[\w{[$][^.!?]*=|^\s*(?:export\s+)?(?:async\s+)?function\b.*\(|\)\s*=>\s*\S|\w\s*=>\s*[{(]|^\s*import\s.+from\s+["']/],
    ["bash", /^#!\/|^\s*(?:\$\s+)?(?:sudo|apt(?:-get)?|dnf|pip3?|npm|npx|yarn|pnpm|git|docker(?:-compose)?|mkdir|curl|wget|chmod|chown|systemctl|journalctl|ssh|scp|rsync|brew\s+(?:install|update|upgrade|tap))\s+[-~./\w"'$]|^\s*(?:\$\s+)?(?:cd|export|source|nano|vim|unzip|tar|python3?|node|cat|rm|cp|mv|echo)\s+(?!=)(?:\S*[-/~.=$"']\S*|\S+\s+[-/~.>|]\S*)|^\s*\$\s+\w+(?:\s|$)/],
    ["sql", /^\s*(?:SELECT\s.+|INSERT\s+INTO\s.+|UPDATE\s+\S+\s+SET\s.*|DELETE\s+FROM\s.+|CREATE\s+(?:TABLE|INDEX|VIEW)\s.+|ALTER\s+TABLE\s.+|(?:LEFT |INNER )?JOIN\s.+\sON\s.+|(?:FROM|WHERE|GROUP BY|ORDER BY)\s+\w.*)$/],
    ["json", /^\s*"[^"]+"\s*:\s*(?:["{[\d-]|true\b|false\b|null\b)/], ["html", /^\s*<\/?(?!(?:b|i|u|s|a|br|em|strong|mark|sub|sup|span|small)\b)[a-z][\w-]*(?:\s[^>]*)?\/?>/i],
    ["css", /^\s*[.#@]?[\w-]+(?:[ :.#>][\w-]+)*\s*\{/],
    ["", /^\s*@\w[\w.]*(?:\(.*\))?\s*$/], ["", /^\s*(?:return|yield|raise|throw|await)\b[^а-яё]*$|^\s*(?:break|continue|pass)\s*;?\s*$/i], ["", /^\s*[\w.$[\]"'-]+\s*(?:=|:=|\+=|-=)\s*\S/],
    ["", /^\s*[\w$]+(?:\.[\w$]+)*\(.*\)?\s*[),;:{]?\s*(?:#.*|\/\/.*)?$/],
  ];
  /* Язык не узнан — нужен хоть один верный признак кода: строк вида «слово = что-то» и «слово(…)» мало — так пишут
     словарики («dog = собака»), траты («rent = 500»), реквизиты, формулы и тренировки (рецензия 1.2.10) */
  const C_SURE = /[{}]|\)\s*(?:=>|->)|::|[=!<>]==?|&&|\|\||\w\(\s*\)|\)\s*;\s*$|\$[a-z_]|^\s*(?:return|yield)\s+(?:[\w.]*[(["'{]|\d|(?:None|True|False|null|true|false)\b)|^\s*(?:raise|throw)\s+\w+.*\(|=\s*["'][^"']*["']|^\s*[A-Z][A-Z0-9]*_[A-Z0-9_]*\s*=|^\s*\[[A-Z]\w+\]\s*$|=\/\w/;
  const cLine = (l) => { for (const [k, rx] of C_RX) if (rx.test(l)) return k || "x"; return ""; };
  /** Это код? -> "" или язык ("text", когда язык не ясен). Одна строка — не код: команду в тексте оставляем текстом. */
  function codeLang(text) {
    if (!C_ANY.test(text || "") || /^[ \t]*[-*+]\s+\[[ xX]\]\s/m.test(text)) return "";      // есть дела с галочками — это заметка
    // пояснения внутри кода ("""…""", /* … */) — его часть: по ним не судим; у длинной строки хватает начала (регулярки не «зависают»)
    const L = String(text).replace(/\r/g, "").replace(/("""|\'\'\')[\s\S]*?\1/g, '""').replace(/\/\*[\s\S]*?\*\//g, "").split("\n").filter(x => x.trim()).map(x => x.slice(0, 600)), n = L.length, by = {};
    if (n < 2 || n > 5000) return "";
    let hit = 0, com = 0, prose = 0;
    const keys = L.filter((l, i) => /^ {2,}(?:- )?[\w.-]+:(?:\s+\S.*)?$/.test(l) || (/^[\w.-]+:\s*$/.test(l) && /^ {2,}\S/.test(L[i + 1] || "")));
    const yaml = keys.length > 2 && !keys.some(l => /^\s*(?:- )?[A-Z]/.test(l));                // настройки с отступами; «Monday:» — расписание
    for (const l of L) {
      if (yaml && /^\s*(?:- .*|[\w.-]+:(?:\s+\S.*)?)$/.test(l)) { hit++; by.yaml = (by.yaml || 0) + 1; continue; }
      const k = C_COM.test(l) && !/^\s*#!\//.test(l) && !/^\s*#include\b/.test(l) ? "" : cLine(l);
      if (k) { hit++; by[k] = (by[k] || 0) + 1; }
      else if (C_COM.test(l) && !/^\s*\*\s/.test(l)) com++;
      else if (C_MD.test(l) || /^\s*[«"(]?[А-ЯЁа-яё]/.test(l) || (/^\s*[A-Z][^{}=;()]*$/.test(l) && /\S\s+\S/.test(l))) prose++;
    }
    if (prose > n * 0.03 || hit * 2 < n - com || (hit < 2 && !(hit && com && !prose))) return "";
    delete by.x;
    const known = Object.keys(by).sort((a, b) => by[b] - by[a])[0];
    return known && (known !== "json" || /[{[]\s*$/m.test(text)) ? known : L.some(l => C_SURE.test(l)) ? "text" : "";
  }
  /** Куски «голого» кода в тексте -> [[с какой строки, по какую, язык], …]; то, что уже в ```, не трогаем. */
  function codeRanges(text) {
    const L = String(text || "").replace(/\r/g, "").split("\n");
    if (!C_ANY.test(text || "")) return [];
    // «## Шаг 1» и «# Название» с пустой строкой после — заголовки заметки, а не комментарии кода
    const head = (i) => { while (i < L.length && (/^#{2,6}\s+\S/.test(L[i]) || !L[i].trim() || (/^#\s+\S/.test(L[i]) && !(L[i + 1] || "").trim()))) i++; return i; };
    const bl = []; let fence = false, cur = null;
    L.forEach((l, i) => {
      if (/^\s*```/.test(l)) { fence = !fence; cur = null; return; }
      if (fence) return;
      if (!l.trim()) { cur = null; return; }
      if (!cur) bl.push(cur = [i, i]); else cur[1] = i;
    });
    if (!bl.length) return [];
    if (!/^[ \t]*```/m.test(text)) { const k = codeLang(text); if (k) return [[head(bl[0][0]), bl[bl.length - 1][1], k]].filter(r => r[0] <= r[1]); }
    const out = [], kind = bl.map(([a, z]) => codeLang(L.slice(a, z + 1).join("\n")));
    bl.forEach(([a, z], i) => {
      const last = out[out.length - 1], prev = last && last[3] === i - 1 && !L.slice(last[1] + 1, a).some(x => x.trim());
      // между двумя кусками кода — одинокая строка («main()», комментарий): тоже код
      const mid = !kind[i] && prev && kind[i + 1] && L.slice(a, z + 1).every(x => C_COM.test(x) || cLine(x)) ;
      const tail = !kind[i] && prev && a === z && cLine(L[a]) && !C_COM.test(L[a]);
      if (!kind[i] && !mid && !tail) return;
      if (prev) { last[1] = z; last[3] = i; } else out.push([a, z, kind[i] || "text", i]);
    });
    return out.map(([a, z, k]) => [head(a), z, k]).filter(r => r[0] <= r[1]);
  }
  const fence = (code, lang) => "```" + (lang && lang !== "text" ? lang : "") + "\n" + String(code).replace(/\r/g, "").replace(/^\n+/, "").trimEnd() + "\n```";
  /** Текст заметки для показа: голый код — в ``` (сам файл не меняется). */
  function fenced(text) {
    const L = String(text || "").replace(/\r/g, "").split("\n");
    codeRanges(text).reverse().forEach(([a, z, k]) => L.splice(a, z - a + 1, "```" + (k === "text" ? "" : k), ...L.slice(a, z + 1), "```"));
    return L.join("\n");
  }
  /** Что вставить вместо скопированного кода -> текст с ``` или "" (не код или курсор уже внутри блока). */
  function pasted(text, before) {
    if ((String(before || "").match(/^[ \t]*```/gm) || []).length % 2) return "";
    if (/^[ \t]*```/m.test(text || "")) return "";
    const k = codeLang(text), mix = k || !codeRanges(text).length ? "" : fenced(text); if (!k && !mix) return "";   // текст вперемешку с кодом — код блоками
    const b = String(before || "");
    return (b && !b.endsWith("\n") ? "\n\n" : b && !b.endsWith("\n\n") ? "\n" : "") + (k ? fence(text, k) : mix) + "\n";
  }

  window.DewiarRich = { diagrams, gallery, isDiagram, KW, picture, code: { lang: codeLang, ranges: codeRanges, fenced, fence, pasted } };
})();
