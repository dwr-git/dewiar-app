/* «Платежи» (25.10, владелец: «каждый месяц делаю оплаты коммунальных и вношу, за что и сколько заплатил… всегда можно
   вернуться и перепроверить»; «гибко и универсально»; «сколько за год оплатили — красивые графики»; «изображение
   прикрепить из буфера или перетаскиванием — платёжка, реквизиты»). Ядро — core/payments.py, команды pay_*.
   Три вида: «Месяц» — карточки счетов со статусом и кнопкой «Записать оплату»; «Год» — таблица счета × месяцы;
   «Аналитика» — итог года, кольцо по группам, столбцы по месяцам, счётчики (расход и цена единицы — два графика, не одна
   ось). Карточка счёта открывает панель: история, «Как платить» с вложениями, настройки. Цвет счёта — по его месту в
   списке (фиксированная очередь палитры, не по сумме). */
const PY = { tab: "spend", ov: null, year: new Date().getFullYear(), cur: "", panel: "hist", grid: null, stats: null };
const PY_MON = ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"];
const PY_MONF = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"];
const PY_KIND_ICON = { meter: "🔥", fixed: "🌐", loan: "🏦", yearly: "📅", other: "🧾" };

const pyMoney = (n) => n == null || n === "" ? "" : Number(n).toLocaleString("ru-RU", { minimumFractionDigits: Number(n) % 1 ? 2 : 0, maximumFractionDigits: 2 });
const pyNum = (n) => n == null || n === "" ? "" : Number(n).toLocaleString("ru-RU", { maximumFractionDigits: 3 });
const pyDate = (iso) => { if (!iso) return ""; const [y, m, d] = String(iso).slice(0, 10).split("-"); return `${d}.${m}.${String(y).slice(2)}`; };
const pyDay = (iso) => { if (!iso) return ""; const d = new Date(iso + "T12:00"); return `${d.getDate()} ${["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"][d.getMonth()]}`; };
const pyBill = (id) => ((PY.ov && PY.ov.bills) || []).find(b => b.id === id);
const pySlot = (id) => { const i = ((PY.ov && PY.ov.bills) || []).findIndex(b => b.id === id); return (i < 0 ? 0 : i) % 8 + 1; };
const pyStatus = (st, b) => {
  if (!st) return ["", ""];
  if (st.s === "paid") return ["ok", `Оплачено${st.amount != null ? " · " + pyMoney(st.amount) : ""}`];
  if (st.s === "unpaid") return ["warn", "Не погашено"];
  if (st.s === "overdue") return ["bad", `Срок был ${pyDay(st.due)}`];
  if (st.s === "soon") { const d = Math.round((new Date(st.due + "T00:00") - new Date(new Date().toDateString())) / 864e5); return ["soon", d <= 0 ? "Срок сегодня" : d === 1 ? "Срок завтра" : `Срок ${pyDay(st.due)}`]; }
  // 28.11: срок автооплаты прошёл, а записи нет (суммы не знаем — сама не записалась) — не «будто не сработала», а «проверьте»
  if (st.s === "wait") return ["", b && b.autopay ? (st.due && st.due < new Date().toISOString().slice(0, 10) ? `Автооплата ${pyDay(st.due)} — проверьте` : `Автооплата ${pyDay(st.due)}`) : `До ${pyDay(st.due)}`];
  return ["", b && b.autopay ? "Автооплата" : "Срок не задан"];
};

async function loadPayPage() {
  try { PY.ov = await core.call("pay_overview"); } catch (e) { $("#py-body").innerHTML = `<p class="hint">${escH(e.message)}</p>`; return; }
  await pyMoLoad();
  pyTabs(); pyRender();
}
/* «Траты» на той же странице (владелец 02.12: «интуитивно здесь же ищу свои расходы — продиктовал в магазине… никогда в
   голову не приходит искать в Календаре… персональная простая понятная бухгалтерия»). Данные те же, что в «Календарь» →
   «Деньги» (core/money.py): здесь — месяц целиком на одной странице с платежами, там — любые периоды и доходы. */
const PY_MO_N = 7;
async function pyMoLoad() {
  const t = new Date(), iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const f = iso(new Date(t.getFullYear(), t.getMonth(), 1)), to = iso(new Date(t.getFullYear(), t.getMonth() + 1, 0));
  try {
    const [sm, list, cal] = await Promise.all([core.call("money_summary", { from: f, to }), core.call("money_list", { from: f, to }),
      typeof calData !== "undefined" && calData ? Promise.resolve(calData) : core.call("calendar_month", {}).catch(() => null)]);
    const cur = (cal && cal.currency) || (sm.by_currency[0] && sm.by_currency[0].currency) || "";
    const main = sm.by_currency.find(c => c.currency === cur) || sm.by_currency[0] || { currency: cur, income: 0, expense: 0, expense_cats: [] };
    PY.mo = { main, cur: main.currency || cur, list: list.filter(x => pyIn(x, main.currency || cur)), others: sm.by_currency.filter(c => c !== main && c.expense) };
  } catch (e) { PY.mo = null; }
}
const pyCash = (n, cur) => (typeof fmtMoney === "function" && cur ? fmtMoney(n, cur) : pyMoney(n));
// другая валюта (1.1.21, владелец 02.12: «рубли и доллары будут нормально считаться?») — в итогах по курсу на день траты:
// core пересчитал (money.list_view → in_base), здесь запись своей валюты или пересчитанная в неё
const pyIn = (x, cur) => x.currency === cur || (x.in_base != null && x.base === cur);
const pyAmt = (x) => (x.in_base != null ? x.in_base : x.amount);
function pyMoWire() {
  const f = $("#py-mo-add"); if (!f) return;
  f.onsubmit = async (e) => {
    e.preventDefault();
    const amt = parseFloat(($("#py-mo-amt").value || "").replace(",", ".").replace(/\s/g, "")); if (!(amt > 0)) return $("#py-mo-amt").focus();
    try { await core.call("money_add", { kind: "expense", amount: amt, category: $("#py-mo-cat").value.trim(), note: $("#py-mo-note").value.trim() }); toast("Записано"); }
    catch (er) { toast(er.message); return; }
    await pyMoLoad(); SP.data = null; pyRender();
  };
  // «Все траты» — data-goto: переход делает общий обработчик студии (links.js)
}
/* ---------- «Траты» — первая вкладка (владелец 07.12: «каждый день после каждой траты записываю голосом… часто хочется
   видеть, что по дневным тратам или за неделю… основные разделы — красивые иконки, сумма в каждом и процент»): период —
   день / неделя / месяц со стрелками, итог и сравнение с прошлым таким же периодом, по дням столбиками, категории —
   плитками (значок с кольцом доли, сумма, процент, сколько покупок); нажали плитку — ниже только её траты.
   Категории — как их показывает ядро (money.show_category: «Еда» со столовой — «Кафе и рестораны», остальное — «Продукты»). */
const SP = { per: "month", off: 0, cat: "", data: null, scope: "me", fam: false };
const SP_ORDER = DewiarSpend.ORDER, spIcon = DewiarSpend.icon, spHue = DewiarSpend.hue;
const spIso = DewiarSpend.iso, spRange = DewiarSpend.range;
const spTitle = (per, off, a, b) => off === 0 && per === "month" ? PY_MONF[a.getMonth()] : DewiarSpend.title(per, off, a, b);
/* «Я · Семья» (1.1.52, владелец 07.12: «если добавится супруга — органично, продуманно и чётко»): переключатель — только
   когда в семье кто-то есть; «Семья» — траты всех из ядра (family.entries: свои из «Денег», близких — присланные, в валюте
   человека по курсу), у каждой — кто; под итогом — кто сколько, лимит месяца — там же */
