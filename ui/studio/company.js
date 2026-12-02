/* «Компания» в студии (пилот «А и Б вместе», владелец 18.11; сервер — server/dwrapp/cloud/company.php, ядро — cloud_company).
   Раздела в меню нет:
   - «Мозг» → «ИИ-баланс»: в компании — «за ИИ платит компания «…»» (сотруднику — баланс компании, свой лимит и потрачено; «Пополнить»
     прячется — пополняет руководитель); не в компании — «Код от компании» (войти по коду руководителя);
   - «Поручения» (вверху, только у руководителя): баланс компании (18.11: без «котла» и «доли» — партнёр не понял), места — кто сколько потратил за месяц и
     когда был на связи (разговоров не видно), лимит на человека, «Пригласить сотрудника» (код на 14 дней), «Убрать». */
(() => {                                                  // свои имена — внутри: в студии много общих (CO, coEsc…)
const COMP = { c: null, busy: false };
const coNum = (v, d = 2) => { const n = +v || 0; return (Math.abs(n) < 0.01 && n ? n.toFixed(4) : n.toFixed(d)).replace(/\.?0+$/, "").replace(".", ","); };
const coEsc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const coAgo = (t) => { if (!t) return "ещё не был"; const s = Date.now() / 1000 - t; if (s < 600) return "на связи"; if (s < 3600) return `${Math.round(s / 60)} мин назад`;
  if (s < 86400) return `${Math.round(s / 3600)} ч назад`; return new Date(t * 1000).toLocaleDateString("ru-RU", { day: "numeric", month: "long" }); };

/* подарок мест на этот месяц (только если у компании есть плата за места) — одной фразой; на пилоте его нет */
function coBonus(co) {
  return +co.seat_amt > 0 && +co.month_left > 0 ? ` Из них ${coNum(co.month_left)} — подарок за места на этот месяц, сгорит 1-го числа.` : "";
}

function coFill(c) {
  const co = c && c.connected ? c.company : null;
  COMP.c = co || null;
  COMP.cl = c || null;                                     // «Компания» без компании — экран запуска (coLaunch)
  const nb = $('nav button[data-p="team"]'); if (nb && co && co.role === "owner") nb.hidden = false;   // руководителю — всегда в меню
  const box = $("#cc-co"), join = $("#cc-join");
  if (!box || !join) return;
  join.hidden = !!co || !c || !c.connected || !!c.site || !!c.account;          // по аккаунту сайта в компанию не входят
  if ($("#cc-new-mvl")) $("#cc-new-mvl").hidden = !(c && +c.balance > 0);                // переносить нечего — галочки нет
  box.hidden = !co;
  if (co) {
    const lim = +co.lim || 0;
    if (!co.own_wallet) $("#cc-sub").textContent = `Компания «${co.name}»` + (c.active ? " · отвечает облако" : "");
    $("#cc-co-t").textContent = co.own_wallet      // вошли аккаунтом dewiar.pro (30.11): за себя — со своего счёта, сотрудники — из котла
      ? `Вы — руководитель компании «${co.name}». На её счёте — ${coNum(co.left)} тал.: с него идут ответы сотрудников, а за себя вы платите со своего счёта dewiar.pro.`
      : co.role === "owner"
      ? `Вы — руководитель. На балансе компании — ${coNum(co.left)} тал.${+c.turns ? ` (≈ ${(+c.turns).toLocaleString("ru-RU")} ответов Лиры)` : ""}. С него идут ответы Лиры у всех ${co.seats_n} человек, пополняете вы.` + coBonus(co)
      : `За ответы Лиры платит компания «${co.name}». ` + (lim ? `Ваш лимит — ${coNum(lim)} тал. в месяц, потрачено ${coNum(co.spent_month)}.` : `Потрачено в этом месяце: ${coNum(co.spent_month)} тал.`)
        + " Ваш собственный баланс сохранится.";
    const go = $("#cc-co-go");
    go.textContent = co.role === "owner" ? "Места и приглашения" : "Выйти из компании";
    go.onclick = co.role === "owner" ? () => { const b = $('nav button[data-p="team"]'); if (b) { b.hidden = false; b.click(); } } : coLeave;
    if (co.role !== "owner") { $("#cc-top").style.display = "none"; const p = $("#cc-pay"); if (p) p.style.display = "none"; }
    else $("#cc-top").style.display = "";
  }
  // впервые увидели свою компанию (директор — после кабинета, сотрудник — после кода): набор «Для работы», раз и молча
  if (co && S && (S.ui || {}).co_seen !== co.id && typeof shApplyWork === "function" && $("nav button[data-p]")) {
    S.ui = Object.assign({}, S.ui, { co_seen: co.id });
    save({ ui: { co_seen: co.id } }, true).catch(() => {});
    shApplyWork();
  }
  coTeam();
}

async function coLeave() {
  if (!await ask(`Выйти из компании «${COMP.c.name}»? Ответы Лиры снова будет оплачивать ваш собственный баланс.`)) return;
  try { await core.call("cloud_company", { op: "leave" }); toast("Вы вышли из компании"); core.call("cloud_status", { refresh: true }).then(cloudFill).catch(() => {}); }
  catch (e) { toast(e.message); }
}

$("#cc-join-go") && ($("#cc-join-go").onclick = async () => {
  const r = $("#cc-join-res"), code = $("#cc-join-code").value.trim();
  if (!/^[A-Za-z0-9]{4}-?[A-Za-z0-9]{4}$/.test(code)) { r.className = "res bad"; r.textContent = "Код — 8 знаков, как его дал руководитель: XXXX-XXXX"; return; }
  $("#cc-join-go").disabled = true;
  try {
    const x = await core.call("cloud_company", { op: "join", code });
    r.className = "res ok"; r.textContent = x.message || "Вы в компании";
    $("#cc-join-code").value = "";
    setTimeout(() => core.call("cloud_status", { refresh: true }).then(cloudFill).catch(() => {}), 400);
  } catch (e) { r.className = "res bad"; r.textContent = e.message; }
  finally { $("#cc-join-go").disabled = false; }
});
/* «Создать компанию» (18.11, владелец: «минимум ручных настроек»): руководитель заводит её сам; по желанию его баланс — в котёл.
   30.11 (владелец: «в видео — Мозг → создать компанию, а такого нет… причём тут Мозг?»): создаётся на экране «Компания»
   (coLaunch), в «Мозге» — только вход по коду для сотрудника */
async function coCreate(name, move, r, btn) {
  if (name.length < 2) { r.className = "res bad"; r.textContent = "Напишите название компании"; return false; }
  if (!await ask(`Создать компанию «${name}»? Вы станете её руководителем: ответы Лиры у вас и у сотрудников будут списываться с баланса компании`
    + (move ? ", а ваш нынешний баланс перейдёт на него." : ". Ваш баланс останется вашим, баланс компании пополняется оплатой."), { ok: "Создать" })) return false;
  btn.disabled = true;
  try {
    const x = await core.call("cloud_company", { op: "create", name, move: !!move });
    r.className = "res ok"; r.textContent = x.message || "Компания создана";
    setTimeout(() => core.call("cloud_status", { refresh: true }).then(cloudFill).catch(() => {}), 400);
    return true;
  } catch (e) { r.className = "res bad"; r.textContent = e.message; return false; }
  finally { btn.disabled = false; }
}
$("#cc-new-open") && ($("#cc-new-open").onclick = () => { const b = $('nav button[data-p="team"]'); if (b) { b.hidden = false; b.click(); } });
$("#cc-join-code") && ($("#cc-join-code").onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); $("#cc-join-go").click(); } });

