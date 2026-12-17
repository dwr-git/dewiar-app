"""«Напомни мне завтра в 9 позвонить маме» → когда, что, как часто — без языковой модели, мгновенно.

parse(text, now) → {"text", "at": datetime, "repeat": dict|None, "kind": "reminder"|"alarm"|"timer"} или None,
если это не просьба напомнить или время не понятно (тогда фразу разбирает модель).

Понимает: «через 10 минут / через полчаса / через полтора часа / через час 20», «в 15:30 / в 9 утра / в 7 вечера /
в 3 часа дня / в половине восьмого / в полдень», «сегодня / завтра / послезавтра / в пятницу / 5 октября / 05.10»,
«утром / днём / вечером», повторы: «каждый день в 8», «ежедневно», «каждое утро», «по будням», «по выходным»,
«каждый понедельник», «по вторникам и четвергам», «каждые 2 часа», «каждые полчаса», «каждый месяц 5 числа».
Числа — цифрами и словами («через пять минут», «в девять»), как пишет любое распознавание речи.

repeat: {"kind": "daily", "time": "08:00"}  {"kind": "weekly", "days": [0, 2], "time": "19:00"} (0 — понедельник)
        {"kind": "interval", "minutes": 120}  {"kind": "monthly", "day": 5, "time": "10:00"}
        {"kind": "monthly", "day": 15, "to_day": 19, "time": "09:00"} — «каждый месяц с 15 по 19 число» (раз в день; №927)
        {"kind": "interval", "minutes": 60, "from": "09:00", "to": "18:00", "days": [0, 1, 2, 3, 4]} — «по будням с 9 до 18
        каждый час» (окно — только днём и только в эти дни; отчёт №137, 20.10)
Этот формат хранят напоминания (Reminders в tools.py) и фоновые задания (jobs.py), он же уходит в синхронизацию
(sync.py) — менять только вместе с ними.
Следующее срабатывание повтора — next_time(), время словами — human(), повтор словами — describe_repeat().
"""

import calendar
import re
from datetime import datetime, timedelta

UNITS = {"ноль": 0, "один": 1, "одну": 1, "одна": 1, "одно": 1, "два": 2, "две": 2, "три": 3, "четыре": 4, "пять": 5,
         "шесть": 6, "семь": 7, "восемь": 8, "девять": 9, "десять": 10, "одиннадцать": 11, "двенадцать": 12,
         "тринадцать": 13, "четырнадцать": 14, "пятнадцать": 15, "шестнадцать": 16, "семнадцать": 17,
         "восемнадцать": 18, "девятнадцать": 19}
TENS = {"двадцать": 20, "тридцать": 30, "сорок": 40, "пятьдесят": 50, "шестьдесят": 60, "семьдесят": 70,
        "восемьдесят": 80, "девяносто": 90}
HUNDREDS = {"сто": 100}
# №350 (20.11): «без пяти шесть», «без четверти восемь» — сколько минут «без» (родительный падеж; цифры — как есть)
BEZ = {"минуты": 1, "одной": 1, "двух": 2, "трех": 3, "четырех": 4, "пяти": 5, "шести": 6, "семи": 7, "восьми": 8,
       "девяти": 9, "десяти": 10, "пятнадцати": 15, "четверти": 15, "двадцати": 20, "двадцати пяти": 25, "тридцати": 30}
ORD_GEN = {"первого": 1, "второго": 2, "третьего": 3, "четвёртого": 4, "четвертого": 4, "пятого": 5, "шестого": 6,
           "седьмого": 7, "восьмого": 8, "девятого": 9, "десятого": 10, "одиннадцатого": 11, "двенадцатого": 12}
MONTHS = {"январ": 1, "феврал": 2, "март": 3, "апрел": 4, "ма": 5, "июн": 6, "июл": 7, "август": 8, "сентябр": 9,
          "октябр": 10, "ноябр": 11, "декабр": 12}
WEEKDAYS = [("понедельник", 0), ("вторник", 1), ("сред", 2), ("четверг", 3), ("пятниц", 4), ("суббот", 5),
            ("воскресень", 6)]
# дни недели: полное слово (любой падеж) или сокращение «пн, вт, ср, чт, пт, сб, вс» (30.10: «по будням, кроме пятницы»,
# «с понедельника по четверг», «пн-чт»)
DAY_RX = r"(?:понедельник\w*|вторник\w*|сред[аеуы]\w*|четверг\w*|пятниц\w*|суббот\w*|воскресень\w*|пн|вт|ср|чт|пт|сб|вс)"
DAY_SHORT = {"пн": 0, "вт": 1, "ср": 2, "чт": 3, "пт": 4, "сб": 5, "вс": 6}


def _day_of(w):
    w = w.strip().lower()
    return DAY_SHORT.get(w, next((i for p, i in WEEKDAYS if w.startswith(p)), None))


def _except_days(t):
    """«кроме пятницы», «кроме пт и сб», «за исключением субботы», «но не в пятницу» -> (дни, (начало, конец)) или None."""
    m = re.search(r"(?:,\s*)?\b(?:кроме|за\s+исключением|но\s+не\s+(?:в|по))\s+(" + DAY_RX + r"(?:\s*(?:,|и)\s*" + DAY_RX + r")*)\b", t)
    if not m:
        return None
    days = {d for d in (_day_of(w) for w in re.findall(DAY_RX, m.group(1))) if d is not None}
    return (days, (m.start(), m.end())) if days else None


TRIGGER = re.compile(
    r"^(?:(?:а|и|ну|пожалуйста|слушай|так|отлично|хорошо|ладно|окей|ок|э+(?:-э+)*|эм+)\s+)*"
    r"(?P<trig>напомни(?:те)?|напоминай(?:те)?|(?:поставь|сделай|создай|заведи|установи|запусти|включи)(?:те)?\s+(?:мне\s+)?(?:напоминание|будильник|таймер)"
    r"|разбуди(?:те)?|будильник|таймер|засеки(?:те)?|не\s+дай\s+(?:мне\s+)?забыть)\b(?P<rest>.*)$")
DAYPART = {"утром": 9, "утра": 9, "с утра": 9, "днём": 13, "днем": 13, "дня": 13, "вечером": 19, "вечера": 19,
           "ночью": 23, "ночи": 23}


def _num_words(text):
    """Числа словами — цифрами: «двадцать пять» → «25», «сто» → «100». «Полчаса», «полтора» и «пару» не трогаем —
    их разбирают _relative и _repeat."""
    words = text.split()
    out, i = [], 0
    while i < len(words):
        w = words[i]
        if w in TENS:
            n = TENS[w]
            if i + 1 < len(words) and words[i + 1] in UNITS and UNITS[words[i + 1]] < 10:
                n += UNITS[words[i + 1]]
                i += 1
            out.append(str(n))
        elif w in HUNDREDS:
            out.append(str(HUNDREDS[w]))
        elif w in UNITS:
            out.append(str(UNITS[w]))
        else:
            out.append(w)
        i += 1
    return " ".join(out)


# 1.1.97, набор «Дел»: «двадцать пятого декабря», «десятого января» — число словами (было: «20 пятого декабря»)
ORD_RX = re.compile(r"(?<![а-яё])(?:(двадцать|тридцать)\s+)?(первого|второго|третьего|четвертого|пятого|шестого|седьмого|восьмого|девятого|десятого|одиннадцатого|двенадцатого|тринадцатого|четырнадцатого|пятнадцатого|шестнадцатого|семнадцатого|восемнадцатого|девятнадцатого|двадцатого|тридцатого)\s+(января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)(?![а-яё])")
# «в час тридцать дня» — 1:30 (час — это «1», как «в час дня»)
HOUR1_RX = re.compile(r"(?<![а-яё])((?:в|к)\s+)час\s+([0-5]?\d)(?![\d:])(?!\s*мин)")   # «на час тридцать» — длительность таймера (ревью 1.1.97)
HOUR1_PART = re.compile(r"(?<![а-яё])((?:в|к)\s+)час(?=\s+(?:дня|ночи)(?![а-яё]))")      # «в час дня» — 13:00, «в час ночи» — 1:00


