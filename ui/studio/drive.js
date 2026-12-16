/* «Облако Лиры» в «Моих файлах» (1.0.23; владелец 17.11: «в Лире нужно место типа сетевой флешки: закидываешь — и
   открывается с любого устройства, Лира знает, что там… красиво, стильно, привлекательно»). Ядро — core/drive.py
   (команды drive_status, drive_sync, drive_remove, drive_open, drive_add_path; событие "drive"), сервер — cloud/drive.php.
   Сверху — облако и шкала места, ниже — свои устройства, зона «перетащите сюда» и плитки файлов. Плитки — все файлы
   «Моих файлов»: из облака и те, что пока только здесь (облако выключено, файл больше 25 МБ, отправляется). */
const LDV = { st: null, adding: [], tr: {}, brief: "" };
const LDV_K = { pdf: "PDF", doc: "DOC", sheet: "XLS", slides: "PPT", image: "IMG", text: "TXT", archive: "ZIP", audio: "AUDIO" };
const LDV_EXT = /\.(pdf|docx|odt|xlsx|pptx|txt|md|csv|html?|jpe?g|png|webp|zip|7z|rar|tar|gz|tgz|ogg|oga|opus|m4a|mp3|aac|amr)$/i;
const LDV_AUDIO = /\.(ogg|oga|opus|m4a|mp3|aac|amr)$/i;            // 1.1.93: записи диктофона и аудиофайлы — до 120 МБ
const cldMax = (n) => LDV_AUDIO.test(n) ? 120 * 1048576 : 25 * 1048576;
const cldMB = (b) => !b ? "0 МБ" : b >= 1048576 ? (b / 1048576).toFixed(b >= 10485760 ? 0 : 1).replace(".", ",") + " МБ" : Math.max(1, Math.round(b / 1024)) + " КБ";
const cldKind = (n) => { const e = (String(n).split(".").pop() || "").toLowerCase();
  return e === "pdf" ? "pdf" : /^(docx|odt)$/.test(e) ? "doc" : /^(xlsx|csv)$/.test(e) ? "sheet" : e === "pptx" ? "slides" : /^(jpe?g|png|webp)$/.test(e) ? "image" : /^(zip|7z|rar|tar|gz|tgz)$/.test(e) ? "archive" : LDV_AUDIO.test("." + e) ? "audio" : "text"; };
const LDV_DEV = {
  pc: '<svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/></svg>',
  phone: '<svg viewBox="0 0 24 24"><rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M11 18.5h2"/></svg>',
};

function cldRender(st) {
  if (!st || !$("#ld")) return;
  LDV.st = st;
  const used = st.used || 0, quota = st.quota || 200 * 1048576, pct = Math.min(1, used / quota);
  $("#ld-used").textContent = cldMB(used); $("#ld-quota").textContent = "из " + cldMB(quota);
  const C = 2 * Math.PI * 18, ring = $("#ld-ring");
  ring.style.strokeDasharray = `${C}`; ring.style.strokeDashoffset = `${C * (1 - pct)}`;
  $("#ld-meter").classList.toggle("full", pct > 0.9);
  $("#ld-meter").setAttribute("aria-label", `Занято ${cldMB(used)} из ${cldMB(quota)}`);
  // свои устройства: облако на всех — у каждого галочка
  const devs = (st.devices || []).length ? st.devices : [{ name: "Этот компьютер", app: "pc", me: true }];
  $("#ld-devs").innerHTML = devs.map(d => `<li class="${d.me ? "me" : ""}">${LDV_DEV[d.app === "phone" || d.app === "web" ? "phone" : "pc"]}`
    + `<span>${escH(d.me ? "Этот компьютер" : d.name || (d.app === "pc" ? "Компьютер" : "Телефон"))}</span>`
    + `${st.why ? "" : '<i aria-label="на связи"></i>'}</li>`).join("");
  // выключено: нет входа или шифрования — одна понятная кнопка
  const off = $("#ld-off"); off.hidden = !st.why;
  $("#ld").classList.toggle("is-off", !!st.why);
  if (st.why === "e2e") {
    $("#ld-off-t").textContent = "Облако хранит файлы зашифрованными — ключ есть только у ваших устройств, сервер Dewiar их не прочтёт. Включите, и файлы появятся на всех ваших компьютерах и телефоне.";
    $("#ld-on").hidden = false;
  } else if (st.why === "nokey") {
    $("#ld-off-t").textContent = "Облаку нужен мозг Dewiar или вход аккаунтом — студия → «Мозг». Пока файлы — только на этом компьютере.";
    $("#ld-on").hidden = true;
  }
  const err = st.error ? `Облако: ${st.error}` : st.full ? `«${st.full}» не поместился — в облаке не хватает места` : "";
  $("#ld-sub").textContent = err || "Ваши файлы — на всех ваших устройствах. Лира знает, что в них, и ответит.";
  $("#ld-sub").classList.toggle("bad", !!err);
  cldGrid();
}