async function spLoadFam(a, b, pa, pb) {
  const [r, p] = await Promise.all([core.call("fam_spend", { from: spIso(a), to: spIso(b) }), core.call("fam_spend", { from: spIso(pa), to: spIso(pb) }).catch(() => null)]);
  const norm = (l) => (l || []).map(e => ({ id: e.id + ":" + e.who, kind: "expense", amount: e.amount, currency: e.cur, in_base: e.cur !== e.base ? e.amount_base : null,
    base: e.base, cat: e.cat, note: e.note, date: e.date, who: e.who, name: e.name }));
  const list = norm(r.items), cur = (r.items[0] && r.items[0].base) || (PY.mo && PY.mo.cur) || "";
  SP.data = { a, b, cur, list, prev: norm(p && p.items).reduce((s_, x) => s_ + pyAmt(x), 0), members: r.members, limit: r.limit };
}
async function spLoad() {
  const [a, b] = spRange(SP.per, SP.off), [pa, pb] = spRange(SP.per, SP.off - 1);
  try { const f = await core.call("fam_get"); SP.fam = !!(f && f.active); } catch (e) { SP.fam = false; }
  if (!SP.fam) SP.scope = "me";
  if (SP.scope === "fam") return spLoadFam(a, b, pa, pb);
  const [list, prev, cal] = await Promise.all([core.call("money_list", { from: spIso(a), to: spIso(b) }),
    core.call("money_list", { from: spIso(pa), to: spIso(pb) }).catch(() => []),
    typeof calData !== "undefined" && calData ? Promise.resolve(calData) : core.call("calendar_month", {}).catch(() => null)]);
  const cur = (cal && cal.currency) || (list[0] && (list[0].base || list[0].currency)) || (PY.mo && PY.mo.cur) || "";
  const ex = (l) => l.filter(x => x.kind === "expense" && pyIn(x, cur));
  SP.data = { a, b, cur, list: ex(list), prev: ex(prev).reduce((s_, x) => s_ + pyAmt(x), 0) };
}
function spCats(list) {
  const by = new Map();
  list.forEach(x => { const n = x.cat || x.category || "Другое", e = by.get(n) || { name: n, sum: 0, n: 0 }; e.sum += pyAmt(x); e.n++; by.set(n, e); });
  return [...by.values()].sort((p, q) => q.sum - p.sum);
}
const spPlural = (n, a, b, c) => n % 10 === 1 && n % 100 !== 11 ? a : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 12 || n % 100 > 14) ? b : c;
function spBars(d) {
  if (SP.per === "day") return "";
  const days = Math.round((d.b - d.a) / 864e5) + 1, by = Array(days).fill(0), today = spIso(new Date());
  d.list.forEach(x => { const i = Math.round((new Date(x.date + "T12:00") - d.a) / 864e5); if (i >= 0 && i < days) by[i] += pyAmt(x); });
  const mx = Math.max(1, ...by), WD = ["пн", "вт", "ср", "чт", "пт", "сб", "вс"];
  return `<div class="sp-days" style="--n:${days}">${by.map((v, i) => { const dd = new Date(d.a); dd.setDate(dd.getDate() + i); const iso = spIso(dd);
    return `<div class="sp-day${iso === today ? " now" : iso > today ? " ahead" : ""}" title="${dd.getDate()} ${PY_MON[dd.getMonth()]}: ${v ? "−" + pyCash(Math.round(v * 100) / 100, d.cur) : "без трат"}">
      <i style="height:${v ? Math.max(6, 100 * v / mx) : 2}%"></i><small>${SP.per === "week" ? WD[i] : (i + 1) % 5 === 0 || i === 0 ? dd.getDate() : ""}</small></div>`; }).join("")}</div>`;
}
function spTile(c, tot, on) {
  const pct = tot ? Math.round(100 * c.sum / tot) : 0, h = spHue(c.name);
  return `<button type="button" class="sp-tile${on ? " on" : ""}" data-cat="${escH(c.name)}" style="--c: var(--ser-${h}); --p:${Math.max(2, pct)}" aria-pressed="${on}">
    <span class="sp-ic">${spIcon(c.name)}</span><span class="sp-pct">${pct}<small>%</small></span>
    <b>${escH(c.name)}</b><em>${pyCash(Math.round(c.sum * 100) / 100, SP.data.cur)}</em>
    <small>${c.n} ${spPlural(c.n, "покупка", "покупки", "покупок")}</small></button>`;
}
function spPeople(d, tot) {
  const by = new Map((d.members || []).map(m => [m.pid, { name: m.pid ? m.name : (m.name || "Я"), me: !m.pid, sum: 0 }]));
  d.list.forEach(x => { const e = by.get(x.who || "") || { name: x.name || "", me: !x.who, sum: 0 }; e.sum += pyAmt(x); by.set(x.who || "", e); });
  const ppl = [...by.values()], lim = SP.per === "month" && d.limit ? d.limit : 0;
  return `<div class="sp-ppl"><div class="sp-pbar" role="img" aria-label="Кто сколько потратил">${ppl.map((p, i) =>
      `<i style="flex:${Math.max(0.001, p.sum)}; --c: var(--ser-${[7, 5, 3, 1, 4, 2][i % 6]})"></i>`).join("")}</div>
    <ul>${ppl.map((p, i) => `<li style="--c: var(--ser-${[7, 5, 3, 1, 4, 2][i % 6]})"><i>${escH((p.name || "Я").slice(0, 1))}</i><b>${escH(p.me ? p.name + " (вы)" : p.name)}</b>
      <em>${pyCash(Math.round(p.sum * 100) / 100, d.cur)}</em><small>${tot ? Math.round(100 * p.sum / tot) : 0}%</small></li>`).join("")}
      ${lim ? `<li class="sp-lim${tot > lim ? " over" : ""}"><b>Лимит месяца</b><em>${pyCash(lim, d.cur)}</em><small>${tot > lim ? "больше на " + pyCash(Math.round((tot - lim) * 100) / 100, d.cur) : "осталось " + pyCash(Math.round((lim - tot) * 100) / 100, d.cur)}</small></li>` : ""}</ul></div>`;
}
// по дням (владелец 08.12: «много записей… может пагинацию или по дням, скроллю — аж подтормаживает»): заголовок дня с суммой,
// в строке — время и категория; сразу — неделя дней с тратами, «Ещё N дней» дописывает следующие, не перестраивая страницу
function spOps(list) {
  const S_ = DewiarSpend, ops = (SP.cat ? list.filter(x => (x.cat || x.category || "Другое") === SP.cat) : list).slice().sort(S_.newest);   // новые сверху (1.1.54)
  if (!ops.length) return "";
  const key = [SP.per, SP.off, SP.cat, SP.scope].join("|");
  if (SP.dkey !== key) { SP.dkey = key; SP.ndays = S_.DAYS_PAGE; }
  const days = S_.days(ops, pyAmt), cur = SP.data.cur;
  return `<div class="sp-ops" id="sp-ops"><p class="sp-k">${SP.cat ? escH(SP.cat) + " · " : ""}${ops.length} ${spPlural(ops.length, "запись", "записи", "записей")}${SP.cat ? ' <button type="button" class="linkbtn" id="sp-all">все категории</button>' : ""}</p>
    ${spDays(days.slice(0, SP.ndays), cur)}${spMore(days)}
    <button class="linkbtn py-mo-all" type="button" data-goto="calendar" data-ct="money">Все траты и доходы, любой период<span aria-hidden="true"> →</span></button></div>`;
}
function spDays(days, cur) {
  return days.map(g => `<div class="sp-dg"><h4 tabindex="-1"><b>${escH(g.title)}</b><small>${escH(g.sub)}</small><em>−${pyCash(Math.round(g.sum * 100) / 100, cur)}</em></h4>
    <ul>${g.items.map(x => `<li><span class="sp-oi" style="--c: var(--ser-${spHue(x.cat || x.category)})">${spIcon(x.cat || x.category)}${SP.scope === "fam" ? `<i class="sp-who${x.who ? "" : " me"}" title="${escH(x.name || "")}">${escH((x.name || "Я").slice(0, 1))}</i>` : ""}</span>
      <span><b>${escH(x.note || x.cat || x.category || "Трата")}</b><small>${[DewiarSpend.clock(x), x.note ? escH(x.cat || x.category || "") : ""].filter(Boolean).join(" · ")}</small></span>
      <em>−${pyCash(x.amount, x.currency)}${x.in_base != null ? `<small>≈ ${pyCash(x.in_base, cur)}</small>` : ""}</em></li>`).join("")}</ul></div>`).join("");
}
function spMore(days) {
  const left = days.length - SP.ndays, n = Math.min(left, DewiarSpend.DAYS_PAGE);
  return left > 0 ? `<button type="button" class="sp-more" id="sp-more">Ещё ${n} ${spPlural(n, "день", "дня", "дней")}</button>` : "";
}
function spMoreWire() {
  const b = $("#sp-more"); if (!b) return;
  b.onclick = () => {
    if (!SP.data) return pySpend($("#py-body"));        // траты поменялись (голосом, с телефона) — список заново
    const d = SP.data, ops = (SP.cat ? d.list.filter(x => (x.cat || x.category || "Другое") === SP.cat) : d.list).slice().sort(DewiarSpend.newest);
    const days = DewiarSpend.days(ops, pyAmt), from = SP.ndays;
    SP.ndays += DewiarSpend.DAYS_PAGE;
    b.insertAdjacentHTML("beforebegin", spDays(days.slice(from, SP.ndays), d.cur));
    const nb = document.createElement("div"); nb.innerHTML = spMore(days); b.replaceWith(...nb.childNodes);
    // фокус — на кнопке, а когда дней больше нет — на первом дописанном дне (не теряется на body)
    spMoreWire(); const f = $("#sp-more") || $$("#sp-ops .sp-dg h4")[from]; if (f) f.focus();
  };
}
async function pySpend(box) {
  if (!SP.data) { box.innerHTML = '<p class="hint">Считаю траты…</p>'; try { await spLoad(); } catch (e) { box.innerHTML = `<p class="hint">${escH(e.message)}</p>`; return; } }
  const d = SP.data, tot = d.list.reduce((s_, x) => s_ + pyAmt(x), 0), cats = spCats(d.list);
  if (SP.cat && !cats.some(c => c.name === SP.cat)) SP.cat = "";
  const diff = d.prev ? Math.round(100 * (tot - d.prev) / d.prev) : null;
  const vs = { day: "к вчерашнему", week: "к прошлой неделе", month: "к прошлому месяцу" }[SP.per];
  const cmp = diff == null ? "" : `<span class="sp-cmp ${diff > 0 ? "up" : "down"}">${diff > 0 ? "▲" : "▼"} ${Math.abs(diff)}% ${vs}</span>`;
  box.innerHTML = `<div class="spd glass">
    <div class="sp-top"><div class="sp-tl">${SP.fam ? `<div class="sp-per sp-scope" role="tablist" aria-label="Чьи траты">${[["me", "Я"], ["fam", "Семья"]].map(([k, t]) =>
      `<button type="button" role="tab" data-scope="${k}" class="${SP.scope === k ? "on" : ""}" aria-selected="${SP.scope === k}">${t}</button>`).join("")}</div>`
      : `<button type="button" class="sp-famadd" id="sp-famadd" title="Общий бюджет: пригласить супругу или супруга, детей — траты всех в одном месте">+ Семья</button>`}<div class="seg sp-per" role="tablist" aria-label="Период">${[["day", "День"], ["week", "Неделя"], ["month", "Месяц"]].map(([k, t]) =>
      `<button type="button" role="tab" data-per="${k}" class="${SP.per === k ? "on" : ""}" aria-selected="${SP.per === k}">${t}</button>`).join("")}</div></div>
      <div class="sp-nav"><button type="button" class="ib" id="sp-prev" aria-label="Раньше">‹</button><span class="sp-when"><b>${spTitle(SP.per, SP.off, d.a, d.b)}</b>${(() => { const u = DewiarSpend.sub(SP.per, SP.off, d.a, d.b); return u !== spTitle(SP.per, SP.off, d.a, d.b) ? `<small>${u}</small>` : ""; })()}</span>
      <button type="button" class="ib" id="sp-next" aria-label="Позже" ${SP.off >= 0 ? "disabled" : ""}>›</button></div></div>
    <div class="sp-hero"><div><small>${SP.scope === "fam" ? "Потратили вместе" : "Потрачено"}</small><b>${pyCash(Math.round(tot * 100) / 100, d.cur)}</b>${cmp}</div>${spBars(d)}</div>
    ${SP.scope === "fam" ? spPeople(d, tot) : ""}
    ${cats.length ? `<div class="sp-tiles">${cats.map(c => spTile(c, tot, SP.cat === c.name)).join("")}</div>`
      : `<p class="sp-none">${SP.off === 0 ? "Трат пока нет" : "Трат не было"} — скажите Лире «купил продукты за 25» или запишите здесь.</p>`}
    ${spOps(d.list)}
    <form class="py-mo-add" id="py-mo-add" autocomplete="off"><input id="py-mo-amt" inputmode="decimal" placeholder="сумма" aria-label="Сумма траты">
      <input id="py-mo-cat" list="py-mo-catl" placeholder="категория" aria-label="Категория"><datalist id="py-mo-catl">${SP_ORDER.map(c => `<option value="${escH(c)}">`).join("")}</datalist>
      <input id="py-mo-note" placeholder="что именно — необязательно" aria-label="Что именно"><button class="btn primary" type="submit">Записать трату</button></form>
  </div>`;
  $$("#py-body .sp-per button[data-per]").forEach(b => b.onclick = () => { SP.per = b.dataset.per; SP.off = 0; SP.cat = ""; SP.data = null; pyRender(); });
  $$("#py-body .sp-scope button").forEach(b => b.onclick = () => { SP.scope = b.dataset.scope; SP.cat = ""; SP.data = null; pyRender(); });
  $("#sp-prev").onclick = () => { SP.off--; SP.data = null; pyRender(); };
  $("#sp-next").onclick = () => { if (SP.off < 0) { SP.off++; SP.data = null; pyRender(); } };
  $$("#py-body .sp-tile").forEach(t => t.onclick = () => { SP.cat = SP.cat === t.dataset.cat ? "" : t.dataset.cat; pySpend(box); });
  const all = $("#sp-all"); if (all) all.onclick = () => { SP.cat = ""; pySpend(box); };
  spMoreWire();
  // владелец 07.12: «где делось приглашение супруги… не нахожу» — «Семья» была только вкладкой сверху и пряталась, если её
  // нет на «Главной»; вход — здесь же, у трат: включить (если выключена) и открыть «Кто в семье» → «Пригласить»
  const fa = $("#sp-famadd"); if (fa) fa.onclick = async () => {
    if (!((S && S.features) || {}).family) { await save({ features: { family: true } }, true); if (window.featuresApply) featuresApply(); }
    navGo("family");
  };
  pyMoWire();
}
function pyTabs() { $$("#py-tabs button").forEach(b => { const on = b.dataset.t === PY.tab; b.classList.toggle("on", on); b.setAttribute("aria-selected", String(on)); }); }
async function pyRender() {
  const box = $("#py-body"); if (!box || !PY.ov) return;
  if (PY.tab === "spend") return pySpend(box);
  if (!PY.ov.bills.length) {
    box.innerHTML = `<div class="py-empty"><div class="py-empty-ic">🧾</div><h3>Здесь будут ваши обязательные платежи</h3>
      <p>Газ, свет, вода, интернет, кредит — у каждого реквизиты, срок и история оплат с показаниями. Лира напомнит накануне срока,
      а через год покажет, сколько ушло на каждый.</p>
      <div class="py-empty-row"><button class="btn primary" id="py-first">Добавить первый платёж</button>
      <button class="btn" id="py-imp2">Перенести из органайзера</button></div>
      <p class="hint">Голосом: «Лира, добавь платёж: газ, до 25-го» — и потом «оплатил газ 47,84, показания 28135».</p></div>`;
    $("#py-first").onclick = () => pyBillForm(null); $("#py-imp2").onclick = pyImport;
    if (window.fmBillsMount) fmBillsMount(box);   // своих платежей нет, а общие с семьёй — есть
    return;
  }
  if (PY.tab === "month") pyMonth(box);
  else if (PY.tab === "year") {
    box.innerHTML = '<p class="hint">Собираю таблицу…</p>';
    [PY.grid, PY.yspend] = await Promise.all([core.call("pay_grid", { year: PY.year }).catch(() => null),
      core.call("money_list", { from: `${PY.year}-01-01`, to: `${PY.year}-12-31` }).catch(() => null)]);
    pyYear(box);
  }
  else { box.innerHTML = '<p class="hint">Считаю…</p>'; PY.stats = await core.call("pay_stats", { year: PY.year }).catch(() => null); pyStats(box); }
}

