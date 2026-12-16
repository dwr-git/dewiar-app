//@ Телефон и веб-версия, часть 26: диктофон, аудиофайл и выжимка записи (1.1.93).
//@ Собирается в android/assets/www/app.js (tools/app_join.py) — порядок частей = порядок исполнения; шапка «//@» в app.js не попадает.
/* ---------- диктофон и выжимка записи (1.1.93, владелец 16.12) ----------
   «Транскрибация — по умолчанию у всех… режим „диктофон“: в скрепке не только загрузить аудио, но и „записать“ — любой длины…
   доступно в „Облаке Лиры“; эффектно, когда пишет; после записи одним нажатием — расшифровка и выжимка, краткая суть с
   возможностью добавить в заметки». Как на компьютере (core/recorder.py, transcribe.py, recbrief.py; виджет ui/hud.html):
   - скрепка: «Записать звук» (RecService.java — служба с микрофоном, пишет и с погасшим экраном) и «Аудиофайл» (выбор
     системы, копия в files/rec); вид записи — ui/assets/recui.js (кольцо волны вокруг Лиры, таймер, «Пауза» и «Стоп»);
   - «Расшифровать и сделать выжимку»: запись -> сервер распознавания кусками (AudioFile.java, «[мм:сс] …»), выжимка — та же
     модель, то же описание (data/recbrief.json -> window.DEWIAR_BRIEF), карточка — ui/assets/recbrief.js в листе «Запись»;
   - «В заметки» — заметка «Запись: …» в папке «Записи» (тот же вид, что у компьютера), «Напомнить о задачах» — задачам
     со сроком («до пятницы») напоминания; запись — в «Облако Лиры» (шифром, по кускам из файла — Bridge.fileChunk).
   Записи и их выжимки — recs.json (последние 60). */
const RCX = { ui: null, on: false, saved: null, jobs: null, open: "", msg: "", full: false, pick: "" };
const REC_AUDIO = /\.(mp3|m4a|aac|ogg|oga|opus|amr|wav|flac|3gp|webm)$/i;
function recJobs() {
  if (!RCX.jobs) {
    try { RCX.jobs = JSON.parse(fileGet("recs.json") || "[]"); } catch (e) { RCX.jobs = []; }
    for (const j of RCX.jobs) {                 // приложение закрыли посреди работы — честно «прервалась», с «Ещё раз»
      if (j.bstate === "run") { j.bstate = "err"; j.berr = "прервалась — нажмите «Ещё раз»"; }
      if (j.state === "run" && !j.text) { j.state = "err"; j.err = "прервалась — приложение закрывали; нажмите «Ещё раз»"; }
    }
  }
  return RCX.jobs;
}
function recSave() {
  const all = recJobs(), keep = all.slice(-60);
  for (const j of all.slice(0, all.length - keep.length)) if (j.path && D.recDelete && !keep.some(k => k.path === j.path)) { try { D.recDelete(j.path); } catch (e) { } }   // старые — и файлы с телефона (копия — в облаке)
  RCX.jobs = keep; fileSave("recs.json", JSON.stringify(RCX.jobs));
}
const recJob = (id) => recJobs().find(j => j.id === id);
const recFmt = (s) => window.DewiarRec ? DewiarRec.fmt(s) : String(Math.round(s || 0));