/* ---------- «Поручения» → «Компания» (руководитель) ---------- */
function coTeam(force) {
  const box = $("#tm-co"); if (!box) return;
  const co = COMP.c;
  if (!co && COMP.cl) { coLaunch(box, force); return; }
  if (!co || co.role !== "owner") { box.hidden = true; box.innerHTML = ""; COMP.sig = ""; document.body.classList.remove("co-empty"); return; }
  document.body.classList.remove("co-empty");
  box.hidden = false;
  // перерисовка — только когда данные изменились и человек ничего не вводит (баланс обновляется часто: иначе стирались бы
  // набранное имя в «Пригласить» и лимит в поле)
  const team = (typeof TM !== "undefined" && TM) || {}, mem = (team.members || []);
  const sig = JSON.stringify([co, mem.map(m => [m.id, m.name]), team.leads_to || "", COMP.sc && COMP.sc.remote ? [COMP.sc.remote.tg, COMP.sc.kb_chars] : 0]);
  if (!force) {
    if (sig === COMP.sig && box.innerHTML) return;
    if (box.contains(document.activeElement) && /^(INPUT|TEXTAREA)$/.test(document.activeElement.tagName)) return;
    if ($("#co-new") && !$("#co-new").hidden) return;
  }
  COMP.sig = sig;
  const seats = co.seats || [], inv = co.invites || [];
  const max = Math.max(0.0001, ...seats.map(s => +s.spent_month || 0), ...seats.map(s => +s.lim || +co.lim_default || 0));
  const left = +co.left || 0, full = Math.max(left, left + seats.reduce((a, s) => a + (+s.spent_month || 0), 0));
  // 02.12 (владелец: «нажатие на „Как это работает“ ничего не меняет… поручения найти не могу»): вкладки управляют и этой
  // карточкой — запуск и пульс на «Доске» (сразу над поручениями), баланс и места — на «Сотрудниках» (team.js: p-team[data-tab])
  box.innerHTML = `<div class="co-ov">${coSteps(co, team) + coPulse(co, team)}</div><div class="co-staff"><div class="co-head">
      <div class="co-t"><b>Компания «${coEsc(co.name)}»</b><span>Один баланс на всю компанию: каждый просто пользуется Лирой, ответы списываются отсюда сами. Ниже — сколько потратил каждый; разговоров сотрудников здесь не видно.</span></div>
      <div class="co-left"><b>${coNum(left)}</b><span>тал. на балансе</span><i class="co-bar"><i style="width:${Math.max(left > 0 ? 2 : 0, Math.min(100, left / full * 100))}%"></i></i>
        ${coBonus(co) ? `<small>${coEsc(coBonus(co).trim())}</small>` : ""}
        <span class="co-lbtn"><button class="btn small" id="co-fund" type="button">Пополнить из моего баланса</button>${+co.bought > 0 ? `<button class="btn small ghost" id="co-back" type="button" title="Пополненное — обратно на ваш баланс">Вернуть на мой счёт</button>` : ""}</span>
        ${co.own_wallet ? `<p class="co-own">За себя вы платите <b>со своего счёта dewiar.pro</b>${COMP.cl && COMP.cl.balance != null ? ` (сейчас ${coEsc(COMP.cl.balance_text || coNum(COMP.cl.balance) + " тал.")})` : ""}, а со счёта компании — только сотрудники. Ваша Лира работает как обычно.</p>` : ""}</div>
    </div>
    <ul class="co-seats">${seats.map(s => { const lim = +s.lim || +co.lim_default || 0, sp = +s.spent_month || 0;
      return `<li data-k="${s.key}"><span class="co-who"><b>${coEsc(s.name)}</b><small>${s.role === "owner" && !/^руководител/i.test(s.name) ? "руководитель · " : ""}${coEsc(coAgo(s.seen))}</small></span>
        <span class="co-sp"><i class="co-bar${lim && sp >= lim ? " over" : ""}"><i style="width:${Math.min(100, sp / (lim || max) * 100)}%"></i></i><small>потратил ${coNum(sp)}${lim ? ` из ${coNum(lim)}` : ""} тал. за месяц</small></span>
        <span class="co-act">${s.role === "owner" ? "" : `<button class="btn small" data-lim="${s.key}" title="Лимит этого человека в месяц">${+s.lim ? "Лимит " + coNum(s.lim) : "Лимит"}</button><button class="btn small ghost" data-rm="${s.key}">Убрать</button>`}</span></li>`; }).join("")}</ul>
    ${inv.length ? `<p class="co-inv">Ждут входа: ${inv.map(i => `<span class="co-code" title="действует до ${new Date(i.until * 1000).toLocaleDateString("ru-RU")}"><code>${coEsc(i.code)}</code>${i.name ? " · " + coEsc(i.name) : ""}<button class="co-x" data-un="${coEsc(i.code)}" aria-label="Отменить код ${coEsc(i.code)}">×</button></span>`).join("")}</p>` : ""}
    <div class="co-acts"><button class="btn primary" id="co-inv">Пригласить сотрудника</button>
      <label class="co-dl">Лимит на человека в месяц <input type="text" id="co-dlim" inputmode="decimal" placeholder="без лимита" value="${+co.lim_default ? coNum(co.lim_default) : ""}"> тал.</label>
      <label class="co-dl" title="Заявка с сайта или из Telegram-бота станет поручением: связаться с клиентом в ближайшие 2 часа">Заявки клиентов — поручать
        <select id="co-leads"><option value="">никому, только в «Клиенты»</option>${mem.map(m => `<option value="${coEsc(m.id)}"${m.id === team.leads_to ? " selected" : ""}>${coEsc(m.name)}</option>`).join("")}</select></label></div>
    <div class="co-new" id="co-new" hidden></div></div>`;
  $("#co-inv").onclick = coInvite;
  $("#co-fund").onclick = coFund;
  if ($("#co-back")) $("#co-back").onclick = coBack;
  $$("#tm-co [data-go]").forEach(b => b.onclick = () => coGo(b.dataset.go));
  $("#co-leads").onchange = async (e) => {
    const v = e.target.value;
    try { const r = await core.call("team_set", { leads_to: v }); if (typeof TM !== "undefined") TM = r; coTeam(true);
      toast(v ? `Заявки клиентов — поручением: ${(mem.find(m => m.id === v) || {}).name || ""}` : "Заявки — только в «Клиенты»"); }
    catch (x) { toast(x.message, 4000); }
  };
  $("#co-dlim").onchange = () => coOp({ op: "limit", lim: $("#co-dlim").value.replace(",", ".") || 0 }, "Лимит по умолчанию сохранён");
  $$("#tm-co [data-lim]").forEach(b => b.onclick = () => coLimit(+b.dataset.lim));
  $$("#tm-co [data-rm]").forEach(b => b.onclick = async () => { const s = seats.find(x => x.key === +b.dataset.rm);
    if (await ask(`Убрать «${s.name}» из компании? Его Лира снова будет тратить его собственный баланс.`)) coOp({ op: "remove", key: s.key }, "Место убрано"); });
  $$("#tm-co [data-un]").forEach(b => b.onclick = () => coOp({ op: "uninvite", code: b.dataset.un }, "Код отменён"));
}