def _ord_days(t):
    """«двадцать пятого декабря» -> «25 декабря» (ORD_DAY — ниже, общий с «15-го числа»)."""
    def one(m):
        n = ORD_DAY[m.group(2)] + {"двадцать": 20, "тридцать": 30}.get(m.group(1) or "", 0)
        return f"{n} {m.group(3)}" if n <= 31 and (not m.group(1) or ORD_DAY[m.group(2)] < 10) else m.group(0)
    return ORD_RX.sub(one, t)


def _norm(text):
    """Нижний регистр, ё → е, время к виду «15:30», без кавычек и знаков (кроме точек в датах), числа — цифрами."""
    t =(text or "").lower().replace("ё", "е").replace("четвертого", "четвертого")
    t = re.sub(r"\b(\d{1,2})[:\-](\d\d)\b", r"\1:\2", t)       # 15-30 → 15:30
    t = re.sub(r"\b((?:в|на|к)\s+\d{1,2})\.(\d\d)\b(?![./]\d)", r"\1:\2", t)   # «в 15.30» → 15:30, но 05.10 — дата
    t = re.sub(r"[«»\"“”!?;]", " ", t)
    t = re.sub(r"(?<!\d)[,.](?!\d)", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"\bноль-ноль\b", "ноль ноль", t)
    # стенд 16.12: «в десять ноль ноль» — 10:00, а не «10» и «0 0» в тексте напоминания; «в семь ноль пять» — 7:05
    t = re.sub(r"\b((?:в|на|к|до|с)\s+\d{1,2}) 0 (\d)\b", r"\1:0\2", _num_words(_ord_days(t)))
    return HOUR1_PART.sub(r"\g<1>1", HOUR1_RX.sub(lambda m: f"{m.group(1)}1:{int(m.group(2)):02d}", t))


# 1.1.97, набор «Дел» (план 16.12, п. 4): обращение и вежливость перед просьбой — классы, а не фразы. «Лира, …», «будь
# добра, …», «можешь напомнить…», «не забудь напомнить мне…», «напомни-ка…» — та же просьба «напомни…» (было: уходило
# модели; 0 % в классах «имя в начале» и «вежливо и длинно»). Так же — lead() в whenparse.js.
LEAD_NAME = re.compile(r"^(?:(?:эй|слушай|привет)\s+)?(?:лира|патрик|ева|джарвис)\s+")
LEAD_POLITE = re.compile(r"^(?:(?:пожалуйста|будь\s+добр[аы]?|будьте\s+добры|если\s+(?:не\s+трудно|не\s+сложно|можно))\s+)+")
LEAD_MODAL = re.compile(r"^(?:(?:ты|вы)\s+)?(?:можешь|можете|сможешь|сможете|(?:не\s+)?(?:мог|могла|могли)\s+бы(?:\s+(?:ты|вы))?|"
                        r"не\s+забудь(?:те)?)\s+(?:мне\s+)?(напомнить|поставить|сделать|завести|создать)(?=\s|$)")
LEAD_KA = re.compile(r"(?<![а-яё])(напомни(?:те)?|поставь|сделай)-ка(?![а-яё])")


def _lead(t):
    """Обращение, вежливость и «можешь / не забудь напомнить» в начале -> просьба как она есть («напомни …»)."""
    t = LEAD_KA.sub(r"\1", t)
    t = re.sub(r"^([а-яё]+(?:те)?)\s+пожалуйста\s+", r"\1 ", t)        # «поставь, пожалуйста, таймер…» — вежливость в середине
    for _ in range(2):                                  # «Лира, пожалуйста, …», «пожалуйста, Лира, …»
        t = LEAD_POLITE.sub("", LEAD_NAME.sub("", t))
    return LEAD_MODAL.sub(lambda m: {"напомнить": "напомни", "поставить": "поставь", "сделать": "сделай",
                                     "завести": "заведи", "создать": "создай"}[m.group(1)], t)


def _unit_minutes(u):
    """Единица времени («секунды», «час», «дней», «неделю») -> сколько в ней минут, иначе None."""
    u = u.lower()
    if u.startswith("сек"):
        return 1 / 60
    if u.startswith("мин"):
        return 1
    if u.startswith("час"):
        return 60
    if u.startswith("д") or u.startswith("сут"):
        return 1440
    if u.startswith("недел"):
        return 10080
    return None


UNIT_RX = r"(секунд[уы]?|сек|минут[уы]?|мин|час(?:а|ов)?|дн(?:я|ей)|день|сут(?:ки|ок)|недел[юиь]|недель)"


def _relative(t):
    """Относительное время -> (минут от сейчас, (начало, конец) во фразе) или None.
    «через 2 часа 15 минут», «через полчаса», «через полтора часа», «через час 20» (20 минут), «через пару минут»,
    «через 10» (без единицы — минуты)."""
    for rx, val in ((r"\bчерез\s+полчаса\b", 30), (r"\bчерез\s+полтора\s+часа\b", 90),
                    (r"\bчерез\s+полторы\s+минуты\b", 1.5)):
        m = re.search(rx, t)
        if m:
            return val, (m.start(), m.end())
    m = re.search(r"\bчерез\s+(?:(пару|\d+(?:[.,]\d+)?)\s*)?" + UNIT_RX +
                  r"(?:\s+(?:и\s+)?(\d+)(?:\s*" + UNIT_RX + r")?)?", t)
    if m:
        n = 2.0 if m.group(1) == "пару" else float((m.group(1) or "1").replace(",", "."))
        base = _unit_minutes(m.group(2))
        total = n * base
        if m.group(3):
            u2 = _unit_minutes(m.group(4)) if m.group(4) else (1 if base == 60 else None)
            if u2 is None:
                return total, (m.start(), m.start(3) - 1)
            total += float(m.group(3)) * u2
        return total, (m.start(), m.end())
    # «через 10» — минуты; «через 10 лет / 3 месяца / 2 года» — не минуты (ревью 1.1.89: «встреча выпускников через 10 лет» →
    # «через 10 мин»): месяцы и годы — дата, её считает другой разбор или модель
    m = re.search(r"\bчерез\s+(\d+)\b(?!\s*:)(?!\s*(?:лет|год\w*|месяц\w*|мес\b|квартал\w*|век\w*|столети\w*))", t)
    if m:
        return float(m.group(1)), (m.start(), m.end())
    return None


def _bez(mins, hour, part):
    """«без 5 шесть» → (5, 55, часть суток); «без пяти час» → 12:55. Не время («без 5 рублей») -> None."""
    n = int(mins) if mins.isdigit() else BEZ.get(mins)
    h = 1 if hour == "час" else int(hour)
    if not n or not 0 < n < 60 or not 1 <= h <= 24:
        return None
    h = (h - 1) or 12                                 # «без пяти час» — 12:55; утро/вечер — как у «в 12»
    if part in ("утра", "ночи") and h == 12:
        h = 0
    return h, 60 - n, part


