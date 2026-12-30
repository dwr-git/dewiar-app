"""Перенос напоминаний — один слой на компьютер и телефон (rem_move.py ↔ android/assets/www/remmove.js).

22.12, владелец: «когда нужно перенести на другое время или число — Лира почти всегда творит просто хаос». На компьютере перенос
понимали четыре набора образцов, на телефоне — один узкий («перенеси X на 19:00» в начале фразы), остальное уходило модели, а у
неё на телефоне не было и самого действия: она снимала напоминание и ставила заново — с другим временем, текстом или дважды.

Здесь — только понимание, без хранилища: просьба → какие слова о ней, какое время старое, какое новое → какое напоминание → во
сколько. Что неясно — вопрос человеку («Какое?», «На когда?»), а не догадка; ответ на вопрос разбирает тот же слой. Не про
напоминания — None (решает модель). Хозяин (acts_quick на компьютере, 11-commands.js на телефоне) записывает, перечитывает и
говорит, что стало. Фразы — классами: tests/rem_move1222_test.py, один набор на обе платформы.
"""
import re
from datetime import datetime, timedelta

from when import MONTHS, WEEKDAYS, _num_words, halves, word_day

L = "а-я"
VERB = re.compile(r"(?:перенес(?:и|ите|ти|ем|ешь|ете)|переноси(?:те|ть|м)?|(?:пере|по|с|ото)двин(?:ь|ьте|уть|ем|ешь|ете)|перемест(?:и|ите|ить|им|ишь)|"
                  r"отлож(?:и|ите|ить|им|ишь)|перестав(?:ь|ьте|ить|им|ишь)|переназнач(?:ь|ьте|ить|им))")
VERB_SHIFT = re.compile(r"(?:пере|по|с|ото)двин|отлож")               # «сдвинь на 2 часа», «отложи на 10» — насколько, а не на когда
VERB_INF = re.compile(r".*(?:ть|ти)")                                 # «перенести» — просьба только при «надо / можешь / давай…» (order)
VERB_SOFT = re.compile(r"(?:поменя(?:й|йте|ть|ем|ешь)|измен(?:и|ите|ить|им|ишь)|смен(?:и|ите|ить|им|ишь)|поправ(?:ь|ьте|ить)|исправ(?:ь|ьте|ить))")
SOFT_OBJ = re.compile(r"(?:врем[а-я]*|дат[ауы]|напоминани[а-я]*|будильник[а-я]*)")
REM = re.compile(r"напоминан[а-я]*|напоминалк[а-я]*|напоминани[а-я]*")
# «перенеси событие на 21:00» — так тоже зовут напоминание (№1631); если так названо само дело («Важное событие») — это его слово
EVENT = re.compile(r"событи[еяюй]|мероприяти[еяюй]|дел[оу]|задач[уи]")
ALARM = re.compile(r"будильник[а-я]*")
PREP = {"на", "в", "во", "к", "ко", "с", "со", "до", "вместо"}
LATER, EARLIER = {"позже", "попозже", "позднее", "вперед", "дальше"}, {"раньше", "пораньше", "назад"}
PARTS = {"утро": 9, "утром": 9, "утра": 9, "утру": 9, "вечер": 19, "вечером": 19, "вечера": 19, "вечеру": 19, "днем": 13, "дня": 13,
         "ночь": 23, "ночью": 23, "ночи": 23}
ADJ_DAY = {"сегодняшн": "сегодня", "завтрашн": "завтра", "послезавтрашн": "послезавтра"}
ADJ_PART = {"утренн": (4, 12), "дневн": (12, 17), "вечерн": (17, 24), "ночн": (22, 30)}
HALF = {"первого": 1, "второго": 2, "третьего": 3, "четвертого": 4, "пятого": 5, "шестого": 6, "седьмого": 7, "восьмого": 8, "девятого": 9,
        "десятого": 10, "одиннадцатого": 11, "двенадцатого": 12}
ORD = {"перв": 1, "втор": 2, "трет": 3, "четверт": 4, "пят": 5, "шест": 6, "седьм": 7, "восьм": 8, "девят": 9, "десят": 10, "одиннадцат": 11,
       "двенадцат": 12, "тринадцат": 13, "четырнадцат": 14, "пятнадцат": 15, "шестнадцат": 16, "семнадцат": 17, "восемнадцат": 18,
       "девятнадцат": 19, "двадцат": 20, "тридцат": 30}
HOUR_W = {"часу": 1, "двум": 2, "двух": 2, "трем": 3, "трех": 3, "четырем": 4, "четырех": 4, "пяти": 5, "шести": 6, "семи": 7, "восьми": 8,
          "девяти": 9, "десяти": 10, "одиннадцати": 11, "двенадцати": 12, "полудню": 12, "полудня": 12}
# число — не час: «на 7 человек», «за 5 рублей», «на 2 этаж»
NOT_HOUR = re.compile(r"(?:человек|чел|раз[а]?|штук[иу]?|шт|руб|долл|евро|процент|килограмм|кг|лет|год|этаж|км|километр|литр|грамм|метр|страниц|"
                      r"билет|мест|порци|градус|копе|тысяч|пункт|вариант|корпус|квартир|кабинет|подъезд|размер|номер|серия|сери|глав)")
FILL = {"нет", "ой", "стоп", "а", "и", "ну", "так", "вот", "же", "ведь", "уж", "давай", "давайте", "лучше", "пожалуйста", "плиз", "мне", "меня",
        "мое", "мой", "мою", "мои", "у", "нас", "там", "тут", "это", "этот", "эту", "эти", "этого", "этой", "этим", "того", "той", "его", "ее", "их", "то", "тот", "ту", "про", "о", "об",
        "можно", "нужно", "надо", "хочу", "хотел", "хотела", "могу", "бы", "можешь", "можете", "сможешь", "мог", "могла", "денек", "лирочка", "лир", "ты", "вы", "я", "слушай",
        "тогда", "теперь", "сейчас", "обратно", "просто", "еще", "все-таки", "всетаки", "таки", "которое", "который", "которая", "котором",
        "которые", "было", "был", "была", "стоит", "стояло", "стоял", "стояла", "поставил", "поставила", "поставлено", "назначено", "оставлял", "оставляла",
        "напомни", "напомнить", "поставь", "ставь", "ставьте", "сделай", "пусть", "будет", "время", "времени", "дату", "дата", "день", "час", "часа", "часов", "вместо", "только", "что",
        "попросил", "просил", "просила", "попросила", "ли", "если", "не", "сразу", "прошу", "точнее", "вернее", "хорошо", "ладно", "спасибо",
        "на", "в", "во", "к", "ко", "с", "со", "до", "за", "по", "из", "для", "от", "есть", "одно", "мое", "свое", "как", "зачем", "поставили", "погоди",
        "извини", "прости", "ошиблась", "ошибся", "ошибка", "ничего", "больше", "трогай", "должно", "должен", "должна", "быть", "решила", "решил",
        "придется", "получится", "получается", "успеваю", "успею", "попозже", "вообще", "короче", "числа", "число", "году", "года", "ка", "весь", "последнее"}
GUARD = re.compile(r"(?:папк|файл|документ|календар|письм|сообщени|заметк|фото|картинк|расход|трат[уыа]|доход|деньг|таблиц|строк|списо?к|карточк|"
                   r"экран|окн[оа]|виджет|запят|слов[оа]|абзац|слайд|курсор)")
OTHER = re.compile(r"(?:напиши|отправь|позвони|набери|удали|запиши|добавь|скажи|купи|включи|выключи|открой|найди|покажи|создай|сотри|убери|отмени|прочитай|расскажи)(?:те)?")
NEED = {"надо", "нужно", "ставь", "ставьте", "мне"}
MARK = {"нет", "лучше", "давай", "давайте", "ой", "точнее", "вернее", "стоп", "все-таки", "извини", "прости", "погоди", "тогда"}
MODAL = {"можешь", "можете", "сможешь", "сможете", "можно", "надо", "нужно", "хочу", "хотел", "хотела", "хотелось", "давай", "давайте", "придется", "пора", "прошу",
         "попрошу", "просил", "просила", "попросил", "попросила", "мог", "могла", "решил", "решила", "необходимо", "стоило", "лучше", "пожалуйста", "нужен", "нужна", "бы"}
# чужие слова, сомнение, условие — рассказ, а не приказ: «заказчик попросил перенести», «стоит ли переносить», «если перенесу»
TALK = re.compile(r"(?:ли|если|чтобы|стоит|нельзя|незачем|зря|почему|зачем|сказал[аи]?|говорит|говорят|предложил[аи]?|предлагает|предлагают|просит|просят|просили|попросили|"
                  r"хочет|хотят|решили|думаю|думал[аи]?|вдруг|может|возможно|перенесли|перенес[ла]?|получилось|успел[аи]?)")