/* «Пульс компании» (30.11, владелец: «небольшую инфографику… чтобы каждый шаг вызывал эстетическое удовольствие»):
   поручения полоской по состояниям, люди на связи, каналы для клиентов — три плитки, каждая ведёт туда, где это делается */
function coPulse(co, team) {
  const t = team.tasks || [], cnt = (f) => t.filter(f).length;
  const nw = cnt(x => x.state === "new"), wk = cnt(x => x.state === "work"), dn = cnt(x => x.state === "done" || x.state === "ok"), mv = cnt(x => x.state === "moved");
  const all = Math.max(1, nw + wk + dn + mv), seg = (n, c) => n ? `<i class="${c}" style="flex:${n}"></i>` : "";
  const seats = co.seats || [], live = seats.filter(s => s.seen && Date.now() / 1000 - s.seen < 86400).length;
  const r = (COMP.sc && COMP.sc.remote) || null;
  const ch = (on, t1) => `<li class="${on ? "on" : ""}"><i aria-hidden="true"></i>${t1}</li>`;
  return `<div class="cz-pulse">
    <button type="button" class="cz-tile" data-go="board"><small>Поручения</small><b>${nw + wk + dn + mv}</b>
      <span class="cz-stack" aria-hidden="true">${seg(nw, "n")}${seg(wk, "w")}${seg(dn, "d")}${seg(mv, "m")}${nw + wk + dn + mv ? "" : '<i class="z" style="flex:1"></i>'}</span>
      <em>${t.length ? `новых ${nw} · в работе ${wk} · сделано ${dn}${mv ? ` · перенесено ${mv}` : ""}` : "поручите голосом: «поручи Анне…»"}</em></button>
    <button type="button" class="cz-tile" data-go="people"><small>Люди</small><b>${seats.length}</b>
      <span class="cz-dots" aria-hidden="true">${seats.slice(0, 12).map(s => `<i class="${s.seen && Date.now() / 1000 - s.seen < 86400 ? "on" : ""}"></i>`).join("")}</span>
      <em>${live} на связи за сутки${(co.invites || []).length ? ` · ждут входа ${(co.invites || []).length}` : ""}</em></button>
    <button type="button" class="cz-tile" data-go="chat"><small>Клиенты пишут</small><b>${(r ? 1 : 0) + (r && r.tg ? 1 : 0)}<span>из 2</span></b>
      <ul class="cz-ch">${ch(!!r, "чат на сайте")}${ch(!!(r && r.tg), "бот в Telegram")}</ul></button>
  </div>`;
}

