/* Студия → «Работа» → «Консультант по ссылке» (до 1.1.94 — «Чат для сайта»; 0.69; запрос бизнеса 29.10: «виджет на сайт и ссылка — отвечает Лира, переписка
   с лидами — в CRM»). Слева — кто отвечает (персонаж), что видит посетитель (название, первое сообщение, «оставить
   контакт»), что знает (о чём, знания, документы из папок персонажа, пределы). Справа — окно чата, каким его увидят (меняется
   на лету), «Опубликовать» / «Обновить на сайте»; после — ссылка с QR-кодом, счётчики, заявки, код для сайта (свёрнут).
   1.1.94 (владелец 15.12, человек спрашивал «можно ли выслать ссылку на настроенную Лиру-продажника»): ссылка — первой,
   сайт — вторым; раздел виден и без «Клиентов» (заявки — списком здесь, из карточек клиентов; «Клиенты» — предложением).
   Ядро — sitechat.py: sitechat_get {fresh}, sitechat_save {patch}, sitechat_publish {patch}, sitechat_forget, sitechat_poll;
   событие «sitechat». */
const SC = { d: null, t: 0, theme: "auto", site: "" };   // site — свой консультант этого сайта (14.11); "" — общий
/* Оформление окна чата на сайте (владелец 11.11: «цвета грустные, дизайн серый — наш светлый, тёмный, ещё несколько»):
   те же data-theme, что у server/dwrapp/sitechat.php */
const SC_TH = ["soft", "night", "auto", "brand", "classic", "neo", "neo-dark"];   // имена и пояснения — data/i18n: sc.th.<тема>, sc.th.<тема>.d
function scThemes() {
  $("#sc-ths").innerHTML = SC_TH.map((id) => { const n = t(`sc.th.${id}`), d = t(`sc.th.${id}.d`); return `<button type="button" role="radio" class="sc-th${id === SC.theme ? " on" : ""}" aria-checked="${id === SC.theme}" data-th="${id}">`
    + `<i class="sc-sw" data-theme="${id}" aria-hidden="true"><em></em><u></u><s></s></i><span><b>${n}</b><small>${d}</small></span></button>`; }).join("");
  $$("#sc-ths .sc-th").forEach(b => b.onclick = () => { SC.theme = b.dataset.th; scThemes(); scDraft(); });
}
const scE = (t) => escH(t);

async function loadSitechat() {
  try { SC.d = await core.call("sitechat_get", { fresh: true, site: SC.site }); } catch (e) { toast(e.message, 4000); return; }
  SC.site = SC.d.site || ""; scSites(); scFill(); scLive();
}

/* «Для сайта» (14.11, владелец: «для каждого сайта — свой консультант»): общий — на всех сайтах без своего и по коду на
   любом сайте; у сайта на dewiar.pro может быть свой. Нет опубликованных сайтов — строки нет. */
function scSites() {
  const l = SC.d.sites || [], box = $("#sc-sites");
  box.hidden = !l.length; if (!l.length) return;
  const OWN = '<i class="sc-own" title="' + scE(t("sc.own")) + '"></i>';
  $("#sc-chips").innerHTML = [{ name: "", own: false }].concat(l).map(x => '<button type="button" role="tab" aria-selected="' + (x.name === SC.site) + '" class="sc-chip' + (x.name === SC.site ? " on" : "")
    + '" data-site="' + scE(x.name) + '">' + (x.name ? scE(x.name) + "<span>.dewiar.pro</span>" + (x.own ? OWN : "") : scE(t("sc.all"))) + "</button>").join("");
  const cur = l.find(x => x.name === SC.site), host = SC.site + ".dewiar.pro";
  $("#sc-site-hint").textContent = !SC.site ? t("sc.hint.all") : cur && cur.own ? t("sc.hint.own", { site: host }) : t("sc.hint.none", { site: host });
  $$("#sc-chips .sc-chip").forEach(b => b.onclick = () => { if (b.dataset.site === SC.site) return; SC.site = b.dataset.site; loadSitechat(); });
}

