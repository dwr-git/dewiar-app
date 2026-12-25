/* Разбор трат и доходов словами — тот же, что core/money.py parse() на компьютере (1.1.53, владелец 07.12: «с затратами
   просто позорище… Лира не справляется с простейшими вещами»; №1374, №1375). Было: компьютер понимал «купил хлеб за 3»,
   «потратил 20 на такси», «2 руб 10 коп», «две покупки сразу» без модели, а телефон — только «запиши в расходы …», и
   остальное уходило модели, которая говорила «записала», не записав. Теперь одна логика на обеих сторонах; общий набор фраз
   (data/money_phrases.json) обязан разбираться одинаково здесь и в core/money.py — сверяет tests/money_layer1207_test.py.
   Меняете разбор — меняйте в обоих местах и добавляйте фразу в набор.
   Без «взгляда назад» в выражениях (старый Safari в веб-версии): границы слов — явным символом перед словом.
   DewiarMoney.parse(text, cur) -> {op:"add", kind, amount, currency, category, note, date:"today"|"yesterday"} |
   {op:"multi", items:[…]} | {op:"undo"} | {op:"query"} | {op:"ask"} (записать трату, суммы нет) | null; parseMore(text, last, cur) — «и ещё 1250 на кафе». */
(function () {
  const L = "а-яёa-z0-9_";                                  // буквы слова (текст уже в нижнем регистре)
  const NW = "(?:^|[^" + L + "])";                          // начало слова: начало строки или не буква (символ поглощается)
  const NE = "(?![" + L + "])";                             // конец слова
  const CURRENCIES = {
    BYN: "бел(?:орусск[а-яё]*)?\\s*руб[а-яё]*|byn|br", RUB: "российск[а-яё]*\\s*руб[а-яё]*|rub|₽",
    // «условных единиц» — доллары (владелец 11.12); «у.е.» — только сразу после числа (UE ниже), как в money.py
    USD: "доллар[а-яё]*|бакс[а-яё]*|usd|\\$|условн[а-яё]*\\s+единиц[а-яё]*", EUR: "евро(?![а-яё])|eur|€", PLN: "злот[а-яё]*|pln", CNY: "юан[а-яё]*|cny",
    UAH: "гривн[а-яё]*|гривен[а-яё]*|грн|uah|₴", KZT: "тенге|kzt|₸", UZS: "узбекск[а-яё]*\\s*сум[а-яё]*|uzs",
    KGS: "киргизск[а-яё]*\\s*сом[а-яё]*|кыргызск[а-яё]*\\s*сом[а-яё]*|kgs", AMD: "драм[а-яё]*|amd|֏",
    GEL: "лари" + NE + "|gel|₾", AZN: "манат[а-яё]*|azn|₼", MDL: "молдавск[а-яё]*\\s*ле[а-яё]*|mdl",
    GBP: "фунт[а-яё]*\\s*стерлинг[а-яё]*|фунт[а-яё]*|gbp|£", ILS: "шекел[а-яё]*|ils|₪", CZK: "чешск[а-яё]*\\s*крон[а-яё]*|czk",
    TRY: "турецк[а-яё]*\\s*лир[а-яё]*|₺",
  };
  const RUB_WORD = "руб[а-яё]*|р" + NE;
  // «20 у.е.», «20уе» — доллары; в CUR_ANY оно стоит всегда после числа (\d…\s*), поэтому без границы слова (без lookbehind —
  // старые WebView); «у Е. Петровой» — не валюта: выбор валюты ищет «у.е.» только сразу после цифры (UE_NUM)
  const UE = "у\\.?\\s?е\\.?(?![а-яё])", UE_NUM = new RegExp("\\d\\s*" + UE);
  const CUR_ANY = RUB_WORD + "|" + Object.values(CURRENCIES).join("|") + "|" + UE;                     // после числа
  const CUR_IN = RUB_WORD + "|" + Object.values(CURRENCIES).join("|") + "|\\d\\s*" + UE;           // «в тексте названа валюта»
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
    ["Техника", "телефон новый|смартфон|ноутбук|компьютер|наушник|техник|гаджет|(?:^|[^а-яё])устройств(?:о|а|ом)(?![а-яё])|xiaomi|сяоми|самсунг|samsung|видеокарт|монитор|телевизор|холодильник|пылесос|стиральн|микроволнов"],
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
  // доход и расход одной фразой, у каждого своя сумма — модели (как money._mixed; ревью 1.2.5: и глаголами, «расходник» — нет)
  const MIXED_IN = /(^|[^а-яё])(?:доход[а-яё]*|получил[аи]?|заработал[аи]?|зарплат[а-яё]*|преми[яюи])(?![а-яё])/;
  const MIXED_OUT = /(^|[^а-яё])(?:расход(?!ник)[а-яё]*|потратил[аи]?|купил[аи]?|заплатил[аи]?|оплатил[аи]?)(?![а-яё])/;
  const mixed = (t) => MIXED_IN.test(t) && MIXED_OUT.test(t) && (t.match(/\d+(?:[.,]\d+)?/g) || []).length >= 2 && !QUERY_RX.test(t);
  const CONVO_RX = new RegExp(NW + "(?:менял|меняли|поменял|сколько\\s+раз|говорил|обсуждал|остановил|закладыва|заложил|планир|трать(?:те)?(?![а-яё]))");   // «не трать мои деньги» — упрёк, не вопрос (19.12)
  const QUERY_RX = new RegExp("(?:сколько|какие|покажи|какой|что\\s+с|каков|мои|расскажи\\s+про)" + NE + ".*" + NW
    + "(?:потратил[а-яё]*|трат[а-яё]*|расход[а-яё]*|доход[а-яё]*|заработал[а-яё]*|получил(?:а|и)?" + NE + "|деньг[а-яё]*|бюджет[а-яё]*|баланс[а-яё]*|финанс[а-яё]*|ушло)");
  /* 22.12 (№1555: «Рубль 90 копеей купил пирожное», «1р90к» — с третьей попытки, «за рубль девяносто» — 90 рублей): рубли с
     копейками одним местом — и для траты, и для «сумму назвал человек»; как kopecks в core/money.py (без взгляда назад) */
  const longFirst = (o) => Object.keys(o).filter(w => w !== "ноль").sort((p, q) => q.length - p.length).join("|");
  const K_W = longFirst(UNITS), K_S = longFirst(SCALES);
  const K_N = "(?:\\d{1,2}(?!\\d)|(?:" + K_W + ")(?:\\s+(?:" + K_W + "))?(?![а-яё]))";
  const K_END = "(?=\\s*$|\\s*[,.;)]|\\s+(?:за|на|и)(?![а-яё]))";
  const KOP_RX = new RegExp("(^|[^\\d.,а-яё])(?:(\\d+)\\s*|((?:(?:" + K_W + "|" + K_S + ")\\s+){1,5}))?(руб[а-яё]*\\.?|р\\.?(?![а-яё]))\\s*(?:и\\s+)?(" + K_N
    + ")(\\s*коп[а-яё]*\\.?(?![а-яё])|к(?![а-яё])|\\s+к" + K_END + ")?(?=\\s*([а-яё%]+)?)", "g");
  const KOP_ONLY_RX = new RegExp("(^|[^\\d.,а-яё])(" + K_N + ")\\s*(?:копе[а-яё]*|коп(?![а-яё])\\.?)", "g");
  const RUB_ONE_RX = /(^|[^а-яё])(за|на|потратил[аи]?|заплатил[аи]?|отдал[аи]?)\s+рубль(?=\s*$|\s+(?:за|на|купил)(?![а-яё])|\s*[,.])/g;
  const KOP_NOT = /^(?:шт|кг|кило|грам|г$|л$|литр|минут|мин$|час|дн|день|недел|месяц|раз|процент|%|человек|пар|пач|бутыл|билет|порц|метр|км$)/;
  const kn = (x) => { x = String(x || "").trim(); if (/^\d+$/.test(x)) return +x; let total = 0, cur = 0;
    for (const w of x.split(/\s+/)) { if (w in SCALES) { total += (cur || 1) * SCALES[w]; cur = 0; } else cur += UNITS[w] || 0; } return total + cur; };
  function kopecks(t) {
    t = String(t || "").replace(KOP_RX, (all, pre, dig, words, rub, kop, unit, nxt, at, src) => {
      const bare = !dig && !words, k = kn(kop);
      if ((bare && rub !== "рубль") || k > 99) return all;
      if (unit === "к" && !/\d$/.test(kop)) return all;
      if (!unit && (rub !== "рубль" || (k < 10 && nxt) || KOP_NOT.test(nxt || ""))) return all;
      const end = src[at + all.length];
      return `${pre}${dig || (bare ? 1 : kn(words))},${String(k).padStart(2, "0")} руб${nxt && end && !/\s/.test(end) ? " " : ""}`;
    });
    t = t.replace(KOP_ONLY_RX, (all, pre, x, at, src) => { const k = kn(x);
      return k > 99 || /(?:руб[а-яё]*\.?|р\.?)\s*(?:и\s+)?$/.test(src.slice(0, at + pre.length)) ? all : `${pre}0,${String(k).padStart(2, "0")} руб`; });
    return t.replace(RUB_ONE_RX, "$1$2 1 руб");
  }
  const LOG_RX = new RegExp("^(?:(?:а|и|ну|так|слушай)\\s+)*(?:если\\s+(?:ещ[её]\\s+|еще\\s+)?не\\s+(?:добавил|записал)[аи]?\\s*,?\\s*(?:то\\s+)?)?"
    + "(?:запиши|занеси|внеси|добавь)\\s+(?:(?:мне|пожалуйста)\\s+)*"
    + "(?:(?:в|во)\\s+(?:мои\\s+|мой\\s+)?(?:расход[а-яё]*|трат[а-яё]*)|мои\\s+(?:расход[а-яё]*|трат[а-яё]*)|трату|расход(?:ы|ов)?(?![а-яё]))\\s*[:,—-]?\\s*(?:и\\s+|что\\s+)?(.+)$");
  const FOR_RX = new RegExp("^(?:(?:а|и|ну|так|слушай)\\s+)*(?:запиши|занеси|внеси)\\s+(?:мне\\s+)?"
    + "(\\d[\\d\\s]*(?:[.,]\\d{1,2})?\\s*(?:рубл[а-яё]*|руб[а-яё]*|р\\.|byn|\\$|€|₽)?\\s+за\\s+"
    + "(?!(?:неделю|месяц|день|год|час|минут[а-яё]*|сутки|раз|это|то|что|сегодня|вчера)(?![а-яё]))[а-яa-z].*)$");
  // 1.1.89: «8,19 за столовую» — сумма и «за что» без глагола, не длиннее шести слов — трата (как BARE_FOR_RX в core/money.py)
  // ревью 1.1.89: только с валютой или узнанной категорией (bareFor), дата — модели — как _bare_for в core/money.py
  const BARE_FOR_RX = new RegExp("^(\\d[\\d\\s]*(?:[.,]\\d{1,2})?\\s*(рубл[а-яё]*|руб[а-яё]*|р\\.|byn|\\$|€|₽|долл[а-яё]*|евро)?\\s+за\\s+"
    + "((?!(?:неделю|месяц|день|год|час|минут[а-яё]*|сутки|раз|это|то|что|сегодня|вчера|всё|все)(?![а-яё]))[а-яa-z][^\\d]*))$");
  const EAT_RX = /(?:^|[^а-яё])(?:покушал|поел|пообедал|поужинал|позавтракал|перекусил)[аи]?(?![а-яё])/;
  const MORE_RX = /^(?:(?:и\s+|а\s+)?(?:ещ[её]|еще|плюс)\s+|(?:и|а)\s+(?=\d))(.+)$/;   // «И 170 на такси» — как money.MORE_RX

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
    if (UE_NUM.test(t)) return "USD";
    for (const [code, rx] of Object.entries(CURRENCIES)) {
      const r = new RegExp(rx);
      if ((code === "BYN" || code === "RUB") && !r.test(t)) continue;
      if (code === "RUB" && def === "BYN" && !/российск[а-яё]*\s*руб[а-яё]*|(?:^|[^a-z])rub(?![a-z])/.test(t)) continue;
      if (r.test(t)) return code;
    }
    if (def && !["BYN", "RUB", "UAH"].includes(def) && new RegExp(NW + "(?:" + RUB_WORD + ")|\\d\\s*(?:" + RUB_WORD + ")").test(t)) return rubOf(def);   // №1581: названные рубли — рубли (как money._currency)
    return def;
  }
  /* «Валюта по умолчанию — рубли», «веди траты всегда в долларах» -> код | "" (как money.currency_cmd) */
  const CUR_SET = /^(?:(?:лира|патрик|я же сказала?|что|пожалуйста|нет|ну|а|и|давай)[, ]+)*(?:(?:сделай|поменяй|смени|переключи|поставь|установи|выбери|измени|пусть будет|пусть)[, ]+)?(?:моя |мою )?(?:основн[а-я]+ |главн[а-я]+ )?валют(?:[ауы]|ой)?(?: по умолчанию| всегда| везде| теперь| основная| в настройках| в приложении| в тратах)*(?: ?[-—–:,]| на| в| это| будет| пусть будет| всегда| теперь)* ([а-яa-z$€₽]+(?: +(?:рубл[а-я]*|доллар[а-я]*|франк[а-я]*|лир[а-я]*|сша))?)(?: пожалуйста| всегда| теперь| везде)*$/;
  const CUR_LEAD = /^(?:(?:лира|патрик|пожалуйста|нет|ну|а|и|давай)[, ]+)*(?:веди|записывай|считай|пиши|показывай)(?: мне)?(?: все| мои)?(?: траты| деньги| расходы| всё| все)(?: всегда| теперь| везде)* в ([а-яa-z$€₽]+(?: +(?:рубл[а-я]*|доллар[а-я]*|франк[а-я]*|лир[а-я]*|сша))?)(?: пожалуйста| всегда| теперь| везде)*$/;
  function currencyCmd(text, home) {
    const t = String(text || "").toLowerCase().replace(/ё/g, "е").replace(/\s+/g, " ").replace(/^[ .!]+|[ .!]+$/g, "");
    const m = t.length <= 90 ? CUR_SET.exec(t) || CUR_LEAD.exec(t) : null;
    if (!m || m[1] === "не" || m[1] === "нет") return "";
    return currency("1 " + m[1], "") || (m[1].startsWith("рубл") ? home || "RUB" : "");
  }
  /* валюта, названная у этой суммы (как money.currency_near) */
  function currencyNear(text, amount, def) {
    const want = Math.round(+amount * 100) / 100, s = String(text || "").slice(0, 2000).toLowerCase();
    const rx = /(^|[^\d.,])(\d{1,3}(?:[ \u00a0]\d{3})+|\d+)([.,]\d{1,2})?\s*([^\d\s,;.!?]+(?:\s+[^\d\s,;.!?]+)?|р\.)/g;
    for (let m; (m = rx.exec(s));) {
      if (Math.abs(+(m[2].replace(/\D/g, "") + (m[3] || "").replace(",", ".")) - want) >= 0.005) continue;
      const c = currency("1 " + m[4], "") || (new RegExp("^(?:" + RUB_WORD + ")").test(m[4]) ? rubOf(def) : "");
      if (c === "RUB" && rubOf(def) === "BYN" && !/российск|(?:^|[^a-z])rub(?![a-z])/.test(m[4])) return "BYN";   // №1101
      if (c) return c;
    }
    return "";
  }
  let RUB_HOME = "RUB";                                    // чьи «рубли» дома (BYN — Беларусь, UAH — Украина): ставит curRefresh
  const rubOf = (def) => ["BYN", "RUB", "UAH"].includes(def) ? def : RUB_HOME;
  /* в какой валюте человек сам ведёт деньги -> код | "" (как Money.usual_currency) */
  function usual(items, home = "", last = 60) {      // home — по поясу: треть записей и больше в ней — она (три записи, две в долларах — ещё не «ведёт в долларах»)
    const its = (items || []).slice().sort((a, b) => String(a.date || "").localeCompare(String(b.date || "")) || (+a.created || 0) - (+b.created || 0)).slice(-last);
    const cnt = {}; let n = 0; its.forEach(x => { const c = String(x.currency || "").toUpperCase(); if (c) { cnt[c] = (cnt[c] || 0) + 1; n++; } });
    const top = Object.entries(cnt).sort((a, b) => b[1] - a[1])[0];
    return n >= 3 && (cnt[home] || 0) * 3 < n && top[1] * 2 >= n ? top[0] : "";
  }
  function bareFor(t) {
    const m = t.split(/\s+/).length <= 6 ? BARE_FOR_RX.exec(t) : null;
    return m && (m[2] || category(m[3], "expense") !== "Другое") ? m : null;
  }
  function category(text, kind) {
    const t = String(text || "").toLowerCase().replace(/ё/g, "е");
    for (const [name, rx] of (kind === "expense" ? EXPENSE_CATS : INCOME_CATS)) if (new RegExp(rx).test(t)) return name;
    return "Другое";
  }
  const STOP = new RegExp(NW + "(?:" + Object.keys(UNITS).concat(Object.keys(SCALES), ["полторы", "полтора"]).join("|") + ")" + NE, "g");
  function cleanNote(rest) {
    // №1419: просьба записать в середине фразы и повтор — не описание (как money._clean_note)
    rest = String(rest || "").replace(new RegExp(NW + "(?:запиш|занес|внес|внёс|добав|отмет)[а-яё]*\\s+(?:мне\\s+)?(?:в\\s+|на\\s+)?(?:мои\\s+|мой\\s+)?(?:расход|трат|доход|деньг)[а-яё]*", "gi"), (m) => m.match(/^[^а-яё]*/i)[0] + " ");
    let t = String(rest || "").trim().replace(new RegExp(NW + "(?:за|на|в|по|всего|около|примерно|целых|аж)" + NE + "\\s*$"), "");
    t = t.replace(new RegExp("(\\d[\\d\\s]*(?:[.,]\\d{1,2})?)\\s*(?:к(?![а-яё])|k(?![a-z])|тыс[а-яё]*|тыщ[а-яё]*)?\\s*(?:" + RUB_WORD + "|копе[а-яё]*|"
      + Object.values(CURRENCIES).join("|") + "|" + UE + ")?", "g"), " ");
    for (let i = 0; i < 2; i++) t = t.replace(STOP, (m) => m.replace(/[а-яё]+$/, " "));
    // 1.1.65 (№1401): «потратил на магазин» → «магазин»; «до магазина» — огрех распознавания «в»
    for (let i = 0; i < 2; i++) t = t.replace(new RegExp(NW + "(?:рубл[а-яё]*|копе[а-яё]*|доллар[а-яё]*|евро|за|на|в|по|всего|около|примерно|сегодня|вчера|мне|я|до|из|у|это|не|нет|"
      + "потратил[аи]?|купил[аи]?|покупал[аи]?|заплатил[аи]?|оплатил[аи]?)" + NE, "g"), (m) => m.replace(/[а-яё]+$/, " "));
    t = t.replace(/[^\wа-яё\s-]/g, " ");
    t = t.split(/\s+/).filter(Boolean).join(" ").replace(/^[\s-]+|[\s-]+$/g, "");
    return t.replace(/(^|\s)([\wа-яё][\wа-яё ]{2,}?) \2(?=\s|$)/gi, "$1$2");   // «устройство xiaomi устройство xiaomi» — один раз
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
  /* 1.1.65 (№1401, №1402) — как core/money.py: «запиши в расходы» без суммы — op "ask"; поправка «не 37, а 27»; «13 71» —
     рубли и копейки; сумма до глагола; несколько трат без «и» — по суммам с валютой */
  const RS = "(?:расход(?:ы|ов|ах|е)?|трат(?:ы|у|ах)?)";
  // №1514 (как money.ASK_RX): «по этому чеку / у этому чеку добавь в мои расходы», «добавь этот чек в расходы» — без суммы
  const ASK_RX = new RegExp("^(?:(?:а|и|ну|так|слушай|это|вот)\\s+)*(?:(?:по|у|к|с|из|для)\\s+(?:этому|этого|этим|этой|моему|тому)?\\s*(?:чек[а-яё]*|фото[а-яё]*|снимк[а-яё]*)\\s+(?:пожалуйста\\s+)?)?"
    + "(?:запиши|занеси|внеси|добавь)\\s+(?:(?:мне|это|его|чек|пожалуйста|этот\\s+чек|мой\\s+чек)\\s+)*"
    + "(?:(?:в|во)\\s+(?:мои\\s+|мой\\s+)?" + RS + "|мои\\s+" + RS + "|трату|расход(?:ы)?|чек(?:и)?)"
    + "(?:\\s+(?:в|во)\\s+(?:мои\\s+)?" + RS + ")?(?:\\s+(?:с|по)\\s+(?:чек(?:у|ам)|фото|снимк[уа]))?(?:\\s+(?:пожалуйста|плиз))?$");
  const FIX_RX = new RegExp("\\s*,?\\s*(?:^|[^а-яё])не\\s+(\\d+(?:[.,]\\d{1,2})?)\\s*(?:руб[а-яё]*|р(?![а-яё])\\.?)?\\s*,?\\s+а\\s+(\\d+(?:[.,]\\d{1,2})?)(?:\\s*(?:руб[а-яё]*|р(?![а-яё])\\.?))?");
  const PAIR_RX = /(^|[^\d.,])(\d{1,4}) (\d{2})(?![\d.,])(?!\s*(?:руб[а-яё]*|р(?![а-яё])|коп[а-яё]*))/g;
  const LEAD_AMT_RX = new RegExp("^((?:(?:а|и|ну|так|слушай|запиши|я)\\s+)*)(\\d[\\d ]*(?:[.,]\\d{1,2})?(?:\\s*(?:" + CUR_ANY + ")\\.?)?)\\s+(потратил[аи]?|заплатил[аи]?|оплатил[аи]?|отдал[аи]?|купил[аи]?|расход)\\s+(.+)$");
  const FILLER_RX = /^(?:(?:э+(?:-э+)*|эм+|отлично|хорошо|окей|ок|ладно|так|ну|слушай)(?:[\s,.!-]+|$))+/;
  // «запиши в доход 200 рублей» (1.1.66, живая речь); другой день, кроме «сегодня / вчера», — день считает модель
  const INC_LOG_RX = new RegExp("^(?:(?:а|и|ну|так|слушай)\\s+)*(?:запиши|занеси|внеси|добавь)\\s+(?:(?:мне|пожалуйста)\\s+)*"
    + "(?:(?:в|во)\\s+(?:мои\\s+|мой\\s+)?доход[а-яё]*|доход(?:ы)?(?![а-яё]))\\s*[:,—-]?\\s*(?:и\\s+|что\\s+)?(.+)$");
  const OTHER_DAY_RX = new RegExp(NW + "(?:позавчера|(?:в|во)\\s+(?:понедельник|вторник|среду|четверг|пятницу|субботу|воскресенье)|(?:на\\s+)?прошл[а-яё]+\\s+неде[а-яё]+|"
    + "\\d{1,2}\\s+(?:января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря))");
  const AMT_TOK = "(^|[^\\d.,])(\\d+(?:[.,]\\d{1,2})?(?:\\s*(?:" + CUR_ANY + ")|(?=\\s+на\\s)))";   // или без валюты перед «на …» (1.1.97)
  const AMT_CUR = "(^|[^\\d.,])(\\d+(?:[.,]\\d{1,2})?\\s*(?:" + CUR_ANY + "))";   // только с валютой (доход: «2 на 3 месяца» — не доход)
  function spoken(t) {
    t = t.replace(FILLER_RX, "");
    for (let i = 0; i < 3; i++) {
      const m = FIX_RX.exec(t); if (!m) break;
      const head = t.slice(0, m.index), bad = m[1], good = m[2];
      const rx = new RegExp("(^|[^\\d.,])" + esc(bad) + "(?!\\d|[.,]\\d)", "g"); let h = null;
      for (let x; (x = rx.exec(head));) h = x;
      if (!h) break;
      const at = h.index + h[1].length;
      t = (head.slice(0, at) + good + head.slice(at + bad.length) + " " + t.slice(m.index + m[0].length)).trim();
    }
    t = t.replace(PAIR_RX, (m, p, a, b) => +a < 10000 ? `${p}${a},${b}` : m);
    const m = LEAD_AMT_RX.exec(t);
    if (m && !(/^купил/.test(m[3]) && !new RegExp(CUR_IN).test(m[2]))) t = `${m[1]}${m[3]} ${m[2]} ${m[4]}`;   // «2 купил билета» — не сумма
    return t.split(/\s+/).filter(Boolean).join(" ");
  }
  function splitAmounts(kind, verb, rest, t, def) {
    const rx = new RegExp(AMT_TOK, "g"), starts = [];
    for (let m; (m = rx.exec(rest));) starts.push(m.index + m[1].length);
    if (starts.length < 2 || starts.length > 6) return null;
    const cuts = [0].concat(starts.slice(1), [rest.length]);
    const parts = []; for (let i = 0; i < cuts.length - 1; i++) parts.push(rest.slice(cuts[i], cuts[i + 1]).replace(/^[\s,;]+|[\s,;]+$/g, ""));
    const items = [];
    for (const x of parts) {
      if ((x.match(new RegExp(AMT_TOK, "g")) || []).length !== 1) return null;
      if (!/[а-яa-z]{2}/.test(cleanNote(x))) return null;
      const it = addOf(kind, verb, x, t, def); if (!it) return null;
      items.push(it);
    }
    return { op: "multi", items };
  }
  function splitMany(kind, verb, rest, t, def) {
    // запятая внутри суммы («2,70») — не разделитель
    const parts = rest.replace(/(\d),(\d)/g, "$1\u0001$2").split(/\s*(?:,|;|(?:^|\s)(?:и|а\s+также|плюс)(?=\s|$))\s*/).map(x => x.replace(/\u0001/g, ",").trim()).filter(Boolean);
    if (parts.length < 2 || parts.length > 6) return splitAmounts(kind, verb, rest, t, def);
    const curRx = new RegExp(CUR_IN);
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
  /* Поправка и удаление записи словами — как money.fix_of на компьютере (владелец 15.12, пакет 1481: «оставил расход, потом
     попытался отменить или откорректировать — Лира не понимала и не видела его»). Классы — tests/money_fix1215_test.py.
     op "fix": act "delete" (find — какую) | "update" (was — что названо «было», to — [сумма|null, валюта|null]); какую запись
     править, решает программа по записям (moneyFixQuick в 11-commands.js), а не модель. */
  const BOOK = "(?:расход[а-яё]*|трат[а-яё]*|доход[а-яё]*|покупк[а-яё]*)", DEL_V = "(?:отмени|удали|убери|сотри|вычеркни)";
  const PLZ = "(?:(?:мне|пожалуйста|плиз|ее|её|его)\\s+)*";
  // «запись» — только «запись о трате / про расход»: «отмени запись к парикмахеру», «удали запись в дневнике» — не деньги (ревью 1.1.84)
  const DEL_WHAT_RX = new RegExp("^" + DEL_V + "\\s+" + PLZ + "(?:(?:последн[а-яё]+|эту|ту|мою)\\s+)?(?:" + BOOK + "|запись\\s+(?:о|об|про)\\s+" + BOOK + ")\\s+(?:(?:на|за|про|о|об|с|со)\\s+)?(.+)$");
  const DEL_FROM_RX = new RegExp("^" + DEL_V + "\\s+" + PLZ + "(?:из\\s+(?:моих\\s+)?(" + BOOK + ")\\s+(.+)|(.+?)\\s+из\\s+(?:моих\\s+)?(" + BOOK + "))$");
  const NOT_WHAT_RX = /^(?:за\s+)?(?:сегодня|вчера|позавчера|неделю|месяц|год|все|всё|их|это|эту)$|^(?:все|всё)\s|\d{1,2}\s+(?:январ|феврал|март|апрел|ма[йя]|июн|июл|август|сентябр|октябр|ноябр|декабр)/;
  const FIX_LEAD_ONE = "(?:(?:нет|ой|стоп|извини|прости|подожди|погоди|я\\s+ошибся|я\\s+ошиблась|ошибся|ошиблась|ошибка|поправка|там|это|было|была|были)\\s*[,:.!-]?\\s*)";
  const FIX_LEAD = "^" + FIX_LEAD_ONE + "*";
  const NOT_BUT_RX = new RegExp(FIX_LEAD + "не\\s+([^,]+?)\\s*,?\\s+а\\s+(.+?)(?:\\s*[,.]?\\s*(?:исправь|поправь|пожалуйста)(?:\\s+пожалуйста)?)?$");
  const FIX_VERB_RX = new RegExp("^(?:исправь|поправь|измени|поменяй|замени|перепиши)\\s+" + PLZ + "(?:(?:сумму|валюту)\\s+)?(?:(?:в\\s+)?(?:последн[а-яё]+|эт[а-яё]+|прошл[а-яё]+)\\s+)?"
    + "(?:" + BOOK + "|запис[а-яё]+)?\\s*(?:(?:на|за|про)\\s+([^\\d].*?)\\s+)?(?:(?:на|в)\\s+|[:—-]\\s*)(.+)$");
  // «исправь трату кофе на 6», «поправь расход на гугл: 20 долларов» — запись названа словами
  const FIX_WHAT_RX = new RegExp("^(?:исправь|поправь|измени|поменяй|замени|перепиши)\\s+" + PLZ + "(?:(?:сумму|валюту)\\s+)?(?:(?:в\\s+)?(?:последн[а-яё]+|эт[а-яё]+|прошл[а-яё]+)\\s+)?"
    + "(?:" + BOOK + "|запис[а-яё]+)\\s+(?:(?:на|за|про)\\s+)?([^\\d\\s].*?)\\s*(?:\\s(?:на|в)\\s+|[:—-]\\s*)(.+)$");
  const CUR_ONLY_RX = new RegExp(FIX_LEAD + "(?:это\\s+)?(?:был[аио]?\\s+)?(?:в\\s+)?([^,]+?)(?:\\s*,?\\s*а\\s+не\\s+(?:в\\s+)?(.+?))?$");
  // «…, добавь в мои расходы» в конце фразы — просьба записать, а не вопрос (пакет 1481: ответ-отчёт вместо записи)
  const TAIL_LOG_RX = /^(.+?)\s*[,.;—-]?\s*(?:и\s+)?(?:добавь|запиши|занеси|внеси)\s+(?:(?:это|мне|пожалуйста|его|ее|её)\s+)*(?:(?:в|во)\s+(?:мои\s+|мой\s+)?(расход[а-яё]*|трат[а-яё]*|доход[а-яё]*)|мои\s+(?:расход[а-яё]*|трат[а-яё]*))(?:\s+(?:пожалуйста|плиз))?$/;
  const CUR_WORDS = new RegExp("(?:" + RUB_WORD + "|" + Object.values(CURRENCIES).join("|") + "|" + UE + "|" + NW + "(?:белорусск|российск|американск)[а-яё]*" + NE + ")", "g");
  function amtCur(x, def) {
    x = String(x || "").replace(/,/g, " ").split(/\s+/).filter(Boolean).join(" ").replace(/^[\s.]+|[\s.]+$/g, "").replace(/^(?:в|на)\s+/, "");
    if (!x) return null;
    const cur = new RegExp(CUR_IN + "|" + RUB_WORD).test(x) ? currency(/\d/.test(x) ? x : "1 " + x, def) : null;
    const n = wordsToNumber(x)[0];
    let left = thousands(x).replace(/\d[\d\s]*(?:[.,]\d{1,2})?/g, " ").replace(CUR_WORDS, " ");
    if (n) left = left.replace(new RegExp(NW + "(?:" + Object.keys(UNITS).concat(Object.keys(SCALES), ["полторы", "полтора"]).join("|") + ")" + NE, "g"), " ");
    if (left.replace(/[\s.-]/g, "") || !(n || cur)) return null;
    return [n ? Math.round(n * 100) / 100 : null, cur];
  }
  function fixOf(t, def) {
    const td = t.replace(/,/g, " ").split(/\s+/).filter(Boolean).join(" ");     // «удали, пожалуйста, трату гугл»
    let m = DEL_FROM_RX.exec(td), what = "", book = td;
    if (m) { what = m[2] || m[3] || ""; book = m[1] || m[4] || td; }
    else if ((m = DEL_WHAT_RX.exec(td))) what = m[1];
    if (m) {
      what = what.replace(/^[\s.,]+|[\s.,]+$/g, "").replace(/\s+(?:пожалуйста|плиз)$/, "");
      if (!what || NOT_WHAT_RX.test(what) || new RegExp("^(?:последн[а-яё]+|эту|ту)?\\s*" + BOOK + "$").test(what)) return null;
      return { op: "fix", act: "delete", find: what, kind: /доход/.test(book) ? "income" : "", was: null, to: null };
    }
    if ((m = NOT_BUT_RX.exec(t))) {
      const a = amtCur(m[1], def); let b = amtCur(m[2], def);
      if (!a || !b || (a[0] === b[0] && a[1] === b[1])) return null;
      if (b[0] == null && a[0] != null && b[1]) b = [a[0], b[1]];                // «не 20 рублей, а долларов»
      return { op: "fix", act: "update", find: "", kind: "", was: a, to: b };
    }
    for (const rx of [FIX_VERB_RX, FIX_WHAT_RX]) {
      m = rx.exec(t); const b = m && amtCur(m[2], def);
      if (b) return { op: "fix", act: "update", find: (m[1] || "").trim(), kind: "", was: null, to: b };
    }
    if (FIX_VERB_RX.test(t) || FIX_WHAT_RX.test(t)) return null;
    m = CUR_ONLY_RX.exec(t);
    // только валюта — с вводным словом («это были доллары», «нет, в долларах») или с «а не в рублях»; просто «доллары» — нет
    if (m && (m[2] || new RegExp("^" + FIX_LEAD_ONE + "+").test(t))) {
      const b = amtCur(m[1], def), a = m[2] ? amtCur(m[2], def) : null;
      if (b && b[0] == null && b[1] && (!m[2] || (a && a[0] == null && a[1] !== b[1]))) return { op: "fix", act: "update", find: "", kind: "", was: a, to: b };
    }
    return null;
  }
  // 1.1.97: обращение и вежливость перед тратой — общий слой leadparse.js (как money.parse → core/lead.py)
  const POLITE = (typeof window !== "undefined" && window.DewiarLead) || (typeof require === "function" ? require("./leadparse.js")
    : { strip: (t) => String(t || ""), parseWith: (one, t) => one(t) })   // без leadparse.js (страница с одним разбором) — как раньше;
  function parse(text, def) { return POLITE.parseWith((x) => parse0(x, def), String(text || "").trim()); }
  function parse0(text, def) {
    def = def || "BYN";
    const raw = String(text || "").trim();
    if (/\n/.test(raw) || raw.split(/\s+/).length > 30) return null;
    let t = norm(raw);
    if (!t) return null;
    if (UNDO_RX.test(t)) return { op: "undo" };
    if (mixed(t)) return null;   // доход и расход с двумя суммами одной фразой — модели, а не половину (19.12)
    { const fx = fixOf(t, def); if (fx) return fx; }
    { const m_ = TAIL_LOG_RX.exec(t); if (m_ && amountOf(m_[1])) t = (/^доход/.test(m_[2] || "") ? "запиши в доход " : "запиши в расходы ") + m_[1]; }
    t = kopecks(t);
    t = spoken(t);
    if (ASK_RX.test(t.replace(/,/g, " ").split(/\s+/).filter(Boolean).join(" "))) return { op: "ask" };
    if (OTHER_DAY_RX.test(t) && (LOG_RX.test(t) || INC_LOG_RX.test(t) || EXP_RX.test(t) || INC_RX.test(t) || FOR_RX.test(t) || EAT_RX.test(t) || bareFor(t))) return null;   // день — модели (№1314)
    let m = INC_LOG_RX.exec(t);
    // сумма — с валютой или одно число; «добавь доходы за 3 месяца» — не доход 3
    if (m && amountOf(m[1]) && (new RegExp(AMT_CUR).test(thousands(m[1])) || /^[\s—-]*\d[\d\s.,]*$/.test(m[1]))) return addOf("income", "", m[1], t, def);
    m = LOG_RX.exec(t) || FOR_RX.exec(t) || bareFor(t);
    if (m) {
      // «запиши в расходы чек / покупки» — суммы нет: спросить; «запиши расходы на свадьбу: зал, кольца» — список, не трата
      if (!amountOf(m[1])) return m[1].split(/\s+/).filter(Boolean).length <= 3 && !/:/.test(m[1]) ? { op: "ask" } : null;
      return splitMany("expense", "", m[1], t, def) || addOf("expense", "", m[1], t, def);
    }
    if (EAT_RX.test(t) && new RegExp("(?:^|[^а-яё])(?:на|за)\\s+" + NUM_START).test(t) && !QUERY_RX.test(t)) return addOf("expense", "", t, t, def, true);
    if (QUERY_RX.test(t)) {
      if (CONVO_RX.test(t)) return null;
      if (!EXP_RX.test(t) && !INC_RX.test(t)) return { op: "query" };
    }
    for (const [kind, rx] of [["expense", EXP_RX], ["income", INC_RX]]) {
      m = rx.exec(t); if (!m) continue;
      const verb = m[1], rest = m[2];
      const amount = amountOf(rest);
      if (!amount && kind === "expense" && BOUGHT_ASK_RX.test(t) && !String(text || "").includes("?")) return { op: "ask", bought: true };   // «Купил молоко» (стенд 18.12)
      if (!amount || amount <= 0 || amount > 5e7) return null;
      if (kind === "income" && /^(?:получил|пришл|пришел|пришёл|дали|вернули|подарили|поступ)/.test(verb)
          && !new RegExp(CUR_IN).test(rest) && category(rest, "income") === "Другое") return null;   // «получил 5 сообщений»
      if (kind === "expense" && /^(?:купил[аи]?)\s+(?:билет|подарок)?\s*$/.test(t)) return null;
      return splitMany(kind, verb, rest, t, def) || addOf(kind, verb, rest, t, def);
    }
    return String(text || "").includes("?") ? null : verbless(t, def);   // «вода 1 рубль?» — вопрос (ревью 1.2.0)
  }
  /* стенд 18.12 (как money._verbless): «зубная паста две тысячи рублей в категории продукты» — трата без глагола: что, сколько
     с валютой, категория словами или понятная по названию. Не сюда: «билет стоит 20 рублей», «курс 3 рубля», «зарплата…» */
  const BOUGHT_ASK_RX = /^(?:(?:а|и|ну|так|слушай)\s+)*(?:я\s+)?(?:сегодня\s+)?(?:купил[аи]?|оплатил[аи]?|заплатил[аи]?\s+за)\s+(?!(?:билет|подарок)\s*$)(?!(?:.*[^а-яё])?(?:вчера|сегодня|давно|недавно|когда|раньше|уже|бы|тебе|ему|ей|им|вам|нам|что|как|ничего|всё|все|это|то|его|её|их|кого|чего|зачем|почему)(?![а-яё]))[а-яёa-z-]+(?:\s+[а-яёa-z-]+)?$/;
  const VERBLESS_CUR_RX = new RegExp("\\s(?:" + CUR_ANY + ")\\.?(?:\\s+(?:в\\s+категори[июи]|категори[яю])\\s+([а-яё][а-яё ]{1,30}))?$");
  const VERBLESS_NOT_RX = /(^|[^а-яё])(?:сто[ия]т[а-яё]*|стоил[а-яё]*|цен[аыуе]|курс[а-яё]*|долг[а-яё]*|долж[а-яё]+|зарплат[а-яё]*|получ[а-яё]*|продал[а-яё]*|прода[а-яё]*|скидк[а-яё]*|сколько|почем|бюджет[а-яё]*|кошел[а-яё]*|баланс[а-яё]*|остал[а-яё]*|налог[а-яё]*|штраф[а-яё]*|кредит[а-яё]*|доход[а-яё]*|заработ[а-яё]*|перевод[а-яё]*|на\s+счет[а-яё]*|потрат[а-яё]*|купил[а-яё]*|заплатил[а-яё]*|оплатил[а-яё]*|отдал[а-яё]*|скинул[а-яё]*|спустил[а-яё]*|задонатил[а-яё]*|получил[а-яё]*|подорож[а-яё]*|подешев[а-яё]*|аж|целых|всего|почти|около|примерно|уже|теперь|раньше|обычно|бывает|хочу|хочет[а-яё]*|хочется|хотел[аио]?|нужн[а-яё]*|надо|бы|выигр[а-яё]*|приз[а-яё]*|вчера|позавчера|завтра|послезавтра|недел[а-яё]*|месяц[а-яё]*|год[а-яё]*|утром|вечером|мама|маме|мамы|маму|папа|папе|папы|муж|мужу|мужа|жена|жене|жены|сын|сыну|сына|дочь|дочке|дочери|сосед|соседа|соседу|друг|подруга|коллега|коллеге|брат|брату|сестра|сестре|бабушка|бабушке|дедушка|дедушке|он|она|они|оно|ему|ей|им|мы|ты|вы)(?![а-яё])/;   // ревью 1.2.0 (как money.VERBLESS_NOT_RX)
  const VERBLESS_BIG_RX = /(^|[^а-яё])(?:машин[а-яё]*|автомобил[а-яё]*|квартир[а-яё]*|дом|дача|дачу|участок|гараж[а-яё]*|телефон[а-яё]*|смартфон[а-яё]*|айфон[а-яё]*|ноутбук[а-яё]*|компьютер[а-яё]*|телевизор[а-яё]*|холодильник[а-яё]*)(?![а-яё])/;
  const VERBLESS_PREP = new Set(["в", "во", "на", "у", "за", "для", "до", "с", "со", "к", "ко", "по", "от", "из", "под", "над", "о", "об", "про", "или"]);
  const num1 = (x) => { const n = wordsToNumber(x)[0]; return n ? Number(n) : null; };
  function verbless(t, def) {                          // как money._verbless: «что — сумма — валюта [в категории X]», и больше ничего
    const d = /(^|[^а-яё])сегодня(?![а-яё])\s*,?/.exec(t);     // №1581: «обед сегодня 428 рублей» (как money._verbless)
    if (d) t = (t.slice(0, d.index) + d[1] + " " + t.slice(d.index + d[0].length)).replace(/\s{2,}/g, " ").replace(/^[\s,]+|[\s,]+$/g, "");
    const m = VERBLESS_CUR_RX.exec(t);
    if (!m || VERBLESS_NOT_RX.test(t) || OTHER_DAY_RX.test(t) || (t.match(new RegExp("(?:^|[^а-яёa-z])(?:" + CUR_ANY + ")(?![а-яёa-z])", "g")) || []).length > 1) return null;
    const w = t.slice(0, m.index).replace(/^[\s,—–-]+|[\s,—–-]+$/g, "").split(/\s+/).filter(Boolean);
    const whole = num1(w.join(" ")); if (!whole || whole <= 0 || whole > 5e7) return null;
    let item = null;
    for (let k = 1; k < Math.min(5, w.length); k++) {
      const tail = w.slice(-k), it = w.slice(0, -k).join(" ").replace(/^[\s,—–-]+|[\s,—–-]+$/g, "");
      if (tail.every(x => num1(x) !== null || x === "и") && num1(tail.join(" ")) === whole
        && /^[а-яёa-z][а-яёa-z -]*$/.test(it) && num1(it) === null && it.split(/\s+/).length <= 4 && !it.split(/\s+/).some(x => VERBLESS_PREP.has(x))) { item = it; break; }
    }
    if (item === null) return null;
    const cw = (m[1] || "").trim();
    let cat;
    if (cw) { const c0 = category(cw, "expense"); cat = c0 !== "Другое" && c0.toLowerCase().slice(0, 4) === cw.toLowerCase().slice(0, 4) ? c0 : cw.charAt(0).toUpperCase() + cw.slice(1); }
    else { const ws = item.split(/\s+/).filter(x => x !== "и");   // каждое слово названия само даёт категорию («кофе там 5 рублей» — нет)
      cat = ws.length <= 2 && !VERBLESS_BIG_RX.test(item) && ws.every(x => category(x, "expense") !== "Другое") && category(item, "expense") !== "Другое" ? category(item, "expense") : ""; }   // «машина 5000 долларов» — цена (ревью 1.2.0)
    if (!cat) return null;
    return { op: "add", kind: "expense", amount: Math.round(whole * 100) / 100, currency: currency(t.slice(m.index), def), category: cat,
      note: cleanNote(item).slice(0, 80), date: "today" };
  }
  function parseMore(text, last, def) {
    if (!last) return null;
    const t = norm(text), m = MORE_RX.exec(t); if (!m) return null;
    const rest = m[1];
    if (new RegExp(NW + "(?:раз|минут|час|дн|штук|слов|песн|пример)").test(rest)) return null;
    // стенд 16.12: «ещё запиши на завтра дела …, на 15:00» — время суток и дела на день — не деньги (как money.MORE_NOT_RX)
    if (/\d{1,2}:\d{2}(?!\d)|(?:^|[^а-яё])(?:в|во|к|до)\s+\d{1,2}(?:[.:]\d{2})?(?![\d,])|(?:^|[^а-яё])(?:дел[аоу]?|напомн[а-яё]*|запланир[а-яё]*|задач[а-яё]*|будильник[а-яё]*|напоминани[а-яё]*)(?![а-яё])/.test(rest)) return null;
    const amount = amountOf(rest); if (!amount || amount <= 0 || amount > 5e7) return null;
    const kind = last.kind || "expense";
    let cat = category(rest, kind);
    const anyCat = cat === "Другое" || !new RegExp(NW + "(?:на|за|в)\\s+[а-яёa-z0-9]").test(rest);
    if (!/^(?:и\s+|а\s+)?(?:ещ[её]|еще|плюс)\s/.test(t) && (anyCat || String(text || "").includes("?")
        || /(?:^|[^а-яё])(?:хватит|много|мало|сколько|нужно|надо|отлож[а-яё]*|куп[а-яё]*|в\s+месяц|в\s+неделю|в\s+год|бюджет[а-яё]*|план[а-яё]*|можно|стоит|дорого|дешево)(?![а-яё])/.test(rest)))
      return null;   // «И 3 за ночь», «а 300 на продукты хватит?» — без «ещё»: только узнанная категория, не вопрос и не план (как money.py)
    if (anyCat) cat = last.category || cat;
    const cur = new RegExp(CUR_IN).test(rest) ? currency(rest, last.currency || def) : (last.currency || def);
    return { op: "add", kind, amount: Math.round(amount * 100) / 100, currency: cur, category: cat, note: cleanNote(rest).slice(0, 80), date: "today" };
  }
  /* 1.1.65 — как core/money.py: сумма только из слов человека или с чека (№1401: модель записала 13,71 из старого разговора) */
  function amountsIn(text) {
    let t = String(text || "").toLowerCase().replace(/ё/g, "е").replace(/[«»"“”!?]/g, " ").replace(/\s+/g, " ").trim();
    t = thousands(kopecks(t));
    const out = new Set();
    for (const src of [t, spoken(t)]) {
      const rx = /(^|[^\d])(\d[\d ]*(?:[.,]\d{1,2})?)\s*(к(?![а-яё])|k(?![a-z])|тыс[а-яё]*|тыщ[а-яё]*|млн|миллион[а-яё]*)?/g;
      for (let m; (m = rx.exec(src));) {
        const mul = /^(?:млн|миллион)/.test(m[3] || "") ? 1e6 : m[3] ? 1000 : 1;
        for (const raw of new Set([m[2].trim()].concat(m[2].split(" ").filter(Boolean)))) {
          const n = parseFloat(raw.replace(/ /g, "").replace(",", ".")); if (!isNaN(n)) out.add(Math.round(n * mul * 100) / 100);
        }
      }
    }
    const wrx = new RegExp(NW + "(" + Object.keys(UNITS).concat(Object.keys(SCALES), ["полторы", "полтора"]).join("|") + ")" + NE, "g");
    for (let m; (m = wrx.exec(t));) { const [n] = wordsToNumber(t.slice(m.index + m[0].length - m[1].length)); if (n) out.add(Math.round(n * 100) / 100); }
    return out;
  }
  function derived(set) {                          // «3 кофе по 5» → 15, «890 и 1250» → 2140 — честно посчитанное из названного
    const xs = [...set].sort((p, q) => p - q).slice(0, 12), out = new Set(xs), r2 = (x) => Math.round(x * 100) / 100;
    for (let i = 0; i < xs.length; i++) for (let j = i + 1; j < xs.length; j++) out.add(r2(xs[i] * xs[j]));
    if (xs.length > 1) out.add(r2(xs.reduce((p, q) => p + q, 0)));
    return out;
  }
  function grounded(amount, ...texts) {
    const a = Math.round(+amount * 100) / 100; if (!isFinite(a)) return false;
    return texts.some(t => t && [...derived(amountsIn(t))].some(x => Math.abs(a - x) < 0.006));
  }
  const RECEIPT_ASK = "На фото — кассовый чек? Ответь только JSON, без пояснений: {\"receipt\": true, \"total\": число — ИТОГО к оплате, "
    + "\"currency\": \"BYN\", \"RUB\", \"USD\", \"EUR\" или \"\", \"shop\": название магазина или \"\", "
    + "\"date\": \"ГГГГ-ММ-ДД\" или \"\", \"items\": [до 5 главных покупок словами]}. Если это не чек или итог не виден — "
    + "{\"receipt\": false}.";
  const SHOP_RX = /магазин|маркет|супер|гипер|универсам|евроопт|санта|гиппо|корона|пятёрочк|пятерочк|магнит|лента|ашан|дикси|перекр[её]ст/;
  // №1563 (22.12): ответ оборвался — «{"receipt": true, "total": 34.59, "», JSON не разбирается, а итог в нём уже есть. Берём
  // только дописанные поля (после числа — запятая или скобка: «34.5» без них может быть половиной «34.59»)
  function receiptCut(s) {
    const f = (k) => (new RegExp('"' + k + '"\\s*:\\s*"((?:[^"\\\\]|\\\\.)*)"').exec(s) || [])[1];
    const n = /"total"\s*:\s*"?(\d[\d \u00a0]*(?:[.,]\d+)?)"?\s*(?:\}|,(?!\d))/.exec(s); if (!n) return null;
    const it = (/"items"\s*:\s*\[([^\]]*)/.exec(s) || [])[1] || "";
    return { receipt: !/"receipt"\s*:\s*false/.test(s), total: n[1], currency: f("currency"), shop: f("shop"), date: f("date"),
      items: (it.match(/"(?:[^"\\]|\\.)*"/g) || []).map(x => x.slice(1, -1)) };
  }
  function receiptOf(text, def, today) {
    const src = String(text || ""), m = /\{[\s\S]*\}/.exec(src);
    let d = null; if (m) { try { d = JSON.parse(m[0]); } catch (e) { d = null; } }
    if (!d || typeof d !== "object") d = receiptCut(src);
    if (!d || typeof d !== "object" || d.receipt === false) return null;
    const total = Math.round(parseFloat(String(d.total).replace(/[ \u00a0]/g, "").replace(",", ".")) * 100) / 100;
    if (!(total > 0 && total < 1e6)) return null;
    const shop = String(d.shop || "").replace(/\s+/g, " ").trim().slice(0, 40);
    const items = Array.isArray(d.items) ? d.items.map(String).filter(x => x.trim()).slice(0, 5) : [];
    let cur = String(d.currency || "").toUpperCase(); if (!(cur in CURRENCIES)) cur = def || "BYN";
    const td = today || new Date(), iso = (x) => `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}-${String(x.getDate()).padStart(2, "0")}`;
    let day = iso(td); const ds = String(d.date || "").slice(0, 10);
    if (/^\d{4}-\d\d-\d\d$/.test(ds) && ds <= iso(td) && ds >= iso(new Date(td.getTime() - 60 * 864e5))) day = ds;   // дата с чека — если правдоподобна
    let cat = category(items.join(" ") + " " + shop, "expense");
    if (cat === "Другое" && SHOP_RX.test(shop.toLowerCase())) cat = "Продукты";
    return { op: "add", kind: "expense", amount: total, currency: cur, category: cat, note: (shop || items[0] || "чек").slice(0, 80), date: day, shop };
  }
  // Стенд 10.12 (money_no_dup1401, как core/money.py): та же трата только что записана — второй раз не пишем. Предметные
  // слова (основа — 4 буквы) отличают «хлеб 1,90» от «молоко 1,90»; «ещё одна / снова / второй» — человек сам говорит, что новая
  const NOT_ITEM = ["запи", "расх", "трат", "рубл", "руб", "копе", "коп", "поку", "купи", "купл", "потр", "запл", "опла", "долл", "евро",
    "сего", "вчер", "завт", "пожа", "тоже", "надо", "нужн", "сдел", "внес", "внёс", "доба", "прос", "сказ", "гово", "поче",
    "разв", "сейч", "тепе", "толь", "было", "были", "была", "уже", "твой", "твоя", "меня", "мене", "тебе", "тебя", "забы",
    "почт", "прав", "точн", "ладн", "хоро", "долж", "этот", "этой", "того", "весь", "свою", "свой", "поже", "мой", "моих",
    "дохо", "дене", "день", "деньг", "сумм", "итог", "сколь", "надо", "ведь", "тоже", "проч", "други", "лира", "лера", "патр", "dewi"];   // и обращение к персонажу
  function contentStems(text) {
    const t = String(text || "").toLowerCase().replace(/ё/g, "е"), out = new Set();
    for (const w of t.match(/[а-яa-z]{4,}/g) || []) { const s = w.slice(0, 4); if (!NOT_ITEM.some(p => s.startsWith(p))) out.add(s); }
    return out;
  }
  function again(said) {                             // как money.again: «ещё одна / второй» — да; «снова / опять» — без упрёка
    const t = String(said || "").toLowerCase().replace(/ё/g, "е");
    if (/(?:^|[^а-яё])(?:еще\s+(?:одн|один|\d)|повторно|дважды|втор(?:ой|ую|ая|ое)(?![а-яё]))|два\s+раза/.test(t)) return true;
    if (/^[^а-яёa-z0-9]*(?:и\s+|а\s+)?(?:еще|плюс)\s(?!не\s|ничего|раз)/.test(t)) return true;   // «и ещё кофе за 5» (parseMore) — новая трата
    const reproach = /(?:^|[^а-яё])(?:не|ничего|забыл[а-яё]*|так\s+и)(?![а-яё])|(?:запиш|внес|добав)[а-яё]*\s+(?:снова|опять)/.test(t);
    return !reproach && /(?:^|[^а-яё])(?:снова|опять)(?![а-яё])/.test(t);
  }
  function itemStems(y) {                            // предмет записи: заметка и сказанное, категория — только без них
    const w = contentStems(`${y.note || ""} ${y.said || ""}`);
    return w.size ? w : contentStems(y.category || "");
  }
  // items — записи {kind, amount, currency, date, created (сек), note, said, category}; x — новая; words — что сказано сейчас
  function twin(items, x, words, nowSec, within, since) {   // since (сек) — начало хода: записанное в этом же ходе — другая трата
    const now = nowSec || Date.now() / 1000, w = contentStems(words), lim = within || 900;
    const hits = (items || []).filter(y => y && y.kind === x.kind && Math.abs(+y.amount - +x.amount) < 0.011
      && String(y.currency || "").toUpperCase() === String(x.currency || "").toUpperCase() && y.date === x.date && now - (+y.created || 0) <= lim
      // записано в этом ходе — по точному made_at, сек. (стенд 12.12: упрёк в ту же секунду, что запись); у старых — по created
      && !(since && (y.made_at ? +y.made_at >= since : (+y.created || 0) >= Math.floor(since)))
      && (!w.size || [...itemStems(y)].some(s => w.has(s))));
    return hits.length ? hits.reduce((a, b) => ((+b.created || 0) > (+a.created || 0) ? b : a)) : null;
  }
  // №1420 (как money.receipt_intent): фото + слова о трате — чек читает программа; вопрос о чеке без «запиши» — модели
  const RECEIPT_WORDS = /(?:^|[^а-яё])(?:чек(?:и|а|ов|ом|у|ам)?|расход[а-яё]*|трат(?:а|ы|у|ой|ил[а-яё]*)|потратил[а-яё]*|заплатил[а-яё]*|оплатил[а-яё]*|покупк(?:а|у|ой|и)|магазин[а-яё]*|кассов[а-яё]*|руб(?:ль|ля|лей)?|коп(?:еек|ейк[аи])?|byn)(?![а-яё])|₽/i;
  const NOT_RECEIPT = /(?:^|[^а-яё])(?:напомн|напомина|заметк|папк|календар|списо?к|контакт|копи[юяи](?![а-яё])|чеклист|расписани|получил|зарплат|доход|перевод|смотри(?![а-яё])|зацени|думаешь|нравит|подойд|ид[её]т(?![а-яё]))/i;   // «смотри, что я купила» — вещь, не чек
  const RECORD_WORDS = /(?:^|[^а-яё])(?:запиш|внес|внёс|занес|добав|учти|сохран)/i;
  const QUESTION_RX = /\?\s*$|^\s*(?:а\s+)?(?:что|сколько|какой|какая|какие|где|почему|как)(?![а-яё])/i;
  // как money.receipt_agrees: названная сумма и итог чека — одно (округление до 3 % или до 1)
  /* как Money.respelled: та же трата, только что записанная в ДРУГОЙ валюте («…20 рублей», через минуту «…20 долларов») —
     поправка валюты, а не вторая запись (пакет 1481). items — записи, x — новая {kind, amount, currency, date}, words — что сказано. */
  function sameSpend(items, x, words, nowSec, within) {
    nowSec = nowSec || Date.now() / 1000; within = within || 300;
    const last = (items || []).reduce((a, y) => (!a || (+y.created || 0) >= (+a.created || 0) ? y : a), null);
    if (!last || nowSec - (+last.created || 0) > within || last.kind !== x.kind || Math.abs(+last.amount - +x.amount) > 0.011
        || (x.date && last.date !== x.date) || String(last.currency || "").toUpperCase() === String(x.currency || "").toUpperCase()) return null;
    const w = (String(words || "").toLowerCase().replace(/ё/g, "е").match(/[а-яa-z]{2,}/g) || []).join(" ");
    if (!w) return last;                              // предмет не назван («…а 20 долларов»)
    const hay = `${last.note || ""} ${last.said || ""}`.toLowerCase().replace(/ё/g, "е");
    return [...contentStems(w)].some(x => itemStems(last).has(x)) || hay.includes(w) ? last : null;
  }
  function receiptAgrees(total, said) { total = +total; said = +said; if (!isFinite(total) || !isFinite(said)) return false; return Math.abs(total - said) <= Math.max(1, 0.03 * Math.max(total, said)); }
  // №1565 (22.12), как money.receipt_follow: после фото чека «и что наверное может добавить это в расход как думаешь» — просьба записать,
  // какими бы словами её ни обложили; назвал свою сумму — по его словам
  const TO_SPEND = /(?:^|[^а-яё])(?:в|во)\s+(?:мои\s+|наши\s+|мой\s+|общие\s+|семейные\s+)?(?:расходы?|траты|трату|бюджет|деньги|финансы)(?![а-яё])/i;
  const REC_DO = /(?:^|[^а-яё])(?:(?:за)?кинь(?:те)?|добав(?:ь|ьте|им|ить|ишь|ляй)|(?:вн|зан)ес(?:и|ите|ти|ем|ём|ешь|ёшь)|запиш(?:и|ите|ем|ешь)|запис(?:ать|ывай)|учт(?:и|ите|ем|ём|ешь|ёшь)|учесть)(?![а-яё])/i;
  const REC_OBJ = /(?:^|[^а-яё])(?:чек|сумму|итог)(?![а-яё])/i;
  // отрицание, упрёк, вопрос «почему не…», другое место, своя сумма — не просьба записать этот чек (ревью 1.2.13)
  const REC_NO = /\d|(?:^|[^а-яё])(?:не|нет|ни|почему|зачем|где|когда|сколько|куда|перейди|открой|покажи)(?![а-яё])|(?:^|[^а-яё])(?:записал|добавил|вн[её]с(?:л|$|\s)|зан[её]с(?:л|$|\s)|уч[её]л|попал|влез|календар|спис[ок]|файл|заметк|напомн|папк|доход)/i;
  const REC_SMALL = new Set(("и а ну да это его её ее этот чек тоже туда наверное может можно надо нужно бы мне мои наши мой в во расход расходы траты трату бюджет деньги "
    + "финансы что как думаешь скажешь давай пожалуйста лира").split(" "));
  // «да» на «Записать в расходы?» — короткое и целиком о чеке (как money.receipt_yes): «запиши в заметки купить хлеб» — другая просьба
  const REC_YES = /^\s*(?:да|давай|ага|угу|конечно|можно|хорошо|ладно|ок|окей|запиши|записывай|добавь|добавляй|внеси|занеси|учти|сохрани)(?![а-яё])/i;
  const REC_YES_W = new Set([...REC_SMALL].concat(("давайте ага угу конечно хорошо ладно ок окей запиши запишем записывай добавь добавим добавляй внеси внесем внесём сохрани спасибо все всё "
    + "верно правильно туда себе сумму итог он за покупку занеси занесём занесем учти учёт учет").split(" ")));
  const receiptYes = (text) => { const t = String(text || ""); return REC_YES.test(t) && !REC_NO.test(t) && (t.toLowerCase().match(/[а-яёa-z]+/g) || []).every(w => REC_YES_W.has(w)); };
  function receiptFollow(text, def) {
    const t = String(text || ""), spend = TO_SPEND.test(t); if (REC_NO.test(t) || !(spend || REC_OBJ.test(t))) return false;
    const w = t.toLowerCase().match(/[а-яёa-z]+/g) || []; if (!(REC_DO.test(t) || (spend && w.length <= 7 && w.every(x => REC_SMALL.has(x))))) return false;
    const op = (parse(t, def) || {}).op; return !op || op === "ask";
  }
  function receiptIntent(text, def) {
    const t = String(text || "").trim(); if (!t) return false;
    if (receiptFollow(t, def)) return true;
    const c = parse(t, def) || {}; if (NOT_RECEIPT.test(t) || c.kind === "income") return false;   // ревью 1.1.71
    if ((c.op === "ask" || c.op === "add") && !c.bought) return true;   // «купила продукты» + фото — не обязательно чек
    if (QUESTION_RX.test(t) && !RECORD_WORDS.test(t)) return false;
    return RECEIPT_WORDS.test(t);
  }
  // фото прислали раньше (age секунд назад) — как money.receipt_past: говорят о нём самом или просят записать сразу после него
  const PAST_PIC = /(?:^|[^а-яё])(?:чек|квитанц|бумажк|фото|снимк|снимок|картинк|скрин|эт(?:у|от|и|ой)\s+(?:трат|покупк|расход))/i;
  const PAST_NO = /(?:^|[^а-яё])(?:(?:не|нет|ни)(?![а-яё])|замет|номер|адрес|телефон|спис[ок]|назван|состав|рецепт|напомн|календар)/i;
  function receiptPast(text, age, def) {
    if (receiptFollow(text, def)) return true;
    const t = String(text || ""), op = (parse(text, def) || {}).op || "";
    if (PAST_PIC.test(t)) return ["", "ask", "add"].includes(op) && !PAST_NO.test(t) && !!(op || REC_DO.test(t) || TO_SPEND.test(t));   // «удали чек», «это не чек» — не запись (ревью 1.2.19)
    return op === "ask" && age < 180;
  }
  const api = { currency, currencyCmd, currencyNear, named: (t, c) => !!CURRENCIES[c] && new RegExp(CURRENCIES[c]).test(String(t || "").toLowerCase()), rubles: (c) => { RUB_HOME = c || "RUB"; }, usual, CODES: Object.keys(CURRENCIES), kopecks, receiptIntent, receiptPast, receiptYes, receiptFollow, receiptAgrees, parse, parseMore, fixOf, sameSpend, curNamed: (t) => new RegExp(CUR_IN).test(String(t || "").toLowerCase()), amountOf, category, cleanNote, amountsIn, grounded, RECEIPT_ASK, receiptOf, contentStems, again, twin };
  if (typeof window !== "undefined") window.DewiarMoney = api;
  if (typeof module !== "undefined") module.exports = api;
})();