/* Пополнить котёл компании из своего баланса (30.11): руководитель со счётом dewiar.pro платит за себя сам, а ответы
   сотрудников — из котла; пополняют его здесь же, не уходя в «Мозг». */
async function coFund() {
  const c = COMP.cl || {}, have = +c.balance || 0;
  const v = await askText(`Сколько талеров перенести на счёт компании?${have ? ` У вас сейчас ${coNum(have)} тал.` : ""}`, have ? coNum(Math.min(have, 1)) : "", { ok: "Перенести" });
  const n = parseFloat(String(v || "").replace(",", "."));
  if (!(n > 0)) return;
  coOp({ op: "fund", amount: n }, `На счёт компании — ${coNum(n)} тал.`);
}

/* Вернуть пополненное со счёта компании на свой баланс (1.1.11, владелец 30.11: «баланс сняло — где он, как вернуться к
   обычной Лире?»). Подарок месяца не возвращается — только то, что руководитель положил сам. */
async function coBack() {
  const co = COMP.c || {}, have = +co.bought || 0;
  if (have <= 0) { toast("На счёте компании нечего вернуть", 3500); return; }
  const v = await askText(`Сколько вернуть со счёта компании на ваш баланс? Там ${coNum(have)} тал. (подарок месяца не возвращается).`, coNum(have), { ok: "Вернуть" });
  const n = Math.min(have, parseFloat(String(v || "").replace(",", ".")) || 0);
  if (!(n > 0)) return;
  await coOp({ op: "withdraw", amount: n }, `Вернула на ваш баланс ${coNum(n)} тал.`);
  setTimeout(() => core.call("cloud_status", { refresh: true }).then(cloudFill).catch(() => {}), 500);
}