/* ---------- «Месяц»: карточки ---------- */
function pyMonth(box) {
  const live = PY.ov.bills.filter(b => !b.archived), now = new Date();
  const paid = live.filter(b => b.now.s === "paid"), sum = paid.reduce((a, b) => a + (b.now.amount || 0), 0);
  const seg = live.map(b => `<i class="s-${pyStatus(b.now, b)[0] || "wait"}" title="${escH(b.name)}: ${escH(pyStatus(b.now, b)[1])}"></i>`).join("");
  const mo = PY.mo, spent = mo ? mo.main.expense : 0;
  box.innerHTML = `<div class="py-sum glass${mo ? " py-sum3" : ""}"><div><small>${PY_MONF[now.getMonth()]} ${now.getFullYear()}</small>
      <b>Оплачено ${paid.length} из ${live.length}</b><span>${sum ? pyMoney(sum) + " за месяц · " : ""}${pyMoney(PY.ov.total_year)} за ${PY.ov.year} год</span></div>
      <div class="py-seg" role="img" aria-label="Оплачено ${paid.length} из ${live.length}">${seg}</div>
      ${mo ? `<div class="py-all"><small>Всего за месяц</small><b>${pyCash(sum + spent, mo.cur)}</b><span>платежи ${pyMoney(sum)} + траты ${pyMoney(spent)}</span></div>` : ""}</div>
    <div class="py-cards">${live.map(pyCard).join("")}${mo ? `<button type="button" class="py-card sp-card glass" id="sp-card">
      <span class="sp-ic">${spIcon("Продукты")}</span><b>Траты за ${PY_MONF[now.getMonth()].toLowerCase()}</b>
      <em>${pyCash(spent, mo.cur)}</em><small>всё, что продиктовали и записали · открыть</small></button>` : ""}</div>
    ${PY.ov.bills.some(b => b.archived) ? `<details class="py-arch"><summary>В архиве: ${PY.ov.bills.filter(b => b.archived).length}</summary><div class="py-cards">${PY.ov.bills.filter(b => b.archived).map(pyCard).join("")}</div></details>` : ""}`;
  const spc = $("#sp-card"); if (spc) spc.onclick = () => { PY.tab = "spend"; SP.per = "month"; SP.off = 0; SP.data = null; pyTabs(); pyRender(); };
  $$("#py-body .py-card:not(.sp-card)").forEach(c => {
    c.onclick = (e) => { if (e.target.closest(".py-pay")) return; pyOpen(c.dataset.b); };
    c.onkeydown = (e) => { if (e.key === "Enter" && e.target === c) pyOpen(c.dataset.b); };
  });
  $$("#py-body .py-pay").forEach(b => b.onclick = (e) => { e.stopPropagation(); pyPayForm(b.dataset.b); });
  if (window.fmBillsMount) fmBillsMount(box);   // общие платежи семьи — здесь же (family.js), когда в семье кто-то есть
}
function pyCard(b) {
  const [cls, txt] = pyStatus(b.now, b), l = b.last;
  const sub = l ? [l.reading != null ? `показание ${pyNum(l.reading)}` : "", l.used != null ? `расход ${pyNum(l.used)} ${escH(b.unit || "")}`.trim() : "",
    `последняя ${pyDate(l.date)}`].filter(Boolean).join(" · ") : "оплат ещё нет";
  return `<div class="py-card glass s-${cls || "wait"}" data-b="${escH(b.id)}" tabindex="0" role="button" style="--c: var(--ser-${pySlot(b.id)})" aria-label="${escH(b.name)}: ${escH(txt)}">
    <div class="py-top"><span class="py-ic" aria-hidden="true">${escH(b.icon || PY_KIND_ICON[b.kind] || "🧾")}</span><b>${escH(b.name)}</b>${b.autopay ? '<em class="py-auto" title="Автооплата">авто</em>' : ""}</div>
    <span class="py-st">${escH(txt)}</span><small>${sub}</small>
    ${b.kind === "loan" && b.left != null ? `<small>осталось ${pyMoney(b.left)} из ${pyMoney(b.total)}</small><span class="py-bar"><i style="width:${Math.max(0, Math.min(100, 100 - b.left / (b.total || 1) * 100))}%"></i></span>` : ""}
    <div class="py-foot"><span>${b.year_sum ? pyMoney(b.year_sum) + " за год" : ""}</span>${b.now.s === "paid" ? "" : `<button class="btn small py-pay" data-b="${escH(b.id)}">Записать оплату</button>`}</div></div>`;
}