/* ---------- запись ---------- */
function recUi() {
  if (RCX.ui || !window.DewiarRec) return RCX.ui;
  const panel = document.createElement("div"); panel.id = "recpanel";
  $("#stage").insertBefore(panel, $("#talk"));
  RCX.ui = DewiarRec.mount({ ring: $("#orbwrap"), panel, scale: 1.3, focus: false,
    onPause: (on) => D.recPause && D.recPause(on),
    onStop: () => D.recStop && D.recStop(),
    onCancel: () => D.recCancel && D.recCancel(),
    onBrief: () => { const r = RCX.saved; recEnd(); if (r) recBrief(r); },
    onClose: () => { const r = RCX.saved; recEnd(); if (!r) return;           // «Позже»: запись — в списке, расшифровать можно потом
      const job = { id: uid("r"), name: r.name.replace(/\.[^.]+$/, ""), file: r.name, path: r.path, dur: r.sec || 0, size: r.size || 0, at: Date.now(), state: "new" };
      recJobs().push(job); recSave(); recCloud(job);
      showBot(`«${r.name}» сохранена${e2eKey() ? " и уходит в «Облако Лиры» — там её и расшифровать, когда будет удобно" : "."}`); } });
  return RCX.ui;
}
function recEnd() { RCX.on = false; if (RCX.ui) RCX.ui.hide(); document.body.classList.remove("recording"); }
async function recStart() {
  if (!D.recStart) { showBot("Запись звука есть в приложении Dewiar для Android — обновите его.", "err"); return; }
  if (state === "listening") { try { stopListen(); } catch (e) { } setState("idle"); }
  stopVoice();
  let r = D.recStart();
  if (r === "perm") { if (!(await needPerm(MIC))) { showBot("Без микрофона записать не получится. Разрешите микрофон в настройках телефона.", "err"); return; } r = D.recStart(); }
  if (r) { showBot("Запись не началась: " + r, "err"); return; }
  if (!recUi()) return;
  RCX.on = true; document.body.classList.add("recording"); RCX.ui.start();
  plog("info", "🎙 диктофон: пишу");
}
N.on("rec", (e) => {
  if (e.state === "rec" || e.state === "pause") {
    if (!recUi()) return;
    if (!RCX.on || !RCX.ui.on) { RCX.on = true; document.body.classList.add("recording"); RCX.ui.start(); }    // вернулись в приложение
    RCX.ui.update({ level: e.level, sec: e.sec, paused: e.state === "pause" });
  } else if (e.state === "idle") {
    if (!RCX.ui || !RCX.on) { if (e.done) recCatchUp(); return; }
    if (e.done) { RCX.saved = e.done; RCX.on = false; RCX.ui.saved(Object.assign({ where: e2eKey() ? "в «Облако Лиры» и на телефоне" : "на телефоне" }, e.done));
      plog("info", `🎙 диктофон: сохранено «${e.done.name}» — ${recFmt(e.done.sec)}${e.why ? " (" + e.why + ")" : ""}`); if (e.why) showBot("Запись остановлена: " + e.why); }
    else { recEnd(); showBot(e.why ? (e.why[0].toUpperCase() + e.why.slice(1) + ".") : "Запись не сохранена."); }
  }
});
// вернулись в приложение, а запись идёт (её начали раньше, приложение выгружали) — показать её снова; закончилась, пока
// экрана не было (Android пересоздал его), — сохранить её в список, а не потерять
function recCatchUp() {
  try {
    const s = D.recStatus ? JSON.parse(D.recStatus() || "{}") : {};
    if (s.active && !RCX.on && recUi()) { RCX.on = true; document.body.classList.add("recording"); RCX.ui.start(); RCX.ui.update({ sec: s.sec, paused: s.paused }); }
    const r = s.done;
    if (!s.active && r && r.path && !RCX.on && !(RCX.saved && RCX.saved.path === r.path) && !recJobs().some(j => j.path === r.path)) {
      const job = { id: uid("r"), name: String(r.name).replace(/\.[^.]+$/, ""), file: r.name, path: r.path, dur: r.sec || 0, size: r.size || 0, at: Date.now(), state: "new" };
      recJobs().push(job); recSave(); recCloud(job);
    }
  } catch (e) { }
}
N.on("resume", recCatchUp);
setTimeout(recCatchUp, 1500);

/* ---------- аудиофайл из скрепки ---------- */
function recPick() {
  if (!D.pickAudio) { showBot("Выбор аудиофайла есть в приложении Dewiar для Android — обновите его.", "err"); return; }
  RCX.pick = uid("p"); D.pickAudio(RCX.pick);
}
N.on("audio_picked", (e) => {
  if (e.id !== RCX.pick || e.cancel) return;
  RCX.pick = "";
  recBrief({ path: e.path, name: e.name, sec: 0, size: e.size });
});

/* ---------- расшифровка и выжимка ---------- */
function recEars() {
  const ce = cloudEars();
  return S.stt.engine === "server" && S.stt.url ? { url: S.stt.url, key: S.stt.key || "", model: S.stt.model || "" } : ce ? { url: ce.url, key: ce.key, model: "gigaam" } : null;
}
function recBrief(r) {
  const job = { id: uid("r"), name: String(r.name || "Запись").replace(/\.[^.]+$/, ""), file: r.name, path: r.path, dur: r.sec || 0, size: r.size || 0,
    at: Date.now(), state: "run", pct: null };
  if (r.cloud) job.cloud = true;
  recJobs().push(job); recSave(); recOpen(job.id);
  if (!job.cloud) recCloud(job);
  const c = recEars();
  if (!c || !D.transcribeFile) {
    job.state = "err"; job.err = "нужно распознавание на сервере — войдите аккаунтом dewiar.pro (Настройки → Мозг) или укажите свой сервер распознавания (Настройки → Слух)";
    recSave(); recRender(); return;
  }
  plog("info", `🎙 расшифровываю «${job.name}»`);
  D.transcribeFile(job.id, job.path, sttServerUrl(c.url), c.key, c.model);
}
N.on("audio_progress", (e) => { const j = recJob(e.id); if (!j) return;
  if (j.dur) j.pct = Math.min(99, Math.round((e.sec || 0) / j.dur * 100)); else j.pct = null;
  j.heard = e.sec || 0; recRender(); });
