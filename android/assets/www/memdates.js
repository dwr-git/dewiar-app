/* Даты в памяти — понятные и через неделю (1.1.85 «Память», шаг 1): «завтра у мамы операция» → «16 декабря у мамы операция»,
   «в пятницу прилетает брат» → «в пятницу, 18 декабря, прилетает брат»; привычки («каждую пятницу», «по субботам») не трогаем.
   Тот же разбор, что core/memdates.py absolute() на компьютере; набор data/mem_dates.json обязан разбираться одинаково здесь
   и там — сверяет tests/mem_dates185_test.py. Меняете разбор — меняйте в обоих местах и добавляйте пример в набор.
   Без «взгляда назад» в выражениях (старый Safari в веб-версии): начало слова — явным символом перед словом.
   DewiarMemDates.absolute(text, today?: Date) -> text */
(function () {
  const L = "а-яёa-z0-9_";
  const B = "(^|[^" + L + "])";                            // начало слова (символ перед ним — группой, возвращаем как был)
  const E = "(?![" + L + "])";                             // конец слова
  const GEN = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"];
  const PREP = ["январе", "феврале", "марте", "апреле", "мае", "июне", "июле", "августе", "сентябре", "октябре", "ноябре", "декабре"];
  const EN_M = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  const WD = { "понедельник": 0, "вторник": 1, "среду": 2, "четверг": 3, "пятницу": 4, "субботу": 5, "воскресенье": 6 };
  const WD_EN = { monday: 0, tuesday: 1, wednesday: 2, thursday: 3, friday: 4, saturday: 5, sunday: 6 };
  const WD_NAME = ["в понедельник", "во вторник", "в среду", "в четверг", "в пятницу", "в субботу", "в воскресенье"];
  const NUM = { "один": 1, "одну": 1, "одна": 1, "два": 2, "две": 2, "три": 3, "четыре": 4, "пять": 5, "шесть": 6, "семь": 7,
    "восемь": 8, "девять": 9, "десять": 10, "пару": 2, "полтора": 1, "полторы": 1 };
  const EN_NUM = { a: 1, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10 };
  const NUM_ALT = Object.keys(NUM).sort((a, b) => b.length - a.length).join("|");
  const WD_ALT = Object.keys(WD).join("|");
  const NEG = new RegExp(B + "(?:не|нельзя|never|not|don't|doesn't)(?![а-яёa-z'])", "i");
  const HABIT = new RegExp(B + "(?:кажд[" + L + "]*|по\\s+(?:понедельник|вторник|сред|четверг|пятниц|суббот|воскресень)[" + L + "]*|обычно|всегда|"
    + "никогда|как правило|every|usually|always|never|on\\s+(?:mondays|tuesdays|wednesdays|thursdays|fridays|saturdays|sundays))" + E, "i");
  const RU = [
    ["after_tomorrow", new RegExp(B + "(послезавтра)" + E, "gi")],
    ["before_yesterday", new RegExp(B + "(позавчера)" + E, "gi")],
    ["tomorrow", new RegExp(B + "(завтра)" + E, "gi")],
    ["yesterday", new RegExp(B + "(вчера)" + E, "gi")],
    ["today", new RegExp(B + "(сегодня)" + E, "gi")],
    ["in_n", new RegExp(B + "(через\\s+(?:(\\d{1,3})|(" + NUM_ALT + "))?\\s*(дн[" + L + "]*|день|недел[" + L + "]*|месяц[" + L + "]*|год|года|лет))" + E, "gi")],
    ["next_week", new RegExp(B + "(на\\s+следующей\\s+неделе)" + E, "gi")],
    ["this_weekend", new RegExp(B + "(на\\s+(?:этих\\s+)?выходных)" + E, "gi")],
    ["next_month", new RegExp(B + "(в\\s+следующем\\s+месяце)" + E, "gi")],
    ["this_year", new RegExp(B + "(в\\s+этом\\s+году)" + E, "gi")],
    ["next_year", new RegExp(B + "(в\\s+следующем\\s+году)" + E, "gi")],
    ["last_year", new RegExp(B + "(в\\s+прошлом\\s+году)" + E, "gi")],
    ["weekday", new RegExp(B + "(во?\\s+(?:(эт[оиу][" + L + "]*|следующ[" + L + "]+|ближайш[" + L + "]+|прошл[" + L + "]+)\\s+)?(" + WD_ALT + "))(?![а-яё])", "gi")],
  ];
  const EN = [
    ["after_tomorrow", new RegExp(B + "(the\\s+day\\s+after\\s+tomorrow)" + E, "gi")],
    ["tomorrow", new RegExp(B + "(tomorrow)" + E, "gi")],
    ["yesterday", new RegExp(B + "(yesterday)" + E, "gi")],
    ["today", new RegExp(B + "(today)" + E, "gi")],
    ["in_n", new RegExp(B + "(in\\s+(?:(\\d{1,3})|(a|one|two|three|four|five|six|seven|eight|nine|ten))\\s+(days?|weeks?|months?|years?))" + E, "gi")],
    ["next_week", new RegExp(B + "(next\\s+week)" + E, "gi")],
    ["next_year", new RegExp(B + "(next\\s+year)" + E, "gi")],
    ["weekday", new RegExp(B + "((?:on\\s+)?(?:(this|next|last)\\s+)?(monday|tuesday|wednesday|thursday|friday|saturday|sunday))" + E, "gi")],
  ];
  const day0 = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
  const plus = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
  const wdOf = (d) => (d.getDay() + 6) % 7;                // пн = 0, как в Python
  function dayText(d, today, en) {
    if (en) return EN_M[d.getMonth()] + " " + d.getDate() + (d.getFullYear() !== today.getFullYear() ? ", " + d.getFullYear() : "");
    return d.getDate() + " " + GEN[d.getMonth()] + (d.getFullYear() !== today.getFullYear() ? " " + d.getFullYear() + " года" : "");
  }
  function addMonths(d, n) {
    const m = d.getMonth() + n, y = d.getFullYear() + Math.floor(m / 12), mm = ((m % 12) + 12) % 12;
    for (const day of [d.getDate(), 30, 29, 28]) { const x = new Date(y, mm, day); if (x.getMonth() === mm) return x; }
    return d;
  }
  function weekday(today, wd, which) {
    const w = String(which || "").toLowerCase();
    if (/^(прошл|last)/.test(w)) { const back = ((wdOf(today) - wd) % 7 + 7) % 7 || 7; return plus(today, -back); }
    let ahead = ((wd - wdOf(today)) % 7 + 7) % 7;
    if (!ahead && !/^(эт|this)/.test(w)) ahead = 7;
    if (/^(следующ|next)/.test(w)) return plus(today, ahead > 0 && wd > wdOf(today) ? ahead + 7 : (ahead || 7));
    return plus(today, ahead);
  }
  function absolute(fact, now) {
    let text = String(fact == null ? "" : fact);
    if (!text.trim() || /\(на \d\d\.\d\d\.\d{4}/.test(text)) return text;   // быстрая запись уже с датой плана (factQuick)
    const today = day0(now instanceof Date ? now : new Date());
    const en = !/[А-Яа-яЁё]/.test(text);
    const habit = HABIT.test(text.toLowerCase());
    for (const [kind, rx] of (en ? EN : RU)) {
      rx.lastIndex = 0;
      text = text.replace(rx, function (m0, pre) {
        const a = Array.prototype.slice.call(arguments, 2, -2);   // группы после «до слова»: [вся фраза, …]
        const whole = a[0], at = arguments[arguments.length - 2] + pre.length;
        let d = null;
        if (kind === "today") d = today;
        else if (kind === "tomorrow") d = plus(today, 1);
        else if (kind === "after_tomorrow") d = plus(today, 2);
        else if (kind === "yesterday") d = plus(today, -1);
        else if (kind === "before_yesterday") d = plus(today, -2);
        else if (kind === "in_n") {
          if (!a[1] && !a[2] && /^(дн|день)/i.test(String(a[3]))) return m0;   // «через день» — «через раз», а не дата
          const n = a[1] ? parseInt(a[1], 10) : ((en ? EN_NUM : NUM)[String(a[2] || "").toLowerCase()] || 1);
          const unit = String(a[3]).toLowerCase();
          if (/^(дн|день|day)/.test(unit)) return pre + (en ? "on " : "") + dayText(plus(today, n), today, en);
          d = /^(недел|week)/.test(unit) ? plus(today, 7 * n) : /^(месяц|month)/.test(unit) ? addMonths(today, n) : addMonths(today, 12 * n);
          return pre + (en ? "around " : "около ") + dayText(d, today, en);
        } else if (kind === "next_week") {
          const mon = plus(today, 7 - wdOf(today));
          return pre + (en ? "the week of " + dayText(mon, today, true) : "на неделе с " + dayText(mon, today));
        } else if (kind === "this_weekend") {
          const sat = plus(today, ((5 - wdOf(today)) % 7 + 7) % 7), sun = plus(sat, 1);
          return pre + (sat.getMonth() === sun.getMonth() ? "на выходных " + sat.getDate() + "–" + sun.getDate() + " " + GEN[sun.getMonth()]
            : "на выходных " + dayText(sat, today) + " – " + dayText(sun, today));
        } else if (kind === "next_month") {
          const nm = addMonths(new Date(today.getFullYear(), today.getMonth(), 1), 1);
          return pre + "в " + PREP[nm.getMonth()] + (nm.getFullYear() !== today.getFullYear() ? " " + nm.getFullYear() + " года" : "");
        } else if (kind === "this_year" || kind === "next_year" || kind === "last_year") {
          const y = today.getFullYear() + ({ this_year: 0, next_year: 1, last_year: -1 })[kind];
          return pre + (en ? "in " + y : "в " + y + " году");
        } else if (kind === "weekday") {
          const before = text.slice(0, arguments[arguments.length - 2] + pre.length);
          if (habit || (!a[1] && NEG.test(before))) return m0;   // «не работает в субботу» — привычка (кроме «в эту / следующую»)
          if (en) {
            const wd = WD_EN[String(a[2]).toLowerCase()], dd = weekday(today, wd, a[1]);
            return pre + "on " + String(a[2]).charAt(0).toUpperCase() + String(a[2]).slice(1).toLowerCase() + ", " + dayText(dd, today, true);
          }
          const key = Object.keys(WD).find(k => String(a[2]).toLowerCase().startsWith(k)), wd = WD[key];
          return pre + WD_NAME[wd] + ", " + dayText(weekday(today, wd, a[1]), today) + ",";
        }
        if (!d) return m0;
        if (en) return pre + (at === 0 ? "" : "on ") + dayText(d, today, true);
        return pre + dayText(d, today);
      });
    }
    text = text.replace(/,\s*([.!?])?\s*$/, (m, p) => p || "").replace(/,\s*,/g, ",");
    if (/^[A-ZА-ЯЁ]/.test(String(fact)) && /^[a-zа-яё]/.test(text)) text = text.charAt(0).toUpperCase() + text.slice(1);
    return text;
  }
  /* «чей день рождения ближайший и через сколько дней?» — дни считает программа, как memdates.nearest на компьютере (экзамен 24.12). Чья дата —
     модель читает в записи: имена программа не угадывает нарочно (рецензия 1.2.25) */
  const ASK_DAY = /(?:^|[^а-яё])(?:(?:день|дня|дню|дни|дней|дням|днях)\s+рожден[иь]|дат[аы]\s+рождени|днюх|годовщин|именин|юбиле|родил(?:ся|ась|ись)\s+(?:(?:мо|наш)[а-яё]+\s+)?(?:мам[аы]|пап[аы]|баб[а-яё]+|дед(?:ушк[аи])?|сын|доч[а-яё]+|брат|сестр[аы]|муж|жен[аы]|внук|внучк[аи])(?![а-яё])|(?:мам[аы]|пап[аы]|баб[а-яё]+|дед(?:ушк[аи])?|сын|доч[а-яё]+|брат|сестр[аы]|муж|жен[аы]|внук|внучк[аи])\s+родил(?:ся|ась)(?![а-яё]))/i;
  const ASK_WHEN = /ближайш|скоро|следующ|раньше|первы|сколько|когда|у\s+кого|чей|чья|чь[её]|какого\s+числа|в\s+какой\s+день/i;
  const MON3 = GEN.map(m => m.slice(0, 3));
  const DATE_SRC = "(^|[^\\d.:])(?:(\\d{1,2})(?:-?(?:го|ое|е))?\\s+(" + GEN.join("|") + "|(?:янв|февр?|мар|апр|июн|июл|авг|сент?|окт|нояб?|дек)(?=[^а-яё]|$))(?![а-яё])"
    + "|(\\d{1,2})\\.(\\d{1,2})(?:\\.\\d{4}(?![\\d:]|\\.\\d)|(?![\\d:]|\\.\\d|\\s*(?:руб|₽|\\$|€|%|кг|км|шт|г(?![а-яё])))))";
  const SERVICE = [/\*[^*\n]{0,60}\d{4},?\s+\d{1,2}:\d{2}[^*\n]{0,20}\*/gi, /_\([^)\n]{0,80}\)_/gi, /(^|\D)\d{1,2}\.\d{1,2}(?:\.\d{2,4})?,?\s+\d{1,2}:\d{2}\s*[—–-]/gi, /^\s*\d{1,2}\s+[а-яё]+\s+\d{4},?\s+\d{1,2}:\d{2}\s*$/gim,
    /^\[[^\]\n]{0,160}\]/gim, /\((?:прошлый разговор|раньше:)[^)\n]{0,200}\)/gi];
  const daysWord = (n) => n % 10 === 1 && n % 100 !== 11 ? "день" : n % 10 >= 2 && n % 10 <= 4 && !(n % 100 >= 12 && n % 100 <= 14) ? "дня" : "дней";
  function onDay(y, m, d) { const x = new Date(y, m - 1, d); return x.getMonth() === m - 1 && x.getDate() === d ? x : m === 2 && d === 29 ? new Date(y, 1, 28) : null; }
  function nearest(ask, material, today, limit = 12) {
    ask = String(ask || ""); if (!ASK_DAY.test(ask) || !ASK_WHEN.test(ask)) return "";
    const t0 = today || new Date(), now = new Date(t0.getFullYear(), t0.getMonth(), t0.getDate()), got = new Map(), rx = new RegExp(DATE_SRC, "gi");
    let text = String(material || ""); SERVICE.forEach((r, i) => { text = text.replace(r, i === 2 ? "$1 " : " "); });
    for (let m; (m = rx.exec(text));) {
      const day = +(m[2] || m[4]), mon = m[3] ? MON3.indexOf(m[3].slice(0, 3).toLowerCase()) + 1 : +m[5];
      const d = mon >= 1 && mon <= 12 ? [0, 1].map(n => onDay(now.getFullYear() + n, mon, day)).find(x => x && x >= now) : null;
      if (d) got.set(+d + mon * 100 + day, [+d, `${day} ${GEN[mon - 1]}`]);   // 28 и 29 февраля в обычный год — один день, но две даты
    }
    if (!got.size) return "";
    const say = (n) => n === 0 ? "сегодня" : n === 1 ? "завтра" : `через ${n} ${daysWord(n)}`;
    return "Сколько осталось до дат, которые есть в этих записях, — по порядку, посчитано программой (чья дата — смотри в самой записи; среди них могут быть и другие события): "
      + [...got.keys()].sort((a, b) => a - b).slice(0, limit).map(k => `${got.get(k)[1]} — ${say(Math.round((got.get(k)[0] - now) / 864e5))}`).join("; ") + (got.size > limit ? `; и ещё дат дальше: ${got.size - limit}` : "") + ".";
  }
  window.DewiarMemDates = { absolute, nearest };
})();