def _clock(t):
    """Время суток -> (час, минута, явно ли указана часть суток, (начало, конец)) или None.
    «в 3 часа дня» → 15, «в 2 ночи» → 2, «в 12 утра» → 0, «в половине восьмого» → 7:30. Без части суток час
    остаётся как сказан — утро или вечер решает parse(). Последний образец не берёт «в 5 минут», «в 5 числа», «на 5 мая»."""
    pats = [
        (r"\bв\s+полдень\b", lambda m: (12, 0, True)),
        (r"\bв\s+полночь\b", lambda m: (0, 0, True)),
        (r"\bв\s+половин[еу]\s+(\w+)(?:\s+(утра|дня|вечера|ночи))?", lambda m: (ORD_GEN[m.group(1)] - 1, 30, m.group(2))
         if m.group(1) in ORD_GEN else None),
        # №350 (20.11): как говорят — «полшестого» (5:30), «в четверть девятого» (8:15), «в 5 минут седьмого» (6:05),
        # «без пяти шесть» (5:55), «без четверти восемь вечера» (19:45); утро или вечер — как у «в 6» (parse, guessed)
        (r"\b(?:в\s+)?пол-?\s?(\w+ого)(?:\s+(утра|дня|вечера|ночи))?\b", lambda m: (ORD_GEN[m.group(1)] - 1, 30, m.group(2))
         if m.group(1) in ORD_GEN else None),
        (r"\b(?:в\s+)?четверть\s+(\w+)(?:\s+(утра|дня|вечера|ночи))?", lambda m: (ORD_GEN[m.group(1)] - 1, 15, m.group(2))
         if m.group(1) in ORD_GEN else None),
        (r"\b(?:в\s+)?(\d{1,2})\s+минут\w*\s+(\w+ого)(?:\s+(утра|дня|вечера|ночи))?", lambda m: (ORD_GEN[m.group(2)] - 1, int(m.group(1)), m.group(3))
         if m.group(2) in ORD_GEN and 0 < int(m.group(1)) < 30 else None),
        (r"\b(?:в\s+|к\s+)?без\s+(двадцати пяти|\d{1,2}|\w+)(?:\s+минут\w*)?\s+(\d{1,2}|час)(?:\s+(утра|дня|вечера|ночи))?\b",
         lambda m: _bez(m.group(1), m.group(2), m.group(3))),
        (r"\b(?:в|на|к)\s+(\d{1,2}):(\d{2})(?:\s+(утра|дня|вечера|ночи))?", lambda m: (int(m.group(1)), int(m.group(2)), m.group(3))),
        # №1414 (10.12): «14:40 напомни — идём к замдиректору», «напомни 14:40 позвонить», «завтра 9:30 врач» — время без «в»
        # не узнавалось (None или 9:00): в просьбе напомнить «ЧЧ:ММ» — это время
        (r"(?<![\w:.])(\d{1,2}):(\d{2})(?![\d:])(?:\s+(утра|дня|вечера|ночи))?", lambda m: (int(m.group(1)), int(m.group(2)), m.group(3))),
        (r"\b(?:в|на|к)\s+(\d{1,2})\s+час(?:а|ов)?(?:\s+(\d{1,2})\s+минут\w*)?(?:\s+(утра|дня|вечера|ночи))?",
         lambda m: (int(m.group(1)), int(m.group(2) or 0), m.group(3))),
        (r"\b(?:в|на|к)\s+(\d{1,2})\s+(\d{2})\b(?:\s+(утра|дня|вечера|ночи))?", lambda m: (int(m.group(1)), int(m.group(2)), m.group(3))),
        (r"\b(?:в|на|к)\s+(\d{1,2})(?:-(?:ти|ми|х|ть))?(?:\s+(утра|дня|вечера|ночи))?\b(?!-|\s*(?:" + UNIT_RX[1:-1] + r"|числ|январ|феврал|март|апрел|ма[яй]|июн|июл|август|сентябр|октябр|ноябр|декабр))",
         lambda m: (int(m.group(1)), 0, m.group(2))),
    ]
    for rx, fn in pats:
        m = re.search(rx, t)
        if not m:
            continue
        r = fn(m)
        if not r:
            continue
        h, mi, part = r
        if part is True:
            return h, mi, True, (m.start(), m.end())
        if part in ("дня", "вечера") and h < 12:
            h += 12
        if part == "ночи" and 6 <= h < 12:
            h += 12
        if part == "ночи" and h == 12:                # «в 12 ночи» — полночь (ревью 1.1.98: было 12:00 дня)
            h = 0
        if part == "утра" and h == 12:
            h = 0
        if 0 <= h <= 23 and 0 <= mi <= 59:
            return h, mi, bool(part), (m.start(), m.end())
    return None


def word_day(word, now=None):
    """«сегодня» / «завтра» / «послезавтра» -> дата, по одному правилу везде (№1253): ночью, до 4 утра, «завтра» — наступающий
    день после сна, то есть сегодняшняя дата. Стенд 16.12: «напомни завтра» ночью ставило на сегодня, а «что у меня завтра?» и
    «какое завтра число» смотрели на календарное завтра — напоминания «не было»."""
    now = now or datetime.now()
    d = {"сегодня": 0, "завтра": 1, "послезавтра": 2}[word]
    return now.date() + timedelta(days=d - (1 if now.hour < 4 and d else 0))


def _day(t, now):
    """День -> (дата, (начало, конец)) или None: сегодня/завтра/послезавтра/в пятницу/5 октября/05.10.
    День недели — ближайший, включая сегодня; дата без года, уже прошедшая, — в следующем году."""
    today = now.date()
    # №1253 (02.12, телефон, 00:12: «разбуди завтра в 6:41» — будильник встал на послезавтрашнее утро): ночью, до 4 утра,
    # «завтра» — это наступающий день, после сна, то есть сегодняшняя дата; «послезавтра» — следующая
    for w in ("послезавтра", "завтра", "сегодня"):
        m = re.search(r"\b(?:на\s+)?" + w + r"\b", t)
        if m:
            return word_day(w, now), (m.start(), m.end())
    # «в понедельник», «в следующий понедельник», «в ближайшую пятницу», «в эту среду» (19.11, владелец: «в следующий
    # понедельник в 13 часов напомни…» ставилось на завтра — день со словом между «в» и днём не узнавался); «в пятницу на
    # следующей неделе» / «на следующей неделе в пятницу» — день той недели
    m = re.search(r"\b(?:(?:в|во|на)\s+)?(?:(следующ\w*|ближайш\w*|эт[оуи]\w*)\s+)?"
                  r"(понедельник|вторник|среду|четверг|пятницу|субботу|воскресенье)\b", t)
    if m and (m.group(1) or re.match(r"(?:в|во|на)\s", t[m.start():])):
        wd = next(i for p, i in WEEKDAYS if m.group(2).startswith(p))
        nw = re.search(r"\b(?:на\s+)?следующей\s+неделе\b", t)
        if nw:                                                 # день следующей календарной недели
            d = today + timedelta(days=7 - today.weekday() + wd)
            a, b = min(m.start(), nw.start()), max(m.end(), nw.end())
            return d, (a, b) if t[a:b].count(" ") < 9 else (m.start(), m.end())
        delta = (wd - today.weekday()) % 7
        if (m.group(1) or "").startswith("следующ") and delta == 0:
            delta = 7                                          # «в следующий четверг» в четверг — через неделю
        return today + timedelta(days=delta), (m.start(), m.end())
    m = re.search(r"\b(\d{1,2})(?:-?го)?\s+(январ|феврал|марта?|апрел|мая|июн|июл|август|сентябр|октябр|ноябр|декабр)\w*", t)
    if m:
        key = next(k for k in MONTHS if m.group(2).startswith(k))
        try:
            d = today.replace(month=MONTHS[key], day=int(m.group(1)))
        except ValueError:
            return None
        if d < today:
            d = d.replace(year=d.year + 1)
        return d, (m.start(), m.end())
    m = re.search(r"\b(\d{1,2})[./](\d{1,2})(?:[./](\d{2,4}))?\b", t)
    if m:
        y = int(m.group(3)) if m.group(3) else today.year
        y = y + 2000 if y < 100 else y
        try:
            d = today.replace(year=y, month=int(m.group(2)), day=int(m.group(1)))
        except ValueError:
            return None
        if d < today and not m.group(3):
            d = d.replace(year=d.year + 1)
        return d, (m.start(), m.end())
    # №1413 (10.12): «запиши в планы 28 числа в 10 утра утренник» — встало «завтра в 10»: день месяца без названия месяца не
    # узнавался. Класс: «28 числа», «28-го», «на 28-е», «двадцать восьмого числа», «к 5-му числу» — ближайшее такое число
    # (сегодняшнее — сегодня; прошло — в следующем месяце). «с 15 по 19 число» — дни месяца у повтора, не сюда
    m = DOM_RX.search(t)
    if m:
        dd = int(m.group(1) or m.group(2) or 0) or (int(m.group(3) or 0) + ORD_DAY.get(m.group(4) or "", 0))
        if 1 <= dd <= 31:
            y, mo = today.year, today.month
            for _ in range(3):
                try:
                    d = today.replace(year=y, month=mo, day=dd)
                    if d >= today:
                        return d, (m.start(), m.end())
                except ValueError:
                    pass
                y, mo = (y + 1, 1) if mo == 12 else (y, mo + 1)
    return None


ORD_DAY = {"первого": 1, "второго": 2, "третьего": 3, "четвертого": 4, "пятого": 5, "шестого": 6, "седьмого": 7, "восьмого": 8,
           "девятого": 9, "десятого": 10, "одиннадцатого": 11, "двенадцатого": 12, "тринадцатого": 13, "четырнадцатого": 14,
           "пятнадцатого": 15, "шестнадцатого": 16, "семнадцатого": 17, "восемнадцатого": 18, "девятнадцатого": 19,
           "двадцатого": 20, "тридцатого": 30,
           "первому": 1, "второму": 2, "третьему": 3, "пятому": 5, "десятому": 10, "пятнадцатому": 15, "двадцатому": 20}