N.on("audio_error", (e) => { const j = recJob(e.id); if (!j) { if (e.id === RCX.pick) { RCX.pick = ""; showBot(String(e.error || "файл не прочитался"), "err"); } return; }
  j.state = "err"; j.err = String(e.error || "ошибка"); recSave(); recRender(); });
N.on("audio_text", (e) => { const j = recJob(e.id); if (!j) return;
  j.text = String(e.text || "").trim(); j.dur = j.dur || e.sec || 0; j.pct = null;
  if (!j.text) { j.state = "err"; j.err = "речи в записи не нашлось"; recSave(); recRender(); return; }
  j.state = "done"; recSave(); recBriefRun(j); });

/* выжимка — как core/recbrief.py: короткая — одним запросом, длинная — кусками и итог (data/recbrief.json) */
function briefChunks(text, size) {
  const out = []; let cur = "";
  for (let line of String(text || "").split("\n")) {
    while (line.length > size) { let cut = line.lastIndexOf(" ", size); if (cut <= size / 2) cut = size; if (cur) { out.push(cur); cur = ""; } out.push(line.slice(0, cut)); line = line.slice(cut).trimStart(); }
    if (cur && cur.length + 1 + line.length > size) { out.push(cur); cur = ""; }
    cur = cur ? cur + "\n" + line : line;
  }
  if (cur.trim()) out.push(cur);
  return out.filter(c => c.trim());
}
function briefParse(raw) {
  let t = String(raw || "").trim().replace(/^```(?:json)?\s*|\s*```$/g, "");
  const m = t.match(/\{[\s\S]*\}/), src = m ? m[0] : t.startsWith("{") ? t : "";
  let d = null;
  for (const c of src ? [src, src.replace(/,\s*([}\]])/g, "$1")] : []) { try { d = JSON.parse(c); break; } catch (e) { } }
  if (!d && src) {                                      // оборван по лимиту — закрыть строку и скобки (как repair_json)
    let s = src.replace(/,\s*([}\]])/g, "$1"), st = [], q = false, es = false;
    for (const ch of s) { if (q) { if (es) es = false; else if (ch === "\\") es = true; else if (ch === '"') q = false; } else if (ch === '"') q = true; else if (ch === "{" || ch === "[") st.push(ch === "{" ? "}" : "]"); else if ((ch === "}" || ch === "]") && st.length) st.pop(); }
    if (q) s += '"'; s = s.replace(/,\s*$/, "");
    for (let k = 0; k < 3 && !d; k++) { try { d = JSON.parse(s + st.slice().reverse().join("")); } catch (e) { s = s.replace(/,?\s*"[^"]*"?\s*:?\s*[^,{}\[\]]*$/, ""); } }
  }
  if (!d || typeof d !== "object") return { title: "", summary: t.slice(0, 1500), points: [], decisions: [], tasks: [] };
  const list = (v, n) => (typeof v === "string" ? v.split(/\n+|;\s+/) : (v || [])).map(x => String(x).replace(/^\s*[-•*\d.)]+\s*/, "").trim()).filter(Boolean).slice(0, n);
  const tasks = (d.tasks || []).map(x => typeof x === "string" ? { what: x } : x).filter(x => x && String(x.what || "").trim())
    .map(x => ({ what: String(x.what).trim().slice(0, 300), who: String(x.who || "").trim().slice(0, 80), when: String(x.when || "").trim().slice(0, 80) })).slice(0, 12);
  return { title: String(d.title || "").trim().slice(0, 80), summary: String(d.summary || "").trim().slice(0, 1500),
    points: list(d.points, 7), decisions: list(d.decisions, 5), tasks };
}
async function recBriefRun(j) {
  const s = window.DEWIAR_BRIEF;
  if (!s) { j.bstate = "err"; j.berr = "описание выжимки не загрузилось — обновите приложение"; recSave(); recRender(); return; }
  j.bstate = "run"; j.berr = ""; j.reminded = []; recSave(); recRender();      // новая выжимка — новые задачи, отметки «напомнила» с нуля
  const ask = (system, user, n) => llmStream([{ role: "system", content: system }, { role: "user", content: user }], null, null, null, { think: false, max: n }).then(r => r.text || "");
  try {
    const parts = briefChunks(j.text, s.chunk_chars);
    let body = parts[0] || "";
    if (parts.length > 1) { const notes = []; for (const c of parts) notes.push(String(await ask(s.part, c, s.part_tokens)).trim()); body = notes.filter(Boolean).join("\n"); }
    j.brief = briefParse(await ask(s.final, body, s.final_tokens));
    j.bstate = "done";
    if (document.hidden) D.notify("🎙 Выжимка готова", j.brief.title || j.name);
  } catch (e) { j.bstate = "err"; j.berr = "модель не ответила: " + (e.message || e); }
  recSave(); recRender();
}