function scPersonas() { return (typeof personas !== "undefined" ? personas : []).filter(p => !p.kids); }

function scFill() {
  const d = SC.d;
  const ps = scPersonas(), cur = d.persona || (S && S.persona) || (ps[0] || {}).id;
  $("#sc-ps").innerHTML = ps.map(x => `<button type="button" role="radio" class="co-m${x.id === cur ? " on" : ""}" aria-checked="${x.id === cur}" data-id="${scE(x.id)}" style="--c:${scE(x.color || "#8B7CFF")}">`
    + (x.avatar_url ? `<i class="pic" aria-hidden="true" style="background-image:url('${String(x.avatar_url).replace(/\u0027/g, "%27")}')"></i>` : `<i aria-hidden="true">${scE((x.name || "?")[0])}</i>`)
    + `<span><b>${scE(x.name)}</b><small>${scE((x.character || "").slice(0, 60))}</small></span></button>`).join("");
  SC.persona = cur;
  $$("#sc-ps .co-m").forEach(b => b.onclick = () => { SC.persona = b.dataset.id; $$("#sc-ps .co-m").forEach(x => { x.classList.toggle("on", x === b); x.setAttribute("aria-checked", x === b); }); scFold(); scDraft(); });
  const set = (id, v) => { if (document.activeElement !== $(id)) $(id).value = v == null ? "" : v; };
  set("#sc-title", d.title); set("#sc-greet", d.greeting); set("#sc-brief", d.brief); set("#sc-kb", d.kb); set("#sc-pi", d.per_ip); set("#sc-pd", d.per_day);
  $("#sc-ask").checked = !!d.ask_contact; $("#sc-fold").checked = !!d.folders;
  SC.theme = SC_TH.includes(d.theme) ? d.theme : "auto"; scThemes();
  scFold(); scCount(); scPrev();
}

/* «Добавить документы из папок персонажа» — только если у выбранного персонажа есть папки со знаниями */
function scFold() {
  const p = scPersonas().find(x => x.id === SC.persona) || {}, fold = (p.knowledge || []).filter(b => b.kind === "folder" && b.path);
  $("#sc-fold").disabled = !fold.length;
  $("#sc-foldtip").textContent = fold.length ? `${fold.map(b => b.label || b.path.split(/[\\/]/).pop()).join(", ")} — текст файлов уйдёт на сервер Dewiar вместе со знаниями` : "у этого персонажа нет папок со знаниями";
  scFit();
}

/* Отзыв 17.11 «книги»: сказать честно, что из папок вошло в чат сайта, чтобы не ждать ответов по всему (с 19.11 — до 3 млн знаков) */
function scFit() {
  const fit = SC.d && SC.d.fit, part = !!(fit && $("#sc-fold").checked && (fit.cut.length || fit.out));
  $("#sc-foldfit").hidden = !part;
  if (!part) return;
  const cut = fit.cut.length ? `, от «${fit.cut[0]}» — только начало` : "";
  // 19.11: документы уходят целиком (до 3 млн знаков — около 12 книг), сервер ищет по ним; старый сервер — по-старому, 60 000
  $("#sc-foldfit").textContent = fit.old
    ? `Вошло ${fit.full} из ${fit.files} файлов${cut}: сервер Dewiar пока принимает только начало знаний (60 000 знаков). Как только он обновится — книги уйдут целиком.`
    : `Вошло ${fit.full} из ${fit.files} файлов${cut}: чат на сайте ищет по документам до 3 млн знаков — это около 12 книг. Остальное оставьте персонажу в программе: ему доступна вся папка.`;
}

function scPatch() {
  return { persona: SC.persona, title: $("#sc-title").value.trim(), greeting: $("#sc-greet").value.trim(), brief: $("#sc-brief").value.trim(),
    kb: $("#sc-kb").value, ask_contact: $("#sc-ask").checked, folders: $("#sc-fold").checked && !$("#sc-fold").disabled,
    per_ip: +$("#sc-pi").value || 40, per_day: +$("#sc-pd").value || 500, theme: SC.theme };
}