SET_NEW = re.compile(r"(?:напомни|напомните|напоминай|запиши|запишите|добавь|добавьте|создай|заведи|запланируй|разбуди|разбудите)")
PUT = re.compile(r"(?:по)?ставь(?:те)?|сделай(?:те)?|включи(?:те)?|установи(?:те)?")
PAST_WANT = {"хотел", "хотела", "решил", "решила", "мог", "могла"}
QUEST = {"что", "кто", "где", "когда", "куда", "откуда", "как", "какой", "какая", "какое", "какие", "почему", "зачем", "сколько", "чей", "чья", "чье"}
HOWTO = re.compile(r"^(?:(?:а|и|ну|подскажи|скажи)\s+)*(?:как|где|зачем|почему|кто|умеешь|что\s+(?:будет|если))\s")
YES = re.compile(r"(?:да|ага|угу|давай|конечно|хорошо|ладно|ок|окей|верно|именно|точно|это|его|ее|перенеси|переноси|поставь|ставь)")
NO = re.compile(r"(?:нет|не\s+надо|не\s+нужно|не\s+это|не\s+то|никакое|ничего|никакой|отмена|отбой|передумал[аи]?|стоп|забудь|неважно)")
NTH = [r"перв(?:ое|ый|ую|ая)", r"втор(?:ое|ой|ую|ая)", r"треть(?:е|ю|я|ий)", r"четверт(?:ое|ый|ую|ая)"]
ALL = re.compile(r"(?:все|оба|обе)")


# №1631 (30.12, владелец: «ломается на простейшем»): поправляют почти всегда без глагола — «через полтора часа, а не в 19:19», «я же сказал в 9»,
# «неправильно, завтра». Только что поставили или перенесли (fresh), во фразе время и ничего нового — это поправка. Не список фраз, а наоборот:
# лишнее, незнакомое слово («…встреча», «к 9 на работу») — уже другое дело, решают дальше.
# Слова — своим коротким списком, а не FILL: тот писался для фраз с «перенеси», и «завтра меня не будет», «в 10 у мамы» двигали напоминание (ревью 1.4.6).
SAY_OK = {"пожалуйста", "плиз", "это", "его", "ее", "на", "в", "во", "к", "ко", "напомни", "напомните", "напомнить", "поставь", "поставьте", "ставь", "сделай",
          "сделайте", "пусть", "можно", "надо", "нужно", "ну", "вот", "лирочка"}           # можно и без знака поправки
SAY_MORE = {"я", "же", "виду", "что", "а", "да", "не", "так", "то", "туда", "время", "только", "именно", "точно", "вообще-то", "тогда", "все-таки", "уж", "ведь",
            "хотя", "про", "чуть", "извини", "прости", "погоди", "будет", "и"}                            # вместе со знаком
HEARD = re.compile(r"понял[аи]?|услышал[аи]?|расслышал[аи]?")   # «не понял», «ты не так услышала» — знак; «понял, завтра» — согласие
SAY_SIGN = re.compile(r"нет|неа|блин|ой|стоп|стой(?:те)?|лучше|давай(?:те)?|точнее|вернее|сказала?|говор(?:ила?|ю)|просила?|имела?|имею|имелось|"
                      r"исправ(?:ь|ьте|ить)|поправ(?:ь|ьте|ить)|поменя(?:й|йте|ть)|измени(?:те|ть)?|смени(?:те|ть)?|неточно|неправильн[а-я]*|неверн[а-я]*|"
                      r"ошиб[а-я]*|перепутал[аи]?")
SAY_WRONG = re.compile(r"нет|неа|блин|ой|неточно|неправильн[а-я]*|неверн[а-я]*|ошиб[а-я]*|перепутал[аи]?")   # знак твёрдый: «не то сделала»
# только что поставленное — «попозже», «не то время»: на когда — спросим
BARE = re.compile(r"(?:(?:нет|ой|а|ну|да|лучше|давай|давайте|можно|нужно|надо|сделай|поставь|пожалуйста|это|хочу|чуть|немного|пусть|будет|мне|стоп)\s+)*(?:(?:по)?(?:позже|раньше|позднее)|(?:не\s+(?:(?:на|в)\s+)?то|неправильн[а-я]+|неверн[а-я]+|друг[а-я]+)\s+время|время\s+(?:не\s+то|неправильн[а-я]+|неверн[а-я]+|друг[а-я]+))")
NOT_FIX = {"тоже", "также", "еще", "сейчас", "если", "ли", "пока", "кстати"}          # «и завтра тоже», «напомни ещё в 10» — второе, а не поправка
BYE = {"спасибо", "хорошо", "ладно", "отлично", "ок", "окей", "супер", "понятно"}   # «спасибо, до завтра», «хорошо, завтра» — согласие


def norm(text):
    t = " " + halves(str(text or "").lower().replace("ё", "е"), r"(?:(?:через|на|за|не|а)\s+)?") + " "
    t = re.sub(r"(\d{1,2})\s*[-–]\s*([0-5]\d)(?=[\s.,!?])(?!\s*(?:числ|" + "|".join(MONTHS) + "))", r"\1:\2", t)
    t = re.sub(r"[,!?;«»\"()„“]|\s[—–-]\s|[.:](?!\d)|(?<!\d)[.:]", " ", t)
    t = re.sub(r"(?<=[" + L + r"])-ка(?=\s)", "", t)
    t = re.sub(r"^(?:(?:слушай|эй)\s+)?(?:лира|лера|ева|патрик|джарвис)\s+", "", re.sub(r"\s+", " ", t).strip())
    tk = _num_words(t).split()
    out = []                                              # «двадцать третье января», «пятого числа» — цифрами
    for i, w in enumerate(tk):
        o = re.fullmatch(r"(" + "|".join(ORD) + r")(?:ь?его|ь?е|ого|ое|ь?ему|ому)", w)
        nx = tk[i + 1] if i + 1 < len(tk) else ""
        if o and (nx.startswith("числ") or _mon(nx)):
            n = ORD[o.group(1)]
            if out and out[-1] in ("20", "30") and n < 10:
                n += int(out.pop())
            w = str(n)
        out.append(w)
    return " ".join(out)


def _wd(w):
    if not re.fullmatch(r"понедельник[а-я]?|вторник[а-я]?|сред[ауые]|четверг[а-я]?|пятниц[ауые]|суббот[ауые]|воскресень[еюя]", w):
        return None
    return next((i for p, i in WEEKDAYS if w.startswith(p)), None)


def _mon(w):
    if re.fullmatch(r"ма[йяюе]", w):
        return 5
    return next((n for k, n in MONTHS.items() if k != "ма" and w.startswith(k)), None)


def _date(y, m, d):
    try:
        return datetime(y, m, d).date()
    except ValueError:
        return None


def _future(m, d, today):                                 # «5 января» в декабре — следующий год
    x = _date(today.year, m, d)
    return _date(today.year + 1, m, d) if x and x < today else x


def _dom(d, today):                                       # «23 числа» — ближайшее такое
    y, m = today.year, today.month
    for _ in range(4):
        x = _date(y, m, d)
        if x and x >= today:
            return x
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return None


def _num(w):
    return int(w) if re.fullmatch(r"\d{1,3}", w or "") else {"пару": 2, "несколько": 3, "полтора": 1.5, "один": 1, "одну": 1, "одного": 1}.get(w)


def _hour(w):
    return int(w) if re.fullmatch(r"\d{1,2}", w or "") and int(w) < 24 else HOUR_W.get(w)


def _part(h, w):                                          # «9 вечера», «2 дня», «12 ночи»
    if w.startswith("вечер") or w.startswith("дн"):
        return h + 12 if h < (12 if w.startswith("вечер") else 8) else h
    if w.startswith("ноч"):
        return 0 if h == 12 else h + 12 if 6 <= h < 12 else h
    return h