/* плитки: облако + то, что пока только здесь (DC.files — «Мои файлы» этого компьютера, links.js) */
function cldGrid() {
  const g = $("#ld-grid"); if (!g) return;
  const st = LDV.st || { files: [] }, cloud = st.files || [], names = new Set(cloud.map(f => f.name));
  const local = (typeof DC === "object" ? DC.files : []).filter(f => !String(f.path).includes("/") && !names.has(f.path));
  const busy = String(st.busy || "");
  const tiles = LDV.adding.map(n => ({ name: n, fly: true }))
    .concat(cloud.map(f => Object.assign({ cloud: true }, f)))
    .concat(local.map(f => ({ name: f.path, size: f.size, here: true, only: true, err: f.error })));
  g.innerHTML = tiles.map((f, i) => {
    const k = f.kind || cldKind(f.name);
    const up = busy.startsWith("up:" + f.name + ":"), down = busy.startsWith("down:" + f.name + ":");
    const where = f.fly ? "отправляется в облако…" : up ? "отправляется в облако…" : down ? "приходит с другого устройства…"
      : f.only ? (st.why ? "только на этом компьютере" : f.size > cldMax(f.name) ? `больше ${cldMax(f.name) / 1048576} МБ — только здесь` : "отправляется в облако…")
      : f.here ? "на всех устройствах" : "в облаке · скоро будет здесь";
    return `<article class="ld-f k-${k}${f.fly || up || down ? " moving" : ""}${f.here && !f.only && !up && !down ? " synced" : ""}" data-i="${i}" tabindex="0" title="${escH(f.name)}">`
      + `<span class="ld-k">${LDV_K[k]}</span><b>${escH(f.name)}</b>`
      + `<small>${f.size ? cldMB(f.size) + " · " : ""}${escH(where)}</small>`
      + (k === "audio" && !f.fly ? cldAudio(f, i) : "")
      + (f.fly ? "" : `<button class="ld-x" type="button" data-x="${i}" aria-label="Убрать «${escH(f.name)}»" title="Убрать отовсюду">×</button>`)
      + `</article>`;
  }).join("");
  LDV.tiles = tiles;
  $("#ld-grid").classList.toggle("empty", !tiles.length);
  const n = cloud.length + local.length;
  $("#ld-know").textContent = n ? `Лира знает ${n} ${n % 10 === 1 && n % 100 !== 11 ? "файл" : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 10 || n % 100 >= 20) ? "файла" : "файлов"} — спросите о любом.`
    : "Пока пусто — положите сюда первый файл: инструкцию, договор, конспект.";
}

async function cldLoad(fresh) {
  try { cldRender(await core.call("drive_status", { fresh: !!fresh })); } catch (e) { /* ядро старее — карточка остаётся как есть */ }
  cldTr();
}