/* ---------- «Год»: таблица ---------- */
function pyYear(box) {
  const g = PY.grid; if (!g) { box.innerHTML = '<p class="hint">Не получилось собрать таблицу.</p>'; return; }
  const tot = Array(12).fill(0);
  const rows = g.rows.map(r => {
    let sum = 0;
    const cells = r.bill.kind === "yearly" ? [`<td colspan="12" class="py-yc">${pyCell(r.cells[0], r.bill)}</td>`]
      : r.cells.map((c, i) => { if (c.s === "paid" && c.amount) { sum += c.amount; tot[i] += c.amount; } return `<td>${pyCell(c, r.bill, i)}</td>`; });
    if (r.bill.kind === "yearly" && r.cells[0].s === "paid" && r.cells[0].amount) sum += r.cells[0].amount;
    return `<tr><th scope="row"><span class="py-dot" style="--c: var(--ser-${pySlot(r.bill.id)})"></span>${escH(r.bill.icon || "")} ${escH(r.bill.name)}</th>${cells.join("")}<td class="py-tot">${sum ? pyMoney(sum) : ""}</td></tr>`;
  }).join("");
  box.innerHTML = `<div class="py-yhead"><button class="ib" id="py-yp" aria-label="Прошлый год">‹</button><b>${g.year}</b><button class="ib" id="py-yn" aria-label="Следующий год">›</button>
      <span class="py-legend"><i class="s-ok"></i>оплачено <i class="s-warn"></i>не погашено <i class="s-bad"></i>не оплачено в срок <i class="s-soon"></i>скоро срок</span></div>
    <div class="py-tw glass"><table class="py-grid"><thead><tr><th></th>${PY_MON.map(m => `<th>${m}</th>`).join("")}<th class="py-tot">за год</th></tr></thead>
    <tbody>${rows}</tbody><tfoot><tr><th scope="row">Всего</th>${tot.map(v => `<td>${v ? pyMoney(Math.round(v)) : ""}</td>`).join("")}<td class="py-tot">${pyMoney(Math.round(tot.reduce((a, b) => a + b, 0)))}</td></tr>${pyYearSpend(tot)}</tfoot></table></div>`;
  $("#py-yp").onclick = () => { PY.year--; pyRender(); };
  $("#py-yn").onclick = () => { PY.year++; pyRender(); };
  $$("#py-body .py-cell[data-b]").forEach(c => c.onclick = () => pyOpen(c.dataset.b));
}
// под таблицей года — траты по месяцам (валюта — та же, что у «Трат» месяца) и итог «платежи + траты»
function pyYearSpend(tot) {
  const cur = PY.mo && PY.mo.cur, L = (PY.yspend || []).filter(x => x.kind === "expense" && (!cur || pyIn(x, cur)));
  if (!L.length) return "";
  const sp = Array(12).fill(0); L.forEach(x => { sp[+x.date.slice(5, 7) - 1] += pyAmt(x); });
  const all = sp.map((v, i) => v + tot[i]), S = (a) => a.reduce((x, y) => x + y, 0);
  return `<tr class="py-ysp"><th scope="row">Траты</th>${sp.map(v => `<td>${v ? pyMoney(Math.round(v)) : ""}</td>`).join("")}<td class="py-tot">${pyMoney(Math.round(S(sp)))}</td></tr>
    <tr class="py-yall"><th scope="row">Платежи и траты</th>${all.map(v => `<td>${v ? pyMoney(Math.round(v)) : ""}</td>`).join("")}<td class="py-tot">${pyMoney(Math.round(S(all)))}</td></tr>`;
}
function pyCell(c, b, i) {
  const map = { paid: ["ok", "✓"], unpaid: ["warn", "!"], overdue: ["bad", "✕"], missed: ["bad", "✕"], soon: ["soon", "•"] };
  const [cls, mark] = map[c.s] || ["", ""];
  const tip = `${b.name}${i != null ? " · " + PY_MONF[i].toLowerCase() : ""}: ` + ({ paid: "оплачено" + (c.amount != null ? " " + pyMoney(c.amount) : ""), unpaid: "не погашено",
    overdue: "не оплачено, срок прошёл", missed: "оплата не записана", soon: "скоро срок", future: "впереди", before: "платёж ещё не вели" }[c.s] || "без записи")
    + (c.used != null ? `, расход ${pyNum(c.used)}` : "");
  return `<span class="py-cell s-${cls || c.s}" data-b="${escH(b.id)}" title="${escH(tip)}">${mark ? `<i>${mark}</i>` : ""}${c.s === "paid" && c.amount != null ? `<small>${pyMoney(Math.round(c.amount))}</small>` : ""}</span>`;
}