def atoms(tk, now):
    """Все указания времени во фразе: [{"i","j" (слова), "p" (предлог), "k": day | time | shift | abs | part, …}] по порядку."""
    out, i, n, today = [], 0, len(tk), now.date()
    vb = next((k for k, w in enumerate(tk) if VERB.fullmatch(w)), -1)
    g = lambda k: tk[k] if 0 <= k < n else ""             # noqa: E731

    def put(i0, j, p, k, **kw):
        out.append(dict({"i": i0, "j": j, "p": p, "k": k}, **kw))
        return j

    def direction(j, i0):                                 # «на час позже» / «позже на час» -> (знак или 0, конец)
        if g(j) in LATER | EARLIER:
            return (1 if g(j) in LATER else -1), j + 1
        if i0 > 0 and g(i0 - 1) in LATER | EARLIER:
            return (1 if g(i0 - 1) in LATER else -1), j
        return 0, j

    while i < n:
        i0, p, k = i, "", i
        if g(i) in PREP and i + 1 < n:
            p, k = g(i), i + 1
        w, nx = g(k), g(k + 1)
        # --- прилагательные: «завтрашнее», «вечернее» — о старом времени
        adj = next((v for s, v in ADJ_DAY.items() if w.startswith(s)), None)
        if adj:
            i = put(i0, k + 1, p, "day", d=word_day(adj, now), old=True)
            continue
        adj = next((v for s, v in ADJ_PART.items() if w.startswith(s)), None)
        if adj:
            i = put(i0, k + 1, p, "part", r=adj, old=True)
            continue
        # --- день
        if w in ("сегодня", "завтра", "послезавтра"):
            i = put(i0, k + 1, p, "day", d=word_day(w, now))
            continue
        mod = re.match(r"(следующ|будущ|ближайш|эт[оуаи])", w)
        wk = _wd(nx) if mod else _wd(w) if p else None
        if wk is not None:
            delta = (wk - today.weekday()) % 7
            j, d = k + (2 if mod else 1), today + timedelta(days=delta or 7)      # «на вторник» во вторник — через неделю (сегодня — «на сегодня»)
            if mod and mod.group(1) in ("следующ", "будущ"):
                d = today + timedelta(days=7 - today.weekday() + wk)              # «следующая среда» — среда следующей недели
            nw = j + 1 if g(j) == "на" else j              # «в пятницу на следующей неделе», «на пятницу следующей недели»
            if g(nw).startswith("следующ") and g(nw + 1).startswith("недел"):
                d, j = today + timedelta(days=7 - today.weekday() + wk), nw + 2
            i = put(i0, j, p, "day", d=d, **({"alt": today} if delta == 0 and not mod else {}))
            continue
        if mod and mod.group(1) in ("следующ", "будущ") and re.match(r"недел|месяц", nx):
            j, wk = k + 2, (_wd(g(k + 3)) if g(k + 2) in ("в", "во", "на") else None)
            if wk is not None and nx.startswith("недел"):
                i = put(i0, k + 4, p, "day", d=today + timedelta(days=7 - today.weekday() + wk))
            else:
                i = put(i0, j, p, "shift", **({"days": 7} if nx.startswith("недел") else {"months": 1}))
            continue
        if w.startswith("выходн") and p:
            i = put(i0, k + 1, p, "day", d=today + timedelta(days=(5 - today.weekday()) % 7 or 7))
            continue
        if re.fullmatch(r"\d{1,2}(?:-?(?:го|е|ое|му|ого))?", w):
            dd, mo = int(re.match(r"\d+", w).group(0)), _mon(nx)
            if mo and 1 <= dd <= 31:
                j, y = k + 2, re.fullmatch(r"20\d\d", g(k + 2))
                d = _date(int(g(k + 2)), mo, dd) if y else _future(mo, dd, today)
                j += 1 if y else 0
                j += 1 if y and g(j).startswith("год") else 0
                if d:
                    i = put(i0, j, p, "day", d=d, **({"y": True} if y else {}))
                    continue
            if 1 <= dd <= 31 and (nx.startswith("числ") or (p and not w.isdigit())
                                  or (p == "на" and nx in ("в", "к") and re.fullmatch(r"\d{1,2}(?::\d\d)?", g(k + 2)))   # «на 25 в 18»
                                  or (p == "на" and dd > 12 and nx == "на" and re.fullmatch(r"\d{1,2}(?::\d\d)?", g(k + 2)))   # «на 26 на 12»
                                  or (p in ("на", "с") and dd > 23 and not any(VERB_SHIFT.match(x) for x in tk)
                                      and (nx == "" or nx in FILL))):             # «на 31», «с 29 на 30»
                d = _dom(dd, today)
                if d:
                    i = put(i0, k + (2 if nx.startswith("числ") else 1), p, "day", d=d)
                    continue
        m = re.fullmatch(r"(\d{1,2})[./](\d{1,2})(?:[./](\d{2,4}))?", w)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            as_day = 1 <= a <= 31 and 1 <= b <= 12 and (m.group(3) or "/" in w or a > 23 or not (len(m.group(2)) == 2 and p in ("в", "во", "к", "ко")))
            if m.group(3) and as_day:
                y = int(m.group(3))
                d = _date(y + 2000 if y < 100 else y, b, a)
            else:
                d = _future(b, a, today) if as_day else None
            if d:
                i = put(i0, k + 1, p, "day", d=d, **({"y": True} if m.group(3) else {}))
                continue
            if a < 24 and b < 60 and len(m.group(2)) == 2 and not m.group(3):
                w = tk[k] = f"{a}:{b:02d}"
        # --- «через …» — от сейчас
        if w == "через" or (p and w == "через"):
            j = k + 1
            q = _num(g(j))
            if g(j) == "полчаса":
                i = put(i0, j + 1, p, "abs", at=now + timedelta(minutes=30))
                continue
            hm = re.fullmatch(r"(\d{1,2}):([0-5]\d)", g(j))   # «через 1:30» — полтора часа
            if hm and g(j + 1) not in PARTS:
                i = put(i0, j + (2 if re.match(r"час", g(j + 1)) else 1), p, "abs", at=now + timedelta(hours=int(hm[1]), minutes=int(hm[2])))
                continue
            j += 1 if q is not None else 0
            q = 1 if q is None else q
            u = g(j)
            if re.match(r"минут|мин$|час", u):
                n_, j = q * (60 if u.startswith("час") else 1), j + 1
                if u.startswith("час"):                   # «через час 20», «через 1 час 30 минут», «через 2 часа и 15 минут»
                    e = j + (1 if g(j) == "и" else 0)
                    if re.fullmatch(r"\d{1,2}", g(e)) and int(g(e)) < 60 and (re.match(r"минут|мин$", g(e + 1)) or not NOT_HOUR.match(g(e + 1))):
                        n_, j = n_ + int(g(e)), e + (2 if re.match(r"минут|мин$", g(e + 1)) else 1)
                    elif g(j) == "с" and g(j + 1) == "половиной":
                        n_, j = n_ + 30, j + 2
                i = put(i0, j, p, "abs", at=now + timedelta(minutes=n_))
                continue
            if re.match(r"д(?:ень|ня|ней)$|сут|недел|месяц", u):
                dd = today + timedelta(days=q * (7 if u.startswith("недел") else 1)) if not u.startswith("месяц") else _months(today, int(q))
                i = put(i0, j + 1, p, "day", d=dd)
                continue
        # --- насколько: «на час (позже)», «на 20 минут», «минут на 20 позже», «на неделю», «на пару дней раньше», «часом позже»
        sh = None
        if w in ("часом", "днем", "неделей") and nx in LATER | EARLIER:
            sh = ({"часом": 60}.get(w, 0), {"днем": 1, "неделей": 7}.get(w, 0), k + 1)
        elif re.match(r"минут|час|д(?:ня|ней)$", w) and nx == "на" and _num(g(k + 2)) is not None and g(k + 3) in LATER | EARLIER:
            q = _num(g(k + 2))
            sh = (q * (60 if w.startswith("час") else 1 if w.startswith("минут") else 0), q if w.startswith("д") else 0, k + 3)
        elif p == "на" and re.fullmatch(r"2[5-9]|[345]\d", w) and (nx == "" or nx in FILL) and any(VERB_SHIFT.match(x) for x in tk):
            sh = (int(w), 0, k + 1)                       # «отложи на 30»
        elif p in ("на", "") and w in ("полчаса", "полчасика", "часик", "часок"):
            sh = (30 if w.startswith("пол") else 60, 0, k + 1)
        elif p in ("на", ""):
            q = _num(w)
            j = k + 1 if q is not None else k
            u = g(j)
            if q is not None or p:
                if re.match(r"минут|мин$", u):
                    sh = ((q or 1), 0, j + 1)
                elif re.match(r"час(?:а|ов|ик|ика|иков|ок)?$", u) and g(j + 1) not in PARTS:    # «на часах» — не сдвиг
                    sh = ((q or 1) * 60, 0, j + 1)
                elif u == "дня" and q and 1 <= q <= 12 and g(j + 1) not in LATER | EARLIER and (
                        q > 4 or _mon(g(j + 2)) or any(y["k"] in ("time", "part") and y["p"] in ("с", "со") for y in out)
                        or any(y["k"] == "day" and y["i"] > vb and not y.get("old") and y["p"] not in ("с", "со") for y in out)):
                    pass                                  # «на 12 дня 26 декабря», «с девяти на три дня», «на завтра на 2 дня» — час; «завтрашнее на 2 дня» — сдвиг
                elif u == "денек":
                    sh = (0, q or 1, j + 1)
                elif re.match(r"д(?:ень|ня|ней)$|сутки|суток", u) and not re.match(r"рожд|ангел", g(j + 1)) and (q is not None or p):
                    sh = (0, q or 1, j + 1)
                elif re.match(r"недел[юиь]", u):
                    sh = (0, 7 * (q or 1), j + 1)
                elif u == "месяц" or (q and u.startswith("месяц")):
                    sh = (None, int(q or 1), j + 1)
        if sh:
            sign, j = direction(sh[2], i0)
            q = _num(w)
            hours = bool(sh[0]) and re.match(r"час", g(k + 1) or "") and q is not None
            verb_shift = any(VERB_SHIFT.match(x) for x in tk)
            # «перенеси на 10 часов» — на 10:00; «сдвинь на 2 часа», «на час», «на 2 часа позже» — насколько
            if not (hours and not sign and not (verb_shift and q <= 6)):
                if p == "на" or sign or (verb_shift and p != "в"):
                    kw = {"months": sh[1]} if sh[0] is None else {"mins": sh[0], "days": sh[1]}
                    i = put(i0, j, p, "shift", sign=sign or 1, **kw)
                    continue
        # --- час
        m = re.fullmatch(r"(\d{1,2}):(\d{2})", w)
        if m and int(m.group(1)) < 24 and int(m.group(2)) < 60:
            h, j = int(m.group(1)), k + 1
            j += 1 if re.match(r"час", g(j)) else 0
            i = _put_time(put, g, i0, j, p, h, int(m.group(2)), len(m.group(1)) == 2 and m.group(1)[0] == "0")
            continue
        if w == "без" and nx:                             # «без 15 (минут) 8», «без четверти 8»
            q = 15 if nx == "четверти" else _num(nx) or {"пяти": 5, "десяти": 10, "двадцати": 20, "пятнадцати": 15}.get(nx)
            j = k + 2 + (1 if g(k + 2).startswith("минут") else 0)
            h = _hour(g(j))
            if q and h is not None:
                i = _put_time(put, g, i0, j + 1, p or "в", (h - 1) % 24, 60 - int(q), False)
                continue
        hf = re.fullmatch(r"пол([а-я]+ого|третьего)", w)
        hh = HALF.get(hf.group(1)) if hf else HALF.get(nx) if re.fullmatch(r"половин[еуа]", w) else None
        if hh:
            i = _put_time(put, g, i0, k + (1 if hf else 2), p or "в", (hh - 1) or 12, 30, False)
            continue
        if w in ("полдень", "полудню", "полночь", "полуночи", "обед", "обеда", "обеду", "обеденное"):
            after = i0 > 0 and g(i0 - 1) == "после" or w == "обеда" and p == ""
            if p == "до":                                 # «на до обеда» — первая половина дня
                i = put(i0, k + 1, p, "part", h=9, w="утром")
                continue
            h = 12 if w.startswith(("полд", "полуд")) else 0 if w.startswith("пол") else 14 if after else 13
            if p or after:
                if after:
                    i0 -= 1 if g(i0 - 1) == "после" else 0
                i = put(i0, k + 1, p, "time", h=h, m=0, sure=True, **({"mid": True} if h == 0 else {}))
                continue
        h = _hour(w)
        if h is not None and not (w == "часу" and p not in ("к", "ко")):
            j, mm = k + 1, 0
            clock = bool(p) or bool(re.match(r"час[а-я]*$", nx)) or nx in PARTS
            if re.match(r"час[а-я]*$", g(j)):
                j += 1
                if re.fullmatch(r"\d{1,2}", g(j)) and int(g(j)) < 60:
                    mm, j = int(g(j)), j + 1
                    j += 1 if g(j).startswith("минут") else 0
            elif re.fullmatch(r"[0-5]\d", g(j)) and not _mon(g(j + 1)) and not re.match(r"минут|числ", g(j + 1)):
                mm, j, clock = int(g(j)), j + 1, True
            if clock and not NOT_HOUR.match(g(j)) and not (p == "" and g(i0 - 1) in ("за", "по")):
                bare = j == k + 1 and g(j) not in PARTS
                i = _put_time(put, g, i0, j, p, h, mm, False, bare)
                continue
        if w == "час" and p and (nx in PARTS or p in ("в", "к", "ко", "с", "до")):
            i = _put_time(put, g, i0, k + 1, p, 1, 0, False)
            continue
        if w in PARTS and (p or w in ("утром", "вечером", "ночью", "днем")) and not (w in ("дня",)):
            j = k + 1
            i = put(i0, j, p, "part", h=PARTS[w], w=w)
            wk = _wd(g(j)) if p else None                  # «на утро понедельника», «на вечер пятницы»
            if wk is not None:
                i = put(j, j + 1, p, "day", d=today + timedelta(days=(wk - today.weekday()) % 7 or 7))
            continue
        i += 1
    # часть суток рядом с часом — его уточнение: «завтра вечером в 9», «в 9 утром»
    res = []
    for a in out:
        b = res[-1] if res else None
        if b and a["k"] == "part" and "w" in a and b["k"] == "time" and a["i"] - b["j"] <= 1 and not b["sure"]:
            b.update(h=_part(b["h"], a["w"]), sure=True, j=a["j"])
        elif b and a["k"] == "time" and b["k"] == "part" and "w" in b and a["i"] - b["j"] <= 1:
            if not a["sure"]:
                a.update(h=_part(a["h"], b["w"]), sure=True)
            a["i"] = b["i"]
            res[-1] = a
        else:
            res.append(a)
    return res