/* ---------- записи (1.1.93): «Слушать», «Расшифровать» и выжимка — той же карточкой, что в виджете (assets/recbrief.js) ---------- */
const cldBase = (p) => String(p || "").split(/[\\/]/).pop();
async function cldTr() {                                        // расшифровки по имени файла записи (последняя — главная)
  try {
    const r = await core.call("transcribe_list", {}), m = {};
    for (const x of (r.items || []).slice().reverse()) m[cldBase(x.src)] = x;
    LDV.tr = m; cldGrid();
  } catch (e) { /* без «Расшифровки» — плитки без кнопки */ }
}
function cldAudio(f, i) {
  const x = LDV.tr[f.name];
  const st = !x ? "" : x.state === "wait" || x.state === "run" ? `расшифровываю${x.pct != null ? " " + x.pct + " %" : "…"}`
    : x.bstate === "run" ? "делаю выжимку…" : x.bstate === "done" ? "есть выжимка" : x.state === "done" ? "есть текст" : "";
  const go = !f.here ? "" : !x || x.state === "err" || x.state === "stop" ? `<button type="button" data-tr="${i}">Расшифровать</button>`
    : `<button type="button" data-br="${i}">${x.bstate === "done" ? "Выжимка" : "Открыть"}</button>`;
  return `<span class="ld-au"><button type="button" data-play="${i}" aria-label="Слушать">▶</button>${go}${st ? `<em>${escH(st)}</em>` : ""}</span>`;
}
function cldBrief(name) {
  const x = LDV.tr[name]; if (!x || !window.DewiarBrief) return;
  LDV.brief = name; LDV.msg = "";
  let back = document.getElementById("ldb");
  if (!back) {
    back = document.createElement("div"); back.id = "ldb"; back.className = "ldb-back";
    back.innerHTML = `<div class="ldb" role="dialog" aria-modal="true" aria-label="Выжимка записи"><button class="ldb-x" type="button" aria-label="Закрыть">✕</button><div class="ldb-b"></div></div>`;
    document.body.appendChild(back);
    back.addEventListener("click", (e) => { if (e.target === back || e.target.closest(".ldb-x")) cldBriefClose(); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && back.classList.contains("on")) cldBriefClose(); });
    const act = (cmd, then) => core.call(cmd, { id: LDV.tr[LDV.brief].id }).then(r => { then && then(r); cldBriefRender(); }).catch(er => { LDV.msg = er.message; cldBriefRender(); });
    DewiarBrief.bind(back, {
      note: () => act("transcribe_note", r => { LDV.tr[LDV.brief].note = r.note; LDV.msg = `Заметка «${r.title}» — в «Заметках», папка «Записи».`; }),
      open_note: () => { const n = LDV.tr[LDV.brief].note; cldBriefClose(); if (window.ntGoto) ntGoto(n); },
      remind: () => act("transcribe_remind", r => { const n = (r.set || []).length; LDV.msg = n ? `Поставила напоминаний: ${n}.` : "Сроки не разобрала — задачи остались галочками в заметке."; }),
      text: () => { const f = (LDV.tr[LDV.brief].files || [])[0]; if (f) core.call("ws_open", { path: f }).catch(er => toast(er.message)); },
      retry: () => cldTranscribe(LDV.brief),
      brief: () => act("transcribe_brief", r => { LDV.tr[LDV.brief] = r; }),
    });
  }
  cldBriefRender(); back.classList.add("on");
  setTimeout(() => { const b = back.querySelector(".ldb-x"); if (b) b.focus({ preventScroll: true }); }, 30);
}
function cldBriefRender() { const b = document.querySelector("#ldb .ldb-b"); if (b && LDV.brief) b.innerHTML = DewiarBrief.html(LDV.tr[LDV.brief], LDV.msg); }
function cldBriefClose() { const b = document.getElementById("ldb"); if (b) b.classList.remove("on"); LDV.brief = ""; }
async function cldTranscribe(name) {
  try { const x = await core.call("transcribe_start", { kn: name, name: name.replace(/\.[^.]+$/, ""), brief: true }); LDV.tr[name] = x; cldGrid(); cldBrief(name); }
  catch (e) { toast(e.message, 5000); }
}

/* что бросили: сами файлы, а если система отдала только ссылки file://… (17.11, владелец: «перетягиваю pdf — ничего не
   происходит»; так бывает на Linux под Wayland, из браузера и некоторых файловых менеджеров) — пути, их ядро возьмёт с диска */