/* ---------- «Аналитика» ---------- */
function pyStats(box) {
  const st = PY.stats; if (!st) { box.innerHTML = '<p class="hint">Не получилось посчитать.</p>'; return; }
  if (!st.total) {
    box.innerHTML = `<div class="py-yhead">${pyYearNav(st)}</div><div class="py-empty glass"><p>За ${st.year} год оплат ещё нет — графики появятся, как только запишете первые.
      Можно перенести историю из старого органайзера — кнопка вверху.</p></div>`;
    pyYearWire(); return;
  }
  const delta = st.total_prev && st.prev_months >= 6 ? (st.total - st.total_prev) / st.total_prev * 100 : null;   // прошлый год неполный — сравнение врёт
  box.innerHTML = `<div class="py-yhead">${pyYearNav(st)}</div>
    <div class="py-an">
      <div class="py-hero glass"><small>Обязательные платежи за ${st.year} год</small><b>${pyMoney(Math.round(st.total))}</b>
        ${delta != null ? `<span class="${delta > 0 ? "up" : "down"}">${delta > 0 ? "▲" : "▼"} ${Math.abs(delta).toFixed(0)}% к ${st.year - 1} (${pyMoney(Math.round(st.total_prev))})</span>` : `<span>в среднем ${pyMoney(Math.round(st.total / Math.max(1, st.months.filter(m => Object.keys(m.by).length).length)))} в месяц</span>`}
        <ol class="py-rank">${st.by_bill.map(x => `<li><span class="py-dot" style="--c: var(--ser-${pySlot(x.id)})"></span>${escH(x.icon || "")} ${escH(x.name)}<b>${pyMoney(Math.round(x.sum))}</b><em>${x.prev && st.prev_months >= 6 ? `${x.sum >= x.prev ? "+" : "−"}${pyMoney(Math.abs(Math.round(x.sum - x.prev)))}` : ""}</em></li>`).join("")}</ol></div>
      <div class="py-chart glass"><h3>На что уходит</h3>${pyDonut(st)}</div>
      <div class="py-chart glass py-wide"><h3>По месяцам</h3>${pyBars(st)}</div>
      ${st.meters.map(pyMeter).join("")}
    </div>`;
  pyYearWire(); pyTips();
}
const pyYearNav = (st) => `<button class="ib" id="py-yp" aria-label="Прошлый год">‹</button><b>${st.year}</b><button class="ib" id="py-yn" aria-label="Следующий год">›</button>`;
function pyYearWire() { $("#py-yp").onclick = () => { PY.year--; pyRender(); }; $("#py-yn").onclick = () => { PY.year++; pyRender(); }; }
function pyDonut(st) {
  const tot = st.by_group.reduce((a, b) => a + b.sum, 0) || 1, R = 70, C = 2 * Math.PI * R;
  let off = 0;
  const groups = (PY.ov.groups || []);
  const arcs = st.by_group.map(g => { const k = groups.indexOf(g.name); const len = g.sum / tot * C, gap = st.by_group.length > 1 ? 3 : 0;
    const s = `<circle r="${R}" cx="90" cy="90" fill="none" stroke="var(--ser-${(k < 0 ? 5 : k) % 8 + 1})" stroke-width="22" stroke-dasharray="${Math.max(0, len - gap)} ${C}" stroke-dashoffset="${-off}" data-tip="${escH(g.name)}: ${pyMoney(Math.round(g.sum))} (${Math.round(g.sum / tot * 100)}%)"/>`;
    off += len; return s; }).join("");
  return `<div class="py-donut"><svg viewBox="0 0 180 180" role="img" aria-label="Доли групп платежей"><g transform="rotate(-90 90 90)">${arcs}</g>
      <text x="90" y="86" text-anchor="middle" class="py-dt">${pyMoney(Math.round(tot))}</text><text x="90" y="106" text-anchor="middle" class="py-ds">за год</text></svg>
    <ul class="py-leg">${st.by_group.map(g => { const k = groups.indexOf(g.name); return `<li><span class="py-dot" style="--c: var(--ser-${(k < 0 ? 5 : k) % 8 + 1})"></span>${escH(g.name)}<b>${Math.round(g.sum / tot * 100)}%</b></li>`; }).join("")}</ul></div>`;
}
function pyBars(st) {
  const ids = st.by_bill.map(x => x.id), max = Math.max(1, ...st.months.map(m => Object.values(m.by).reduce((a, b) => a + b, 0)));
  const W = 1000, H = 220, pad = 34, bw = (W - pad) / 12, step = pyStep(max), top = Math.ceil(max / step) * step;
  let svg = `<svg viewBox="0 0 ${W} ${H + 24}" role="img" aria-label="Платежи по месяцам">`;
  for (let v = 0; v <= top; v += step) { const y = H - v / top * H + 4; svg += `<line x1="${pad}" x2="${W}" y1="${y}" y2="${y}" class="py-gl"/><text x="${pad - 6}" y="${y + 4}" text-anchor="end" class="py-ax">${v >= 1000 ? Math.round(v / 100) / 10 + "к" : v}</text>`; }
  st.months.forEach((m, i) => {
    let y = H + 4; const x = pad + i * bw + bw * .2, w = bw * .6;
    ids.forEach(id => { const v = m.by[id]; if (!v) return; const h = Math.max(2, v / top * H); y -= h;
      const b = st.by_bill.find(z => z.id === id);
      svg += `<rect x="${x}" y="${y + 1}" width="${w}" height="${Math.max(1, h - 2)}" rx="3" fill="var(--ser-${pySlot(id)})" data-tip="${escH(PY_MONF[i])}: ${escH(b ? b.name : "")} — ${pyMoney(v)}"/>`; });
    const sum = Object.values(m.by).reduce((a, b) => a + b, 0);
    svg += `<rect x="${pad + i * bw}" y="0" width="${bw}" height="${H + 4}" fill="transparent" data-tip="${escH(PY_MONF[i])}: всего ${pyMoney(Math.round(sum))}"/>`;
    svg += `<text x="${x + w / 2}" y="${H + 20}" text-anchor="middle" class="py-ax">${PY_MON[i]}</text>`;
  });
  return svg + `</svg><ul class="py-leg py-legh">${st.by_bill.map(x => `<li><span class="py-dot" style="--c: var(--ser-${pySlot(x.id)})"></span>${escH(x.name)}</li>`).join("")}</ul>`;
}
function pyStep(max) { const r = max / 4, p = Math.pow(10, Math.floor(Math.log10(r))); return [1, 2, 2.5, 5, 10].map(k => k * p).find(s => s >= r) || p * 10; }
function pyMeter(m) {
  const pts = m.points.filter(p => p.used != null || p.amount != null).slice(-14);
  if (pts.length < 2) return "";
  const W = 300, H = 110, n = pts.length, bw = W / n;
  const um = Math.max(1, ...pts.map(p => p.used || 0)), rates = pts.map(p => p.rate).filter(r => r != null), rmax = Math.max(...rates, 0) * 1.15 || 1, rmin = rates.length ? Math.min(...rates) * .85 : 0;
  const bars = pts.map((p, i) => p.used == null ? "" : `<rect x="${i * bw + bw * .18}" y="${H - p.used / um * H}" width="${bw * .64}" height="${Math.max(2, p.used / um * H)}" rx="3" fill="var(--ser-${pySlot(m.bill)})" data-tip="${pyDate(p.date)}: расход ${pyNum(p.used)} ${escH(m.unit)}${p.amount ? " · " + pyMoney(p.amount) : ""}"/>`).join("");
  const rp = pts.map((p, i) => p.rate == null ? null : [i * bw + bw / 2, H - (p.rate - rmin) / ((rmax - rmin) || 1) * (H - 10) - 5, p]).filter(Boolean);
  const line = rp.length > 1 ? `<path d="M${rp.map(q => q[0].toFixed(1) + " " + q[1].toFixed(1)).join(" L")}" class="py-ln"/>` + rp.map(q => `<circle cx="${q[0]}" cy="${q[1]}" r="4" class="py-pt" data-tip="${pyDate(q[2].date)}: ${q[2].rate.toLocaleString("ru-RU", { maximumFractionDigits: 4 })} за ${escH(m.unit || "единицу")}"/>`).join("") : "";
  const last = rates.length ? rates[rates.length - 1] : null, first = rates.length ? rates[0] : null;
  const labs = pts.map((p, i) => `<text x="${i * bw + bw / 2}" y="${H + 13}" text-anchor="middle" class="py-ax">${PY_MON[+p.date.slice(5, 7) - 1]}</text>`).join("");
  return `<div class="py-chart glass"><h3>${escH(m.icon || "")} ${escH(m.name)}</h3>
    <small class="py-cap">Расход${m.unit ? ", " + escH(m.unit) : ""}</small><svg viewBox="0 0 ${W} ${H + 16}" class="py-mini" role="img" aria-label="Расход по месяцам">${bars}${labs}</svg>
    ${rp.length > 1 ? `<small class="py-cap">Цена за ${escH(m.unit || "единицу")}${last && first ? ` · ${last >= first ? "выросла" : "снизилась"} на ${Math.abs((last - first) / first * 100).toFixed(0)}%` : ""}</small>
    <svg viewBox="0 0 ${W} ${H + 16}" class="py-mini" role="img" aria-label="Цена за единицу">${line}${labs}</svg>` : ""}</div>`;
}
let pyTipEl = null;
function pyTips() {
  if (!pyTipEl) { pyTipEl = document.createElement("div"); pyTipEl.className = "py-tip"; pyTipEl.hidden = true; document.body.appendChild(pyTipEl); }
  $$("#py-body [data-tip]").forEach(el => {
    el.onmousemove = (e) => { pyTipEl.textContent = el.dataset.tip; pyTipEl.hidden = false; pyTipEl.style.left = Math.min(innerWidth - pyTipEl.offsetWidth - 8, e.clientX + 14) + "px"; pyTipEl.style.top = (e.clientY - 34) + "px"; el.classList.add("hov"); };
    el.onmouseleave = () => { pyTipEl.hidden = true; el.classList.remove("hov"); };
  });
}