def _put_time(put, g, i0, j, p, h, m, sure, bare=False):
    if g(j) in ("утра", "вечера", "дня", "ночи") or (g(j) in ("утром", "вечером", "ночью")):
        return put(i0, j + 1, p, "time", h=_part(h, g(j)), m=m, sure=True, bare=False)
    return put(i0, j, p, "time", h=h, m=m, sure=sure or h >= 12 or h == 0, bare=bare)


def _months(d, n):
    y, m = d.year + (d.month - 1 + n) // 12, (d.month - 1 + n) % 12 + 1
    for dd in range(d.day, 27, -1):
        x = _date(y, m, dd)
        if x:
            return x
    return _date(y, m, d.day)


def order(tk, v):
    """Глагол переноса на месте v — приказ? «Перенеси…» — да; «перенести» — если просят («надо», «можешь», «давай») или с него начали.
    «Не надо переносить», «напомни перенести», «стоит ли», «заказчик попросил перенести» — нет."""
    pre = tk[:v]
    inf = bool(VERB_INF.fullmatch(tk[v]))
    q = v - 1                                             # «не» перед глаголом: «не переноси», «не надо пока его переносить»
    while q >= 0 and (tk[q] in ("мне", "его", "ее", "это", "пока", "сейчас", "больше", "никуда")
                      or inf and tk[q] in ("надо", "нужно", "хочу", "хотел", "хотела", "стоит", "буду", "стал", "могу", "можно", "следует", "собираюсь",
                                           "собирался", "собиралась")):   # «завтра не могу, перенеси врача» — приказ
        q -= 1
    if q >= 0 and tk[q] == "не":
        return False
    if v + 1 < len(tk) and tk[v + 1] == "не" and not any(w == "а" for w in tk[v:]):
        return False                                      # «переносить не надо»
    if not inf:
        return not any(w in ("если", "чтобы", "ли") for w in pre)
    if any(SET_NEW.fullmatch(w) for w in pre) or any(w in ("поставь", "поставьте", "сделай") for w in pre):
        return False                                      # «напомни в 10 перенести собрание» — новое напоминание
    mine = "я" in pre or "тебя" in pre
    if any(TALK.fullmatch(w) or w in ("просил", "просила", "попросил", "попросила") and not mine for w in pre):
        return False
    k = next((i for i, w in enumerate(pre) if w in PAST_WANT), 0)
    if not mine and any(w not in FILL and not REM.fullmatch(w) and w not in ("сегодня", "завтра", "послезавтра") for w in pre[:k]):
        return False                                      # «мама хотела перенести», «он решил» — о ком-то другом
    return any(w in MODAL for w in tk) or all(w in FILL or REM.fullmatch(w) or len(w) < 3 for w in pre)


