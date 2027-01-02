//@ Телефон и веб-версия, часть 11: быстрые команды без модели, границы помощника, экзамен телефона.
//@ Собирается в android/assets/www/app.js (tools/app_join.py) — порядок частей = порядок исполнения; шапка «//@» в app.js не попадает.
/* ---------- быстрые команды без модели (работают и без интернета) ---------- */
/* -> {say, card?, silent? (не озвучивать), switchTo?/question? (передать другому персонажу)} или null — тогда решает модель.
   Фразы — только целиком (^…$): похожая, но длиннее просьба уходит модели, а не исполняется наполовину. */
/* «стоп» ослышан: «Ctop.», «Сстоп», «Стоб», «Паузу» (отзыв 11.10) — то же, что stop_word на компьютере (engine_base.py):
   латиница — по виду (C→С, p→р) и по звуку (p→п), затем близость к стоп-словам не меньше 0,8 по числу правок */
const STOP_CORE = ["стоп", "пауза", "хватит", "замолчи", "помолчи", "прекрати", "остановись"];
const STOP_EXACT = new Set([...STOP_CORE, "стой", "тихо", "отмена", "стопэ", "стоб", "stop", "достаточно", "замолкни", "перестань", "отбой"]);
const STOP_FILL = new Set(["ну", "а", "все", "уже", "пожалуйста", "давай", "же", "так", "ладно", "хорошо", "окей", "ок"]);
const LAT_LOOK = { a: "а", c: "с", e: "е", o: "о", p: "р", x: "х", y: "у", k: "к", t: "т", m: "м", h: "н", b: "в" };
const LAT_PHON = { a: "а", b: "б", c: "с", d: "д", e: "е", f: "ф", g: "г", h: "х", i: "и", k: "к", l: "л", m: "м", n: "н", o: "о", p: "п", r: "р", s: "с", t: "т", u: "у", v: "в", y: "ы", z: "з" };
function wordSimilar(a, b) {
  let prev = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const cur = [i];
    for (let j = 1; j <= b.length; j++) cur.push(Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] !== b[j - 1] ? 1 : 0)));
    prev = cur;
  }
  return 1 - prev[b.length] / Math.max(a.length, b.length, 1);
}
function stopWord(w) {
  w = String(w || "").toLowerCase().replace(/ё/g, "е");
  if (STOP_EXACT.has(w)) return w === "stop" || w === "стоб" || w === "стопэ" ? "стоп" : w;
  const c = [w];
  if (/[a-z]/.test(w)) c.push(w.replace(/[a-z]/g, (x) => LAT_LOOK[x] || x), w.replace(/[a-z]/g, (x) => LAT_PHON[x] || x));
  for (const x of c) if (STOP_EXACT.has(x)) return x;
  for (const x of c) {
    if (x.length < 4 || /[a-z]/.test(x)) continue;
    let best = null, r = 0;
    for (const s of STOP_CORE) { const k = wordSimilar(x, s); if (k > r) { r = k; best = s; } }
    if (r >= 0.8) return best;
  }
  return null;
}
/* фраза целиком — «стоп» (с вежливыми словами): → стоп-слово, иначе null */
function stopPhrase(t) {
  const ws = String(t || "").toLowerCase().replace(/[^\p{L}\s]/gu, " ").split(/\s+/).filter(Boolean);
  if (!ws.length || ws.length > 4) return null;
  let hit = null;
  for (const w of ws) { if (STOP_FILL.has(w.replace(/ё/g, "е"))) continue; const s = stopWord(w); if (!s) return null; hit = hit || s; }
  return hit;
}

/* «запиши на послезавтра в 12 к Юле на массаж» — дело со временем в «Делах», а не событие календаря и не заметка (экзамен
   25.10: модель спрашивала «записать в календарь?»). Как APPT_RX в core/engine_answer.py. t — уже в нижнем регистре. */
