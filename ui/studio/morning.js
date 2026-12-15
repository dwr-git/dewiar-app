/* «Утро с Лирой» на главной студии (0.57; core/morning.py). С 4 до 13 часов — над карточками «Сегодня»: погода
   крупно, и по строке на каждое, что ждёт: встречи и дела, сотрудники, клиенты, почта от людей, задачи. Строка ведёт
   в свой раздел. «Расскажи утро» — та же сводка голосом (job_run brief); «Каждое утро в …» — дело по расписанию
   (job_add, preset brief — та же карточка, что в «Делах по расписанию»); «Свернуть до завтра» (строкой с погодой, «Развернуть» рядом). Нет города — поле
   «Город для погоды». Данные — morning_get (погода и почта из кэша ядра, 20 минут). */
let MN = null, MN_BUSY = false;
const MN_SKY = [[/гроз/, "storm"], [/снег|крупа/, "snow"], [/дожд|ливн|морос/, "rain"], [/туман|изморозь/, "fog"], [/пасмур|облач/, "cloud"], [/ясно/, "sun"]];
const MN_ICON = {
  sun: '<circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.2M12 19.3v2.2M4.6 4.6l1.6 1.6M17.8 17.8l1.6 1.6M2.5 12h2.2M19.3 12h2.2M4.6 19.4l1.6-1.6M17.8 6.2l1.6-1.6"/>',
  cloud: '<path d="M7 18.5a4.5 4.5 0 0 1-.6-9A6 6 0 0 1 18 10.5a4 4 0 0 1-.5 8H7z"/>',
  rain: '<path d="M7 15.5a4.5 4.5 0 0 1-.6-9A6 6 0 0 1 18 7.5a4 4 0 0 1-.5 8H7z"/><path d="M8.5 18.5l-1 2M12.5 18.5l-1 2M16.5 18.5l-1 2"/>',
  snow: '<path d="M7 15.5a4.5 4.5 0 0 1-.6-9A6 6 0 0 1 18 7.5a4 4 0 0 1-.5 8H7z"/><path d="M8 19.5h.01M12 20.5h.01M16 19.5h.01"/>',
  storm: '<path d="M7 15.5a4.5 4.5 0 0 1-.6-9A6 6 0 0 1 18 7.5a4 4 0 0 1-.5 8H7z"/><path d="M12.5 14l-2 3.5h3l-2 3.5"/>',
  fog: '<path d="M4 9h16M3 13h18M5 17h14"/>',
};
const MN_ROW = {
  today: ['<rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/>', "calendar"],
  team: ['<rect x="3" y="7.5" width="18" height="12.5" rx="2.5"/><path d="M8.5 7.5V6a2 2 0 0 1 2-2h3a2 2 0 0 1 2 2v1.5M3 12.5h18"/>', "team"],
  clients: ['<circle cx="9" cy="8.5" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 7M21.5 20a6.5 6.5 0 0 0-4-6"/>', "clients"],
  mail: ['<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M3.5 6.5l8.5 6.5 8.5-6.5"/>', "mail"],
  tasks: ['<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>', "tasks"],
};
const mnE = (s) => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const mnDay = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
// «смени город для погоды» голосом вне утра — карточку показываем ради поиска города (window.MN_FORCE, studioGo("wxcity"))
const mnTime = () => { const h = new Date().getHours(); return window.MN_FORCE || (h >= 4 && h < 13); };
const mnN = (n, one, few, many) => { const a = n % 10, b = n % 100; return `${n} ${a === 1 && b !== 11 ? one : a >= 2 && a <= 4 && (b < 12 || b > 14) ? few : many}`; };