# «N-го / N-е» без слова «числа» — день, только если сразу дальше время или часть суток («28-го в 10», «на 28-е вечером»):
# «2-е билета», «к 5-му подъезду», «2-го класса», «с 5-го по 10-е» — не дни (ревью 1.1.68)
DOM_RX = re.compile(r"(?<![\w-])(?<!по )(?<!до )(?<!месяц )(?<!месяца )(?<!ежемесячно )(?<!каждое )(?<!каждого )(?:(?:на|к|ко)\s+)?(?:(\d{1,2})(?:-?(?:го|е|ое|му|ому))?\s+числ\w*|"
                    r"(\d{1,2})-?(?:го|е)(?=\s+(?:в|во|к)\s+\d|\s+(?:утр|дн[её]м|дня|вечер|ноч)\w*)|"
                    r"(?:([23]0)\s+)?(" + "|".join(ORD_DAY) + r")\s+числ\w*)")


# «каждый месяц с 15 по 19 число», «с 15 по 19 число каждого месяца», «ежемесячно с 1-го по 5-е»
MONTH_DAYS_RX = re.compile(r"(?:\b(?:каждый\s+месяц|ежемесячно)\s+)?\bс\s+(\d{1,2})(?:-?(?:го|е))?\s+(?:по|до)\s+(\d{1,2})(?:-?(?:е|го))?"
                           r"\s+(?:числ\w*|день|дня)(?:\s+(?:каждого\s+)?месяца)?(?:\s+каждого\s+месяца|\s+каждый\s+месяц)?")


def _repeat(t):
    """Повтор -> (repeat без времени, (начало, конец)) или None. «Каждый день/каждую неделю» — не интервал, а daily/weekly;
    default_hour — час для «каждое утро/вечер/ночь», если время не названо (parse его убирает)."""
    m = re.search(r"\bкажд(?:ые|ый|ую|ое)\s+(?:(\d+(?:[.,]\d+)?)\s+)?(полчаса|" + UNIT_RX[1:-1] + r")\b", t)
    if m and not re.match(r"(день|дн|сут|недел)", m.group(2)):
        if m.group(2) == "полчаса":
            return {"kind": "interval", "minutes": 30}, (m.start(), m.end())
        n = float((m.group(1) or "1").replace(",", "."))
        mins = n * (_unit_minutes(m.group(2)) or 0)
        if mins >= 1:
            return {"kind": "interval", "minutes": int(mins)}, (m.start(), m.end())
    m = re.search(r"\b(?:каждый\s+день|ежедневно|каждые\s+сутки|каждое\s+утро|каждый\s+вечер|каждую\s+ночь|каждый\s+раз\s+в\s+день)\b", t)
    if m:
        r = {"kind": "daily"}
        if "утро" in m.group(0):
            r["default_hour"] = 9
        elif "вечер" in m.group(0):
            r["default_hour"] = 19
        elif "ночь" in m.group(0):
            r["default_hour"] = 23
        return r, (m.start(), m.end())
    m = re.search(r"\b(?:по\s+будням|в\s+будни|каждый\s+будний\s+день|по\s+рабочим\s+дням|в\s+рабочие\s+дни|(?:каждый\s+)?рабочий\s+день)\b", t)
    if m:
        return {"kind": "weekly", "days": [0, 1, 2, 3, 4]}, (m.start(), m.end())
    m = re.search(r"\b(?:по\s+выходным|в\s+выходные|каждые\s+выходные)\b", t)
    if m:
        return {"kind": "weekly", "days": [5, 6]}, (m.start(), m.end())
    # диапазон: «с понедельника по четверг», «пн-чт», «понедельник–четверг» (30.10)
    m = re.search(r"\b(?:(?:каждую\s+неделю\s+)?со?\s+(" + DAY_RX + r")\s+по\s+(" + DAY_RX + r")|(" + DAY_RX + r")\s*[-–—]\s*(" + DAY_RX + r"))\b", t)
    if m:
        a, b = _day_of(m.group(1) or m.group(3)), _day_of(m.group(2) or m.group(4))
        if a is not None and b is not None and a != b:
            days = list(range(a, b + 1)) if a < b else list(range(a, 7)) + list(range(0, b + 1))
            return {"kind": "weekly", "days": sorted(days)}, (m.start(), m.end())
    m = re.search(r"\b(?:кажд(?:ый|ую|ое)\s+|по\s+)((?:(?:понедельник|вторник|сред|четверг|пятниц|суббот|воскресень)\w*(?:\s*(?:,|и)\s*)?)+)", t)
    if m:
        days = sorted({i for p, i in WEEKDAYS for w in re.findall(r"\w+", m.group(1)) if w.startswith(p)})
        if days:
            return {"kind": "weekly", "days": days}, (m.start(), m.end())
    m = re.search(r"\b(?:каждую\s+неделю|еженедельно)\b", t)
    if m:
        return {"kind": "weekly", "days": None}, (m.start(), m.end())
    m = re.search(r"\b(?:каждый\s+месяц|ежемесячно)(?:\s+(\d{1,2})(?:-?го)?\s+числа)?|\bкаждое\s+(\d{1,2})(?:-?е)?\s+число\b", t)
    if m:
        day = m.group(1) or m.group(2)
        return {"kind": "monthly", "day": int(day) if day else None}, (m.start(), m.end())
    return None


def _hm(x, default):
    try:
        h, m = (int(v) for v in str(x or default).split(":"))
        return h, m
    except ValueError:
        return tuple(int(v) for v in default.split(":"))


def in_window(rep, at: datetime):
    """Попадает ли время в окно повтора (from–to и дни недели); окна нет — всегда да."""
    if rep.get("days") and at.weekday() not in rep["days"] and rep.get("kind") == "interval":
        return False
    if not rep.get("from"):
        return True
    f, t = _hm(rep["from"], "09:00"), _hm(rep.get("to"), "18:00")
    return (f[0], f[1]) <= (at.hour, at.minute) <= (t[0], t[1])


def next_time(rep, after: datetime):
    """Следующее срабатывание повтора строго после after. Нет времени — 09:00; monthly на 31-е в коротком месяце —
    последний день месяца. Интервал с окном (from/to, days) — только внутри окна: вне его — начало следующего окна."""
    k = rep.get("kind")
    if k == "interval":
        c = after + timedelta(minutes=max(1, int(rep.get("minutes") or 60)))
        if not rep.get("from") and not rep.get("days"):
            return c
        if in_window(rep, c):
            return c
        fh, fm = _hm(rep.get("from"), "00:00")
        for d in range(0, 9):
            start = (c + timedelta(days=d)).replace(hour=fh, minute=fm, second=0, microsecond=0)
            if start > after and in_window(rep, start):
                return start
        return c
    hh, mm = (int(x) for x in (rep.get("time") or "09:00").split(":"))
    if k == "daily":
        c = after.replace(hour=hh, minute=mm, second=0, microsecond=0)
        return c if c > after else c + timedelta(days=1)
    if k == "weekly":
        days = rep.get("days") or [after.weekday()]
        for d in range(0, 8):
            c = (after + timedelta(days=d)).replace(hour=hh, minute=mm, second=0, microsecond=0)
            if c > after and c.weekday() in days:
                return c
    if k == "monthly" and rep.get("to_day"):            # каждый день с day по to_day каждого месяца (№927)
        d0, d1 = int(rep.get("day") or 1), int(rep["to_day"])
        y, mo = after.year, after.month
        for _ in range(3):
            last = calendar.monthrange(y, mo)[1]
            for dd in range(min(d0, last), min(d1, last) + 1):
                c = datetime(y, mo, dd, hh, mm)
                if c > after:
                    return c
            y, mo = (y + 1, 1) if mo == 12 else (y, mo + 1)
    if k == "monthly":
        day = int(rep.get("day") or after.day)
        y, mo = after.year, after.month
        for _ in range(3):
            dd = min(day, calendar.monthrange(y, mo)[1])
            c = after.replace(year=y, month=mo, day=dd, hour=hh, minute=mm, second=0, microsecond=0)
            if c > after:
                return c
            y, mo = (y + 1, 1) if mo == 12 else (y, mo + 1)
    return after + timedelta(days=1)