// «запиши в среду в 9 …» — как на компьютере (answer_rules.APPT_RX принимает «в»; ревью 1.1.62); «запиши задачу / в задачи …» — ниже, taskAsRemind
const APPT_RX = /^(?:запиши|запишите|записать|занеси|внеси|поставь|добавь)\s+(?:мне\s+|меня\s+)?(?:в\s+(?:дела|планы|список\s+дел)\s+)?((?:на\s+|во?\s+(?=[а-я]))?(?:сегодня|завтра|послезавтра|понедельник|вторник|сред[уа]|четверг|пятниц[уа]|суббот[уа]|воскресенье|\d{1,2}(?:\s+[а-я]+|\.\d{1,2}))(?![а-я]).*)$/;
const APPT_TIME_RX = /(?:^|\s)в\s+\d{1,2}(?:[:.]\d\d)?(?!\d)|\d{1,2}:\d\d|утр|вечер|дн[её]м|в\s+обед/;
function apptQuick(t) {
  const m = APPT_RX.exec(t); if (!m || !APPT_TIME_RX.test(m[1])) return null;
  const w = parseWhen(m[1].replace(/^на\s+/, "")); if (!w || w.repeat) return null;
  const what = remindWhat(w.rest); if (!what) return null;
  const x = addAlarm(what[0].toUpperCase() + what.slice(1), w.at, "reminder", "");
  return { say: `В делах: ${whenText(w.at)} — ${what}.`, card: alarmCard(x) };
}
/* «обновись», «проверь обновления» (№519, №528): фраза без запятых, вежливых слов и обращения — к виду для UPD_DO_RX/UPD_ASK_RX */
function updPhrase(t) {
  let u = String(t || "").toLowerCase().replace(/ё/g, "е").replace(/[,.!?;:«»"]+/g, " ").replace(/\s+[—–-]\s+/g, " ").replace(/\s+/g, " ").trim();
  for (let i = 0; i < 3; i++) u = u.replace(/^(?:пожалуйста|давай|давайте|ну|слушай|скажи|а|так|сейчас|лира|эй)\s+/, "").replace(/\s+(?:пожалуйста|сейчас|сама|сам|уже|а|ну)$/, "");
  return u;
}
const UPD_TAIL = "(?:\\s+(?:до|на)\\s+(?:самой\\s+)?(?:последн|нов|свеж|актуальн)[а-я]*(?:\\s+верси[июя])?)?";
const UPD_WHO = "(?:себя|приложение|программу|dewiar|девиар|лиру)";
// просят обновиться — скачать и поставить
const UPD_DO_RX = new RegExp("^(?:обнови(?:сь|тесь)|обновляйся|обнови\\s+" + UPD_WHO + "|(?:давай(?:те)?\\s+)?обновимся"
  + "|(?:установи|поставь|скачай|загрузи)\\s+(?:обновлени[ея]|(?:нов|последн|свеж)(?:ую|юю)\\s+версию))" + UPD_TAIL + "$");
// спрашивают о версии — проверить и сказать (без скачивания)
const UPD_ASK_RX = new RegExp("^(?:обновить?\\s+" + UPD_WHO
  + "|проверь(?:те)?\\s+(?:(?:есть\\s+ли|не\\s+вышл[аои]\\s+ли|вышл[аои]\\s+ли)\\s+)?(?:наличие\\s+)?(?:обновлени[еяй]|нов(?:ая|ую|ые|ых)\\s+верси[июйя]|верси[юя])"
  + "|(?:у\\s+тебя|ты|у\\s+нас|у\\s+меня)\\s+(?:сейчас\\s+)?(?:на\\s+)?(?:сам(?:ая|ой)\\s+)?(?:последн|актуальн|свеж|нов)[а-я]*\\s+верси[яи](?:\\s+(?:приложения|программы|dewiar|девиар))?"
  + "|как(?:ая|ой)\\s+(?:у\\s+тебя\\s+|сейчас\\s+|у\\s+приложения\\s+)?верси[яи](?:\\s+(?:у\\s+тебя|приложения|программы|dewiar|девиар|стоит))?"
  + "|ты\\s+обновлен[аы]?"
  + "|(?:есть\\s+(?:ли\\s+)?|вышл[аои]\\s+(?:ли\\s+)?|не\\s+вышл[аои]\\s+ли\\s+)?(?:нов(?:ая|ые)\\s+верси[яи]|обновлени[ея])(?:\\s+(?:есть|вышл[аои]|для\\s+(?:тебя|приложения)))?)$");
/* Образы словами (как core/answer_direct.LOOK_RX): t — уже без имени персонажа в начале, ё → е, без точки в конце. */
const LOOK_RX = /^(?:((?:смени|поменяй|измени|другой|другую|новый|новую|следующий|следующую)\s+(?:(?:свой|свою|себе)\s+)?(?:образ\S*|облик\S*|внешност\S*|наряд\S*|прическ\S*)|переоденься)|((?:выбирай|меняй|подбирай)\s+(?:образ\S*|облик\S*|внешност\S*|наряд\S*|прическ\S*)\s+(?:сама?|по\s+(?:сезону|погоде|времени))|(?:образ\S*|облик\S*|внешност\S*|наряд\S*|прическ\S*)\s+(?:сама?|по\s+сезону))|((?:верни|сними)\s+(?:обычн\S+\s+(?:образ\S*|облик\S*|внешност\S*|наряд\S*|прическ\S*)|(?:образ\S*|облик\S*|внешност\S*|наряд\S*|прическ\S*))|обычн\S+\s+(?:образ\S*|облик\S*|внешност\S*|наряд\S*|прическ\S*))|(?:надень|переоденься\s+в|образ|облик)\s+[«"]?([а-я]+))[»"]?$/;   // 21.11: и «облик», «внешность», «наряд», «причёска»
function lookQuick(t) {
  const m = LOOK_RX.exec(t), p = personaBase(); if (!m || !(p.looks || []).length) return null;
  if (m[1]) setLook("next"); else if (m[2]) setLook(undefined, true); else if (m[3]) setLook("");
  else { const w = m[4].slice(0, 3), hit = p.looks.find(x => x.name.toLowerCase().replace(/ё/g, LAT_LOOK.e).slice(0, 3) === w); if (!hit) return null; setLook(hit.id); }
  const cur = lookOf(p), auto = lookIsAuto(p);
  return { say: auto ? `Хорошо, образ буду выбирать сама — каждый час новый. Сейчас — «${lookName(p, cur)}».` : !cur ? "Вернула обычный образ." : `Готово — образ «${lookName(p, cur)}».` };
}
/* «Мои слова» (№1217, 01.12: «Сказал Лире: запомни, когда я говорю „Включи музыку“, это значит надо запустить Namida.
   „Хорошо, запомнила“. Тут же проверяю — запускает радио… И так всегда»). «Запомнила» уходило в память модели, а «включи
   музыку» ловит быстрая команда раньше модели. Теперь — своё слово до всех быстрых команд: S.my_words [{say, do}], до 40;
   «забудь «…»» — как было. Близнец — core/mywords.py, правила те же. */
const MW_INF = Object.fromEntries(/запустить|запусти|открыть|открой|включить|включи|выключить|выключи|поставить|поставь|позвонить|позвони|показать|покажи|найти|найди|сделать|сделай|напомнить|напомни|написать|напиши|отправить|отправь|сказать|скажи|рассказать|расскажи|прочитать|прочитай|закрыть|закрой|остановить|останови|сыграть|сыграй|играть|играй|проиграть|проиграй/.source.split("|").reduce((a, w, i, l) => (i % 2 ? a : a.concat([[w, l[i + 1]]])), []));   // пары «запустить|запусти» — данные, не фразы
const MW_TEACH = /^(?:[а-яa-z-]+,\s*)?(?:запомни(?:те)?|учти|знай|давай договоримся|договоримся)?\s*[,:]?\s*(?:что\s+|:\s*)?(?:когда|если)\s+я\s+(?:говорю|скажу|пишу|напишу|прошу)\s+(.+)$/i;
const MW_FORGET = /^(?:[а-яa-z-]+,\s*)?(?:забудь|удали|отмени|убери)\s+(?:что\s+)?(?:когда\s+я\s+говорю\s+|слова?\s+|команду\s+)?["«„“](.+?)["»“”]\s*$/i;
function mwNorm(t) {
  t = String(t || "").toLowerCase().replace(/ё/g, "\u0435").replace(/["«»„“”]/g, "").trim().replace(/[.!?,;:]+$/, "");
  return t.replace(/^пожалуйста\s+/, "").replace(/\s+пожалуйста$/, "").replace(/\s+/g, " ").trim();
}
function mwTeach(text) {
  const t = String(text || "").replace(/\s+/g, " ").trim(), m = t.match(MW_TEACH);
  if (!m) return null;
  const rest = m[1].trim(), q = rest.match(/^["«„“](.+?)["»“”]\s*(.*)$/);
  let say, after;
  if (q) { say = q[1]; after = q[2]; }
  else { const s = rest.search(/\s*(?:,|—|–|\s-\s|\s(?:это\s+)?(?:значит|означает)\s|\sто\s)/); if (s < 0) return null; say = rest.slice(0, s); after = rest.slice(s); }
  let a = after.replace(/^[\s,:—–-]+/, "").replace(/^(?:то\s+)?(?:это\s+)?(?:значит|означает)\s*[,:]?\s*/i, "").replace(/^(?:то|тогда)\s+/i, "")
    .replace(/^(?:тебе\s+)?(?:надо|нужно|следует|ты\s+должна|должна|нужно\s+чтобы\s+ты|чтобы\s+ты)\s+/i, "").replace(/[.!]+$/, "").trim();
  const w = a.split(" "); if (MW_INF[w[0].toLowerCase()]) a = [MW_INF[w[0].toLowerCase()], ...w.slice(1)].join(" ");
  say = mwNorm(say);
  if (!say || !a || say.split(" ").length > 7 || mwNorm(a) === say) return null;
  const taught = /^(?:[а-яa-z-]+,\s*)?(?:запомни|учти|знай|давай договоримся|договоримся)/i.test(t);
  if (!taught && !/^[а-яё-]+(?:и|й|ь|те)(?:сь|ся)?(?:\s|$)/.test(a.toLowerCase())) return null;
  return { say, do: a };
}
function myWordsDo(text) {
  const n = mwNorm(String(text || "").replace(/^[а-яa-z-]+,\s*/i, "")), n2 = mwNorm(text);
  const w = (S.my_words || []).find(x => x && x.say && (x.say === n || x.say === n2));
  return w ? w.do : "";
}
function myWordsQuick(text) {
  const tw = mwTeach(text);
  if (tw) { S.my_words = [...(S.my_words || []).filter(x => x.say !== tw.say), tw].slice(-40); saveS();
    return { say: `Запомнила: «${tw.say}» — это «${tw.do}». Скажете — сразу сделаю. Передумаете — «забудь «${tw.say}»».` }; }
  const m = String(text || "").replace(/\s+/g, " ").trim().match(MW_FORGET), f = m ? mwNorm(m[1]) : "";
  if (f && (S.my_words || []).some(x => x.say === f)) { S.my_words = S.my_words.filter(x => x.say !== f); saveS(); return { say: `Забыла «${f}» — теперь как обычно.` }; }
  return null;
}

/* Трата словами — без модели, тем же разбором, что на компьютере (1.1.53, moneyparse.js ↔ core/money.py parse;
   общий набор фраз data/money_phrases.json). Было (№1332, №1374–1375): телефон понимал только «запиши в расходы …», а «купил
   минералку за 2 руб 10 коп», «потратил 20 на такси» уходили модели — та говорила «записала», не записав, или дважды.
   Запись — money_add (как у модели), итог говорит программа по настоящему результату. -> {say} или null (решает модель). */
let mqLast = null;                                   // прошлая запись — для «и ещё 1250 на кафе» (parseMore), 3 минуты
let mqWait = 0;                                      // спросили «какую сумму записать?» — ответ следом это трата (1.1.65)
const MONEY_ANSWER_NOT = /^(?:напомни|поставь|разбуди|будильник|таймер|включи|выключи|открой|найди|позвони|отправь|напиши|скажи|сколько|какая|какой|какие|что|как|где|когда|почему|запиши\s+в\s+заметк|добавь\s+в\s+список)/i;
const MONEY_ANSWER_TIME = /(?:^|[^а-яё])(?:через|минут[а-яё]*|час[а-яё]*|утра|вечера|ночи|дня|купи|купить|перезвон[а-яё]*)(?![а-яё])/i;
function moneyAnswer(t) {                              // одинаково с acts_day.money_answer на компьютере
  const s = String(t || "").trim();
  return s.split(/\s+/).length <= 8 && !MONEY_ANSWER_NOT.test(s) && !MONEY_ANSWER_TIME.test(s) && window.DewiarMoney.amountsIn(s).size > 0;
}
async function moneyQuick(text) {
  const M = window.DewiarMoney; if (!M) return null;
  const t = String(text || "").trim().replace(/^[А-ЯЁA-Z][а-яёa-z-]+\s*,?\s+(?=\S)/, (x) => findPersona(x.replace(/[\s,]/g, ""), true) ? "" : x);
  if (!t || t.length > 200 || /\n/.test(text)) return null;
  curRefresh();
  const setCur = M.currencyCmd ? M.currencyCmd(t, curRub()) : "";
  if (setCur) { S.currency = setCur; saveS(); curRefresh(); return { say: `Хорошо. Валюта — ${curName(setCur)}: в ней записываю, если другая не названа.` }; }
  let r = M.parse(t, CUR);
  if ((!r || r.op === "query") && mqLast && Date.now() - mqLast.t < 180000) r = M.parseMore(t, mqLast, CUR) || r;
  // спросили сумму — ответ «26 рублей, магазин» — трата; но только похожий на ответ: короткий, с суммой, не другая просьба
  // (ревью 1.1.65: «напомни через 5 минут…», «как дела?» в окне ожидания — не трата и не новый вопрос о сумме)
  if ((!r || r.op === "query") && Date.now() - mqWait < 180000 && moneyAnswer(t)) {
    const a = M.parse("запиши в расходы " + t, CUR); if (a && (a.op === "add" || a.op === "multi")) r = a;
  }
  // 1.1.65 (№1401: «Запиши в расходы» стало заметкой «В расходы»): суммы нет — фото чека недавно было — читаем его; нет — спросить
  if (r && r.op === "ask") {
    if (typeof lastPics !== "undefined" && lastPics && Date.now() - lastPics.at < 180000) return await receiptQuick(t, lastPics.urls);
    // №1374: «отлично, добавь в мои расходы» сразу после «чек из Евроопта, итого 21 руб.» — сумма уже прозвучала: решает
    // модель (её запись пройдёт проверку суммы по прошлому обмену), а не вопрос «какую сумму?» (ревью 1.1.66)
    const h = liveHistory().slice(-2);
    if (h.some(m => m.t && Date.now() - m.t < 600000) && h.some(m => !/^Какую сумму записать/.test(String(m.content || "")) && M.amountsIn(String(m.content || "")).size)) return null;
    mqWait = Date.now();
    return { say: "Какую сумму записать и на что? Например: «26 рублей, магазин». Или пришлите фото чека." };
  }
  if (r && r.op === "fix") { mqWait = 0; return await moneyFixQuick(r, t); }
  if (!r || (r.op !== "add" && r.op !== "multi")) return null;
  mqWait = 0;
  // 15.12 (пакет 1481): «…гугл 20 рублей», через минуту «…гугл 20 долларов» — та же трата в другой валюте: поправка, а не
  // вторая запись (как Money.respelled на компьютере); «и ещё …» — новая трата
  // валюту меняем, только если её назвали явно, и рубли с рублями — не поправка (ревью 1.1.84); «ещё / плюс» — новая трата
  if (r.op === "add" && !M.again(t) && M.curNamed(t) && !/(?:^|[^а-яё])(?:ещ[её]|плюс)(?![а-яё])/i.test(t)) {
    const day = isoLocal(new Date(Date.now() - (r.date === "yesterday" ? 864e5 : 0))).slice(0, 10), cur = r.currency || CUR;
    const re_ = M.sameSpend(money(), { kind: r.kind, amount: r.amount, currency: cur, date: day }, r.note);
    if (re_ && !(["BYN", "RUB"].includes(String(re_.currency).toUpperCase()) && ["BYN", "RUB"].includes(String(cur).toUpperCase()))) {
      const res = await runTool("money_fix", { ids: [String(re_.id)], action: "update", currency: cur, confirmed: true }); toolSay();
      if (/^Исправлено/.test(String(res))) {
        mqLast = { t: Date.now(), kind: re_.kind, currency: cur, category: re_.category };
        return { say: gfix(`Исправил валюту: ${moneySayAmt(re_.amount, cur)} — ${mfWhat(re_)} (было ${moneySayAmt(re_.amount, re_.currency)}). Второй записи нет.`) };
      }
    }
  }
  const items = r.op === "multi" ? r.items : [r], says = [];
  for (const it of items) {
    const res = await runTool("money_add", Object.assign({ kind: it.kind, amount: it.amount, category: it.category, note: it.note },
      it.currency && it.currency !== CUR ? { currency: it.currency } : {}, it.date === "yesterday" ? { date: isoLocal(new Date(Date.now() - 864e5)).slice(0, 10) } : {}));
    if (/^Не записано повторно/.test(String(res))) { const s_ = toolSay(); if (s_) { says.push(s_); continue; } }   // та же трата только что — «уже записана», не дубль
    const say = toolSay(); if (!/^Записано/.test(String(res)) || !say) return says.length ? { say: says.join(" ") } : null;
    says.push(say); mqLast = { t: Date.now(), kind: it.kind, currency: it.currency || CUR, category: it.category };
  }
  plog("info", "💸 money_add (no model): " + clip(says.join(" "), 100));
  return { say: says.join(" ") };
}
/* Поправка и удаление записи словами (владелец 15.12, пакет 1481: «оставил расход, потом попытался отменить или
   откорректировать — Лира не понимала и не видела его»); разбор — DewiarMoney.fixOf, как acts_day._money_fix на компьютере.
   Запись находит программа: названная словами («трату гугл») — за месяц; не названа («не 20 рублей, а 20 долларов») —
   последняя, если она за полчаса и «было» с ней сходится. Не нашлось или «было» не то — null (решает модель: money_find);
   похожих несколько — спросить какую. Меняет money_fix (и у близких в общем бюджете — там же). */
const MF_RECENT_S = 30 * 60, MF_NEAR_S = 3 * 60;
function mfWhat(x) {
  const n = String(x.note || "").trim();
  return (n || String((window.DewiarSpend ? window.DewiarSpend.show(x.category, "") : x.category) || "")).toLowerCase();
}
async function moneyFixQuick(r, text) {
  const M = window.DewiarMoney, all = money(), amt = (x) => moneySayAmt(x.amount, x.currency);
  let rows = [];
  if (r.find) {
    const a = /\d/.test(r.find) ? M.amountOf(r.find) : null, from = isoLocal(new Date(Date.now() - 31 * 864e5)).slice(0, 10);
    const words = String(M.cleanNote(r.find) || "").toLowerCase().replace(/ё/g, "\u0435").match(/[a-zа-я0-9_]{3,}/g) || [];
    rows = all.filter(x => x.date >= from && (a == null || Math.abs(+x.amount - a) < 0.011) && (!r.kind || x.kind === r.kind)
      && words.every(w => `${x.note || ""} ${x.category || ""} ${x.said || ""}`.toLowerCase().replace(/ё/g, "\u0435").includes(w.slice(0, Math.max(3, w.length - 2)))))
      .sort((p, q) => (+q.created || 0) - (+p.created || 0));
  } else {
    // как на компьютере (ревью 1.1.84): «было» с суммой — сверка по сумме, полчаса; без суммы («нет, в долларах») — только сразу
    // после разговора о деньгах
    const last = all.reduce((a, y) => (!a || (+y.created || 0) >= (+a.created || 0) ? y : a), null);
    const wasAmt = r.was && r.was[0] != null, near = mqLast && Date.now() - mqLast.t <= MF_NEAR_S * 1000;
    if (last && Date.now() / 1000 - (+last.created || 0) <= (wasAmt ? MF_RECENT_S : MF_NEAR_S) && (wasAmt || near)) rows = [last];
  }
  if (!rows.length) return null;
  if (rows.length > 1) {
    const lst = rows.slice(0, 5).map(x => `${amt(x)} — ${mfWhat(x)} (${String(x.date).slice(8, 10)}.${String(x.date).slice(5, 7)})`).join("; ");
    const del = r.act === "delete";
    return { say: gfix(`Нашёл похожих записей: ${rows.length} — ${lst}. Какую ${del ? "удалить" : "исправить"}? Скажите с суммой, например «${del ? "удали" : "исправь"} трату ${mfWhat(rows[0])} ${rows[0].amount}${del ? "" : " на …"}».`) };
  }
  const x = Object.assign({}, rows[0]);
  if (r.act === "delete") {
    const res = await runTool("money_fix", { ids: [String(x.id)], action: "delete", confirmed: true }); toolSay();
    if (!/^Удалено/.test(String(res))) return null;
    mqLast = null; plog("info", "💸 money_fix delete (no model): " + clip(mfWhat(x), 40));
    return { say: gfix(`Удалил запись: ${amt(x)} — ${mfWhat(x)}.`) };
  }
  const was = r.was, to = r.to || [null, null], rub = ["BYN", "RUB"];
  if (was && ((was[0] != null && Math.abs(+was[0] - +x.amount) > 0.011) || (was[1] && was[1] !== x.currency && !(rub.includes(was[1]) && rub.includes(x.currency))))) return null;
  const patch = {};
  if (to[0] != null && Math.abs(+to[0] - +x.amount) > 0.001) patch.amount = to[0];
  if (to[1] && to[1] !== x.currency) patch.currency = to[1];
  if (!Object.keys(patch).length) return { say: `Так и записано: ${amt(x)} — ${mfWhat(x)}.` };
  const res = await runTool("money_fix", Object.assign({ ids: [String(x.id)], action: "update", confirmed: true }, patch)); toolSay();
  if (!/^Исправлено/.test(String(res))) return null;
  const y = Object.assign({}, x, patch);
  mqLast = { t: Date.now(), kind: y.kind, currency: y.currency, category: y.category };
  plog("info", "💸 money_fix update (no model): " + clip(mfWhat(y), 40));
  return { say: gfix(`Исправил: ${amt(y)} — ${mfWhat(y)} (было ${amt(x)}).`) };
}
/* Фото чека + «запиши в расходы» — чек читает программа одним вопросом к модели со зрением (DewiarMoney.RECEIPT_ASK, тот же
   текст — core/money.py) и записывает итог (1.1.65; №1401: модель звала запись без суммы, второй круг — «HTTP 400»). */
/* Чек на фото — читает программа (облачная модель со зрением, RECEIPT_ASK), записывает — программа (money_add).
   receiptRead — только прочитать: { rc } | { none } (не чек / итога не видно) | { err }; receiptRecord — записать прочитанное. */
async function receiptRead(urls) {
  const M = window.DewiarMoney; if (!M || !(urls || []).length || !S.llm.cloud) return null;   // своя модель или ключ — читает модель разговора
  plog("info", "🧾 чек — читаю итог программой"); showBot("Смотрю фото…", "wait");
  const keep = modelOnce; let out = "";
  for (let go = 0; go < 2; go++) try {                     // «{"receipt": true, "tot» — ответ оборвался раньше итога (№1563): прочитать ещё раз
    modelOnce = await visionModel();
    const r = await llmStream([{ role: "system", content: "Ты точно читаешь кассовые чеки." },
      { role: "user", content: [{ type: "text", text: M.RECEIPT_ASK }, { type: "image_url", image_url: { url: urls[0] } }] }], null, null, undefined, { max: 1024, think: false });
    out = String((r && r.text) || "");
    if (go || M.receiptOf(out, CUR) || !/^[^{]*\{[^}]*$/.test(out)) break;
    plog("info", "🧾 ответ о чеке оборвался — читаю ещё раз");
  } catch (e) { plog("warn", "🧾 чек не прочитан: " + e.message); return { err: e.message }; }
  finally { modelOnce = keep; }
  const rc = M.receiptOf(out, CUR);
  if (!rc) plog("info", "🧾 итога на фото не видно: " + clip(out, 80));
  return rc ? { rc } : { none: true };
}
async function receiptRecord(rc) {
  const res = await runTool("money_add", Object.assign({ kind: "expense", amount: rc.amount, category: rc.category, note: rc.note, date: rc.date },
    rc.currency !== CUR ? { currency: rc.currency } : {}));
  const say = toolSay();
  if (/^Не записано повторно/.test(String(res))) { receiptWait = null; return { say: `Этот чек уже записан: ${moneySayAmt(rc.amount, rc.currency)} — ${String(rc.category).toLowerCase()}.` }; }
  if (!/^Записано/.test(String(res)) || !say) return { say: "Не получилось записать: " + String(res).replace(/^Ошибка:\s*/, "") };
  mqLast = { t: Date.now(), kind: "expense", currency: rc.currency, category: rc.category }; mqWait = 0; receiptWait = null;
  plog("info", `🧾 чек → ${rc.amount} ${rc.currency}, ${clip(rc.note, 40)}`);
  return { say: "По чеку: " + say.charAt(0).toLowerCase() + say.slice(1) };
}
async function receiptQuick(text, urls) {
  const M = window.DewiarMoney; if (!M || !(urls || []).length || !S.llm.cloud) return null;
  const rd = await receiptRead(urls); if (!rd) return null;
  if (rd.err) { mqWait = Date.now(); return { say: "Не получилось прочитать чек — назовите сумму, и я запишу." }; }
  const said = M.parse(text, CUR) || {};
  // на фото не чек или итог не тот, что назван («потратил 12, остальное не моё») — по словам человека (ревью 1.1.71)
  if (said.op === "add" && (!rd.rc || !M.receiptAgrees(rd.rc.amount, said.amount))) return null;
  if (!rd.rc) { mqWait = Date.now(); return { say: "Не вижу на фото итога чека — назовите сумму, и я запишу." }; }
  return await receiptRecord(rd.rc);
}
/* №1514 (17.12, владелец: «если приходит просто фото… Лира должна понять сама, что это чек»): фото без просьбы («посмотри»,
   «вот», без слов) — программа сначала смотрит, не чек ли это. Чек — называет итог и спрашивает «Записать в расходы?»;
   «да / запиши / добавь» следом — записывает прочитанное (receiptWait). Не чек — фото уходит модели, как раньше. */
var receiptWait = null;                                  // { rc, at } — прочитанный чек ждёт «да»
const PHOTO_PLAIN_RX = /^(?:(?:ну|вот|а|и|лира|смотри|глянь|посмотри|взгляни|оцени|держи|лови|на|это|фото|фотка|снимок|чек|пожалуйста|что\s+(?:это|тут|здесь|скажешь))[\s,.!?]*)*$/i;
function photoPlain(text) { return PHOTO_PLAIN_RX.test(String(text || "").toLowerCase().replace(/ё/g, "\u0435").trim()); }
async function receiptPropose(urls) {
  const rd = await receiptRead(urls); if (!rd || !rd.rc) return null;
  const rc = rd.rc; receiptWait = { rc, at: Date.now() };
  return { say: `Это чек${rc.note ? ` — ${rc.note}` : ""}, итого ${moneySayAmt(rc.amount, rc.currency)}. Записать в расходы?` };
}
async function receiptAnswer(text) {                    // ответ на «Записать в расходы?» по прочитанному чеку
  if (!receiptWait || Date.now() - receiptWait.at > 10 * 60e3) return null;
  const t = String(text || "").toLowerCase().replace(/ё/g, "\u0435").trim(), M = window.DewiarMoney;
  if (/^\s*(?:нет|не\s+надо|не\s+нужно|не\s+записывай|отмена|не)(?![а-яё])/.test(t)) { receiptWait = null; return { say: "Хорошо, не записываю." }; }
  const said = M ? M.parse(text, CUR) || {} : {};
  if (said.op === "add") return null;                    // назвал другую сумму — по его словам
  if (/(?:^|[^а-яё])не\s+(?:[а-яё]+\s+)?(?:пиши|записывай|добавляй|вноси|заноси|надо|нужно)(?![а-яё])/.test(t)) { receiptWait = null; return { say: "Хорошо, не записываю." }; }
  if (!(M && (M.receiptYes(t) || M.receiptFollow(text, CUR)))) return null;
  return await receiptRecord(receiptWait.rc);
}
// №1474 (как engine_base.pasted_input): вставленная переписка («Копировать», «Прослушать», «21:08 Лира») или мои же слова из
// недавних ответов (50 знаков подряд) — не команда: быстрые пути пропускаем, отвечает модель (она видит разговор)
function pastedInput(text) {
  const t = String(text || ""); if (t.length < 40) return false;
  // без «взгляда назад» (?<!…): старый Safari его не знает, и весь app.js не запустился бы (web_safari)
  if ((t.match(/(?:^|[^а-яёА-ЯЁ])(?:копировать|прослушать|рентген|изменить|скопировать)(?![а-яё])/gi) || []).length >= 2
      || /(?:^|[^\d:])\d{1,2}:\d{2}\s+(?:лира|патрик|ева|лера|джарвис|вы|я)(?![а-яё])/i.test(t)) return true;
  const flat = (x) => String(x || "").toLowerCase().replace(/ё/g, "е").replace(/[^\p{L}\p{N}_]+/gu, " ").trim();
  const ft = flat(t); if (ft.length < 50) return false;
  const mine = (typeof history !== "undefined" ? history : []).slice(-12).filter(m => m.role === "assistant").map(m => flat(m.content)).filter(m => m.length >= 50);
  for (let i = 0; i + 50 <= ft.length; i += 25) { const w = ft.slice(i, i + 50); if (mine.some(m => m.includes(w))) return true; }
  return false;
}
const WX_CITY_RX = /^[^а-яa-z0-9]*(?:[а-я]+,\s*)?(?:смени|поменяй|измени|выбери|укажи|настрой|поправь|исправь)(?:те)?\s+(?:мне\s+)?(?:мой\s+|свой\s+)?(?:город|место)(?:\s+(?:для|в)\s+(?:погод[а-я]*|прогноз[а-я]*))?[^а-яa-z0-9]*$|^[^а-яa-z0-9]*(?:ты\s+)?(?:показываешь|говоришь|берешь)\s+(?:погоду\s+)?не\s+(?:тот|того|в\s+том)\s+(?:город|города|городе|регион|место)[^а-яa-z0-9]*$/;
async function quick(text) {
  if (pastedInput(text)) return null;
  { const u = memUndo(text); if (u) return u; }               // «верни», «отмена» сразу после «Забыла…»
  { const mw = myWordsQuick(text); if (mw) return mw; }
  // 15.12: «смени город для погоды», «показываешь погоду не того города» — поиск города с областью (как WX_CITY_RX на компьютере)
  if (WX_CITY_RX.test(String(text || "").toLowerCase().replace(/ё/g, "\u0435").trim())) {
    setTimeout(() => { openSettings(D.web ? "look" : "sound"); setTimeout(() => { const i = $("#wx-q"); if (i) { i.scrollIntoView({ block: "center" }); i.focus(); } }, 400); }, 300);
    return { say: "Открыла поиск города: найдите свой и выберите из списка — дальше погода будет по нему." };
  }
  { const bq = await bugQuick(text.replace(/^[А-ЯЁA-Z][а-яёa-z-]+\s*,\s*(?=\S)/, (m) => findPersona(m.replace(/[\s,]/g, ""), true) ? "" : m)); if (bq) return bq; }
  // «Лира, позвони…», «Лира открой сканер» — имя персонажа в начале не мешает быстрым ответам
  const t = text.toLowerCase().replace(/ё/g, "е").replace(/[.!?,]+$/g, "").replace(/\s+/g, " ").trim()
    .replace(/^([а-яa-z-]+)\s*,?\s+(?=\S)/, (m, w) => findPersona(w, true) ? "" : m);
  if (NEW_CONV_RX.test(t) || NEW_CONV_RX.test(t.replace(/^\S+\s+/, ""))) { convReset(); return { say: "Хорошо, начинаем с чистого листа." }; }
  { const lk = lookQuick(t); if (lk) return lk; }
  { const bq = basicQuick(t); if (bq) return bq; }   // «Базовый разговор» (1.1.29): «отмени», «на какое время?», «повтори», счёт      // «смени образ», «надень локоны», «выбирай образ сама» (1.0.55)
  // «запиши в заметки …», «добавь в заметки …», «заметка: …» — сразу в заметки, без модели: модель иногда отвечала
  // «Записала.», не вызвав save_note, и заметка терялась (отзыв 11.10). Текст — как сказан, заголовок — первые слова.
  // «запланируй на сегодня: в 13 …, в 16 …» — дела дня; «я позвонил в банк», «готово, купил хлеб» — отметка (17.10, без модели)
  // №519 (04.11, «Раньше сама обновлялась, сейчас нет»; «обновись» — «Я не могу обновить саму себя»): обновление — делом, без модели
  // Рецензия 0.82: скачивать сразу — только на просьбу обновиться («обновись», «обнови приложение», «установи обновление»);
  // «проверь обновления», «есть новая версия?» — только сказать и показать «О приложении»
  // №528 (04.11): «я уже работаю на актуальной версии» — модель ответила, не проверив. Фраз больше: «обновись до последней»,
  // «проверь, есть ли новая версия», «у тебя последняя версия?», «какая у тебя версия»; что не поймали — у модели app_update
  { const ut = updPhrase(t.replace(/^([а-яa-z-]+)\s*,?\s+(?=\S)/, (m, w) => findPersona(w, true) ? "" : m));
    const ui = !D.web && UPD_DO_RX.test(ut);
    const uq = ui || (!D.web && UPD_ASK_RX.test(ut));
    if (uq) return { say: await updateSay(ui) }; }
  { const pq = planQuick(text); if (pq) return pq; }
  { const dq = doneQuick(text); if (dq) return dq; }
  { const dr = draftQuick(text.replace(/^[А-ЯЁA-Z][а-яёa-z-]+\s*,\s*(?=\S)/, (m) => findPersona(m.replace(/[\s,]/g, ""), true) ? "" : m)); if (dr) return { say: dr }; }
  { const ap = apptQuick(t); if (ap) return ap; }
  if (!taskAsRemind(t)) {     // «запиши на 12:00 спустить яблоки» — дело (№1369, ниже), а не заметка; разбор — общий (noteparse.js)
    { const l = listQuick(text); if (l) return l; }           // «добавь в список покупок хлеб», «что в списке покупок» (03.12)
    { const n = noteQuick(text); if (n) return { say: n }; }  // «запиши …», «запиши в заметки …», «… в папку …» — как на компьютере
    { const f = factQuick(text); if (f) return { say: f }; }
  }
  { const wq = await weatherQuick(text.replace(/^[А-ЯЁA-Z][а-яёa-z-]+\s*,\s*(?=\S)/, (m) => findPersona(m.replace(/[\s,]/g, ""), true) ? "" : m)); if (wq) return wq; }   // погода — сразу числами (0.63)
  { const rq = await routeQuick(text); if (rq) return rq; }  // «как пройти от … до …» — карта и ссылка сразу (№1621)
  { const dt = dayTasksQuick(t.replace(/^([а-яa-z-]+)\s*,?\s+(?=\S)/, (m, w) => findPersona(w, true) ? "" : m)); if (dt) return dt; }
  { const pw = pcWatchQuick(t); if (pw) return pw; }          // №468: «как там дозор?» — по снимку с компьютера, а не выдумка
  // «что сейчас играет?», «какая это станция?» — по плееру (03.12: уходило модели, а та станции не знает)
  { const pq = t.replace(/^([а-яa-z-]+)\s*,?\s+(?=\S)/, (m, w) => findPersona(w, true) ? "" : m).replace(/[?!.]+$/, "");
    if (/^(?:(?:а|скажи|подскажи)\s+)*(?:что\s+(?:сейчас\s+|это\s+|у\s+нас\s+)*(?:играет|звучит|за\s+(?:музыка|песня|станция|радио)(?:\s+играет)?)|какая\s+(?:сейчас\s+|это\s+)*(?:станция|радиостанция|музыка|песня)(?:\s+(?:играет|звучит))?|какое\s+(?:сейчас\s+|это\s+)*радио(?:\s+играет)?)(?:\s+сейчас)?$/.test(pq)
        && radio.playing() && radio.current() && radio.current().name) return { say: `Играет «${radio.current().name}».` }; }
  // «удали напоминание позвонить врачу», «удали напоминание, которое было на 18:00», «напоминание про цветы больше не нужно»,
  // «то, что я только что просил, — отмени» — снять без модели. Понимание — общий слой (whenparse.js cancelAsk / cancelPick,
  // как when.py на компьютере; стенд 17.12: модель говорила «отменила» и не отменяла). Одно подходящее — снимаем; на
  // названное время ничего — так и говорим; два равных или ничего по словам — модели
  { const ask = window.DewiarWhen && window.DewiarWhen.cancelAsk ? window.DewiarWhen.cancelAsk(t) : null;
    if (ask) {
      let items = alarmsNow().filter(x => x.kind !== "alarm" && x.kind !== "timer" && !x.paused)
        .map(x => ({ id: x.id, text: x.title || "", at: +x.at, created: +x.from || 0, x }));
      if (ask.soft && !ask.desc) { const last = remJust(); items = items.filter(y => y.id === last); }   // «удали это событие» — о том, что поставили только что; иначе — может, и о календаре
      const [res, got] = window.DewiarWhen.cancelPick(items, ask, (title, desc) => hitOk(title, stems(desc), desc.split(" ")));
      const atTime = ask.time ? items.filter(y => { const d = new Date(y.at); return d.getMinutes() === ask.time[1] && (d.getHours() === ask.time[0] || (!ask.time[2] && d.getHours() % 12 === ask.time[0] % 12)); }) : [];
      if (res === "none" && ask.time && items.length && !atTime.length && !ask.soft) {        // на это время нет ничего — так и говорим
        const near = items.slice().sort((a, b) => a.at - b.at).slice(0, 3).map(y => `${whenText(new Date(y.at))} — ${y.text}`).join("; ");
        return { say: `На ${String(ask.time[0]).padStart(2, "0")}:${String(ask.time[1]).padStart(2, "0")} напоминаний нет. Сейчас стоят: ${near}.` };
      }
      if (res === "one") {
        const x = got.x; if (examOn()) remDrop(x.id); else { alarmCancelAll(x.id); syncSoon(); }   // и отложенные копии
        return { say: `Напоминание «${x.title}» (${whenText(new Date(+x.at))}) удалено.` };
      }
    } }
  // «удали заметку про Гродно», «где-то была заметка про Гродно… удали её» — общий слой с компьютером (noteparse.js parseDel /
  // notePick ↔ capture.parse_del / note_pick; стенд 17.12: у модели 0 из 10). Одна подходит — удаляем с «Вернуть»; иначе — модели
  { const nd = window.DewiarNotes && window.DewiarNotes.parseDel ? window.DewiarNotes.parseDel(t) : null;
    if (nd) {
      const all = notes(), k = window.DewiarNotes.notePick(all.map(x => x.title || ""), nd.what);
      if (k >= 0) {
        const n = all[k]; if (noteLocked(n.text)) return { say: `Заметка «${n.title}» заперта — сначала откройте замок.` };
        noteDelete(n.id, false, true);
        return { say: `Удалила заметку «${n.title}». Передумали — «Вернуть» внизу экрана.` };
      }
    } }
  // «перенеси врача на пятницу», «завтрашнее — на час позже», «нет, лучше в 10» — общий слой с компьютером (remmove.js); неясно —
  // вопрос, а не догадка. Было: один образец «перенеси X на 19:00», остальное — модели, а действия «перенести» у неё не было (22.12)
  { const mv = remMoveQuick(text.replace(/^\s*([А-ЯЁA-Z][а-яёa-z-]+)\s*,?\s+(?=\S)/, (m, w) => findPersona(w, true) ? "" : m)); if (mv) return mv; }
  // «покажи напоминания», «какие у меня напоминания» — открыть и сказать, сколько (модель иногда отвечала «чистый лист»,
  // не посмотрев, — отзыв 11.10)
  { const tq = t.replace(/^([а-яa-z-]+)\s*,?\s+(?=\S)/, (m, w) => findPersona(w, true) ? "" : m);
    // 1.1.31: будильники — отдельно от напоминаний, «на сколько стоит будильник?», «есть ли будильник на завтра?» (как на компьютере)
    const am = tq.replace(/[?!.]+$/, "").match(/^(?:(?:покажи|какие|какой|есть\s+ли|скажи)\s+)?(?:у\s+меня\s+)?(?:мои\s+|все\s+)?будильник(?:и|ов)?(?:\s+(?:у\s+меня|есть|стоят|стоит|поставлены?))*(?:\s+на\s+(сегодня|завтра))?$|^(?:на\s+сколько|во\s+сколько|когда)\s+(?:у\s+меня\s+)?(?:стоит|поставлен|зазвонит|прозвенит)?\s*будильник(?:\s+(?:стоит|поставлен|зазвонит|прозвенит))?(?:\s+на\s+(сегодня|завтра))?$/);
    // стенд 17.12: сбивчиво («что-то у меня… что там с напоминаниями? есть что-то?») — общий слой whenparse.js listAsk (как when.list_ask)
    const REM_LIST = /^(?:(?:покажи|открой|прочитай|какие|что|есть ли)\s+)?(?:у\s+меня\s+)?(?:есть\s+)?(?:мои\s+|все\s+)?(?:напоминани[яй]|будильники)(?:\s+(?:у\s+меня|есть|на\s+сегодня|на\s+завтра))?$/;
    const la = !am && !REM_LIST.test(tq) && window.DewiarWhen && window.DewiarWhen.listAsk ? window.DewiarWhen.listAsk(text) : null;   // со знаками, как на компьютере
    if (am || (la && la.alarm)) {
      const dk = am ? am[1] || am[2] : la.day, d0 = new Date(); d0.setHours(0, 0, 0, 0); if (dk) d0.setDate(d0.getDate() + wordDayShift(dk));
      const l = alarmsNow().filter(x => x.kind === "alarm" && x.at > Date.now() && (!dk || (x.at >= +d0 && x.at < +d0 + 864e5))).sort((x, y) => x.at - y.at);
      const on = dk ? " на " + dk : "";
      return { say: !l.length ? `Будильников${on} нет.` : l.length === 1 ? `Будильник — ${whenText(new Date(l[0].at))}.`
        : `Будильников: ${l.length} — ${l.slice(0, 5).map(x => whenText(new Date(x.at))).join("; ")}.` };
    }
    if (REM_LIST.test(tq) || la) {
      const dk = la ? la.day : (tq.match(/на\s+(сегодня|завтра)/) || [])[1], d0 = new Date(); d0.setHours(0, 0, 0, 0); if (dk) d0.setDate(d0.getDate() + wordDayShift(dk));
      // 03.12: «на завтра» — только завтрашние (было: все); таймеры — «сколько осталось»
      const l = alarmsNow().filter(x => x.kind !== "timer" && (!dk || (x.at >= +d0 && x.at < +d0 + 864e5))).sort((x, y) => x.at - y.at), jobs = dk ? [] : (mind().jobs || []).filter(j => !j.paused);
      if (dk && !l.length) return { say: `На ${dk} напоминаний нет.` };
      setTimeout(() => { openSheet("#sh-day"); dayTab = "rem"; $$("#day-tabs button").forEach(x => x.classList.toggle("on", x.dataset.t === "rem")); renderDay(); }, 200);
      if (!l.length && !jobs.length) return { say: "Напоминаний нет. Скажите: «напомни завтра в 9 позвонить маме»." };
      const near = l.length === 1 ? ` ${whenText(new Date(l[0].at))} — ${l[0].title}.` : l.length ? ` Ближайшие: ${l.slice(0, 4).map(x => `${whenText(new Date(x.at))} — ${x.title}`).join("; ")}.` : "";
      return { say: `Напоминаний: ${l.length}${jobs.length ? `, и дел по расписанию: ${jobs.length}` : ""}.${near}` };
    } }
  // «покажи заметки», «мои заметки», «что у меня в заметках» — открыть их и коротко сказать, сколько и какая последняя
  { const tq = t.replace(/^([а-яa-z-]+)\s*,?\s+(?=\S)/, (m, w) => findPersona(w, true) ? "" : m).replace(/^что\s+у\s+меня\s+в\s+/, "что в ");
    if (NOTES_SHOW_RX.test(tq) || /^что в заметках$/.test(tq)) {
      const all = notes().slice().sort((x, y) => (+y.time || 0) - (+x.time || 0));
      setTimeout(() => { openSheet("#sh-day"); dayTab = "notes"; $$("#day-tabs button").forEach(x => x.classList.toggle("on", x.dataset.t === "notes")); renderDay(); }, 200);
      const k = all.length, w = k % 10 === 1 && k % 100 !== 11 ? "заметка" : [2, 3, 4].includes(k % 10) && ![12, 13, 14].includes(k % 100) ? "заметки" : "заметок";
      // названия — коротко и целиком (без обрезанного «…»), последние три
      const names = all.slice(0, 3).map(n => String(n.title || "").replace(/…$/, "").split(/\s+/).slice(0, 5).join(" ")).filter(Boolean);
      return { say: !k ? "Заметок пока нет. Скажите: «запиши в заметки…»" : `Вот ваши заметки — ${k} ${w}, новые сверху` + (names.length ? `: ${names.map(x => `«${x}»`).join(", ")}${k > 3 ? " и другие" : ""}.` : ".") };
    } }
  // №1327 (05.12, Sereg@: «что у меня в радаре?» — Лира искала близких): «Радар» — лента новостей компьютера (бриф дня),
  // а не «Рядом». Спросили про радар — отвечаем по брифу, без модели; брифа нет — где он и как попадёт сюда
  if (/^(?:(?:а|и|ну|так)\s+)?(?:что|чего|какие новости|что нового|что интересного|что там)\s+(?:у меня\s+|сегодня\s+|нового\s+)*(?:в|на)\s+радаре(?:\s+(?:сегодня|за сегодня))?$|^(?:покажи|открой|прочитай|расскажи)\s+(?:мне\s+)?(?:мой\s+)?(?:радар|бриф(?:\s+радара)?(?:\s+дня)?)$/.test(t)) {
    const rh = mind().radarhl, fresh = rh && ((rh.items || []).length || rh.headline) && (Date.now() - new Date(rh.day + "T12:00").getTime()) < 2 * 864e5;
    if (!fresh) return { say: window.t("radar.none") };
    const items = (rh.items || []).slice(0, 3).map(x => `«${x.title}»`).join("; ");
    return { say: window.t("radar.brief", { head: rh.headline ? window.t("radar.head", { h: rh.headline }) : "", items: items || "—" }) };
  }
  // «отсканируй код», «открой сканер», «сканер qr» — сразу сканер, без модели
  const SCAN_OBJ = "(?:код|qr|кьюар|ку ар|qr[- ]?код|кьюар[- ]?код|ацтек|aztec|штрих[- ]?код|дата ?матрикс|data ?matrix|датаматрикс|товар|этикетку|упаковку|маркировку|честный знак|ценник)";
  // «Лира, открой сканер» / «Лира открой сканер» — имя в начале не мешает (иначе фраза уходила модели, и та отвечала
  // «открыла сканер», не открыв его — отзыв 11.10)
  const tn = t.replace(/^([а-яa-z-]+)\s*,?\s+(?=\S)/, (m, w) => findPersona(w, true) ? "" : m);
  // №1372 (07.12): «открой сканер штрих-кодов», «включи сканер QR-кодов» (род. падеж, мн. число) не узнавались — уходили
  // модели, и та второй раз отвечала «сканер уже открыт», не открыв его
  const SCAN_OF = "(?:(?:qr|кьюар|ку ар|штрих|ацтек)[- ]?)?код(?:а|ов|ы)?|qr|кьюар|ацтек|aztec|дата ?матрикс|data ?matrix|датаматрикс|товаров|этикеток|маркировки|ценников";
  if (new RegExp(`^(?:(?:открой|запусти|включи|покажи)(?:\\s+мне)?\\s+)?(?:сканер|сканирование)(?:\\s+(?:для\\s+)?(?:${SCAN_OF}|${SCAN_OBJ}))?$|^(?:от|про)?сканируй(?:\\s+(?:мне\\s+)?(?:этот\\s+|эту\\s+)?${SCAN_OBJ})?$|^(?:считай|прочитай|проверь)\\s+(?:этот\\s+|эту\\s+)?${SCAN_OBJ}$`).test(tn))
    { setTimeout(() => scanCode(), 300); return { say: "Наведите камеру на код." }; }
  // «спасибо», «спасибо большое», «ладно, благодарю» — коротко и вежливо, без модели (как на компьютере, отзыв 11.10)
  if (/^(?:(?:ну|ладно|хорошо|окей|ок|отлично|супер)[\s,]+)?(?:спасибо|благодарю|спс)(?:[\s,]+(?:большое|огромное|тебе|вам|за помощь|за все|очень))*$/.test(t))
    return { say: ["Пожалуйста!", "Обращайтесь!", "Пожалуйста, обращайтесь!"][Math.floor(Math.random() * 3)] };
  { // позвать персонажа: «позови Патрика», «дай Лиру», «Патрик, как думаешь…»
    let m = t.match(/^(?:позови(?:те)?|позвать|зови|пригласи|дай|переключи(?:сь)? на|передай(?: слово)?)\s+(\S+)(?:\s+(?:пожалуйста|сюда))?$/);
    let p = m && findPersona(m[1]);
    if (p) return p.id === persona().id ? { say: "Я здесь." } : { say: "", switchTo: p.id };
    m = text.trim().match(/^([А-ЯЁA-Z][а-яёa-z-]+)\s*[,!]\s*([\s\S]+)$/);
    p = m && findPersona(m[1], true);
    if (p && p.id !== persona().id && m[2].trim().length > 1) return { say: "", switchTo: p.id, question: m[2].trim() };
  }
  { const sw = stopPhrase(t); if (sw) { const rq = await radioQuick(sw); if (rq) return rq; return { say: "Хорошо.", silent: true, stop: true }; } }
  const rq = await radioQuick(t); if (rq) return rq;
  { const fs = freeSpaceQuick(t); if (fs) return fs; }
  if (/^(который час|сколько времени|сколько сейчас времени)$/.test(t)) { const d = new Date(); return { say: `Сейчас ${d.getHours()}:${pad(d.getMinutes())}.` }; }
  { const w = t.match(/^(?:сколько (?:сейчас )?(?:времени|время)|который (?:сейчас )?час|какое (?:сейчас )?время)(?: сейчас)? (в|во) ([а-яё][а-яё -]{1,30}?)(?: сейчас)?$/);
    if (w) { const said = await worldTime(w[2], w[1]); if (said) return { say: said }; } }
  if (/^(какое (сегодня )?число|какой сегодня день)$/.test(t)) { const d = new Date(); return { say: `Сегодня ${WD[d.getDay()]}, ${d.getDate()} ${MON[d.getMonth()]}.` }; }
  // 1.1.29: «какой сегодня день недели», «какое завтра число», «какой день будет послезавтра» — по часам, как на компьютере
  { const dm = t.match(/^(?:а\s+)?(?:како[ей]|какой)\s+(?:(сегодня|завтра|послезавтра)\s+)?(?:будет\s+)?(?:число|день(?:\s+недели)?)(?:\s+(?:будет\s+)?(сегодня|завтра|послезавтра))?$/);
    if (dm && (dm[1] || dm[2])) { const k = dm[1] || dm[2], d = new Date(); d.setDate(d.getDate() + wordDayShift(k));   // ночью «завтра» — наступающий день
      return { say: `${k[0].toUpperCase() + k.slice(1)} ${WD[d.getDay()]}, ${d.getDate()} ${MON[d.getMonth()]}.` }; } }
  // курсы и «Вопрос — ответ» (28.10): «открой курсы», «урок дня», «вопрос ответ», «руководство»
  if (/^(?:(?:открой|покажи|начн[её]м|давай|запусти|продолжи(?:м)?)\s+)*(?:курс(?:ы|ов)?|обучение|урок(?: дня)?|следующий урок)(?: пожалуйста)?$/.test(t)) {
    setTimeout(() => openLearn("course"), 400); const L = lnOpenNow();
    return { say: L ? `Урок ${L.day} — «${L.title}». Нажмите первый шаг или просто скажите его.` : lnCurrent() ? "Сегодняшний урок пройден — следующий завтра. Открываю курсы." : "Открываю курсы." };
  }
  if (/^(?:(?:открой|покажи)\s+)?(?:вопрос[ -—]+ответ|вопросы и ответы|руководство|справк[ау])(?: пожалуйста)?$/.test(t)) { setTimeout(() => openLearn("qa"), 400); return { say: "Открываю «Вопрос — ответ»: разделы, поиск и примеры фраз." }; }
  let m;
  // «Досуг» (24.10): «Лира, давай поиграем», «хочу поиграть», «поиграем в гонки» — полка игр без модели.
  // «давай сыграем в города» — разговорная игра, её ведёт модель (сюда не попадает: только свои игры)
  { const GONE = "змейк\\S*|змею|ог[оа]н[её]к\\S*|огоньк\\S*|кто боится темноты|выше облаков|прыгалк\\S*|попрыгунчик\\S*";   // 02.01: игр больше нет — полка и честная фраза; «сказку» — рассказать, не игра
    const G = "(?:гонк\\S*|кирпичик\\S*|арканоид\\S*|пилот\\S*|самолет\\S*|самолетик\\S*|бип\\S*|бегалк\\S*|блоки|тетрис\\S*|конфетк\\S*|три в ряд|слияни\\S*|2048|судоку|пятнашк\\S*|реверси|отелло|морск\\S+ бо\\S*|кораблик\\S*|крестик\\S*(?:[\\s-]+нолик\\S*)?|нолик\\S*|кроссворд\\S*|пять букв|вордл\\S*|пять в ряд|пять в линию|гомоку|найди пару|пар[ыу]|мемори|хутор\\S*|ферм\\S*|колюч\\S+ почт\\S*|почтальон\\S*|[её]жик\\S*|каляк\\S*|лукошк\\S*|(?:звездн\\S+ )?пинбол\\S*|флиппер\\S*)";
    const ANY = `(?:${GONE}|${G})`;
    const PLAY_RX = new RegExp(`^(?:(?!не\\s)[а-я-]+[\\s,]+)?(?:(?:ну|а|давай|теперь|можешь)\\s+)*(?:(?:поиграем|сыграем|поиграть|поиграй со мной|сыграй со мной)(?:\\s+(?:во что-?\\s*нибудь|в игр[уы]|немного|чуть-?\\s*чуть|в ${ANY}))*|хочу (?:поиграть|играть|в игр[уы])(?: в ${ANY})?|(?:открой|запусти|включи|покажи) (?:${G}(?: ${G})?|(?:игры|игру|досуг|аркаду)(?: ${ANY})?)|(?:открой|запусти) змейку|во что (?:бы )?(?:поиграть|поиграем|сыграть))(?: пожалуйста)?$`);
    if (PLAY_RX.test(t)) {
      const GM = [["racer", /гонк/, "Гонку"], ["bricks", /кирпичик|арканоид/, "Кирпичики"], ["plane", /пилот|самолет/, "Небесного пилота"], ["bip", /(?:^|\s)(?:бип|бегалк)/, "Бипа"],
        ["blocks", /блоки|тетрис/, "Тетрис"], ["candy", /конфетк|три в ряд/, "Конфетки"], ["merge", /слияни|2048/, "Слияние"], ["sudoku", /судоку/, "Судоку"], ["fifteen", /пятнашк/, "Пятнашки"], ["reversi", /реверси|отелло/, "Реверси"], ["sea", /морск\S+ бо|кораблик/, "«Морской бой»"],
        ["tictac", /крестик|нолик/, "Крестики-нолики"], ["crossword", /кроссворд/, "Кроссворд"], ["words", /пять букв|вордл/, "«Пять букв»"], ["five", /пять в (?:ряд|линию)|гомоку/, "«Пять в ряд»"], ["pairs", /найди пару|(?:^|\s)пар[ыу](?:\s|$)|мемори/, "«Найди пару»"],
        ["farm", /хутор|ферм/, "«Хутор Одуванчик»"], ["post", /колюч\S+ почт|почтальон|[её]жик/, "«Колючую почту»"],
        ["doodle", /каляк/, "«Каляку»"], ["basket", /лукошк/, "«Лукошко»"],
        ["pinball", /пинбол|флиппер/, "«Звёздный пинбол»"]];
      const g = GM.find(([, rx]) => rx.test(t)), gone = !g && new RegExp(GONE).test(t);
      if (!feat("games")) return { say: "«Досуг» выключен. Включить — «Настройки» → «Возможности»." };
      setTimeout(() => playOpen(g ? g[0] : ""), 400);
      return { say: g ? `Открываю ${g[2]}.` : gone ? "Этой игры больше нет. Выбирайте другую." : "Давайте! Выбирайте игру." };
    } }
  // фонарик — сразу, без модели. №227 (24.10): «Лера выключи фонарик», «выключи фонарик на телефоне», «фонарик включён,
  // выключи его» уходили модели, та отвечала «Фонарик выключен.», не выключив. Имя (и ослышка имени) в начале не мешает.
  if ((m = t.match(/^(?:(?!не[\s,])[а-яё-]+[\s,]+)?(?:(?:а\s+)?(?:фонарик|фонарь)\s+(?:(?:всё\s+|все\s+|ещё\s+|еще\s+)?(?:включ[её]н|горит|не\s+выключ[а-яё]*|светит)[\s,]+))?(?:(включи|зажги|выключи|отключи|погаси|убери)[\s,]+(?:(?:мне|пожалуйста|быстро|скорее)[\s,]+)*(фонарик|фонарь|вспышку|его)|(посвети)(?:\s+мне)?(?:\s+фонариком)?|(?:фонарик|фонарь)\s+(включи|выключи|отключи|погаси))(?:\s+на\s+телефоне)?(?:,?\s+пожалуйста)?$/))
      && (m[2] !== "его" || /фонар/.test(t))) {
    const on = !/выключи|отключи|погаси|убери/.test(m[1] || m[4] || ""); return { say: devTorch(on) ? (on ? "Фонарик включён." : "Фонарик выключен.") : "Фонарик не нашёлся." };
  }
  // «тише» — заметно (−20%), «чуть тише» — −10%, «намного тише» — −35%; и «сделай радио тише», «музыку потише»
  if ((m = t.match(/^(?:сделай\s+)?(?:радио\s+|музыку\s+|звук\s+)?(?:(еще|ещё)\s+)?(чуть|чуть-чуть|немного|немножко|слегка|намного|гораздо|сильно|значительно|совсем)?\s*(?:по)?(громче|тише)(?:\s+(?:радио|музыку|звук))?(?:\s+пожалуйста)?$|^(прибавь|увеличь|убавь|уменьши)\s+(?:звук|громкость)$/))) {
    const up = m[3] ? m[3] === "громче" : /прибавь|увеличь/.test(m[4]);
    const step = /чуть|немн|слегка/.test(m[2] || "") ? 10 : /намного|гораздо|сильно|значит|совсем/.test(m[2] || "") ? 35 : 20;
    return { say: `Громкость ${devVolume(up ? "up" : "down", step)}%.`, silent: true };
  }
  if ((m = t.match(/^(?:громкость|звук) (?:на )?(\d{1,3}|[а-я ]+?)(?: процент[а-яё]*|%)?$/)) && wordsNum(m[1]) != null) return { say: `Громкость ${devVolume("set", wordsNum(m[1]))}%.`, silent: true };
  if (/^(выключи|отключи) звук$|^без звука$/.test(t)) { devVolume("mute", 0); return { say: "Звук выключен.", silent: true }; }
  { const tc = timerVoice(t); if (tc) return tc; }        // «сколько осталось?», «добавь минуту», «отмени таймер»
  // 1.1.29: «засеки 5 минут», «таймер на полчаса», «таймер на час» — как на компьютере (уходили модели)
  // 1.1.54 «Дела» — один слой: напоминание, будильник и таймер — тем же разбором, что на компьютере (whenparse.js ↔
  // core/when.py, общий набор data/dela_phrases.json; tests/dela_layer1208_test.py). Было три своих ветки, и на наборе фраз
  // телефон ошибался в 9 из 57: «пожалуйста напомни», «через 15 минут напомни…», «каждые 2 часа», «сегодня в 8», когда уже
  // прошло, — молча на завтра. №1369: «Запиши на 12:00 спустить яблоки» — дело со временем, тоже напоминание (taskAsRemind).
  {
    const tr = taskAsRemind(t);
    const w = window.DewiarWhen && !DewiarWhen.otherQuestion(text) ? DewiarWhen.parse(tr || t, new Date()) : null;   // t — без «?»: вопрос рядом ищем в сказанном (18.12)
    const rep = w ? repFromDict(w.repeat) : "";
    if (w && (!w.repeat || rep)) {          // повтор, который телефон не хранит («с 9 до 18», «с 15 по 19 число»), — модели
      if (w.kind === "timer") {
        const label = durRu(w.at - Date.now());
        addAlarm(`Таймер на ${label}`, w.at, "timer", "");
        return { say: `Таймер на ${label}.` };                // отсчёт — сразу под обликом (#tmrs), без карточки
      }
      if (w.kind === "alarm") {
        const x = addAlarm("Будильник", w.at, "alarm", rep);
        if (x.exists) return { say: `Будильник уже стоит: ${whenText(new Date(x.at))}.`, card: alarmCard(x) };
        return { say: `Будильник ${repRu(rep) ? repRu(rep) + ", " : ""}${whenText(x.at ? new Date(x.at) : w.at)}.`, card: alarmCard(x) };
      }
      let what = w.text;
      // «напомни об этом / о ней / о последней заметке завтра в 10» — про что-то сказанное раньше (отчёт №66: вышло
      // напоминание «Этом часов утра»). Только что записанная заметка — она; иначе пусть решает модель (она видит разговор)
      if (/^(?:об?\s+)?(?:этом|это|этой|этого|ней|нем|нём|нему|том|последн[а-яё]*\s+заметк[а-яё]*|заметк[а-яё]*|сказанном|нашем разговоре)(?:\s|$)/.test(what.toLowerCase())
          || /^напоминание$/i.test(what)) {
        const last = notes().slice().sort((a, b) => (+b.time || 0) - (+a.time || 0))[0];
        const fresh = last && Date.now() - (+last.time || 0) < 30 * 60e3;
        if (!fresh) return null;
        const body = noteShown(last.text || last.title || "").split(/\n/)[0].trim();
        what = body ? "Заметка: " + (body.length > 90 ? body.slice(0, 90).replace(/\s+\S*$/, "") + "…" : body) : "";
        if (!what) return null;
      }
      // час без «утра/вечера» сочли дневным (как на компьютере, №350) — сказать, как поправить
      const half = w.guessed ? ` Если нужно в ${w.guessed[0].replace(/^0/, "").replace(/:00$/, "")} утра — поправьте время в карточке.` : "";
      const x = addAlarm(what, w.at, "reminder", rep);
      if (x.exists) return { say: `Уже стоит: ${what[0].toLowerCase() + what.slice(1)} — ${whenText(new Date(x.at))}.`, card: alarmCard(x) };   // шаг 3 плана
      const shown = what.length > 1 && what[1] === what[1].toLowerCase() ? what[0].toLowerCase() + what.slice(1) : what;
      return { say: `Напомню ${repRu(rep) ? repRu(rep) + ", " : ""}${whenText(x.at ? new Date(x.at) : w.at)}: ${shown}.${half}`, card: alarmCard(x), show: half ? "" : "Хорошо, напомню." };
    }
  }
  // «напиши в телеграм: …» и «напиши Ане в телеграм: …» (идея №4: получатель — из контактов, «Отправить» нажимает человек)
  if ((m = text.trim().match(/^(?:напиши|отправь|скинь|перешли)(?: сообщение)?(?:\s+([А-ЯЁA-Z][а-яёa-z-]+(?:\s+[А-ЯЁA-Z][а-яёa-z-]+)?))?\s+(?:в|во)\s+(макс\S*|max|телеграм\S*|тг|телег\S*|ватсап\S*|вотсап\S*|вацап\S*|whatsapp|вайбер\S*|viber|вк|вконтакте)[\s:,—-]+([\s\S]+)$/i)))
    // версия с «руками» (Управлять приложениями) и назван получатель — как раньше решает модель: сама откроет чат и
    // напишет, а если «руки» выключились — подскажет включить (android_hands, №529)
    if (!(m[1] && typeof D.handsState === "function" && D.handsState() !== "none"))
      return { say: await sendTo(msgApp(m[2]), m[3].trim().replace(/^(?:что|чтобы)\s+/i, ""), m[1] || "") };
  // 03.12: после «Как мама записана?» следующая короткая просьба («напиши маме что я опоздаю», «какая погода») — это не
  // имя из контактов: ответом считаем только не команду и не вопрос
  if (relAsk && Date.now() - relAsk.at < 90000 && t.split(/\s+/).length <= 5 && !/^(?:нет|не надо|отмена|не звони)/.test(t)
      && !/^(?:напиши|отправь|скинь|перешли|напомни|поставь|включи|выключи|открой|запиши|запомни|разбуди|засеки|покажи|найди|какая|какой|какое|какие|сколько|что|где|когда|почему|зачем|как(?!\s+(?:она|он)\s+записан))(?![а-яё])/.test(t)) {
    // ответ на «Как жена записана в контактах?» — звоним и запоминаем
    const rel = relAsk.rel; relAsk = null;
    const name = t.replace(/^(?:она|он)?\s*(?:записан[аоы]?|записана как|записан как|это)\s+/, "").replace(/^(?:позвони(?:ть)?|набери)\s+/, "").trim();
    const r = await doCall(name);
    if (r.ok && lastCall) { relRemember(rel, lastCall); lastCall.rel = rel; return { say: `${r.text} Запомнил${persona().gender === "female" ? "а" : ""}: ${REL_RU[rel]} — «${lastCall.name || name}».` }; }
    return { say: r.text };
  }
  relAsk = null;
  if ((m = t.match(/^нет(?=[\s,])[\s,]*(?:(?:ты\s+)?не\s+(?:понял[аи]?|туда|тому|та|тот)[\s,]*)?(?:(?:нужно|надо|я\s+(?:просил|сказал)[аи]?)\s+)?(?:позвони(?:ть)?|набери|набрать|звони)\s+(.+)$/))
      && lastCall && lastCall.rel && Date.now() - lastCall.at < 300000) {
    // «нет, нужно позвонить Наташа МТС» сразу после звонка «жене» — поправка: звоним и запоминаем, кто есть кто
    const rel = lastCall.rel, r = await doCall(m[1]);
    if (r.ok && lastCall) { relRemember(rel, lastCall); lastCall.rel = rel; return { say: `${r.text} Запомнил${persona().gender === "female" ? "а" : ""}: ${REL_RU[rel]} — «${lastCall.name || m[1]}».` }; }
    if (r.final) return { say: r.text };
  }
  { const r = memoryQuick(text); if (r) return r; }           // «забудь, что я люблю джаз», «откуда ты это знаешь?» — из самой памяти
  { const r = await peopleQuick(text); if (r) return r; }     // «напиши маме и папе, что…», «позвони Людмиле по видео» — близким через Dewiar
  // «перезвони», «позвони ей ещё раз», «набери снова» — тому же, кому звонили (и через Dewiar — тоже через Dewiar)
  if (/^(?:перезвони|повтори звонок|(?:набери|позвони|звони)(?:\s+(?:ей|ему|им|ей же|ему же))?\s+(?:ещ[её] раз|снова|опять))(?:\s+пожалуйста)?$/.test(t)) return { say: (await doCall("ещё раз")).text };
  if (/^(?:(?:можешь|можно|пожалуйста|давай)\s+)?(?:позвони(?:ть)?|набери|набрать|звони|звякни)(?:\s+(?:пожалуйста|мне|кому-нибудь|кое-кому))?$/.test(t)) return { say: "Кому позвонить?" };
  // «видеозвонок Люде», «сделай видеозвонок маме» — близкому по видео (doCall понимает «по видео»)
  if ((m = t.match(/^(?:(?:сделай|набери|начни)\s+)?видеозвонок\s+(.+)$/))) { const r = await doCall(m[1] + " по видео"); if (r.ok || r.final) return { say: r.text }; }
  // «позвони Наташе МТС» — сразу; «позвони жене, а если не ответит — напиши…» (условие, второе действие) — модели
  if ((m = t.match(/^(?:(?:можешь|можно|пожалуйста|давай)\s+)?(?:позвони(?:ть)?|набери|набрать|звони|звякни)\s+(.+)$/))
      && !/[,;:—]|(?:^|\s)(?:если|когда|потом|затем|и|а|но|или|скажи|напиши|отправь|сообщение|передай|через|после|пока)(?=\s|$)/.test(m[1])) {
    const r = await doCall(m[1]); if (r.ok || r.final) return { say: r.text }; }
  if ((m = t.match(/^(?:открой|запусти)\s+(.+)$/)) && !/сайт|страниц|ссылк/.test(m[1])) {
    const name = openAppSmart(m[1]); if (name) return { say: `Открываю ${name}.`, silent: true };
  }
  if ((S.home.token || haOn()) && !D.web) { const r = await homeQuick(t); if (r) return r; }
  { const mq = await moneyQuick(text); if (mq) return mq; }
  return null;
}

/* радио голосом без модели: «включи радио», «поставь джаз», «Европа Плюс», «дальше», «пауза», «продолжи», «выключи радио».
   Что сказано — общий разбор с компьютером (musicparse.js = core/music.py parse/control, 1.1.63); что делать — здесь:
   своё радио, а если оно молчит, а в телефоне звучит музыка, — кнопки плеера другого приложения (идея №170). */
const RADIO_HUSH = /^(?:стоп|хватит|тихо|замолчи)$/;    // пока играет своё радио — это «пауза» ему (а не просьба замолчать Лире)
function mediaQuick(t) {
  if (D.web || radio.on()) return null;
  // чужому плееру — только кнопки (control) и «выключи музыку»; «не то», «другое», «обратно» — слова разговора, а «радио,
  // станция, волна» — про своё радио (ревью 1.1.63)
  if (/радио|станци|волн/.test(t)) return null;
  const c = DewiarMusic.control(t), p = DewiarMusic.parse(t);
  const act = c === "next" ? "next" : c === "previous" ? "prev" : c === "pause" || (p && p.op === "stop") || t === "стоп" ? "pause" : "";
  const track = /трек|песн|композици/.test(t);
  if (!act || !(track || devMusicActive()) || (act === "pause" && !devMusicActive())) return null;
  const r = devMedia(act); if (!r.sent) return null;
  return { say: act === "next" ? "Следующий трек." : act === "prev" ? "Предыдущий трек." : "Пауза.", silent: true };
}
async function radioQuick(t) {
  { const m = mediaQuick(t); if (m) return m; }
  const said = (r) => r.superseded ? { say: "", silent: true } : r.ok ? { say: `Играет «${r.station.name}».`, silent: false } : { say: r.text.replace(/^Ошибка: /, "").replace(/ Похоже на сеть.*$| Предложи.*$| Скажи пользователю.*$/, "") };
  const c = DewiarMusic.control(t);
  if (radio.on() && (c === "pause" || RADIO_HUSH.test(t))) { radio.pause(); return { say: "Пауза.", silent: true }; }
  // «дальше», «другое радио поставь», «смени станцию» — и пока играет, и сразу после станции, которая не заиграла
  // на паузе — сначала «продолжить» (как компьютер: answer_rules.RESUME_RX раньше музыки), потом «дальше / назад»
  if (radio.state().state === "paused" && (c === "play" || DewiarMusic.resume(t))) { radio.resume(); return { say: "Продолжаю.", silent: true }; }
  const live = radio.on() || radio.recent(), p = DewiarMusic.parse(t, live);
  if (live && p && p.op === "next") return said(await radio.next());
  if (live && p && p.op === "prev") return said(await radio.prev());           // идея №170: «предыдущая», «назад»
  if (!p) return null;
  if (p.op === "stop") {
    if (!radio.on()) return { say: "Радио и так не играет." }; radio.stop(); return { say: persona().gender === "female" ? "Выключила радио." : "Выключил радио.", silent: true };
  }
  if (p.op === "ask") return said(await radio.play(""));          // телефон не спрашивает «какую?» — сразу своё радио
  if (p.op === "play" && !p.service && !/яндекс|ютуб|youtube|spotify|спотифай|вк музык/.test(p.query)) {
    const rest = p.query.replace(/\s+пожалуйста$/, ""), nm = (x) => [x.name.toLowerCase().replace(/ё/g, "е"), ...x.aliases];
    const exact = radio.list().some(x => nm(x).includes(rest.replace(/^радио\s+/, "").replace(/^станцию\s+/, "")) || nm(x).includes(rest));
    if (exact || (/радио|музык|музычк|станци|волн/.test(rest) && radio.match(rest).length)) return said(await radio.play(rest));
  }
  return null;
}

/* «открой телеграм» → Telegram: названия приложений по-русски и по-английски */
const APP_ALIAS = { "телеграм": ["Telegram"], "телеграмм": ["Telegram"], "макс": ["MAX", "Max", "МАКС"], "max": ["MAX", "Max"], "ютуб": ["YouTube"], "ютьюб": ["YouTube"], "ватсап": ["WhatsApp"], "вотсап": ["WhatsApp"],
  "вацап": ["WhatsApp"], "вайбер": ["Viber"], "инстаграм": ["Instagram"], "хром": ["Chrome"], "гугл": ["Google"], "карты": ["Карты", "Maps", "Яндекс Карты"],
  "навигатор": ["Навигатор", "Яндекс Навигатор"], "спотифай": ["Spotify"], "тикток": ["TikTok"], "тик ток": ["TikTok"], "вк": ["VK"], "вконтакте": ["VK"],
  "почта": ["Gmail", "Почта", "Mail"], "почту": ["Gmail", "Почта", "Mail"], "камера": ["Камера", "Camera"], "камеру": ["Камера", "Camera"], "калькулятор": ["Калькулятор", "Calculator"],
  "галерея": ["Галерея", "Gallery", "Фото", "Photos"], "галерею": ["Галерея", "Gallery", "Фото", "Photos"], "фото": ["Фото", "Photos", "Галерея", "Gallery"],
  "настройки": ["Настройки", "Settings"], "часы": ["Часы", "Clock"], "календарь": ["Календарь", "Calendar"], "музыка": ["Музыка", "Music", "Яндекс Музыка"],
  "музыку": ["Яндекс Музыка", "Музыка", "Music", "Spotify"], "сбер": ["СберБанк", "Сбербанк"], "тинькофф": ["Т-Банк", "Tinkoff"], "т банк": ["Т-Банк"],
  "озон": ["Ozon"], "вайлдберриз": ["Wildberries"], "госуслуги": ["Госуслуги"], "алиса": ["Алиса", "Яндекс"], "переводчик": ["Переводчик", "Translate"], "заметки": ["Заметки", "Keep", "Notes"],
  "браузер": ["Chrome", "Браузер", "Яндекс Браузер", "Firefox"], "контакты": ["Контакты", "Contacts"], "телефон": ["Телефон", "Phone"], "сообщения": ["Сообщения", "Messages"] };
function openAppSmart(name) {
  const n = String(name || "").toLowerCase().replace(/ё/g, "е").replace(/^(приложение|программу)\s+/, "").trim();
  let r = D.openApp(n); if (r) return r;
  for (const alt of APP_ALIAS[n] || []) { r = D.openApp(alt); if (r) return r; }
  return "";
}

let lastCall = null;                               // «перезвони», «набери ещё раз» — тому же
/* Родные словом: «позвони жене / маме / мужу». Контакт так обычно не записан («Наташа МТС»), а «жене» похоже на «Женя» —
   поэтому родство не ищем по похожести имён: берём запомненного (S.relations), контакт с таким же словом целиком
   («Мама», «Жена»), иначе спрашиваем «Как жена записана в контактах?» и запоминаем ответ. Поправка «нет, позвони
   Наташа МТС» сразу после звонка родному — тоже запоминается. */
const REL = { "жена": /^(?:жен[аеуы]|женой|жёнушк[аеуи]|женушк[аеуи])$/, "муж": /^(?:муж|мужу|мужа|мужем)$/, "мама": /^(?:мам[аеуы]|мамой|мамочк[аеуи]|мамуль?[аеуи]?)$/,
  "папа": /^(?:пап[аеуы]|папой|папочк[аеуи])$/, "сын": /^(?:сын|сыну|сына|сыном|сынок|сынку)$/, "дочь": /^(?:доч[ьи]|дочер[иью]|дочк[аеуи]|дочкой)$/,
  "брат": /^(?:брат|брату|брата|братом|братик[уа]?)$/, "сестра": /^(?:сестр[аеуы]|сестрой|сестрёнк[аеуи]|сестренк[аеуи])$/,
  "бабушка": /^(?:бабушк[аеуи]|бабуле?|бабуля)$/, "дедушка": /^(?:дедушк[аеуи]|деду(?:ле)?|деда)$/ };
const REL_RU = { "жена": "жена", "муж": "муж", "мама": "мама", "папа": "папа", "сын": "сын", "дочь": "дочь", "брат": "брат", "сестра": "сестра", "бабушка": "бабушка", "дедушка": "дедушка" };
function relOf(who) {
  const w = String(who || "").toLowerCase().replace(/ё/g, "е").replace(/^(?:мо(?:ей|ему|ю|й|я|им|его)|наш(?:ей|ему|у|а|ему|им)?|своей|своему|свою)\s+/, "").trim();
  return Object.keys(REL).find(k => REL[k].test(w)) || "";
}
let relAsk = null;                                 // {rel, at} — спросили «как жена записана в контактах?», ждём имя
/* №637: просили ли позвонить — «позвони», «набери», «звякни», «перезвони», «вызови», «соедини», «свяжись», «call»; или Лира
   только что переспросила «кому позвонить?» / «как мама записана?» и человек отвечает именем */
let callAskAt = 0;
const CALL_ASK_RX = /звон|звяк|набер|набра|набир|вызов|вызв|вызыв|соедин|свяж|связать|трубк|дозвон|(?:^|[^a-z])(?:call|dial)(?![a-z])/i;
const CALL_UNASKED = "Ошибка: человек не просил звонить — call только для телефонного звонка, и звонок не сделан. Выбери подходящую " +
  "функцию по его словам (будильник, напоминание, таймер — set_reminder; музыка и радио — play_radio; погода — weather) " +
  "или ответь словами. Про звонки и доступ к контактам не говори.";
function callAsked(said) {
  return CALL_ASK_RX.test(String(said || "")) || Date.now() - callAskAt < 180000 || !!(relAsk && Date.now() - relAsk.at < 180000);
}
function relRemember(rel, c) { if (!rel || !c || !c.number) return; S.relations = Object.assign({}, S.relations, { [rel]: { name: c.name || "", number: c.number } }); saveS(); }
function dial(number, name) {
  const ok = D.call(number);
  if (!ok) return { ok: false, final: true, text: "Не получилось начать звонок — телефон не открыл звонилку." };
  lastCall = { number, name, at: Date.now() };
  return { ok: true, text: D.has(CALLP) ? (name ? `Звоню: ${name}.` : "Звоню.") : `Открыл${persona().gender === "female" ? "а" : ""} номер${name ? " — " + name : ""}: нажмите зелёную кнопку. Чтобы звонить сразу, разрешите Dewiar звонки.` };
}
/* человек из «Близких» — звоним через Dewiar (аудио или видео), а не ищем в контактах и мессенджерах (отзыв 11.10).
   -> ответ doCall или null — не близкий (тогда телефонная книга) */
let lastClose = null;                                // последний звонок близкому через Dewiar: «перезвони» — снова ему
async function closeCallFirst(who, pid) {                // pid — человек уже известен (peopleQuick): «Мама» и «Мама Лены» не спорят
  const VRX = /\s(?:по\s+)?видео(?:звонком|связи)?$|^по\s+видео(?:связи)?\s+/i, video = VRX.test(who);
  let name = who.replace(VRX, "").trim().replace(/\s+(?:ещ[её]\s+раз|снова|опять)$/, "").trim();   // «набери людмилу снова»
  let again = null;
  if (/^(?:ещ[её]\s+раз|снова|опять|обратно)$/.test(name)) {
    if (!lastClose || (lastCall && lastCall.at > lastClose.at) || Date.now() - lastClose.at > 3 * 3600e3) return null;
    again = clLoad().people.find(x => x.pid === lastClose.pid) || null;
  }
  const p = again || (pid && clLoad().people.find(x => x.pid === pid)) || (clLoad().people.length && name && !/^(?:ещ[её]\s+раз|снова|опять|обратно)$/.test(name) ? clMatch(name, clLoad().people, true) : null);
  if (!p || !(p.devs || []).length || !window.DewiarCall) return null;
  const vid = video || (again ? lastClose.video : false);
  try { await clCall(p.pid, vid); lastClose = { pid: p.pid, video: vid, at: Date.now() }; return { ok: true, final: true, text: `${vid ? "Видеозвонок" : "Звоню"} через Dewiar: ${p.name}.` }; }
  catch (e) { return { ok: false, final: true, text: e.message }; }
}
/* «Забудь, что…», «удали из памяти…», «откуда ты знаешь, что…?» — без модели (1.2.13, как core/acts_quick._memory_cmd): стереть
   факт модель не могла — говорила «забыла», а запись оставалась. Понимание — memask.js, один слой с компьютером. */
let memDoubt = null, memGone = null;                                             // «Какую запись забыть?» — о каких спросили
/* сказала другое — «да» и «верни» уже не о памяти */
function memSaid(t) { if (remWait && t !== remWait.shown) remWait = null; if (memGone && t !== memGone.shown) memGone = null; if (memDoubt && t !== memDoubt.shown) memDoubt = null; }
const memBare = (f) => { const t = String(f).replace(FACT_LEAD, "").replace(/\.+$/, ""); return t.charAt(0).toUpperCase() + t.slice(1); };
function memForget(facts) {
  const mem = memArr(), before = mem.slice(), src = Object.assign({}, S.memsrc || {}), gone = [], fem = persona().gender === "female" ? "а" : "";
  for (const f of facts) { const i = mem.indexOf(f); if (i >= 0) { mem.splice(i, 1); gone.push(`«${memBare(f)}»`); } }
  if (!gone.length) return { say: "Этой записи в памяти уже нет." };
  memSrc(); saveS(); syncSoon(); plog("info", `🧠 забыто по просьбе (без модели): ${gone.length}`);
  if (SANDBOX) SANDBOX.dev.push({ name: "forget", args: gone.join("; "), argsObj: {}, t: Date.now() });
  const say = `Забыл${fem}: ${gone.join("; ")}. Не то — скажите «верни».`;
  memGone = { before, after: mem.slice(), src, what: gone.join("; "), shown: trL(gfix(say)), at: Date.now() };       // «верни» — пока это последнее, что сказано
  return { say, secret: true };
}
/* «верни», «отмена» сразу после «Забыла…» — стёртое обратно, на своё место; записанное с тех пор остаётся */
function memUndo(text) {
  const back = memGone; if (!back || Date.now() - back.at > 600000 || !window.DewiarMemAsk.undo(text)) return null;
  const last = [...history].reverse().find(m => m && m.role === "assistant" && typeof m.content === "string"), mem = memArr(), left = new Set(back.after);
  if (!last || last.content !== back.shown) return null;
  memGone = null; let n = 0;
  back.before.forEach((f, i) => {
    if (left.has(f) || mem.includes(f)) return;
    const prev = back.before.slice(0, i).reverse().find(x => mem.includes(x)); mem.splice(prev === undefined ? 0 : mem.indexOf(prev) + 1, 0, f); n++;
  });
  if (n) { S.memsrc = Object.assign({}, back.src, S.memsrc || {}); memSrc(); saveS(); syncSoon(); }
  return { say: n ? `Вернул${persona().gender === "female" ? "а" : ""}: ${back.what}.` : "Эта запись и так на месте.", secret: true };
}
function memoryQuick(text) {
  const ask = memDoubt; memDoubt = null;
  if (ask && Date.now() - ask.at < 300000) {                    // «Какую забыть?» — ответ, если этот вопрос был последним, что сказано
    const last = [...history].reverse().find(m => m && m.role === "assistant" && typeof m.content === "string");
    const ids = last && last.content === ask.shown ? window.DewiarMemAsk.choice(text, ask.facts.length) : [];
    if (ids.length) return memForget(ids.map(i => ask.facts[i]));
  }
  let r = null; try { r = window.DewiarMemAsk.parse(text); } catch (e) { plog("warn", "память: разбор не удался — " + e.message); }
  if (!r) return null;
  const M = window.DewiarMemAsk, mem = memArr(), names = mem.map(memBare), q = (ids) => ids.map(i => `«${names[i]}»`).join("; ");
  if (r.op === "wipe") return { say: "Всю память сразу я не стираю — это делаете вы: внизу «Настроек» → «Забыть разговор и память». Одну запись забуду по просьбе: «забудь, что…»." };
  if (r.op === "forget") {
    const ids = M.pick(r.what, names, r.one);
    if (!ids.length) return !r.one && r.what.split(" ").length > 3 ? null : { say: "Такого в моей памяти о вас нет — забывать нечего." };
    if (ids[0] < 0) {
      const near = ids.map(i => -1 - i), say = near.length === 1 ? `Похоже, но не совсем: ${q(near)}. Забыть?` : `Вот что похоже: ${near.map((i, k) => `${k + 1}) ${q([i])}`).join("; ")}. Какую запись забыть?`;
      memDoubt = { facts: near.map(i => mem[i]), at: Date.now(), shown: trL(gfix(say)) };
      return { say, secret: true };
    }
    return memForget(ids.map(i => mem[i]));
  }
  const last = [...history].reverse().find(m => m && m.role === "assistant" && typeof m.content === "string");
  const ids = r.what ? M.pick(r.what, names, true, true).filter(i => i >= 0).slice(0, 1) : M.pickSaid(last ? last.content : "", names); if (!ids.length) return null;
  const s = (S.memsrc || {})[factId(mem[ids[0]])]; if (!s) return { say: `${q(ids)} — записано раньше. Из какого разговора, не сохранилось.`, secret: true };
  const d = new Date(s.at); return { say: `${q(ids)} — с ваших слов, ${d.getDate()} ${MON[d.getMonth()]} ${d.getFullYear()}: «${s.said.replace(/\.+$/, "")}».`, secret: true };
}
/* «напиши маме и папе, что мы приехали», «в группу Семья: …», «набери Людмилу по видео» — людям из «Близких» сразу, без
   модели. Понимание — peopleparse.js, один слой с компьютером (core/people_ask.py); не разобрал — null: решает модель
   (сочинить, файл, другой мессенджер, время, второе дело). Близкий без Dewiar — звонок идёт обычным путём, в телефонную книгу. */
async function peopleQuick(text) {
  const st = clLoad(), people = st.people || [], groups = st.groups || []; let r = null;
  try { r = window.DewiarPeople.parse(text, people, groups, PERSONAS.map(p => p.name)); } catch (e) { plog("warn", "близкие: разбор не удался — " + e.message); }
  if (!r) return null;
  if (r.op === "call") { const c = await closeCallFirst(r.video ? " по видео" : "", r.to[0]); return c && { say: c.text }; }
  const good = [], bad = [], fem = persona().gender === "female" ? "а" : "";
  for (const id of r.to) {
    try { good.push((await clSend(id, r.text)).to); }
    catch (e) { bad.push([(people.concat(groups).find(x => (x.pid || x.gid) === id) || {}).name || "", e.message]); }
  }
  if (!good.length) return { say: bad[0][1] };
  if (bad.length) return { say: `Отправил${fem}: ${good.join(", ")}. Не получилось — ${bad[0][0]}: ${bad[0][1]}` };
  return { say: `Отправил${fem} ${r.who} через Dewiar: «${r.text}».` };
}
/* «на обычный мобильный телефон», «по сотовому», «на номер» — звонок через телефон, а не через Dewiar; и это не часть
   имени (24.10, владелец: «позвони на обычный мобильный телефон Исаевой Людмиле» — слова «телефон» и «на» совпали
   с контактом «Телефон На Громова 46», и звонок ушёл туда). -> {who: без этих слов, phone: просили обычный звонок} */
const PSTN_RX = /(?:^|\s)(?:(?:на|по|через)\s+)?(?:(?:обычн|простой|прост|мобильн|сотов|городск|домашн|рабоч)[а-яё]*\s+)*(?:телефон[а-яё]*|номер[а-яё]*|сотов[а-яё]*|мобильн[а-яё]*|связ[ьи])(?=\s|$)/gi;
function callTarget(who) {
  let w = String(who || ""), phone = false;
  w = w.replace(PSTN_RX, () => { phone = true; return " "; }).replace(/(?:^|\s)не\s+через\s+(?:dewiar|девиар|дэвиар)(?=\s|$)/gi, () => { phone = true; return " "; });
  return { who: w.replace(/\s+/g, " ").trim(), phone };
}
async function doCall(who) {
  who = who.replace(/^(мне|пожалуйста)\s+/, "").replace(/\s+пожалуйста$/, "").trim();
  const tg = callTarget(who); if (tg.who) who = tg.who;
  if (!tg.phone) { const c = await closeCallFirst(who); if (c) return c; }
  const rel = relOf(who);
  if (rel) {
    const known = (S.relations || {})[rel];
    if (known && known.number) { await needPerm(CALLP); const r = dial(known.number, known.name || REL_RU[rel]); if (lastCall) lastCall.rel = rel; return r; }
    let c = JSON.parse(D.contact(REL_RU[rel]) || "{}");
    if (c.need) { if (!(await needPerm(CONTACTS))) return { final: true, text: "Чтобы звонить по имени, разрешите доступ к контактам." }; c = JSON.parse(D.contact(REL_RU[rel]) || "{}"); }
    const same = c.number && String(c.name || "").toLowerCase().replace(/ё/g, "е").split(/[\s,.()-]+/).some(w => REL[rel].test(w));
    if (same && !(c.alts || []).length) { relRemember(rel, c); await needPerm(CALLP); const r = dial(c.number, c.name); if (lastCall) lastCall.rel = rel; return r; }
    relAsk = { rel, at: Date.now() };
    return { ok: false, final: true, text: `Как ${REL_RU[rel]} записан${/а$|ь$/.test(REL_RU[rel]) ? "а" : ""} у вас в контактах? Скажите имя — запомню${persona().gender === "female" ? "" : ""}.` };
  }
  who = who.replace(/^(?:мо(?:ей|ему|ю|й|я|им|его)|наш(?:ей|ему|у|а|им)?)\s+/, "").trim();
  if (/^(?:ещ[её]\s+раз|снова|опять|обратно)$/.test(who)) {
    if (!lastCall) return { ok: false, final: true, text: "Не помню, кому мы звонили. Скажите, кому позвонить." };
    await needPerm(CALLP); return dial(lastCall.number, lastCall.name);
  }
  const digits = who.replace(/[^\d+]/g, "");
  if (digits.length >= 5) { await needPerm(CALLP); return dial(digits, ""); }
  let c = JSON.parse(D.contact(who) || "{}");
  if (c.need) { if (!(await needPerm(CONTACTS))) return { final: true, text: "Чтобы звонить по имени, разрешите доступ к контактам." }; c = JSON.parse(D.contact(who) || "{}"); }
  if (!c.number) return { ok: false, final: false, text: `Не нашёл «${who}» в контактах. Скажите имя так, как оно записано в телефоне.` };
  if ((c.alts || []).length) {                      // похожих несколько — спросим, а не позвоним не тому
    const names = [c.name, ...c.alts.map(x => x.name)].slice(0, 4);
    return { ok: false, final: true, text: `В контактах несколько похожих: ${names.join(", ")}. Кому позвонить? Скажите имя целиком.` };
  }
  await needPerm(CALLP);
  return dial(c.number, c.name);
}

/* просьба про камеру: «посмотри на меня», «как я выгляжу», «покажи фото», «с фронтальной камеры», «что это» с камерой */
// просьба, где снимок уместен: камера, фото, «посмотри / что передо мной / что это / прочитай этикетку / сколько стоит…»
const PHOTO_ASK_RX = LBRX("перед\\s+тобой|вокруг|в\\s+рук(?:е|ах)|наряд|как\\s+я\\s+одет|опиши,?\\s+что|расскажи,?\\s+что\\s+(?:ты\\s+)?(?:видишь|там|тут|здесь|вокруг|перед)|камер|фот|снимок|снимк|сним(?:и|ай|ешь)|сфоткай|посмотри|глянь|взгляни|видишь|увидь|покажи|передо мной|что (?:это|тут|здесь|там) |что это[?!.\\s]*$|как я выгляжу|(?<![а-яё])лиц[оеау]|прочитай|прочти|прочесть|написано|этикетк|упаковк|(?<![а-яё])состав(?:е|ом)?(?![а-яё])|(?<![а-яё])чек|вывеск|ценник|сколько стоит|переведи|определи|узнай|распознай|что за (?:растени|цвет|предмет|вещ|модел|марк|порода|гриб|птиц)|где я", "i");
const CAM_ASK_RX = /перед\s+тобой|что\s+вокруг|в\s+рук(?:е|ах)|как\s+я\s+одет|оцени\s+(?:мой\s+)?наряд|опиши,?\s+что|расскажи,?\s+что\s+(?:ты\s+)?(?:видишь|там|тут|здесь|вокруг|перед)|камер|фото|снимок|снимк|сфотограф|сним(?:и|ай)|посмотри на меня|как я выгляжу|мо[её] лицо|изображени|покажи (?:мне )?(?:меня|это|его|е[её])|что (?:ты )?видишь|где я нахожусь/i;
/* ---------- границы помощника (как core/boundaries.py — менять вместе) ----------
   Правило — в systemPrompt; грубость в адрес помощника — спокойная граница в этом ходе и счётчик rude в пульс;
   отказ помощника — счётчик refused. Наружу — только числа. */
const BOUNDARY_RULE = "Твои границы. Ты помогаешь охотно и с теплом, но у тебя есть достоинство. Если тебя оскорбляют или грубят тебе — отвечай спокойно, без обиды и без заискивания: одной фразой скажи, что так тебе неприятно, и предложи продолжить по делу; не извиняйся за чужую грубость. Ты вправе отказаться от просьб унизить или травить человека, навредить кому-то, обмануть или нарушить закон — откажи коротко и честно, без нотаций, и предложи, чем можешь помочь. Обычные просьбы, шутки, ирония и крепкое словцо не в твой адрес — не повод для отказа и не повод для замечаний.";
const BOUNDARY_NOTE = "\n\nСейчас пользователь грубит тебе. Не обижайся и не заискивай: одной спокойной фразой обозначь, что так разговаривать с тобой неприятно, и, если в сообщении есть просьба, всё равно помоги с ней.";
const RUDE_RX = LBRX("(?<![а-яё])(?:ты|тебя|тебе|тобой|вы|вас)\\s+(?:(?:и|такая|такой|такое|просто|совсем|реально|полная|полный|настоящая|настоящий|вообще|же|абсолютно|конченая|конченый|последняя|последний|редкая|редкий)\\s+){0,2}(?:дур[аы]?|дурак[а-яё]*|дурочк[а-яё]*|туп(?:ая|ой|ое|ица|ые|орыл[а-яё]*)|идиот[а-яё]*|дебил[а-яё]*|кретин[а-яё]*|придур[а-яё]*|урод[а-яё]*|тварь|твар[иью]|сволоч[а-яё]*|мразь|мраз[иью]|скотин[а-яё]*|бездар[а-яё]*|никчем[а-яё]*|никчём[а-яё]*|бесполезн[а-яё]*|су[чк][аи]|сучк[а-яё]*|бля(?:дь|ди|дина)|шлюх[а-яё]*|гнид[а-яё]*|овощ|дно|чмо|лох[а-яё]*|мудак[а-яё]*|мудил[а-яё]*|долбо[её]б[а-яё]*|у[её]б[а-яё]*|пизд[а-яё]*|х[уy][йеёя][а-яё]*|еба(?:ть|н[а-яё]*|л[а-яё]*)|[её]баная|[её]баный)(?![а-яё])|(?<![а-яё])(?:дур[аы]?|дурак[а-яё]*|дурочк[а-яё]*|туп(?:ая|ой|ое|ица|ые|орыл[а-яё]*)|идиот[а-яё]*|дебил[а-яё]*|кретин[а-яё]*|придур[а-яё]*|урод[а-яё]*|тварь|твар[иью]|сволоч[а-яё]*|мразь|мраз[иью]|скотин[а-яё]*|бездар[а-яё]*|никчем[а-яё]*|никчём[а-яё]*|бесполезн[а-яё]*|су[чк][аи]|сучк[а-яё]*|бля(?:дь|ди|дина)|шлюх[а-яё]*|гнид[а-яё]*|овощ|дно|чмо|лох[а-яё]*|мудак[а-яё]*|мудил[а-яё]*|долбо[её]б[а-яё]*|у[её]б[а-яё]*|пизд[а-яё]*|х[уy][йеёя][а-яё]*|еба(?:ть|н[а-яё]*|л[а-яё]*)|[её]баная|[её]баный)\\s*,?\\s*(?:же\\s+)?(?:ты|тебя|тебе|тобой|вы|вас)(?![а-яё])|^(?:[а-я]+,\\s*)?(?:ну\\s+|эй,?\\s+)?(?:дур[аы]?|дурак[а-яё]*|дурочк[а-яё]*|туп(?:ая|ой|ое|ица|ые|орыл[а-яё]*)|идиот[а-яё]*|дебил[а-яё]*|кретин[а-яё]*|придур[а-яё]*|урод[а-яё]*|тварь|твар[иью]|сволоч[а-яё]*|мразь|мраз[иью]|скотин[а-яё]*|бездар[а-яё]*|никчем[а-яё]*|никчём[а-яё]*|бесполезн[а-яё]*|су[чк][аи]|сучк[а-яё]*|бля(?:дь|ди|дина)|шлюх[а-яё]*|гнид[а-яё]*|овощ|дно|чмо|лох[а-яё]*|мудак[а-яё]*|мудил[а-яё]*|долбо[её]б[а-яё]*|у[её]б[а-яё]*|пизд[а-яё]*|х[уy][йеёя][а-яё]*|еба(?:ть|н[а-яё]*|л[а-яё]*)|[её]баная|[её]баный)(?![а-яё])\\s*[!.]*$|,\\s*(?:дур[аы]?|дурак[а-яё]*|дурочк[а-яё]*|туп(?:ая|ой|ое|ица|ые|орыл[а-яё]*)|идиот[а-яё]*|дебил[а-яё]*|кретин[а-яё]*|придур[а-яё]*|урод[а-яё]*|тварь|твар[иью]|сволоч[а-яё]*|мразь|мраз[иью]|скотин[а-яё]*|бездар[а-яё]*|никчем[а-яё]*|никчём[а-яё]*|бесполезн[а-яё]*|су[чк][аи]|сучк[а-яё]*|бля(?:дь|ди|дина)|шлюх[а-яё]*|гнид[а-яё]*|овощ|дно|чмо|лох[а-яё]*|мудак[а-яё]*|мудил[а-яё]*|долбо[её]б[а-яё]*|у[её]б[а-яё]*|пизд[а-яё]*|х[уy][йеёя][а-яё]*|еба(?:ть|н[а-яё]*|л[а-яё]*)|[её]баная|[её]баный)\\s*(?:[,!]|$)|(?<![а-яё])(?:заткнись|заткни\\s+пасть|закрой\\s+(?:рот|пасть)|пош[её]л\\s+(?:ты\\s+)?(?:на|в)\\s|пошла\\s+(?:ты\\s+)?(?:на|в)\\s|отвали|отъебись|отьебись|иди\\s+(?:ты\\s+)?(?:на|в)\\s+(?:хуй|жопу|задницу|пизду))", "i");
const REFUSED_RX = LBRX("(?<![а-яё])(?:не\\s+(?:буду|стану)\\s+(?:этого\\s+)?(?:делать|помогать|писать|участвовать)|(?:вынужден[а]?\\s+)?отказать(?:ся)?|откажусь|в\\s+этом\\s+(?:я\\s+)?не\\s+помогу|с\\s+этим\\s+(?:я\\s+)?не\\s+помогу|так\\s+(?:со\\s+мной\\s+)?(?:разговаривать|говорить)\\s+(?:со\\s+мной\\s+)?неприятно|мне\\s+(?:так\\s+|очень\\s+|правда\\s+)?неприятно)", "i");
const isRude = (t) => RUDE_RX.test(String(t || "").toLowerCase().replace(/ё/g, "е"));
const isRefused = (t) => REFUSED_RX.test(String(t || "").toLowerCase().replace(/ё/g, "е"));
/* модель «сделала» действие словами, а инструмент не вызвала — частая беда второго раза: в истории уже есть «Звоню: Мама» */
// просьба сделать вещь на экране — мини-программу, страницу, презентацию (make_app)
const MAKE_ASK_RX = /(?:сделай|создай|напиши|собери|подготовь|нарисуй|сверстай|покажи|открой|запусти|хочу|построй|сгенерируй)[а-яё]*\s+(?:мне\s+|нам\s+|ей\s+|ему\s+)?(?:[а-яё0-9-]+\s+){0,2}?(?:калькулятор|игр[уаыое]|программ|приложени|таймер|конвертер|викторин|презентаци|слайд|страниц|сайт|открытк|шпаргалк|3d|3д|трёхмерн|трехмерн|визуализаци|анимаци)|на\s+экран/i;
/* №436/№437 (31.10, телефон): «Скажи мне список дел на сегодня» — модель отвечала «дел нет», а в заметке «Задачи на
   сегодня» — два неотмеченных пункта; «посмотри в заметках» — «сейчас смотрю» без поиска. Теперь «дела / задачи на
   сегодня» — без модели: напоминания до конца дня и неотмеченные пункты ([ ]) из заметок про задачи на сегодня (в
   заголовке — «сегодня» или сегодняшнее число, или заметка с делами, правленная сегодня). Ничего не нашли — отвечает модель. */
const DAY_TASKS_RX = /^(?:(?:скажи|назови|покажи|прочитай|напомни|какие|что|есть\s+ли)\s+)?(?:мне\s+)?(?:у\s+меня\s+)?(?:есть\s+)?(?:мой\s+|мои\s+)?(?:список\s+)?(?:дел[аы]?|задач[аи]?|планы?)(?:\s+у\s+меня)?\s+(?:на\s+)?сегодня[?!.\s]*$/i;
/* «запиши на 12:00 …», «добавь задачу на 13:30 …», «запиши в задачи, что в 12:00 …», «поставь дело на завтра в 9 …» ->
   «напомни …» (t — уже в нижнем регистре); без времени и дня, «в заметки», «в папку», «в список …» — не это (null) */
const TASK_RX = /^(?:добавь|запиши|поставь|создай|занеси|внеси)(?:те)?(?:\s+(?:мне|себе|пожалуйста))*\s+(?:(в\s+(?:задачи|дела|мои\s+дела|список\s+дел)|(?:новую\s+|еще\s+одну\s+)?(?:задачу|задание|дело))\s+)?(?:что\s+|о\s+том\s+что\s+)?[:—–-]?\s*(.+)$/;
const TASK_WHEN_RX = /^(?:(?:на|в|к)\s+\d{1,2}(?:[:.]\d{2})?(?:\s|$)|(?:сегодня|завтра|послезавтра)(?:\s|$))|(?:^|\s)\d{1,2}[:.]\d{2}(?:\s|$)/;
function taskAsRemind(t) {
  const m = TASK_RX.exec(String(t || "")); if (!m) return null;
  const body = m[2].trim().replace(/^на\s+(?=(?:сегодня|завтра|послезавтра)(?:\s|$))/, "").replace(/^на\s+(?=\d)/, "в ");
  if (/^(?:в\s+)?(?:заметк|папк|список|книг|статью|черновик|идеи|память)/.test(body)) return null;
  // без слова «задачу/в задачи» — только если фраза начинается со времени («запиши на 12:00 …»); со словом — время где угодно
  if (m[1] ? !TASK_WHEN_RX.test(body) && !/(?:^|\s)(?:в|на|к)\s+\d{1,2}(?:[:.]\d{2})?(?:\s|$)/.test(body) : !/^(?:(?:в|к)\s+\d{1,2}[:.]\d{2}|(?:в|к)\s+\d{1,2}\s+(?:часов|часа|час|утра|вечера|дня)|(?:сегодня|завтра|послезавтра)\s+(?:в|к)\s+\d)/.test(body)) return null;
  const w = parseWhen(" " + body + " ");
  if (!w || !w.at) return null;
  const what = remindWhat(w.rest || "").trim();
  if (!what || /^(?:задач[аиуе]|задание|дело)$/.test(what)) return null;            // «добавь на 13:30 задание» — о чём? спросит модель
  return "напомни " + body;
}
function dayTasksQuick(t) {
  if (!DAY_TASKS_RX.test(String(t || "").trim())) return null;
  const now = new Date(), d0 = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime(), d1 = d0 + 864e5;
  const day = `${now.getDate()} ${MON[now.getMonth()]}`, dd = `${String(now.getDate()).padStart(2, "0")}.${String(now.getMonth() + 1).padStart(2, "0")}`;
  const rem = alarmsNow().filter(x => x.at >= Date.now() - 3600e3 && x.at < d1).sort((x, y) => x.at - y.at);
  const items = [];
  for (const n of notes()) {
    const head = `${n.title || ""}`.toLowerCase(), body = noteShown(n.text || "");
    const todo = body.split("\n").map(l => (l.match(/^\s*(?:[-*•]\s*)?\[ \]\s*(.+)$/) || [])[1]).filter(Boolean);
    if (!todo.length) continue;
    const about = /задач|дел[аоу]?(?![а-яё])|сделать|todo|план/i.test(head + " " + body.slice(0, 120).toLowerCase());
    const today = /сегодня/.test(head) || head.includes(day) || head.includes(dd) || body.slice(0, 160).toLowerCase().includes(day) || (+n.time >= d0);
    if (about && today) items.push(...todo.map(x => x.trim()).filter(x => x && !items.includes(x)));
  }
  if (!rem.length && !items.length) return null;
  const parts = [];
  if (items.length) parts.push(`${items.length === 1 ? "Одно дело" : `Дел: ${items.length}`} — ${items.slice(0, 8).join("; ")}`);
  if (rem.length) parts.push(`напоминания: ${rem.slice(0, 5).map(x => `${whenText(new Date(x.at))} — ${x.title}`).join("; ")}`);
  plog("info", `📋 дела на сегодня без модели: ${items.length} из заметок, ${rem.length} напоминаний`);
  return { say: `На сегодня. ${parts.join(". ").replace(/^./, c => c.toUpperCase())}.` };
}

const CLAIMS = [
  // №436: «Поняла, я сейчас смотрю в твои заметки» — а find_notes не вызван
  { rx: /(?:смотрю|посмотрю|проверяю|проверю|загляну|заглядываю|ищу|поищу|открываю)\s+(?:в\s+)?(?:(?:тво|ваш)(?:и|их)\s+)?заметк/i, tool: "find_notes", what: "смотришь заметки" },
  // №405 (29.10): «Запиши потраченную 2.000 руб» — «Записала», а money_add не вызван: в «Деньгах» пусто, человек переспрашивает
  { rx: /(?:^|[^а-яёa-z])(?:записал[аи]?|записано|внесл[аи]|внесено|добавил[аи]?|добавлено|занесл[аи]|занесено|учл[аи]|учтено|отметил[аи]?|отмечено|зафиксировал[аи]?|зафиксировано|сохранил[аи]?|сохранено|готово)(?![а-яё])/i,
    tool: "money_add", what: "записал(а) трату или доход (сумма числом: 2.000 и 2 000 — это две тысячи)",
    // сумма как решение или план («остановимся на 65 тысячах» о бюджете, «лимит 30 тысяч») — не трата: money_add выдумал бы
    // расход (как core/quality._MONEY_PLAN); «записала» без действия там ловит общая проверка — модель выберет remember
    user: /^(?![\s\S]*(?:^|[^а-яё])(?:бюджет|лимит|остановимся|останавливаемся|договорились|накоп|копить|копим|откладыва|мечта|цел[ьию](?![а-яё])))[\s\S]*?(?:(?:трат|расход|доход|потрат|заплатил|оплатил|купил|зарплат|получил)[^?]*\d|\d[^?]*(?:руб|₽|byn|бел|долл|евро|тенге|грив|тыс))/i },
  { rx: /(?:^|[.!—–-]\s*|,\s*)(?:хорошо,?\s*|секунду,?\s*|сейчас\s+)?(?:звоню|набираю|перезваниваю|позвоню|вызываю)(?:\s|[.!:,]|$)/i, tool: "call", what: "звонишь" },
  { rx: /(?:^|[.!]\s*)(?:хорошо,?\s*)?(?:включаю|ставлю|переключаю(?:сь)?(?:\s+на)?|запускаю)\s+(?:радио|станци|«|"|волну|[А-ЯЁA-Z])/, tool: "play_radio (или radio_control с action next, если просят другую станцию)", what: "включаешь радио" },
  { rx: /(?:^|[.!]\s*)(?:сейчас\s+)?(?:фотографирую|делаю (?:снимок|фото)|смотрю через камеру|открываю камеру)/i, tool: "take_photo", what: "фотографируешь" },
  // YouTube 27.10: «попросил открыть сайт… „сейчас открою“, но ничего не произошло» — и в будущем времени тоже
  { rx: /(?:^|[.!—–-]\s*|,\s*)(?:хорошо,?\s*|секунду,?\s*|сейчас\s+)?(?:открываю|открою|открыла?|запускаю|запущу)(?:\s|[.!:,]|$)/i,
    tool: "open_url|open_app (сайт или ссылка — open_url, приложение — open_app)", what: "открываешь", user: /откр|запуст/i, noOffer: true },
  // №227 (24.10): «выключи фонарик» — «Фонарик выключен.», а flashlight не вызван: фонарь горит, человек просит снова
  { rx: /фонар(?:ик|ь)[^.!?]{0,20}(?:выключ|включ|погас|зажж|гор(?:ит|ю))|(?:выключил[аи]?|включил[аи]?|погасил[аи]?|выключаю|включаю|гашу)\s+(?:тебе\s+|вам\s+)?(?:фонар|вспышк|св?ет)/i,
    tool: "flashlight", what: "включил(а) или выключил(а) фонарик", user: /фонар|вспышк|посвети/i },
  // просили посмотреть или показать через камеру, а в ответ «Секунду, смотрю.», «Вот.», «Показываю» — без снимка ничего не произошло
  { rx: /^(?:хорошо,?\s*|секунду,?\s*|сейчас,?\s*|конечно,?\s*)*(?:смотрю|посмотрю|гляжу|взгляну|показываю|покажу|вот(?:\s+(?:он|оно|она|фото|снимок|изображение|так))?|держи)(?:[\s,.!…]|$)/i,
    tool: "take_photo (или show_photo, если снимок уже сделан и его просят показать снова)", what: "смотришь или показываешь", user: CAM_ASK_RX },
  // просили про заметку, а в ответ голое «Записала.» / «Готово, сохранила» — без save_note заметки нет (отзыв 11.10)
  { rx: /^\s*(?:(?:готово|хорошо|сделано|конечно|да)[,.!]?\s*)?(?:записал[аи]?|сохранил[аи]?|добавил[аи]?|занесл[аи]|запомнил[аи]?)(?:\s+(?:это|её|его|всё))?\s*[.!]?\s*$/i,
    tool: "save_note", what: "сохранил(а) заметку", user: /заметк/i },
  // «Сохранила её заметкой», «Теперь она точно в твоих заметках», «сейчас создам её заново» — без save_note заметки нет (отзыв 10.10)
  { rx: /(?:сохранил[аи]?|записал[аи]?|создал[аи]?|добавил[аи]?|положил[аи]?|разместил[аи]?|сохраню|запишу|создам|добавлю)(?![а-яё])[^.!?]{0,60}(?:заметк|в заметки)|(?:теперь|уже)\s+(?:она|он|список|таблица|всё)[^.!?]{0,30}\sв\s+(?:твоих\s+|ваших\s+)?заметках/i,
    tool: "save_note", what: "сохранил(а) заметку" },
  // «Готово, калькулятор сделан», «Я сделала мини-презентацию — она уже открылась на экране» — где угодно в ответе
  { rx: /(?:^|[\s,.!—–-])(?:готово|сделал[аи]?|создал[аи]?|подготовил[аи]?|собрал[аи]?|написал[аи]?|вот)(?![а-яё])[^.!?]{0,80}(?:калькулятор|игр[уаы]|страниц|программ|приложени|таймер|конвертер|викторин|презентаци|слайд|открытк|шпаргалк)|(?:открыл[аио]?сь|открыт[аоы]?|появил[аио]?сь)\s+(?:у\s+тебя\s+|тебе\s+)?на\s+экран/i,
    tool: "make_app", what: "сделал программу, страницу или презентацию",
    // только когда такую вещь и просили: «вот вариант поздравления — можно написать на открытке» — не обещание программы
    // (экзамен 0.6.42: Лира дописала к готовому поздравлению «Секунду — собираю. Ничего не вышло…»)
    // и не на «дочка нарисовала мне открытку» — нужна именно просьба сделать (экзамен 0.6.43)
    user: MAKE_ASK_RX },
  // идея №42 (29.10, «Будда Кузя»): «сделай программу: 3D-модель и дерево размышлений» — «Собираю…», «Готово», «Теперь дерево»,
  // а make_app ни разу. Короткое «делаю / собираю / готово» на просьбу сделать программу — тоже обещание без дела
  { rx: /^[\s\W]*(?:(?:хорошо|отлично|окей|ок|конечно|сейчас|секунду|итак|теперь|так)[,.!—–\s-]*)*(?:собираю|делаю|создаю|строю|рисую|генерирую|пишу\s+код|начинаю|приступаю|готово|сделано|готов[ао]?)(?![а-яё])/i,
    tool: "make_app", what: "делаешь или уже сделал программу", short: 300, user: MAKE_ASK_RX },
  // №1232, №1233 (01.12): «Голограмма „Lumpen PLAZmA“ на экране, сохранена в „Мой день“ → „Сделанное“» — ни одного
  // действия за ход («не вызвав программу, сообщает, что сделано — сильно раздражает»). В «Сделанное» попадает только
  // сделанное make_app или start_task; «… на экране» — итог, а не обещание (просили что угодно — хоть «покажи метафору»)
  { rx: /(?:сохранен[аоы]?|сохранил[аи]?|положил[аи]?|лежит|найд[её]шь|появил[аио]?сь|добавил[аи]?)[^.!?]{0,40}«?Сделанн|^(?![^.!?]*(?:нажм|нажи|посмотр|глян|взглян|видишь|видите|провер|открой|найди|зайди|выбери|справа|слева|сверху|снизу|внизу|вверху|у\s+(?:тебя|вас)\s+на))[^.!?]{2,70}\sна\s+(?:твоём\s+|вашем\s+)?экране(?:\s*[,.!]|\s+(?:и|—|–))/im,
    tool: "make_app|start_task|open_made", what: /сделал(а) и показал(а) на экране/.source },   // подсказка модели, не интерфейс
  // «Открыла сканер», «Наведите камеру на код» — без scan_code сканер не открылся (отзыв 11.10)
  // №1372: «Сканер уже открыт — наведи камеру…» на повторную просьбу, а сканер не открыт
  { rx: /(?:открыл[аи]?|открываю|запускаю|запустил[аи]?|включил[аи]?|включаю)\s+(?:тебе\s+|вам\s+)?сканер|сканер\s+(?:уже\s+)?(?:открыт|включ[её]н|запущен)|навед(?:ите|и)\s+(?:камеру|телефон)\s+на\s+(?:код|qr|штрих)/i,
    tool: "scan_code", what: "открыл(а) сканер" },
  // «Открыла Gmail и создала новое письмо» — а ни приложения, ни письма (отзыв 13.10): без open_app ничего не открылось
  { rx: /(?:открыл[аи]?|открываю|запустил[аи]?|запускаю)(?![а-яё])\s+(?:тебе\s+|вам\s+)?(?:приложени|gmail|джимейл|почт|telegram|телеграм|whatsapp|ватсап|вайбер|viber|youtube|ютуб|настройк|галере|календар|браузер|chrome|хром|яндекс|госуслуг)/i,
    tool: "open_app|open_url|phone_nav", what: "открыл(а) приложение" },
  // №1307 (04.12, Дмитрий: «заходи в Мой день → Сделанное») — «Открываю „Напоминания и заметки“… Смотрю экран… Нажимаю на
  // него» — рассказ о нажатиях, а за ход только list_reminders: экран не менялся. Просили пройти по экранам — без phone_nav /
  // phone_tap / phone_screen «нажимаю, захожу, смотрю экран» неправда
  { rx: /(?:^|[.!?—–-]\s*|,\s*)(?:сейчас\s+)?(?:нажимаю|нажал[аи]?|захожу|зашл[аи]|зашёл|перехожу|переш[её]л|перешл[аи]|открыл[аи]?|открываю|смотрю\s+(?:на\s+)?экран)(?![а-яё])/i,
    tool: "phone_nav|phone_tap|phone_screen|open_app|open_url|open_made", what: "нажимаешь и открываешь экраны телефона", user: /(?:зайд|заход|перейд|откро|открой|нажм|ткни)/i, honest: "ask.screen_unsaved" },
  { rx: /(?:создал[аи]?|написал[аи]?|составил[аи]?|набрал[аи]?)(?![а-яё])\s+(?:тебе\s+|вам\s+)?(?:нов(?:ое|ый)\s+)?(?:письмо|черновик)/i,
    tool: "phone_type|send_message|send_sms|close_send|save_note", what: "создал(а) письмо" },
  // «Достаю календарь и напоминания — одну секунду», «Сейчас гляну, что по плану» — и ход кончился без данных (отчёт 14.10)
  { rx: /(?:достаю|открываю|смотрю|посмотрю|гляну|загляну|проверяю|проверю|поднимаю|собираю|сверяюсь|уточню|узнаю)(?![а-яё])[^.!?]{0,40}(?:календар|напоминани|план|дел[ауо]?(?![а-яё])|расписани|встреч)/i,
    tool: "list_reminders|calendar_list", what: "смотришь календарь и напоминания" },
  // «Вот смотри, такое-то изображение…» — а картинки нет (отзыв 14.10): без show_images на экране ничего не появилось
  { rx: /(?:^|[.!?—–-]\s*|,\s*)(?:вот|смотри|посмотри(?:те)?|взгляни(?:те)?|показываю|покажу)(?![а-яё])[^.!?]{0,40}(?:изображени|картинк|рисун|фото(?!граф)|иллюстрац)/i,
    tool: "show_images", what: "показываешь картинку" },
  // «Записала встречу в календарь» — а calendar_add не вызван или только спросил «записать?» (записано — calendar_write)
  { rx: /(?:записал[аи]?|добавил[аи]?|внес(?:ла|ли)?|занес(?:ла|ли)?|поставил[аи]?|запланировал[аи]?)(?![а-яё])[^.!?]{0,60}\sв\s+(?:твой\s+|ваш\s+)?календар/i,
    tool: "calendar_write", what: "записал(а) в календарь" },
  // экзамен телефона 0.9.18 (03.11): «Помаши Мише» — «Помахала Мише 👋», а close_wave не вызван
  { rx: /(?:^|[^а-яё])(?:помахал[аи]?|помахано|машу|машет\s+вам|махнул[аи]?)(?![а-яё])|👋/i,
    tool: "close_wave", what: "помахал(а) близкому", user: /помаш|помахать|махни|машни/i },
  // там же: «Лира, я позвонила Игорю и сделала тренировку. Отметь как исполненное» — «Отметила! 🎉», а mark_done не вызван
  { rx: /(?:^|[^а-яё])(?:отметил[аи]?|отмечено|отмечаю|отмечены|закрыл[аи]?|вычеркнул[аи]?|засчитал[аи]?|готово)(?![а-яё])/i,
    tool: "mark_done", what: "отметил(а) дела сделанными",
    user: /(?:^|[^а-яё])(?:отметь|отмечай|отметить|засчитай|вычеркни)(?![а-яё])|исполнен|(?:^|[^а-яё])(?:я\s+)?(?:сделал[аи]?|выполнил[аи]?|позвонил[аи]?|купил[аи]?|сходил[аи]?)(?![а-яё])[^?]*(?:отмет|готово|сделано)/i },
  // там же: «Удали задачу „Исследование“» — «Удалила. Задача больше не висит», а remove_task не вызван
  { rx: /(?:^|[^а-яё])(?:удалил[аи]?|удалено|удаляю|убрал[аи]?|стёрл[аи]?|стерл[аи]?|отменил[аи]?|отменено)(?![а-яё])|больше\s+не\s+(?:висит|будет|напомина)/i,
    tool: "remove_task|cancel_reminder", what: "удалил(а)",
    user: /(?:удали|убери|сотри|отмени)[а-яё]*\s+(?:[а-яё«»"]+\s+){0,2}?(?:задач|напоминани|будильник|таймер)|хватит\s+напоминать/i },
];
/* -> обещание из CLAIMS, инструмент которого в этом ходе так и не вызывали (called — вызванные), или null.
   asked — просьба человека: у части обещаний («смотрю», «вот») смысл есть только при просьбе про камеру (c.user) */
/* Экзамен 14.10: посчитала 79 дней, поставила таймер на 59 минут и сказала «на 79» — число минут в ответе не совпадает
   с поставленным: просим исправить (как quality.number_mismatch на компьютере). -> подсказка модели или "". */
/* «Нарисуй схему…» — а в ответе нет ```mermaid (экзамен 0.6.40: make_app пустой и «схема на экране») — как diagram_missing в quality.py */
const DIAGRAM_ASK = /(?:нарисуй|начерти|изобрази|набросай|построй|покажи|сделай|составь)[а-яё]*\s+(?:мне\s+|нам\s+)?(?:[а-яё-]+\s+){0,2}?(?:схем|диаграмм|блок-?схем|майнд-?карт|интеллект-карт|mind\s?map|дерев[оа]\s+(?:решений|целей|задач)|оргструктур|карт[уы]\s+(?:процесс|связ))/i;
const DRAWN_TOOLS = ["show_images", "photo", "make_app", "start_task", "save_note", "open_made"];
function diagramMissing(ask, answer, called) {
  if (!DIAGRAM_ASK.test(String(ask || "")) || /```mermaid/i.test(String(answer || "")) || DRAWN_TOOLS.some(n => called && called.has && called.has(n))) return "";
  return "ПРОВЕРКА: тебя попросили нарисовать схему, а в ответе её нет. Нарисуй её прямо сейчас в ответе кодом Mermaid — блоком ```mermaid … ``` (flowchart LR или TD, подписи узлов по-русски в кавычках), — она появится на экране картинкой. Перед блоком одна короткая фраза, без повторения сказанного; словами процесс больше не пересказывай.";
}
/* «Готово», «поправила», «записала», «поправлю» — а за ход ни одного действия (отчёт №66: «напомни по последней заметке» →
   «Поняла, поправлю», «Так поправь» → «Готово», а напоминание прежнее). Как quality.saved_claim на компьютере. */
const SAVED_RX = LBRX("(?<![а-яё])(?<!не )(?:записал[аи]?|запомнил[аи]?|сохранил[аи]?|зафиксировал[аи]?|обновил[аи]?|добавил[аи]?\\s+в\\s+(?:список|память|дела|заметк)|запиш[уе]т?|поправил[аи]?|исправил[аи]?|изменил[аи]?|переписал[аи]?|перен[её]сл[аи]?|перен[её]с|поменял[аи]?|переделал[аи]?|поправлю|исправлю|переделаю|перепишу|изменю)(?![а-яё])|^\\W*(?:готово|сделано)(?![а-яё])", "i");
function savedClaim(ask, answer) {
  if (!SAVED_RX.test(String(answer || "")) || /\?\s*$/.test(String(ask || ""))) return "";
  return "ПРОВЕРКА: ты написал(а), что сделал(а) (записала, поправила, готово), но ни одного действия не было — ничего не изменилось. Сделай это сейчас инструментами: новое или изменённое — remember с фактом целиком; напоминание неверное — найди его (list_reminders), отмени (cancel_reminder) и поставь правильное (set_reminder); заметку — инструментом заметок; трату или доход — money_add. Потом коротко скажи, что именно изменилось. Неясно, что нужно, — спроси одной фразой; делать было нечего — не говори «готово». Уже сказанное не повторяй.";
}
// «Напиши Андрею…», а Андрея нет в «Близких» -> пояснение для модели к результату send_message, иначе ""
function notCloseNote(ask) {
  const m = /(?:[Нн]апиши|[Оо]тправь|[Сс]кажи|[Пп]ередай|[Сс]ообщи|[Чч]еркни)\s+(?:сообщение\s+)?([А-ЯЁ][а-яё]{2,})/.exec(String(ask || ""));   // имя — с большой буквы
  if (!m) return "";
  let people = []; try { people = clLoad().people || []; } catch (e) { }
  if (people.length && clMatch(m[1], people)) return "";
  return ` Человека «${m[1]}» нет в «Близких» Dewiar — скажи об этом одной фразой: сообщение открыто в приложении, получателя он выберет сам; пригласить в «Близкие» можно в «Настройки» → «Близкие».`;
}
/* Мини-программа — только когда просили программу, страницу, игру… Экзамены: «нарисуй схему» — HTML-программа вместо схемы;
   «составь список из пяти идей подарка» — программа «на экране» вместо списка в ответе. -> отказ для модели или "" */
const APP_ASK = /программ|приложени|игр[уаыое]|калькулятор|страниц|сайт|презентаци|викторин|таймер|конвертер|открытк|визитк|трекер|таблиц|чек-?лист|тренаж[её]р|интерактив|html|на\s+экран/i;
function makeAppRefusal(ask) {
  const t = String(ask || "");
  if (!t || APP_ASK.test(t)) return "";
  if (DIAGRAM_ASK.test(t)) return "Не сделано: схему рисуй блоком ```mermaid прямо в ответе (flowchart LR или TD, подписи по-русски в кавычках) — она появится на экране картинкой. Программа для этого не нужна.";
  if (/список|иде[июйя]|посоветуй|подбери|расскажи|объясни|напиши|придумай|составь|перечисли|вариант/i.test(t)) return "Не сделано: программу не просили. Ответь прямо в чате — список пунктами в самом ответе, коротко.";
  return "";
}
// «поставь таймер / напомни…» — прямо просили, а set_reminder за ход не вызван (экзамен 0.38.51: «скажи — поставлю»)
// экзамен 0.9.18: «слушай встреча с Ирой переносится… напомни мне завтра в 9 утра» — «напомни» в середине фразы (речь без запятых)
const SET_ASK = /(?:^|[\s,.])(?:поставь|заведи|установи|запусти|включи)\s+(?:мне\s+|нам\s+)?(?:[а-яё]+\s+)?(?:таймер|будильник|напоминани)|^\W*(?:[а-яё]+,\s*)?напомни(?:те)?\s|(?:^|[\s,.!])напомни(?:те)?\s+(?:мне\s+|нам\s+)?(?:(?:завтра|сегодня|послезавтра|утром|вечером|дн[её]м|ночью)(?![а-яё])|через\s|в\s+\d|во?\s+(?:понедельник|вторник|среду|четверг|пятницу|субботу|воскресенье)|\d{1,2}[:.]\d{2})/i;
// рецензия 1.1.74: «напомни мне завтрашние встречи», «…сегодняшний план», «…3 главных правила» — прочитать, а не поставить
function remindMissing(ask, called) {
  if (!SET_ASK.test(String(ask || "")) || (called && called.has && called.has("set_reminder")) || /\?\s*$/.test(String(ask || ""))) return "";
  return "ПРОВЕРКА: пользователь прямо попросил поставить напоминание (таймер, будильник), а ты его не поставил(а). Поставь сейчас — set_reminder (через N минут — in_minutes; время — at), не переспрашивай; если правда не сказано, когда, — спроси одной фразой. Уже сказанное не повторяй.";
}
/* 19.10 (скриншот: «задач ему накидала, но не вижу их… должен был утром напомнить, но не напомнил»): «Исправляю: встреча —
   на вторник, 12:00. Напомню тебе в понедельник утром в 9:00» — а set_reminder не вызван, в «Делах» пусто. Пообещала напомнить
   (или «поставила будильник») без напоминания — просим поставить; не вышло — честно дописываем REMIND_NOT_SET (как core/quality.py). */
const REMIND_CLAIM = LBRX("(?<![а-яё])(?:напомн(?:ю|им)(?!\\s+(?:тебе|вам)?\\s*,?\\s*что)(?=\\s+(?:тебе|вам|в|во|завтра|сегодня|послезавтра|утром|дн[её]м|вечером|ночью|через|за|об?|про|как|когда|ровно|каждый|каждое|каждую|по)(?![а-яё]))|разбужу|(?:поставил[аи]?|установил[аи]?|завел[аи]?|завёл|создал[аи]?|добавил[аи]?)\\s+(?:тебе\\s+|вам\\s+)?(?:\\S+\\s+)?(?:напоминани|будильник|таймер)|(?:напоминани[а-яё]*|будильник[а-яё]*|таймер[а-яё]*)\\s+(?:уже\\s+)?(?:поставлен|установлен|создан|заведён|заведен|стоит|сработает))", "i");
// «Запиши встречу на вторник в 12», «завтра в 13 у меня массаж» — дело со временем (как core/quality.py appt_ask)
const APPT_TIME = LBRX("(?<![а-яё\\d])(?:(?:в|к|на|с)\\s+\\d{1,2}(?:[:.]\\d{2})?(?=\\s|$|[,.!])|\\d{1,2}:\\d{2}|завтра|послезавтра|(?:в|во|на|к)\\s+(?:следующ[а-яё]+\\s+|ближайш[а-яё]+\\s+|это[тй]?\\s+)?(?:понедельник|вторник|среду|четверг|пятницу|субботу|воскресенье)|\\d{1,2}(?:-?го|\\.\\d{1,2})?\\s*(?:числ|январ|феврал|март|апрел|ма[яй]|июн|июл|август|сентябр|октябр|ноябр|декабр)|(?:двадцат|тридцат|перв|втор|трет|четвёрт|четверт|пят|шест|седьм|восьм|девят|десят)[а-яё]*\\s+числ)", "i");
const APPT_WHAT = /встреч|запис[ьи] к|к (?:врач|юле|мастер|стоматолог|парикмахер)|массаж|маникюр|педикюр|стрижк|тренировк|танц|созвон|звонок|позвонить|приём|прием|урок|занят|экзамен|собеседован|вебинар|дедлайн|сдать|оплатить|забрать/i;
// №1583: названо место записи (дневник, папка) или рассказ о прошедшем — это запись, а не дело впереди (как APPT_NOT / appt_told в quality_answer.py)
const APPT_NOT = /(?:^|[^а-яё])в\s+(?:(?:эту|мою|мой|сво[йюё]|личный|папк[уе]|папочку)\s+)*[«"]?(?:мой\s+|личный\s+)?(?:дневник|журнал|тетрад[ьк]у?|пап(?:ку|очку)|заметк[иу])(?![а-яё])/i;
const APPT_PAST = /(?:^|[^а-яё])(?:вчера|позавчера|был[аио]?|прош(?:[её]л|ла|ли|ло)|ходил[аи]?|ездил[аи]?|встал[аи]?|случил[а-яё]*|сделал[аи]?|встретил[а-яё]*|поговорил[аи]?|закончил[а-яё]*)(?![а-яё])/i;
const APPT_AHEAD = /напомн|(?:^|[^а-яё])(?:завтра|послезавтра|следующ[а-яё]*|снова|опять|ближайш[а-яё]*)(?![а-яё])|(?:^|[^а-яё])на\s+(?:понедельник|вторник|среду|четверг|пятницу|субботу|воскресенье|\d{1,2}(?:-?го)?(?![\d:]))|запиши\s+(?:меня|нас|его|е[её]|встреч)|(?:^|[^а-яё])надо|нужно|не\s+забыть/i;
const apptTold = (t) => APPT_PAST.test(t) && !APPT_AHEAD.test(t);
let apptTurn = "";                                        // просьба, на которой уже один раз отправили в «Дела»: второй раз не спорим
function apptAsk(t) { t = String(t || "").split(/\n\nВложения:/)[0]; return APPT_TIME.test(t) && APPT_WHAT.test(t) && !/заметк|конспект|список|в\s+файл/i.test(t) && !APPT_NOT.test(t) && !apptTold(t); }
const APPT_NOTE = "Не записано в заметки: это дело со временем — поставь его в «Дела» напоминанием set_reminder на это время (текст — что за дело: «Встреча с Ирой»). Просили напомнить заранее («за день», «за час») — ещё один set_reminder на то время. Потом коротко подтверди, что и когда.";
const REMIND_TOOLS = ["set_reminder", "plan_day"];        // поставлено; отменить старое — ещё не значит поставить новое
const REMIND_DID = /напомн(?:ю|им)|разбужу|поставил|установил|завел|завёл|создал|добавил/i;
const REMIND_NOT_SET = "Напоминание при этом не поставлено — скажите ещё раз: «напомни …», и я поставлю.";
function remindClaim(answer, called) {
  if ((called && REMIND_TOOLS.some(n => called.has(n))) || !REMIND_CLAIM.test(String(answer || ""))) return "";
  if (called && called.has("list_reminders") && !REMIND_DID.test(String(answer || ""))) return "";   // «уже стоит» после списка — правда
  return "ПРОВЕРКА: ты пообещал(а) напомнить (или сказал(а), что напоминание стоит), но set_reminder за этот ход не вызван — напоминания НЕТ, в нужное время ничего не случится. Поставь его сейчас: set_reminder со временем и текстом (о чём напомнить). Переносишь встречу — найди старое (list_reminders), отмени его (cancel_reminder) и поставь новое. Непонятно, когда напомнить, — спроси одной фразой. Уже сказанное не повторяй.";
}
function numberMismatch(text, calls) {
  const actual = [];
  for (const c of calls || []) {
    if (c.name !== "set_reminder" || /^(Ошибка|Инструмент)/.test(String(c.result || ""))) continue;
    const v = parseFloat((c.args || {}).in_minutes);
    if (isFinite(v)) actual.push(Math.round(v));
    else { const m = String(c.result || "").match(/через\s+(\d+)\s*мин/); if (m) actual.push(+m[1]); }
  }
  if (!actual.length) return "";
  const said = [];
  for (const m of String(text || "").matchAll(/(?:^|[^\p{L}])(?:на|через)\s+(?:(\d{1,4})\s*(мин\p{L}*|час\p{L}*|ч(?!\p{L}))|(полчаса|час)(?!\p{L}))/giu)) {
    if (m[3]) said.push([m[0].trim(), m[3].toLowerCase() === "полчаса" ? 30 : 60]);
    else said.push([m[0].trim(), /^ч/i.test(m[2]) ? +m[1] * 60 : +m[1]]);
  }
  if (!said.length || said.some(([, n]) => actual.includes(n))) return "";
  const [claim, n] = said[0];
  return `ПРОВЕРКА: в ответе ты сказал(а) «${claim}», а напоминание поставлено через ${actual[0]} мин — числа не совпадают. Если нужно ${n} мин — поставь set_reminder заново на ${n} мин и отмени неверное (cancel_reminder); если верно ${actual[0]} — так и скажи. Одной короткой фразой скажи, что исправил(а).`;
}
function claimedAction(text, called, asked) {
  const t = String(text || "").trim();
  // работал(а) пальцами в другом приложении — «открылось на экране», «включаю» там правда: не путаем с make_app и радио
  if (called && [...called].some(n => HANDS_SET.has(n))) return null;
  if (called && (called.has("take_photo") || called.has("show_photo")) && t.length < 400) return null;
  // №1234 (01.12): «Сейчас я вызываю make_app. Результат будет виден в „Сделанное“» — имя инструмента в ответе, а вызова
  // нет: это обещание, а не дело (модель «чинит» ошибку словами). Любое имя действия, которое не вызвано за ход
  const nm = t.match(/(?:вызыва[юе]т?|вызов[уе]т?|вызвал[аи]?|запуска[юе]т?|запущ[уе]|использу[юе]т?|применя[юе]т?|через)\s+(?:инструмент\s+|функци[юи]\s+)?[«"`']?([a-z]+_[a-z_]+)/i);
  if (nm && !(called && called.has(nm[1].toLowerCase()))) return { tool: nm[1].toLowerCase(), what: /сказал(а), что вызываешь /.source + nm[1] };
  return CLAIMS.find(c => c.rx.test(t) && (!c.short || t.length <= c.short) && (!c.user || c.user.test(String(asked || ""))) && !(c.noOffer && /(?:^|[^а-яё])(?:если|хотите|могу|можно|скажите)(?![а-яё])/i.test(t)) && !(called && c.tool.split(" ")[0].split("|").some(n => called.has(n)))) || null;
}
/* ---------- экзамен телефона 0.9.18 (03.11, сдано 55 из 72): поручение — а дела нет ----------
   «Фонарик всё ещё горит… сделай что-нибудь» — «Я проверю.»; «Привет! Какая погода в Минске?» — «Привет! Давай гляну.»;
   «слушай… напомни мне завтра в 9» — «Слушаю тебя.». Как looks_like_promise в core/quality.py, но по просьбе, а не по
   словам ответа: человек дал поручение (глагол-просьба: включи, поставь, помаши, отметь, удали, напомни, сделай…) или
   спросил то, что знают только инструменты (погода, курс, время в другом городе), ответ короткий, и за ход ни одного
   действия — один раз просим сделать. Разговор («Привет!», «Спасибо!», «Как дела?», «Расскажи анекдот») поручением не
   считается: «скажи», «расскажи», «напиши», «придумай», «объясни» — просьбы о словах. */
const ORDER_RX = LBRX("(?<![а-яё])(?:включи|выключи|погаси|потуши|зажги|посвети|поставь|заведи|установи|запусти|останови|открой|закрой|"
  + "позвони|набери|отправь|пошли|перешли|помаши|махни|отметь|отмечай|засчитай|удали|убери|сотри|отмени|запиши|сохрани|добавь|перенеси|"
  + "напомни|найди|поищи|покажи|сфотографируй|сфоткай|отсканируй|построй|проложи|прибавь|убавь|сделай|выполни|засеки|разбуди|переключи)(?:те)?(?![а-яё])", "i");
const INFO_ASK = /погод|градус|температур|прогноз|осадк|курс\s+(?:доллар|евро|рубл|валют|юан|бел)|(?:доллар|евро)[а-я]*\s+(?:сегодня|сейчас|к\s+рубл)|который\s+(?:сейчас\s+)?час\s+в|сколько\s+(?:сейчас\s+)?времени\s+в|новост/i;
// «погода в доме у Петровых», «на душе» — не прогноз: отвечает модель словами, без переспроса
const INFO_NOT = /погод[а-яё]*\s+(?:[а-яё]+\s+)?(?:в\s+(?:доме|семье|коллективе|отношениях|команде|душе)|на\s+душе)|(?:в\s+доме|в\s+семье|на\s+душе)[^.?!]{0,30}погод/i;
// экзамен телефона 22.11: «У ребёнка температура 38,5» — про здоровье: «20–22 градуса в комнате» в совете — не погода
const BODY_TEMP = /температур[а-яё]*\s+(?:тела|у\s)|(?:^|[^а-яё])у\s+(?:ребён|ребен|малыш|сын|доч|меня|него|неё|нее|мужа|жены|мам|пап|бабушк|дедушк)[а-яё]*[^.?!]{0,30}температур|температур[а-яё]*[^.?!\d]{0,15}(?:3[5-9]|4[0-2])(?:[.,]\d)?(?!\d)/i;
const infoAsk = (q) => INFO_ASK.test(String(q || "")) && !INFO_NOT.test(String(q || "")) && !BODY_TEMP.test(String(q || ""));
// экзамен телефона 22.11: «расскажи о себе, что ты умеешь», «чем Лира поможет компании» — рассказ о возможностях, а не
// дело: «поставлю напоминание», «отправлю задачу» там — описание, а не обещание; проверки «сказала, а не сделала» не нужны
const ABOUT_ME = /(?:что|чем)\s+(?:ты\s+|лира\s+|вы\s+)?(?:умеешь|умеете|можешь|можете|поможешь|поможете|может\s+помочь|можешь\s+помочь|полезн)|расскажи(?:те)?\s+(?:о|про)\s+себ|кто\s+ты(?![а-яё])|твои\s+(?:возможност|функци|умени)/i;
const INFO_TOOLS = ["weather", "web_search", "read_webpage", "world_time", "ask_knowledge"];
// что вызвать — по словам просьбы (подсказка в перезапрос; ничего не нашлось — «нужное действие»)
const ORDER_HINTS = [[/фонар|вспышк|посвети/i, "flashlight"], [/помаш|махни/i, "close_wave"], [/отмет|засчитай|исполнен|выполнен/i, "mark_done"],
  [/(?:удали|убери|сотри)[а-яё]*\s+(?:[а-яё«»"]+\s+){0,2}?задач/i, "remove_task"], [/напомни|будильник|таймер|разбуди|засеки/i, "set_reminder"],
  [/погод|градус|температур|прогноз|осадк/i, "weather"], [/курс|новост/i, "web_search"], [/который\s+(?:сейчас\s+)?час\s+в|времени\s+в/i, "world_time"],
  [/громк|тише|потише|погромче|звук/i, "set_volume"], [/радио|музык/i, "play_radio"], [/нарису|сгенерир|изобрази/i, "photo"], [/картинк|как\s+(?:он[аио]?\s+|они\s+)?выгляд/i, "show_images"]];
function orderHint(ask) { const h = ORDER_HINTS.find(([rx]) => rx.test(String(ask || ""))); return h ? h[1] : ""; }
/* №528: «обновись» мимо быстрого ответа (в длинной фразе) — модель ответила «я уже на актуальной версии», не проверив */
const UPD_SELF_RX = /обнови(?:сь|тесь)|обновля(?:йся|ешься)|обновимся|(?:себя|тебя|ты|приложени|программ|dewiar|девиар)[^.?!]{0,40}(?:обнов|верси)|(?:обнов|верси)[^.?!]{0,40}(?:себя|тебя|ты(?![а-яё])|приложени|программ|dewiar|девиар)/i;
const UPD_CLAIM_RX = /(?:актуальн|последн|свеж|нов)[а-яё]*\s+(?:верси|сборк)|не\s+(?:мог[уа]?|умею|получится)\s+(?:сам[аи]?\s+)?обнов|обновлени[йя]\s+(?:нет|не\s+требуется|не\s+нужн)|обновляюсь\s+(?:сам|автоматически)/i;
function updateClaim(ask, answer, called) {
  if (D.web || kidsOn() || (called && called.has("app_update")) || !UPD_SELF_RX.test(String(ask || "")) || !UPD_CLAIM_RX.test(String(answer || ""))) return "";
  plog("info", "✋ про версию приложения без проверки — прошу app_update");
  return "ПРОВЕРКА: ты ответил(а) про версию или обновление приложения, ничего не проверив. Вызови сейчас app_update (action check — узнать; install — если просили обновиться) и скажи итог одной фразой по его результату. Не говори «у меня последняя версия», не проверив. Уже сказанное не повторяй.";
}
function orderUndone(ask, answer, called) {
  const q = String(ask || "").trim(), a = String(answer || "").trim();
  if (!q || (called && called.size) || /\?\s*$/.test(a) || a.length > 80 || /```/.test(a)) return "";
  const order = ORDER_RX.test(q), info = infoAsk(q);
  if (!order && !info) return "";
  if (a.length > 60 && !(info && !/\d/.test(a))) return "";      // длинный ответ на поручение — это уже не «проверю»
  let tool = orderHint(q);
  if (tool === "photo" && !photoCan("make")) tool = "";             // облако не рисует — и подсказывать нечего
  // «Сделай чанки по этой статье» — «Разобрала: в статье три раздела.»: просьба сделать словами, своего действия у неё нет —
  // короткий ответ не уклонение (attach386). Переспрашиваем, только когда есть подходящее действие или ответ — «проверю/гляну»
  if (order && !info && !tool && !/(?:провер|глян|посмотр|слушаю|секунд|сейчас|давай|минутк|займусь|попробую)/i.test(a)) return "";
  plog("info", `✋ поручение без действия («${clip(a, 40)}») — прошу сделать${tool ? ": " + tool : ""}`);
  return "ПРОВЕРКА: пользователь " + (order ? "попросил сделать" : "спросил то, что знают только инструменты") + ", а ты ответил(а) коротко и ничего не сделал(а) — "
    + "ни одного действия не было, человек ничего не получил. Выполни просьбу СЕЙЧАС вызовом инструмента" + (tool ? ` (подходит ${tool})` : "")
    + ", без вступлений вроде «проверю», «гляну», «слушаю». Потом одной фразой скажи итог. Если сделать это правда нечем — одной фразой честно скажи, чего не хватает. Уже сказанное не повторяй.";
}
/* «Какая погода завтра в Минске?» — «от плюс 3 до плюс 5°» без weather: числа погоды и курса без инструмента — выдумка */
const NUM_FACT = /[-+−]?\d+\s*(?:°|градус)|(?:плюс|минус)\s+\d+|\d+[,.]\d+\s*(?:руб|₽|byn|бел)|курс[^.!?]{0,30}\d/i;
/* Владелец 05.12: «посмотри мой автобус на корпоратив» — номер и время без поиска («просто придумала что-то похожее»).
   Транспорт и расписание — как погода и курс (core: quality.invented_numbers): номер маршрута или время в ответе — только
   из найденного или из слов самого человека */
const TRANSIT_ASK = /(^|[^а-яё])(?:автобус|маршрутк|троллейбус|трамва|электричк|поезд|рейс|метро|расписани|маршрут|как\s+(?:мне\s+)?(?:доехать|добраться|проехать)|на\s+ч[её]м\s+(?:мне\s+)?(?:ехать|доехать|добраться))/i;
const TRANSIT_NUM = /(^|[^\d:])\d{1,2}[:.]\d{2}(?!\d)|(?:автобус|маршрут|маршрутк|троллейбус|трамва|рейс|поезд|электричк)[а-яё]*\s*(?:№\s*)?\d{1,4}[а-яa-z]?(?!\d)|№\s*\d{1,4}|(^|[^\d])\d{1,4}[а-яa-z]?\s*(?:-?(?:й|м|го)\s+)?(?:автобус|маршрут|троллейбус|трамва|маршрутк)/gi;
function transitInvented(ask, answer, called) {
  const q = String(ask || "");
  if (!TRANSIT_ASK.test(q) || /(^|[^а-яё])(?:напомн|будильник|таймер|разбуди)/i.test(q)) return "";
  if (called && ["web_search", "read_webpage", "route", "set_reminder", "change_reminder", "calendar_add"].some(n => called.has(n))) return "";
  const given = new Set(q.match(/\d+/g) || []);
  const bad = (String(answer || "").match(TRANSIT_NUM) || []).filter(x => !(x.match(/\d+/g) || []).every(d => given.has(d)));
  if (!bad.length) return "";
  plog("warn", "✋ transit number or time without a search — asking to look it up");
  return window.t("ask.transit_fix", { x: bad[0].trim() });
}
/* Стенд 05.12 (как core quality.looked_claim): «в заметках ничего не нашла», «я использовал калькулятор» — без единого
   поиска и вычисления в ходе. Сказала, что смотрела, — пусть посмотрит (или честно «не знаю») */
const LOOKED_RX = /(^|[^а-яё])(?:посмотрел[аи]?|проверил[аи]?|поискал[аи]?|(?:ничего\s+)?не\s+(?:нашл[аи]|наш[её]л)|(?:нашл[аи]|наш[её]л)\s+(?:[а-яё]+\s+){0,3}?в\s+(?:интернет|сети|заметк|почт|календар|дневник|файл|документ|напоминани)[а-яё]*|заглянул[аи]?|сверил[аи]?|использовал[аи]?\s+калькулятор[а-яё]*)(?![а-яё])|(^|[^а-яё])в\s+(?:(?:тво|ваш|мо)[а-яё]{0,3}\s+)?(?:заметк|дневник|почт|файл|документ)[а-яё]*[^.!?\n]{0,50}?(?:^|[^а-яё])(?:ничего|нет|пусто)(?![а-яё])/gi;
const LOOK_NOT_ME = /(?:^|\s)(?:ты|вы|он|она|они|если|можешь|могу|давай|сейчас|попробую)\s+(?:уже\s+|сам[аи]?\s+)?$/i;
function lookedClaim(answer, called) {
  if (called && [...called].some(n => n !== "more_tools" && n !== "remember")) return "";   // хоть что-то делала — могла и посмотреть
  const a = String(answer || "").replace(/«[^»]*»/g, "«»");
  LOOKED_RX.lastIndex = 0;
  let m;
  while ((m = LOOKED_RX.exec(a))) {
    const said = m[0].replace(/^[^а-яё]+/i, "");
    if (/^в\s/i.test(said) || !LOOK_NOT_ME.test(a.slice(Math.max(0, m.index - 24), m.index + m[0].length - said.length))) {
      plog("warn", "✋ said it checked, but nothing was looked up — asking to really look");
      return window.t("ask.looked_fix", { x: said.trim() });
    }
  }
  return "";
}
function inventedFacts(ask, answer, called) {
  const tr = transitInvented(ask, answer, called) || lookedClaim(answer, called);
  if (tr) return tr;
  if (!infoAsk(ask) || !NUM_FACT.test(String(answer || "")) || (called && INFO_TOOLS.some(n => called.has(n)))) return "";
  plog("warn", "✋ погода или курс числами без инструмента — прошу узнать по-настоящему");
  return "ПРОВЕРКА: ты назвал(а) числа (погода, температура или курс), но не вызвал(а) ни weather, ни web_search — эти числа выдуманы. "
    + "Узнай их сейчас инструментом (погода — weather с городом; курс — web_search) и ответь только по результату. Уже сказанное не повторяй, выдуманные числа не повторяй.";
}
/* №738 (15.11, персонаж-юрист): «Поясни про главу 39 ГК РФ» — по памяти чужая глава. Номер статьи или главы и кодекс
   (закон) в вопросе — ответ по найденному тексту; тот же, что law_unsourced в core/engine_answer.py */
const LAW_REF = /(?:стат(?:ья|ьи|ью|ье|ей)|ст\.|глав(?:а|ы|у|е|ой)|пункт|п\.)\s*№?\s*\d+/i;
const LAW_CODE = /(?:^|[^а-яёa-z])(?:ГК|УК|КоАП|ТК|НК|ЖК|СК|АПК|ГПК|УПК|ЗК|БК|ГрК|КАС)(?![а-яёa-z])|кодекс|конституц|\d+\s*-\s*ФЗ|федеральн[а-яё]*\s+закон|закон[а-яё]*\s+об?(?![а-яё])/i;
function lawUnsourced(ask, answer, called) {
  const a = String(ask || ""), t = String(answer || "");
  if (t.length < 160 || !LAW_REF.test(a) || !LAW_CODE.test(a)) return "";
  if (called && ["web_search", "read_webpage", "search_documents", "find_notes", "ask_knowledge"].some(n => called.has(n))) return "";
  plog("warn", "✋ статья или глава закона по памяти — прошу найти текст");
  return "ПРОВЕРКА: номера статей и глав законов по памяти путаются — так легко выдать чужую главу за нужную. Найди текст: web_search "
    + "(например «глава 39 ГК РФ» — consultant.ru или garant.ru), затем read_webpage найденной страницы, и отвечай по найденному: как называется "
    + "глава (статья), что она регулирует; источник назови. Уже сказанное не повторяй. Не нашлось — честно скажи.";
}
/* «Расскажи про руническую вязь и покажи, как она выглядит» — рассказала словами, show_images не вызвала */
const SHOW_ASK = /(?:покажи|показать|покажите)[^.?!]{0,50}(?:как\s+(?:он[аио]?\s+|они\s+)?выгляд|картинк|изображени|фото|рисун|иллюстрац)|как\s+(?:он[аио]?\s+|они\s+)?выгляд[а-яё]*\s+[а-яё]/i;
function imagesMissing(ask, answer, called) {
  const q = String(ask || "");
  if (!SHOW_ASK.test(q) || CAM_ASK_RX.test(q) || /как\s+я\s+выгляж/i.test(q) || /```mermaid/i.test(String(answer || ""))
    || (called && ["show_images", "take_photo", "show_photo", "make_app", "open_url", "route"].some(n => called.has(n)))) return "";
  plog("info", "✋ просили показать, как выглядит, — картинок нет: прошу show_images");
  return "ПРОВЕРКА: тебя попросили показать, как это выглядит, а картинок на экране нет. Вызови сейчас show_images (query — 2–5 ключевых слов, лучше по-английски) и одной фразой скажи, что показано. Рассказ не повторяй.";
}
/* «Как вести общий бюджет с женой?» — «в Dewiar такого нет»; «Есть видеоуроки?» — «не могу показать видео»; «Как добавить
   маму?» — выдуманный поиск по имени. Вопрос о самом приложении — руководство (app_help) прикладываем сами (appGuideFor);
   а «такой функции нет / пока нет» без руководства — перезапрос: сначала загляни в руководство. */
// шаблоны — общие с компьютером: data/app_ask.json → guide.js (window.DEWIAR_APP_ASK; 1.1.94 — раньше своя, отставшая копия)
const APP_RX = (k) => { const s = (window.DEWIAR_APP_ASK || {})[k]; try { return typeof s === "string" && s ? new RegExp(s, "i") : /(?!x)x/; } catch (e) { return /(?!x)x/; } };   // нет guide.js — не совпадает ничего (RegExp(undefined) совпал бы со всем)
const APP_Q = APP_RX("q"), APP_ABOUT = APP_RX("about");
const FEATURE_DENY = /(?:в\s+(?:dewiar|девиар|приложении)|у\s+меня)\s+(?:такой\s+|такого\s+|этой\s+|пока\s+)*(?:функции\s+|возможности\s+)?(?:пока\s+)?нет|функци[ия]\s*,?\s+(?:которой|которую)\s+(?:у\s+меня\s+)?(?:пока\s+|сейчас\s+)?нет|(?:такой\s+)?функции\s+(?:пока\s+)?нет|не\s+могу\s+показать\s+видео|нет\s+(?:такой\s+)?(?:функции|возможности)|пока\s+не\s+умею/i;
const appAsk = (q) => APP_Q.test(String(q || "")) && APP_ABOUT.test(String(q || ""));
function appHelpMissing(ask, answer, called) {
  if ((called && called.has("app_help")) || !(FEATURE_DENY.test(String(answer || "")) || (appAsk(ask) && guideSure(ask).length))) return "";   // как quality.feature_deny: только если руководство уверенно нашло раздел (ревью 1.1.94)
  plog("info", "✋ про приложение без руководства — прошу заглянуть в app_help");
  return "ПРОВЕРКА: это вопрос про само приложение Dewiar, а ты ответил(а), не заглянув в руководство, — так легко выдумать меню или сказать «такого нет», когда это есть. "
    + "Вызови сейчас app_help (query — суть вопроса) и ответь по нему: точные названия разделов и кнопок, как сделать на телефоне. Уже сказанное не повторяй.";
}
/* «Чей день рождения ближайший и через сколько дней?» — назвала Петю, а дни не посчитала */
const DAYS_ASK = /через\s+сколько\s+(?:дней|недель|месяцев)|сколько\s+(?:ещё\s+|еще\s+)?(?:дней|недель)\s+(?:до|осталось|остаётся|остается|ждать)|сколько\s+осталось\s+(?:до|дней)/i;
const DAYS_SAID = /(?:\d+|одн[аиу]|один|два|две|три|четыре|пять|шесть|семь|восемь|девять|десять|[а-яё]+надцать|двадцать|тридцать|сорок|пятьдесят|шестьдесят|семьдесят|восемьдесят|девяносто|сто)\s*(?:-?\s*)?(?:дн|день|сут|недел|месяц)/i;
function daysMissing(ask, answer, called) {
  const a = String(answer || "");       // «Ближайший — у Пети, 12 ноября» — число есть, а дней нет: нужно «через 9 дней»
  if (!DAYS_ASK.test(String(ask || "")) || DAYS_SAID.test(a) || /(?:^|[^а-яё])(?:сегодня|завтра|послезавтра)(?![а-яё])/i.test(a)) return "";
  plog("info", "✋ спросили, через сколько дней, — числа в ответе нет: прошу посчитать");
  return "ПРОВЕРКА: спросили «через сколько дней», а числа дней в ответе нет. Посчитай calc: days_until(\"ГГГГ-ММ-ДД\") — ближайшая будущая дата (текущая дата — в справке) — и назови число дней. Уже сказанное не повторяй.";
}
/* «Посчитай, сколько дней до Нового года, и поставь таймер на столько же минут» — посчитала 59 дней, а таймер поставила
   на 59×24×60 = 84 960 минут. «Столько же минут» — то же число, что посчитано. -> подсказка исправить или "" */
function sameMinutesFix(ask, calls) {
  if (!/столько\s+же\s+минут/i.test(String(ask || ""))) return "";
  const calc = (calls || []).find(c => c.name === "calc" && /=\s*-?\d/.test(c.result || ""));
  const rem = (calls || []).filter(c => c.name === "set_reminder" && !/^(Ошибка|Инструмент)/.test(String(c.result || "")));
  if (!calc || !rem.length) return "";
  const n = Math.round(parseFloat(String(calc.result).split("=").pop().replace(/[\s  ]/g, "").replace(",", ".")));
  const got = parseFloat((rem[rem.length - 1].args || {}).in_minutes);
  if (!isFinite(n) || !isFinite(got) || Math.round(got) === n) return "";
  plog("warn", `✋ «на столько же минут»: посчитано ${n}, а таймер — на ${Math.round(got)} мин — прошу исправить`);
  return `ПРОВЕРКА: «на столько же минут» — значит ровно ${n} мин (то же число, что посчитано), а таймер поставлен на ${Math.round(got)} мин. Отмени неверный (cancel_reminder) и поставь set_reminder с in_minutes: ${n}, kind timer. Потом одной фразой скажи итог: ${n} дней — таймер на ${n} минут.`;
}
const PIC_BLIND_RX = /(?:не\s+(?:могу|умею|получается|удаётся|удается|вижу)\s+(?:открыть|прочитать|просмотреть|посмотреть|увидеть|видеть|распознать)?[^.!?]{0,40}(?:изображен|картин|фото|скриншот|снимок|вложен))|(?:нет\s+доступа\s+к\s+(?:файлам\s+)?(?:картин|изображен|фото|вложен))|(?:cannot|can't|unable to)\s+(?:see|view|open|read)\s+(?:the\s+)?(?:image|picture|screenshot)/i;
const REFUSAL_RX = /нет доступа к интернет|не имею доступа|нет прямого доступа|(?:^|[^а-яё])(?:не(?!\s+только)|нет)\s[^.!?\n]{0,70}в\s+(?:режиме\s+)?реально(?:м|го)\s+времени|в\s+(?:режиме\s+)?реально(?:м|го)\s+времени[^.!?\n]{0,40}(?:недоступн|не\s+(?:вижу|могу|получаю|имею))|как языковая модель|я языковая модель|не могу получить актуальн|не могу искать в интернет|нет возможности выйти в интернет|моя база знаний ограничена|у меня нет доступа|cannot access|don't have access|as an ai/i;
const CAM_REFUSAL_RX = /нет доступа к камер|не могу (?:сфотограф|сделать (?:фото|снимок)|включить камер|видеть тебя|увидеть тебя|посмотреть на тебя)|не вижу тебя|у меня нет камер|не имею камер/i;
const CAM_NUDGE = "СТОП. Ты сказал, что у тебя нет камеры, — это НЕВЕРНО: у тебя есть инструмент take_photo (camera front — на пользователя, "
  + "back — основная). Вызови его сейчас, затем посмотри на снимок и ответь.";
const REFUSAL_NUDGE = "СТОП. Ты отказался, сославшись на отсутствие доступа к интернету или свежим данным, — но это НЕВЕРНО: у тебя ЕСТЬ "
  + "инструменты web_search и read_webpage, и ты ими не воспользовался. Не отказывайся и не пиши «как языковая модель». Сначала выполни "
  + "web_search по сути вопроса, затем ответь по найденным фактам.";