/* «с Лирой», «с Патриком», «с Эвой» — имя в творительном падеже */
function mnWith(n) {
  n = String(n || "Лира");
  if (/[жшчщц]а$/i.test(n)) return n.slice(0, -1) + "ей";
  if (/а$/i.test(n)) return n.slice(0, -1) + "ой";
  if (/я$/i.test(n)) return n.slice(0, -1) + "ей";
  if (/[йь]$/i.test(n)) return n.slice(0, -1) + "ем";
  return /[бвгджзклмнпрстфхцчшщ]$/i.test(n) ? n + "ом" : n;
}
async function mnLoad(fresh) {
  const box = $("#hm-morning"); if (!box) return;
  if (!mnTime()) { box.hidden = true; return; }
  try { MN = await core.call("morning_get", fresh ? { fresh: true } : {}); } catch (e) { MN = null; }
  mnRender();
}
function mnRows(d) {
  const rows = [], t = d.today || {};
  const meet = t.meet || [], todo = t.todo || [];
  if (meet.length || todo.length) {
    // 29.10 (владелец: главная «неаккуратная»): не только первое — до трёх ближайших строкой каждое, остальное — «и ещё N»
    const all = meet.concat(todo), lines = all.slice(0, 3).map(x => `${x.time ? x.time + " — " : ""}${x.title}`);
    if (all.length > 3) lines.push(`и ещё ${all.length - 3}`);
    rows.push(["today", meet.length ? mnN(meet.length, "встреча", "встречи", "встреч") + (todo.length ? ", " + mnN(todo.length, "дело", "дела", "дел") : "") : mnN(todo.length, "дело", "дела", "дел"),
      lines]);
  } else rows.push(["today", "День свободен", "встреч и дел на сегодня нет"]);
  const tm = d.team;
  if (tm && (tm.late.length || tm.check.length || tm.msgs.length)) {
    const b = [tm.late.length ? `${tm.late.length} просрочено` : "", tm.check.length ? `${tm.check.length} ждёт проверки` : "", tm.msgs.length ? mnN(tm.msgs.length, "сообщение", "сообщения", "сообщений") : ""].filter(Boolean).join(" · ");
    const x = tm.check[0] || tm.late[0];
    rows.push(["team", "Сотрудники: " + b, x ? `${x.name} — «${x.title}»` : `${tm.msgs[0].name}: ${tm.msgs[0].t}`]);
  }
  const c = d.clients;
  if (c && (c.over.length || c.today.length)) { const x = c.over[0] || c.today[0]; rows.push(["clients", c.over.length ? `Клиенты ждут: ${c.over.length}` : `Клиенты сегодня: ${c.today.length}`, `${x.name} — ${x.what}`]); }
  if (c && (c.owed || []).length) rows.push(["clients", `Должны, срок прошёл: ${c.owed.length}`, `${c.owed[0].name} — ${c.owed[0].what}`]);
  const m = d.mail;
  if (m && m.unread) rows.push(["mail", `Почта: ${m.unread}${m.more ? "+" : ""} ${mnN(m.unread, "новое", "новых", "новых").split(" ")[1]}`,
    m.people.length ? `${m.people[0].from} — «${m.people[0].subject}»${m.people.length > 1 ? ` и ещё ${m.people.length - 1} от людей` : ""}` : "только рассылки"]);
  const k = d.tasks;
  if (k && k.wait.length) rows.push(["tasks", "Задача ждёт ответа", `«${k.wait[0].title}»`]);
  else if (k && k.done.length) rows.push(["tasks", `Готово за ночь: ${k.done.length}`, k.done.map(x => `«${x}»`).join(", ")]);
  return rows;
}
/* Идея №142 (05.11): «если не указано место — брать моё местоположение из Памяти». Города в «Утре» нет, а в памяти
   есть («живу в Балашове») — погода по нему (morning.py, city_mem) и под ней «из памяти · Запомнить»: нажали — это город
   «Утра» (morning_set), и спрашивать больше не будем. */
const mnSg = (t) => (t > 0 ? "+" : "") + t;
function mnWeather(d) {
  const w = d.weather, mem = !d.city && !!d.city_mem && !!w;
  if (!d.city && !mem) return `<div class="mn-w mn-city"><b>Погода</b><p>Скажите, где вы, — и утром я буду говорить погоду.</p>`
    + `<div class="mn-cin"><input id="mn-city" type="text" placeholder="Ваш город" maxlength="60" aria-label="Город для погоды" autocomplete="off"><button class="btn small primary" id="mn-cgo">Готово</button></div>`
    + `<div class="mn-cres" id="mn-cres" role="listbox" aria-label="Найденные города"></div></div>`;
  if (!w) return `<div class="mn-w"><b class="mn-t">—</b><p>${mnE(d.city)}: прогноз сейчас не получить</p><button class="lnk" id="mn-cedit">Другой город</button></div>`;
  const sky = (MN_SKY.find(([rx]) => rx.test(w.sky_day || w.sky)) || [0, "cloud"])[1];
  return `<div class="mn-w sky-${sky}"><svg class="mn-sky" viewBox="0 0 24 24" aria-hidden="true">${MN_ICON[sky]}</svg>`
    // 15.12: два сервиса погоды сильно расходятся — оба числа, а не одно «точное»
    + (w.alt != null ? `<b class="mn-t mn-t2" title="Open-Meteo и MET Norway расходятся">${mnSg(Math.min(w.now, w.alt))}…${mnSg(Math.max(w.now, w.alt))}°</b><p class="mn-sk">${mnE(w.sky)} · сервисы расходятся</p>`
      : `<b class="mn-t">${w.now > 0 ? "+" : ""}${w.now}°</b><p class="mn-sk">${mnE(w.sky)}</p>`)
    + (w.min != null ? `<p>днём ${w.min > 0 ? "+" : ""}${w.min}…${w.max > 0 ? "+" : ""}${w.max}°${w.rain != null && w.rain >= 30 ? `, осадки ${w.rain}%` : ""}</p>` : "")
    + (mem ? `<p class="mn-memrow"><button class="lnk mn-cname" id="mn-cedit" title="Другой город">${mnE(w.city)}</button><span>· из памяти</span></p>`
        + `<button class="mn-csave" id="mn-csave" title="Сделать «${mnE(w.city)}» городом для погоды и «Утра» — больше не спрашивать">Запомнить город</button>`
      : `<button class="lnk mn-cname" id="mn-cedit" title="${mnE(w.label || w.place || w.city)} — сменить город">${mnE(w.city)}</button>`) + `</div>`;
}
/* Куда ведёт строка «Утра». №467 (01.11, ПК 0.71): «на „Главной“ при нажатии на „Почта“ открывается страница
   настроек, а не список писем» — строка «Почта: N новых» вела в «Подключение». Теперь почта подключена — к письмам
   здесь же, на «Главной» (карточка #hm-mail, home.js), со свежей проверкой; не подключена — к её настройке. */