def _say_left(tk, at, neg, ev):
    """Поправка без глагола: слова, которых нет ни во времени, ни среди служебных (их сверят с самим напоминанием), или None — это не поправка."""
    s, last = set(tk), max(a["j"] for a in at)
    heard = any(HEARD.fullmatch(w) for w in tk)
    if heard and not s & {"не", "ты", "вы"} and not any(w.startswith("неправильн") for w in tk):
        return None                                       # «понял, завтра» — согласие
    t = " ".join(tk)
    wrong = bool(neg) or heard or any(SAY_WRONG.fullmatch(w) for w in tk) or bool(re.search(r"(?:^| )не (?:на |в )?(?:так|то|туда)(?: |$)", t))
    sign = wrong or any(SAY_SIGN.fullmatch(w) for w in tk)
    if tk[0] == "и" or tk[0] == "а" and not sign and "можно" not in s or "назад" in s:
        return None                                       # «и завтра», «а завтра», «неделю назад»
    for i, w in enumerate(tk):
        if w == "не" and not any(all(x in NEED for x in tk[i + 1:a["i"]]) and i < a["i"] for a in neg) \
                and not re.match(r"(?:(?:на |в )?(?:так|то|туда)|(?:пон|усл|рассл)[а-я]*)(?: |$)", " ".join(tk[i + 1:i + 3])):
            return None                                   # «завтра не надо», «завтра меня не будет»
    asks = any(w.startswith("напомн") for w in tk)
    if any(w in ("надо", "нужно") for w in tk[last:]) and not asks:
        return None                                       # «завтра надо» — о жизни
    if not wrong and all(a["k"] == "shift" for a in at) and not s & (LATER | EARLIER):
        return None                                       # «5 минут», «на неделю»
    if not sign and not asks and re.match(r"(?:со? )?\d{1,2} [а-я]{3,}$", t) and all(_grp(a) == "day" for a in at):
        return None                                       # «1 января», «с 8 марта»
    if re.fullmatch(r"\d{1,2} дня", t) or not sign and not asks and "сегодня" in s and all(_grp(a) == "day" for a in at):
        return None                                       # «3 дня», «сегодня 30 декабря»
    ok = SAY_OK | (SAY_MORE if sign else {"будет"} if "пусть" in s else set()) | ({"мне", "про", "о", "об"} if wrong or asks else set()) \
        | ({"а"} if "можно" in s else set())
    if heard or any(re.fullmatch(r"неправильн[а-я]*|ошиб[а-я]*|перепутал[аи]?", w) for w in tk):
        ok = ok | {"ты", "вы", "меня"} | {w for w in tk if HEARD.fullmatch(w) or re.fullmatch(r"(?:по|на|за)?(?:ставил|писал|значил)[аи]?|сделал[аи]?", w)}
    if re.search(r"(?:^| )(?:(?:надо|нужно) было|должно быть)(?: |$)", t):
        ok = ok | {"было", "должно", "быть"}
    left = [w for i, w in enumerate(tk) if not any(a["i"] <= i < a["j"] for a in at) and w not in ok and w not in LATER | EARLIER and not SAY_SIGN.fullmatch(w)
            and not REM.fullmatch(w) and not (w in ev and (wrong or "это" in s))]
    # «маме завтра 60», «мама сказала в 9» — о маме; «такое же, как в контуре, в 9» — названо само напоминание
    return left if not left or wrong or sum(len(w) > 2 for w in left) > 1 and not sign else None


def ask(text, now=None, fresh=False, event=True):
    """Просьба перенести -> {"words": слова о нём, "old": [старое], "new": [новое], "alarm", "rem", "all", "verb"} или None.
    fresh — только что ставили или переносили напоминание: тогда и поправка без глагола («нет, лучше в 10», «не в 7, а в 8»).
    event — «событие», «дело», «задача» значат «напоминание» (а не слово из его названия)."""
    now = now or datetime.now()
    t = norm(text)
    if not t or len(t) > 300 or HOWTO.match(t + " "):
        return None
    tk = t.split()
    v = next((i for i, w in enumerate(tk) if VERB.fullmatch(w)), None)
    soft = v is None and next((i for i, w in enumerate(tk) if VERB_SOFT.fullmatch(w)), None)
    ev = {w for w in tk if event and EVENT.fullmatch(w)}
    if v is None and soft is not False and soft is not None and any(SOFT_OBJ.fullmatch(w) or w in ev for w in tk):
        v = soft
    if v is not None and not order(tk, v):
        return None
    at = atoms(tk, now)
    if v is not None and soft is not False and not at and not any(re.fullmatch(r"врем[а-я]*|дат[ауы]", w) for w in tk):
        return None                                       # «поменяй мелодию будильника»
    if fresh and v is None and not at and BARE.fullmatch(t):
        return {"words": [], "old": [], "new": [], "alarm": False, "rem": False, "event": False, "all": False, "verb": False, "corr": True,
                "loose": True, "shift_verb": False, "later": False, "tk": tk, "other": False}
    inst = "вместо" in tk and any(re.fullmatch(r"(?:постав|сдела)(?:ь|й)(?:те)?", w) for w in tk)
    corr = None
    loose = False
    if fresh and v is None and at and not inst and len(tk) <= 12 and not {tk[0], tk[-1]} & QUEST:
        neg = set()
        for a in at:                                      # «а не в 19:19», «не надо в 7»
            q = a["i"] - 1
            while q >= 0 and tk[q] in NEED:
                q -= 1
            if q >= 0 and tk[q] == "не":
                neg.add(id(a))
        left = _say_left(tk, at, [a for a in at if id(a) in neg], ev)
        loose = left is not None and not (NOT_FIX & set(tk)) and not any(a["p"] == "до" for a in at) and not any(OTHER.fullmatch(w) for w in tk) \
            and (bool(neg) or not BYE & set(tk)) and not any(ALARM.fullmatch(w) for w in tk)
        if loose:
            old = [x for x in at if id(x) in neg and x["k"] in ("day", "time", "part")]
            new = [x for x in at if id(x) not in neg]
            for x in list(new):                           # «с 9 на 10», «в 9… нет, в 10»: последнее сказанное — верное
                if x["p"] in ("с", "со", "вместо") and x["k"] == "time" or _grp(x) and any(y["i"] > x["i"] and _grp(y) == _grp(x) for y in new):
                    new.remove(x)
            return {"words": left, "old": old, "new": new, "alarm": False, "rem": any(REM.fullmatch(w) for w in tk), "event": bool(ev), "all": False, "verb": False, "corr": True,
                    "loose": True, "shift_verb": False, "later": False, "tk": tk, "other": False}
    if v is None:                                         # поправка: «не в 7, а в 8», «не надо на 13:48 … на 13:10»
        for a, b in zip(at, at[1:]):
            q = a["i"] - 1
            need = q >= 0 and tk[q] in NEED
            while q >= 0 and tk[q] in NEED:
                q -= 1
            # «мне не нужно к 7 на работу, к 9 пойду» — о жизни; поправка — только о только что поставленном
            if q >= 0 and tk[q] == "не" and _grp(a) == _grp(b) and _grp(a) and (fresh or not need):
                corr = (a, b)
                break
        if not corr and not inst:
            return None                                   # сразу после напоминания поправку без глагола разобрали выше
    used = {i for a in at for i in range(a["i"], a["j"])}
    rest = [w for i, w in enumerate(tk) if i not in used and i != v and not (v is not None and VERB.fullmatch(w))]
    words = [w for w in rest if w not in FILL and w not in ev and not REM.fullmatch(w) and not ALARM.fullmatch(w) and not ALL.fullmatch(w)
             and w not in LATER | EARLIER and w != "после" and not re.fullmatch(r"\d+", w) and len(w) > 2]
    if v is None and not corr and not inst and words:
        return None                                       # «лучше в 10 кофе» — не поправка
    old, new = [], []
    if corr:
        old, new = [corr[0]], [x for x in at if x is not corr[0] and x["i"] > corr[0]["i"]]
    else:
        for x in at:
            if v is not None and x["i"] > 1 and tk[x["i"] - 1] == "не" and len(at) > 1:
                x["old"] = True                           # «на 11, а не на 9»
        for x in at:
            mark = x.get("old") or x["p"] in ("с", "со", "вместо")
            later = [y for y in at if y["i"] > x["i"] and _grp(y) == _grp(x) and not y.get("old") and y["p"] != "вместо"]
            if x["p"] in ("с", "со") and x["k"] == "part" and not later:
                mark, x["p"] = False, "в"                 # «перенеси на завтра с утра» — утром
            # «выход на автобус завтра с 14:55 на 14:45» — завтра говорит, какое, а не на когда
            if x["k"] == "day" and x["p"] != "на" and not later and any(y["i"] > x["i"] and y["p"] in ("с", "со") and y["k"] == "time" for y in at):
                mark = True
            before = v is not None and x["i"] < v and any(y["i"] > v for y in at)
            (old if (mark or later or before) and x["k"] in ("day", "time", "part") else new).append(x)
        if inst and not (old and new):
            return None
        # «напоминание на завтра перенеси» — какое, а не куда
        if v is not None and new and all(x["i"] < v and _grp(x) for x in new) and not words and new[0]["i"] > 0 and (REM.fullmatch(tk[new[0]["i"] - 1]) or tk[new[0]["i"] - 1] in ev):
            old, new = old + new, []
    return {"words": words, "old": old, "new": new, "alarm": any(ALARM.fullmatch(w) for w in tk), "rem": any(REM.fullmatch(w) for w in tk), "event": bool(ev),
            "all": v is not None and any(ALL.fullmatch(w) for w in rest), "verb": v is not None, "corr": bool(corr) or v is None,
            "shift_verb": bool(v is not None and VERB_SHIFT.match(tk[v])), "later": bool(v is not None and tk[v].startswith("отлож")), "tk": tk,
            "other": any(OTHER.fullmatch(w) for i, w in enumerate(tk) if i != v)}


def _grp(a):
    return "day" if a["k"] == "day" else "time" if a["k"] in ("time", "part") else ""