function scCount() { const n = $("#sc-kb").value.length; $("#sc-kbn").textContent = n ? `· ${n.toLocaleString("ru-RU")} из 60 000 знаков` : ""; $("#sc-kbn").classList.toggle("over", n > 60000); }

/* тот же цвет, что увидят на сайте (sitechat.py readable): светлый цвет персонажа темнеем, пока белый на нём читается */
function scInk(hex) {
  let c = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
  const lum = (c) => c.map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }).reduce((s, v, i) => s + v * [0.2126, 0.7152, 0.0722][i], 0);
  for (let i = 0; i < 40 && 1.05 / (lum(c) + 0.05) < 4.5; i++) c = c.map(v => Math.floor(v * 0.92));
  return "#" + c.map(v => v.toString(16).padStart(2, "0")).join("");
}

function scPrev() {
  const p = scPersonas().find(x => x.id === SC.persona) || {}, a = scPatch();
  const col = /^#[0-9a-fA-F]{6}$/.test(p.color || "") ? scInk(p.color) : "#6a5cf0";
  $("#sc-prev").style.setProperty("--sc", col); $("#sc-ths").style.setProperty("--sc", col);
  const th = SC.theme === "auto" ? (matchMedia("(prefers-color-scheme: dark)").matches ? "night" : "soft") : SC.theme;
  $("#sc-prev").dataset.theme = th;
  $("#sc-prev").innerHTML = `<div class="scp-win" data-theme="${th}"><header><i class="scp-ava" ${p.avatar_url ? `style="background-image:url('${String(p.avatar_url).replace(/\u0027/g, "%27")}')"` : ""}>${p.avatar_url ? "" : scE((p.name || "?")[0])}</i>`
    + `<div><b>${scE(p.name || "Консультант")}</b><small>${scE(a.title ? a.title + " · ИИ-помощник" : "ИИ-помощник · отвечает сразу")}</small></div></header>`
    + `<div class="scp-msgs"><p class="scp-a">${scE(a.greeting || "Здравствуйте! Чем помочь?")}</p><p class="scp-u">Сколько стоит доставка?</p>`
    + `<p class="scp-a scp-dim">Отвечу по вашим знаниям${a.ask_contact ? " — а если там нет ответа, предложу оставить контакт" : ""}.</p></div>`
    + `<div class="scp-in"><span>Ваш вопрос…</span><i>↑</i></div>${a.ask_contact ? `<small class="scp-lead">Оставить контакт</small>` : ""}</div>`
    + `<span class="scp-btn${th === "classic" ? " sq" : ""}" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/></svg></span>`;
}

function scDraft() {
  scCount(); scPrev();
  clearTimeout(SC.t);
  const site = SC.site;
  SC.t = setTimeout(() => core.call("sitechat_save", { patch: scPatch(), site }).catch(() => {}), 600);
}