function cldDropped(e) {
  const dt = e.dataTransfer || {}, files = [...(dt.files || [])];
  const uris = files.length ? "" : String((dt.getData && dt.getData("text/uri-list")) || "");
  const paths = uris.split(/\r?\n/).map(u => u.trim()).filter(u => /^file:\/\//i.test(u)).map(u => {
    const p = decodeURIComponent(u.replace(/^file:\/\/(localhost)?/i, "")); return /^\/[A-Za-z]:\//.test(p) ? p.slice(1) : p; });
  return { files, paths, types: [...(dt.types || [])].join(",") };
}

/* добавить: файл в «Мои файлы» (как «Добавить файлы…»), облако заберёт его сразу (ядро будит обмен) */
async function cldAdd(files, paths, types) {
  const a = window.api && window.api();
  if (!files.length && !(paths || []).length) {
    // на Linux файл следом отдаст окно (ui/app.py _drop_hook → dwNativeDrop); не дождались — подсказка и строка в журнал
    clearTimeout(LDV.missT);
    LDV.missT = setTimeout(() => {
      toast("Файл не дошёл до окна — нажмите на поле с пунктиром и выберите его", 5000);
      core.call("js_errors", { errors: [`cloud (studio): drop without a file, got: ${types || "nothing"}`] }).catch(() => {});
    }, 1600);
    return;
  }
  clearTimeout(LDV.missT); LDV.lastDrop = Date.now();
  // владелец 17.11: положил файл в облако — включаем облако сами (шифрование на устройстве), без кнопки «Включить»
  const st = await core.call("drive_status", {}).catch(() => LDV.st);
  if (st && st.why === "e2e") {
    try { await core.call("sync_e2e", { on: true }); toast("Облако включено — файлы шифруются на ваших устройствах", 3500); }
    catch (e) { /* не вышло — файл ляжет в «Мои файлы», облако подскажет кнопкой */ }
  }
  for (const p of paths || []) {
    const n = p.split(/[\\/]/).pop();
    if (!LDV_EXT.test(n)) { toast(`«${n}» — такие файлы облако не берёт: PDF, Word, Excel, PowerPoint, текст, картинки, архивы и аудио`, 5000); continue; }
    LDV.adding.push(n); cldGrid();
    try { const r = await core.call("drive_add_path", { path: p }); if (typeof renderKn === "function" && r && r.files) renderKn(r.files); }
    catch (e) { toast(`${n}: ${e.message}`, 5000); }
    LDV.adding = LDV.adding.filter(x => x !== n);
  }
  for (const f of files || []) {
    if (!LDV_EXT.test(f.name)) { toast(`«${f.name}» — такие файлы облако не берёт: PDF, Word, Excel, PowerPoint, текст, картинки, архивы и аудио`, 5000); continue; }
    if (f.size > cldMax(f.name)) { toast(`«${f.name}» больше ${cldMax(f.name) / 1048576} МБ — в облако такой не поместится`, 5000); continue; }
    LDV.adding.push(f.name); cldGrid();
    try {
      if (f.size > 11e6) {                       // большое через окно ядра не передать — пусть ядро возьмёт сам файл с диска
        const p = a && a.pick_file ? await a.pick_file(`Файл «${f.name}» (*${f.name.slice(f.name.lastIndexOf("."))})`) : "";
        if (!p) throw new Error("большой файл — выберите его ещё раз в окне");
        await core.call("drive_add_path", { path: p });
      } else {
        const b64 = await new Promise((ok, bad) => { const fr = new FileReader(); fr.onload = () => ok(fr.result); fr.onerror = bad; fr.readAsDataURL(f); });
        const r = await core.call("knowledge_add", { name: f.name, b64 });
        if (typeof renderKn === "function") renderKn(r.files);
      }
    } catch (e) { toast(`${f.name}: ${e.message}`, 5000); }
    LDV.adding = LDV.adding.filter(x => x !== f.name);
  }
  cldGrid();
  setTimeout(() => cldLoad(true), 1200);
}

/* файл, брошенный на окно студии, отдало само окно (Linux, ui/app.py _drop_hook): страница его уже приняла — ничего;
   открыты «Мои файлы» — в облако */
window.dwNativeDrop = (paths) => {
  if (Date.now() - (LDV.lastDrop || 0) < 3000 || !Array.isArray(paths) || !paths.length) return;
  const pg = $("#p-docs"); if (!pg || !pg.classList.contains("cur")) return;
  cldAdd([], paths);
};

(function cldInit() {
  if (!$("#ld")) return;
  const drop = $("#ld-drop");
  $("#ld-file").onchange = (e) => { const fs = [...e.target.files]; e.target.value = ""; if (fs.length) cldAdd(fs, []); };
  drop.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); $("#ld-file").click(); } });
  // принимает вся карточка облака, а не только поле с пунктиром (бросили на плитки — тоже в облако)
  const card = $("#ld");
  ["dragenter", "dragover"].forEach(t => card.addEventListener(t, (e) => { e.preventDefault(); e.stopPropagation(); if (e.dataTransfer) e.dataTransfer.dropEffect = "copy"; drop.classList.add("over"); }));
  card.addEventListener("dragleave", (e) => { if (!card.contains(e.relatedTarget)) drop.classList.remove("over"); });
  card.addEventListener("dragend", () => drop.classList.remove("over"));
  card.addEventListener("drop", (e) => { e.preventDefault(); e.stopPropagation(); drop.classList.remove("over");
    const d = cldDropped(e); if (d.files.length || d.paths.length) { drop.classList.add("caught"); setTimeout(() => drop.classList.remove("caught"), 700); } cldAdd(d.files, d.paths, d.types); });
  // Ctrl+V: файл, скопированный в проводнике (Ctrl+C), — тоже в облако, пока открыты «Мои файлы»
  document.addEventListener("paste", (e) => {
    const pg = $("#p-docs"); if (!pg || !pg.classList.contains("cur") || /^(INPUT|TEXTAREA)$/.test((e.target || {}).tagName || "")) return;
    const cd = e.clipboardData || {}, fs = [...(cd.files || [])];
    const d = fs.length ? { files: fs, paths: [] } : cldDropped({ dataTransfer: cd });
    if (!d.files.length && !d.paths.length) return;
    e.preventDefault(); cldAdd(d.files, d.paths);
  });
  $("#ld-on").onclick = () => core.call("sync_e2e", { on: true }).then(() => { toast("Облако включено — файлы уже летят", 3500); setTimeout(() => cldLoad(true), 1500); }).catch(e => toast(e.message));
  $("#ld-grid").addEventListener("click", async (e) => {
    const x = e.target.closest("[data-x]");
    if (x) {
      e.stopPropagation();
      const f = LDV.tiles[+x.dataset.x]; if (!f) return;
      if (!await ask(`Убрать «${f.name}» из облака? Файл пропадёт на всех ваших устройствах (здесь — в корзину).`, { ok: "Убрать" })) return;
      try { cldRender(await core.call("drive_remove", { name: f.name })); if (typeof loadDocs === "function") loadDocs(); } catch (er) { toast(er.message); }
      return;
    }
    const au = e.target.closest("[data-play],[data-tr],[data-br]");
    if (au) {                                                // запись: ▶ — программой системы, «Расшифровать» / «Выжимка»
      e.stopPropagation();
      const f = LDV.tiles[+(au.dataset.play || au.dataset.tr || au.dataset.br)]; if (!f) return;
      if (au.dataset.play != null) core.call("drive_open", { name: f.name }).catch(er => toast(er.message));
      else if (au.dataset.tr != null) cldTranscribe(f.name);
      else cldBrief(f.name);
      return;
    }
    const t = e.target.closest(".ld-f"); if (!t) return;
    const f = LDV.tiles[+t.dataset.i]; if (!f || f.fly) return;
    if (LDV.tr[f.name] && LDV.tr[f.name].state !== "err") { cldBrief(f.name); return; }   // у записи есть расшифровка — выжимка
    core.call("drive_open", { name: f.name }).catch(er => toast(er.message));
  });
  $("#ld-grid").addEventListener("keydown", (e) => { if ((e.key === "Enter") && e.target.classList.contains("ld-f")) e.target.click(); });
  core.on("drive", (e) => { if ($("#p-docs") && $("#p-docs").classList.contains("cur")) cldRender(e); });
  core.on("transcribe", (e) => {                          // ход расшифровки — на плитке и в открытой выжимке
    if (!e.item) return;
    const n = cldBase(e.item.src); if (!n) return;
    LDV.tr[n] = e.item; if ($("#p-docs") && $("#p-docs").classList.contains("cur")) cldGrid();
    if (LDV.brief === n) cldBriefRender();
  });
  window.cldLoad = cldLoad; window.cldGrid = cldGrid;
})();