# ---------- какое ----------
_VERBISH = re.compile(r"(?:ть|ться|ти|чь)$")


def _key(w):
    return w[:-1] if len(w) <= 5 and re.search(r"[аеиоуыэюяйь]$", w) else w


def same_word(a, b):
    """Одно слово в разных формах: основа в 4 буквы, короткие — без окончания («маме» ↔ «маму»); «звонок» ↔ «позвонить»."""
    if _same(a, b):
        return True
    x, y = re.sub(r"^(?:по|за)(?=[а-я]{5})", "", a), re.sub(r"^(?:по|за)(?=[а-я]{5})", "", b)
    return (x != a or y != b) and _same(x, y)


def _same(a, b):
    if len(a) > 5 or len(b) > 5:
        return a[:4] == b[:4] and min(len(a), len(b)) >= 4 or _key(a) == _key(b)
    return _key(a) == _key(b) or a[:4] == b[:4] and min(len(a), len(b)) >= 4


def text_words(s):
    return [w for w in re.split(r"[^a-zа-я0-9]+", str(s or "").lower().replace("ё", "е")) if len(w) > 2 or w.isdigit()]


def _fit(x, old):                                         # подходит ли под названное старое время
    for a in old:
        d = x["at"]
        if a["k"] not in ("day", "time", "part"):
            continue                                      # «на неделю» — насколько, а не какое
        if a["k"] == "day" and d.date() not in (a["d"], a.get("alt")):
            return False
        if a["k"] == "time" and not (d.minute == a["m"] and (d.hour == a["h"] or not a["sure"] and d.hour % 12 == a["h"] % 12)):
            return False
        if a["k"] == "part":
            lo, hi = a.get("r") or {9: (4, 12), 13: (12, 17), 19: (17, 24), 23: (22, 30)}[a["h"]]
            if not (lo <= d.hour < hi or lo <= d.hour + 24 < hi):
                return False
    return True


def pick(q, items, last=None):
    """-> ("one", x) | ("maybe", x) — похоже, но не все слова сошлись | ("many", [...]) | ("none", [])."""
    # только что поставили будильник, а «будильник» не назвали: «не в 6, а в 7», «перенеси на 7» — о нём
    own = [x for x in items if last and x["id"] == last]
    alarm = bool(own[0].get("alarm")) if own and not q["words"] and not q["alarm"] and not q["rem"] and _fit(own[0], q["old"]) else bool(q["alarm"])
    c = [x for x in items if bool(x.get("alarm")) == alarm]
    if q["old"]:
        c = [x for x in c if _fit(x, q["old"])]
        if not c:
            return "none", []
    if any(a["k"] == "day" or a.get("days") or a.get("months") for a in q.get("new") or []):   # на другой день — о разовых, если они есть
        c = [x for x in c if not x.get("repeat")] or c
    if not q["words"]:
        fresh = [x for x in c if last and x["id"] == last]
        if fresh:
            return "one", fresh[0]
        if len(c) == 1 and (q["rem"] or q["alarm"] or q["old"]):
            return "one", c[0]
        if len(c) == 1 and (q.get("event") or any(w in ("его", "ее") for w in q.get("tk") or [])):
            return "maybe", c[0]                          # «перенеси его на пятницу» — одно, но давно не говорили: уточнить
        return ("many", c) if c else ("none", [])
    sc = []
    for x in c:
        tw = text_words(x["text"])
        hit = [w for w in q["words"] if any(same_word(w, y) for y in tw)]
        s = sum(1 if _VERBISH.search(w) else 2 for w in hit)
        if s:
            sc.append((s, [w for w in q["words"] if w not in hit and not _VERBISH.search(w)], x))
    if not sc:
        return "none", []
    best = max(s for s, _, _ in sc)
    top = [(m, x) for s, m, x in sc if s == best]
    if len(top) > 1:
        keep = [p for p in top if last and p[1]["id"] == last]
        if len(keep) != 1 or q["words"] and not q["corr"]:
            return "many", [x for _, x in top]
        top = keep
    miss, x = top[0]
    return ("one" if not miss or (q["old"] and len(miss) < len(q["words"])) else "maybe"), x


# ---------- на когда ----------
def retime(new, at, now, shift_verb=False, near=False):
    """Новое время этого напоминания -> {"at"} | {"past": когда вышло бы} | {"unit": число} | None (нового времени нет).
    near — «с 00:05 на 23:55»: сказано и старое время, значит, речь о ближайшем к нему (через полночь — тоже)."""
    day = next((a for a in reversed(new) if a["k"] == "day"), None)
    tm = next((a for a in reversed(new) if a["k"] in ("time", "part")), None)
    sh = next((a for a in reversed(new) if a["k"] == "shift"), None)
    ab = next((a for a in reversed(new) if a["k"] == "abs"), None)
    if ab:
        return {"at": ab["at"].replace(second=0, microsecond=0) + (timedelta(minutes=1) if ab["at"].second >= 30 else timedelta())}
    if tm and tm.get("bare") and shift_verb and not day and not sh and tm["p"] == "на" and not tm["m"] and tm["h"] in (5, 10, 15, 20):
        return {"unit": tm["h"]}                          # «отложи на 10» — минут или на 10 часов?
    if not (day or tm or sh):
        return None
    base = at
    if sh:
        s = sh.get("sign", 1)
        base = datetime.combine(_months(at.date(), s * sh["months"]), at.time()) if sh.get("months") else \
            at + s * timedelta(minutes=sh.get("mins") or 0, days=sh.get("days") or 0)
    d = day["d"] if day else base.date()
    if not tm:
        r = datetime.combine(d, base.time())
        return {"at": r} if r > now else {"past": r}
    mk = lambda h: datetime.combine(d, datetime.min.time()).replace(hour=h, minute=tm.get("m") or 0)   # noqa: E731
    h = tm["h"]
    if tm["k"] == "part" or tm["sure"]:
        r = mk(h)
        if tm.get("mid") and day or h < 5 and not day and not sh and at.hour >= 12:
            r += timedelta(days=1)                        # «на час ночи», «на полночь» — ночь после этого дня, а не до него
        if near and not day and not sh:
            r = min((r + timedelta(days=i) for i in (0, -1, 1)), key=lambda c: abs(c - at))
        return {"at": r} if r > now else {"past": r}
    c = [mk(h), mk(h + 12)] if h < 12 else [mk(h)]
    ok = [x for x in c if x > now and x != at] or [x for x in c if x > now]
    if not ok:
        return {"past": c[-1]}
    if day and 7 <= h and c[0] in ok:
        return {"at": c[0]}                               # «на завтра на 9» — утра

    def far(x):                                           # ближе к прежнему часу; ночь — только если и было ночью
        a, b = x.hour * 60 + x.minute, at.hour * 60 + at.minute
        return abs(a - b) + (480 if x.hour < 7 <= at.hour else 0), x.hour < 7
    return {"at": min(ok, key=far)}


# ---------- целиком ----------
def _q(s):
    s = str(s or "").strip()
    return "«" + (s if len(s) <= 60 else s[:58].rsplit(" ", 1)[0] + "…") + "»"


def _cap(s):
    return s[:1].upper() + s[1:]


def list_say(items, human, n=4):
    c = sorted(items, key=lambda x: x["at"])
    return "; ".join(f"{human(x['at'])} — {_q(x['text'])}" for x in c[:n]) + (f" и ещё {len(c) - n}" if len(c) > n else "")


_GEN = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]


def _daily(rep):
    return rep == "daily" or isinstance(rep, dict) and rep.get("kind") == "daily"