def after_done(rep, at: datetime, now: datetime):
    """«Сделано» у повторяющегося напоминания (№927: «каждый месяц с 15 по 19… пока не будет выполнено» — после «Готово»
    продолжало звенеть): срабатывания этого круга больше не нужны — следующее с нового круга. Круг: для «с 15 по 19
    число» — месяц, для окна часов «с 9 до 18» и для ежедневных, еженедельных, ежемесячных — день. -> новое время или None
    (следующее срабатывание уже в новом круге — ничего не меняем; простой интервал без окна — тоже)."""
    k = (rep or {}).get("kind")
    if k == "monthly" and rep.get("to_day"):
        if (at.year, at.month) != (now.year, now.month) or at.day > int(rep["to_day"]):
            return None
        last = calendar.monthrange(now.year, now.month)[1]
        end = datetime(now.year, now.month, min(int(rep["to_day"]), last), 23, 59, 59)
        return next_time(rep, end)
    if k == "interval" and not rep.get("from") and not rep.get("days"):
        return None
    if k in ("interval", "daily", "weekly", "monthly"):
        if at.date() != now.date():
            return None
        return next_time(rep, now.replace(hour=23, minute=59, second=59, microsecond=0))
    return None


def describe_repeat(rep):
    """Повтор словами для ответа и списка: «каждый день в 8:00», «по пн, чт в 19:00», «каждые 2 ч»."""
    if not rep:
        return ""
    k = rep.get("kind")
    tm = rep.get("time", "")
    tm = tm[1:] if tm.startswith("0") else tm
    if k == "interval":
        m = int(rep.get("minutes") or 0)
        if m % 60 == 0:
            h = m // 60
            s = "каждый час" if h == 1 else f"каждые {h} ч"
        else:
            s = f"каждые {m} мин"
        days = rep.get("days") or []
        if days:
            s += " по будням" if days == [0, 1, 2, 3, 4] else " по выходным" if days == [5, 6] else \
                " по " + ", ".join(["пн", "вт", "ср", "чт", "пт", "сб", "вс"][d] for d in days)
        if rep.get("from"):
            s += f" с {str(rep['from']).lstrip('0') or '0'} до {str(rep.get('to', '')).lstrip('0') or '0'}"
        return s
    if k == "daily":
        return f"каждый день в {tm}"
    if k == "weekly":
        days = rep.get("days") or []
        if days == [0, 1, 2, 3, 4]:
            return f"по будням в {tm}"
        if days == [5, 6]:
            return f"по выходным в {tm}"
        names = ["пн", "вт", "ср", "чт", "пт", "сб", "вс"]
        return ("по " + ", ".join(names[d] for d in days) if days else "каждую неделю") + f" в {tm}"
    if k == "monthly" and rep.get("to_day"):
        return f"каждый месяц с {rep.get('day')} по {rep['to_day']} число в {tm}"
    if k == "monthly":
        return f"каждый месяц {rep.get('day')}-го в {tm}"
    return ""


def _cut(t, spans):
    """Вырезать из фразы найденные куски (время, день, повтор) — остаётся «что напомнить»."""
    for a, b in sorted(spans, reverse=True):
        t = t[:a] + " " + t[b:]
    return re.sub(r"\s+", " ", t).strip()


def _clean_text(rest):
    """Убрать из текста напоминания служебные слова: «мне», «пожалуйста», «о том, что», висящие предлоги."""
    t = rest
    t = re.sub(r"^(?:(?:мне|меня|нас|нам|пожалуйста|плиз|пж|ещё|еще|раз)\s+)+", "", t)
    t = re.sub(r"^(?:мне|меня|нас|нам)$", "", t)
    t = re.sub(r"\s+(?:мне|пожалуйста)\b", "", t)
    t = re.sub(r"^(?:о\s+том\s*,?\s*что(?:бы)?|о\s+том|что(?:бы)?|чтоб|насчет|насчёт|на\s+счет)\s+", "", t)
    t = re.sub(r"^(?:в|на|о|об|про|и)\s*$", "", t)
    t = re.sub(r"\s+(?:в|на|к|и)$", "", t)
    return t.strip(" ,.-—")


def _restore_case(what, original):
    """Вернуть словам исходный вид из сказанного: «олю» → «Олю», «планерку» → «планёрку» (разбор шёл в нижнем
    регистре и без ё)."""
    orig = {}
    for w in re.findall(r"[\w-]+", original or ""):
        orig.setdefault(w.lower().replace("ё", "е"), w)
    return " ".join(orig.get(w, w) if not w.isdigit() else w for w in what.split())


LEFT_DAY_RX = re.compile(r"\b(?:понедельник|вторник|сред[уаы]?\b|четверг|пятниц|суббот|воскресень|следующ\w*\s+(?:недел|месяц|год)|"
                         r"на\s+(?:этой|той|следующей)\s+неделе|через\s+(?:неделю|месяц|год)\b|(?:после)?завтра\b|сегодня\b|"
                         r"\d{1,2}\s*(?:январ|феврал|март|апрел|ма[яй]|июн|июл|август|сентябр|октябр|ноябр|декабр))")


# «за 2 дня», «за день», «за неделю (до)» — заранее; день напоминания = день дела минус срок (№1422)
LEAD_RX = re.compile(r"\bза\s+(?:(\d{1,2})\s+)?(дн(?:я|ей)|день|недел(?:ю|и|ь))(\s+до)?\b")   # не «дневник», «недельный»
# между двумя днями — перечисление («в понедельник и в среду», «завтра, а в субботу…»): напоминаний несколько — решает модель
# союз — прямо перед вторым днём (ревью 1.1.71: «про отчёт и презентацию во вторник» — не перечисление)
DAYS_ENUM_RX = re.compile(r"(?:^|\s)(?:и|или|а|либо|потом|затем|также)(?:\s+(?:в|во|на))?\s*$")
# «в пятницу 18-го позвонить» — «18-го» рядом с днём недели — число месяца, даже без времени после него
WD_DOM_RX = re.compile(r"((?:понедельник|вторник|сред[уа]|четверг|пятниц[уа]|суббот[уа]|воскресень[ея])\s*,?\s*)(\d{1,2})-?(?:го|е)(?![а-яё\d])")


QUOTED_RX = re.compile(r"«([^»]+)»|\"([^\"]+)\"|„([^“]+)“|“([^”]+)”")



MORNING_RX = re.compile(r"\bутр\w*|\bпо\s+утрам\b|\bрано\b|\bспозаранку\b|\bпроснусь\b|\bвстаю\b", re.I)   # час — утренний


DAYPART_RX = re.compile(r"\b(с\s+утра|утром|днем(?!\s+(?:рожд|ангел|свадьб|побед|матер|отц|учител|знани|семьи))|вечером|ночью)\b")


def _daypart(clock, pm):
    """Стенд 17.12: «напомни сегодня вечером в 21 полить цветы» — «Вечером полить цветы»; «завтра днём в 2 забрать посылку» —
    в 02:00. Часть суток словом рядом с часом («вечером в 9», «в 9 вечером», «днём в 2») — та же, что «в 9 вечера».
    -> новые часы (час, мин, True, место) или None (часть суток уже названа, слово не рядом)."""
    if clock[2] or not (0 <= clock[3][0] - pm.end() <= 2 or 0 <= pm.start() - clock[3][1] <= 2):
        return None
    w, h = pm.group(1), clock[0]
    if (w == "вечером" and h < 12) or (w == "днем" and h <= 7) or (w == "ночью" and 6 <= h < 12):
        h += 12
    elif w == "ночью" and h == 12:                   # «ночью в 12» — полночь; «утром в 12» — как сказано (ревью 1.1.98)
        h = 0
    return (h, clock[1], True, clock[3])


