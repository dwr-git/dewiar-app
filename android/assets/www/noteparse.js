/* Разбор «Заметок» словами — тот же, что core/capture.py parse() на компьютере (1.1.62, план 08.12 «один слой умений
   ПК ↔ телефон»: «Деньги» — 1.1.53, «Дела» — 1.1.54, теперь «Заметки»). Было: телефон знал «запиши в заметки …» и списки
   своими выражениями, компьютер — «запиши …», «запомни …» и папки не знал; одна и та же фраза давала на них разное.
   Общий набор фраз (data/notes_phrases.json) обязан разбираться одинаково здесь и в core/capture.py — сверяет
   tests/notes_layer1209_test.py. Меняете разбор — меняйте в обоих местах и добавляйте фразу в набор (классом).
   Без «взгляда назад» в выражениях (старый Safari в веб-версии): границы слов — явным символом.
   DewiarNotes.parse(text) -> {op:"note", title, text[, folder]} | {op:"list", name, items} | {op:"list_del", name, items} |
   {op:"list_read", name} | {op:"fact", fact} | null (не уверен — решает модель). Дату плана к факту («в среду…») добавляет
   только компьютер (core/when.py). */
(function () {
  const NE = "(?![а-яёa-z0-9])";                           // конец слова
  const VERB = new RegExp("^(?:(?:а|и|ну|пожалуйста|слушай)\\s+)*(запиши(?:те)?\\s+(?:в\\s+)?заметк[а-яё]*|"
    + "(?:сделай|создай|добавь)\\s+(?:новую\\s+)?заметку|новая\\s+заметка|заметка|сохрани\\s+(?:в\\s+)?заметк[а-яё]*|"
    + "запиши(?:те)?|запомни(?:те)?)(?:\\s*,?\\s*(?:себе|мне|в\\s+заметки|пожалуйста)" + NE + ")*\\s*[:,.\\-—]?\\s*([\\s\\S]+)$", "i");
  const LIST1 = /^(?:добавь|допиши|внеси|запиши)\s+(.+?)\s+(?:в|во|к)\s+((?:список|заметку|перечень)\s+.+?|покупки|список)\s*$/i;
  const LIST3 = /^(?:запиши|составь|сделай|создай)\s+(список\s+[^\s:,]+(?:\s+[^\s:,]+)?)\s*[:,\-—]\s*(.+)$/i;
  const LIST2 = /^(?:добавь|допиши|внеси|запиши)\s+(?:в|во|к)\s+((?:список|заметку)\s+[^\s:,]+(?:\s+[^\s:,]+)?)\s*[:,\-—]\s*(.+)$/i;
  const LIST4 = /^(?:добавь|допиши|внеси|запиши)\s+(?:в|во)\s+(список\s+[а-яё]+)\s+([^:]{2,})$/i;
  const FOLDER = /^(?:запиши(?:те)?|сохрани|добавь|занеси|положи)(?:\s+(?:мне|себе|пожалуйста))*\s+(?:в\s+)?(?:заметк[уи]\s+)?(?:в\s+)?папк[уеи]\s+«?([^:«»"\n]{1,40}?)»?\s*[:,—–-]\s*(\S[\s\S]{2,})$/i;
  const LIST_DEL = /^(?:вычеркни|удали|убери|сотри)(?:те)?\s+(.+?)\s+из\s+(?:(покупок)|списк[аеу]\s+([а-яё]+))$/i;
  const LIST_READ = /^(?:(?:что|чего)\s+(?:у\s+меня\s+|есть\s+)?(?:в|во)\s+|прочитай\s+|прочти\s+|покажи\s+|открой\s+|зачитай\s+|назови\s+|какой\s+у\s+меня\s+)?(?:мой\s+|мои\s+)?(?:список|списк[еаиу])\s+([а-яё]+)(?:\s+(?:у\s+меня|есть))?$|^что\s+(?:мне\s+)?(?:нужно\s+|надо\s+)?(купить)(?:\s+(?:в\s+магазине|сегодня))?$/i;
  const NAME_LEAD = /^(?!(?:Подскажи|Скажи|Напиши|Покажи|Расскажи|Объясни|Найди|Посмотри|Проверь|Прочитай)\s*,)[А-ЯЁA-Z][а-яёa-z-]+\s*,\s*(?=\S)/;   // имя, «Слушай,» — снимаем; «Подскажи, что купить» — просьба
  // «что сказал врач: …», «что купить: …» — вопрос-заголовок, «что» остаётся; «что пароль от вайфая: кот123», «что в 10:30 …» — снимаем
  const THAT = /^(?:что|о\s+том\s*,?\s*что)\s+(?![а-яё]+(?:ал|ял|ил|ел|ла|ли|ло|ть|ти)(?:\s[^:\n]{0,60})?:(?!\d))/i;
  const APPT = new RegExp("^(?:(?:задач[уи]|дело|задание)\\s+)?(?:(?:на|к|в)\\s+\\d{1,2}(?:[:.]\\d\\d(?!\\d)|\\s+(?:час[а-яё]*|утра|вечера|дня|ночи)" + NE + ")|"
    + "на\\s+(?:сегодня|завтра|послезавтра)" + NE + "|(?:на|в|во)\\s+(?:понедельник|вторник|сред[уа]|четверг|пятниц[уа]|суббот[уа]|воскресенье)" + NE + ")", "i");
  const FIRST_PERSON = new RegExp("^(?:что\\s+)?(?:я|у\\s+меня|мне|мой|моя|моё|мое|мои|меня|мою|моего|моей|моим|мы|у\\s+нас|наш[а-яё]*)" + NE, "i");
  const ABOUT_ME = new RegExp("(?:^|[^а-яё])(?:я|у\\s+меня|у\\s+нас|мне|нам|мы|мой|моя|моё|мое|мои|моего|моей|моим|мою|наш[а-яё]*)(?![а-яё])", "i");
  const SKIP = new RegExp("^(?:(?:для|на\\s+время|в\\s+рамках|пока\\s+идет|до\\s+конца)\\s+(?:этого\\s+|нашего\\s+)?(?:разговор|беседы|чата|диалог)[а-яё]*|"
    + "меня\\s+(?:к|на|в)" + NE + "|(?:в|во)\\s+(?:список|перечень)" + NE + "|это" + NE + "|вот\\s+это" + NE + "|то,?\\s+что" + NE + "|вс[её],?\\s+(?:что|это)" + NE + "|(?:про|о|об|обо)\\s+|"
    + "(?:список|план|конспект|итог|резюме|протокол)(?:\\s+\\S+){0,2}\\s*$|"
    + "(?:(?:мой|мою|моё|мое|наш|нашу|этот|эту|это)\\s+)?(?:голос|видео|аудио|экран|звонок|разговор|беседу|песн[юя]|звук|встречу)\\s*$|"
    + "где\\s+я" + NE + "|(?:что\\s+)?(?:ты|вы|я|мы)\\s+(?:[а-яёa-z0-9_]+\\s+){0,2}?(?:сказал|говорил|ответил|написал|обсуждал|рассказал)[а-яё]*\\s*$|"
    + "(?:твой|свой|мой|последний|этот)\\s+ответ[а-яё]*(?:\\s+в\\s+заметк[а-яё]*)?\\s*$|(?:меня|мне)\\s*$|(?:мо[ёеюй]|мою)\\s+(?:лицо|фото[а-яё]*|голос|ответ)\\s*$|"
    + "(?:в|во)\\s+(?:календар|дел[аоу]?" + NE + "|мои\\s+дела|задач|контакт|дневник|расписани|памят|напоминани|книг))", "i");
  const MONEY = new RegExp("(?:^|[^а-яё])(?:потрач[а-яё]*|трат[аыуе][а-яё]*|расход[а-яё]*|доход[а-яё]*|заплатил[а-яё]*|оплатил[а-яё]*|купил[а-яё]*)(?![а-яё])[^.!?]{0,40}\\d"
    + "|\\d[\\d\\s.,]*\\s*(?:руб[а-яё]*|р\\.|₽|byn|бел[а-яё]*\\s+руб|долл[а-яё]*|\\$|евро|€|тенге|грив[а-яё]*)(?![а-яё])"
    + "|^\\d[\\d\\s]*(?:[.,]\\d{1,2})?\\s+за\\s+(?!(?:неделю|месяц|день|год|час|минут[а-яё]*|сутки|раз|это|то|что)(?![а-яё]))[а-яё]", "i");
  const EMPTY = /^(?:что|как|где|сколько|покажи|прочитай|что-?нибудь|что-?то)[^а-яёa-z0-9]*$/i;

  const cap = (s) => { const i = s.search(/[a-zа-яё]/i); return i < 0 ? s : s.slice(0, i) + s.charAt(i).toUpperCase() + s.slice(i + 1); };   // буква, а не кавычка
  const PAIR = { "«": "»", '"': '"', "„": "“", "“": "”" };
  const unquote = (s) => { s = s.trim(); return s.length > 2 && PAIR[s[0]] && s[s.length - 1] === PAIR[s[0]] && !/[«»"„“”]/.test(s.slice(1, -1)) ? s.slice(1, -1).trim() : s; };
  const strip = (s, chars) => { let a = 0, b = s.length; while (a < b && chars.includes(s[a])) a++; while (b > a && chars.includes(s[b - 1])) b--; return s.slice(a, b); };

  function title(text) {
    const t = text.trim();
    const k = t.replace(/(\d):(?=\d)/g, "$1\u2236");                    // «в 10:30» — не «ключ: значение»
    const m = /^([^:\n]{2,60}):\s*(\S[\s\S]*)$/.exec(k);                // «Пароль от вайфая: кот123»
    if (m && m[1].trim().split(/\s+/).length <= 6 && m[2].trim().split(/\s+/).length <= 3) return m[1].trim().replace(/\u2236/g, ":");
    const cut = /[.!?]\s|\n/.exec(t);
    const first = cut ? t.slice(0, cut.index + (cut[0] === "\n" ? 0 : 1)) : t;
    const ws = first.split(/\s+/).filter(Boolean);
    return strip(ws.slice(0, 7).join(" ") + (ws.length > 7 ? "…" : ""), " .,;:—-").slice(0, 70);
  }
  function listName(name) {
    name = strip(name.trim(), " .,!").replace(/\s+/g, " ").toLowerCase();
    if (name === "покупки" || name === "список") name = name === "покупки" ? "список покупок" : "список дел";
    name = name.replace(/^заметку\s+/, "");
    return cap(name);
  }
  function items(text) {
    return text.split(/,|;|\s+и\s+|\n/).map(p => strip(p, " .-—")).filter(Boolean);
  }

  function parse1(t) {
    const low = t.replace(/[?!.]+$/, "").toLowerCase().replace(/ё/g, "е");
    let m = LIST_DEL.exec(low);
    if (m) {
      const off = low.indexOf(m[1]), its = items(t.slice(off, off + m[1].length));
      if (its.length) return { op: "list_del", name: listName(m[2] ? "покупки" : "список " + m[3]), items: its };
    }
    m = LIST_READ.exec(low);
    if (m) return { op: "list_read", name: listName(m[2] ? "покупки" : "список " + m[1]) };
    for (const [rx, gi, gn] of [[LIST3, 2, 1], [LIST2, 2, 1], [LIST1, 1, 2], [LIST4, 2, 1]]) {
      m = rx.exec(t);
      if (m) { const its = items(m[gi]); if (its.length) return { op: "list", name: listName(m[gn]), items: its }; }
    }
    m = FOLDER.exec(t);
    if (m) {
      const rest = m[2].trim().replace(THAT, "").trim();
      if (rest.length >= 3) { const r = cap(rest); return { op: "note", title: title(r), text: r, folder: cap(m[1].trim()) }; }
    }
    m = VERB.exec(t);
    if (!m) return null;
    const verb = m[1].toLowerCase();
    let rest = m[2].trim();
    if (verb.startsWith("запомни")) {                       // «запомни, мне нравится джаз» — «мне» часть сказанного
      const vend = t.toLowerCase().indexOf(verb) + verb.length;   // конец слова «запомни» (выражение привязано к началу)
      rest = t.slice(vend).replace(/^\s*,?\s*(?:(?:себе|пожалуйста)(?![а-яё])\s*,?\s*)*[:,.\-—]?\s*/i, "").trim();
    }
    rest = rest.replace(/^(?:о\s+том\s*,?\s*)/i, ""); rest = unquote(rest);
    if (rest.length < 3 || SKIP.test(rest) || EMPTY.test(rest)) return null;
    if (verb.startsWith("запиши") && !t.slice(0, t.length - m[2].length).toLowerCase().includes("заметк") && (MONEY.test(rest) || APPT.test(rest))) return null;   // трата; «запиши на 12:00 …» — дело (№1369)
    if (verb.startsWith("запомни")) {
      const body = rest.replace(/^что\s+/i, "");
      if (FIRST_PERSON.test(rest) || (ABOUT_ME.test(rest) && rest.length <= 200)) return { op: "fact", fact: "Со слов пользователя: " + body.replace(/\.+$/, "") + "." };
      return null;                                          // «запомни …» не о себе — не заметка: модель (remember)
    }
    rest = rest.replace(THAT, "").trim();
    if (rest.length < 3) return null;
    rest = cap(rest);
    return { op: "note", title: title(rest), text: rest };
  }
  const MONEY_ASK = /(?:^|[^а-яё])(?:запиши|занеси|внеси|добавь)\s+(?:(?:мне|это|его|пожалуйста)\s+)*(?:(?:в|во)\s+(?:мои\s+|мой\s+)?(?:расход|трат|доход)[а-яё]*|мои\s+(?:расход|трат|доход)[а-яё]*|трату|расход(?:ы|ов)?|доход(?:ы)?|чек(?:и)?)(?![а-яё-])/;
  function moneyAsk(t) {                                // как capture._money_ask: «запиши расходы на свадьбу: …» — заметка
    const m = MONEY_ASK.exec(t.toLowerCase().replace(/ё/g, "е")); if (!m) return false;
    const rest = t.slice(m.index + m[0].length);
    // и сумма после — трата (заметкой не становится), как capture._money_ask
    return (rest.split(/\s+/).filter(Boolean).length <= 3 && !/:/.test(rest)) || /\d/.test(rest);
  }
  function parse(text) {
    const t = String(text || "").trim().replace(/\s+/g, " ");
    if (!t) return null;
    let r = parse1(t);
    if (!r && NAME_LEAD.test(t)) r = parse1(t.replace(NAME_LEAD, ""));
    // 1.1.65 (№1401): «запиши в расходы» — слой «Деньги», не заметка (как capture.MONEY_ASK)
    if (r && (r.op === "note" || r.op === "fact") && moneyAsk(t)) return null;
    return r;
  }
  const api = { parse, title, listName, items };
  if (typeof window !== "undefined") window.DewiarNotes = api;
  if (typeof module !== "undefined") module.exports = api;
})();
