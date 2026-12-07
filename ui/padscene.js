/* «Образы» — вкладка блокнота у виджета рядом с «Пультом» и «Облаком» (30.11; владелец: «людям нравится визуализация…
   может, там, где у нас „Пульт“, „Облачная флешка“… чтобы можно было включить и разные сценарии с частицами»; люди: «на
   весь экран, как скринсейвер, когда музыка играет — для релакса»). Сама сцена — ui/assets/scene.js (движок «Лира
   показывает»): «Музыка», «Сны», «Радар», «Покой», «Дыхание», «Угадайка»; ⤢ — то же во весь экран (ui/scene.html, Esc — назад).
   Холст живёт, только пока вкладку видно: ушли на лист или спрятали блокнот — видеокарта свободна. */
(() => {
  const el = (s) => document.querySelector(s);
  const A = () => (window.pywebview && window.pywebview.api) || null;
  const KEY = "dw.scene.mode";
  const SC = { active: false, run: null, mode: (() => { try { return localStorage.getItem(KEY) || "music"; } catch (e) { return "music"; } })() };

  const st = document.createElement("style");
  st.textContent = `
  .tab.sc { width: 27px; padding: 6px 0; justify-content: center; margin-left: -2px; } .tab.sc svg { width: 19px; height: 19px; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; transition: transform .2s; }
  .tab.sc:hover svg { transform: rotate(-12deg) scale(1.06); } .tab.sc.on { color: var(--pu-think, var(--acc)); }
  body.play .tab.sc { display: none; }
  body.scene #tabs .tab.on { background: transparent; box-shadow: none; color: var(--muted); }
  #scene { display: none; flex: 1; min-height: 0; flex-direction: column; gap: 10px; padding: 4px 12px 12px; }
  body.scene #scene { display: flex; }
  body.scene #tools, body.scene #sheet, body.scene #foot, body.scene #play, body.scene #pult, body.scene #pu-strip, body.scene #cloud { display: none !important; }
  .sc-ib { position: absolute; z-index: 4; top: 12px; right: 12px; width: 35px; height: 35px; border: 0; border-radius: 999px; color: #fff; cursor: pointer;
    display: grid; place-items: center; background: rgba(255,255,255,.13); -webkit-backdrop-filter: blur(14px); backdrop-filter: blur(14px);
    box-shadow: 0 6px 22px -10px rgba(0,0,0,.55); transition: background .2s, transform .2s; }
  .sc-ib:hover { background: rgba(255,255,255,.22); transform: scale(1.05); }
  .sc-ib svg { width: 16px; height: 16px; fill: none; stroke: currentColor; stroke-width: 1.9; stroke-linecap: round; stroke-linejoin: round; }
  .sc-view { position: relative; flex: 1; min-height: 180px; border-radius: 18px; cursor: default; box-shadow: 0 18px 40px -22px rgba(6,8,30,.7), inset 0 0 0 1px rgba(255,255,255,.06); }
  .sc-act { position: absolute; right: 12px; bottom: 12px; z-index: 3; display: flex; gap: 6px; }
  .sc-act[hidden] { display: none; }
  #sc-view .sc-say { bottom: 62px; padding: 0 14px; font-size: 14.5px; }
  .sc-act button { border: 0; border-radius: 11px; padding: 8px 13px; font: 600 12.5px/1 inherit; font-family: inherit; cursor: pointer;
    background: rgba(255,255,255,.16); color: #fff; -webkit-backdrop-filter: blur(8px); backdrop-filter: blur(8px); transition: background .2s; }
  .sc-act button:hover { background: rgba(255,255,255,.26); }
  .sc-none[hidden], .sc-view[hidden] { display: none; }
  .sc-none { flex: 1; display: grid; place-items: center; text-align: center; color: var(--muted); font-size: 13px; padding: 20px; border-radius: 18px; background: var(--chip); }
  #scene button:focus-visible { outline: none; box-shadow: 0 0 14px var(--pu-glow, rgba(139,140,247,.5)); }`;
  document.head.appendChild(st);

  const tab = document.createElement("button");
  tab.id = "sc-tab"; tab.className = "tab sc"; tab.type = "button"; tab.setAttribute("role", "tab"); tab.setAttribute("aria-selected", "false");
  tab.title = "Образы — частицы под музыку, для покоя, дыхания и игры"; tab.setAttribute("aria-label", "Образы");
  // орбита — ядро, кольцо и спутник одним тонким контуром, как облачко рядом (владелец 06.12: «иконка „образы“ не очень
  // подходит… нравится, как выглядит иконка флешки рядом»; из семи вариантов выбрал «3 · Орбита»)
  tab.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="3.2"/><path d="M12 3.8a8.2 8.2 0 1 1-7.3 4.5"/>'
    + '<circle cx="6.6" cy="5.6" r="1.4"/></svg>';
  const after = el("#cl-tab") || el("#pt-tab");
  el("#top").insertBefore(tab, after ? after.nextSibling : el("#tabs"));

  const box = document.createElement("section");
  box.id = "scene"; box.setAttribute("aria-label", "Образы");
  box.innerHTML = `
    <div class="sc-view" id="sc-view"><button type="button" class="sc-ib" id="sc-full" title="Во весь экран — как заставка (Esc — назад)" aria-label="Во весь экран"><svg viewBox="0 0 24 24"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg></button><div class="sc-act" id="sc-act" hidden><button type="button" id="sc-ans">Ответ</button><button type="button" id="sc-read" hidden>Читать</button><button type="button" id="sc-next">Дальше</button></div></div>
    <div class="sc-none" id="sc-none" hidden>Образы здесь не получатся: в системе включено «меньше движения» или нет ускорения графики.</div>`;
  (el("#cloud") || el("#pult") || el("#play")).after(box);

  let pick = null;                                        // «таблетка» со списком сценариев — Scene.menu (одна на вкладку и окно)
  function marks() {
    if (!pick && window.Scene && Scene.menu) pick = Scene.menu(el("#sc-view"), { mode: SC.mode, onPick: setMode });
    if (pick) pick.set(SC.mode);
    el("#sc-act").hidden = !["guess", "dream", "radar"].includes(SC.mode);
    el("#sc-ans").hidden = SC.mode !== "guess"; el("#sc-read").hidden = SC.mode !== "radar";
    el("#sc-view").style.cursor = SC.mode === "radar" ? "pointer" : "";
  }
  // «Радар»: статья — в браузере, по нажатию
  const openUrl = (u) => { const a = A(); if (a && a.open_url && /^https?:\/\//i.test(u)) a.open_url(u); };
  async function run() {
    if (!SC.active || document.hidden || SC.run || SC.loading) return;
    if (!window.Scene || !Scene.ok()) { el("#sc-view").hidden = true; el("#sc-none").hidden = false; return; }
    SC.loading = true;
    try { await Scene.ready(); } catch (e) { SC.loading = false; el("#sc-view").hidden = true; el("#sc-none").hidden = false; return; }
    SC.loading = false;
    if (!SC.active || document.hidden || SC.run) return;
    SC.run = Scene.start(el("#sc-view"), { mode: SC.mode, onOpen: openUrl, onMode: setMode, onState: (x) => { el("#sc-read").hidden = SC.mode !== "radar" || !x.item; } });
    if (!SC.run) { el("#sc-view").hidden = true; el("#sc-none").hidden = false; }
  }
  function halt() { if (SC.run) { SC.run.stop(); SC.run = null; } }
  function setMode(m) {
    SC.mode = m; try { localStorage.setItem(KEY, m); } catch (e) { }
    marks(); if (SC.run) SC.run.mode(m);
  }
  function enter() {
    if (SC.active) return;
    if (window.pultLeave) pultLeave();
    if (window.cloudLeave) cloudLeave();
    if (document.body.classList.contains("play") && window.padMode) padMode("notes");
    SC.active = true; document.body.classList.add("scene");
    tab.classList.add("on"); tab.setAttribute("aria-selected", "true");
    try { if (typeof saveNow === "function") saveNow(); } catch (e) { }
    marks(); run();
  }
  function leave() {
    if (!SC.active) return;
    SC.active = false; document.body.classList.remove("scene");
    tab.classList.remove("on"); tab.setAttribute("aria-selected", "false");
    halt();
  }
  window.sceneLeave = leave;
  window.sceneOpen = enter;                       // Пульт открылся сам (Лира думает) — после возвращает сюда
  tab.onclick = () => (SC.active ? null : enter());
  el("#tabs").addEventListener("click", leave, true);
  for (const id of ["#b-new", "#b-play", "#b-list", "#pt-tab", "#cl-tab"]) { const b = el(id); if (b) b.addEventListener("click", leave, true); }
  el("#sc-ans").onclick = () => SC.run && SC.run.reveal();
  el("#sc-next").onclick = () => SC.run && SC.run.next();
  el("#sc-read").onclick = () => SC.run && SC.run.read();
  el("#sc-view").addEventListener("click", (e) => { if (SC.mode === "radar" && SC.run && !e.target.closest("button, .sc-pick")) SC.run.read(); });
  el("#sc-full").onclick = () => { const a = A(); if (a && a.scene_open) { halt(); a.scene_open(SC.mode); } };
  // блокнот спрятали — холст отдаёт видеокарту; показали снова на этой вкладке — сцена заново
  document.addEventListener("visibilitychange", () => { if (document.hidden) halt(); else run(); });
  // окно во весь экран закрыли — блокнот снова в фокусе, вкладка снова живая
  window.addEventListener("focus", () => { if (SC.active) setTimeout(run, 200); });
  window.sceneState = () => ({ active: SC.active, mode: SC.mode, running: !!SC.run });
  marks();
})();