def parse(text, now=None):
    """Просьба напомнить -> {"text", "at", "repeat", "kind"} или None (формат — в шапке файла).
    Час без части суток: для напоминаний «в 3», когда 3:00 уже прошло, а 15:00 нет, — 15:00; для повторов 1–6 — днём;
    будильник — как сказано. Прошедшее время без дня — завтра; с явным днём («сегодня в 8», уже прошло) — None."""
    now =(now or datetime.now()).replace(microsecond=0)
    guessed = None                                      # №857: час без «утра/вечера» сочли вечерним — сказать модели
    # сказанное в кавычках — сам текст напоминания: его слова о дне и времени — не время (1.1.54: «напомни мне «завтра
    # скачать отчёт» в 18:00» ставилось на завтра). Прячем на разбор и возвращаем в текст (так же в whenparse.js)
    quoted = [next(g for g in q.groups() if g is not None).strip() for q in QUOTED_RX.finditer(text or "")]
    _qi = iter(range(len(quoted)))
    src = QUOTED_RX.sub(lambda q: f" zq{next(_qi)}z ", text or "")
    t = _lead(_norm(src))
    # 03.12: «поставь ещё один таймер на 5 минут», «второй таймер на 5» — уходило модели
    t = re.sub(r"(?:(?:^|(?<=\s))(?:еще|ещё)\s+(?:(?:один|одну|1)\s+)?|(?:^|(?<=\s))(?:второй|третий|новый|другой)\s+)(?=таймер|будильник)", "", t)
    if re.search(r"(?:^|\s)(?:если|ежели|в случае|когда будет|если не)\s", t) or re.search(r"\b(?:иначе|а если|если нет)\b", t):
        return None              # «если завтра дождь — напомни про зонт, иначе…» — условие: решает модель (узнает прогноз)
    m = TRIGGER.match(t)
    if not m:                    # «каждую пятницу в 16:30 напомни сделать бэкап» — время впереди, «напомни» в середине
        mm = re.search(r"\b(напомни(?:те)?|напоминай(?:те)?|разбуди(?:те)?)\b", t)
        pre = t[:mm.start()].strip(" -—–,") if mm else ""
        pre = re.sub(r"^(\d{1,2})\.(\d{2})$", r"\1:\2", pre)            # «14.40 напомни …» — время впереди (№1414)
        if mm and pre and len(pre.split()) <= 7 and re.search(
                r"\d|кажд|ежедн|завтра|сегодня|послезавтра|через|утр|вечер|ночь|понедельн|вторн|сред|четверг|пятниц|суббот|"
                r"воскресен|будн|выходн|рабоч|полчаса|минут|час", pre):
            t = f"{mm.group(1)} {pre} {t[mm.end():].strip()}"
            m = TRIGGER.match(t)
    if not m:
        return None
    trig, rest = m.group("trig"), " " + m.group("rest").strip() + " "
    kind = "timer" if trig.startswith(("таймер", "засеки")) or "таймер" in trig else \
        "alarm" if trig.startswith("разбуди") or "будильник" in trig else "reminder"
    rest = rest.strip()
    if kind == "timer":
        rest = re.sub(r"^на\s+", "через ", rest)
        if not rest.startswith("через"):
            rest = "через " + rest
    spans = []
    # №927 (20.11): «каждый месяц с 15 по 19 число… раз в день» — дни месяца, а не часы (ставилось «каждый час с 15 до 19»)
    mdays = MONTH_DAYS_RX.search(rest)
    if mdays and 1 <= int(mdays.group(1)) < int(mdays.group(2)) <= 31:
        rest = rest[:mdays.start()] + " каждый месяц " + " " * max(0, mdays.end() - mdays.start() - 14) + rest[mdays.end():]
        rest = re.sub(r"\bне\s+каждый\s+час\W+(?:а\s+)?раз\s+в\s+день\b|\bне\s+каждый\s+час\b|\b(?:один\s+)?раз\s+в\s+день\b", " ", rest)
    else:
        mdays = None
    # окно «с 9 до 18» / «с 9:00 по 18:00» — только днём (дело «проверяй почту по будням с 9 до 18», №137)
    win = re.search(r"\bс\s+(\d{1,2})(?::(\d{2}))?\s+(?:до|по)\s+(\d{1,2})(?::(\d{2}))?(?:\s+час\w*)?(?=\s|$)", rest)
    if win and int(win.group(1)) < int(win.group(3)) <= 24:
        rest = rest[:win.start()] + " " + rest[win.end():]
    else:
        win = None
    # №1422 (10.12): «напомни 26 числа об утреннике ребёнка 28 декабря в 10 утра» — встало на 28-е: в просьбе два дня, и
    # брался тот, что с месяцем. Класс: дня два — день напоминания тот, что ближе к «напомни» (первый), второй — день самого
    # дела, он остаётся в тексте; «за 2 дня / за день / за неделю (до) … 28 декабря» — день напоминания = день дела минус срок
    lead_days, ev_day = 0, None
    rest = WD_DOM_RX.sub(lambda m: f"{m.group(1)}{m.group(2)} числа", rest)
    ld = LEAD_RX.search(rest)
    if ld and rest[:ld.start()].strip() and not re.search(r"\s+до$", ld.group(0)):
        ld = None                                  # «заплатить за 2 дня проката» — не «заранее»: только сразу после «напомни» или «за … до»
    d1 = _day(rest, now)
    if d1:
        d2 = _day(rest[:d1[1][0]] + " " * (d1[1][1] - d1[1][0]) + rest[d1[1][1]:], now)
        ev = None
        if d2:
            first, ev = sorted([d1, d2], key=lambda d: d[1][0])
            gap = rest[first[1][1]:ev[1][0]]
            dig = [bool(re.search(r"\d", rest[d[1][0]:d[1][1]])) for d in (first, ev)]
            if not gap.strip(" ,.-—–") and (dig[0] != dig[1] or first[0] == ev[0]):
                # «в пятницу, 18 декабря», «завтра, в пятницу» — один день двумя словами (ревью 1.1.71): берём дату с
                # числом, второе слово стираем
                a_, b_ = (first if dig[1] and not dig[0] else ev)[1]
                rest = rest[:a_] + " " * (b_ - a_) + rest[b_:]
                ev = None
            elif not gap.strip(" ,.-—–") or DAYS_ENUM_RX.search(gap):
                return None                        # «в понедельник и в среду», «20 и 27 декабря» — не одно напоминание
        elif ld:
            ev = d1
            n_ = int(ld.group(1) or 1)
            lead_days = n_ * (7 if ld.group(2).startswith("недел") else 1)
            spans.append((ld.start(), ld.start(3) if ld.group(3) else ld.end()))   # «до встречи» — в тексте
        if ev:                                     # день дела — в текст (как сказанное в кавычках), разбору — не время
            a_, b_ = ev[1]
            quoted.append(rest[a_:b_].strip())
            ph = f" zq{len(quoted) - 1}z "
            rest = rest[:a_] + ph + rest[b_:]
            shift = len(ph) - (b_ - a_)
            spans = [(s0 + shift if s0 >= b_ else s0, s1 + shift if s0 >= b_ else s1) for s0, s1 in spans]
            ev_day = ev[0]
    rep = _repeat(rest)
    if rep:
        rep, sp = rep
        spans.append(sp)
        ex = _except_days(rest)                  # «по будням, кроме пятницы» (30.10: ставилось и на пятницу)
        if ex and rep["kind"] in ("daily", "weekly"):
            left = [d for d in (rep.get("days") or range(7)) if d not in ex[0]]
            if left:
                rep = dict({k: v for k, v in rep.items() if k != "kind"}, kind="weekly", days=left)
                # «кроме / но не в среду» стираем пробелами: иначе «в среду» дальше примут за день срабатывания
                a0, b0 = ex[1]
                rest = rest[:a0] + " " * (b0 - a0) + rest[b0:]
    rel = _relative(rest) if not rep or rep["kind"] != "interval" else None
    clock = _clock(rest)
    day = _day(rest, now)
    if lead_days and ev_day and not day:          # «за 2 дня … 28 декабря» — 26 декабря
        if ev_day - timedelta(days=lead_days) < now.date():
            return None                                # уже поздно напоминать заранее — пусть скажет модель
        day = (ev_day - timedelta(days=lead_days), (0, 0))
    part = None
    # «с днём рождения» — не «днём» (набор «Дел», 1.1.97: из текста пропадало «днём»)
    pm = DAYPART_RX.search(rest)
    if not clock and pm:
        part = DAYPART[pm.group(1)]
        spans.append((pm.start(), pm.end()))
    elif clock and pm and _daypart(clock, pm):
        clock = _daypart(clock, pm)
        spans.append((pm.start(), pm.end()))
    when = None
    if rep and rep["kind"] == "interval":
        when = now + timedelta(minutes=rep["minutes"])
        if clock:                                          # «каждые 2 часа начиная с 9» — первое в это время
            c = now.replace(hour=clock[0], minute=clock[1], second=0)
            when = c if c > now else when
            spans.append(clock[3])
    elif rep:
        hh, mi = (clock[0], clock[1]) if clock else (part or rep.pop("default_hour", 9), 0)
        rep.pop("default_hour", None)
        if clock:
            spans.append(clock[3])
            # «каждое утро… в 5:30», «встаю рано… в 5:30» — утро сказано словами (экзамен 20.11, №857: ставили 17:30)
            # будильник — не сюда: «будильник на 6:30 по будням» ставился на 18:30 (03.12, как разовый — уже давно утро)
            if not clock[2] and rep["kind"] != "interval" and 1 <= hh <= 6 and kind != "alarm" and not MORNING_RX.search(rest):
                guessed = (f"{hh:02d}:{mi:02d}", f"{hh + 12:02d}:{mi:02d}")
                hh += 12                                   # «каждый день в 3» — скорее днём
        rep["time"] = f"{hh:02d}:{mi:02d}"
        if rep["kind"] == "weekly" and not rep.get("days"):
            rep["days"] = [(day[0] if day else now.date()).weekday()]
        if rep["kind"] == "monthly" and mdays:
            rep["day"], rep["to_day"] = int(mdays.group(1)), int(mdays.group(2))
        if rep["kind"] == "monthly" and not rep.get("day"):
            rep["day"] = (day[0] if day else now.date()).day
        if day:
            spans.append(day[1])
            start = datetime.combine(day[0], datetime.min.time()) - timedelta(seconds=1)
            when = next_time(rep, max(start, now))
        else:
            when = next_time(rep, now)
    elif rel:
        mins, sp = rel
        if mins <= 0:
            return None
        when = now + timedelta(minutes=mins)
        spans.append(sp)
    elif clock or day or part:
        d = day[0] if day else now.date()
        if day:
            spans.append(day[1])
        if clock:
            spans.append(clock[3])
            hh, mi, explicit = clock[0], clock[1], clock[2]
        else:
            hh, mi, explicit = part or 9, 0, True
        when = datetime.combine(d, datetime.min.time()).replace(hour=hh, minute=mi)
        if not explicit and 1 <= hh <= 11 and kind != "alarm" and not MORNING_RX.search(rest):
            if not day and when <= now and when.replace(hour=hh + 12) > now:
                guessed = (f"{hh:02d}:{mi:02d}", f"{hh + 12:02d}:{mi:02d}")
                when = when.replace(hour=hh + 12)        # «в 3» в 10 утра — это 15:00
        if when <= now:
            if day and re.search(r"понедельник|вторник|сред|четверг|пятниц|суббот|воскресен", rest[day[1][0]:day[1][1]]):
                when += timedelta(days=7)                # «в пятницу в 15» в пятницу в 16:30 — следующая пятница (16.10:
                                                         # было «не понял» — и напоминание уходило модели)
            elif day:
                return None                              # «сегодня в 8» — уже прошло: пусть уточнит модель
            else:
                when += timedelta(days=1)
    else:
        return None
    if win:
        days = rep.get("days") if rep and rep.get("kind") == "weekly" else (rep or {}).get("days")
        rep = {"kind": "interval", "minutes": rep["minutes"] if rep and rep.get("kind") == "interval" else 60,
               "from": f"{int(win.group(1)):02d}:{int(win.group(2) or 0):02d}", "to": f"{int(win.group(3)):02d}:{int(win.group(4) or 0):02d}"}
        if days:
            rep["days"] = days
        when = next_time(rep, now)                     # внутри окна — через интервал, вне — в начале следующего
    what = _clean_text(_cut(rest, spans))
    chk = re.sub(r"zq\d+z", " ", what)                    # сказанное в кавычках — текст, а не время
    if LEFT_DAY_RX.search(chk):
        # в «о чём напомнить» остались слова о дне, которые разбор не понял («через неделю в понедельник», «на следующей
        # неделе») — не угадываем дату, решает модель (19.11: «в следующий понедельник» уходило на завтра). Слова в
        # кавычках — сам текст напоминания (владелец 19.11: «напомни "ЗАВТРА СКАЧАТЬ…"» — «зачем-то спросила разрешение»:
        # фраза уходила модели, а та записала вызов текстом)
        return None
    what = re.sub(r"\s+", " ", re.sub(r"zq(\d+)z", lambda x: quoted[int(x.group(1))], what)).strip()
    what = _restore_case(what, src)
    if len(quoted) == 1 and not _clean_text(re.sub(r"\s+", " ", chk).strip()):
        what = quoted[0]                                   # всё напоминание в кавычках — дословно, как сказали
    if not what:
        what = {"alarm": "Будильник", "timer": "Таймер"}.get(kind, "Напоминание")
    what = what[:1].upper() + what[1:]
    out = {"text": what, "at": when, "repeat": rep, "kind": kind}
    if guessed:
        out["guessed"] = guessed                         # (как сказано, как поставили): «05:30» → «17:30»
    return out