/* заметка — как recbrief.note_md: суть, главное, договорились, задачи галочками, где запись, полный текст */
function briefNote(j) {
  const s = window.DEWIAR_BRIEF || { labels: {}, note_title: "Запись: {title}" }, L = s.labels || {}, b = j.brief || {};
  const title = String(s.note_title || "Запись: {title}").replace("{title}", b.title || j.name), out = [];
  if (b.summary) out.push(`## ${L.summary || "Суть"}`, "", b.summary, "");
  if ((b.points || []).length) out.push(`## ${L.points || "Главное"}`, "", ...b.points.map(x => "- " + x), "");
  if ((b.decisions || []).length) out.push(`## ${L.decisions || "Договорились"}`, "", ...b.decisions.map(x => "- " + x), "");
  if ((b.tasks || []).length) out.push(`## ${L.tasks || "Задачи"}`, "", ...b.tasks.map(t => "- [ ] " + briefTaskLine(t)), "");
  if (j.file) out.push(`${L.audio || "Запись"}: «${j.file}» — ${j.cloud ? "в «Облаке Лиры»" : "на телефоне"}.`, "");
  if (j.text) { const NT = 60000; out.push(`## ${L.text || "Полный текст"}`, "", j.text.slice(0, NT) + (j.text.length > NT ? "\n\n…дальше — в файле расшифровки целиком." : ""), ""); }
  return { title, text: out.join("\n").trim() + "\n" };
}
const briefTaskLine = (t) => t.what + ([t.who, t.when].filter(Boolean).length ? " — " + [t.who, t.when].filter(Boolean).join(", ") : "");
/* срок задачи словами -> Date (when_fix из описания, потом тот же разбор, что у напоминаний) */
function briefWhen(t) {
  let w = String((t && t.when) || "").trim().toLowerCase(); if (!w) return null;
  for (const [p, r] of ((window.DEWIAR_BRIEF || {}).when_fix || [])) w = w.replace(new RegExp(p, "i"), r).trim();
  const x = typeof parseWhen === "function" ? parseWhen(`напомни ${w} ${t.what || "задача"}`) : null;
  return x && x.at && !x.repeat && (!x.kind || x.kind === "reminder") ? new Date(x.at) : null;
}