/* Кольцо хода запуска — n из m (инфографика: каждый шаг заметно двигает кольцо) */
function coRing(n, m) {
  const p = Math.round(n / Math.max(1, m) * 100);
  return `<div class="cz-ring" style="--p:${p}" role="img" aria-label="Готово ${n} из ${m}"><b>${n}<small>из ${m}</small></b></div>`;
}

/* Экран «Компания», пока её нет (30.11, по макету, утверждён владельцем): что это даст и четыре шага; первый — прямо здесь.
   Сотруднику — вход по коду руководителя тут же. Выбранное — оттенком и тенью, без обводок (владелец 30.11) */
function coLaunch(box, force) {
  const c = COMP.cl || {}, team = (typeof TM !== "undefined" && TM) || {};
  // 30.11 (владелец: «Лира давно работает на мозгах Dewiar — зачем снова подключать?»): подходит любой вход в облако Dewiar —
  // ключ, счёт или аккаунт dewiar.pro. Нет облака — одна кнопка сразу открывает его подключение, а не весь «Мозг».
  const can = !!c.connected;
  const sig = JSON.stringify(["launch", can, +c.balance > 0]);
  document.body.classList.toggle("co-empty", !((team.members || []).length));
  if (!force && sig === COMP.sig && box.innerHTML) return;
  if (!force && box.contains(document.activeElement) && document.activeElement.tagName === "INPUT") return;
  COMP.sig = sig; box.hidden = false;
  const step = (n, t, d, body, cls) => `<li class="${cls || ""}"><i aria-hidden="true">${n}</i><span><b>${t}</b><small>${d}</small>${body || ""}</span></li>`;
  box.innerHTML = `<div class="cz-launch">
      <div class="cz-hero"><div class="cz-hero-t"><h2>Лира для компании</h2>
        <p>Одно место для руководителя: сотрудники получают поручения на телефон, клиентам отвечают чат на вашем сайте и бот
          в Telegram, заявки и расход — здесь. Каждый просто пользуется Лирой, а платит компания.</p>
        <button class="cz-vid" type="button" data-lesson="30"><i aria-hidden="true"></i>Урок 30 · как это устроено</button></div>
        ${coRing(0, 4)}</div>
      <ol class="cz-path">
        ${step(1, "Назовите компанию", can ? "Вы станете руководителем. Баланс — один на всех, вы видите расход каждого." : "Компании нужен счёт Dewiar: с него оплачиваются ответы сотрудников. Сейчас Лира думает вашей моделью — подключите облако Dewiar (на старте подарок) и возвращайтесь сюда.",
          can ? `<div class="cz-row"><input type="text" id="cz-name" maxlength="80" placeholder="Например, «Электро Плюс»" aria-label="Название компании"><button class="btn primary" id="cz-go">Создать</button></div>`
            // 1.1.11: вошли аккаунтом dewiar.pro — за себя платите со своего счёта, и переносить его весь не нужно (владелец:
            // «баланс сняло, и теперь я не понимаю, где он»); с ключом Dewiar компания платит и за руководителя — галочка есть
            + (+c.balance > 0 && !c.site && !c.account ? `<label class="chk cz-mv"><input type="checkbox" id="cz-mv" checked><span>Перенести мой баланс на счёт компании — с него платят все, и вы тоже</span></label>` : "")
            + `<p class="res" id="cz-res"></p>`
          : `<div class="cz-row"><button class="btn primary" id="cz-brain">Подключить облако Dewiar</button></div>`, "now")}
        ${step(2, "Пригласите сотрудников", "Имя и чем занят — получите ссылку. Сотрудник открывает её на телефоне, ставить ничего не нужно.")}
        ${step(3, "Откуда придут клиенты", "Чат на ваш сайт и бот в Telegram: Лира отвечает клиентам, заявки приходят сюда и сразу становятся поручениями.")}
        ${step(4, "Расскажите Лире о компании", "Цены, услуги, адрес и часы работы — по ним она отвечает клиентам и сотрудникам.")}
      </ol>
      <details class="cz-emp"><summary>Вы сотрудник? Войдите по коду от руководителя</summary>
        <div class="cz-row"><input type="text" id="cz-code" placeholder="XXXX-XXXX" maxlength="9" autocomplete="off" spellcheck="false" aria-label="Код компании"><button class="btn" id="cz-join">Войти</button></div>
        <p class="res" id="cz-jres"></p></details>
    </div>`;
  const go = $("#cz-go");
  if (go) {
    const run = () => coCreate($("#cz-name").value.trim(), $("#cz-mv") ? $("#cz-mv").checked : false, $("#cz-res"), go);
    go.onclick = run;
    $("#cz-name").onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); run(); } };
  }
  const br = $("#cz-brain"); if (br) br.onclick = () => { const b = $('nav button[data-p="brain"]'); if (b) b.click();
    setTimeout(() => { const w = $('.wtile[data-w="dwkey"]'); if (w) w.click(); }, 120); };
  $("#cz-join").onclick = async () => {
    const r = $("#cz-jres"), code = $("#cz-code").value.trim();
    if (!/^[A-Za-z0-9]{4}-?[A-Za-z0-9]{4}$/.test(code)) { r.className = "res bad"; r.textContent = "Код — 8 знаков, как его дал руководитель: XXXX-XXXX"; return; }
    try { const x = await core.call("cloud_company", { op: "join", code }); r.className = "res ok"; r.textContent = x.message || "Вы в компании";
      setTimeout(() => core.call("cloud_status", { refresh: true }).then(cloudFill).catch(() => {}), 400); }
    catch (e) { r.className = "res bad"; r.textContent = e.message; }
  };
  const v = $(".cz-vid", box); if (v) v.onclick = () => coLesson();
}
async function coLesson() {                              // урок «Лира для компании» — прямо отсюда, в окне уроков
  try {
    const all = typeof lsList === "function" ? await lsList() : [];
    const l = all.find(x => +x.n === 30) || (typeof lsFor === "function" ? (await lsFor("team"))[0] : null);
    if (l && typeof lsPlay === "function") { lsPlay(l); return; }
  } catch (e) { /* ниже — подсказка */ }
  toast("Урок 30 «Лира для компании» — «Обучение» → «Видеоуроки»", 4000);
}