def guess_note(r):
    """№857 (18.11): «каждый день в 5:30» прислать прогноз погоды — ставилось на 17:30 (час без части суток для повторов
    1–6 считается днём), и модель трижды переставляла на то же. Подсказка модели к ответу инструмента: что выбрано и как
    поправить по смыслу разговора. Пусто, если угадывать не пришлось."""
    g = (r or {}).get("guessed")
    if not g:
        return ""
    a, b = g
    return (f" Час был без «утра» или «вечера» — поставлено на {b.lstrip('0')}. Если по разговору это утро (подъём, утренняя "
            f"сводка, прогноз на день) — сразу переставь на «в {a.lstrip('0')} утра» и скажи человеку, на какое время.")


def _pl(n, one, few, many):
    return one if n % 10 == 1 and n % 100 != 11 else few if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else many


def span(mins, voice=False):
    """Сколько осталось — часами и минутами (№563: «через 87 минут» сложно понять, проще «1 ч 27 мин»).
    voice=False — для текста: «1 ч 27 мин», «2 ч», «45 мин»; voice=True — для речи после «через»: «час 27 минут»,
    «2 часа», «21 минуту»."""
    h, m = divmod(max(0, int(round(mins))), 60)
    if not voice:
        return " ".join(([f"{h} ч"] if h else []) + ([f"{m} мин"] if m or not h else []))
    hs = ("час" if h == 1 else f"{h} {_pl(h, 'час', 'часа', 'часов')}") if h else ""
    ms = f"{m} {_pl(m, 'минуту', 'минуты', 'минут')}" if m or not h else ""
    return " ".join(x for x in (hs, ms) if x)


def human(when: datetime, now=None):
    """«сегодня в 15:30», «завтра в 9:00», «в пятницу, 3 октября, в 10:00»."""
    now = now or datetime.now()
    d = (when.date() - now.date()).days
    tm = f"{when.hour}:{when:%M}"                 # не lstrip("0"): «00:30» превратилось бы в «:30»
    if d == 0:
        secs = int((when - now).total_seconds())
        if 0 <= secs < 60:
            return f"через {secs} с"
        if 0 <= secs < 3600:
            return f"через {round(secs / 60)} мин"
        return f"{'утром' if now.hour < 4 and when.hour < 12 else 'сегодня'} в {tm}"   # ночью «сегодня в 6:41» путает (№1253)
    if d == 1:
        return f"завтра в {tm}"
    if d == 2:
        return f"послезавтра в {tm}"
    wd = ["в понедельник", "во вторник", "в среду", "в четверг", "в пятницу", "в субботу", "в воскресенье"][when.weekday()]
    mon = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября",
           "декабря"][when.month - 1]
    return f"{wd}, {when.day} {mon}, в {tm}" if d < 7 else f"{when.day} {mon} в {tm}"