/* ---------- панель счёта: история, как платить, настройки ---------- */
async function pyOpen(id, panel) {
  const b = pyBill(id); if (!b) return;
  PY.cur = id; if (panel) PY.panel = panel;
  const pays = await core.call("pay_list", { bill: id }).catch(() => []);
  const d = $("#py-drawer");
  d.innerHTML = `<div class="py-dh"><span class="py-ic big">${escH(b.icon || "🧾")}</span><div><h2>${escH(b.name)}</h2><small>${escH((PY.ov.kinds[b.kind] || {}).title || "")}${b.day ? ` · срок ${b.day}-е${b.kind === "yearly" && b.month ? " " + PY_MONF[b.month - 1].toLowerCase() : ""}` : ""}${b.autopay ? " · автооплата" : ""}</small></div>
      <button class="ib" id="py-dx" aria-label="Закрыть">✕</button></div>
    <div class="py-dtabs" role="tablist">${[["hist", "История"], ["how", "Как платить"], ["set", "Настройки"]].map(([k, n]) => `<button role="tab" data-k="${k}" class="${PY.panel === k ? "on" : ""}">${n}</button>`).join("")}</div>
    <div class="py-dbody">${PY.panel === "hist" ? pyHist(b, pays) : PY.panel === "how" ? pyHow(b) : pySet(b)}</div>`;
  d.hidden = false; requestAnimationFrame(() => d.classList.add("on"));
  $("#py-dx").onclick = pyClose;
  $$("#py-drawer .py-dtabs button").forEach(t => t.onclick = () => { PY.panel = t.dataset.k; pyOpen(id); });
  PY.take = null; d.onpaste = d.ondragover = d.ondragleave = d.ondrop = null;      // принимает только «Как платить» (и окно оплаты)
  pyDrawerWire(b, pays);
}
function pyClose() { PY.take = null; const d = $("#py-drawer"); d.classList.remove("on"); setTimeout(() => { d.hidden = true; }, 200); PY.cur = ""; }
function pyHist(b, pays) {
  const unit = b.unit || "";
  return `<div class="py-dact"><button class="btn primary" id="py-dpay">Записать оплату</button></div>
    ${pays.length ? `<table class="py-hist"><thead><tr><th>Дата</th>${b.kind === "meter" ? "<th>Показание</th><th>Расход</th>" : ""}<th>Сумма</th><th></th></tr></thead><tbody>
    ${pays.map(p => `<tr class="${p.status === "unpaid" ? "unp" : ""}" data-p="${escH(p.id)}"><td>${pyDate(p.date)}${p.note ? `<small>${escH(p.note)}</small>` : ""}</td>
      ${b.kind === "meter" ? `<td>${pyNum(p.reading)}</td><td>${p.used != null ? pyNum(p.used) + " " + escH(unit) : ""}</td>` : ""}
      <td><b>${p.amount != null ? pyMoney(p.amount) : ""}</b>${p.status === "unpaid" ? '<small class="py-unp">не погашено</small>' : ""}</td>
      <td class="py-ra">${(p.att || []).length ? `<button type="button" class="py-clip" data-show="${escH(p.id)}" title="${escH(p.att.map(a => a.name).join(", "))}">📎 ${p.att.length > 1 ? "Чеки · " + p.att.length : "Чек"}</button>` : ""}<button class="ib sm" data-edit="${escH(p.id)}" aria-label="Изменить">✎</button></td></tr>`).join("")}
    </tbody></table>` : `<p class="hint">Оплат ещё нет. Запишите кнопкой выше или голосом: «оплатил ${escH(b.name.toLowerCase())} …».</p>`}`;
}
function pyHow(b) {
  const pics = (b.att || []).filter(a => a.img), files = (b.att || []).filter(a => !a.img);
  return `<label class="py-f"><span>Как платить и реквизиты</span><textarea id="py-how" rows="7" placeholder="Например: ЕРИП → Коммунальные платежи → Газоснабжение → номер абонента 0000000">${escH(b.how || "")}</textarea></label>
    <label class="py-f"><span>Телефоны</span><input id="py-phones" value="${escH(b.phones || "")}" placeholder="для показаний и справок"></label>
    <div class="py-atts">${pics.map(a => `<figure data-a="${escH(a.id)}"><i data-img="${escH(a.path)}"></i><button class="nt-x" title="Убрать">×</button><figcaption>${escH(a.name)}</figcaption></figure>`).join("")}
      ${files.map(a => `<span class="nt-f" data-a="${escH(a.id)}" data-path="${escH(a.path)}">📎 ${escH(a.name)}<button class="nt-x" title="Убрать">×</button></span>`).join("")}</div>
    ${pyDrop("bill")}`;
}
function pySet(b) {
  const kinds = PY.ov.kinds, groups = PY.ov.groups;
  return `<div class="py-form">
    <label class="py-f"><span>Название</span><input id="py-sname" value="${escH(b.name)}" maxlength="60"></label>
    <div class="py-f"><span id="py-sicl">Значок</span>${pyIconRow("py-s", b.icon || "")}</div>
    <label class="py-f"><span>Вид</span><select id="py-skind">${Object.entries(kinds).map(([k, v]) => `<option value="${k}" ${b.kind === k ? "selected" : ""}>${v.title}</option>`).join("")}</select></label>
    <label class="py-f"><span>Группа (для итогов)</span><select id="py-sgroup">${groups.map(g => `<option ${b.group === g ? "selected" : ""}>${g}</option>`).join("")}</select></label>
    <label class="py-f"><span>Срок — число месяца</span><input id="py-sday" type="number" min="1" max="31" value="${b.day || ""}" placeholder="например, 25"></label>
    <label class="py-f py-onlyy" ${b.kind === "yearly" ? "" : "hidden"}><span>Месяц (раз в год)</span><select id="py-smonth"><option value="">—</option>${PY_MONF.map((m, i) => `<option value="${i + 1}" ${b.month === i + 1 ? "selected" : ""}>${m}</option>`).join("")}</select></label>
    <label class="py-f py-onlym" ${b.kind === "meter" ? "" : "hidden"}><span>Единица счётчика</span><input id="py-sunit" value="${escH(b.unit || "")}" placeholder="м³, кВт·ч"></label>
    <label class="py-f"><span>Обычная сумма</span><input id="py-samount" type="number" step="0.01" value="${b.amount ?? ""}" placeholder="подставится в форму оплаты"></label>
    <label class="py-f py-onlyl" ${b.kind === "loan" ? "" : "hidden"}><span>Сумма кредита</span><input id="py-stotal" type="number" step="0.01" value="${b.total ?? ""}"></label>
    <label class="chk"><input type="checkbox" id="py-sauto" ${b.autopay ? "checked" : ""}><span>Автооплата — списывается само (о сроке не напоминать)</span></label>
    <label class="chk"><input type="checkbox" id="py-srem" ${b.remind !== false ? "checked" : ""}><span>Напоминать накануне и в день срока, пока не оплачено</span></label>
    <label class="py-f py-full"><span>Заметка</span><textarea id="py-snote" rows="2">${escH(b.note || "")}</textarea></label>
    <div class="py-dact"><button class="btn primary" id="py-ssave">Сохранить</button><button class="btn" id="py-sarch">${b.archived ? "Вернуть из архива" : "В архив"}</button><button class="btn danger" id="py-sdel">Удалить</button></div></div>`;
}
function pyDrop(target) {
  return `<label class="nt-drop py-drop" data-target="${target}"><input type="file" multiple hidden>
    <svg viewBox="0 0 24 24"><path d="m20.5 11.5-8.6 8.6a5.5 5.5 0 0 1-7.8-7.8l8.6-8.6a3.7 3.7 0 0 1 5.2 5.2l-8.6 8.6a1.8 1.8 0 0 1-2.6-2.6l8-8"/></svg>
    <span><b>${target === "bill" ? "Платёжка, реквизиты, памятка" : "Квитанция или скриншот оплаты"}</b> — вставьте снимок Ctrl+V, перетащите сюда или нажмите</span></label>`;
}
function pyFiles(files) {
  return Promise.all([...files].slice(0, 8).map(f => new Promise((ok) => { const r = new FileReader(); r.onload = () => ok({ name: f.name || "снимок.png", data: r.result }); r.onerror = () => ok(null); r.readAsDataURL(f); })))
    .then(l => l.filter(Boolean));
}
function pyDropWire(el, send) {
  if (!el) return;
  const inp = el.querySelector("input");
  inp.onchange = async () => { send(await pyFiles(inp.files)); inp.value = ""; };
  // бросить можно на всю панель, а не только на пунктир; файла страница не получила — следом его отдаст окно (PY.take)
  const box = el.closest(".py-drawer, .py-mbox") || el;
  PY.take = send;
  box.ondragover = (e) => { e.preventDefault(); if (e.dataTransfer) e.dataTransfer.dropEffect = "copy"; el.classList.add("over"); };
  box.ondragleave = (e) => { if (!box.contains(e.relatedTarget)) el.classList.remove("over"); };
  box.ondrop = async (e) => { e.preventDefault(); el.classList.remove("over"); const fs = [...((e.dataTransfer && e.dataTransfer.files) || [])];
    if (fs.length) { PY.lastDrop = Date.now(); send(await pyFiles(fs)); } };
}
async function pyImgs(root) {
  for (const i of root.querySelectorAll("i[data-img]")) {
    core.call("pay_file", { path: i.dataset.img }).then(r => { i.style.backgroundImage = `url("${r.url}")`; i.onclick = () => pyLight(r.url); }).catch(() => { });
  }
}
/* посмотреть вложения оплаты (№1587, 25.12: «к сумме прикреплён чек, не понимаю, как его просмотреть»): снимок — во весь экран, PDF и другие —
   программой системы; несколько — подряд, стрелками */
async function pyShow(att, n = 0) {
  const a = (att || [])[n]; if (!a) return;
  if (!a.img) { core.call("ws_open", { path: a.path }).catch(e => toast(e.message)); return; }
  try { pyLight((await core.call("pay_file", { path: a.path })).url, att.length > 1 ? () => pyShow(att, (n + 1) % att.length) : null); } catch (e) { toast(e.message); }
}
const pyAttHtml = (l) => (l || []).map((a, i) => `<button type="button" class="nt-f" data-att="${i}" title="Посмотреть">📎 ${escH(a.name)}</button>`).join("");
/* файлы в «Платежи» — любым путём (№1588, 25.12): из буфера, перетаскиванием, кнопкой. На Linux страница сама не всё получает: снимок из буфера
   отдаёт окно (Api.clipboard_image), а перетащенный файл — путём следом за броском (dwNativeDrop). PY.take — кто сейчас принимает */
async function pyPaste(e, send) {
  const cd = e.clipboardData, fs = [...((cd && cd.items) || [])].filter(i => i.kind === "file").map(i => i.getAsFile()).filter(Boolean);
  if (fs.length) { e.preventDefault(); return send(await pyFiles(fs)); }
  if (cd && cd.getData("text")) return;                    // обычный текст — в поле, как всегда
  const a = window.api && window.api(); if (!a || !a.clipboard_image) return;
  e.preventDefault(); let url = "";
  try { url = await a.clipboard_image(); } catch (x) { }
  if (url) send([{ name: "Снимок " + new Date().toLocaleString("ru-RU").replace(/[:.,]/g, "-").replace(/\s+/g, " ") + (/^data:image\/png/.test(url) ? ".png" : ".jpg"), data: url }]);
  else toast("В буфере нет снимка — скопируйте его ещё раз", 3500);
}
(() => {
  const prev = window.dwNativeDrop;
  window.dwNativeDrop = (paths) => {
    const pg = $("#p-pay");
    if (!pg || !pg.classList.contains("cur")) return typeof prev === "function" ? prev(paths) : undefined;
    if (!PY.take || !Array.isArray(paths) || !paths.length || Date.now() - (PY.lastDrop || 0) < 3000) return;
    PY.take(paths.slice(0, 8).map(p => ({ name: p.split(/[\\/]/).pop(), from: p })));
  };
})();
function pyLight(url, next) {
  const o = document.createElement("div"); o.className = "py-light"; o.innerHTML = `<img src="${url}" alt=""><button class="ib" aria-label="Закрыть">✕</button>${next ? '<button class="ib py-next" aria-label="Следующее">›</button>' : ""}`;
  const off = () => { o.remove(); document.removeEventListener("keydown", key, true); };
  const key = (e) => { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); off(); } else if (next && e.key === "ArrowRight") { off(); next(); } };
  o.onclick = off; if (next) o.querySelector(".py-next").onclick = (e) => { e.stopPropagation(); off(); next(); };
  document.addEventListener("keydown", key, true); document.body.appendChild(o);
}
function pyDrawerWire(b, pays) {
  const d = $("#py-drawer");
  if (PY.panel === "hist") {
    $("#py-dpay").onclick = () => pyPayForm(b.id);
    $$("#py-drawer [data-show]").forEach(x => x.onclick = () => { const p = pays.find(z => z.id === x.dataset.show); if (p) pyShow(p.att); });   // №1587
    $$("#py-drawer [data-edit]").forEach(x => x.onclick = () => pyPayForm(b.id, pays.find(p => p.id === x.dataset.edit)));
  } else if (PY.panel === "how") {
    const save = async () => { await core.call("pay_bill_save", { bill: { id: b.id, how: $("#py-how").value, phones: $("#py-phones").value } }).catch(e => toast(e.message)); pyReload(); };
    $("#py-how").onchange = save; $("#py-phones").onchange = save;
    const send = async (files) => { for (const f of files) await core.call("pay_attach", { target: "bill", id: b.id, name: f.name, data: f.data, from: f.from }).catch(e => toast(e.message)); await pyReload(); pyOpen(b.id); };
    pyDropWire(d.querySelector(".py-drop"), send);
    d.onpaste = (e) => pyPaste(e, send);
    $$("#py-drawer .py-atts [data-a] .nt-x").forEach(x => x.onclick = async (e) => { e.stopPropagation(); await core.call("pay_detach", { target: "bill", id: b.id, aid: x.parentNode.dataset.a }); await pyReload(); pyOpen(b.id); });
    $$("#py-drawer .nt-f[data-path]").forEach(x => x.onclick = () => core.call("ws_open", { path: x.dataset.path }).catch(e => toast(e.message)));
    pyImgs(d);
  } else {
    pyIconWire(d, "py-s");
    $("#py-skind").onchange = () => { const k = $("#py-skind").value; $(".py-onlyy").hidden = k !== "yearly"; $(".py-onlym").hidden = k !== "meter"; $(".py-onlyl").hidden = k !== "loan"; };
    $("#py-ssave").onclick = async () => {
      try {
        await core.call("pay_bill_save", { bill: { id: b.id, name: $("#py-sname").value, icon: $("#py-sicon").value, kind: $("#py-skind").value, group: $("#py-sgroup").value,
          day: $("#py-sday").value, month: $("#py-smonth").value, unit: $("#py-sunit").value, amount: $("#py-samount").value, total: $("#py-stotal").value,
          autopay: $("#py-sauto").checked, remind: $("#py-srem").checked, note: $("#py-snote").value } });
        toast("Сохранено"); await pyReload(); pyOpen(b.id);
      } catch (e) { toast(e.message); }
    };
    $("#py-sarch").onclick = async () => { await core.call("pay_bill_save", { bill: { id: b.id, archived: !b.archived } }); pyClose(); pyReload(); };
    $("#py-sdel").onclick = async () => {
      if (!(await ask(`Удалить «${b.name}» вместе со всей историей оплат? Вложения останутся в папке ассистента.`, { yes: "Удалить" }))) return;
      await core.call("pay_bill_delete", { id: b.id }); pyClose(); pyReload();
    };
  }
}
async function pyReload() { PY.ov = await core.call("pay_overview").catch(() => PY.ov); if ($("#p-pay").classList.contains("cur")) pyRender(); }