def _go(q, x, new, now, human):
    """Напоминание выбрано -> шаг: перенести, спросить, на когда, или честно сказать, что так и стоит."""
    r = retime(new, x["at"], now, q.get("shift_verb"), any(a["k"] == "time" and a["p"] in ("с", "со") for a in q.get("old") or []))
    if r is None:
        return {"op": "ask", "say": f"На когда перенести {_q(x['text'])}? Сейчас стоит {human(x['at'])}.", "wait": {"k": "when", "id": x["id"], "new": []}}
    if "unit" in r:
        n = r["unit"]
        return {"op": "ask", "say": f"На {n} минут позже или на {n}:00?", "wait": {"k": "unit", "id": x["id"], "n": n}}
    if x.get("repeat"):
        if any(a["k"] == "day" or a.get("days") or a.get("months") for a in new):
            return None                                   # повтор на другой день: только этот раз или все? — решают с моделью
        w = r.get("at") or r["past"]
        if w.date() != x["at"].date() and any(a["k"] == "shift" for a in new) and not _daily(x["repeat"]):
            return None                                   # сдвиг через полночь: у «по средам» сменился бы и день недели
        if q.get("later"):                                # «отложи таблетки на полчаса» — разово или насовсем? Расписание молча не меняем
            return {"op": "ask", "say": f"{_q(x['text'])} повторяется. Поменять время на {w.hour}:{w:%M} для всех раз?",
                    "wait": {"k": "series", "id": x["id"], "h": w.hour, "m": w.minute}}
        return {"op": "series", "id": x["id"], "h": w.hour, "m": w.minute, "was": x["at"]}
    if "past" in r:
        p = r["past"]
        only_time = not any(a["k"] == "day" for a in new)
        if only_time and any(a["k"] in ("time", "part") for a in new) and p.date() <= now.date():
            nx = datetime.combine(now.date() + timedelta(days=1), p.time())
            return {"op": "ask", "say": f"Сегодня {p.hour}:{p:%M} уже прошло. Поставить {_q(x['text'])} на завтра, {nx.hour}:{nx:%M}?",
                    "wait": {"k": "yes", "id": x["id"], "at": nx}}
        return {"op": "ask", "say": f"{_cap(human(p))} — это время уже прошло. На когда перенести {_q(x['text'])}?",
                "wait": {"k": "when", "id": x["id"], "new": [a for a in new if a["k"] == "day" and a["d"] >= now.date()]}}
    if (r["at"] - now).days > 200 and r["at"].year != now.year and not any(a.get("y") for a in new):
        return {"op": "ask", "say": f"Ближайшее {r['at'].day} {_GEN[r['at'].month - 1]} — уже в {r['at'].year} году. Перенести {_q(x['text'])} туда?",
                "wait": {"k": "yes", "id": x["id"], "at": r["at"]}}
    if r["at"] == x["at"]:
        return {"op": "ask", "say": f"{_q(x['text'])} и так стоит {human(x['at'])}. На когда перенести?", "wait": {"k": "when", "id": x["id"], "new": []}}
    return {"op": "move", "id": x["id"], "at": r["at"], "was": x["at"]}


def _which(q, c, now, human, head):
    c = sorted(c, key=lambda x: x["at"])[:12]
    rows = "; ".join(f"{i + 1}) {_q(x['text'])} — {human(x['at'])}" for i, x in enumerate(c[:4])) + (f"; и ещё {len(c) - 4}" if len(c) > 4 else "")
    return {"op": "ask", "say": f"{head} {rows}.", "wait": {"k": "which", "ids": [x["id"] for x in c], "new": q["new"], "shift_verb": q.get("shift_verb")}}


def plan(text, items, now=None, human=None, last=None, wait=None, fresh=None):
    """Главный вход. items — [{"id","text","at": datetime,"repeat","alarm"}] будущие; last — id только что поставленного или
    перенесённого; wait — вопрос, который задали прошлым ответом (wait из op "ask"); fresh — last сказано только что (поправка без глагола).
    -> {"op": "move", "id", "at", "was"} | {"op": "all", "moves": [...]} | {"op": "series", "id", "h", "m"} | {"op": "ask", "say", "wait"}
       | {"op": "say", "say"} | None — не про перенос, решает модель."""
    from when import human as _human
    now = now or datetime.now()
    human = human or (lambda d: _human(d, now))
    if wait:
        r = answer(text, items, now, human, wait)
        if r:
            return r
    titles = [w for x in items for w in text_words(x["text"])]
    just = bool(last) if fresh is None else fresh
    q = ask(text, now, fresh=just, event=not any(EVENT.fullmatch(w) for w in titles))
    if not q:
        return None
    sure = q["rem"] or q["alarm"]
    if q["other"] and not any(OTHER.fullmatch(w) for w in titles):
        return None                                       # «перенеси … и напиши Ане» — две просьбы
    if q["all"] and not q["words"]:
        c = [x for x in items if not x.get("repeat") and bool(x.get("alarm")) == q["alarm"] and _fit(x, q["old"])]
        if not c or not sure and not last:
            return None
        if any(a["k"] in ("time", "part", "abs") for a in q["new"]) or not q["new"]:
            return None                                   # все на одно время — это не перенос дня
        mv = [(x, retime(q["new"], x["at"], now)) for x in c]
        mv = [{"id": x["id"], "at": r["at"], "was": x["at"]} for x, r in mv if r and "at" in r and r["at"] != x["at"]]
        return {"op": "all", "moves": mv} if mv else None
    kind, got = pick(q, items, last)
    if q.get("loose"):
        mine = next((x for x in items if x["id"] == last), None)
        if not q["new"] and q["old"] and mine and not _fit(mine, q["old"]):
            return None                                   # «не завтра», а стоит на сегодня — не о нём
        own = re.split(r"[^a-zа-я0-9]+", str(mine["text"]).lower().replace("ё", "е")) if mine else []
        if q["words"] and mine and not all(w in own or any(same_word(w, y) for y in text_words(mine["text"])) for w in q["words"]):
            return None                                   # сказано ещё о чём-то — это не поправка
        if q["words"] or kind not in ("one", "many"):                   # старое время назвали неточно — речь всё равно о только что поставленном
            kind, got = ("one", mine) if mine else ("none", [])
        r = retime(q["new"], got["at"], now) if kind == "one" else None
        if r and r.get("at") == got["at"]:
            return {"op": "say", "say": f"Да, {_q(got['text'])} — {human(got['at'])}."}
    if any(re.match(r"телефон|компьютер|планшет|календар|устройств|ноутбук", w) for w in q["tk"]) and not q["new"]:
        return None                                       # «перенеси напоминания на телефон», «в календарь»
    guard = [w for w in q["tk"] if GUARD.match(w)]
    # «событие» без своих слов — о напоминании; «отложи это дело», «задачу» без времени — о чём угодно
    ev = q.get("event") and not q["words"] and bool(q["new"] or any(re.match(r"событ|меропр", w) for w in q["tk"]))
    if guard and not sure:
        tw = text_words(got["text"]) if kind in ("one", "maybe") else []
        if not any(same_word(w, y) for w in guard for y in tw):
            return None                                   # файлы, календарь, письма, деньги — не напоминания
    if q["corr"] and kind != "one" and not (q.get("loose") and kind == "many"):
        return None
    if kind == "one":
        if not q["new"] and not sure and not ev and not q["words"] and not q.get("loose") and not (fresh and got["id"] == last):
            return None                                   # «отложи», «перенеси это» — о чём угодно (но не сразу после напоминания)
        return _go(q, got, q["new"], now, human)
    if kind == "maybe":
        if not sure and not ev and not q["new"]:
            return None
        r = _go(q, got, q["new"], now, human)
        if not r or r["op"] not in ("move", "series"):
            return r
        to = human(r["at"]) if r["op"] == "move" else f"{r['h']}:{r['m']:02d}"
        return {"op": "ask", "say": f"Есть {_q(got['text'])} — {human(got['at'])}. Это перенести: {to}?",
                "wait": {"k": "which", "ids": [got["id"]], "new": q["new"], "shift_verb": q.get("shift_verb")}}
    if kind == "many":
        if not sure and not ev and not q.get("loose") and not q["words"] and not (q["new"] and len(got) <= 4 and any(w in ("его", "ее") for w in q["tk"])):
            return None
        return _which(q, got, now, human, "Какое перенести?")
    if not sure:
        return None
    pool = [x for x in items if bool(x.get("alarm")) == q["alarm"]]
    what = "Будильников" if q["alarm"] else "Напоминаний"
    if not pool:
        return {"op": "say", "say": f"{what} сейчас нет — переносить нечего."}
    return _which(q, pool, now, human, "Не нашёл такого. Какое перенести?")


def _other_ask(tk, wait, about_):
    """Новая просьба, пока висит вопрос: «напомни завтра в 10…», «поставь будильник на 7» — не ответ на «Какое?» и «На когда?»."""
    if any(SET_NEW.fullmatch(w) for w in tk):
        return True
    if any(ALARM.fullmatch(w) for w in tk) and not any(x.get("alarm") for x in about_):
        return True                                       # спрашивали о напоминании, назвали будильник
    if not any(PUT.fullmatch(w) for w in tk):
        return False
    return any(re.match(r"таймер|нов(?:ое|ый)$", w) for w in tk) or wait["k"] == "which" and any(REM.fullmatch(w) for w in tk)


def _deed(w, items):
    """«Оплати», «позвоню» при «Оплатить…», «Позвонить…» — приказ или рассказ, а не название напоминания (так сказали бы «оплату», «оплатить»)."""
    if not re.search(r"(?:[иьй]|[ьй]те|ите|[^и]ю)$", w) or re.search(r"(?:ть|чь|[сзй]ти)$", w):
        return False
    ys = [y for x in items for y in text_words(x["text"]) if same_word(w, y)]
    return bool(ys) and all(_VERBISH.search(y) for y in ys)


