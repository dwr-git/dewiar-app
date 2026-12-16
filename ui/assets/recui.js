/* Диктофон — вид записи (1.1.93, владелец 16.12: «эффектно, когда пишет Лира диктофоном, чтобы это красиво смотрелось»).
   Один и тот же на компьютере (ui/hud.html) и телефоне (android 21-rec.js; www_assemble.sh копирует файл).
   Вокруг Лиры — кольцо волны: голос бежит по кругу (история уровней), громче — длиннее лучи и ярче свечение; пауза — кольцо
   застывает и дышит. Под ней — плашка: мигающая точка, «Запись», крупное время, «Пауза» и «Стоп» (и «✕» — удалить, с
   подтверждением тем же нажатием). После «Стоп» — «Запись сохранена» и одна главная кнопка «Расшифровать и сделать выжимку».
   Цвета — из оформления (skins.css: --accent, --ink, --muted), запасные — свои; движение уважает prefers-reduced-motion.

   DewiarRec.mount({ ring: элемент, вокруг которого кольцо (аватар), panel: куда плашку,
                     onPause(on), onStop(), onCancel(), onBrief(), onClose() }) -> { start(), update({level, sec, paused, warn}),
                     saved({name, sec, size, where}), hide(), on } */
(function () {
  const CSS = `
.dwrec-ring { position: absolute !important; left: 50%; top: 50%; width: 168%; height: 168%; transform: translate(-50%, -50%); pointer-events: none;
  opacity: 0; transition: opacity .5s ease; z-index: 3; }
.dwrec-ring.on { opacity: 1; }
.dwrec-p { position: relative; z-index: 5; display: none; flex-direction: column; align-items: center; gap: 10px; width: min(100%, 340px); margin: 0 auto; padding: 14px 16px 14px;
  border-radius: 22px; background: color-mix(in srgb, var(--skin-bg, #12131b) 72%, transparent); color: var(--ink, #ECEEF4);
  -webkit-backdrop-filter: blur(14px); backdrop-filter: blur(14px); box-shadow: 0 10px 34px rgba(0,0,0,.22); font-family: inherit; }
.dwrec-p.on { display: flex; animation: dwrec-in .35s ease both; }
@keyframes dwrec-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
.dwrec-top { display: flex; align-items: center; gap: 10px; }
.dwrec-dot { width: 10px; height: 10px; border-radius: 50%; background: #ff5a6e; box-shadow: 0 0 0 0 rgba(255,90,110,.6); animation: dwrec-dot 1.4s ease-in-out infinite; }
.dwrec-p.paused .dwrec-dot { animation: none; background: var(--muted, #9aa0b4); box-shadow: none; }
@keyframes dwrec-dot { 0% { box-shadow: 0 0 0 0 rgba(255,90,110,.55); } 70% { box-shadow: 0 0 0 9px rgba(255,90,110,0); } 100% { box-shadow: 0 0 0 0 rgba(255,90,110,0); } }
.dwrec-lbl { font-size: 13px; color: var(--muted, #9aa0b4); }
.dwrec-t { font-size: 30px; font-weight: 700; letter-spacing: .02em; font-variant-numeric: tabular-nums; line-height: 1; }
.dwrec-wave { width: 100%; height: 46px; display: block; }
.dwrec-print { width: 100%; height: 40px; display: block; margin: 4px 0 6px; }
.dwrec-hint { font-size: 12px; color: var(--muted, #9aa0b4); text-align: center; line-height: 1.35; min-height: 1.35em; }
.dwrec-hint.warn { color: #ffb44d; }
.dwrec-btns { display: flex; align-items: center; gap: 8px; width: 100%; }
.dwrec-p button { border: 0; cursor: pointer; font: inherit; font-size: 14px; font-weight: 600; border-radius: 14px; padding: 11px 14px; color: inherit;
  background: color-mix(in srgb, var(--ink, #fff) 9%, transparent); transition: background .2s, transform .1s; }
.dwrec-p button:hover { background: color-mix(in srgb, var(--ink, #fff) 15%, transparent); }
.dwrec-p button:active { transform: scale(.97); }
.dwrec-p button:focus-visible { outline: 2px solid var(--accent, #8B8CF7); outline-offset: 2px; }
.dwrec-pz { flex: 1; }
.dwrec-st, .dwrec-go { flex: 1.4; color: #fff !important; background: linear-gradient(135deg, #ff5a6e, #ff8a5c) !important; }
.dwrec-go { background: linear-gradient(135deg, var(--accent, #8B8CF7), color-mix(in srgb, var(--accent, #8B8CF7) 60%, #ff8a5c)) !important; }
.dwrec-x { width: 44px; padding: 11px 0 !important; flex: none; font-size: 16px !important; }
.dwrec-x.sure { width: auto; padding: 11px 12px !important; background: #e5484d !important; color: #fff !important; font-size: 13px !important; }
.dwrec-saved { display: none; flex-direction: column; align-items: center; gap: 4px; width: 100%; }
.dwrec-p.done .dwrec-saved { display: flex; }
.dwrec-p.done .dwrec-top, .dwrec-p.done .dwrec-btns, .dwrec-p.done .dwrec-hint, .dwrec-p.done .dwrec-wave { display: none; }
.dwrec-saved b { font-size: 15px; }
.dwrec-saved small { font-size: 12px; color: var(--muted, #9aa0b4); margin-bottom: 8px; text-align: center; }
.dwrec-p.done .dwrec-saved .dwrec-btns { display: flex; flex-direction: column; gap: 4px; }
.dwrec-saved .dwrec-go { width: 100%; }
.dwrec-saved .dwrec-later { background: none !important; color: var(--muted, #9aa0b4) !important; font-weight: 500 !important; padding: 8px 14px !important; }
.dwrec-saved .dwrec-later:hover { color: var(--ink, #fff) !important; }
.dwrec-later { flex: 1; }
@media (prefers-reduced-motion: reduce) { .dwrec-dot { animation: none; } .dwrec-p.on { animation: none; } }`;
  function css() {
    if (document.getElementById("dwrec-css")) return;
    const s = document.createElement("style"); s.id = "dwrec-css"; s.textContent = CSS; document.head.appendChild(s);
  }
  const fmt = (s) => { s = Math.max(0, Math.floor(s || 0)); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = s % 60;
    return (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + String(x).padStart(2, "0"); };
  const mb = (b) => !b ? "" : b >= 1048576 ? (b / 1048576).toFixed(1).replace(".", ",") + " МБ" : Math.max(1, Math.round(b / 1024)) + " КБ";
  const N = 84;                                       // лучей по кругу
  const still = () => { try { return matchMedia("(prefers-reduced-motion: reduce)").matches; } catch (e) { return false; } };

  function color(el, name, fb) { const v = getComputedStyle(el).getPropertyValue(name).trim(); return v || fb; }

  function mount(o) {
    css();
    const cv = document.createElement("canvas"); cv.className = "dwrec-ring"; cv.setAttribute("aria-hidden", "true");
    if (getComputedStyle(o.ring).position === "static") o.ring.style.position = "relative";
    o.ring.appendChild(cv);
    const scale = o.scale || 1.68;                        // холст кольца — во столько раз больше аватара (телефон — компактнее)
    cv.style.width = cv.style.height = (scale * 100) + "%";
    const p = document.createElement("div"); p.className = "dwrec-p"; p.setAttribute("role", "region"); p.setAttribute("aria-label", "Диктофон");
    p.innerHTML = `<div class="dwrec-top"><i class="dwrec-dot"></i><span class="dwrec-lbl">Запись</span><b class="dwrec-t" aria-live="off">0:00</b></div>
      <canvas class="dwrec-wave" aria-hidden="true"></canvas>
      <div class="dwrec-hint">Пишу всё подряд — пока идёт запись, я молчу</div>
      <div class="dwrec-btns"><button class="dwrec-x" type="button" title="Удалить запись" aria-label="Удалить запись">✕</button>
        <button class="dwrec-pz" type="button">Пауза</button><button class="dwrec-st" type="button">Стоп</button></div>
      <div class="dwrec-saved"><b>Запись сохранена</b><canvas class="dwrec-print" aria-hidden="true"></canvas><small class="dwrec-info"></small>
        <div class="dwrec-btns"><button class="dwrec-go" type="button">Расшифровать и сделать выжимку</button><button class="dwrec-later" type="button">Позже</button></div></div>`;
    o.panel.appendChild(p);
    const $ = (s) => p.querySelector(s);
    const hist = new Float32Array(N), st = { on: false, paused: false, level: 0, smooth: 0, raf: 0, t: 0, last: 0, sure: 0 };
    // лента под временем — последние ~7 с (по столбику на 0,1 с); отпечаток всей записи — до 600 столбиков (дальше — пары сливаются)
    const live = [], tl = []; let tlStep = 1, tlAcc = 0, tlN = 0, liveAcc = 0;
    let dpr = 1;

    function size() {
      const r = cv.getBoundingClientRect(); dpr = Math.min(2, window.devicePixelRatio || 1);
      const w = Math.max(1, Math.round(r.width * dpr)), h = Math.max(1, Math.round(r.height * dpr));
      if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
    }
    function draw(now) {
      if (!st.on) return;
      st.raf = requestAnimationFrame(draw);
      size();
      const g = cv.getContext("2d"), W = cv.width, H = cv.height, cx = W / 2, cy = H / 2;
      const R0 = Math.min(W, H) * 0.5 / scale * 1.0, Rmax = Math.min(W, H) * 0.47;   // кольцо — сразу за кругом аватара
      const dt = st.last ? Math.min(0.1, (now - st.last) / 1000) : 0.016; st.last = now; st.t += dt;
      st.smooth += ((st.paused ? 0 : st.level) - st.smooth) * Math.min(1, dt * 12);
      if (!st.paused && !still()) {                     // волна бежит по кругу: новый уровень — в начало, старые — дальше
        st.acc = (st.acc || 0) + dt;
        while (st.acc > 0.045) { st.acc -= 0.045; hist.copyWithin(1, 0); hist[0] = st.smooth; }
      }
      if (!st.paused) {
        liveAcc += dt;
        while (liveAcc > 0.1) {
          liveAcc -= 0.1; live.push(st.level); if (live.length > 70) live.shift();
          tlAcc = Math.max(tlAcc, st.level); if (++tlN >= tlStep) { tl.push(tlAcc); tlAcc = 0; tlN = 0;
            if (tl.length > 600) { for (let i = 0; i < 300; i++) tl[i] = Math.max(tl[2 * i], tl[2 * i + 1]); tl.length = 300; tlStep *= 2; } }
        }
      }
      strip(wave, live, 70, st.paused);
      g.clearRect(0, 0, W, H);
      const acc = color(document.documentElement, "--accent", "#8B8CF7"), hot = "#ff5a6e";
      // мягкое свечение — громче голос, ярче
      const glow = g.createRadialGradient(cx, cy, R0 * 0.97, cx, cy, Rmax);
      const gl = st.paused ? 0.08 + 0.05 * Math.sin(st.t * 2) : 0.10 + 0.35 * st.smooth;
      glow.addColorStop(0, "rgba(255,90,110,0)"); glow.addColorStop(0.08, `rgba(255,90,110,${gl.toFixed(3)})`); glow.addColorStop(1, "rgba(255,90,110,0)");   // лицо — без тени
      g.fillStyle = glow; g.beginPath(); g.arc(cx, cy, Rmax, 0, Math.PI * 2); g.fill();
      // лучи
      const rot = still() ? 0 : st.t * 0.12;
      g.lineCap = "round"; g.lineWidth = Math.max(2, Math.min(W, H) * 0.011);
      for (let i = 0; i < N; i++) {
        const a = rot + i / N * Math.PI * 2 - Math.PI / 2;
        const v = st.paused ? 0.10 + 0.05 * Math.sin(st.t * 2 + i * 0.3) : hist[i % N] * (0.75 + 0.25 * Math.sin(i * 1.7 + st.t * 3));
        const len = (Rmax - R0) * (0.08 + 0.92 * Math.min(1, v * 1.6));
        const k = i / N;
        g.strokeStyle = st.paused ? `rgba(160,166,186,${(0.35 + 0.2 * v).toFixed(3)})` : mix(acc, hot, 0.5 + 0.5 * Math.sin(k * Math.PI * 2 + st.t * 0.6), 0.55 + 0.45 * Math.min(1, v * 2));
        g.beginPath(); g.moveTo(cx + Math.cos(a) * (R0 + 2 * dpr), cy + Math.sin(a) * (R0 + 2 * dpr));
        g.lineTo(cx + Math.cos(a) * (R0 + 2 * dpr + len), cy + Math.sin(a) * (R0 + 2 * dpr + len)); g.stroke();
      }
    }
    /* лента волны: столбики по центру, скруглённые; свежие (справа) — ярче, в цвет записи; пауза — серые */
    function strip(c, arr, slots, dim) {
      const r = c.getBoundingClientRect(); if (!r.width) return;
      const w = Math.round(r.width * dpr), h = Math.round(r.height * dpr); if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
      const g = c.getContext("2d"); g.clearRect(0, 0, w, h);
      const acc = color(document.documentElement, "--accent", "#8B8CF7"), gap = w / slots, bw = Math.max(2 * dpr, gap * 0.52);
      g.lineCap = "round"; g.lineWidth = bw;
      const off = slots - arr.length;
      for (let i = 0; i < slots; i++) {
        const v = i >= off ? arr[i - off] : 0, x = i * gap + gap / 2, k = i / slots;
        const len = Math.max(bw, (h - bw) * Math.min(1, 0.06 + v * 1.25));
        g.strokeStyle = dim ? `rgba(160,166,186,${(0.25 + 0.35 * k).toFixed(3)})` : i < off ? `rgba(160,166,186,.22)` : mix(acc, "#ff5a6e", 0.35 + 0.65 * k, 0.35 + 0.65 * k);
        g.beginPath(); g.moveTo(x, h / 2 - len / 2); g.lineTo(x, h / 2 + len / 2); g.stroke();
      }
    }
    const wave = p.querySelector(".dwrec-wave"), print = p.querySelector(".dwrec-print");
    // два цвета (#rrggbb или rgb()) -> rgba смеси
    function rgb(c) {
      const m = /^#([0-9a-f]{6})$/i.exec(c);
      if (m) return [parseInt(m[1].slice(0, 2), 16), parseInt(m[1].slice(2, 4), 16), parseInt(m[1].slice(4), 16)];
      const n = String(c).match(/[\d.]+/g); return n && n.length >= 3 ? n.slice(0, 3).map(Number) : [139, 140, 247];
    }
    function mix(a, b, t, al) { const x = rgb(a), y = rgb(b); return `rgba(${x.map((v, i) => Math.round(v + (y[i] - v) * t)).join(",")},${al.toFixed(3)})`; }

    const ctl = {
      get on() { return st.on; },
      start() {
        hist.fill(0); live.length = 0; tl.length = 0; tlStep = 1; tlAcc = 0; tlN = 0; liveAcc = 0; st.on = true; st.paused = false; st.level = st.smooth = 0; st.last = 0; st.sure = 0;
        p.classList.remove("done", "paused"); p.classList.add("on"); cv.classList.add("on");
        $(".dwrec-t").textContent = "0:00"; $(".dwrec-pz").textContent = "Пауза"; $(".dwrec-hint").textContent = "Пишу всё подряд — пока идёт запись, я молчу";
        $(".dwrec-hint").classList.remove("warn"); resetX();
        cancelAnimationFrame(st.raf); st.raf = requestAnimationFrame(draw);
        if (o.focus !== false) setTimeout(() => { try { $(".dwrec-st").focus({ preventScroll: true }); } catch (e) { } }, 50);
      },
      update(e) {
        if (!e) return;
        if (e.level != null) st.level = Math.max(0, Math.min(1, +e.level || 0));
        if (e.sec != null) $(".dwrec-t").textContent = fmt(e.sec);
        if (e.paused != null && !!e.paused !== st.paused) {
          st.paused = !!e.paused; p.classList.toggle("paused", st.paused);
          $(".dwrec-pz").textContent = st.paused ? "Продолжить" : "Пауза";
          $(".dwrec-lbl").textContent = st.paused ? "Пауза" : "Запись";
        }
        const h = $(".dwrec-hint");
        if (e.warn) { h.textContent = e.warn; h.classList.add("warn"); }
        else if (e.warn === "" || e.warn === null) { h.textContent = "Пишу всё подряд — пока идёт запись, я молчу"; h.classList.remove("warn"); }
      },
      saved(r) {
        st.on = false; cancelAnimationFrame(st.raf); cv.classList.remove("on");
        p.classList.add("on", "done");
        $(".dwrec-info").textContent = [fmt(r && r.sec), mb(r && r.size), (r && r.where) || "в «Облаке Лиры»"].filter(Boolean).join(" · ");
        print.hidden = tl.length < 3;                       // отпечаток всей записи (запись с другого окна — без него)
        if (!print.hidden) { const n = 64, out = []; for (let i = 0; i < n; i++) { const a = Math.floor(i * tl.length / n), b = Math.max(a + 1, Math.floor((i + 1) * tl.length / n)); out.push(Math.max(...tl.slice(a, b))); }
          requestAnimationFrame(() => strip(print, out, n, false)); }
        if (o.focus !== false) setTimeout(() => { try { $(".dwrec-go").focus({ preventScroll: true }); } catch (e) { } }, 50);
      },
      hide() { st.on = false; cancelAnimationFrame(st.raf); cv.classList.remove("on"); p.classList.remove("on", "done", "paused"); },
    };
    function resetX() { st.sure = 0; const x = $(".dwrec-x"); x.classList.remove("sure"); x.textContent = "✕"; }
    $(".dwrec-pz").onclick = () => o.onPause && o.onPause(!st.paused);
    $(".dwrec-st").onclick = () => o.onStop && o.onStop();
    $(".dwrec-x").onclick = () => {                     // удалить — тем же нажатием второй раз (окна подтверждения нет)
      const x = $(".dwrec-x");
      if (st.sure && Date.now() - st.sure < 3500) { resetX(); o.onCancel && o.onCancel(); return; }
      st.sure = Date.now(); x.classList.add("sure"); x.textContent = "Удалить запись?";
      setTimeout(() => { if (st.sure && Date.now() - st.sure >= 3400) resetX(); }, 3600);
    };
    $(".dwrec-go").onclick = () => { ctl.hide(); o.onBrief && o.onBrief(); };
    $(".dwrec-later").onclick = () => { ctl.hide(); o.onClose && o.onClose(); };
    return ctl;
  }
  window.DewiarRec = { mount, fmt };
})();