function scLive() {
  const d = SC.d, r = d.remote;
  $("#sc-live").hidden = !r;
  $("#sc-pub").textContent = r ? "Обновить на сайте" : "Опубликовать"; delete $("#sc-pub").dataset.busy;   // новая надпись — не возвращать «was»
  $("#sc-err").hidden = !d.error; $("#sc-err").textContent = d.error ? "Сейчас: " + d.error : "";
  if (!d.signed) { $("#sc-err").hidden = false; $("#sc-err").textContent = "Нужен вход аккаунтом dewiar.pro или ключ Dewiar — студия → «Мозг». С него и платится за ответы."; }
  if (!r) return;
  if ($("#sc-link").value !== r.link) $("#sc-qr").innerHTML = typeof qrSvg === "function" ? qrSvg(r.link) : "";
  $("#sc-link").value = r.link; $("#sc-open").href = r.link; $("#sc-code").value = r.embed;
  const leads = d.recent || [], clOn = !!((S && S.features) || {}).clients;
  $("#sc-stats").innerHTML = `<span><b>${r.today || 0}</b>вопросов сегодня</span><span><b>${r.total || 0}</b>всего</span><span><b>${d.leads_total != null ? d.leads_total : leads.length}</b>заявок</span>`;
  const when = (ts) => new Date((ts || 0) * 1000).toLocaleString("ru-RU", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
  $("#sc-leads").innerHTML = leads.length ? leads.map(x => `<li><span><b>${scE(x.name || x.contact)}</b><small>${scE(x.contact && x.contact !== x.name ? x.contact + " · " : "")}${when(x.ts)}${x.via === "tg" ? " · Telegram" : ""}</small></span>`
    + (clOn ? `<button class="btn small" data-cl="${scE(x.cid)}">Открыть</button>` : x.contact ? `<button class="btn small" data-cpv="${scE(x.contact)}">Копировать контакт</button>` : "") + `</li>`).join("")
    : `<li class="sc-none">Заявок пока нет. Оставят контакт — заявка появится здесь, а вам придёт уведомление.</li>`;
  $$("#sc-leads [data-cl]").forEach(b => b.onclick = () => { if (window.CR) CR.cur = b.dataset.cl; const n = $('nav button[data-p="clients"]'); if (n) n.click(); });
  $$("#sc-leads [data-cpv]").forEach(b => b.onclick = () => scCopy(b.dataset.cpv));
  $("#sc-cl").hidden = clOn || !leads.length;
  scTg(r);
}

/* «И в Telegram» (18.11, «Компания», часть А): тот же консультант в своём боте компании; токен уходит на сервер, сюда — только имя */
function scTg(r) {
  const bot = (r && r.tg) || "";
  $("#sc-tg-on").hidden = !bot; $("#sc-tg-set").hidden = !!bot;
  if (bot) { $("#sc-tg-bot").textContent = bot; $("#sc-tg-open").href = "https://t.me/" + bot.replace(/^@/, ""); }
}
async function scTgSet(token) {
  const go = $("#sc-tg-go"), off = $("#sc-tg-off");
  go.disabled = off.disabled = true;
  try {
    SC.d = await core.call("sitechat_tg", { token, site: SC.site });
    $("#sc-tg-tok").value = "";
    const bot = (SC.d.remote || {}).tg || "";
    if (token) toast(`Бот ${bot} отвечает клиентам`, 3500);
    else toast("Бот отключён", 3500);
    scLive();
  } catch (e) { toast(e.message, 5000); }
  finally { go.disabled = off.disabled = false; }
}

async function scCopy(v, i) {
  try { await navigator.clipboard.writeText(v); toast("Скопировано"); } catch (e) { if (i) { i.select(); toast("Выделила — нажмите Ctrl+C"); } else toast(v, 6000); }
}

/* «Сохранить QR-код» — картинкой PNG 1200×1200 (на визитку и в печать): тот же рисунок, что на экране, с белыми полями */
async function scQrSave() {
  const svg = $("#sc-qr svg"); if (!svg) { toast("QR-код не нарисовался — обновите студию (Ctrl+R) и попробуйте ещё раз", 5000); return; }
  try {
    const img = new Image(), N = 1200, cp = svg.cloneNode(true);
    cp.setAttribute("width", N); cp.setAttribute("height", N);          // WebKit (Mac, Linux) без размеров рисует SVG крошечным
    img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(cp.outerHTML);
    await img.decode();
    const c = document.createElement("canvas"); c.width = c.height = N;
    const g = c.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, N, N); g.drawImage(img, 0, 0, N, N);
    const b64 = c.toDataURL("image/png").split(",")[1], name = "QR — " + (($("#sc-title").value || "").trim() || "консультант").replace(/[\\/:*?"<>|]/g, "") + ".png";
    const a = window.api && window.api();
    if (a && a.save_file_b64) { const w = await a.save_file_b64(b64, name); if (w) toast("Сохранено: " + w); return; }
    const l = document.createElement("a"); l.href = "data:image/png;base64," + b64; l.download = name; l.click();
  } catch (e) { toast("QR-код не сохранился: " + e.message, 5000); }
}

(function scInit() {
  if (!$("#p-sitechat")) return;
  for (const id of ["#sc-title", "#sc-greet", "#sc-brief", "#sc-kb", "#sc-pi", "#sc-pd"]) $(id).addEventListener("input", scDraft);
  for (const id of ["#sc-ask", "#sc-fold"]) $(id).addEventListener("change", scDraft);
  $("#sc-pub").onclick = async () => {
    const b = $("#sc-pub"); b.disabled = true; const was = b.textContent; b.textContent = "Отправляю…"; b.dataset.busy = "1";
    try { SC.d = await core.call("sitechat_publish", { patch: scPatch(), site: SC.site }); scSites(); scFold(); toast(was === "Опубликовать" || was === (window.dwTx ? dwTx("Опубликовать") : "") ? "Консультант готов — отправьте ссылку или QR-код" : "Обновлено на сайте", 3500); scLive(); }
    catch (e) { toast(e.message, 5000); }
    b.disabled = false; if (b.dataset.busy === "1") { b.textContent = was; delete b.dataset.busy; }   // текст мог перевестись (0.95)
  };
  $$("#p-sitechat [data-cp]").forEach(b => b.onclick = () => { const i = $("#" + b.dataset.cp); scCopy(i.value, i); });
  $("#sc-qr").onclick = $("#sc-qr-save").onclick = scQrSave;
  $("#sc-cl-on").onclick = async () => {
    // «home» — раздел в меню и значок на «Главной» («on» — работает, но раздела в меню нет)
    try { await ftSet(FT.find(x => x.k === "clients"), "home"); if (typeof featuresApply === "function") featuresApply(); scLive(); }
    catch (e) { toast(e.message, 4000); }
  };
  $("#sc-off").onclick = async () => {
    const own = !!SC.site;
    const q = own ? t("sc.off.own", { site: SC.site + ".dewiar.pro" }) : "Отключить консультанта? Ссылка и QR-код перестанут работать, кнопка исчезнет с сайта. Заявки останутся.";
    if (!await ask(q, { ok: own ? t("sc.off.own.ok") : "Отключить" })) return;
    try { SC.d = await core.call("sitechat_forget", { site: SC.site }); toast(own ? t("sc.off.own.done") : "Консультант отключён"); scSites(); scLive(); } catch (e) { toast(e.message, 4000); }
  };
  $("#sc-site-go").onclick = async () => {
    const url = $("#sc-site-url").value.trim(), r = $("#sc-site-res"), b = $("#sc-site-go");
    if (!url) { $("#sc-site-url").focus(); return; }
    b.disabled = true; r.className = "sc-hint"; r.textContent = "Читаю сайт…";
    try {
      const d = await core.call("sitechat_from_site", { url });
      const kb = $("#sc-kb"), add = `— С сайта ${d.host} —\n${d.text}`;
      kb.value = (kb.value.trim() ? kb.value.trim() + "\n\n" : "") + add;
      scDraft();
      r.className = "sc-hint ok";
      r.textContent = `Добавлено ${d.pages.length} стр. (${d.pages.map(x => x.title).slice(0, 4).join("; ")}). Проверьте текст выше: лишнее уберите, цены уточните — консультант отвечает только по нему.`;
      kb.scrollTop = kb.scrollHeight;
    } catch (e) { r.className = "sc-hint bad"; r.textContent = e.message; }
    finally { b.disabled = false; }
  };
  $("#sc-site-url").onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); $("#sc-site-go").click(); } };
  $("#sc-tg-go").onclick = () => { const v = $("#sc-tg-tok").value.trim(); if (!v) { $("#sc-tg-tok").focus(); return; } scTgSet(v); };
  $("#sc-tg-tok").onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); $("#sc-tg-go").click(); } };
  $("#sc-tg-off").onclick = async () => { if (await ask("Отключить бота? Клиенты в Telegram перестанут получать ответы. Сам бот в @BotFather останется.", { ok: "Отключить" })) scTgSet(""); };
  core.on("sitechat", (e) => { if (e && "persona" in e && (e.site || "") === SC.site) { SC.d = e; if ($("#p-sitechat").classList.contains("cur")) scLive(); } });
  window.loadSitechat = loadSitechat;
})();