/* «Запуск компании» (18.11, мастер «Лира для компании» из документа пилота): пять шагов — галочки по настоящим данным,
   кнопки ведут в те места, где это уже есть («Чат для сайта», приглашение, «Заявки — поручать»). Нового раздела нет;
   всё готово — одна строка. Состояние чата для сайта — sitechat_get один раз (и после его публикации). */
function coSteps(co, team) {
  const sc = COMP.sc, mem = team.members || [];
  if (sc === undefined) { COMP.sc = null; core.call("sitechat_get", {}).then(d => { COMP.sc = d || {}; coTeam(true); }).catch(() => { COMP.sc = {}; }); }
  const r = (sc && sc.remote) || null;
  const steps = [
    ["Компания", `«${co.name}» заведена, на балансе — ${coNum(co.left)} тал.`, true, ""],
    // 1.1.11 (владелец: «сотрудник добавлен, а оно как будто не пускает дальше»): пригласили — шаг сделан, ждём входа
    ["Люди", co.seats_n > 1 ? `в компании ${co.seats_n} — поручения и ответы Лиры за счёт компании`
      : mem.length ? `${mem.map(m => m.name).slice(0, 3).join(", ")}${mem.length > 3 ? ` и ещё ${mem.length - 3}` : ""} — поручения придут им в «Работу», когда откроют ссылку`
      : (co.invites || []).length ? `ждём входа: ${(co.invites || []).map(i => i.name || i.code).slice(0, 3).join(", ")}` : "пригласите сотрудников — одна ссылка на каждого",
      co.seats_n > 1 || mem.length > 0 || (co.invites || []).length > 0, "inv"],
    ["Каналы", r ? (r.tg ? `сайт и Telegram-бот ${r.tg}` : "ссылка и окно для сайта готовы; подключите и Telegram-бота") : "ссылка для сайта и свой бот в Telegram — клиенты пишут, Лира отвечает", !!(r && r.tg), "chat"],
    ["Знания", r && (sc.kb_chars || r.kb_chars) ? "консультант знает цены и услуги — спросите его как клиент" : "впишите цены, услуги, адрес и часы работы — по ним Лира отвечает клиентам", !!(r && (sc.kb_chars || r.kb_chars)), "chat"],
    ["Заявки", team.leads_to ? `поручаются: ${((team.members || []).find(m => m.id === team.leads_to) || {}).name || ""}` : "выберите, кому поручать заявки клиентов", !!team.leads_to, "leads"],
  ];
  const n = steps.filter(x => x[2]).length;
  if (n === steps.length) return `<p class="cz-ready"><i aria-hidden="true"></i>Компания запущена: знания, каналы, люди и заявки на месте.</p>`;
  const first = steps.findIndex(x => !x[2]);                 // следующий шаг — приподнят и подсвечен оттенком, без обводки
  return `<div class="cz-steps"><div class="cz-steps-h"><span><b>Запуск компании</b><small>Осталось ${steps.length - n} — каждый шаг здесь же, в один клик</small></span>${coRing(n, steps.length)}</div><ol>`
    + steps.map(([t, d, done, go], i) => `<li class="${done ? "on" : i === first ? "now" : ""}"><i aria-hidden="true">${done ? "" : i + 1}</i><span><b>${t}</b><small>${coEsc(d)}</small></span>`
      + (!done && go ? `<button class="btn small${i === first ? " primary" : ""}" data-go="${go}">${go === "inv" ? "Пригласить" : go === "leads" ? "Выбрать" : "Открыть"}</button>` : "") + `</li>`).join("") + `</ol></div>`;
}
function coGo(go) {
  if (go === "board" || go === "people") { const b = $(`#tm-tabs button[data-t="${go}"]`); if (b && !$("#tm-tabs").hidden) { b.click(); b.scrollIntoView({ block: "start", behavior: "smooth" }); } return; }
  if (go === "chat") { COMP.sc = undefined; const n = $('nav button[data-p="sitechat"]'); if (n) { n.hidden = false; n.click(); } return; }
  if (go === "inv") { coInvite(); $("#co-new").scrollIntoView({ block: "center", behavior: "smooth" }); return; }
  if (go === "leads") { const s = $("#co-leads"); if (s) { s.scrollIntoView({ block: "center", behavior: "smooth" }); s.focus(); } }
}

