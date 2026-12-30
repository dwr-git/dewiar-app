/* Перенос напоминаний — один слой на компьютер и телефон (remmove.js ↔ core/rem_move.py).
   22.12, владелец: «когда нужно перенести на другое время или число — Лира почти всегда творит просто хаос». На компьютере перенос
   понимали четыре набора образцов, на телефоне — один узкий («перенеси X на 19:00»), остальное уходило модели, а у неё на телефоне
   не было и самого действия: она снимала напоминание и ставила заново — с другим временем, текстом или дважды.
   Здесь — только понимание, без хранилища: просьба → слова о напоминании, старое и новое время → какое → во сколько. Неясно —
   вопрос («Какое?», «На когда?»), и ответ на него разбирает этот же слой. Не про напоминания — null (решает модель). Хозяин
   (11-commands.js) записывает, перечитывает и говорит, что стало. Фразы — tests/rem_move1222_test.py, один набор на обе платформы:
   меняете здесь — меняйте и в core/rem_move.py. Без «взгляда назад» (старый Safari). */
(function () {
  const VERB = /^(?:(?:перенес(?:и|ите|ти|ем|ешь|ете)|переноси(?:те|ть|м)?|(?:пере|по|с|ото)двин(?:ь|ьте|уть|ем|ешь|ете)|перемест(?:и|ите|ить|им|ишь)|отлож(?:и|ите|ить|им|ишь)|перестав(?:ь|ьте|ить|им|ишь)|переназнач(?:ь|ьте|ить|им)))$/;
  const VERB_SHIFT = /^(?:(?:пере|по|с|ото)двин|отлож)/;
  const VERB_SOFT = /^(?:(?:поменя(?:й|йте|ть|ем|ешь)|измен(?:и|ите|ить|им|ишь)|смен(?:и|ите|ить|им|ишь)|поправ(?:ь|ьте|ить)|исправ(?:ь|ьте|ить)))$/;
  const SOFT_OBJ = /^(?:(?:врем[а-я]*|дат[ауы]|напоминани[а-я]*|будильник[а-я]*))$/;
  const REM = /^(?:напоминан[а-я]*|напоминалк[а-я]*|напоминани[а-я]*)$/;
  // «перенеси событие на 21:00» — так тоже зовут напоминание (№1631); если так названо само дело («Важное событие») — это его слово
  const EVENT = /^(?:событи[еяюй]|мероприяти[еяюй]|дел[оу]|задач[уи])$/;
  const ALARM = /^(?:будильник[а-я]*)$/;
  const PREP = new Set(["в", "вместо", "во", "до", "к", "ко", "на", "с", "со"]);
  const LATER = new Set(["вперед", "дальше", "позднее", "позже", "попозже"]), EARLIER = new Set(["назад", "пораньше", "раньше"]);
  const PARTS = {"утро": 9, "утром": 9, "утра": 9, "утру": 9, "вечер": 19, "вечером": 19, "вечера": 19, "вечеру": 19, "днем": 13, "дня": 13, "ночь": 23, "ночью": 23, "ночи": 23};
  const ADJ_DAY = {"сегодняшн": "сегодня", "завтрашн": "завтра", "послезавтрашн": "послезавтра"};
  const ADJ_PART = {"утренн": [4, 12], "дневн": [12, 17], "вечерн": [17, 24], "ночн": [22, 30]};
  const HALF = {"первого": 1, "второго": 2, "третьего": 3, "четвертого": 4, "пятого": 5, "шестого": 6, "седьмого": 7, "восьмого": 8, "девятого": 9, "десятого": 10, "одиннадцатого": 11, "двенадцатого": 12};
  const ORD = {"перв": 1, "втор": 2, "трет": 3, "четверт": 4, "пят": 5, "шест": 6, "седьм": 7, "восьм": 8, "девят": 9, "десят": 10, "одиннадцат": 11, "двенадцат": 12, "тринадцат": 13, "четырнадцат": 14, "пятнадцат": 15, "шестнадцат": 16, "семнадцат": 17, "восемнадцат": 18, "девятнадцат": 19, "двадцат": 20, "тридцат": 30};
  const HOUR_W = {"часу": 1, "двум": 2, "двух": 2, "трем": 3, "трех": 3, "четырем": 4, "четырех": 4, "пяти": 5, "шести": 6, "семи": 7, "восьми": 8, "девяти": 9, "десяти": 10, "одиннадцати": 11, "двенадцати": 12, "полудню": 12, "полудня": 12};
  const NOT_HOUR = /^(?:человек|чел|раз[а]?|штук[иу]?|шт|руб|долл|евро|процент|килограмм|кг|лет|год|этаж|км|километр|литр|грамм|метр|страниц|билет|мест|порци|градус|копе|тысяч|пункт|вариант|корпус|квартир|кабинет|подъезд|размер|номер|серия|сери|глав)/;
  const FILL = new Set([
    "а", "больше", "будет", "бы", "был", "была", "было", "быть", "в", "ведь", "вернее", "весь", "вместо", "во", "вообще", "вот", "времени", "время",
    "все-таки", "всетаки", "вы", "года", "году", "давай", "давайте", "дата", "дату", "денек", "день", "для", "до", "должен", "должна", "должно",
    "его", "ее", "если", "есть", "еще", "же", "за", "зачем", "и", "из", "извини", "их", "к", "ка", "как", "ко", "короче", "которая", "которое",
    "котором", "которые", "который", "ладно", "ли", "лир", "лирочка", "лучше", "меня", "мне", "мог", "могла", "могу", "мое", "можете", "можешь", "можно",
    "мои", "мой", "мою", "на", "надо", "назначено", "напомни", "напомнить", "нас", "не", "нет", "ничего", "ну", "нужно", "о", "об", "обратно",
    "одно", "ой", "оставлял", "оставляла", "от", "ошибка", "ошиблась", "ошибся", "плиз", "по", "погоди", "пожалуйста", "получается", "получится",
    "попозже", "попросил", "попросила", "последнее", "поставил", "поставила", "поставили", "поставлено", "поставь", "придется", "про", "просил",
    "просила", "прости", "просто", "прошу", "пусть", "решил", "решила", "с", "свое", "сделай", "сейчас", "слушай", "сможешь", "со", "спасибо",
    "сразу", "ставь", "ставьте", "стоит", "стоп", "стоял", "стояла", "стояло", "так", "таки", "там", "теперь", "то", "тогда", "того", "той",
    "только", "тот", "точнее", "трогай", "ту", "тут", "ты", "у", "уж", "успеваю", "успею", "хорошо", "хотел", "хотела", "хочу", "час", "часа",
    "часов", "числа", "число", "что", "эти", "этим", "это", "этого", "этой", "этот", "эту", "я"]);
  const GUARD = /^(?:папк|файл|документ|календар|письм|сообщени|заметк|фото|картинк|расход|трат[уыа]|доход|деньг|таблиц|строк|списо?к|карточк|экран|окн[оа]|виджет|запят|слов[оа]|абзац|слайд|курсор)/;
  const OTHER = /^(?:(?:напиши|отправь|позвони|набери|удали|запиши|добавь|скажи|купи|включи|выключи|открой|найди|покажи|создай|сотри|убери|отмени|прочитай|расскажи)(?:те)?)$/;
  const MARK = new Set(["вернее", "все-таки", "давай", "давайте", "извини", "лучше", "нет", "ой", "погоди", "прости", "стоп", "тогда", "точнее"]);
  const NEED = new Set(["надо", "нужно", "ставь", "ставьте", "мне"]);
  const MODAL = new Set(["бы", "давай", "давайте", "лучше", "мог", "могла", "можете", "можешь", "можно", "надо", "необходимо", "нужен", "нужна", "нужно", "пожалуйста", "попросил", "попросила", "попрошу", "пора", "придется", "просил", "просила", "прошу", "решил", "решила", "сможете", "сможешь", "стоило", "хотел", "хотела", "хотелось", "хочу"]);
  // чужие слова, сомнение, условие — рассказ, а не приказ: «заказчик попросил перенести», «стоит ли переносить»
  const TALK = /^(?:ли|если|чтобы|стоит|нельзя|незачем|зря|почему|зачем|сказал[аи]?|говорит|говорят|предложил[аи]?|предлагает|предлагают|просит|просят|просили|попросили|хочет|хотят|решили|думаю|думал[аи]?|вдруг|может|возможно|перенесли|перенес[ла]?|получилось|успел[аи]?)$/;
  const SET_NEW = /^(?:напомни|напомните|напоминай|запиши|запишите|добавь|добавьте|создай|заведи|запланируй|разбуди|разбудите)$/;
  const PUT = /^(?:(?:по)?ставь(?:те)?|сделай(?:те)?|включи(?:те)?|установи(?:те)?)$/;
  const QUEST = new Set(["где", "зачем", "как", "какая", "какие", "какое", "какой", "когда", "кто", "куда", "откуда", "почему", "сколько", "чей", "что", "чье", "чья"]);
  const HOWTO = /^(?:(?:а|и|ну|подскажи|скажи)\s+)*(?:как|где|зачем|почему|кто|умеешь|что\s+(?:будет|если))\s/;
  const YES = /^(?:(?:да|ага|угу|давай|конечно|хорошо|ладно|ок|окей|верно|именно|точно|это|его|ее|перенеси|переноси|поставь|ставь))$/;
  const NO = /^(?:(?:нет|не\s+надо|не\s+нужно|не\s+это|не\s+то|никакое|ничего|никакой|отмена|отбой|передумал[аи]?|стоп|забудь|неважно))$/;
  const NTH = [/^перв(?:ое|ый|ую|ая)$/, /^втор(?:ое|ой|ую|ая)$/, /^треть(?:е|ю|я|ий)$/, /^четверт(?:ое|ый|ую|ая)$/];
  const ALL = /^(?:(?:все|оба|обе))$/;
  const BACK = /^(?:(?:(?:нет|ой|а|ну|стоп)\s+)*(?:верни(?:те)?|вернуть|отмени(?:те)?)(?:\s+(?:его|ее|это|все|напоминание|перенос|мне))*(?:\s+(?:назад|обратно|как\s+было|на\s+место|на\s+старое\s+время|на\s+прежнее\s+время))*)$/;
  const MONTHS = [["январ", 1], ["феврал", 2], ["март", 3], ["апрел", 4], ["июн", 6], ["июл", 7], ["август", 8], ["сентябр", 9], ["октябр", 10], ["ноябр", 11], ["декабр", 12]];
  const WEEKDAYS = [["понедельник", 0], ["вторник", 1], ["сред", 2], ["четверг", 3], ["пятниц", 4], ["суббот", 5], ["воскресень", 6]];

  const pad = (n) => String(n).padStart(2, "0"), isLE = (w) => LATER.has(w) || EARLIER.has(w);
  const mk = (y, m, d) => { const x = new Date(y, m - 1, d); return x.getFullYear() === y && x.getMonth() === m - 1 && x.getDate() === d ? x : null; };
  const dayOf = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
  const addDays = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
  const addMin = (d, n) => new Date(d.getTime() + Math.round(n * 60000));
  const wdOf = (d) => (d.getDay() + 6) % 7;                // понедельник = 0, как в Python
  const atTime = (d, h, m) => new Date(d.getFullYear(), d.getMonth(), d.getDate(), h, m || 0, 0, 0);
  const wordDay = (w, now) => addDays(dayOf(now), { "сегодня": 0, "завтра": 1, "послезавтра": 2 }[w] - (now.getHours() < 4 && w !== "сегодня" ? 1 : 0));
  const numWords = (t) => (typeof window !== "undefined" && window.DewiarWhen && window.DewiarWhen.numWords ? window.DewiarWhen.numWords(t) : t);

  function mon(w) { if (/^ма[йяюе]$/.test(w)) return 5; const f = MONTHS.find(([p]) => String(w).startsWith(p)); return f ? f[1] : null; }
  /* №1631 (30.12, владелец: «ломается на простейшем»): поправляют почти всегда без глагола — «через полтора часа, а не в 19:19», «я же сказал
     в 9». Только что поставили (fresh), во фразе время и ничего нового — это поправка; лишнее слово — уже другое дело. Как в core/rem_move.py. */
  // Слова — своим коротким списком, а не FILL: тот писался для фраз с «перенеси», и «завтра меня не будет», «в 10 у мамы» двигали напоминание (ревью 1.4.6).
  // SAY_OK — и без знака поправки; SAY_MORE — вместе со знаком; SAY_WRONG — знак твёрдый: «не то сделала»
  const SAY_OK = new Set(["в", "во", "вот", "его", "ее", "к", "ко", "лирочка", "можно", "на", "надо", "напомни", "напомните", "напомнить", "ну", "нужно", "плиз", "пожалуйста", "поставь", "поставьте", "пусть", "сделай", "сделайте", "ставь", "это"]);
  const SAY_MORE = new Set(["про", "чуть", "а", "будет", "ведь", "виду", "вообще-то", "время", "все-таки", "да", "же", "и", "извини", "именно", "не", "погоди", "прости", "так", "то", "тогда", "только", "точно", "туда", "уж", "хотя", "что", "я"]);
  const HEARD = /^(?:понял[аи]?|услышал[аи]?|расслышал[аи]?)$/;   // «не понял», «ты не так услышала» — знак; «понял, завтра» — согласие
  const SAY_SIGN = /^(?:нет|неа|блин|ой|стоп|стой(?:те)?|лучше|давай(?:те)?|точнее|вернее|сказала?|говор(?:ила?|ю)|просила?|имела?|имею|имелось|исправ(?:ь|ьте|ить)|поправ(?:ь|ьте|ить)|поменя(?:й|йте|ть)|измени(?:те|ть)?|смени(?:те|ть)?|неточно|неправильн[а-я]*|неверн[а-я]*|ошиб[а-я]*|перепутал[аи]?)$/;
  const SAY_WRONG = /^(?:нет|неа|блин|ой|неточно|неправильн[а-я]*|неверн[а-я]*|ошиб[а-я]*|перепутал[аи]?)$/;
  // только что поставленное — «попозже», «не то время»: на когда — спросим
  const BARE = /^(?:(?:(?:нет|ой|а|ну|да|лучше|давай|давайте|можно|нужно|надо|сделай|поставь|пожалуйста|это|хочу|чуть|немного|пусть|будет|мне|стоп)\s+)*(?:(?:по)?(?:позже|раньше|позднее)|(?:не\s+(?:(?:на|в)\s+)?то|неправильн[а-я]+|неверн[а-я]+|друг[а-я]+)\s+время|время\s+(?:не\s+то|неправильн[а-я]+|неверн[а-я]+|друг[а-я]+)))$/;
  const NOT_FIX = new Set(["если", "еще", "кстати", "ли", "пока", "сейчас", "также", "тоже"]), BYE = new Set(["ладно", "ок", "окей", "отлично", "понятно", "спасибо", "супер", "хорошо"]);
  const halves = (t) => (typeof window !== "undefined" && window.DewiarWhen && window.DewiarWhen.halves ? window.DewiarWhen.halves(t, "(?:(?:через|на|за|не|а)\\s+)?") : t);
  function norm(text) {
    let t = " " + halves(String(text || "").toLowerCase().replace(/ё/g, "е")) + " ";
    t = t.replace(/(\d{1,2})\s*[-–]\s*([0-5]\d)(?=[\s.,!?])(?!\s*(?:числ|январ|феврал|март|апрел|ма|июн|июл|август|сентябр|октябр|ноябр|декабр))/g, "$1:$2");
    t = t.replace(/[,!?;«»"()„“]|\s[—–-]\s|[.:](?!\d)/g, " ").replace(/(^|[^\d])[.:]/g, "$1 ");
    t = t.replace(/([а-я])-ка(?=\s)/g, "$1").replace(/\s+/g, " ").trim().replace(/^(?:(?:слушай|эй)\s+)?(?:лира|лера|ева|патрик|джарвис)\s+/, "");
    const tk = numWords(t).split(/\s+/).filter(Boolean), out = [], rx = new RegExp("^(" + Object.keys(ORD).join("|") + ")(?:ь?его|ь?е|ого|ое|ь?ему|ому)$");
    tk.forEach((w, i) => {                                 // «двадцать третье января», «пятого числа» — цифрами
      const o = rx.exec(w), nx = tk[i + 1] || "";
      if (o && (nx.startsWith("числ") || mon(nx))) { let n = ORD[o[1]]; if (["20", "30"].includes(out[out.length - 1]) && n < 10) n += +out.pop(); w = String(n); }
      out.push(w);
    });
    return out.join(" ");
  }
  function wd(w) {
    if (!/^(?:понедельник[а-я]?|вторник[а-я]?|сред[ауые]|четверг[а-я]?|пятниц[ауые]|суббот[ауые]|воскресень[еюя])$/.test(w || "")) return null;
    return WEEKDAYS.find(([p]) => w.startsWith(p))[1];
  }
  const future = (m, d, today) => { const x = mk(today.getFullYear(), m, d); return x && x < today ? mk(today.getFullYear() + 1, m, d) : x; };
  function dom(d, today) {
    let y = today.getFullYear(), m = today.getMonth() + 1;
    for (let i = 0; i < 4; i++) { const x = mk(y, m, d); if (x && x >= today) return x; if (m === 12) { y++; m = 1; } else m++; }
    return null;
  }
  const NUMS = { "пару": 2, "несколько": 3, "полтора": 1.5, "один": 1, "одну": 1, "одного": 1 };
  const num = (w) => (/^\d{1,3}$/.test(w || "") ? +w : Object.prototype.hasOwnProperty.call(NUMS, w) ? NUMS[w] : null);
  const hour = (w) => (/^\d{1,2}$/.test(w || "") && +w < 24 ? +w : Object.prototype.hasOwnProperty.call(HOUR_W, w) ? HOUR_W[w] : null);
  function part(h, w) {                                    // «9 вечера», «2 дня», «12 ночи»
    if (w.startsWith("вечер") || w.startsWith("дн")) return h < (w.startsWith("вечер") ? 12 : 8) ? h + 12 : h;
    if (w.startsWith("ноч")) return h === 12 ? 0 : h >= 6 && h < 12 ? h + 12 : h;
    return h;
  }
  function months(d, n) {
    const k = d.getMonth() + n, y = d.getFullYear() + Math.floor(k / 12), m = ((k % 12) + 12) % 12 + 1;
    for (let dd = d.getDate(); dd > 27; dd--) { const x = mk(y, m, dd); if (x) return x; }
    return mk(y, m, d.getDate());
  }

  /* Все указания времени во фразе: [{i, j (слова), p (предлог), k: day | time | shift | abs | part, …}] по порядку */
  function atoms(tk, now) {
    tk = tk.slice(); const vb = tk.findIndex(w => VERB.test(w)), out = [], n = tk.length, today = dayOf(now), g = (k) => (k >= 0 && k < n ? tk[k] : "");
    const verbShift = tk.some(x => VERB_SHIFT.test(x)), isPart = (w) => Object.prototype.hasOwnProperty.call(PARTS, w);
    const put = (i0, j, p, k, kw) => { out.push(Object.assign({ i: i0, j, p, k }, kw)); return j; };
    const direction = (j, i0) => (isLE(g(j)) ? [LATER.has(g(j)) ? 1 : -1, j + 1] : i0 > 0 && isLE(g(i0 - 1)) ? [LATER.has(g(i0 - 1)) ? 1 : -1, j] : [0, j]);
    const putTime = (i0, j, p, h, m, sure, bare) => (["утра", "вечера", "дня", "ночи", "утром", "вечером", "ночью"].includes(g(j))
      ? put(i0, j + 1, p, "time", { h: part(h, g(j)), m, sure: true, bare: false }) : put(i0, j, p, "time", { h, m, sure: !!sure || h >= 12 || h === 0, bare: !!bare }));
    let i = 0;
    while (i < n) {
      let i0 = i, p = "", k = i; if (PREP.has(g(i)) && i + 1 < n) { p = g(i); k = i + 1; }
      let w = g(k); const nx = g(k + 1); let m;
      let a = Object.keys(ADJ_DAY).find(s => w.startsWith(s)); if (a) { i = put(i0, k + 1, p, "day", { d: wordDay(ADJ_DAY[a], now), old: true }); continue; }
      a = Object.keys(ADJ_PART).find(s => w.startsWith(s)); if (a) { i = put(i0, k + 1, p, "part", { r: ADJ_PART[a], old: true }); continue; }
      if (["сегодня", "завтра", "послезавтра"].includes(w)) { i = put(i0, k + 1, p, "day", { d: wordDay(w, now) }); continue; }
      const mod = (/^(следующ|будущ|ближайш|эт[оуаи])/.exec(w) || [])[1], far = mod === "следующ" || mod === "будущ";
      let wk = mod ? wd(nx) : p ? wd(w) : null;
      if (wk !== null) {
        const delta = (wk - wdOf(today) + 7) % 7;
        let j = k + (mod ? 2 : 1), d = far ? addDays(today, 7 - wdOf(today) + wk) : addDays(today, delta || 7);   // «на вторник» во вторник — через неделю; «следующая среда» — следующей недели
        const nw = g(j) === "на" ? j + 1 : j;             // «в пятницу на следующей неделе», «на пятницу следующей недели»
        if (g(nw).startsWith("следующ") && g(nw + 1).startsWith("недел")) { d = addDays(today, 7 - wdOf(today) + wk); j = nw + 2; }
        i = put(i0, j, p, "day", delta === 0 && !mod ? { d, alt: today } : { d }); continue;
      }
      if (far && /^(?:недел|месяц)/.test(nx)) {
        wk = ["в", "во", "на"].includes(g(k + 2)) ? wd(g(k + 3)) : null;
        i = wk !== null && nx.startsWith("недел") ? put(i0, k + 4, p, "day", { d: addDays(today, 7 - wdOf(today) + wk) })
          : put(i0, k + 2, p, "shift", nx.startsWith("недел") ? { days: 7 } : { months: 1 });
        continue;
      }
      if (w.startsWith("выходн") && p) { i = put(i0, k + 1, p, "day", { d: addDays(today, (5 - wdOf(today) + 7) % 7 || 7) }); continue; }
      if (/^\d{1,2}(?:-?(?:го|е|ое|му|ого))?$/.test(w)) {
        const dd = parseInt(w, 10), mo = mon(nx);
        if (mo && dd >= 1 && dd <= 31) {
          const y = /^20\d\d$/.test(g(k + 2)); let j = k + 2 + (y ? 1 : 0); const d = y ? mk(+g(k + 2), mo, dd) : future(mo, dd, today);
          if (y && g(j).startsWith("год")) j++;
          if (d) { i = put(i0, j, p, "day", y ? { d, y: true } : { d }); continue; }
        }
        if (dd >= 1 && dd <= 31 && (nx.startsWith("числ") || (p && !/^\d+$/.test(w)) || (p === "на" && (nx === "в" || nx === "к" || (nx === "на" && dd > 12)) && /^\d{1,2}(?::\d\d)?$/.test(g(k + 2)))   // «на 25 в 18», «на 26 на 12»
            || ((p === "на" || p === "с") && dd > 23 && !verbShift && (nx === "" || FILL.has(nx))))) {   // «на 31», «с 29 на 30»
          const d = dom(dd, today); if (d) { i = put(i0, k + (nx.startsWith("числ") ? 2 : 1), p, "day", { d }); continue; }
        }
      }
      m = /^(\d{1,2})[./](\d{1,2})(?:[./](\d{2,4}))?$/.exec(w);
      if (m) {
        const x = +m[1], y = +m[2], asDay = x >= 1 && x <= 31 && y >= 1 && y <= 12 && (m[3] || w.includes("/") || x > 23 || !(m[2].length === 2 && ["в", "во", "к", "ко"].includes(p)));
        const d = m[3] && asDay ? mk(+m[3] < 100 ? +m[3] + 2000 : +m[3], y, x) : asDay ? future(y, x, today) : null;
        if (d) { i = put(i0, k + 1, p, "day", m[3] ? { d, y: true } : { d }); continue; }
        if (x < 24 && y < 60 && m[2].length === 2 && !m[3]) w = tk[k] = `${x}:${pad(y)}`;
      }
      if (w === "через") {                                 // «через …» — от сейчас
        let j = k + 1, q = num(g(j));
        if (g(j) === "полчаса") { i = put(i0, j + 1, p, "abs", { at: addMin(now, 30) }); continue; }
        const hm = /^(\d{1,2}):([0-5]\d)$/.exec(g(j));       // «через 1:30» — полтора часа
        if (hm && !isPart(g(j + 1))) { i = put(i0, j + (/^час/.test(g(j + 1)) ? 2 : 1), p, "abs", { at: addMin(now, +hm[1] * 60 + +hm[2]) }); continue; }
        if (q !== null) j++; else q = 1;
        const u = g(j);
        if (/^(?:минут|мин$|час)/.test(u)) {
          let n_ = q * (u.startsWith("час") ? 60 : 1); j++;
          if (u.startsWith("час")) {                         // «через час 20», «через 1 час 30 минут», «через 2 часа и 15 минут»
            const e = j + (g(j) === "и" ? 1 : 0), mi = /^(?:минут|мин$)/.test(g(e + 1));
            if (/^\d{1,2}$/.test(g(e)) && +g(e) < 60 && (mi || !NOT_HOUR.test(g(e + 1)))) { n_ += +g(e); j = e + (mi ? 2 : 1); }
            else if (g(j) === "с" && g(j + 1) === "половиной") { n_ += 30; j += 2; }
          }
          i = put(i0, j, p, "abs", { at: addMin(now, n_) }); continue;
        }
        if (/^(?:д(?:ень|ня|ней)$|сут|недел|месяц)/.test(u)) {
          i = put(i0, j + 1, p, "day", { d: u.startsWith("месяц") ? months(today, Math.trunc(q)) : addDays(today, q * (u.startsWith("недел") ? 7 : 1)) }); continue; }
      }
      // насколько: «на час (позже)», «минут на 20 позже», «на неделю», «на пару дней раньше», «часом позже»: [минуты | null, дни / месяцы, конец]
      let sh = null;
      if (["часом", "днем", "неделей"].includes(w) && isLE(nx)) sh = [w === "часом" ? 60 : 0, { "днем": 1, "неделей": 7 }[w] || 0, k + 1];
      else if (/^(?:минут|час|д(?:ня|ней)$)/.test(w) && nx === "на" && num(g(k + 2)) !== null && isLE(g(k + 3))) {
        const q = num(g(k + 2)); sh = [q * (w.startsWith("час") ? 60 : w.startsWith("минут") ? 1 : 0), w.startsWith("д") ? q : 0, k + 3];
      } else if (p === "на" && /^(?:2[5-9]|[345]\d)$/.test(w) && (nx === "" || FILL.has(nx)) && verbShift) sh = [+w, 0, k + 1];   // «отложи на 30»
      else if ((p === "на" || p === "") && ["полчаса", "полчасика", "часик", "часок"].includes(w)) sh = [w.startsWith("пол") ? 30 : 60, 0, k + 1];
      else if (p === "на" || p === "") {
        const q = num(w), j = q !== null ? k + 1 : k, u = g(j);
        if (q !== null || p) {
          if (/^(?:минут|мин$)/.test(u)) sh = [q || 1, 0, j + 1];
          else if (/^час(?:а|ов|ик|ика|иков|ок)?$/.test(u) && !isPart(g(j + 1))) sh = [(q || 1) * 60, 0, j + 1];
          else if (u === "дня" && q && q >= 1 && q <= 12 && !isLE(g(j + 1)) && (q > 4 || mon(g(j + 2)) || out.some(y => { const from = y.p === "с" || y.p === "со";
            return y.k === "day" ? y.i > vb && !y.old && !from : (y.k === "time" || y.k === "part") && from; }))) sh = null;   // «на завтра на 2 дня» — час; «завтрашнее на 2 дня» — сдвиг
          else if (u === "денек") sh = [0, q || 1, j + 1];
          else if (/^(?:д(?:ень|ня|ней)$|сутки|суток)/.test(u) && !/^(?:рожд|ангел)/.test(g(j + 1))) sh = [0, q || 1, j + 1];
          else if (/^недел[юиь]/.test(u)) sh = [0, 7 * (q || 1), j + 1];
          else if (u === "месяц" || (q && u.startsWith("месяц"))) sh = [null, Math.trunc(q || 1), j + 1];
        }
      }
      if (sh) {
        const [sign, j] = direction(sh[2], i0), q = num(w), hours = !!sh[0] && /^час/.test(nx) && q !== null;
        // «перенеси на 10 часов» — на 10:00; «сдвинь на 2 часа», «на час», «на 2 часа позже» — насколько
        if (!(hours && !sign && !(verbShift && q <= 6)) && (p === "на" || sign || (verbShift && p !== "в"))) {
          i = put(i0, j, p, "shift", Object.assign({ sign: sign || 1 }, sh[0] === null ? { months: sh[1] } : { mins: sh[0], days: sh[1] })); continue; }
      }
      m = /^(\d{1,2}):(\d{2})$/.exec(w);
      if (m && +m[1] < 24 && +m[2] < 60) { i = putTime(i0, k + 1 + (/^час/.test(nx) ? 1 : 0), p, +m[1], +m[2], m[1].length === 2 && m[1][0] === "0"); continue; }
      if (w === "без" && nx) {                             // «без 15 (минут) 8», «без четверти 8»
        const q = nx === "четверти" ? 15 : num(nx) || { "пяти": 5, "десяти": 10, "двадцати": 20, "пятнадцати": 15 }[nx], j = k + 2 + (g(k + 2).startsWith("минут") ? 1 : 0), h = hour(g(j));
        if (q && h !== null) { i = putTime(i0, j + 1, p || "в", (h + 23) % 24, 60 - Math.trunc(q)); continue; }
      }
      const hf = /^пол([а-я]+ого|третьего)$/.exec(w), hh = hf ? HALF[hf[1]] : /^половин[еуа]$/.test(w) ? HALF[nx] : null;
      if (hh) { i = putTime(i0, k + (hf ? 1 : 2), p || "в", (hh - 1) || 12, 30); continue; }
      if (p === "до" && /^обед/.test(w)) { i = put(i0, k + 1, p, "part", { h: 9, w: "утром" }); continue; }   // «на до обеда» — первая половина дня
      if (["полдень", "полудню", "полночь", "полуночи", "обед", "обеда", "обеду", "обеденное"].includes(w)) {
        const after = (i0 > 0 && g(i0 - 1) === "после") || (w === "обеда" && p === ""), h = /^(?:полд|полуд)/.test(w) ? 12 : w.startsWith("пол") ? 0 : after ? 14 : 13;
        if (p || after) { if (after && g(i0 - 1) === "после") i0--; i = put(i0, k + 1, p, "time", h === 0 ? { h, m: 0, sure: true, mid: true } : { h, m: 0, sure: true }); continue; }
      }
      const h = hour(w);
      if (h !== null && !(w === "часу" && !["к", "ко"].includes(p))) {
        let j = k + 1, mm = 0, clock = !!p || /^час[а-я]*$/.test(nx) || isPart(nx);
        if (/^час[а-я]*$/.test(g(j))) { j++; if (/^\d{1,2}$/.test(g(j)) && +g(j) < 60) { mm = +g(j); j++; if (g(j).startsWith("минут")) j++; } }
        else if (/^[0-5]\d$/.test(g(j)) && !mon(g(j + 1)) && !/^(?:минут|числ)/.test(g(j + 1))) { mm = +g(j); j++; clock = true; }
        if (clock && !NOT_HOUR.test(g(j)) && !(p === "" && ["за", "по"].includes(g(i0 - 1)))) { i = putTime(i0, j, p, h, mm, false, j === k + 1 && !isPart(g(j))); continue; }
      }
      if (w === "час" && p && (isPart(nx) || ["в", "к", "ко", "с", "до"].includes(p))) { i = putTime(i0, k + 1, p, 1, 0); continue; }
      if (isPart(w) && (p || ["утром", "вечером", "ночью", "днем"].includes(w)) && w !== "дня") {
        i = put(i0, k + 1, p, "part", { h: PARTS[w], w }); wk = p ? wd(g(k + 1)) : null;   // «на утро понедельника», «на вечер пятницы»
        if (wk !== null) i = put(k + 1, k + 2, p, "day", { d: addDays(today, (wk - wdOf(today) + 7) % 7 || 7) });
        continue;
      }
      i++;
    }
    const res = [];                                        // часть суток рядом с часом — его уточнение: «вечером в 9», «в 9 утром»
    for (const a of out) {
      const b = res[res.length - 1];
      if (b && a.k === "part" && a.w && b.k === "time" && a.i - b.j <= 1 && !b.sure) Object.assign(b, { h: part(b.h, a.w), sure: true, j: a.j });
      else if (b && a.k === "time" && b.k === "part" && b.w && a.i - b.j <= 1) { if (!a.sure) Object.assign(a, { h: part(a.h, b.w), sure: true }); a.i = b.i; res[res.length - 1] = a; }
      else res.push(a);
    }
    return res;
  }
  const grp = (a) => (a.k === "day" ? "day" : a.k === "time" || a.k === "part" ? "time" : "");

  /* Глагол переноса на месте v — приказ? «Перенеси…» — да; «перенести» — если просят («надо», «можешь», «давай») или с него начали.
     «Не надо переносить», «напомни перенести», «стоит ли», «заказчик попросил перенести» — нет (как rem_move.order) */
  const NOT_MOD = new Set(["надо", "нужно", "хочу", "хотел", "хотела", "стоит", "буду", "стал", "могу", "можно", "следует", "собираюсь", "собирался", "собиралась"]);
  const NOT_BACK = new Set(["мне", "его", "ее", "это", "пока", "сейчас", "больше", "никуда"]);
  const PAST_WANT = new Set(["хотел", "хотела", "решил", "решила", "мог", "могла"]), DAYW = new Set(["сегодня", "завтра", "послезавтра"]);
  const ASKED = new Set(["просил", "просила", "попросил", "попросила"]);
  function order(tk, v) {
    const pre = tk.slice(0, v), inf = /(?:ть|ти)$/.test(tk[v]); let q = v - 1; while (q >= 0 && (NOT_BACK.has(tk[q]) || (inf && NOT_MOD.has(tk[q])))) q--;   // «завтра не могу, перенеси врача» — приказ
    if (q >= 0 && tk[q] === "не") return false;
    if (tk[v + 1] === "не" && !tk.slice(v).includes("а")) return false;
    if (!inf) return !pre.some(w => w === "если" || w === "чтобы" || w === "ли");
    if (pre.some(w => SET_NEW.test(w) || w === "поставь" || w === "поставьте" || w === "сделай")) return false;
    const mine = pre.includes("я") || pre.includes("тебя"); if (pre.some(w => TALK.test(w) || (ASKED.has(w) && !mine))) return false;
    const k = Math.max(0, pre.findIndex(w => PAST_WANT.has(w)));   // «мама хотела перенести», «он решил» — о ком-то другом
    if (!mine && pre.slice(0, k).some(w => !FILL.has(w) && !REM.test(w) && !DAYW.has(w))) return false;
    return tk.some(w => MODAL.has(w)) || pre.every(w => FILL.has(w) || REM.test(w) || w.length < 3);
  }

  /* Поправка без глагола: слова, которых нет ни во времени, ни среди служебных (их сверят с самим напоминанием), или null — это не поправка
     (как rem_move._say_left) */
  function sayLeft(tk, at, neg, isEv) {
    const has = (w) => tk.includes(w), end = Math.max(...at.map(a => a.j)), t = tk.join(" "), heard = tk.some(w => HEARD.test(w));
    if (heard && !has("не") && !has("ты") && !has("вы") && !tk.some(w => w.startsWith("неправильн"))) return null;   // «понял, завтра» — согласие
    const wrong = neg.size > 0 || heard || tk.some(w => SAY_WRONG.test(w)) || /(?:^| )не (?:на |в )?(?:так|то|туда)(?: |$)/.test(t), sign = wrong || tk.some(w => SAY_SIGN.test(w));
    if (tk[0] === "и" || (tk[0] === "а" && !sign && !has("можно")) || has("назад")) return null;   // «и завтра», «а завтра», «неделю назад»
    if (tk.some((w, i) => w === "не" && ![...neg].some(a => i < a.i && tk.slice(i + 1, a.i).every(x => NEED.has(x)))
      && !/^(?:(?:на |в )?(?:так|то|туда)|(?:пон|усл|рассл)[а-я]*)(?: |$)/.test(tk.slice(i + 1, i + 3).join(" ")))) return null;   // «завтра не надо», «завтра меня не будет»
    const asks = tk.some(w => w.startsWith("напомн"));
    if (!asks && tk.slice(end).some(w => w === "надо" || w === "нужно")) return null;   // «завтра надо» — о жизни
    if (!wrong && at.every(a => a.k === "shift") && !tk.some(isLE)) return null;   // «5 минут», «на неделю»
    if (!sign && !asks && /^(?:со? )?\d{1,2} [а-я]{3,}$/.test(t) && at.every(a => grp(a) === "day")) return null;   // «1 января», «с 8 марта»
    if (/^\d{1,2} дня$/.test(t) || (!sign && !asks && has("сегодня") && at.every(a => grp(a) === "day"))) return null;   // «3 дня», «сегодня 30 декабря»
    const you = heard || tk.some(w => /^(?:неправильн[а-я]*|ошиб[а-я]*|перепутал[аи]?)$/.test(w)), must = /(?:^| )(?:(?:надо|нужно) было|должно быть)(?: |$)/.test(t);
    const ok = (w) => SAY_OK.has(w) || (sign ? SAY_MORE.has(w) : w === "будет" && has("пусть")) || (["мне", "про", "о", "об"].includes(w) && (wrong || asks)) || (w === "а" && has("можно")) || (must && ["было", "должно", "быть"].includes(w))
      || (you && (["ты", "вы", "меня"].includes(w) || HEARD.test(w) || /^(?:(?:по|на|за)?(?:ставил|писал|значил)[аи]?|сделал[аи]?)$/.test(w)));
    const left = tk.filter((w, i) => !at.some(a => a.i <= i && i < a.j) && !ok(w) && !isLE(w) && !SAY_SIGN.test(w) && !REM.test(w) && !(isEv(w) && (wrong || has("это"))));
    // «маме завтра 60», «мама сказала в 9» — о маме; «такое же, как в контуре, в 9» — названо само напоминание
    return !left.length || wrong || (left.filter(w => w.length > 2).length > 1 && !sign) ? left : null;
  }

  /* Просьба перенести -> {words, old, new, alarm, rem, all, verb, …} | null. fresh — только что ставили или переносили: тогда и
     поправка без глагола («нет, лучше в 10», «не в 7, а в 8»). event === false — «событие», «дело» — слова из названия */
  function ask(text, now, fresh, event) {
    const t = norm(text); if (!t || t.length > 300 || HOWTO.test(t + " ")) return null;
    const tk = t.split(" "); let v = tk.findIndex(w => VERB.test(w));
    const isEv = (w) => event !== false && EVENT.test(w), ev = tk.some(isEv);
    if (v < 0 && tk.some(w => SOFT_OBJ.test(w) || isEv(w))) v = tk.findIndex(w => VERB_SOFT.test(w));
    const verb = v >= 0;
    if (verb && !order(tk, v)) return null;
    const at = atoms(tk, now); if (verb && !VERB.test(tk[v]) && !at.length && !tk.some(w => /^(?:врем[а-я]*|дат[ауы])$/.test(w))) return null;   // «поменяй мелодию будильника»
    if (fresh && !verb && !at.length && BARE.test(t)) return { words: [], old: [], new: [], alarm: false, rem: false, event: false, all: false, verb: false, corr: true, loose: true, shift_verb: false, later: false, tk, other: false };
    const inst = tk.includes("вместо") && tk.some(w => /^(?:постав|сдела)(?:ь|й)(?:те)?$/.test(w)); let corr = null;
    if (fresh && !verb && at.length && !inst && tk.length <= 12 && !QUEST.has(tk[0]) && !QUEST.has(tk[tk.length - 1])) {
      const neg = new Set(at.filter(a => { let q = a.i - 1; while (q >= 0 && NEED.has(tk[q])) q--; return q >= 0 && tk[q] === "не"; }));   // «а не в 19:19»
      const left = sayLeft(tk, at, neg, isEv);
      if (left && !tk.some(w => NOT_FIX.has(w) || OTHER.test(w) || ALARM.test(w)) && !at.some(a => a.p === "до") && (neg.size || !tk.some(w => BYE.has(w)))) {
        const old = at.filter(x => neg.has(x) && ["day", "time", "part"].includes(x.k)); let nw = at.filter(x => !neg.has(x));
        for (const x of nw.slice()) if ((["с", "со", "вместо"].includes(x.p) && x.k === "time") || (grp(x) && nw.some(y => y.i > x.i && grp(y) === grp(x)))) nw = nw.filter(y => y !== x);
        return { words: left, old, new: nw, alarm: false, rem: tk.some(w => REM.test(w)), event: ev, all: false, verb: false, corr: true, loose: true, shift_verb: false, later: false, tk, other: false };
      }
    }
    if (!verb) {                                           // поправка: «не в 7, а в 8», «не надо на 13:48 … на 13:10»
      for (let x = 0; x + 1 < at.length; x++) {
        let q = at[x].i - 1; const need = q >= 0 && NEED.has(tk[q]); while (q >= 0 && NEED.has(tk[q])) q--;
        // «мне не нужно к 7 на работу, к 9 пойду» — о жизни; поправка — только о только что поставленном
        if (q >= 0 && tk[q] === "не" && grp(at[x]) && grp(at[x]) === grp(at[x + 1]) && (fresh || !need)) { corr = at[x]; break; }
      }
      if (!corr && !inst) return null;   // «давай до пятницы» — не поправка
    }
    const used = new Set(); at.forEach(a => { for (let i = a.i; i < a.j; i++) used.add(i); });
    const rest = tk.filter((w, i) => !used.has(i) && i !== v && !(verb && VERB.test(w)));
    const words = rest.filter(w => !FILL.has(w) && !isEv(w) && !REM.test(w) && !ALARM.test(w) && !ALL.test(w) && !isLE(w) && w !== "после" && !/^\d+$/.test(w) && w.length > 2);
    if (!verb && !corr && !inst && words.length) return null;   // «лучше в 10 кофе» — не поправка
    let old = [], nw = [];
    if (corr) { old = [corr]; nw = at.filter(x => x !== corr && x.i > corr.i); }
    else {
      if (verb && at.length > 1) at.forEach(x => { if (x.i > 1 && tk[x.i - 1] === "не") x.old = true; });   // «на 11, а не на 9»
      for (const x of at) {
        let mark = x.old || ["с", "со", "вместо"].includes(x.p);
        const later = at.some(y => y.i > x.i && grp(y) === grp(x) && !y.old && y.p !== "вместо");
        if (["с", "со"].includes(x.p) && x.k === "part" && !later) { mark = false; x.p = "в"; }   // «на завтра с утра» — утром
        // «выход на автобус завтра с 14:55 на 14:45» — завтра говорит, какое, а не на когда
        if (x.k === "day" && x.p !== "на" && !later && at.some(y => y.i > x.i && ["с", "со"].includes(y.p) && y.k === "time")) mark = true;
        const before = verb && x.i < v && at.some(y => y.i > v);
        ((mark || later || before) && ["day", "time", "part"].includes(x.k) ? old : nw).push(x);
      }
      if (inst && !(old.length && nw.length)) return null;
      // «напоминание на завтра перенеси» — какое, а не куда
      if (verb && nw.length && nw.every(x => x.i < v && grp(x)) && !words.length && nw[0].i > 0 && (REM.test(tk[nw[0].i - 1]) || isEv(tk[nw[0].i - 1]))) { old = old.concat(nw); nw = []; }
    }
    return { words, old, new: nw, alarm: tk.some(w => ALARM.test(w)), rem: tk.some(w => REM.test(w)), event: ev, all: verb && rest.some(w => ALL.test(w)), verb,
      corr: !!corr || !verb, shift_verb: verb && VERB_SHIFT.test(tk[v]), later: verb && tk[v].startsWith("отлож"), tk, other: tk.some((w, i) => i !== v && OTHER.test(w)) };
  }

  // ---------- какое ----------
  const VERBISH = /(?:ть|ться|ти|чь)$/;
  const key = (w) => (w.length <= 5 && /[аеиоуыэюяйь]$/.test(w) ? w.slice(0, -1) : w);
  const same = (a, b) => key(a) === key(b) || (a.slice(0, 4) === b.slice(0, 4) && Math.min(a.length, b.length) >= 4);
  function sameWord(a, b) {                                // одно слово в разных формах; «звонок» ↔ «позвонить»
    if (same(a, b)) return true;
    const x = a.replace(/^(?:по|за)(?=[а-я]{5})/, ""), y = b.replace(/^(?:по|за)(?=[а-я]{5})/, "");
    return (x !== a || y !== b) && same(x, y);
  }
  const textWords = (s) => String(s || "").toLowerCase().replace(/ё/g, "е").split(/[^a-zа-я0-9]+/).filter(w => w.length > 2 || /^\d+$/.test(w));
  function fit(x, old) {
    const d = x.at, H = d.getHours();
    return old.every(a => {
      if (!grp(a)) return true;                            // «на неделю» — насколько, а не какое
      if (a.k === "day") return +dayOf(d) === +a.d || (!!a.alt && +dayOf(d) === +a.alt);
      if (a.k === "time") return d.getMinutes() === a.m && (H === a.h || (!a.sure && H % 12 === a.h % 12));
      const [lo, hi] = a.r || { 9: [4, 12], 13: [12, 17], 19: [17, 24], 23: [22, 30] }[a.h]; return (lo <= H && H < hi) || (lo <= H + 24 && H + 24 < hi);
    });
  }
  /* -> ["one", x] | ["maybe", x] — похоже, но не все слова сошлись | ["many", [...]] | ["none", []] */
  function pick(q, items, last) {
    // только что поставили будильник, а «будильник» не назвали: «не в 6, а в 7», «перенеси на 7» — о нём
    const own = last ? items.find(x => x.id === last) : null, alarm = own && !q.words.length && !q.alarm && !q.rem && fit(own, q.old) ? !!own.alarm : !!q.alarm;
    let c = items.filter(x => !!x.alarm === alarm);
    if (q.old.length) { c = c.filter(x => fit(x, q.old)); if (!c.length) return ["none", []]; }
    if ((q.new || []).some(a => a.k === "day" || a.days || a.months)) { const o = c.filter(x => !x.repeat); if (o.length) c = o; }   // на другой день — о разовых
    if (!q.words.length) {
      const f = last ? c.find(x => x.id === last) : null; if (f) return ["one", f];
      if (c.length === 1 && (q.rem || q.alarm || q.old.length)) return ["one", c[0]];
      if (c.length === 1 && (q.event || (q.tk || []).some(w => w === "его" || w === "ее"))) return ["maybe", c[0]];   // одно, но давно не говорили: уточнить
      return c.length ? ["many", c] : ["none", []];
    }
    const sc = [];
    for (const x of c) {
      const tw = textWords(x.text), hit = q.words.filter(w => tw.some(y => sameWord(w, y))), s = hit.reduce((n, w) => n + (VERBISH.test(w) ? 1 : 2), 0);
      if (s) sc.push([s, q.words.filter(w => !hit.includes(w) && !VERBISH.test(w)), x]);
    }
    if (!sc.length) return ["none", []];
    const best = Math.max(...sc.map(p => p[0])); let top = sc.filter(p => p[0] === best);
    if (top.length > 1) { const keep = top.filter(p => last && p[2].id === last); if (keep.length !== 1 || !q.corr) return ["many", top.map(p => p[2])]; top = keep; }
    const [, miss, x] = top[0];
    return [!miss.length || (q.old.length && miss.length < q.words.length) ? "one" : "maybe", x];
  }

  // ---------- на когда ----------
  /* -> {at} | {past} | {unit} | null (нового времени нет) */
  function retime(nw, at, now, shiftVerb, near) {
    const lastOf = (f) => nw.slice().reverse().find(f), day = lastOf(a => a.k === "day"), tm = lastOf(a => a.k === "time" || a.k === "part"), sh = lastOf(a => a.k === "shift"), ab = lastOf(a => a.k === "abs");
    if (ab) { const x = new Date(ab.at), s = x.getSeconds(); x.setSeconds(0, 0); return { at: s >= 30 ? addMin(x, 1) : x }; }
    if (tm && tm.bare && shiftVerb && !day && !sh && tm.p === "на" && !tm.m && [5, 10, 15, 20].includes(tm.h)) return { unit: tm.h };
    if (!(day || tm || sh)) return null;
    let base = at;
    if (sh) { const s = sh.sign || 1; base = sh.months ? atTime(months(at, s * sh.months), at.getHours(), at.getMinutes()) : addDays(addMin(at, s * (sh.mins || 0)), s * (sh.days || 0)); }
    const d = day ? day.d : dayOf(base), res = (r) => (r > now ? { at: r } : { past: r });
    if (!tm) return res(atTime(d, base.getHours(), base.getMinutes()));
    const mkT = (h) => atTime(d, h, tm.m || 0), h = tm.h;
    if (tm.k === "part" || tm.sure) {                      // near — «с 00:05 на 23:55»: ближайшее к старому, через полночь — тоже
      let r = mkT(h); if ((tm.mid && day) || (h < 5 && !day && !sh && at.getHours() >= 12)) r = addDays(r, 1);   // «на час ночи», «на полночь» — ночь после этого дня
      if (near && !day && !sh) r = [0, -1, 1].map(i => addDays(r, i)).reduce((a, b) => (Math.abs(b - at) < Math.abs(a - at) ? b : a));
      return res(r);
    }
    const c = h < 12 ? [mkT(h), mkT(h + 12)] : [mkT(h)]; let ok = c.filter(x => x > now && +x !== +at); if (!ok.length) ok = c.filter(x => x > now);
    if (!ok.length) return { past: c[c.length - 1] };
    if (day && h >= 7 && ok.includes(c[0])) return { at: c[0] };   // «на завтра на 9» — утра
    const far = (x) => Math.abs(x.getHours() * 60 + x.getMinutes() - at.getHours() * 60 - at.getMinutes()) + (x.getHours() < 7 && at.getHours() >= 7 ? 480 : 0) + (x.getHours() < 7 ? 0.5 : 0);
    return { at: ok.reduce((a, b) => (far(b) < far(a) ? b : a)) };   // ближе к прежнему часу; ночь — только если и было ночью
  }

  // ---------- целиком ----------
  const qt = (s) => { s = String(s || "").trim(); return "«" + (s.length <= 60 ? s : s.slice(0, 58).replace(/\s+\S*$/, "") + "…") + "»"; };
  const cap = (s) => s.slice(0, 1).toUpperCase() + s.slice(1), byAt = (c) => c.slice().sort((a, b) => a.at - b.at);
  const GEN = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"];
  function go(q, x, nw, now, human) {                      // напоминание выбрано: перенести, спросить, на когда, или честно — так и стоит
    const r = retime(nw, x.at, now, q.shift_verb, (q.old || []).some(a => a.k === "time" && ["с", "со"].includes(a.p)));
    if (!r) return { op: "ask", say: `На когда перенести ${qt(x.text)}? Сейчас стоит ${human(x.at)}.`, wait: { k: "when", id: x.id, new: [] } };
    if (r.unit) return { op: "ask", say: `На ${r.unit} минут позже или на ${r.unit}:00?`, wait: { k: "unit", id: x.id, n: r.unit } };
    if (x.repeat) {
      if (nw.some(a => a.k === "day" || a.days || a.months)) return null;   // повтор на другой день: этот раз или все? — с моделью
      const w = r.at || r.past, hm = `${w.getHours()}:${pad(w.getMinutes())}`;
      if (+dayOf(w) !== +dayOf(x.at) && nw.some(a => a.k === "shift") && !(x.repeat === "daily" || (x.repeat && x.repeat.kind === "daily"))) return null;   // через полночь: сменился бы и день недели
      // «отложи таблетки на полчаса» — разово или насовсем? Расписание молча не меняем
      if (q.later) return { op: "ask", say: `${qt(x.text)} повторяется. Поменять время на ${hm} для всех раз?`, wait: { k: "series", id: x.id, h: w.getHours(), m: w.getMinutes() } };
      return { op: "series", id: x.id, h: w.getHours(), m: w.getMinutes(), was: x.at };
    }
    if (r.past) {
      const p = r.past, hm = `${p.getHours()}:${pad(p.getMinutes())}`;
      if (!nw.some(a => a.k === "day") && nw.some(a => a.k === "time" || a.k === "part") && dayOf(p) <= dayOf(now)) {
        return { op: "ask", say: `Сегодня ${hm} уже прошло. Поставить ${qt(x.text)} на завтра, ${hm}?`, wait: { k: "yes", id: x.id, at: atTime(addDays(dayOf(now), 1), p.getHours(), p.getMinutes()) } };
      }
      return { op: "ask", say: `${cap(human(p))} — это время уже прошло. На когда перенести ${qt(x.text)}?`, wait: { k: "when", id: x.id, new: nw.filter(a => a.k === "day" && a.d >= dayOf(now)) } };
    }
    if (r.at - now > 200 * 864e5 && r.at.getFullYear() !== now.getFullYear() && !nw.some(a => a.y)) {
      return { op: "ask", say: `Ближайшее ${r.at.getDate()} ${GEN[r.at.getMonth()]} — уже в ${r.at.getFullYear()} году. Перенести ${qt(x.text)} туда?`, wait: { k: "yes", id: x.id, at: r.at } };
    }
    if (+r.at === +x.at) return { op: "ask", say: `${qt(x.text)} и так стоит ${human(x.at)}. На когда перенести?`, wait: { k: "when", id: x.id, new: [] } };
    return { op: "move", id: x.id, at: r.at, was: x.at };
  }
  function which(q, c, human, head) {
    c = byAt(c).slice(0, 12);
    return { op: "ask", say: `${head} ${c.slice(0, 4).map((x, i) => `${i + 1}) ${qt(x.text)} — ${human(x.at)}`).join("; ")}${c.length > 4 ? `; и ещё ${c.length - 4}` : ""}.`, wait: { k: "which", ids: c.map(x => x.id), new: q.new, shift_verb: q.shift_verb } };
  }
  /* Главный вход — см. core/rem_move.py plan(): {op: "move" | "all" | "series" | "ask" | "say", …} | null */
  function plan(text, items, now, human, last, wait, fresh) {
    now = now || new Date();
    if (wait) { const r = answer(text, items, now, human, wait); if (r) return r; }
    const titles = [].concat(...items.map(x => textWords(x.text))), q = ask(text, now, fresh === undefined ? !!last : fresh, !titles.some(w => EVENT.test(w))); if (!q) return null;
    const sure = q.rem || q.alarm;
    if (q.other && !titles.some(w => OTHER.test(w))) return null;   // «перенеси … и напиши Ане» — две просьбы
    if (q.all && !q.words.length) {
      const c = items.filter(x => !x.repeat && !!x.alarm === q.alarm && fit(x, q.old));
      if (!c.length || (!sure && !last) || !q.new.length || q.new.some(a => ["time", "part", "abs"].includes(a.k))) return null;
      const mv = c.map(x => [x, retime(q.new, x.at, now)]).filter(([x, r]) => r && r.at && +r.at !== +x.at).map(([x, r]) => ({ id: x.id, at: r.at, was: x.at }));
      return mv.length ? { op: "all", moves: mv } : null;
    }
    if (!q.new.length && q.tk.some(w => /^(?:телефон|компьютер|планшет|календар|устройств|ноутбук)/.test(w))) return null;   // «перенеси напоминания на телефон»
    let [kind, got] = pick(q, items, last);
    if (q.loose) {
      const mine = items.find(x => x.id === last);
      if (!q.new.length && q.old.length && mine && !fit(mine, q.old)) return null;   // «не завтра», а стоит на сегодня — не о нём
      const own = mine ? String(mine.text).toLowerCase().replace(/ё/g, "е").split(/[^a-zа-я0-9]+/) : [];
      if (q.words.length && mine && !q.words.every(w => own.includes(w) || textWords(mine.text).some(y => sameWord(w, y)))) return null;   // сказано ещё о чём-то — не поправка
      if (q.words.length || (kind !== "one" && kind !== "many")) [kind, got] = mine ? ["one", mine] : ["none", []];   // старое время назвали неточно — речь всё равно о нём
      const r = kind === "one" ? retime(q.new, got.at, now) : null;
      if (r && r.at && +r.at === +got.at) return { op: "say", say: `Да, ${qt(got.text)} — ${human(got.at)}.` };
    }
    const guard = q.tk.filter(w => GUARD.test(w));
    // «событие» без своих слов — о напоминании; «отложи это дело», «задачу» без времени — о чём угодно
    const ev = q.event && !q.words.length && (q.new.length > 0 || q.tk.some(w => /^(?:событ|меропр)/.test(w)));
    if (guard.length && !sure) { const tw = kind === "one" || kind === "maybe" ? textWords(got.text) : []; if (!guard.some(w => tw.some(y => sameWord(w, y)))) return null; }
    if (q.corr && kind !== "one" && !(q.loose && kind === "many")) return null;
    if (kind === "one") return !q.new.length && !sure && !ev && !q.words.length && !q.loose && !(fresh && got.id === last) ? null : go(q, got, q.new, now, human);
    if (kind === "maybe") {
      if (!sure && !ev && !q.new.length) return null;
      const r = go(q, got, q.new, now, human); if (!r || !["move", "series"].includes(r.op)) return r;
      return { op: "ask", say: `Есть ${qt(got.text)} — ${human(got.at)}. Это перенести: ${r.op === "move" ? human(r.at) : `${r.h}:${pad(r.m)}`}?`, wait: { k: "which", ids: [got.id], new: q.new, shift_verb: q.shift_verb } };
    }
    if (kind === "many") {
      if (!sure && !ev && !q.loose && !q.words.length && !(q.new.length && got.length <= 4 && q.tk.some(w => w === "его" || w === "ее"))) return null;
      return which(q, got, human, "Какое перенести?");
    }
    if (!sure) return null;
    const pool = items.filter(x => !!x.alarm === q.alarm);
    if (!pool.length) return { op: "say", say: `${q.alarm ? "Будильников" : "Напоминаний"} сейчас нет — переносить нечего.` };
    return which(q, pool, human, "Не нашёл такого. Какое перенести?");
  }
  /* Ответ на вопрос этого слоя — целиком ответ: после номера, слов напоминания, времени и служебных слов ничего не остаётся.
     «Вторая мировая», «включи второе радио», «что у меня завтра» — не ответ: null (вопрос снят, фраза идёт обычным путём) */
  /* Новая просьба, пока висит вопрос: «напомни завтра в 10…», «поставь будильник на 7» — не ответ */
  function otherAsk(tk, wait, about) {
    if (tk.some(w => SET_NEW.test(w))) return true;
    if (tk.some(w => ALARM.test(w)) && !about.some(x => x.alarm)) return true;   // спрашивали о напоминании, назвали будильник
    if (!tk.some(w => PUT.test(w))) return false;
    return tk.some(w => /^(?:таймер|нов(?:ое|ый)$)/.test(w)) || (wait.k === "which" && tk.some(w => REM.test(w)));
  }
  /* «Оплати», «позвоню» при «Оплатить…», «Позвонить…» — приказ или рассказ, а не название напоминания */
  function deed(w, items) {
    if (!/(?:[иьй]|[ьй]те|ите|[^и]ю)$/.test(w) || /(?:ть|чь|[сзй]ти)$/.test(w)) return false;
    const ys = items.flatMap(x => textWords(x.text).filter(y => sameWord(w, y))); return ys.length > 0 && ys.every(y => VERBISH.test(y));
  }
  function answer(text, items, now, human, wait) {
    const t = norm(text), tk = t ? t.split(" ") : [], by = (id) => items.find(x => x.id === id);
    if (NO.test(t.replace(/^(?:ой|ну|а)\s+/, ""))) return { op: "say", say: "Хорошо, ничего не меняю." };
    if (otherAsk(tk, wait, [wait.id].concat(wait.ids || []).map(by).filter(Boolean))) return null;
    const lead = tk.find(w => w !== "а" && w !== "и" && w !== "ну") || "";
    if (!tk.length || tk.length > 12 || QUEST.has(lead) || (tk.some(w => OTHER.test(w) || w === "не" || w === "ли" || w === "если") && lead !== "то")) return null;
    let at = atoms(tk, now); const used = new Set(); at.forEach(a => { for (let i = a.i; i < a.j; i++) used.add(i); });
    let nth = []; tk.forEach(w => NTH.forEach((rx, i) => { if (rx.test(w)) nth.push(i); }));
    let rest = tk.filter((w, i) => !used.has(i) && !FILL.has(w) && !REM.test(w) && !ALARM.test(w) && !VERB.test(w) && !NTH.some(rx => rx.test(w)) && !w.startsWith("последн") && !ALL.test(w) && !YES.test(w));
    if (rest.some(w => w.length > 5 && /[аеиоуыюя](?:л[аои]?|лся|лась|лись)$/.test(w))) return null;   // «мама звонила» — рассказ
    const yes = YES.test(tk[0]) && !rest.length && !at.length && !nth.length, q = { shift_verb: false }, x = by(wait.id);
    if (wait.k === "yes" || wait.k === "series") {
      if (x && yes) return wait.k === "yes" ? { op: "move", id: x.id, at: wait.at, was: x.at } : { op: "series", id: x.id, h: wait.h, m: wait.m, was: x.at };
      return x && at.length && !rest.length ? go(q, x, at, now, human) : null;
    }
    if (wait.k === "when") {
      if (!x || !at.length || (rest.length && !rest.every(w => textWords(x.text).some(y => sameWord(w, y))))) return null;
      return go(q, x, at.some(a => a.k === "day") ? at : (wait.new || []).concat(at), now, human);
    }
    if (wait.k === "unit") {
      if (!x || (rest.length && !rest.some(w => w.startsWith("минут")))) return null;
      if (tk.some(w => /^минут/.test(w))) return { op: "move", id: x.id, at: addMin(x.at, wait.n), was: x.at };
      return tk.some(w => /^час/.test(w)) || at.length ? go(q, x, at.length ? at : [{ i: 0, j: 1, p: "в", k: "time", h: wait.n, m: 0, sure: wait.n >= 12 }], now, human) : null;
    }
    const c = (wait.ids || []).map(by).filter(Boolean); if (!c.length) return null;
    let shown = c.slice(0, 4), got; const all = tk.some(w => ALL.test(w));
    if (!nth.length && tk.length <= 2 && /^[1-4]$/.test(tk[tk.length - 1])) { nth = [+tk[tk.length - 1] - 1]; at = []; rest = []; }
    if (all && !rest.length && !nth.length) { nth = c.map((_, i) => i); shown = c; }
    if (nth.length) { const u = [...new Set(nth)]; got = u.filter(i => i < shown.length).map(i => shown[i]); if (rest.length || got.length !== u.length) return null; }
    else if (tk.some(w => w.startsWith("последн")) && !rest.length) got = [shown[shown.length - 1]];
    else if (c.length === 1 && yes) got = c;
    else {
      const words = rest.filter(w => w.length > 2); if ((!words.length && !at.length) || words.length !== rest.length || (!at.length && lead.startsWith("котор"))) return null;   // «который врач» — вопрос
      if (words.some(w => deed(w, c))) return null;         // «оплати квартиру» — просьба, а не «какое»
      let [k, g] = words.length ? pick({ alarm: !!c[0].alarm, old: [], words, rem: true, corr: false }, c) : ["many", c];
      if (k === "maybe" || k === "none") return null;       // не все слова — о напоминании: это другая фраза
      if (k === "one") g = [g];
      const plain = at.length && !tk.some(w => PUT.test(w)) && at.every(a => ["day", "time", "part"].includes(a.k)), old = plain ? g.filter(y => fit(y, at)) : [];
      if (old.length === 1) { got = old; at = []; }          // «то, что завтра в 9» — какое
      else if (g.length === 1) got = g; else return null;
    }
    const nw = at.some(a => a.k === "day") ? at : (wait.new || []).concat(at);   // «второе на субботу в 11» — и на когда
    const rs = got.map(y => go({ shift_verb: wait.shift_verb }, y, nw, now, human));
    return rs.length === 1 ? rs[0] : rs.length && rs.every(r => r && r.op === "move") ? { op: "all", moves: rs } : null;
  }
  /* последнее, что сказала программа, — о поставленном или перенесённом, а не вопрос о другом? */
  const about = (said) => { const s = String(said || "").trim(); return !s || (/напомн|напомин|перен[её]с|постав|(?:^|\s)стоит|будильник|теперь|вернул/i.test(s) && !s.endsWith("?")); };
  /* Новое время словами от модели — относительно этого напоминания x (как core/rem_move.by_when): {at} | {h, m} | {err} | null */
  const REPEAT = /кажд|ежедн|еженед|ежемес|по\s+(?:будн|выходн|утр|вечер|понед|вторн|сред|четв|пятн|субб|воскр)/;
  function byWhen(when, x, now) {
    now = now || new Date(); const s = String(when || "").trim(), m = /^(20\d\d)-(\d\d)-(\d\d)(?:(?:T|\s+(?:в\s+)?)(\d\d?):(\d\d)(?::\d\d)?.*)?$/.exec(s); let nw, day;
    if (m) {
      const d = mk(+m[1], +m[2], +m[3]); if (!d) return null;
      const r = m[4] ? atTime(d, +m[4], +m[5]) : atTime(d, x.at.getHours(), x.at.getMinutes()); nw = r > now ? { at: r } : { past: r }; day = true;
    } else {
      const t = norm(s); if (!t || REPEAT.test(t)) return null;
      const src = t.split(" "), tk = [], BARE = { "пятница": "пятницу", "суббота": "субботу", "среда": "среду" };   // модель пишет без предлогов: «пятница 10:00», «25-го в 10», «10»
      src.forEach((w, i) => {
        w = BARE[w] || w; const prev = tk[tk.length - 1] || "", dom_ = /^\d{1,2}-?(?:го|е)$/.test(w);
        if (!PREP.has(prev) && ((wd(w) !== null && !/^(?:следующ|будущ|ближайш|эт)/.test(prev)) || dom_ || (i === 0 && /^\d{1,2}$/.test(w) && !mon(src[1] || "")))) tk.push(dom_ ? "на" : "в");
        tk.push(w);
      });
      const a = atoms(tk, now), used = new Set(); a.forEach(y => { for (let i = y.i; i < y.j; i++) used.add(i); });
      if (!a.length || tk.some((w, i) => !used.has(i) && !["на", "в", "к", "и", "это", "время", "утра", "дня", "вечера", "ровно", "года", "числа"].includes(w))) return null;   // поняли не всё — не гадаем
      a.forEach(y => { if (y.k === "time" && new RegExp("(?:^|[^\\d])0?" + y.h + ":\\d\\d").test(t)) y.sure = true; });   // «10:00» от модели — буквально
      nw = retime(a, x.at, now); day = a.some(y => y.k === "day" || y.days || y.months);
    }
    if (!nw || nw.unit) return null;
    if (x.repeat) { const w = nw.at || nw.past; return day ? { err: "repeat" } : { h: w.getHours(), m: w.getMinutes() }; }
    return nw.at ? { at: nw.at } : { err: "past", at: nw.past };
  }
  const back = (text) => BACK.test(norm(text));            // «верни», «верни как было», «отмени перенос» — сразу после переноса
  const movedSay = (text, was, at, human) => `Перенёс ${qt(text)}: было ${human(was)}, стало ${human(at)}.`;

  const api = { plan, ask, atoms, norm, retime, pick, back, movedSay, byWhen, about };
  if (typeof window !== "undefined") window.DewiarRemMove = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