function mnGo(p) {
  const go = (x) => (typeof hmGo === "function" ? hmGo(x) : $(`nav button[data-p="${x}"]`).click());
  if (p !== "mail") return go(p);
  const box = $("#hm-mail");
  if (box && !box.hidden && typeof hmMailLoad === "function") {
    box.scrollIntoView({ block: "start", behavior: "smooth" });
    box.classList.toggle("hl", false); void box.offsetWidth; box.classList.toggle("hl", true);   // мягкая подсветка: вот письма
    hmMailLoad(true);
    return;
  }
  go("connect");
  setTimeout(() => { const b = $("#mail-box"); if (b) b.scrollIntoView({ block: "center", behavior: "smooth" }); }, 250);
}
function mnRender() {
  const box = $("#hm-morning"); if (!box) return;
  const d = MN;
  if (!d || !mnTime()) { box.hidden = true; return; }
  const nm = typeof hmWho === "function" ? hmWho("") : "Лира", who = mnWith(nm === "Ассистент" ? "Лира" : nm);
  // 13.11 (владелец: «закрыл погоду, думал свернётся — а она исчезла, и не знаю, как включить обратно»): × теперь
  // сворачивает «Утро» в строку до завтра — погода видна, «Развернуть» — рядом
  if ((d.settings || {}).hide === mnDay()) {
    const w = d.weather, sky = w ? (MN_SKY.find(([rx]) => rx.test(w.sky_day || w.sky)) || [0, "cloud"])[1] : "cloud";
    box.hidden = false;
    box.innerHTML = `<button class="mn-fold" id="mn-open" title="${mnE(window.t("home.mn.open"))}"><svg viewBox="0 0 24 24" aria-hidden="true">${MN_ICON[sky]}</svg>`
      + `<b>${mnE(window.t("home.mn.title", { who }))}</b>${w ? `<span>${w.now > 0 ? "+" : ""}${w.now}° · ${mnE(w.sky)}</span>` : ""}<em>${mnE(window.t("home.mn.open"))}</em></button>`;
    $("#mn-open").onclick = () => core.call("morning_set", { hide: "" }).then(r => { MN = r; mnRender(); }).catch(e => toast(e.message));
    return;
  }
  const daily = d.daily;
  box.hidden = false;
  box.innerHTML = `<div class="mn-head"><h2>Утро с ${mnE(who)}</h2><button class="mn-x" id="mn-hide" title="${mnE(window.t("home.mn.fold"))}" aria-label="${mnE(window.t("home.mn.fold"))}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 15l6-6 6 6"/></svg></button></div>`
    + `<div class="mn-grid">${mnWeather(d)}<ul class="mn-rows">${mnRows(d).map(([k, b, s]) => `<li><button data-mgo="${MN_ROW[k][1]}"><svg viewBox="0 0 24 24" aria-hidden="true">${MN_ROW[k][0]}</svg><span><b>${mnE(b)}</b>${(Array.isArray(s) ? s : [s]).map(x => `<small title="${mnE(x)}">${mnE(x)}</small>`).join("")}</span></button></li>`).join("")}</ul></div>`
    + `<div class="mn-foot"><button class="btn primary" id="mn-say">Расскажи утро</button>`
    + `<label class="mn-daily"><span class="tg"><input type="checkbox" id="mn-dly"${daily ? " checked" : ""}><i></i></span>Каждое утро в <input type="text" id="mn-at" value="${mnE(daily ? daily.at_hm : "08:00")}" maxlength="5" inputmode="numeric" aria-label="Время сводки"> голосом</label>`
    + (!d.mail_on ? `<button class="lnk mn-mail" data-mgo="connect">Подключить почту — скажу о важных письмах</button>` : "") + `</div>`;
  $$("#hm-morning [data-mgo]").forEach(b => b.onclick = () => mnGo(b.dataset.mgo));
  $("#mn-hide").onclick = () => core.call("morning_set", { hide: mnDay() }).then(r => { MN = r; mnRender(); toast(window.t("home.mn.folded")); }).catch(e => toast(e.message));
  $("#mn-say").onclick = () => { if (MN_BUSY) return; MN_BUSY = true; setTimeout(() => { MN_BUSY = false; }, 4000);
    core.call("job_run", { task: "Утренняя сводка", brief: true, deliver: "voice" }).then(() => toast("Рассказываю…")).catch(e => toast(e.message)); };
  const cgo = $("#mn-cgo"); if (cgo) { const go = () => { const c = $("#mn-city").value.trim(); if (!c) return $("#mn-city").focus(); cgo.disabled = true;
    core.call("morning_set", { city: c }).then(r => { MN = r; mnRender(); if (!r.weather) toast(`«${c}» — прогноз не нашёлся, проверьте название`, 3500); }).catch(e => { cgo.disabled = false; toast(e.message); }); };
    cgo.onclick = go; $("#mn-city").onkeydown = (e) => { if (e.key === "Enter") go(); };
    // 15.12 (человек из Сибири: прогноз «как будто совсем не тот регион»): город — из списка с областью и страной;
    // выбран — прогноз по его координатам (morning.place), тёзки больше не путаются
    let tmr = 0;
    $("#mn-city").oninput = () => {
      clearTimeout(tmr); const v = $("#mn-city").value.trim(), box = $("#mn-cres"); if (!box) return;
      if (v.length < 2) { box.innerHTML = ""; return; }
      tmr = setTimeout(() => core.call("weather_search", { q: v }).then(r => {
        if ($("#mn-city").value.trim() !== v) return;
        const items = r.items || [];
        box.innerHTML = items.map((p, i) => `<button class="mn-cit" type="button" role="option" data-i="${i}">${mnE(p.label)}</button>`).join("")
          || `<p class="hint">Такого города не нашлось — проверьте название.</p>`;
        box.querySelectorAll(".mn-cit").forEach(b => b.onclick = () => {
          const p = items[+b.dataset.i]; if (!p) return; box.innerHTML = "";
          core.call("morning_set", { place: p }).then(x => { MN = x; mnRender(); toast(`Погода — для: ${p.label}`); }).catch(e => toast(e.message));
        });
      }).catch(() => { box.innerHTML = `<p class="hint">Поиск города сейчас не работает — проверьте интернет.</p>`; }), 350);
    }; }
  const cs = $("#mn-csave"); if (cs) cs.onclick = () => { cs.disabled = true; const c = (d.weather && (d.weather.place || d.weather.city)) || d.city_mem;
    core.call("morning_set", { city: c }).then(r => { MN = r; mnRender(); toast(`Запомнила: ${d.weather.city} — для погоды и «Утра»`); }).catch(e => { cs.disabled = false; toast(e.message); }); };
  const ce = $("#mn-cedit"); if (ce) ce.onclick = () => { MN = Object.assign({}, MN, { city: "", city_mem: "", weather: null }); mnRender(); const i = $("#mn-city"); if (i) { i.value = (d.settings || {}).city || ""; i.focus(); } };
  const dl = $("#mn-dly"), at = $("#mn-at");
  const setDaily = async () => {
    try {
      if (MN.daily) await core.call("reminder_cancel", { id: MN.daily.id });
      if (dl.checked) {
        const m = at.value.trim().replace(/[.\-\s]/, ":").match(/^(\d{1,2})(?::(\d{2}))?$/);
        if (!m || +m[1] > 23 || +(m[2] || 0) > 59) { at.focus(); dl.checked = false; return toast("Время — например 8:00"); }
        const hm = `${m[1].padStart(2, "0")}:${m[2] || "00"}`;
        await core.call("job_add", { phrase: `каждый день в ${hm} делай утренняя сводка`, task: "Утренняя сводка", deliver: "voice", brief: true, preset: "brief" });
        toast(`Каждое утро в ${hm} — расскажу голосом`);
      } else toast("Утренняя сводка по расписанию выключена");
      MN = await core.call("morning_get"); mnRender();
    } catch (e) { toast(e.message); }
  };
  dl.onchange = setDaily; at.onchange = () => { if (dl.checked) setDaily(); };
}