/* ---------- формы: новый платёж и запись оплаты ---------- */
/* 03.11 (владелец: «нет возможности вставить свою красивую иконку… догадался вставить юникод из Гугла — неудобно, было бы
   удобно, если бы сразу была коллекция»): значок — кнопкой из набора по темам; своё (любой эмодзи) — в поле рядом. */
const PY_ICONS = [
  ["Дом и коммунальные", "🏠 🔥 💡 💧 🌡️ 🗑️ 🛗 🔑 🏢 🏡 🧹 🛠️"],
  ["Связь и подписки", "🌐 📱 📺 ☁️ 🤖 🎬 🎵 🎮 📰 📚 🔒 💻"],
  ["Деньги", "🏦 💳 💰 🪙 📈 🧾 🏛️ 🛡️ ⚖️ 📄"],
  ["Транспорт", "🚗 ⛽ 🅿️ 🚌 🚕 🚲 🛵 ✈️ 🔧"],
  ["Семья и дети", "👶 🧸 🎒 🏫 🎓 🎨 ⚽ 🎹 👵 🎁"],
  ["Здоровье и спорт", "💊 🩺 🦷 🏋️ 🧘 🏊 💆 👓"],
  ["Другое", "🐾 🌿 🛒 ✂️ ⭐ ❤️ 📦 📅 🎉 ⛪"],
];
function pyIconRow(pre, icon) {
  return `<div class="py-icrow"><button type="button" class="py-icbtn" id="${pre}icbtn" aria-haspopup="dialog" aria-expanded="false" title="Выбрать значок">${escH(icon || "✨")}</button>
    <input id="${pre}icon" value="${escH(icon)}" maxlength="8" class="py-icin" placeholder="свой" aria-label="Свой значок — вставьте любой эмодзи" title="Свой значок: вставьте любой эмодзи (на Windows — Win + .)"></div>`;
}
function pyIconWire(root, pre) {
  const btn = root.querySelector(`#${pre}icbtn`), inp = root.querySelector(`#${pre}icon`);
  if (!btn || !inp) return;
  inp.oninput = () => { btn.textContent = inp.value.trim() || "✨"; };
  btn.onclick = (e) => {
    e.stopPropagation();
    const old = root.querySelector(".py-icpop"); if (old) { old.remove(); btn.setAttribute("aria-expanded", "false"); return; }
    const pop = document.createElement("div"); pop.className = "py-icpop"; pop.setAttribute("role", "dialog"); pop.setAttribute("aria-label", "Значки");
    pop.innerHTML = PY_ICONS.map(([t, list]) => `<h4>${t}</h4><div class="py-icgrid">${list.split(" ").map(i => `<button type="button" data-i="${i}"${i === inp.value ? ' class="on"' : ""}>${i}</button>`).join("")}</div>`).join("")
      + `<p>Нет нужного? Вставьте любой эмодзи в поле рядом${navigator.platform.startsWith("Win") ? " (Win + . — панель эмодзи)" : ""}.</p>`;
    btn.parentNode.appendChild(pop); btn.setAttribute("aria-expanded", "true");
    const close = () => { pop.remove(); btn.setAttribute("aria-expanded", "false"); document.removeEventListener("mousedown", out, true); document.removeEventListener("keydown", key, true); };
    const out = (ev) => { if (!pop.contains(ev.target) && ev.target !== btn) close(); };
    const key = (ev) => { if (ev.key === "Escape") { ev.stopPropagation(); close(); btn.focus(); } };
    document.addEventListener("mousedown", out, true); document.addEventListener("keydown", key, true);
    pop.onclick = (ev) => { const b = ev.target.closest("[data-i]"); if (!b) return; inp.value = b.dataset.i; btn.textContent = b.dataset.i; inp.dispatchEvent(new Event("change")); close(); btn.focus(); };
    (pop.querySelector(".on") || pop.querySelector("[data-i]")).focus();
  };
}
function pyModal(html) {
  const o = document.createElement("div"); o.className = "py-modal"; o.innerHTML = `<div class="py-mbox glass" role="dialog" aria-modal="true">${html}</div>`;
  document.body.appendChild(o); requestAnimationFrame(() => o.classList.add("on"));
  const close = () => { o.classList.remove("on"); setTimeout(() => o.remove(), 160); document.removeEventListener("keydown", key); };
  const key = (e) => { if (e.key === "Escape") close(); };
  document.addEventListener("keydown", key);
  o.onmousedown = (e) => { if (e.target === o) close(); };
  return [o, close];
}
function pyBillForm() {
  const kinds = PY.ov ? PY.ov.kinds : {};
  const [o, close] = pyModal(`<h2>Новый платёж</h2>
    <div class="py-namerow"><label class="py-f"><span>Название</span><input id="pb-name" placeholder="Газ, Электричество, Интернет, Кредит…" maxlength="60"></label>
      <div class="py-f"><span>Значок</span>${pyIconRow("pb-", "")}</div></div>
    <div class="py-kinds" role="radiogroup">${Object.entries(kinds).map(([k, v], i) => `<label class="py-kind"><input type="radio" name="pb-kind" value="${k}" ${i === 0 ? "checked" : ""}><b>${v.icon} ${v.title}</b><small>${v.hint}</small></label>`).join("")}</div>
    <div class="py-two"><label class="py-f"><span>Срок — число месяца</span><input id="pb-day" type="number" min="1" max="31" placeholder="25"></label>
      <label class="chk"><input type="checkbox" id="pb-auto"><span>Автооплата</span></label></div>
    <label class="py-f"><span>Как платить (можно потом)</span><textarea id="pb-how" rows="3" placeholder="ЕРИП → … → номер абонента"></textarea></label>
    <div class="py-mact"><button class="btn" id="pb-no">Отмена</button><button class="btn primary" id="pb-ok">Добавить</button></div>`);
  const nm = o.querySelector("#pb-name"); nm.focus(); pyIconWire(o, "pb-");
  nm.oninput = () => { const t = nm.value.toLowerCase(); const k = /газ|свет|электр|вод|тепл/.test(t) ? "meter" : /кредит|рассроч|ипотек/.test(t) ? "loan" : /страхов|налог|техосмотр/.test(t) ? "yearly" : null;
    if (k) o.querySelector(`input[name=pb-kind][value=${k}]`).checked = true; };
  o.querySelector("#pb-no").onclick = close;
  o.querySelector("#pb-ok").onclick = async () => {
    try {
      const b = await core.call("pay_bill_save", { bill: { name: nm.value, kind: o.querySelector("input[name=pb-kind]:checked").value, day: o.querySelector("#pb-day").value,
        autopay: o.querySelector("#pb-auto").checked, how: o.querySelector("#pb-how").value,
        ...(o.querySelector("#pb-icon").value.trim() ? { icon: o.querySelector("#pb-icon").value.trim() } : {}) } });   // не выбран — подберётся по названию
      close(); await pyReload(); pyOpen(b.id, "hist");
    } catch (e) { toast(e.message); }
  };
  o.querySelector(".py-mbox").onkeydown = (e) => { if (e.key === "Enter" && e.target.tagName === "INPUT") o.querySelector("#pb-ok").click(); };
}
function pyPayForm(bid, p) {
  const b = pyBill(bid); if (!b) return;
  const today = new Date(), iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const last = b.last && (!p || b.last.id !== p.id) ? b.last : null, meter = b.kind === "meter";
  const files = [];
  const [o, close] = pyModal(`<h2>${escH(b.icon || "")} ${escH(b.name)} — ${p ? "оплата" : "записать оплату"}</h2>
    <div class="py-two"><label class="py-f"><span>Дата</span><input id="pp-date" type="date" value="${p ? p.date : iso(today)}"></label>
      <label class="py-f"><span>Сумма</span><input id="pp-amount" type="number" step="0.01" inputmode="decimal" value="${p ? p.amount ?? "" : b.amount ?? ""}" placeholder="${last && last.amount ? "в прошлый раз " + pyMoney(last.amount) : ""}"></label></div>
    ${meter ? `<div class="py-two"><label class="py-f"><span>Показание счётчика</span><input id="pp-reading" type="number" step="any" value="${p ? p.reading ?? "" : ""}" placeholder="${last && last.reading != null ? "прошлое " + pyNum(last.reading) : ""}"></label>
      <label class="py-f"><span>Расход${b.unit ? ", " + escH(b.unit) : ""}</span><input id="pp-used" type="number" step="any" value="${p ? p.used ?? "" : ""}" placeholder="посчитается сам"></label></div>
      <p class="hint" id="pp-calc"></p>` : ""}
    <label class="py-f"><span>Заметка</span><input id="pp-note" value="${escH(p ? p.note || "" : "")}" placeholder="автооплата, по квитанции…"></label>
    <label class="chk"><input type="checkbox" id="pp-unpaid" ${p && p.status === "unpaid" ? "checked" : ""}><span>Не погашено (записать, что платёж не прошёл)</span></label>
    ${pyDrop("pay")}<div class="py-atts" id="pp-files"></div>
    <div class="py-mact">${p ? '<button class="btn danger" id="pp-del">Удалить</button><span style="flex:1"></span>' : ""}<button class="btn" id="pp-no">Отмена</button><button class="btn primary" id="pp-ok">${p ? "Сохранить" : "Записать"}</button></div>`);
  const amt = o.querySelector("#pp-amount"); (meter ? o.querySelector("#pp-reading") : amt).focus();
  const calc = () => { if (!meter) return; const r = parseFloat(o.querySelector("#pp-reading").value), prev = last && last.reading;
    const used = !isNaN(r) && prev != null && r >= prev ? r - prev : null, a = parseFloat(amt.value);
    o.querySelector("#pp-calc").textContent = used != null ? `Расход: ${pyNum(used)} ${b.unit || ""}${!isNaN(a) && used ? ` · ${(a / used).toLocaleString("ru-RU", { maximumFractionDigits: 4 })} за ${b.unit || "единицу"}` : ""}` : ""; };
  if (meter) { o.querySelector("#pp-reading").oninput = calc; amt.oninput = calc; calc(); }
  const showFiles = () => { o.querySelector("#pp-files").innerHTML = (p ? pyAttHtml(p.att) : "") + files.map(f => `<span class="nt-f">📎 ${escH(f.name)}</span>`).join("");
    $$("[data-att]", o).forEach(x => x.onclick = () => pyShow(p.att, +x.dataset.att)); };
  const take = (l) => { if (!o.isConnected) return; files.push(...l); showFiles(); };
  pyDropWire(o.querySelector(".py-drop"), take); showFiles();
  o.onpaste = (e) => pyPaste(e, take);
  o.querySelector("#pp-no").onclick = close;
  if (p) o.querySelector("#pp-del").onclick = async () => { if (!(await ask("Удалить эту оплату?", { yes: "Удалить" }))) return; await core.call("pay_delete", { id: p.id }); close(); await pyReload(); if (PY.cur) pyOpen(PY.cur); };
  o.querySelector("#pp-ok").onclick = async () => {
    try {
      const v = (id) => { const x = o.querySelector(id); return x ? x.value : undefined; };
      const r = await core.call("pay_save", { pay: { id: p ? p.id : undefined, bill: b.id, date: v("#pp-date"), amount: v("#pp-amount"), reading: meter ? v("#pp-reading") : undefined,
        used: meter ? v("#pp-used") : undefined, note: v("#pp-note"), status: o.querySelector("#pp-unpaid").checked ? "unpaid" : "paid" } });
      for (const f of files) await core.call("pay_attach", { target: "pay", id: r.id, name: f.name, data: f.data, from: f.from }).catch(e => toast(e.message));
      close(); toast(r.status === "unpaid" ? "Записано: не погашено" : "Оплата записана"); await pyReload(); if (PY.cur) pyOpen(PY.cur);
    } catch (e) { toast(e.message); }
  };
  o.querySelector(".py-mbox").onkeydown = (e) => { if (e.key === "Enter" && e.target.tagName === "INPUT" && e.target.type !== "checkbox") o.querySelector("#pp-ok").click(); };
}

