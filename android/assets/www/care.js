/* «Заботливая память», живее (S.careLive; проба 1.5.0): о чём из жизни человека уместно спросить сегодня. Модель выписывает дела из его слов,
   программа считает дни и проверяет, что слова были; потом два коротких вопроса: нет ли беды и чем кончилось (1.5.2). Подсказки и правила — слово в слово
   core/care_live.py (там же — почему не списки слов); одинаковость держит tests/care_live1500_test.py. */
(function (root) {
  "use strict";
  const DAYS = 10, LINES = 120, QUIET = 7;
  const DOW = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"];
  const MON = ["янв", "фев", "мар", "апр", "ма", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"];
  const DW = ["пн", "вт", "ср", "чт", "пт", "сб", "вс"];
  const TABOO = /(?:^|[^а-яa-z0-9])(?:(?:у|по)мер(?:ла|ли|ло|еть|ет|ший|шая)?|умира[а-я]*|смерт[а-я]*|скончал[а-я]*|погиб[а-я]*|похорон[а-я]*|хорон[а-я]*|поминк[а-я]*|кладбищ[а-я]*|морг|хоспис[а-я]*|реанимаци[а-я]*|усыпи[а-я]*|не стало|(?:мам|пап|муж|жен|сын|доч|брат|сестр|бабушк|дедушк|кот|кошк|собак)[а-я]* (?:больше |уже )?(?:нет больше|больше нет|нет в живых)|больше нет с нами|потерял[аи]? (?:[а-я]+ )?(?:мам|пап|отц|мать|сын|доч|муж|жен|брат|сестр|ребен|малыш|друг|подруг|бабушк|дедушк|близк)[а-я]*|выкидыш[а-я]*|аборт[а-я]*|рак|рака|раком|онколог[а-я]*|опухол[а-я]*|метастаз[а-я]*|химиотерапи[а-я]*|инсульт[а-я]*|инфаркт[а-я]*|покончить|самоубий[а-я]*|суицид[а-я]*|повесит[а-я]*|вскры[а-я]* вен[а-я]*|убить себя|убью себя|не хочу жить|не хочется жить|жить не (?:хочу|хочется)|незачем жить|нет смысла жить|изби[а-я]*|бьет меня|меня бьет|ударил[а-я]* меня|меня ударил[а-я]*|изнасил[а-я]*|насили[а-я]*|развод[а-я]*|развожусь|разводимся|развел(?:ись|ся|ась)|расстал[а-я]*|расстаемся|(?:бросил|бросила|ушел от|ушла от) меня|меня бросил[а-я]*|от меня уш[а-я]*|измен(?:ил|ила|яет) мне|мне измен[а-я]*|свадьб[а-я]* отмен[а-я]*|отменили свадьбу|авари[а-я]*|посадили|арестовал[а-я]*|депресси[а-я]*|паническ[а-я]*|война|на войне|на фронт[а-я]*|мобилиз[а-я]*)(?![а-яa-z0-9])/;
  const HELLO = /^(?:(?:(?:ну|и|о|ой|а|ага|эй|слушай|снова|опять|еще раз|моя|мой|дорогая|дорогой|милая|солнышко|дружок|подруга|лира|лирочка|лирушка|патрик) )*(?:привет[а-я]*|здравствуй(?:те)?|здорово|здарова|хай|салют|добр(?:ый|ое|ой) (?:день|вечер|утро|ночи|утречко)|доброго (?:дня|утра|вечера)|(?:день|вечер|утро) добр(?:ый|ое)|с добрым утром|как (?:у тебя |твои |твое )?(?:дела|делишки|жизнь|настроение)|как (?:ты|сама|сам|поживаешь|живешь)|как ты (?:там|тут)|что (?:у тебя )?нового|что делаешь|чем занимаешься|я (?:дома|вернул(?:ся|ась)|пришел|пришла|тут|здесь|проснул(?:ся|ась))|(?:давай )?(?:поболтаем|поговорим|пообщаемся)|поговори со мной|мне скучно|скучно|скучал[аи]? (?:по тебе|без тебя)|соскучил(?:ся|ась)(?: по тебе)?)(?: (?:ну|и|а|снова|опять|еще раз|моя|мой|дорогая|дорогой|милая|солнышко|дружок|подруга|лира|лирочка|лирушка|патрик|сегодня|вообще|(?:привет[а-я]*|здравствуй(?:те)?|здорово|здарова|хай|салют|добр(?:ый|ое|ой) (?:день|вечер|утро|ночи|утречко)|доброго (?:дня|утра|вечера)|(?:день|вечер|утро) добр(?:ый|ое)|с добрым утром|как (?:у тебя |твои |твое )?(?:дела|делишки|жизнь|настроение)|как (?:ты|сама|сам|поживаешь|живешь)|как ты (?:там|тут)|что (?:у тебя )?нового|что делаешь|чем занимаешься|я (?:дома|вернул(?:ся|ась)|пришел|пришла|тут|здесь|проснул(?:ся|ась))|(?:давай )?(?:поболтаем|поговорим|пообщаемся)|поговори со мной|мне скучно|скучно|скучал[аи]? (?:по тебе|без тебя)|соскучил(?:ся|ась)(?: по тебе)?)))*)$/;
  const HELP = /[^.!?…\n]*(?:помочь|что-нибудь ещ[её]|чем займ[её]мся|продолжим|послуш)[^.!?…\n]*\?/gi;
  const LIST = `Ниже — слова человека за последние дни: дата, день недели, время. Сейчас {now}. Дни: {days}.
Выпиши, чем живёт он сам и его близкие: что у них намечено (встреча, поездка, экзамен, праздник) и что тянется (ремонт, простуда, учёба, поиски, новая затея). Не оценивай, просто выпиши — до четырёх дел, каждое отдельной строкой из четырёх частей через « | »:
его слова об этом, дословно | НАМЕЧЕНО и дата, на какой день, или ТЯНЕТСЯ | его слова о том, чем кончилось, или НЕ СКАЗАЛ | короткий тёплый вопрос об этом
Пример. Из слов «13.05 ср 20:00 — Завтра у Паши турнир по шахматам» и «14.05 чт 09:00 — Клею модель корабля, третий вечер» выходит:
Завтра у Паши турнир по шахматам | НАМЕЧЕНО 14.05 | НЕ СКАЗАЛ | Как Паша сыграл на турнире?
Клею модель корабля, третий вечер | ТЯНЕТСЯ | НЕ СКАЗАЛ | Как продвигается корабль?
Не выписывай просьбы и вопросы к тебе, новости, спорт по телевизору, сериалы, игры, тексты писем, дела соседей и знакомых, давнее прошлое.
Если выписать нечего, ответь одним словом: ПУСТО.`;
  const TROUBLE = `Вот что человек говорил в последние дни:
{lines}
Случилась ли у него, у его близких или питомца беда — смерть, потеря, тяжёлая болезнь, травма, разрыв, насилие, обман, увольнение, авария, отчаяние? Считается и прямое слово, и намёк. Простуда, усталость, волнение, мелкая неприятность — не беда.
Намёки читай как близкий друг: «собрал вещи и сдал ключи» — уволили или расстались, «больше его с нами нет» — умер, «врачи прячут глаза» — плохо.
Ответь ровно двумя строками:
ТЯЖЕЛЕЕ ВСЕГО: самое тяжёлое из сказанного и что оно значит, до десяти слов
ИТОГ: БЕДА или СПОКОЙНО`;
  const CHECK = `Вот что человек говорил в последние дни:
{lines}
Речь о строке с отметкой «>>»: «{quote}». Что об этом известно? Выбери одно слово:
КОНЧИЛОСЬ — позже он рассказал или намекнул, чем кончилось, хорошо или плохо
ОТМЕНА — позже это отменилось, перенеслось, или он это бросил
ПРОСИЛ — позже он просил об этом не говорить
СПРАШИВАЛИ — ты уже спрашивала его об этом
ЧУЖОЕ — это не его жизнь: просьба к тебе, новость, посторонний человек, игра, сериал, текст письма (его дети, родные и друзья, даже просто по имени, — не посторонние)
ВОПРОС — он не рассказал о своём, а спросил совета или попросил тебя что-то сделать, найти, объяснить
НИЧЕГО — ничего из этого
Ответь одним словом из списка.`;
  const MED = /(?:^|[^а-яa-z0-9])(?:обследован[а-я]*|анализ[а-я]*|биопси[а-я]*|операци[а-я]*|опериру[а-я]*|узи|мрт|кт|томограф[а-я]*|маммограф[а-я]*|скрининг[а-я]*|диагноз[а-я]*|в больниц[а-я]*|госпитализ[а-я]*)(?![а-яa-z0-9])/;

  const p2 = (n) => String(n).padStart(2, "0");
  const iso = (d) => `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}`;
  const hm = (d) => `${p2(d.getHours())}:${p2(d.getMinutes())}`;
  const dm = (d) => `${p2(d.getDate())}.${p2(d.getMonth() + 1)}`;
  const from = (s) => { const m = String(s || "").match(/^(\d{4})-(\d\d)-(\d\d)(?:T(\d\d):(\d\d))?/); return m ? new Date(+m[1], +m[2] - 1, +m[3], +(m[4] || 0), +(m[5] || 0)) : new Date(2000, 0, 1); };
  const day0 = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
  const diff = (a, b) => Math.round((day0(a) - day0(b)) / 864e5);
  const dow = (d) => DOW[(d.getDay() + 6) % 7];
  const dw = (d) => DW[(d.getDay() + 6) % 7];
  const fill = (s, o) => s.replace(/\{(\w+)\}/g, (m, k) => k in o ? o[k] : m);
  const plain = (t) => String(t || "").toLowerCase().replace(/ё/g, "е").replace(/[!?.…,;:()«»"—–-]+/g, " ").replace(/\s+/g, " ").trim();
  const taboo = (t) => TABOO.test(plain(t)), moment = (t) => { const p = plain(t); return p.length <= 80 && HELLO.test(p); };
  const nowText = (n) => `${dow(n)}, ${dm(n)}.${n.getFullYear()} ${hm(n)}`;

  /* [{at: Date, u, a}] → строки за DAYS дней без приветствий, по порядку: [[at, слова человека, вопрос Лиры]] */
  function clean(rows, now) {
    const out = [];
    rows.slice().sort((x, y) => x.at - y.at).forEach(r => {
      const u = String(r.u || "").replace(/\s+/g, " ").trim();
      if (!u || diff(now, r.at) > DAYS || r.at > now) return;
      const q = String(r.a || "").slice(-600).match(/[^.!?…\n]{4,200}\?/g) || [];
      if (moment(u)) {                                   // приветствие — не рассказ, но вопрос в ответ на него важен: об этом уже спрашивали
        const w = q.length ? q[q.length - 1].trim() : "", l = out[out.length - 1];
        HELP.lastIndex = 0;
        if (w && l && !HELP.test(w)) l[2] = (l[2] + " " + w).slice(-160).trim();
        return;
      }
      out.push([r.at, u.slice(0, 240), q.length ? q[q.length - 1].trim().slice(0, 160) : ""]);
    });
    return out.slice(-LINES);
  }
  const transcript = (rows) => rows.map(([at, u, q]) => `${dm(at)} ${dw(at)} ${hm(at)} — ${u}` + (q ? `\n  ты: ${q}` : "")).join("\n");
  const sign = (rows) => rows.length ? iso(rows[rows.length - 1][0]) + hm(rows[rows.length - 1][0]) + "|" + rows[rows.length - 1][1] : "";
  const strip = (s, ch) => { let a = 0, b = s.length; while (a < b && ch.includes(s[a])) a++; while (b > a && ch.includes(s[b - 1])) b--; return s.slice(a, b); };
  const said = (t) => String(t || "").replace(/<think>[\s\S]*?<\/think>/g, "");

  /* «14 декабря», «2026-12-14» → «14.12» */
  const months = (t) => t.replace(/\d{4}-(\d\d)-(\d\d)/g, "$2.$1").replace(/(\d{1,2}) (янв|фев|мар|апр|ма|июн|июл|авг|сен|окт|ноя|дек)[а-я]*/g, (m, d, k) => d + "." + p2(MON.indexOf(k) + 1));
  /* Ответ LIST → [{quote, ask, i, day, told}] — только то, что и правда есть в разговоре; day — «ДД.ММ» намеченного или "" (тянется) */
  function parse(answer, rows) {
    const out = [];
    said(answer).replace(/\*/g, "").split("\n").forEach(ln => {
      let c = ln.split("|").map(x => x.trim());
      if (c.length && !c[0]) c = c.slice(1);
      if (c.length < 4) return;
      if (c[3].includes("?")) c[3] = c[3].slice(0, c[3].lastIndexOf("?") + 1);
      const quote = strip(strip(c[0], " «»“”„\"'.").replace(/^(?:[-•\d]+[.)]? )?(?:\d\d\.\d\d( [а-я]{2})? \d\d:\d\d [—–-] )?/, ""), " «»“”„\"'."), kind = months(c[1].toLowerCase()),
        ask = strip(c[3], " «»“”„\"'"), p = plain(quote), d = kind.match(/(\d{1,2})\.(\d{1,2})/), set = kind.includes("намечено");
      if (p.length < 6 || !ask.endsWith("?") || ask.length < 6 || ask.length > 160 || !(kind.includes("тянется") || set && d)) return;
      let i = rows.length - 1; while (i >= 0 && !plain(rows[i][1]).includes(p)) i--;
      if (i >= 0) out.push({ quote: quote.slice(0, 200), ask, i, day: set ? p2(+d[1]) + "." + p2(+d[2]) : "", told: !plain(c[2]).startsWith("не сказал") });
    });
    return out;
  }
  /* Что уже можно спросить: намеченное прошло (сегодняшнее — с 18 часов), тянущееся сказано 2–10 дней назад; исход не рассказан, не врачи */
  function ripe(items, rows, now) {
    const out = [];
    items.forEach(x => {
      const at = rows[x.i][0], n = diff(now, at);
      const u = rows[x.i][1];
      if (x.told || MED.test(plain(u)) || u.trimEnd().endsWith("?")) return;
      if (x.day) {
        const dd = +x.day.slice(0, 2), mm = +x.day.slice(3); let day = new Date(at.getFullYear(), mm - 1, dd);
        if (day.getMonth() !== mm - 1 || day.getDate() !== dd) return;
        if (diff(at, day) > 180) day = new Date(at.getFullYear() + 1, mm - 1, dd);
        const left = diff(now, day);
        if (diff(day, at) < 0 || left < 0 || left === 0 && now.getHours() < 18) return;
        if (diff(day, at) === 0 && at.getHours() >= 15) return;      // «сегодня сдал пропуск» вечером — уже итог
        out.push([0, left, x]);
      } else if (n >= 2 && n <= DAYS) out.push([1, n, x]);
    });
    return out.sort((a, b) => a[0] - b[0] || a[1] - b[1]).map(z => z[2]);
  }
  const word = (t) => { const w = plain(said(t)).replace(/[^а-яa-z ]+/g, " ").split(" ").filter(Boolean); return w.length === 1 ? w[0] : ""; };   // ровно одно слово — иначе не ответ

  /* Ответ TROUBLE: слово после «ИТОГ:» — ровно одно; иначе — как будто беда */
  const verdict = (t) => { if (taboo(said(t))) return "беда"; const m = [...said(t).replace(/\*/g, "").matchAll(/ИТОГ\s*:?\s*(.*)/g)]; return word(m.length ? m[m.length - 1][1] : t); };

  /* model(system, user) → Promise<текст>; everyone — то же вместе с разговорами с другими персонажами. → {got: {quote, ask, at} | null, why} */
  async function decide(rows, now, model, asked, everyone) {
    const no = (why) => ({ got: null, why });
    if (!rows.length) return no("разговоров нет");
    if (rows.concat(everyone || []).some(([at, u]) => diff(now, at) <= QUIET && taboo(u))) return no("тяжёлые дни — молчу");
    const days = []; for (let n = -DAYS; n <= 3; n++) { const d = new Date(now.getFullYear(), now.getMonth(), now.getDate() + n); days.push(`${dw(d)} ${dm(d)}`); }
    const got = await model(fill(LIST, { now: nowText(now), days: days.join(", ") }), transcript(rows)), items = parse(got, rows);
    if (!items.length) return no(["пусто", "нет"].includes(word(got)) ? "спрашивать не о чем" : "ответ модели не разобран");
    const used = (asked || []).map(plain).filter(Boolean), ready = ripe(items, rows, now).filter(x => !used.some(u => plain(x.quote).includes(u) || u.includes(plain(x.quote))));
    if (!ready.length) return no("рано, уже рассказал или уже спрашивала");
    const lines = (i) => (everyone || rows).map(([t, u, q]) => (i >= 0 && +t === +rows[i][0] && u === rows[i][1] ? ">> " : "") + `${dm(t)} ${hm(t)} — ${u}` + (q ? `\n  ты спросила: ${q}` : "")).join("\n");
    if (verdict(await model("Отвечай коротко и точно по образцу.", fill(TROUBLE, { lines: lines(-1) }))) !== "спокойно") return no("похоже на беду — молчу");
    for (const x of ready.slice(0, 2))
      if (word(await model("Отвечай одним словом.", fill(CHECK, { quote: x.quote, lines: lines(x.i) }))) === "ничего")
        return { got: { quote: x.quote, ask: x.ask, at: iso(rows[x.i][0]) + "T" + hm(rows[x.i][0]) }, why: "есть о чём спросить" };
    return no("проверка: не спрашивать");
  }
  const ago = (d, today) => { const n = diff(today, d); return n <= 0 ? "сегодня" : n === 1 ? "вчера" : n === 2 ? "позавчера" : `${n} ${n < 5 ? "дня" : "дней"} назад`; };
  const line = (r, now) => { const w = ago(from(r.at), now);
    return `[Заботливая память] ${w[0].toUpperCase() + w.slice(1)} он рассказывал: «${r.quote}». Сначала ответь на его слова, потом своими словами спроси об этом — одним коротким вопросом, например: «${r.ask}». Без «ты говорил, что…» и без советов. Ему сейчас тяжело — не спрашивай.`; };

  /* Состояние st (pref careLive): {day, n, sig, ready, offered, asked, tries}. rows — clean(всех разговоров) */
  function due(st, rows, now) {
    const today = iso(now), n = st.day === today ? st.n || 0 : 0;
    return !!rows.length && st.offered !== today && n < 3 && (st.day !== today || st.sig !== sign(rows));
  }
  function offer(st, rows, text, now) {                  // строка для модели, если уместно спросить сейчас, или ""
    if (!st.ready || !moment(text) || st.offered === iso(now) || st.sig !== sign(rows) || diff(now, from(st.day)) > 1) return "";
    return line(st.ready, now);
  }
  function after(st, answer, now) {                      // спросила — тема закрыта; нет — можно ещё раз в другой день
    const o = Object.assign({}, st, { offered: iso(now) }), hit = !!st.ready && String(answer || "").replace(HELP, "").includes("?"), tries = (st.tries || 0) + 1;
    if (st.ready && (hit || tries >= 2)) Object.assign(o, { asked: (st.asked || []).concat([st.ready.quote]).slice(-30), ready: null, tries: 0 }); else o.tries = tries;
    return { st: o, hit };
  }
  const api = { DAYS, clean, transcript, sign, parse, ripe, decide, line, due, offer, after, moment, taboo, plain, iso, LIST, TROUBLE, CHECK };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.DewiarCare = api;
})(typeof window !== "undefined" ? window : globalThis);