/* ---------- в «Облако Лиры»: запись телефона — шифром, кусками из файла (как drvPut, но без чтения целиком в память) ---------- */
async function recCloud(j) {
  const k = e2eKey(); if (!k || !syncCred() || !D.fileInfo || !D.fileChunk || !j.path) return;
  try {
    const info = JSON.parse(D.fileInfo(j.path) || "{}"); if (!info.size) return;
    if (info.size > 120 * 1048576) { plog("warn", `☁️ «${j.file}» больше 120 МБ — в облако не уходит`); return; }
    const meta = DC().b64e(DC().seal(k, DC().utf8(JSON.stringify({ name: j.file, sha: info.sha, mtime: Math.round(Date.now() / 1000) }))));
    const id = drvHex(DC().randomBytes(12)), of = Math.max(1, Math.ceil(info.size / DRV_PART));
    for (let n = 0; n < of; n++) {
      const raw = DC().b64d(String(D.fileChunk(j.path, n * DRV_PART, DRV_PART) || "").replace(/\+/g, "-").replace(/\//g, "_"));
      await drvReq("POST", `/drive/put&id=${id}&n=${n}&of=${of}`, { body: DC().b64e(DC().seal(k, raw)).replace(/-/g, "+").replace(/_/g, "/"), timeout: 120000,
        headers: Object.assign({ "Content-Type": "text/plain", "X-Drive-B64": "1" }, n === 0 ? { "X-Drive-Meta": meta, "X-Drive-Size": String(info.size) } : {}) });
    }
    const x = recJob(j.id); if (x) { x.cloud = true; recSave(); }
    plog("info", `☁️ «${j.file}» — в «Облаке Лиры»`); DRV.at = 0;
  } catch (e) { plog("warn", "☁️ запись в облако не ушла: " + (e.message || e)); }
}

/* ---------- лист «Запись»: карточка выжимки ---------- */
function recSheet() {
  let sh = $("#sh-rec");
  if (!sh) {
    sh = document.createElement("section"); sh.className = "sheet tall"; sh.id = "sh-rec"; sh.setAttribute("aria-labelledby", "rc-h");
    sh.innerHTML = `<div class="grab"></div><h2 id="rc-h">Запись</h2><div id="rec-body"></div>`;
    document.body.appendChild(sh);
    if (window.DewiarBrief) DewiarBrief.bind(sh, {
      note: () => { const j = recJob(RCX.open); if (!j) return; const nt = briefNote(j), n = notes();
        if (j.note) { const i = n.findIndex(x => x.id === j.note); if (i >= 0) n.splice(i, 1); }
        const id = uid("n"); n.push({ id, title: nt.title, text: nt.text, time: Date.now(), folder: "Записи" }); saveNotes(n);
        j.note = id; RCX.msg = `Заметка «${nt.title}» — в «Мой день» → «Заметки», папка «Записи».`; recSave(); recRender(); },
      open_note: () => { const j = recJob(RCX.open); if (j && j.note) { closeSheets(); openNoteSoon(j.note); } },
      remind: () => { const j = recJob(RCX.open); if (!j || !j.brief) return; const done = new Set(j.reminded || []); let n = 0, skip = 0;
        (j.brief.tasks || []).forEach((t, i) => { if (done.has(String(i))) return; const at = briefWhen(t); if (!at) { skip++; return; }
          addAlarm(briefTaskLine(Object.assign({}, t, { when: "" })), at, "reminder", "", ""); done.add(String(i)); n++; });
        j.reminded = [...done]; recSave();
        RCX.msg = n ? `Поставила напоминаний: ${n}.${skip ? ` Без понятного срока: ${skip} — они в заметке.` : ""}` : "Сроки не разобрала — задачи остались галочками в заметке.";
        recRender(); },
      text: () => { RCX.full = !RCX.full; recRender(); },
      retry: () => { const j = recJob(RCX.open); if (j) { recJobs().splice(recJobs().indexOf(j), 1); recSave(); recBrief({ path: j.path, name: j.file, sec: j.dur, size: j.size, cloud: j.cloud }); } },
      brief: () => { const j = recJob(RCX.open); if (j && j.text) recBriefRun(j); },
    });
    sh.addEventListener("click", (e) => { const o = e.target.closest("[data-rec]"); if (o) { RCX.open = o.dataset.rec; RCX.msg = ""; RCX.full = false; recRender(); sh.scrollTop = 0; } });
  }
  return sh;
}
function recOpen(id) { recSheet(); RCX.open = id; RCX.msg = ""; RCX.full = false; recRender(); openSheet("#sh-rec"); }
function recRender() {
  const sh = $("#sh-rec"); if (!sh || !window.DewiarBrief) return;
  const j = recJob(RCX.open); if (!j) return;
  const x = Object.assign({}, j, { name: j.name, src: j.path, files: [] });
  if (x.state === "run" && x.pct == null && j.heard) x.pct = null;
  const others = recJobs().filter(o => o.id !== j.id).slice(-5).reverse();
  $("#rec-body").innerHTML = DewiarBrief.html(x, RCX.msg)
    + (RCX.full && j.text ? `<pre class="rec-full">${esc(j.text)}</pre>` : "")
    + (others.length ? `<div class="rec-more"><h5>Другие записи</h5>${others.map(o => `<button type="button" class="rec-o" data-rec="${esc(o.id)}"><b>${esc((o.brief && o.brief.title) || o.name)}</b><small>${esc(o.dur ? recFmt(o.dur) : "")}</small></button>`).join("")}</div>` : "");
}

/* скрепка: «Записать звук» и «Аудиофайл» (index.html #att-menu) */
$("#att-menu").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-a]"); if (!b || (b.dataset.a !== "rec" && b.dataset.a !== "audio")) return;
  e.stopPropagation(); e.stopImmediatePropagation(); attMenu(false);
  if (b.dataset.a === "rec") recStart(); else recPick();
}, true);