async function coOp(args, msg) {
  if (COMP.busy) return; COMP.busy = true;
  try { const r = await core.call("cloud_company", args); if (r && r.company && !args.keep) { COMP.c = Object.assign({}, COMP.c, r.company); coTeam(true); } if (msg) toast(msg); return r; }
  catch (e) { toast(e.message, 4000); }
  finally { COMP.busy = false; }
}

/* «Пригласить сотрудника» (18.11: одно приглашение на всё): ссылка — сотрудник открывает её на телефоне, поручения приходят
   в «Работу», а ответы его Лиры идут с баланса компании (team_hire → /work/invite с местом компании). Только компьютер —
   «Код для компьютера» (8 знаков, вводится в «Мозге»). */
async function coInvite() {
  const box = $("#co-new");
  box.hidden = false;
  box.innerHTML = `<label class="f"><span>Имя</span><input type="text" id="co-nm" placeholder="Иван Петров" maxlength="60" autocomplete="off"></label>`
    + `<label class="f co-role"><span>Чем занят (необязательно)</span><input type="text" id="co-rl" placeholder="монтажник" maxlength="40" autocomplete="off"></label><button class="btn primary" id="co-mk">Получить ссылку</button>`;
  $("#co-nm").focus();
  const go = async () => {
    const raw = $("#co-nm").value.trim();
    if (!raw) { $("#co-nm").focus(); return; }
    let [name, role] = raw.split(/\s*,\s*/, 2); role = ($("#co-rl").value || "").trim() || role || "";
    if (COMP.busy) return; COMP.busy = true; $("#co-mk").disabled = true;
    let r = null;
    try { r = await core.call("team_hire", { name, role: role || "" }); }
    catch (e) { toast(e.message, 4000); }
    finally { COMP.busy = false; if ($("#co-mk")) $("#co-mk").disabled = false; }
    const h = r && r.hired; if (!h || !h.link) return;
    const days = h.expires ? Math.max(1, Math.round((h.expires * 1000 - Date.now()) / 864e5)) : 14;
    box.innerHTML = `<div class="co-code-big co-link"><span>Приглашение · ${coEsc(h.name)} — ${days} дн., один раз</span><code>${coEsc(h.link)}</code><button class="btn small" id="co-cp">Скопировать</button></div>
      <p class="hint">Отправьте ссылку сотруднику в мессенджере. Откроет на телефоне — поручения будут приходить в «Работу», а ответы Лиры оплатит компания. Ничего устанавливать не обязательно: ссылка открывается и в браузере.</p>
      <div class="co-acts"><button class="btn small" id="co-done">Готово</button><button class="btn small ghost" id="co-pc">Работает только на компьютере?</button></div>`;
    $("#co-cp").onclick = () => navigator.clipboard.writeText(h.link).then(() => toast("Ссылка скопирована")).catch(() => {});
    $("#co-done").onclick = () => { box.hidden = true; coOp({ op: "info" }); };
    $("#co-pc").onclick = () => coPcCode(h.name);
  };
  $("#co-mk").onclick = go;
  $("#co-nm").onkeydown = $("#co-rl").onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); go(); } };
}

