/* «Напомни мне завтра в 9 позвонить маме» -> когда, что, как часто — тот же разбор, что core/when.py parse() на компьютере
   (1.1.54, «Дела» — один слой; владелец 07.12: «делаем так, как нужно, а не лишь бы залатать»). Было: у телефона свой
   разбор (parseWhen в app.js), и на общем наборе фраз он ошибался в 9 из 57 там, где компьютер — в 1: «пожалуйста напомни»,
   «через 15 минут напомни…», «каждые 2 часа», «каждый месяц 5 числа», «вечером» в 20:00 вместо 19:00, «сегодня в 8» (уже
   прошло) — молча на завтра. Теперь логика одна; набор data/dela_phrases.json обязан разбираться одинаково здесь и в
   core/when.py — сверяет tests/dela_layer1208_test.py. Меняете разбор — меняйте в обоих местах и добавляйте фразу в набор.
   Без «взгляда назад» в выражениях (старый Safari в веб-версии): начало слова — явным символом перед словом.
   DewiarWhen.parse(text, now) -> {text, at: Date, repeat: {kind, days?, time?, minutes?, day?, to_day?, from?, to?} | null,
   kind: "reminder"|"alarm"|"timer", guessed?: ["05:30", "17:30"]} | null; DewiarWhen.nextTime(repeat, after) -> Date. */