/* ---------- перенос из старого органайзера ---------- */
function pyImport() {
  const [o, close] = pyModal(`<h2>Перенести из органайзера</h2>
    <p class="hint">Вставьте всё, что вели раньше: разделы по платежам, строки «25.01.26 - 27214 (477 куб = 101.87)», реквизиты, телефоны.
      Я разложу это по платежам и месяцам — вы проверите и перенесёте. Ничего не сохранится, пока не нажмёте «Перенести».</p>
    <textarea id="pi-text" rows="10" placeholder="Вставьте текст сюда (Ctrl+V)"></textarea>
    <div class="py-mact"><button class="btn" id="pi-no">Отмена</button><button class="btn" id="pi-ai" title="Для неровных записей — разберёт модель (дольше)">Разобрать с Лирой</button><button class="btn primary" id="pi-go">Разобрать</button></div>
    <div id="pi-prev"></div>`);
  o.querySelector(".py-mbox").classList.add("wide");
  o.querySelector("#pi-text").focus();
  o.querySelector("#pi-no").onclick = close;
  const run = async (ai) => {
    const t = o.querySelector("#pi-text").value.trim(); if (!t) return toast("Сначала вставьте текст");
    const pv = o.querySelector("#pi-prev"); pv.innerHTML = `<p class="hint">${ai ? "Лира читает записи…" : "Разбираю…"}</p>`;
    let r; try { r = await core.call(ai ? "pay_import_ai" : "pay_import_parse", { text: t }); } catch (e) { pv.innerHTML = `<p class="hint">${escH(e.message)}</p>`; return; }
    const items = r.items || [];
    if (!items.length) { pv.innerHTML = '<p class="hint">Не нашла ни одной строки с датой — попробуйте «Разобрать с Лирой».</p>'; return; }
    pv.innerHTML = `<h3>Что получилось — проверьте названия</h3><div class="pi-list">${items.map((it, i) => `<div class="pi-it" data-i="${i}">
        <label class="chk"><input type="checkbox" class="pi-on" checked></label><input class="pi-name" value="${escH(it.name)}" maxlength="40">
        <select class="pi-kind">${Object.entries(PY.ov.kinds).map(([k, v]) => `<option value="${k}" ${it.kind === k ? "selected" : ""}>${v.title}</option>`).join("")}</select>
        <span class="pi-n">${it.pays.length} ${it.pays.length % 10 === 1 && it.pays.length % 100 !== 11 ? "оплата" : it.pays.length % 10 >= 2 && it.pays.length % 10 <= 4 && (it.pays.length % 100 < 10 || it.pays.length % 100 >= 20) ? "оплаты" : "оплат"}${it.pays.length ? ` · ${pyDate(it.pays[0].date)}–${pyDate(it.pays[it.pays.length - 1].date)}` : ""}</span>
        <details><summary>подробно</summary>${it.how ? `<pre>${escH(it.how)}</pre>` : ""}<table class="py-hist">${it.pays.map(p => `<tr><td>${pyDate(p.date)}</td><td>${pyNum(p.reading)}</td><td>${pyNum(p.used)}</td><td><b>${pyMoney(p.amount)}</b></td><td>${escH(p.note || "")}${p.status === "unpaid" ? " · не погашено" : ""}</td></tr>`).join("")}</table></details></div>`).join("")}</div>
      <div class="py-mact"><button class="btn primary" id="pi-apply">Перенести</button></div>`;
    pv.querySelector("#pi-apply").onclick = async () => {
      const use = [...pv.querySelectorAll(".pi-it")].map(el => { const it = items[+el.dataset.i]; return el.querySelector(".pi-on").checked ? Object.assign({}, it, { name: el.querySelector(".pi-name").value, kind: el.querySelector(".pi-kind").value }) : null; }).filter(Boolean);
      try { const res = await core.call("pay_import_apply", { items: use }); close(); toast(`Перенесено: платежей ${res.bills}, оплат ${res.pays}`, 3500); await pyReload(); }
      catch (e) { toast(e.message); }
    };
  };
  o.querySelector("#pi-go").onclick = () => run(false);
  o.querySelector("#pi-ai").onclick = () => run(true);
}

if ($("#p-pay")) {
  $$("#py-tabs button").forEach(b => b.onclick = () => { PY.tab = b.dataset.t; pyTabs(); pyRender(); });
  $("#py-add").onclick = () => pyBillForm();
  $("#py-imp").onclick = pyImport;
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && PY.cur && !document.querySelector(".py-modal")) pyClose(); });
}
core.on("pay_saved", () => { if ($("#p-pay") && $("#p-pay").classList.contains("cur") && !document.querySelector(".py-modal")) pyReload().then(() => { if (PY.cur) pyOpen(PY.cur); }); });
core.on("money_saved", () => { SP.data = null; if ($("#p-pay") && $("#p-pay").classList.contains("cur") && !document.activeElement.closest("#py-mo-add")) pyMoLoad().then(pyRender); });