/* сотрудник только с компьютером: код компании — вводится в «Мозге» («Код от компании») */
async function coPcCode(name) {
  const box = $("#co-new");
  const r = await coOp({ op: "invite", name, keep: true });
  if (!r || !r.code) return;
  box.innerHTML = `<div class="co-code-big"><span>Код для компьютера — 14 дней, один раз</span><code>${coEsc(r.code)}</code><button class="btn small" id="co-cp">Скопировать</button></div>
    <p class="hint">${coEsc(r.how || "")}</p><button class="btn small" id="co-done">Готово</button>`;
  $("#co-cp").onclick = () => navigator.clipboard.writeText(r.code).then(() => toast("Код скопирован")).catch(() => {});
  $("#co-done").onclick = () => { box.hidden = true; coOp({ op: "info" }); };
}

async function coLimit(key) {
  const s = (COMP.c.seats || []).find(x => x.key === key); if (!s) return;
  const li = $(`#tm-co li[data-k="${key}"] .co-act`);
  li.innerHTML = `<input type="text" class="co-limin" inputmode="decimal" placeholder="без лимита" value="${+s.lim ? coNum(s.lim) : ""}" aria-label="Лимит в месяц, талеров"><button class="btn small primary">Сохранить</button>`;
  const inp = $("input", li); inp.focus(); inp.select();
  const save = () => coOp({ op: "seat", key, lim: inp.value.replace(",", ".") || 0 }, "Лимит сохранён");
  $("button", li).onclick = save;
  inp.onkeydown = (e) => { if (e.key === "Enter") save(); if (e.key === "Escape") coTeam(); };
}
core.on("team", () => setTimeout(() => coTeam(), 0));
core.on("sitechat", (e) => { if (e && !(e.site || "")) { COMP.sc = e; coTeam(); } });   // опубликовали чат, подключили бота — галочки     // сотрудники изменились — список «Заявки клиентов — поручать»
window.coFill = coFill;
})();

/* «Наборы для бизнеса» (1.1.11; владелец 30.11: «алгоритм для ресторана и нужные QR-коды и всё необходимое — в плагине…
   в „Компании“, отдельно от обычных плагинов»). Плагины с business: true (data/plugins/<id>/plugin.json) — карточкой здесь:
   «Подключить» ставит плагин и открывает его страницу (там пошаговая настройка), «Открыть» — страница. В меню «Плагины»
   и в каталоге их нет: одно место — «Компания». */
const BIZ_PERKS = { cafe: ["QR на каждый стол", "меню и заказ", "официанты в Telegram", "советы Лиры гостям", "оценки за вечер"],
  booking: ["ссылка и QR для записи", "только свободное время", "мастерам — записи в Telegram", "клиентам — напоминания", "расписание и неявки"] };
async function coBiz() {
  const box = $("#co-biz"); if (!box) return;
  let list = [];
  try { list = ((await core.call("plugins")) || {}).plugins || []; } catch (e) { list = []; }
  list = list.filter(p => p.business);
  box.hidden = !list.length; if (!list.length) { box.innerHTML = ""; return; }
  box.innerHTML = `<div class="cb-h"><b>Наборы для бизнеса</b><span>Готовое под ваше дело: всё нужное в одном месте, настройка по шагам.</span></div>
    <div class="cb-list">${list.map(p => `<article class="cb-card${p.installed ? " on" : ""}" style="--pc:${coEsc(p.color)}">
      <i class="cb-ic" aria-hidden="true">${coEsc(p.icon)}</i>
      <div class="cb-t"><b>${coEsc(p.name)}</b><span>${coEsc(p.tagline)}</span>
        <ul>${(BIZ_PERKS[p.id] || []).map(x => `<li>${coEsc(x)}</li>`).join("")}</ul></div>
      <button class="btn ${p.installed ? "" : "primary"}" type="button" data-biz="${coEsc(p.id)}">${p.installed ? "Открыть" : "Подключить"}</button></article>`).join("")}</div>`;
  $$("#co-biz [data-biz]").forEach(b => b.onclick = async () => {
    const p = list.find(x => x.id === b.dataset.biz); if (!p) return;
    if (!p.installed) {
      b.disabled = true; b.textContent = "Подключаю…";
      try { await core.call("plugin_install", { id: p.id }); if (typeof plpCatalog === "function") await plpCatalog(); }
      catch (e) { toast(e.message, 5000); b.disabled = false; b.textContent = "Подключить"; return; }
    }
    if (typeof plpOpen === "function") plpOpen(p.id, "page");
  });
}
window.coBiz = coBiz;