(function () {
  const L = "а-яёa-z0-9_";
  const B = "(?:^|[^" + L + "])";                          // начало слова (символ перед ним поглощается)
  const E = "(?![" + L + "])";                             // конец слова
  const UNITS = { "ноль": 0, "один": 1, "одну": 1, "одна": 1, "одно": 1, "два": 2, "две": 2, "три": 3, "четыре": 4, "пять": 5,
    "шесть": 6, "семь": 7, "восемь": 8, "девять": 9, "десять": 10, "одиннадцать": 11, "двенадцать": 12, "тринадцать": 13,
    "четырнадцать": 14, "пятнадцать": 15, "шестнадцать": 16, "семнадцать": 17, "восемнадцать": 18, "девятнадцать": 19 };
  const TENS = { "двадцать": 20, "тридцать": 30, "сорок": 40, "пятьдесят": 50, "шестьдесят": 60, "семьдесят": 70, "восемьдесят": 80, "девяносто": 90 };
  const BEZ = { "минуты": 1, "одной": 1, "двух": 2, "трех": 3, "четырех": 4, "пяти": 5, "шести": 6, "семи": 7, "восьми": 8, "девяти": 9,
    "десяти": 10, "пятнадцати": 15, "четверти": 15, "двадцати": 20, "двадцати пяти": 25, "тридцати": 30 };
  const ORD = { "первого": 1, "второго": 2, "третьего": 3, "четвертого": 4, "пятого": 5, "шестого": 6, "седьмого": 7, "восьмого": 8,
    "девятого": 9, "десятого": 10, "одиннадцатого": 11, "двенадцатого": 12 };
  const MONTHS = [["январ", 1], ["феврал", 2], ["март", 3], ["апрел", 4], ["ма", 5], ["июн", 6], ["июл", 7], ["август", 8], ["сентябр", 9],
    ["октябр", 10], ["ноябр", 11], ["декабр", 12]];
  const WEEKDAYS = [["понедельник", 0], ["вторник", 1], ["сред", 2], ["четверг", 3], ["пятниц", 4], ["суббот", 5], ["воскресень", 6]];
  const DAY_RX = "(?:понедельник[" + L + "]*|вторник[" + L + "]*|сред[аеуы][" + L + "]*|четверг[" + L + "]*|пятниц[" + L + "]*|суббот[" + L + "]*|воскресень[" + L + "]*|пн|вт|ср|чт|пт|сб|вс)";
  const DAY_SHORT = { "пн": 0, "вт": 1, "ср": 2, "чт": 3, "пт": 4, "сб": 5, "вс": 6 };
  const DAYPART = { "утром": 9, "утра": 9, "с утра": 9, "днем": 13, "дня": 13, "вечером": 19, "вечера": 19, "ночью": 23, "ночи": 23 };
  const UNIT_RX = "(секунд[уы]?|сек|минут[уы]?|мин|час(?:а|ов)?|дн(?:я|ей)|день|сут(?:ки|ок)|недел[юиь]|недель)";
  const UNIT_IN = UNIT_RX.slice(1, -1);
  const MORNING = new RegExp(B + "(?:утр[" + L + "]*|по\\s+утрам" + E + "|рано" + E + "|спозаранку" + E + "|проснусь" + E + "|встаю" + E + ")");
  const TRIGGER = new RegExp("^(?:(?:а|и|ну|пожалуйста|слушай|так|отлично|хорошо|ладно|окей|ок|э+(?:-э+)*|эм+)\\s+)*(напомни(?:те)?|напоминай(?:те)?|(?:поставь|сделай|создай|заведи|установи|запусти|включи)(?:те)?\\s+(?:мне\\s+)?"
    + "(?:напоминание|будильник|таймер)|разбуди(?:те)?|будильник|таймер|засеки(?:те)?|не\\s+дай\\s+(?:мне\\s+)?забыть)" + E + "(.*)$");
  const LEAD = new RegExp(B + "за\\s+(?:(\\d{1,2})\\s+)?(дн(?:я|ей)|день|недел(?:ю|и|ь))(\\s+до)?" + E);   // №1422: «за 2 дня»; не «дневник», «недельный»
  const DAYS_ENUM = /(?:^|\s)(?:и|или|а|либо|потом|затем|также)(?:\s+(?:в|во|на))?\s*$/;   // союз прямо перед вторым днём — перечисление
  const WD_DOM = /((?:понедельник|вторник|сред[уа]|четверг|пятниц[уа]|суббот[уа]|воскресень[ея])\s*,?\s*)(\d{1,2})-?(?:го|е)(?![а-яё\d])/g;   // «в пятницу 18-го»
  const LEFT_DAY = new RegExp(B + "(?:понедельник|вторник|сред[уаы]?" + E + "|четверг|пятниц|суббот|воскресень|следующ[" + L + "]*\\s+(?:недел|месяц|год)|"
    + "на\\s+(?:этой|той|следующей)\\s+неделе|через\\s+(?:неделю|месяц|год)" + E + "|(?:после)?завтра" + E + "|сегодня" + E + "|"
    + "\\d{1,2}\\s*(?:январ|феврал|март|апрел|ма[яй]|июн|июл|август|сентябр|октябр|ноябр|декабр))");
  const QUOTED = /«([^»]+)»|"([^"]+)"|„([^“]+)“|“([^”]+)”/g;

  /* совпадение -> [начало слова, конец] (символ-граница перед словом не считается) */
  const span = (m) => { const lead = /^[^а-яёa-z0-9_]/.test(m[0]) ? 1 : 0; return [m.index + lead, m.index + m[0].length]; };
  const re = (s) => new RegExp(s);
  const dayOf = (w) => { w = String(w || "").trim().toLowerCase(); if (w in DAY_SHORT) return DAY_SHORT[w]; const f = WEEKDAYS.find(([p]) => w.startsWith(p)); return f ? f[1] : null; };
  const pad = (n) => String(n).padStart(2, "0");
  const dateOnly = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
  const addDays = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
  const addMin = (d, n) => new Date(d.getTime() + n * 60000);
  const pyWd = (d) => (d.getDay() + 6) % 7;                                  // понедельник = 0, как в Python
  const atHM = (d, h, mi) => new Date(d.getFullYear(), d.getMonth(), d.getDate(), h, mi, 0, 0);
  const daysInMonth = (y, mo) => new Date(y, mo, 0).getDate();               // mo: 1–12

  function numWords(text) {
    const w = text.split(" "), out = [];
    for (let i = 0; i < w.length; i++) {
      if (w[i] in TENS) { let n = TENS[w[i]]; if (i + 1 < w.length && w[i + 1] in UNITS && UNITS[w[i + 1]] < 10) { n += UNITS[w[i + 1]]; i++; } out.push(String(n)); }
      else if (w[i] === "сто") out.push("100");
      else if (w[i] in UNITS) out.push(String(UNITS[w[i]]));
      else out.push(w[i]);
    }
    return out.join(" ");
  }
  // 1.1.97, набор «Дел»: «двадцать пятого декабря» — число словами; «в час тридцать дня» — 1:30 (как when._ord_days, HOUR1_RX);
  // ORD_DAY — ниже, общий с «15-го числа»
  const ORD_RX = new RegExp("(^|[^а-яё])(?:(двадцать|тридцать)\\s+)?(первого|второго|третьего|четвертого|пятого|шестого|седьмого|восьмого|девятого|десятого|одиннадцатого|двенадцатого|тринадцатого|четырнадцатого|пятнадцатого|шестнадцатого|семнадцатого|восемнадцатого|девятнадцатого|двадцатого|тридцатого)\\s+(января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)(?![а-яё])", "g");
  const HOUR1_RX = /(^|[^а-яё])((?:в|к)\s+)час\s+([0-5]?\d)(?![\d:])(?!\s*мин)/g;   // «на час тридцать» — длительность таймера
  const HOUR1_PART = /(^|[^а-яё])((?:в|к)\s+)час(?=\s+(?:дня|ночи)(?![а-яё]))/g;        // «в час дня» — 13:00
  function ordDays(t) {
    return t.replace(ORD_RX, (x, pre, tens, w, mon) => {
      const n = ORD_DAY[w] + ({ "двадцать": 20, "тридцать": 30 }[tens || ""] || 0);
      return n <= 31 && (!tens || ORD_DAY[w] < 10) ? pre + n + " " + mon : x;
    });
  }
  // №1631: «через 2 1/2 часа», «1,5 часа», «два с половиной часа» — в минуты, до всякого разбора (как halves в core/when.py)
  const HOUR_U = "час(?:а|ов|ик|ика)?(?![а-я])", HALF_N = { "один": 1, "два": 2, "три": 3, "четыре": 4, "пять": 5, "шесть": 6, "семь": 7, "восемь": 8, "девять": 9, "десять": 10, "одиннадцать": 11, "двенадцать": 12 };
  const FRAC = { "1/2": 30, "½": 30, "5": 30, "1/4": 15, "¼": 15, "25": 15, "3/4": 45, "¾": 45, "75": 45 };
  function halves(t, pre) {
    // «через 2,5 ч», «в 18 ч»: полным словом; «5 ч. л.», «ч/б» — не час
    t = t.replace(/(^|[^а-я\d])((?:через|таймер(?:\s+на)?|на|в|к)\s+((?:\d{1,2}[.,])?(?:\d{1,2}\s+)?(?:\d{1,2}|[1-3]\/[24]|\d?[½¼¾])))\s*ч(?:\.(?!\s*л)|(?![а-яa-z.]))(?!\s*[\/л](?![а-я]))/g, (x, b, a, q) => {
      const n = /^\d+$/.test(q) ? +q : 2; return b + a + " час" + (n % 10 === 1 && n !== 11 ? "" : n % 10 >= 2 && n % 10 <= 4 && !(n >= 12 && n <= 14) ? "а" : "ов"); });
    const p = "(^|[^а-я\\d])(" + (pre || "(?:через|таймер(?:\\s+на)?)\\s+") + ")", w = Object.keys(HALF_N).join("|"), n = (x) => (/^\d+$/.test(x) ? +x : HALF_N[x]);
    t = t.replace(new RegExp(p + "(\\d{1,2})(?:\\s+(1/2|1/4|3/4)|\\s*([½¼¾])|[.,](5|25|75))\\s*" + HOUR_U, "g"), (x, b, q, a, f1, f2, f3) => `${b}${q}${+a * 60 + FRAC[f1 || f2 || f3]} минут`);
    t = t.replace(new RegExp(p + "(1/2|1/4|3/4|[½¼¾]|0[.,]5)\\s*" + HOUR_U, "g"), (x, b, q, f) => `${b}${q}${f[0] === "0" ? 30 : FRAC[f]} минут`);
    t = t.replace(new RegExp(p + "(\\d{1,2}|" + w + ")\\s+(?:с\\s+половиной\\s+" + HOUR_U + "|" + HOUR_U + "\\s+с\\s+половиной(?![а-я]))", "g"), (x, b, q, a) => `${b}${q}${n(a) * 60 + 30} минут`);
    return t.replace(new RegExp(p + "(?:(?:один\\s+|1\\s+)?час\\s+с\\s+половиной|полутора\\s+часов|полтора\\s+часика)(?![а-я])", "g"), (x, b, q) => `${b}${q}90 минут`);
  }
  function norm(text) {
    let t = halves(String(text || "").toLowerCase().replace(/ё/g, "е"));
    // 15-30 → 15:30; только настоящее время и не кусок длинного числа — «dwrapp/31-32», «123-45-67» как есть (19.12, как when.py)
    t = t.replace(/(^|[^\d\/.\-№#])([01]?\d|2[0-3])[:\-]([0-5]\d)(?![\-\/.:]?\d)/g, "$1$2:$3");
    t = t.replace(/((?:^|[^а-яёa-z0-9_])(?:в|на|к)\s+\d{1,2})\.(\d\d)(?![\d./])/g, "$1:$2");
    t = t.replace(/[«»"“”!?;]/g, " ");
    t = t.replace(/([a-z])\.(?=[a-z])/g, "$1\u0001");   // точка в «dewiar.com» остаётся (19.12, как when.py)
    t = t.replace(/(^|[^\d])[,.](?!\d)/g, "$1 ").replace(/(^|[^\d])[,.](?!\d)/g, "$1 ").replace(/\u0001/g, ".");
    t = t.replace(/\s+/g, " ").trim().replace(/(^|[^а-яё])ноль-ноль(?![а-яё])/g, "$1ноль ноль");
    // стенд 16.12: «в десять ноль ноль» — 10:00, «в семь ноль пять» — 7:05 (как when._norm)
    return numWords(ordDays(t)).replace(/((?:^|[^а-яёa-z0-9_])(?:в|на|к|до|с)\s+\d{1,2}) 0 (\d)(?!\d)/g, "$1:0$2")
      .replace(HOUR1_RX, (x, pre, prep, mm) => pre + prep + "1:" + String(+mm).padStart(2, "0")).replace(HOUR1_PART, "$1$21");
  }
  // 1.1.97, набор «Дел»: обращение и вежливость перед просьбой — та же просьба (как when._lead)
  const LEAD_NAME = new RegExp("^(?:(?:эй|слушай|привет)\\s+)?(?:лира|патрик|ева|джарвис)\\s+");
  const LEAD_POLITE = new RegExp("^(?:(?:пожалуйста|будь\\s+добр[аы]?|будьте\\s+добры|если\\s+(?:не\\s+трудно|не\\s+сложно|можно))\\s+)+");
  const LEAD_MODAL = new RegExp("^(?:(?:ты|вы)\\s+)?(?:можешь|можете|сможешь|сможете|(?:не\\s+)?(?:мог|могла|могли)\\s+бы(?:\\s+(?:ты|вы))?|"
    + "не\\s+забудь(?:те)?)\\s+(?:мне\\s+)?(напомнить|поставить|сделать|завести|создать)(?=\\s|$)");
  const LEAD_KA = new RegExp("(^|[^а-яё])(напомни(?:те)?|поставь|сделай)-ка(?![а-яё])", "g");
  const LEAD_VERB = { "напомнить": "напомни", "поставить": "поставь", "сделать": "сделай", "завести": "заведи", "создать": "создай" };
  function lead(t) {
    t = t.replace(LEAD_KA, "$1$2").replace(/^([а-яё]+)\s+пожалуйста\s+/, "$1 ");   // «поставь, пожалуйста, таймер…»
    for (let i = 0; i < 2; i++) t = t.replace(LEAD_NAME, "").replace(LEAD_POLITE, "");
    return t.replace(LEAD_MODAL, (x, v) => LEAD_VERB[v]);
  }
  function unitMin(u) {
    u = u.toLowerCase();
    if (u.startsWith("сек")) return 1 / 60;
    if (u.startsWith("мин")) return 1;
    if (u.startsWith("час")) return 60;
    if (u.startsWith("д") || u.startsWith("сут")) return 1440;
    if (u.startsWith("недел")) return 10080;
    return null;
  }
  function exceptDays(t) {
    const m = t.match(re("(?:,\\s*)?" + B + "(?:кроме|за\\s+исключением|но\\s+не\\s+(?:в|по))\\s+(" + DAY_RX + "(?:\\s*(?:,|и)\\s*" + DAY_RX + ")*)" + E));
    if (!m) return null;
    const days = new Set((m[1].match(new RegExp(DAY_RX, "g")) || []).map(dayOf).filter(d => d != null));
    return days.size ? [days, span(m)] : null;
  }
  function relative(t) {
    for (const [rx, val] of [["через\\s+полчаса", 30], ["через\\s+полтора\\s+часа", 90], ["через\\s+полторы\\s+минуты", 1.5]]) {
      const m = t.match(re(B + rx + E)); if (m) return [val, span(m)];
    }
    { const m = t.match(re(B + "через\\s+(\\d{1,2}):([0-5]\\d)" + E + "(?![:\\d])(?!\\s*(?:утра|вечера|ночи|дня))(?:\\s*час(?:а|ов)?" + E + ")?"));   // «через 1:30» — полтора часа (ревью 1.2.5)
      if (m) return [+m[1] * 60 + +m[2], span(m)]; }
    let m = t.match(re(B + "через\\s+(?:(пару|\\d+(?:[.,]\\d+)?)\\s*)?" + UNIT_RX + E + "(?:\\s+(?:и\\s+)?(\\d+)(?:\\s*" + UNIT_RX + E + ")?)?"));
    if (m) {
      const n = m[1] === "пару" ? 2 : parseFloat((m[1] || "1").replace(",", ".")), base = unitMin(m[2]);
      let total = n * base;
      if (m[3]) {
        const u2 = m[4] ? unitMin(m[4]) : (base === 60 ? 1 : null);
        if (u2 == null) { const s = span(m); return [total, [s[0], m.index + m[0].indexOf(m[3], m[0].indexOf(m[2]) + m[2].length) - 1]]; }
        total += parseFloat(m[3]) * u2;
      }
      return [total, span(m)];
    }
    // «через 10 лет / 3 месяца» — не минуты (ревью 1.1.89, как when._relative)
    m = t.match(re(B + "через\\s+(\\d+)" + E + "(?!\\s*:)(?!\\s*(?:лет|год[а-яё]*|месяц[а-яё]*|мес(?![а-яё])|квартал[а-яё]*|век[а-яё]*|столети[а-яё]*))"));
    return m ? [parseFloat(m[1]), span(m)] : null;
  }
  function bez(mins, hour, part) {
    const n = /^\d+$/.test(mins) ? +mins : BEZ[mins], h0 = hour === "час" ? 1 : +hour;
    if (!n || !(n > 0 && n < 60) || !(h0 >= 1 && h0 <= 24)) return null;
    let h = (h0 - 1) || 12;
    if ((part === "утра" || part === "ночи") && h === 12) h = 0;
    return [h, 60 - n, part];
  }
  const DAYPART_RX = re(B + "(с\\s+утра|утром|днем(?!\\s+(?:рожд|ангел|свадьб|побед|матер|отц|учител|знани|семьи))|вечером|ночью)" + E);
  // стенд 17.12 (как when._daypart): часть суток словом рядом с часом — «вечером в 9», «днём в 2» (14:00), «ночью в 12» (0:00)
  function daypart(clk, pm) {
    const sp = span(pm), w = pm[1];
    if (clk[2] || !((clk[3][0] - sp[1] >= 0 && clk[3][0] - sp[1] <= 2) || (sp[0] - clk[3][1] >= 0 && sp[0] - clk[3][1] <= 2))) return null;
    let h = clk[0];
    if ((w === "вечером" && h < 12) || (w === "днем" && h <= 7) || (w === "ночью" && h >= 6 && h < 12)) h += 12;
    else if (w === "ночью" && h === 12) h = 0;
    return [h, clk[1], true, clk[3]];
  }
  function clock(t) {
    const P = "(?:\\s+(утра|дня|вечера|ночи))?";
    const pats = [
      [B + "в\\s+полдень" + E, () => [12, 0, true]],
      [B + "в\\s+полночь" + E, () => [0, 0, true]],
      [B + "в\\s+половин[еу]\\s+([" + L + "]+)" + P, (m) => m[1] in ORD ? [ORD[m[1]] - 1, 30, m[2]] : null],
      [B + "(?:в\\s+)?пол-?\\s?([" + L + "]+ого)" + P + E, (m) => m[1] in ORD ? [ORD[m[1]] - 1, 30, m[2]] : null],
      [B + "(?:в\\s+)?четверть\\s+([" + L + "]+)" + P, (m) => m[1] in ORD ? [ORD[m[1]] - 1, 15, m[2]] : null],
      [B + "(?:в\\s+)?(\\d{1,2})\\s+минут[" + L + "]*\\s+([" + L + "]+ого)" + P, (m) => m[2] in ORD && +m[1] > 0 && +m[1] < 30 ? [ORD[m[2]] - 1, +m[1], m[3]] : null],
      [B + "(?:в\\s+|к\\s+)?без\\s+(двадцати пяти|\\d{1,2}|[" + L + "]+)(?:\\s+минут[" + L + "]*)?\\s+(\\d{1,2}|час)" + P + E, (m) => bez(m[1], m[2], m[3])],
      [B + "(?:в|на|к)\\s+(\\d{1,2}):(\\d{2})" + P, (m) => [+m[1], +m[2], m[3]]],
      // №1414: время без «в» — «14:40 напомни…», «напомни 14:40 позвонить», «завтра 9:30 врач»
      ["(?:^|[^" + L + ":.])(\\d{1,2}):(\\d{2})(?![\\d:])" + P, (m) => [+m[1], +m[2], m[3]]],
      [B + "(?:в|на|к)\\s+(\\d{1,2})\\s+час(?:а|ов)?(?:\\s+(\\d{1,2})\\s+минут[" + L + "]*)?" + P, (m) => [+m[1], +(m[2] || 0), m[3]]],
      [B + "(?:в|на|к)\\s+(\\d{1,2})\\s+(\\d{2})" + E + P, (m) => [+m[1], +m[2], m[3]]],
      [B + "(?:в|на|к)\\s+(\\d{1,2})(?:-(?:ти|ми|х|ть))?" + P + E + "(?!-|\\s*(?:" + UNIT_IN + "|числ|январ|феврал|март|апрел|ма[яй]|июн|июл|август|сентябр|октябр|ноябр|декабр))", (m) => [+m[1], 0, m[2]]],
    ];
    for (const [rx, fn] of pats) {
      const m = t.match(re(rx)); if (!m) continue;
      const r = fn(m); if (!r) continue;
      let [h, mi, part] = r;
      if (part === true) return [h, mi, true, span(m)];
      if ((part === "дня" || part === "вечера") && h < 12) h += 12;
      if (part === "ночи" && h >= 6 && h < 12) h += 12;
      if (part === "ночи" && h === 12) h = 0;                       // «в 12 ночи» — полночь (ревью 1.1.98)
      if (part === "утра" && h === 12) h = 0;
      if (h >= 0 && h <= 23 && mi >= 0 && mi <= 59) return [h, mi, !!part, span(m)];
    }
    return null;
  }
  function day(t, now) {
    const today = dateOnly(now), night = now.getHours() < 4;
    for (const [w, d] of [["послезавтра", 2], ["завтра", 1], ["сегодня", 0]]) {
      const m = t.match(re(B + "(?:на\\s+)?" + w + E));
      if (m) return [addDays(today, d - (night && d ? 1 : 0)), span(m)];
    }
    let m = t.match(re(B + "(?:(?:в|во|на)\\s+)?(?:(следующ[" + L + "]*|ближайш[" + L + "]*|эт[оуи][" + L + "]*)\\s+)?(понедельник|вторник|среду|четверг|пятницу|субботу|воскресенье)" + E));
    if (m) {
      const s = span(m);
      if (m[1] || /^(?:в|во|на)\s/.test(t.slice(s[0]))) {
        const wd = WEEKDAYS.find(([p]) => m[2].startsWith(p))[1];
        const nw = t.match(re(B + "(?:на\\s+)?следующей\\s+неделе" + E));
        if (nw) {
          const d = addDays(today, 7 - pyWd(today) + wd), ns = span(nw), a = Math.min(s[0], ns[0]), b = Math.max(s[1], ns[1]);
          return [d, (t.slice(a, b).split(" ").length - 1) < 9 ? [a, b] : s];
        }
        let delta = (wd - pyWd(today) + 7) % 7;
        if ((m[1] || "").startsWith("следующ") && delta === 0) delta = 7;
        return [addDays(today, delta), s];
      }
    }
    m = t.match(re(B + "(\\d{1,2})(?:-?го)?\\s+(январ|феврал|марта?|апрел|мая|июн|июл|август|сентябр|октябр|ноябр|декабр)[" + L + "]*"));
    if (m) {
      const mo = MONTHS.find(([k]) => m[2].startsWith(k))[1], dd = +m[1];
      let d = new Date(today.getFullYear(), mo - 1, dd);
      if (d.getMonth() !== mo - 1) return null;
      if (d < today) d = new Date(today.getFullYear() + 1, mo - 1, dd);
      return [d, span(m)];
    }
    m = t.match(re(B + "(\\d{1,2})[./](\\d{1,2})(?:[./](\\d{2,4}))?" + E));
    if (m) {
      let y = m[3] ? +m[3] : today.getFullYear(); if (y < 100) y += 2000;
      const mo = +m[2], dd = +m[1];
      let d = new Date(y, mo - 1, dd);
      if (d.getMonth() !== mo - 1 || d.getDate() !== dd) return null;
      if (d < today && !m[3]) d = new Date(y + 1, mo - 1, dd);
      return [d, span(m)];
    }
    // №1413 (10.12, как core/when.py): «28 числа», «28-го», «на 28-е», «двадцать восьмого числа», «к 5-му числу» — ближайшее такое
    // число (сегодняшнее — сегодня; прошло — в следующем месяце). «с 15 по 19 число», «каждый месяц 5 числа» — у повтора, не сюда
    // «N-го / N-е» без «числа» — только перед временем или частью суток («2-е билета», «к 5-му подъезду» — не дни)
    const dom = new RegExp(B + "(?:(?:на|к|ко)\\s+)?(?:(\\d{1,2})(?:-?(?:го|е|ое|му|ому))?\\s+числ[" + L + "]*"
      + "|(\\d{1,2})-?(?:го|е)(?=\\s+(?:в|во|к)\\s+\\d|\\s+(?:утр|дн[её]м|дня|вечер|ноч))"
      + "|(?:([23]0)\\s+)?(" + Object.keys(ORD_DAY).join("|") + ")\\s+числ[" + L + "]*)", "g");
    for (const mm of t.matchAll(dom)) {
      const sp = span(mm), before = t.slice(0, sp[0]);
      if (/-$/.test(before) || /(?:^|\s)(?:по|до|месяц|месяца|ежемесячно|каждое|каждого)\s+$/.test(before)) continue;
      const dd = +(mm[1] || mm[2] || 0) || (+(mm[3] || 0) + (ORD_DAY[mm[4]] || 0));
      if (!(dd >= 1 && dd <= 31)) return null;
      for (let k = 0; k < 3; k++) {
        const d = new Date(today.getFullYear(), today.getMonth() + k, dd);
        if (d.getDate() === dd && d >= today) return [d, sp];
      }
      return null;
    }
    return null;
  }
  const ORD_DAY = { "первого": 1, "второго": 2, "третьего": 3, "четвертого": 4, "пятого": 5, "шестого": 6, "седьмого": 7, "восьмого": 8,
    "девятого": 9, "десятого": 10, "одиннадцатого": 11, "двенадцатого": 12, "тринадцатого": 13, "четырнадцатого": 14,
    "пятнадцатого": 15, "шестнадцатого": 16, "семнадцатого": 17, "восемнадцатого": 18, "девятнадцатого": 19,
    "двадцатого": 20, "тридцатого": 30,
    "первому": 1, "второму": 2, "третьему": 3, "пятому": 5, "десятому": 10, "пятнадцатому": 15, "двадцатому": 20 };
  const MONTH_DAYS = re("(?:" + B + "(?:каждый\\s+месяц|ежемесячно)\\s+)?" + B + "с\\s+(\\d{1,2})(?:-?(?:го|е))?\\s+(?:по|до)\\s+(\\d{1,2})(?:-?(?:е|го))?"
    + "\\s+(?:числ[" + L + "]*|день|дня)(?:\\s+(?:каждого\\s+)?месяца)?(?:\\s+каждого\\s+месяца|\\s+каждый\\s+месяц)?");
  function repeat(t) {
    let m = t.match(re(B + "кажд(?:ые|ый|ую|ое)\\s+(?:(\\d+(?:[.,]\\d+)?)\\s+)?(полчаса|" + UNIT_IN + ")" + E));
    if (m && !/^(день|дн|сут|недел)/.test(m[2])) {
      if (m[2] === "полчаса") return [{ kind: "interval", minutes: 30 }, span(m)];
      const mins = parseFloat((m[1] || "1").replace(",", ".")) * (unitMin(m[2]) || 0);
      if (mins >= 1) return [{ kind: "interval", minutes: Math.floor(mins) }, span(m)];
    }
    m = t.match(re(B + "(?:каждый\\s+день|ежедневно|каждые\\s+сутки|каждое\\s+утро|каждый\\s+вечер|каждую\\s+ночь|каждый\\s+раз\\s+в\\s+день)" + E));
    if (m) {
      const r = { kind: "daily" };
      if (m[0].includes("утро")) r.default_hour = 9; else if (m[0].includes("вечер")) r.default_hour = 19; else if (m[0].includes("ночь")) r.default_hour = 23;
      return [r, span(m)];
    }
    m = t.match(re(B + "(?:по\\s+будням|в\\s+будни|каждый\\s+будний\\s+день|по\\s+рабочим\\s+дням|в\\s+рабочие\\s+дни|(?:каждый\\s+)?рабочий\\s+день)" + E));
    if (m) return [{ kind: "weekly", days: [0, 1, 2, 3, 4] }, span(m)];
    m = t.match(re(B + "(?:по\\s+выходным|в\\s+выходные|каждые\\s+выходные)" + E));
    if (m) return [{ kind: "weekly", days: [5, 6] }, span(m)];
    m = t.match(re(B + "(?:(?:каждую\\s+неделю\\s+)?со?\\s+(" + DAY_RX + ")\\s+по\\s+(" + DAY_RX + ")|(" + DAY_RX + ")\\s*[-–—]\\s*(" + DAY_RX + "))" + E));
    if (m) {
      const a = dayOf(m[1] || m[3]), b = dayOf(m[2] || m[4]);
      if (a != null && b != null && a !== b) {
        const days = []; for (let i = a; ; i = (i + 1) % 7) { days.push(i); if (i === b) break; }
        return [{ kind: "weekly", days: days.sort((x, y) => x - y) }, span(m)];
      }
    }
    m = t.match(re(B + "(?:кажд(?:ый|ую|ое)\\s+|по\\s+)((?:(?:понедельник|вторник|сред|четверг|пятниц|суббот|воскресень)[" + L + "]*(?:\\s*(?:,|и)\\s*)?)+)"));
    if (m) {
      const ws = m[1].match(new RegExp("[" + L + "]+", "g")) || [];
      const days = [...new Set(WEEKDAYS.filter(([p]) => ws.some(w => w.startsWith(p))).map(([, i]) => i))].sort((x, y) => x - y);
      if (days.length) return [{ kind: "weekly", days }, span(m)];
    }
    m = t.match(re(B + "(?:каждую\\s+неделю|еженедельно)" + E));
    if (m) return [{ kind: "weekly", days: null }, span(m)];
    m = t.match(re(B + "(?:каждый\\s+месяц|ежемесячно)(?:\\s+(\\d{1,2})(?:-?го)?\\s+числа)?|" + B + "каждое\\s+(\\d{1,2})(?:-?е)?\\s+число" + E));
    if (m) { const d = m[1] || m[2]; return [{ kind: "monthly", day: d ? +d : null }, span(m)]; }
    return null;
  }
  const hm = (x, def) => { const p = String(x || def).split(":").map(Number); return p.length === 2 && !p.some(isNaN) ? p : def.split(":").map(Number); };
  function inWindow(rep, at) {
    if (rep.days && rep.days.length && !rep.days.includes(pyWd(at)) && rep.kind === "interval") return false;
    if (!rep.from) return true;
    const f = hm(rep.from, "09:00"), to = hm(rep.to, "18:00"), x = at.getHours() * 60 + at.getMinutes();
    return f[0] * 60 + f[1] <= x && x <= to[0] * 60 + to[1];
  }
  function nextTime(rep, after) {
    const k = rep.kind;
    if (k === "interval") {
      const c = addMin(after, Math.max(1, Math.floor(rep.minutes || 60)));
      if (!rep.from && !(rep.days && rep.days.length)) return c;
      if (inWindow(rep, c)) return c;
      const [fh, fm] = hm(rep.from, "00:00");
      for (let d = 0; d < 9; d++) { const s = atHM(addDays(c, d), fh, fm); if (s > after && inWindow(rep, s)) return s; }
      return c;
    }
    const [hh, mm] = String(rep.time || "09:00").split(":").map(Number);
    if (k === "daily") { const c = atHM(after, hh, mm); return c > after ? c : addDays(c, 1); }
    if (k === "weekly") {
      const days = rep.days && rep.days.length ? rep.days : [pyWd(after)];
      for (let d = 0; d < 8; d++) { const c = atHM(addDays(after, d), hh, mm); if (c > after && days.includes(pyWd(c))) return c; }
    }
    if (k === "monthly" && rep.to_day) {
      const d0 = +(rep.day || 1), d1 = +rep.to_day; let y = after.getFullYear(), mo = after.getMonth() + 1;
      for (let i = 0; i < 3; i++) {
        const last = daysInMonth(y, mo);
        for (let dd = Math.min(d0, last); dd <= Math.min(d1, last); dd++) { const c = new Date(y, mo - 1, dd, hh, mm); if (c > after) return c; }
        if (mo === 12) { y++; mo = 1; } else mo++;
      }
    }
    if (k === "monthly") {
      const dd0 = +(rep.day || after.getDate()); let y = after.getFullYear(), mo = after.getMonth() + 1;
      for (let i = 0; i < 3; i++) {
        const c = new Date(y, mo - 1, Math.min(dd0, daysInMonth(y, mo)), hh, mm);
        if (c > after) return c;
        if (mo === 12) { y++; mo = 1; } else mo++;
      }
    }
    return addDays(after, 1);
  }
  function cut(t, spans) {
    // как в when.py: с конца, при равном начале — длинный первым; пустой срез («за 2 дня» — день [0,0]) не трогает текст
    for (const [a, b] of spans.filter(s => s[1] > s[0]).sort((x, y) => y[0] - x[0] || y[1] - x[1])) t = t.slice(0, a) + " " + t.slice(b);
    return t.replace(/\s+/g, " ").trim();
  }
  function cleanText(t) {
    t = t.replace(/^(?:(?:мне|меня|нас|нам|пожалуйста|плиз|пж|ещ[её]|раз)\s+)+/, "");
    t = t.replace(/^(?:мне|меня|нас|нам)$/, "");
    t = t.replace(new RegExp("\\s+(?:мне|пожалуйста)" + E, "g"), "");
    t = t.replace(/^(?:о\s+том\s*,?\s*что(?:бы)?|о\s+том|что(?:бы)?|чтоб|насчет|насчёт|на\s+счет)\s+/, "");
    t = t.replace(/^(?:в|на|о|об|про|и)\s*$/, "");
    t = t.replace(/\s+(?:в|на|к|и)$/, "");
    return t.replace(/^[\s,.\-—]+|[\s,.\-—]+$/g, "");
  }
  function restoreCase(what, original) {
    const orig = {};
    for (const w of (String(original || "").match(/[а-яёa-z0-9_-]+/gi) || [])) { const k = w.toLowerCase().replace(/ё/g, "е"); if (!(k in orig)) orig[k] = w; }
    return what.split(" ").filter(Boolean).map(w => /^\d+$/.test(w) ? w : (orig[w] || w)).join(" ");
  }

  // 18.12: отдельная фраза-вопрос (с «?» и вопросительным словом, без «напомни») рядом с просьбой — две просьбы (как when.other_question)
  // вопрос до просьбы — всегда второй; после — только обращённый к Лире или о своём («…спросить у шефа. Когда отпуск?» — текст; как when.other_question)
  function otherQuestion(text) {
    const parts = String(text || "").toLowerCase().replace(/ё/g, "е").trim().split(/([.?!…])\s+/).reduce((a, x, i, arr) => { if (i % 2 === 0) a.push(x + (arr[i + 1] || "")); return a; }, []);
    const REM = /напомин|напомни|разбуди|будильник|таймер|засеки/, rem = parts.findIndex(x => REM.test(x));
    if (parts.length < 2 || rem < 0) return false;
    return parts.some((x, i) => i !== rem && /\?\s*$/.test(x) && x.trim().split(/\s+/).length >= 2 && /(^|[^а-я])(?:что|какие|какой|какая|какое|когда|где|сколько|как|почему|зачем|кто|чем|есть\s+ли|а\s+ты)(?![а-я])/.test(x)
      && !REM.test(x) && (i < rem || /(^|[^а-я])(?:а\s+ты|ты\s+как|как\s+ты\s+думаешь)(?![а-я])/.test(x) || (/^(?:а|и)\s|(^|[^а-я])(?:у\s+меня|мне|меня|я|мой|мои|моя|мое|моё|ты|тебе|тебя|сейчас|погод[а-я]*)(?![а-я])|[а-я]{2,}(?:ешь|ишь)(?![а-я])/.test(x)
        && !(i === rem + 1 && /(^|[^а-я])(?:спрос|узна|уточн|задать\s+вопрос)/.test(parts[rem])))));   // «…узнать у шефа. Когда у меня отпуск?» — текст
  }
  // №1607: «…, сделай из этого 5 задач» — разложить на несколько просят модель, а не одно напоминание (как when.split_ask)
  const SPLIT_ASK = /(^|[^а-я])(?:сделай|создай|составь|разбей|раздели|разложи|преврати|оформи|запиши|поставь|добавь)(?:те)?\s+(?:(?:мне|пожалуйста)\s+)?(?:(?:из|это|этого|их|все|на|в|как|каждое|по)\s+){1,3}(?:[а-я0-9]+\s+){0,2}(?:задач|дел(?:а|о|ами)?(?![а-я])|пункт|напоминани|списк|список|отдельн)/;
  const splitAsk = (text) => SPLIT_ASK.test(String(text || "").toLowerCase().replace(/ё/g, "е"));
  function parse(text, now) {
    now = new Date(now || Date.now()); now.setMilliseconds(0);
    let guessed = null;
    // сказанное в кавычках — сам текст напоминания, его слова о дне и времени — не время (1.1.54: «напомни мне «завтра
    // скачать отчёт» в 18:00» ставилось на завтра; так же в core/when.py)
    text = String(text || "").trimEnd(); text = (text.slice(0, -120) + text.slice(-120).replace(/(?:\s*[,.!?]+\s*(?:хорошо|ладно|ок|окей|договорились|пожалуйста|спасибо|плиз|понятно|(?:ты\s+)?(?:поняла|понял|запомнила|запомнил)))+\s*[?!.…]*\s*$/i, "")) || text;   // «…, хорошо?» — не текст (как when._OK_TAIL)
    const quoted = [];
    const src = String(text || "").replace(QUOTED, (x, a, b, c, d) => { quoted.push((a || b || c || d || "").trim()); return " zq" + (quoted.length - 1) + "z "; });
    let t = lead(norm(src));
    t = t.replace(re("(?:(?:^|\\s)(?:еще)\\s+(?:(?:один|одну|1)\\s+)?|(?:^|\\s)(?:второй|третий|новый|другой)\\s+)(?=таймер|будильник)"), " ").trim();
    if (re("(?:^|\\s)(?:если|ежели|в случае|когда будет|если не)\\s").test(t) || re(B + "(?:иначе|а если|если нет)" + E).test(t)) return null;
    if (otherQuestion(text) || splitAsk(text)) return null;     // «Какие планы на завтра? И напомни в 9…» — две просьбы: модель (как when.other_question)
    let m = t.match(TRIGGER);
    if (!m) {
      const mm = t.match(re(B + "(напомни(?:те)?|напоминай(?:те)?|разбуди(?:те)?)" + E));
      if (mm) {
        const s = span(mm), pre = t.slice(0, s[0]).trim().replace(/^[\s\-—–,]+|[\s\-—–,]+$/g, "").replace(/^(\d{1,2})\.(\d{2})$/, "$1:$2");
        if (pre && pre.split(" ").length <= 7 && /\d|кажд|ежедн|завтра|сегодня|послезавтра|через|утр|вечер|ночь|понедельн|вторн|сред|четверг|пятниц|суббот|воскресен|будн|выходн|рабоч|полчаса|минут|час/.test(pre)) {
          t = mm[1] + " " + pre + " " + t.slice(s[1]).trim();
          m = t.match(TRIGGER);
        }
      }
    }
    if (!m) return null;
    const trig = m[1];
    let rest = (" " + m[2].trim() + " ").trim();
    const kind = trig.startsWith("таймер") || trig.startsWith("засеки") || trig.includes("таймер") ? "timer" : trig.startsWith("разбуди") || trig.includes("будильник") ? "alarm" : "reminder";
    if (kind === "timer") { rest = rest.replace(/^на\s+/, "через "); if (!rest.startsWith("через")) rest = "через " + rest; }
    const spans = [];
    let mdays = rest.match(MONTH_DAYS);
    if (mdays && 1 <= +mdays[1] && +mdays[1] < +mdays[2] && +mdays[2] <= 31) {
      const s = span(mdays);
      rest = rest.slice(0, s[0]) + " каждый месяц " + " ".repeat(Math.max(0, s[1] - s[0] - 14)) + rest.slice(s[1]);
      rest = rest.replace(re(B + "не\\s+каждый\\s+час\\W+(?:а\\s+)?раз\\s+в\\s+день" + E + "|" + B + "не\\s+каждый\\s+час" + E + "|" + B + "(?:один\\s+)?раз\\s+в\\s+день" + E), " ");
    } else mdays = null;
    let win = rest.match(re(B + "с\\s+(\\d{1,2})(?::(\\d{2}))?\\s+(?:до|по)\\s+(\\d{1,2})(?::(\\d{2}))?(?:\\s+час[" + L + "]*)?(?=\\s|$)"));
    if (win && +win[1] < +win[3] && +win[3] <= 24) { const s = span(win); rest = rest.slice(0, s[0]) + " " + rest.slice(s[1]); }
    else win = null;
    // №1422 (как core/when.py): дня два — день напоминания первый, второй (день дела) — в текст; «за 2 дня / за день / за
    // неделю (до) … 28 декабря» — день дела минус срок
    let leadDays = 0, evDay = null;
    rest = rest.replace(WD_DOM, (m, a, n) => a + n + " числа");
    { let ld = rest.match(LEAD); const d1 = day(rest, now);
      if (ld && rest.slice(0, span(ld)[0]).trim() && !/\s+до$/.test(ld[0])) ld = null;   // «заплатить за 2 дня проката» — не «заранее»
      if (d1) {
        const d2 = day(rest.slice(0, d1[1][0]) + " ".repeat(d1[1][1] - d1[1][0]) + rest.slice(d1[1][1]), now);
        let ev = null;
        if (d2) {
          ev = d1[1][0] < d2[1][0] ? d2 : d1; const first = ev === d1 ? d2 : d1;
          const gap = rest.slice(first[1][1], ev[1][0]).replace(/[\s,.\-—–]/g, "");
          const dig = [first, ev].map(d => /\d/.test(rest.slice(d[1][0], d[1][1])));
          if (!gap && (dig[0] !== dig[1] || +first[0] === +ev[0])) {   // «в пятницу, 18 декабря», «завтра, в пятницу» — один день
            const [a_, b_] = (dig[1] && !dig[0] ? first : ev)[1]; rest = rest.slice(0, a_) + " ".repeat(b_ - a_) + rest.slice(b_); ev = null;
          } else if (!gap || DAYS_ENUM.test(rest.slice(first[1][1], ev[1][0]))) return null;   // перечисление дней — решает модель
        }
        else if (ld) { ev = d1; leadDays = (+(ld[1] || 1)) * (/^недел/.test(ld[2]) ? 7 : 1); const s_ = span(ld); spans.push([s_[0], ld[3] ? s_[1] - ld[3].length : s_[1]]); }
        if (ev) {
          const [a_, b_] = ev[1]; quoted.push(rest.slice(a_, b_).trim()); const ph = " zq" + (quoted.length - 1) + "z ";
          rest = rest.slice(0, a_) + ph + rest.slice(b_); const sh = ph.length - (b_ - a_);
          for (let i = 0; i < spans.length; i++) if (spans[i][0] >= b_) spans[i] = [spans[i][0] + sh, spans[i][1] + sh];
          evDay = ev[0];
        }
      } }
    let rep = repeat(rest);
    if (rep) {
      const sp = rep[1]; rep = rep[0]; spans.push(sp);
      const ex = exceptDays(rest);
      if (ex && (rep.kind === "daily" || rep.kind === "weekly")) {
        const left = (rep.days || [0, 1, 2, 3, 4, 5, 6]).filter(d => !ex[0].has(d));
        if (left.length) {
          const r2 = Object.assign({}, rep); r2.kind = "weekly"; r2.days = left; rep = r2;
          const [a0, b0] = ex[1]; rest = rest.slice(0, a0) + " ".repeat(b0 - a0) + rest.slice(b0);
        }
      }
    }
    const rel = !rep || rep.kind !== "interval" ? relative(rest) : null;
    let clk = clock(rest), dy = day(rest, now);
    if (leadDays && evDay && !dy) {                  // «за 2 дня … 28 декабря» — 26 декабря; уже поздно — решает модель
      const d0 = addDays(evDay, -leadDays); if (d0 < dateOnly(now)) return null; dy = [d0, [0, 0]];
    }
    let part = null;
    const pm = rest.match(DAYPART_RX);   // «с днём рождения» — не «днём»
    if (!clk && pm) { part = DAYPART[pm[1]]; spans.push(span(pm)); }
    else if (clk && pm && daypart(clk, pm)) { clk = daypart(clk, pm); spans.push(span(pm)); }
    let when = null;
    if (rep && rep.kind === "interval") {
      when = addMin(now, rep.minutes);
      if (clk) { const c = atHM(now, clk[0], clk[1]); when = c > now ? c : when; spans.push(clk[3]); }
    } else if (rep) {
      let hh, mi;
      if (clk) { hh = clk[0]; mi = clk[1]; } else { hh = part || rep.default_hour || 9; mi = 0; }
      delete rep.default_hour;
      if (clk) {
        spans.push(clk[3]);
        if (!clk[2] && hh >= 1 && hh <= 6 && kind !== "alarm" && !MORNING.test(rest)) { guessed = [pad(hh) + ":" + pad(mi), pad(hh + 12) + ":" + pad(mi)]; hh += 12; }
      }
      rep.time = pad(hh) + ":" + pad(mi);
      if (rep.kind === "weekly" && !(rep.days && rep.days.length)) rep.days = [pyWd(dy ? dy[0] : now)];
      if (rep.kind === "monthly" && mdays) { rep.day = +mdays[1]; rep.to_day = +mdays[2]; }
      if (rep.kind === "monthly" && !rep.day) rep.day = (dy ? dy[0] : now).getDate();
      if (dy) { spans.push(dy[1]); const start = new Date(dy[0].getTime() - 1000); when = nextTime(rep, start > now ? start : now); }
      else when = nextTime(rep, now);
    } else if (rel) {
      if (rel[0] <= 0) return null;
      when = addMin(now, rel[0]); spans.push(rel[1]);
    } else if (clk || dy || part) {
      const d = dy ? dy[0] : dateOnly(now);
      if (dy) spans.push(dy[1]);
      let hh, mi, explicit;
      if (clk) { spans.push(clk[3]); [hh, mi, explicit] = clk; } else { hh = part || 9; mi = 0; explicit = true; }
      when = atHM(d, hh, mi);
      if (!explicit && hh >= 1 && hh <= 11 && kind !== "alarm" && !MORNING.test(rest)) {
        if (!dy && when <= now && atHM(d, hh + 12, mi) > now) { guessed = [pad(hh) + ":" + pad(mi), pad(hh + 12) + ":" + pad(mi)]; when = atHM(d, hh + 12, mi); }
      }
      if (when <= now) {
        if (dy && re("понедельник|вторник|сред|четверг|пятниц|суббот|воскресен").test(rest.slice(dy[1][0], dy[1][1]))) when = addDays(when, 7);
        else if (dy) return null;
        else when = addDays(when, 1);
      }
    } else return null;
    if (win) {
      const days = rep && rep.days;
      rep = { kind: "interval", minutes: rep && rep.kind === "interval" ? rep.minutes : 60, from: pad(+win[1]) + ":" + pad(+(win[2] || 0)), to: pad(+win[3]) + ":" + pad(+(win[4] || 0)) };
      if (days && days.length) rep.days = days;
      when = nextTime(rep, now);
    }
    let what = cleanText(cut(rest, spans));
    if (LEFT_DAY.test(what.replace(/zq\d+z/g, " "))) return null;
    what = what.replace(/zq(\d+)z/g, (x, i) => quoted[+i] || "").replace(/\s+/g, " ").trim();
    what = restoreCase(what, src);
    if (quoted.length === 1 && !cleanText(cut(rest, spans).replace(/zq\d+z/g, " ").replace(/\s+/g, " ").trim())) what = quoted[0];
    if (!what) what = { alarm: "Будильник", timer: "Таймер" }[kind] || "Напоминание";
    what = what.charAt(0).toUpperCase() + what.slice(1);
    const out = { text: what, at: when, repeat: rep || null, kind };
    if (guessed) out.guessed = guessed;
    return out;
  }
  // ---------- снять напоминание по описанию (стенд 17.12; как when.cancel_ask / cancel_pick) ----------
  const C_VERB = /(^|[^а-яё])(?:удали|отмени|убери|сними|сотри|удалить|отменить|убрать|снять|стереть)(?:те)?(?![а-яё])/g;
  const C_SET = /(^|[^а-яё])(?:напомни|напоминай|поставь|создай|сделай|добавь|заведи|запиши|перенеси|передвинь|сдвинь|будильник[а-яё]*|таймер[а-яё]*)(?![а-яё])/;
  const C_REM = /(^|[^а-яё])напоминани[а-яё]*/g;
  const C_EV = /(^|[^а-яё])(?:событи|мероприяти)[а-яё]*/g;   // «удали это событие» (№1631) — soft: без слов о нём — только сразу после напоминания
  const C_REMV = /(^|[^а-яё])напомнить(?![а-яё])/;
  const C_RECENT = /(^|[^а-яё])(?:только\s+что|последнее|последн[а-яё]+\s+напоминани[а-яё]*|(?:я\s+)?(?:тебя\s+)?(?:сейчас|недавно)\s+(?:по)?просил[а-яё]*)/g;
  const C_NONEED = /(^|[^а-яё])(?:(?:больше\s+|уже\s+)?не\s+(?:нужн[а-яё]*|надо)|можно\s+(?:убрать|удалить|отменить|снять)|отменяется)(?![а-яё])/;
  const C_FILL = /(^|[^а-яё])(?:которое|которые|котор[а-яё]+|было|были|стоит|стояло|у\s+меня|мо[её]|это|эт[оу]|ты|его|е[её]|то|что|я|тебя|только|сейчас|недавно|просил[а-яё]*|попросил[а-яё]*|про|о|об|на|в|во|к|слушай|а|и|ну|так|теперь|уже|больше|не|нужно|нужн[а-яё]*|надо|пожалуйста|можно)(?![а-яё])/g;
  const hasRx = (rx, t) => { rx.lastIndex = 0; const r = rx.test(t); rx.lastIndex = 0; return r; };
  function cancelAsk(text) {
    let t = norm(String(text || "").replace(/[,!?;«»"]|\s[—–-]\s/g, " "));
    t = t.replace(/(^|[^\d])[.:]|[.:](?!\d)/g, "$1 ").replace(/\s+/g, " ").trim();
    for (let i = 0; i < 2; i++) t = lead(t.replace(/^(?:(?:а|и|ну|так|слушай|теперь|эй)\s+)+/, ""));
    if (!t || C_SET.test(t) || /(^|[^а-яё])все\s+(?:напоминани|событи|мероприяти)/.test(t)) return null;
    const soft = !hasRx(C_REM, t) && !/календар|канал/.test(t) && hasRx(C_EV, t), rem = soft || hasRx(C_REM, t), verb = hasRx(C_VERB, t), recent = hasRx(C_RECENT, t);
    if (!((verb && (rem || (recent && C_REMV.test(t)))) || (rem && C_NONEED.test(t) && (!soft || /(^|[^а-яё])(?:это|про)(?![а-яё])/.test(t))))) return null;   // ревью 1.1.98: «удали последнее фото» — не сюда
    let c = clock(t);
    const pm = c ? t.match(DAYPART_RX) : null;
    if (pm && daypart(c, pm)) { c = daypart(c, pm); const sp = span(pm); t = t.slice(0, sp[0]) + " ".repeat(sp[1] - sp[0]) + t.slice(sp[1]); }
    let desc = c ? t.slice(0, c[3][0]) + " " + t.slice(c[3][1]) : t;
    const sp = (m, pre) => (pre || "") + " ";
    for (let i = 0; i < 2; i++) desc = desc.replace(C_RECENT, sp).replace(C_VERB, sp).replace(soft ? C_EV : C_REM, sp).replace(C_FILL, sp);
    desc = desc.replace(/[^а-яёa-z0-9]+/g, " ").trim();
    return { desc, time: c ? [c[0], c[1], !!c[2] || c[0] >= 12 || c[0] === 0] : null, recent, soft };
  }
  // items — [{ id, text, at: Date|ms, created: ms }], hit(текст, описание) -> 0…1  →  ["one", item] | ["none", []] | ["many", [...]]
  function cancelPick(items, ask, hit) {
    let c = items.slice();
    if (ask.time) {
      const [h, m, sure] = ask.time;
      c = c.filter(x => { const d = new Date(+x.at); return d.getMinutes() === m && (d.getHours() === h || (!sure && d.getHours() % 12 === h % 12)); });
    }
    if (ask.desc) {
      // ревью 1.1.98: слова названы, а ни одно им не отвечает — не снимаем «любое на 18:00» или «последнее»
      const sc = c.map(x => [hit(x.text, ask.desc), x]), good = sc.filter(p => p[0] >= 0.5).map(p => p[1]);
      if (!good.length) return ["none", []];
      const best = Math.max(...sc.map(p => p[0]));
      c = ask.time ? good : sc.filter(p => p[0] === best).map(p => p[1]);
    }
    if (!c.length) return ["none", []];
    if (c.length > 1 && ask.recent) { const top = Math.max(...c.map(x => x.created || 0)); c = c.filter(x => (x.created || 0) === top); }
    return c.length === 1 ? ["one", c[0]] : ["many", c];
  }
  // ---------- какие напоминания (стенд 17.12; как when.list_ask) — «что-то у меня… что там с напоминаниями? есть что-то?» ----------
  const L_ACT = /(^|[^а-яё])(?:став|постав|напомни|напоминай|удал|отмен|перенес|перенос|сним|убер|убра|созда|сдела|добав|измен|выключ|отключ|включ|разбуд|заведи|завест|настро|провер|сотри)/;
  const L_Q = /\?|(^|[^а-яё])(?:какие|какое|какой|что|чего|есть|покажи|открой|прочитай|назови|перечисли|сколько|список|там)(?![а-яё])/;
  const L_ABOUT = /(^|[^а-яё])(?:что\s+так[оа]е|зачем|почему|как\s+(?:работа|устро|пользо|сдела|постав)|умеешь|можешь|нужн[ыо]\s+ли|лучше|разниц|отлича|купить|стоит\s+ли|стоимост|цен[аыу]|бывают|функци|значит|у\s+тебя|умн[ыо]|сформулир|написать|пример)/;   // ревью 1.1.98
  function listAsk(text) {
    const t = String(text || "").toLowerCase().replace(/ё/g, "е").replace(/\s+/g, " ");
    const rem = /напоминани/.test(t), alarm = /будильник/.test(t);
    const price = /(^|[^а-яё])сколько\s+стоит/.test(t) && !/(^|[^а-яё])на\s+сколько\s+стоит/.test(t);   // цена, а не «на сколько стоит будильник»
    if (!(rem || alarm) || price || L_ACT.test(t) || L_ABOUT.test(t) || !L_Q.test(t)) return null;
    const d = t.match(/(^|[^а-яё])(сегодня|завтра)(?![а-яё])/);
    return { alarm: alarm && !rem, day: d ? d[2] : null };
  }
  const api = { halves, parse, nextTime, numWords, cancelAsk, cancelPick, listAsk, otherQuestion };
  if (typeof window !== "undefined") window.DewiarWhen = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