# ---------- снять напоминание по описанию (стенд 17.12) ----------
# «Удали напоминание, которое было на 18:00», «слушай, напоминание про цветы больше не нужно, я уже полил», «то, что я только
# что просил — напомнить через 50 минут приготовить ужин, — ты это отмени», «удали напоминание на 18:00 — каждую пятницу
# проверить расходы». Раньше понималось только «удали напоминание <что>» — остальное уходило модели, а та в 8 прогонах из 30
# говорила «отменила» и не отменяла. Один слой на компьютер и телефон (whenparse.js cancelAsk / cancelPick); слова
# напоминания сравнивает хозяин (done._hit_ok на компьютере, hitOk на телефоне).
CANCEL_VERB = re.compile(r"(?<![а-я])(?:удали|отмени|убери|сними|сотри|удалить|отменить|убрать|снять|стереть)(?:те)?(?![а-я])")
CANCEL_SET = re.compile(r"(?<![а-я])(?:напомни|напоминай|поставь|создай|сделай|добавь|заведи|запиши|перенеси|передвинь|сдвинь|"
                        r"будильник\w*|таймер\w*)(?![а-я])")
CANCEL_REM = re.compile(r"(?<![а-я])напоминани[а-я]*")
CANCEL_REMV = re.compile(r"(?<![а-я])напомнить(?![а-я])")      # «просил напомнить … — отмени» (только вместе с «только что»)
CANCEL_RECENT = re.compile(r"(?<![а-я])(?:только\s+что|последнее|последн[а-я]+\s+напоминани[а-я]*|"
                           r"(?:я\s+)?(?:тебя\s+)?(?:сейчас|недавно)\s+(?:по)?просил[а-я]*)")
CANCEL_NONEED = re.compile(r"(?<![а-я])(?:(?:больше\s+|уже\s+)?не\s+(?:нужн[а-я]*|надо)|можно\s+(?:убрать|удалить|отменить|снять)|отменяется)(?![а-я])")
CANCEL_FILL = re.compile(r"(?<![а-я])(?:которое|которые|котор[а-я]+|было|были|стоит|стояло|у\s+меня|мо[её]|это|эт[оу]|ты|его|е[её]|"
                         r"то|что|я|тебя|только|сейчас|недавно|просил[а-я]*|попросил[а-я]*|про|о|об|на|в|во|к|слушай|а|и|ну|так|"
                         r"теперь|уже|больше|не|нужно|нужн[а-я]*|надо|пожалуйста|можно)(?![а-я])")


def cancel_ask(text):
    """Просьба снять напоминание по описанию -> {"desc": слова о нём, "time": (час, мин, часть суток названа) | None,
    "recent": «только что / последнее»} или None (не про то: поставить, перенести, будильник, таймер, «все напоминания»)."""
    t = _norm(re.sub(r"[,!?;«»\"]|\s[—–-]\s", " ", str(text or "")))
    t = re.sub(r"\s+", " ", re.sub(r"(?<!\d)[.:]|[.:](?!\d)", " ", t)).strip()
    for _ in range(2):
        t = _lead(re.sub(r"^(?:(?:а|и|ну|так|слушай|теперь|эй)\s+)+", "", t))
    if not t or CANCEL_SET.search(t) or re.search(r"(?<![а-я])все\s+напоминани", t):
        return None
    rem, verb, recent = CANCEL_REM.search(t), CANCEL_VERB.search(t), CANCEL_RECENT.search(t)
    # ревью 1.1.98: «удали последнее фото», «отмени то, что я только что поставил» (таймер) — не напоминание: без слова о нём нет
    if not ((verb and (rem or (recent and CANCEL_REMV.search(t)))) or (rem and CANCEL_NONEED.search(t))):
        return None
    c = _clock(t)
    pm = DAYPART_RX.search(t) if c else None
    if pm and _daypart(c, pm):                       # «удали напоминание вечером в 9» — 21:00 (ревью 1.1.98)
        c = _daypart(c, pm)
        t = t[:pm.start()] + " " * (pm.end() - pm.start()) + t[pm.end():]
    desc = t
    if c:
        desc = desc[:c[3][0]] + " " + desc[c[3][1]:]
    desc = CANCEL_FILL.sub(" ", CANCEL_REM.sub(" ", CANCEL_VERB.sub(" ", CANCEL_RECENT.sub(" ", desc))))
    desc = re.sub(r"[^а-яa-z0-9]+", " ", desc).strip()
    return {"desc": desc, "time": (c[0], c[1], bool(c[2]) or c[0] >= 12 or c[0] == 0) if c else None, "recent": bool(recent)}


def cancel_pick(items, ask, hit):
    """Какое снять. items — [{"id", "text", "at": datetime, "created": число (сек) или 0}], hit(текст, описание) -> 0…1.
    -> ("one", item) | ("none", []) | ("many", [кандидаты]). Время названо — только на это время (без части суток — и
    «в 6» = 18:00); слова — по совпадению ≥ 0.5, а если со временем совпало одно, слова-шум («которое было») не мешают;
    «только что» — из подходящих самое недавно поставленное."""
    c = list(items)
    tm = ask.get("time")
    if tm:
        h, m, sure = tm
        c = [x for x in c if x["at"].minute == m and (x["at"].hour == h or (not sure and x["at"].hour % 12 == h % 12))]
    if ask.get("desc"):
        # ревью 1.1.98: слова названы, а ни одно напоминание им не отвечает — не снимаем «любое на 18:00» или «последнее»
        sc = [(hit(x["text"], ask["desc"]), x) for x in c]
        good = [x for s, x in sc if s >= 0.5]
        if not good:
            return ("none", [])
        best = max(s for s, _ in sc)
        c = [x for s, x in sc if s == best] if not tm else good
    if not c:
        return ("none", [])
    if len(c) > 1 and ask.get("recent"):
        top = max(x.get("created") or 0 for x in c)
        c = [x for x in c if (x.get("created") or 0) == top]          # поставлены одновременно — какое, неясно
    return ("one", c[0]) if len(c) == 1 else ("many", c)


# ---------- какие напоминания (стенд 17.12) ----------
# «Что-то у меня… что там у меня есть с напоминаниями? Есть что-то?» — сбивчиво, огрехи распознавания: строгий образец
# списка не узнавал, модель пересказывала напоминания из разговора, не посмотрев. Вопрос о напоминаниях без действия —
# список (общий слой: whenparse.js listAsk; у хозяина строгий образец — первым).
LIST_ACT = re.compile(r"(?<![а-я])(?:став|постав|напомни|напоминай|удал|отмен|перенес|перенос|сним|убер|убра|созда|сдела|добав|"
                      r"измен|выключ|отключ|включ|разбуд|заведи|завест|настро|провер|сотри)[а-я]*")
LIST_Q = re.compile(r"\?|(?<![а-я])(?:какие|какое|какой|что|чего|есть|покажи|открой|прочитай|назови|перечисли|сколько|список|там)(?![а-я])")
LIST_ABOUT = re.compile(r"(?<![а-я])(?:что\s+так[оа]е|зачем|почему|как\s+(?:работа|устро|пользо|сдела|постав)|умеешь|можешь|нужн[ыо]\s+ли|"
                        r"лучше|разниц|отлича|купить|стоит\s+ли|стоимост|цен[аыу]|бывают|функци|значит|у\s+тебя|умн[ыо]|"
                        r"сформулир|написать|пример)")   # ревью 1.1.98: «какой будильник купить?», «есть ли у тебя функция напоминаний?»


def list_ask(text):
    """Вопрос «какие у меня напоминания / будильники» в любом виде -> {"alarm": только будильники, "day": "сегодня" |
    "завтра" | None} или None (действие с ними, «что такое будильник», не о них)."""
    t = re.sub(r"\s+", " ", str(text or "").lower().replace("ё", "е"))
    rem, alarm = re.search(r"напоминани", t), re.search(r"будильник", t)
    price = re.search(r"(?<![а-я])сколько\s+стоит", t) and not re.search(r"(?<![а-я])на\s+сколько\s+стоит", t)
    if not (rem or alarm) or price or LIST_ACT.search(t) or LIST_ABOUT.search(t) or not LIST_Q.search(t):
        return None
    d = re.search(r"(?<![а-я])(сегодня|завтра)(?![а-я])", t)
    return {"alarm": bool(alarm and not rem), "day": d.group(1) if d else None}
