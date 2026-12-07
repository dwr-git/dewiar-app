/* Разбор трат и доходов словами — тот же, что core/money.py parse() на компьютере (1.1.53, владелец 07.12: «с затратами
   просто позорище… Лира не справляется с простейшими вещами»; №1374, №1375). Было: компьютер понимал «купил хлеб за 3»,
   «потратил 20 на такси», «2 руб 10 коп», «две покупки сразу» без модели, а телефон — только «запиши в расходы …», и
   остальное уходило модели, которая говорила «записала», не записав. Теперь одна логика на обеих сторонах; общий набор фраз
   (data/money_phrases.json) обязан разбираться одинаково здесь и в core/money.py — сверяет tests/money_layer1207_test.py.
   Меняете разбор — меняйте в обоих местах и добавляйте фразу в набор.
   Без «взгляда назад» в выражениях (старый Safari в веб-версии): границы слов — явным символом перед словом.
   DewiarMoney.parse(text, cur) -> {op:"add", kind, amount, currency, category, note, date:"today"|"yesterday"} |
   {op:"multi", items:[…]} | {op:"undo"} | {op:"query"} | null; parseMore(text, last, cur) — «и ещё 1250 на кафе». */
(function () {
  const L = "а-яёa-z0-9_";                                  // буквы слова (текст уже в нижнем регистре)
  const NW = "(?:^|[^" + L + "])";                          // начало слова: начало строки или не буква (символ поглощается)
  const NE = "(?![" + L + "])";                             // конец слова
  const CURRENCIES = {
    BYN: "бел(?:орусск[а-яё]*)?\\s*руб[а-яё]*|byn|br", RUB: "российск[а-яё]*\\s*руб[а-яё]*|rub|₽",
    USD: "доллар[а-яё]*|бакс[а-яё]*|usd|\\$", EUR: "евро(?![а-яё])|eur|€", PLN: "злот[а-яё]*|pln", CNY: "юан[а-яё]*|cny",
    UAH: "гривн[а-яё]*|гривен[а-яё]*|грн|uah|₴", KZT: "тенге|kzt|₸", UZS: "узбекск[а-яё]*\\s*сум[а-яё]*|uzs",
    KGS: "киргизск[а-яё]*\\s*сом[а-яё]*|кыргызск[а-яё]*\\s*сом[а-яё]*|kgs", AMD: "драм[а-яё]*|amd|֏",
    GEL: "лари" + NE + "|gel|₾", AZN: "манат[а-яё]*|azn|₼", MDL: "молдавск[а-яё]*\\s*ле[а-яё]*|mdl",
    GBP: "фунт[а-яё]*\\s*стерлинг[а-яё]*|фунт[а-яё]*|gbp|£", ILS: "шекел[а-яё]*|ils|₪", CZK: "чешск[а-яё]*\\s*крон[а-яё]*|czk",
    TRY: "турецк[а-яё]*\\s*лир[а-яё]*|₺",
  };
  const RUB_WORD = "руб[а-яё]*|р" + NE;
  const CUR_ANY = RUB_WORD + "|" + Object.values(CURRENCIES).join("|");
  const EXPENSE_CATS = [
    ["Продукты", "продукт|магазин|(?:^|[^а-яё])ед[ау](?![а-яё])|хлеб|молок|овощ|фрукт|мяс|рыб|сыр|яйц|гипермаркет|евроопт|соседи|гиппо|корзин|"
      + "трубочк|пирожн|пирож|торт|эклер|булоч|булк|выпечк|конфет|шоколад|сладост|сладк|подушечк|мороженое|печень|вафл|круассан|пончик|"
      + "йогурт|творог|кефир|колбас|сосиск|макарон|круп|сок" + NE + "|вод[уы] питьев|чипс|минералк"],
    ["Кафе и рестораны", "кофе|кафе|ресторан|столов(?:ая|ой|ую|ку)|обед|ужин|завтрак|покушал|перекус|пицц|суши|бургер|шаурм|доставк[а-яё]* еды|бар" + NE + "|пиво"],
    ["Транспорт", "такси|бензин|топлив|заправк|проезд|автобус|метро|маршрутк|парковк|поезд|билет на поезд|самолет|авиа|машин|шиномонтаж|ремонт машин"],
    ["Дом и связь", "коммуналк|квартир|аренд|интернет|связ|телефон|мобильн|электричеств|газ" + NE + "|вод[аеу]" + NE + "|свет" + NE + "|жкх|ремонт"],
    ["Здоровье", "аптек|лекарств|врач|клиник|анализ|стоматолог|зуб|таблетк|витамин"],
    ["Одежда", "одежд|обув|куртк|джинс|кроссовк|футболк|плать|рубашк"],
    ["Развлечения", "кино|концерт|театр|подписк|игр[ауы]|netflix|spotify|музе|боулинг|отдых|отпуск|путешеств|отел"],
    ["Подарки", "подар|цвет[ыо]|букет"],
    ["Техника", "телефон новый|ноутбук|компьютер|наушник|техник|гаджет|видеокарт|монитор|телевизор|холодильник|пылесос|стиральн|микроволнов"],
    ["Учёба", "курс[ыа]?" + NE + "|книг|учеб|обучен|репетитор|школ"],
    ["Красота и спорт", "спортзал|фитнес|абонемент|парикмахер|стрижк|салон|маникюр|бассейн"],
    ["Дети", "детск|ребенк|ребёнк|садик|игрушк|памперс"],
    ["Животные", "корм|ветеринар|кошк|кот[ау]?" + NE + "|собак"],
  ];
  const INCOME_CATS = [["Зарплата", "зарплат|зп" + NE + "|оклад|получк"], ["Аванс", "аванс"], ["Премия", "преми|бонус"],
    ["Подработка", "фриланс|подработк|проект|заказ|халтур"], ["Подарок", "подарил|подарок|подарили"],
    ["Возврат", "вернул|возврат|кэшбэк|кешбек|cashback"], ["Проценты", "процент|дивиденд|вклад"],
    ["Клиенты", "клиент[а-яё]*:|оплатил[а-яё]* сч[её]т|по сделке"]];
  const UNITS = { "ноль": 0, "один": 1, "одна": 1, "одну": 1, "два": 2, "две": 2, "три": 3, "четыре": 4, "пять": 5, "шесть": 6,
    "семь": 7, "восемь": 8, "девять": 9, "десять": 10, "одиннадцать": 11, "двенадцать": 12, "тринадцать": 13,
    "четырнадцать": 14, "пятнадцать": 15, "шестнадцать": 16, "семнадцать": 17, "восемнадцать": 18, "девятнадцать": 19,
    "двадцать": 20, "тридцать": 30, "сорок": 40, "пятьдесят": 50, "шестьдесят": 60, "семьдесят": 70, "восемьдесят": 80,
    "девяносто": 90, "сто": 100, "двести": 200, "триста": 300, "четыреста": 400, "пятьсот": 500, "шестьсот": 600,
    "семьсот": 700, "восемьсот": 800, "девятьсот": 900 };
  const SCALES = { "тысяча": 1000, "тысячи": 1000, "тысяч": 1000, "тыс": 1000, "тыщ": 1000, "тыщи": 1000, "тысячу": 1000,
    "миллион": 1e6, "миллиона": 1e6, "миллионов": 1e6, "млн": 1e6 };
  const NUM_START = "(?:\\d|" + Object.keys(UNITS).concat(["полторы", "полтора", "тысячу"]).join("|") + ")";
  const LEAD = "^(?:(?:а|и|ну|так|запиши|слушай)\\s+)*";
  const EXP_RX = new RegExp(LEAD + "(?:я\\s+)?(?:сегодня\\s+|вчера\\s+)?(купил[аи]?|покупк[аи]|потратил[аи]?|потраченн[а-яё]*|трата|траты|трату|расход|"
    + "заплатил[аи]?|оплатил[аи]?|отдал[аи]?|скинул[аи]?\\s+на|задонатил|спустил[аи]?)" + NE + "(.*)$");
  const INC_RX = new RegExp(LEAD + "(?:мне\\s+|я\\s+)?(?:сегодня\\s+|вчера\\s+)?(получил[аи]?|пришл[аои]|пришел|пришёл|заработал[аи]?|доход|"
    + "начислил[аи]|перевели\\s+мне|мне\\s+перевели|вернули|поступил[аои]?|поступлени[ея]|выплатил[аи]|дали|подарили)" + NE + "(.*)$");
  const UNDO_RX = /^(?:отмени|удали|убери|сотри)\s+(?:последн[а-яё]+\s+)?(?:трату|расход|покупку|запись\s+о\s+(?:трате|расходе|доходе)|доход|операцию|запись\s+в\s+расходах)$/;
  const CONVO_RX = new RegExp(NW + "(?:менял|меняли|поменял|сколько\\s+раз|говорил|обсуждал|остановил|закладыва|заложил|планир)");
  const QUERY_RX = new RegExp("(?:сколько|какие|покажи|какой|что\\s+с|каков|мои|расскажи\\s+про)" + NE + ".*" + NW
    + "(?:потратил[а-яё]*|трат[а-яё]*|расход[а-яё]*|доход[а-яё]*|заработал[а-яё]*|получил(?:а|и)?" + NE + "|деньг[а-яё]*|бюджет[а-яё]*|баланс[а-яё]*|финанс[а-яё]*|ушло)");
  const KOP_RX = /(\d+)\s*(?:рубл[а-яё]*|руб[а-яё]*|р\.?)\s*(?:и\s+)?(\d{1,2})\s*коп[а-яё]*/g;
  const LOG_RX = new RegExp("^(?:(?:а|и|ну|так|слушай)\\s+)*(?:если\\s+(?:ещ[её]\\s+|еще\\s+)?не\\s+(?:добавил|записал)[аи]?\\s*,?\\s*(?:то\\s+)?)?"
    + "(?:запиши|занеси|внеси|добавь)\\s+(?:мне\\s+)?"
    + "(?:(?:в|во)\\s+(?:мои\\s+|мой\\s+)?(?:расход[а-яё]*|трат[а-яё]*)|мои\\s+(?:расход[а-яё]*|трат[а-яё]*)|трату|расход[а-яё]*)\\s*[:,—-]?\\s*(?:и\\s+|что\\s+)?(.+)$");
  const FOR_RX = new RegExp("^(?:(?:а|и|ну|так|слушай)\\s+)*(?:запиши|занеси|внеси)\\s+(?:мне\\s+)?"
    + "(\\d[\\d\\s]*(?:[.,]\\d{1,2})?\\s*(?:рубл[а-яё]*|руб[а-яё]*|р\\.|byn|\\$|€|₽)?\\s+за\\s+"
    + "(?!(?:неделю|месяц|день|год|час|минут[а-яё]*|сутки|раз|это|то|что|сегодня|вчера)(?![а-яё]))[а-яa-z].*)$");
  const EAT_RX = /(?:^|[^а-яё])(?:покушал|поел|пообедал|поужинал|позавтракал|перекусил)[аи]?(?![а-яё])/;
  const MORE_RX = /^(?:и\s+|а\s+)?(?:ещ[её]|еще|плюс)\s+(.+)$/;

  const thousands = (t) => String(t || "").replace(/(^|[^\d.,])(\d{1,3})((?:\.\d{3})+)(?![\d.,])/g, (m, p, a, b) => p + a + b.replace(/\./g, ""));
  const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

  function wordsToNumber(text) {
    let t = thousands(String(text || "").toLowerCase().replace(/ё/g, "е"));
    const m = /(\d[\d\s]*(?:[.,]\d{1,2})?)\s*(к(?![а-яё])|k(?![a-z])|тыс[а-яё]*|тыщ[а-яё]*|млн|миллион[а-яё]*)?(?!\d)/.exec(t);
    if (m) {
      let n = parseFloat(m[1].replace(/\s/g, "").replace(",", "."));
      if (m[2]) n *= /^(?:млн|миллион)/.test(m[2]) ? 1e6 : 1000;
      return [n, m.index];
    }
    const words = t.match(/[а-я]+/g) || [];
    let total = 0, cur = 0, frac = null; const used = [];
    for (let i = 0; i < words.length; i++) {
      const w = words[i];
      if (w === "полторы" || w === "полтора") { cur += 1.5; used.push(w); }
      else if (w in UNITS) {
        const u = UNITS[w];
        if ((cur && u < 100 && cur % 100 === 0) || (cur >= 20 && cur % 10 === 0 && u < 10)) cur += u;
        else if (cur && total === 0 && used[used.length - 1] !== "и" && u < 100 && used.length >= 1 && cur < 1000) {
          frac = u;                                    // «восемь пятьдесят» — 8,50: второе число до ста — копейки
          if (i + 1 < words.length && words[i + 1] in UNITS && UNITS[words[i + 1]] < 10 && frac >= 20) { frac += UNITS[words[i + 1]]; i++; }
          used.push(w); break;
        } else cur += u;
        used.push(w);
      } else if (w in SCALES) { total += (cur || 1) * SCALES[w]; cur = 0; used.push(w); }
      else if (used.length && ["рублей", "рубля", "рубль", "долларов", "доллара", "евро"].includes(w)) {
        let j = i + 1, kop = 0;
        while (j < words.length && words[j] in UNITS && UNITS[words[j]] < 100) { kop += UNITS[words[j]]; j++; }
        if (kop && j < words.length && /^(?:копе|цент)/.test(words[j])) frac = kop;
        break;
      } else if (used.length) break;
    }
    if (!used.length) return [null, null];
    let n = total + cur; if (frac != null) n += frac / 100;
    return [n, 0];
  }
  function amountOf(rest) {
    rest = thousands(rest);
    const rx = new RegExp(NW + "(?:за|на|всего|в\\s+сумме|по)\\s+(?=" + NUM_START + ")", "g");
    const ends = []; for (let m; (m = rx.exec(rest));) { ends.push(m.index + m[0].length); if (m[0].length === 0) rx.lastIndex++; }
    for (const e of ends.reverse()) { const [n] = wordsToNumber(rest.slice(e)); if (n) return n; }
    const m = new RegExp("(\\d[\\d\\s]*(?:[.,]\\d{1,2})?\\s*(?:к|тыс[а-яё]*)?)\\s*(?:" + CUR_ANY + ")").exec(rest);
    if (m) return wordsToNumber(m[1])[0];
    return wordsToNumber(rest)[0];
  }
  function currency(text, def) {
    const t = String(text || "").toLowerCase();
    for (const [code, rx] of Object.entries(CURRENCIES)) {
      const r = new RegExp(rx);
      if ((code === "BYN" || code === "RUB") && !r.test(t)) continue;
      if (code === "RUB" && def === "BYN" && !/российск[а-яё]*\s*руб[а-яё]*|(?:^|[^a-z])rub(?![a-z])/.test(t)) continue;
      if (r.test(t)) return code;
    }
    return def;
  }
  function category(text, kind) {
    const t = String(text || "").toLowerCase().replace(/ё/g, "е");
    for (const [name, rx] of (kind === "expense" ? EXPENSE_CATS : INCOME_CATS)) if (new RegExp(rx).test(t)) return name;
    return "Другое";
  }
  const STOP = new RegExp(NW + "(?:" + Object.keys(UNITS).concat(Object.keys(SCALES), ["полторы", "полтора"]).join("|") + ")" + NE, "g");
  function cleanNote(rest) {
    let t = String(rest || "").trim().replace(new RegExp(NW + "(?:за|на|в|по|всего|около|примерно|целых|аж)" + NE + "\\s*$"), "");
    t = t.replace(new RegExp("(\\d[\\d\\s]*(?:[.,]\\d{1,2})?)\\s*(?:к(?![а-яё])|k(?![a-z])|тыс[а-яё]*|тыщ[а-яё]*)?\\s*(?:" + RUB_WORD + "|копе[а-яё]*|"
      + Object.values(CURRENCIES).join("|") + ")?", "g"), " ");
    for (let i = 0; i < 2; i++) t = t.replace(STOP, (m) => m.replace(/[а-яё]+$/, " "));
    for (let i = 0; i < 2; i++) t = t.replace(new RegExp(NW + "(?:рубл[а-яё]*|копе[а-яё]*|доллар[а-яё]*|евро|за|на|в|по|всего|около|примерно|сегодня|вчера|мне|я)" + NE, "g"), (m) => m.replace(/[а-яё]+$/, " "));
    t = t.replace(/[^\wа-яё\s-]/g, " ");
    return t.split(/\s+/).filter(Boolean).join(" ").replace(/^[\s-]+|[\s-]+$/g, "");
  }
  function addOf(kind, verb, rest, t, def, food) {
    const amount = amountOf(rest);
    if (!amount || amount <= 0 || amount > 5e7) return null;
    let note = cleanNote(food ? rest.replace(new RegExp(EAT_RX.source, "g"), " ") : rest.replace(/^(?:купил[аи]?|потратил[аи]?|заплатил[аи]?|оплатил[аи]?)\s+/, ""));
    if (kind === "income" && !note) note = { "получил": "", "заработал": "заработок" }[String(verb || "").replace(/[аи]$/, "")] || "";
    let cat = category(rest + " " + verb, kind);
    if (food && cat === "Другое") cat = "Еда";
    return { op: "add", kind, amount: Math.round(amount * 100) / 100, currency: currency(rest, def), category: cat, note: note.slice(0, 80),
      date: new RegExp(NW + "вчера" + NE).test(t) ? "yesterday" : "today" };
  }
  function splitMany(kind, verb, rest, t, def) {
    const parts = rest.split(/\s*(?:,|;|(?:^|\s)(?:и|а\s+также|плюс)(?=\s|$))\s*/).map(x => x.trim()).filter(Boolean);
    if (parts.length < 2 || parts.length > 6) return null;
    const curRx = new RegExp(CUR_ANY);
    const named = parts.slice().reverse().find(x => curRx.test(x));
    const cur = (named && currency(named, "")) || def;
    const items = [];
    for (const x of parts) {
      const a = amountOf(x), what = cleanNote(x);
      if (!a || a <= 0 || a > 5e7 || !/[а-яa-z]{2}/.test(what)) return null;
      const it = addOf(kind, verb, x, t, cur); if (!it) return null;
      if (!curRx.test(x)) it.currency = cur;
      items.push(it);
    }
    return { op: "multi", items };
  }
  function norm(text) {
    return String(text || "").toLowerCase().replace(/ё/g, "е").replace(/[«»"“”!?]/g, " ").replace(/\s+/g, " ").trim().replace(/^[\s.]+|[\s.]+$/g, "");
  }
  function parse(text, def) {
    def = def || "BYN";
    const raw = String(text || "").trim();
    if (/\n/.test(raw) || raw.split(/\s+/).length > 30) return null;
    let t = norm(raw);
    if (!t) return null;
    if (UNDO_RX.test(t)) return { op: "undo" };
    t = t.replace(KOP_RX, (m, r, k) => `${r},${String(+k).padStart(2, "0")} руб`);
    let m = LOG_RX.exec(t) || FOR_RX.exec(t);
    if (m) return addOf("expense", "", m[1], t, def);
    if (EAT_RX.test(t) && new RegExp("(?:^|[^а-яё])(?:на|за)\\s+" + NUM_START).test(t) && !QUERY_RX.test(t)) return addOf("expense", "", t, t, def, true);
    if (QUERY_RX.test(t)) {
      if (CONVO_RX.test(t)) return null;
      if (!EXP_RX.test(t) && !INC_RX.test(t)) return { op: "query" };
    }
    for (const [kind, rx] of [["expense", EXP_RX], ["income", INC_RX]]) {
      m = rx.exec(t); if (!m) continue;
      const verb = m[1], rest = m[2];
      const amount = amountOf(rest);
      if (!amount || amount <= 0 || amount > 5e7) return null;
      if (kind === "income" && /^(?:получил|пришл|пришел|пришёл|дали|вернули|подарили|поступ)/.test(verb)
          && !new RegExp(CUR_ANY).test(rest) && category(rest, "income") === "Другое") return null;   // «получил 5 сообщений»
      if (kind === "expense" && /^(?:купил[аи]?)\s+(?:билет|подарок)?\s*$/.test(t)) return null;
      return splitMany(kind, verb, rest, t, def) || addOf(kind, verb, rest, t, def);
    }
    return null;
  }
  function parseMore(text, last, def) {
    if (!last) return null;
    const t = norm(text), m = MORE_RX.exec(t); if (!m) return null;
    const rest = m[1];
    if (new RegExp(NW + "(?:раз|минут|час|дн|штук|слов|песн|пример)").test(rest)) return null;
    const amount = amountOf(rest); if (!amount || amount <= 0 || amount > 5e7) return null;
    const kind = last.kind || "expense";
    let cat = category(rest, kind);
    if (cat === "Другое" || !new RegExp(NW + "(?:на|за|в)\\s+[а-яёa-z0-9]").test(rest)) cat = last.category || cat;
    const cur = new RegExp(CUR_ANY).test(rest) ? currency(rest, last.currency || def) : (last.currency || def);
    return { op: "add", kind, amount: Math.round(amount * 100) / 100, currency: cur, category: cat, note: cleanNote(rest).slice(0, 80), date: "today" };
  }
  const api = { parse, parseMore, amountOf, category, cleanNote };
  if (typeof window !== "undefined") window.DewiarMoney = api;
  if (typeof module !== "undefined") module.exports = api;
})();