def answer(text, items, now, human, wait):
    """Ответ на вопрос этого слоя — целиком ответ: после номера, слов напоминания, времени и служебных слов ничего не остаётся.
    «Вторая мировая», «включи второе радио», «что у меня завтра» — не ответ: None (вопрос снят, фраза идёт обычным путём)."""
    t = norm(text)
    tk = t.split()
    by = {x["id"]: x for x in items}
    if NO.fullmatch(re.sub(r"^(?:ой|ну|а)\s+", "", t)):
        return {"op": "say", "say": "Хорошо, ничего не меняю."}
    if _other_ask(tk, wait, [by[i] for i in [wait.get("id"), *(wait.get("ids") or [])] if i in by]):
        return None
    lead = next((w for w in tk if w not in ("а", "и", "ну")), "")
    if not tk or len(tk) > 12 or lead in QUEST or any(OTHER.fullmatch(w) or w in ("не", "ли", "если") for w in tk) and lead != "то":
        return None
    at = atoms(tk, now)
    used = {i for a in at for i in range(a["i"], a["j"])}
    nth = [i for w in tk for i, rx in enumerate(NTH) if re.fullmatch(rx, w)]
    free = [w for i, w in enumerate(tk) if i not in used and w not in FILL and not REM.fullmatch(w) and not ALARM.fullmatch(w) and not VERB.fullmatch(w)
            and not any(re.fullmatch(rx, w) for rx in NTH) and not w.startswith("последн") and not ALL.fullmatch(w)]
    rest = [w for w in free if not YES.fullmatch(w)]
    if any(len(w) > 5 and re.search(r"[аеиоуыюя](?:л[аои]?|лся|лась|лись)$", w) for w in rest):
        return None                                       # «мама звонила» — рассказ
    yes = bool(YES.fullmatch(tk[0])) and not rest and not at and not nth
    q = {"shift_verb": False, "words": [], "old": [], "new": [], "alarm": False}
    x = by.get(wait.get("id"))
    if wait["k"] in ("yes", "series"):
        if x and yes:
            return {"op": "move", "id": x["id"], "at": wait["at"], "was": x["at"]} if wait["k"] == "yes" else \
                {"op": "series", "id": x["id"], "h": wait["h"], "m": wait["m"], "was": x["at"]}
        return _go(q, x, at, now, human) if x and at and not rest else None
    if wait["k"] == "when":
        if not x or not at or rest and not all(any(same_word(w, y) for y in text_words(x["text"])) for w in rest):
            return None
        new = at if any(a["k"] == "day" for a in at) else list(wait.get("new") or []) + at
        return _go(q, x, new, now, human)
    if wait["k"] == "unit":
        if not x or rest and not any(w.startswith("минут") for w in rest):
            return None
        if any(re.match(r"минут", w) for w in tk):
            return {"op": "move", "id": x["id"], "at": x["at"] + timedelta(minutes=wait["n"]), "was": x["at"]}
        if any(re.match(r"час", w) for w in tk) or at:
            return _go(q, x, at or [{"i": 0, "j": 1, "p": "в", "k": "time", "h": wait["n"], "m": 0, "sure": wait["n"] >= 12}], now, human)
        return None
    c = [by[i] for i in wait.get("ids") or [] if i in by]
    if not c:
        return None
    shown = c[:4]
    if not nth and len(tk) <= 2 and re.fullmatch(r"[1-4]", tk[-1]):
        nth, at, rest = [int(tk[-1]) - 1], [], []
    if any(ALL.fullmatch(w) for w in tk) and not rest and not nth:
        nth = list(range(len(c)))
        shown = c
    if nth:
        got = [shown[i] for i in dict.fromkeys(nth) if i < len(shown)]
        if rest or len(got) != len(set(nth)):
            return None
    elif any(w.startswith("последн") for w in tk) and not rest:
        got = [shown[-1]]
    elif len(c) == 1 and yes:
        got = c
    else:
        words = [w for w in rest if len(w) > 2]
        if not words and not at or len(words) != len(rest) or not at and re.match(r"котор", lead):
            return None                                   # «который врач» — вопрос, «которое на завтра» — ответ
        if any(_deed(w, c) for w in words):
            return None                                   # «оплати квартиру» — просьба, а не «какое»
        k, g = pick({"alarm": bool(c[0].get("alarm")), "old": [], "words": words, "rem": True, "corr": False}, c) if words else ("many", c)
        g = [g] if k in ("one", "maybe") else g
        if k == "maybe" or k == "none":
            return None                                   # не все слова — о напоминании: это другая фраза
        old = [] if any(PUT.fullmatch(w) for w in tk) else [y for y in g if at and _fit(y, [a for a in at if a["k"] in ("day", "time", "part")]) and all(a["k"] in ("day", "time", "part") for a in at)]
        if len(old) == 1:
            got, at = old, []                             # «то, что завтра в 9» — какое
        elif len(g) == 1:
            got = g
        else:
            return None
    new = at if at and any(a["k"] == "day" for a in at) else list(wait["new"]) + at      # «второе на субботу в 11» — и на когда
    rs = [_go({**q, "shift_verb": wait.get("shift_verb")}, y, new, now, human) for y in got]
    if len(rs) == 1:
        return rs[0]
    return {"op": "all", "moves": rs} if rs and all(r and r["op"] == "move" for r in rs) else None


SAID_REM = re.compile(r"напомн|напомин|перен[её]с|постав|(?:^|\s)стоит|будильник|теперь|вернул", re.I)


def about(said):
    """Последнее, что сказала программа, — о поставленном или перенесённом, а не вопрос о другом?"""
    s = str(said or "").strip()
    return not s or bool(SAID_REM.search(s)) and not s.endswith("?")


REPEAT = re.compile(r"кажд|ежедн|еженед|ежемес|по\s+(?:будн|выходн|утр|вечер|понед|вторн|сред|четв|пятн|субб|воскр)")


def by_when(when, x, now=None):
    """Новое время словами от модели («на пятницу», «в 10», «на час позже», 2026-12-25T10:00) — относительно этого напоминания x:
    назван только день — час прежний, только час — день прежний. -> {"at"} | {"h","m"} (повтор: время для всех раз) | {"err"} | None
    (не время или новый повтор — разбирает when.parse)."""
    now = now or datetime.now()
    s = str(when or "").strip()
    m = re.fullmatch(r"(20\d\d)-(\d\d)-(\d\d)(?:(?:T|\s+(?:в\s+)?)(\d\d?):(\d\d)(?::\d\d)?.*)?", s)
    if m:
        d = _date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if not d:
            return None
        r = datetime.combine(d, x["at"].time()) if not m.group(4) else datetime(d.year, d.month, d.day, int(m.group(4)), int(m.group(5)))
        new = {"at": r} if r > now else {"past": r}
        day = True
    else:
        t = norm(s)
        if not t or REPEAT.search(t):
            return None
        tk = []
        for i, w in enumerate(t.split()):                 # модель пишет без предлогов: «пятница 10:00», «25-го в 10», «10»
            w = {"пятница": "пятницу", "суббота": "субботу", "среда": "среду"}.get(w, w)
            prev = tk[-1] if tk else ""
            if prev not in PREP and (_wd(w) is not None and not re.match(r"следующ|будущ|ближайш|эт", prev) or re.fullmatch(r"\d{1,2}-?(?:го|е)", w)
                                     or i == 0 and re.fullmatch(r"\d{1,2}", w) and not _mon((t.split() + ["", ""])[1])):
                tk.append("на" if re.search(r"\d-?(?:го|е)$", w) else "в")
            tk.append(w)
        a = atoms(tk, now)
        used = {i for y in a for i in range(y["i"], y["j"])}
        if not a or [w for i, w in enumerate(tk) if i not in used and w not in ("на", "в", "к", "и", "это", "время", "утра", "дня", "вечера", "ровно", "года", "числа")]:
            return None                                   # поняли не всё — не гадаем (у «10:00» от модели час буквальный)
        for y in a:
            if y["k"] == "time" and re.search(r"(?<!\d)" + str(y["h"]) + r":\d\d|(?<!\d)0" + str(y["h"]) + r":\d\d", t):
                y["sure"] = True
        new = retime(a, x["at"], now)
        day = any(y["k"] == "day" or y.get("days") or y.get("months") for y in a)
    if not new or "unit" in new:
        return None
    if x.get("repeat"):
        w = new.get("at") or new["past"]
        return {"err": "repeat"} if day else {"h": w.hour, "m": w.minute}
    return {"at": new["at"]} if "at" in new else {"err": "past", "at": new["past"]}


BACK = re.compile(r"(?:(?:нет|ой|а|ну|стоп)\s+)*(?:верни(?:те)?|вернуть|отмени(?:те)?)(?:\s+(?:его|ее|это|все|напоминание|перенос|мне))*"
                  r"(?:\s+(?:назад|обратно|как\s+было|на\s+место|на\s+старое\s+время|на\s+прежнее\s+время))*")


def back(text):
    """«Верни», «верни как было», «отмени перенос» — сразу после переноса."""
    return bool(BACK.fullmatch(norm(text)))


def moved_say(text, was, new, human):
    return f"Перенёс {_q(text)}: было {human(was)}, стало {human(new)}."
