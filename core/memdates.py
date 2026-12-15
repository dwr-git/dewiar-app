"""Даты в памяти — понятные и через неделю (1.1.85 «Память», шаг 1).

Человек говорит «завтра у мамы операция», «в пятницу прилетает брат», «через две недели отпуск» — и это уходит в «Обо мне»
как есть. Через неделю «завтра» уже неправда: модель читает факт и думает, что операция завтра. Теперь при записи
программа заменяет слова времени на дату: «17 декабря у мамы операция», «в пятницу, 18 декабря, прилетает брат», «с 29
декабря отпуск». Год пишется, только если он не текущий. Привычки не трогаем: «каждую пятницу бассейн», «по субботам дача»,
«обычно в среду» — это не дата. «Вчера», «в прошлую среду» — тоже в дату (событие было).

Один набор правил для компьютера и телефона: телефон — android/www-src/app/05-talk.js memDates, общие примеры —
data/mem_dates.json (проверка tests/mem_dates185_test.py гоняет их на обоих).

absolute(fact, today) -> текст с датами (или тот же текст, если менять нечего).
"""
import datetime as dt
import re

MONTHS_GEN = ("января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября",
              "декабря")
MONTHS_EN = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
             "December")
# день недели: основа → номер (пн = 0); винительный («в среду»), «во вторник»
WD = {"понедельник": 0, "вторник": 1, "среду": 2, "четверг": 3, "пятницу": 4, "субботу": 5, "воскресенье": 6}
WD_EN = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6}
WD_NAME = ("в понедельник", "во вторник", "в среду", "в четверг", "в пятницу", "в субботу", "в воскресенье")
NUM = {"один": 1, "одну": 1, "одна": 1, "два": 2, "две": 2, "три": 3, "четыре": 4, "пять": 5, "шесть": 6, "семь": 7,
       "восемь": 8, "девять": 9, "десять": 10, "пару": 2, "полтора": 1, "полторы": 1}

# привычка, а не дата: «каждую пятницу», «по пятницам», «обычно / всегда / никогда … в пятницу»
HABIT_RX = re.compile(r"\b(?:кажд\w*|по\s+(?:понедельник|вторник|сред|четверг|пятниц|суббот|воскресень)\w*|обычно|всегда|"
                      r"никогда|как правило|every|usually|always|never|on\s+(?:mondays|tuesdays|wednesdays|thursdays|"
                      r"fridays|saturdays|sundays))\b", re.I)
_WD_ALT = "|".join(WD)
_NUM_ALT = "|".join(sorted(NUM, key=len, reverse=True))

RU = [
    # «послезавтра», «позавчера» — раньше «завтра»/«вчера»; «сегодня» не трогаем внутри «сегодняшний»
    ("after_tomorrow", re.compile(r"\bпослезавтра\b", re.I)),
    ("before_yesterday", re.compile(r"\bпозавчера\b", re.I)),
    ("tomorrow", re.compile(r"\bзавтра(?!к)\b", re.I)),
    ("yesterday", re.compile(r"\bвчера\b", re.I)),
    ("today", re.compile(r"\bсегодня\b", re.I)),
    ("in_n", re.compile(r"\bчерез\s+(?:(\d{1,3})|(" + _NUM_ALT + r"))?\s*(дн\w*|день|недел\w*|месяц\w*|год|года|лет)\b", re.I)),
    ("next_week", re.compile(r"\bна\s+следующей\s+неделе\b", re.I)),
    ("this_weekend", re.compile(r"\bна\s+(?:этих\s+)?выходных\b", re.I)),
    ("next_month", re.compile(r"\bв\s+следующем\s+месяце\b", re.I)),
    ("this_year", re.compile(r"\bв\s+этом\s+году\b", re.I)),
    ("next_year", re.compile(r"\bв\s+следующем\s+году\b", re.I)),
    ("last_year", re.compile(r"\bв\s+прошлом\s+году\b", re.I)),
    # «в пятницу», «в эту пятницу», «в следующую пятницу», «в прошлую среду», «во вторник»
    ("weekday", re.compile(r"\bв[о]?\s+(?:(эт[оиу]\w*|следующ\w+|ближайш\w+|прошл\w+)\s+)?(" + _WD_ALT + r")(?![а-яё])", re.I)),
]
EN = [
    ("after_tomorrow", re.compile(r"\bthe\s+day\s+after\s+tomorrow\b", re.I)),
    ("tomorrow", re.compile(r"\btomorrow\b", re.I)),
    ("yesterday", re.compile(r"\byesterday\b", re.I)),
    ("today", re.compile(r"\btoday\b", re.I)),
    ("in_n", re.compile(r"\bin\s+(?:(\d{1,3})|(a|one|two|three|four|five|six|seven|eight|nine|ten))\s+(days?|weeks?|months?|years?)\b", re.I)),
    ("next_week", re.compile(r"\bnext\s+week\b", re.I)),
    ("next_year", re.compile(r"\bnext\s+year\b", re.I)),
    ("weekday", re.compile(r"\b(?:on\s+)?(?:(this|next|last)\s+)?(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", re.I)),
]
NEG_RX = re.compile(r"(?:^|[^а-яёa-z])(?:не|нельзя|never|not|don't|doesn't)(?![а-яёa-z'])", re.I)
PLAN_MARK = re.compile(r"\(на \d\d\.\d\d\.\d{4}")
EN_NUM = {"a": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


def day_text(d, today, en=False):
    """17 декабря / 5 января 2027 (год — если не текущий)."""
    if en:
        s = f"{MONTHS_EN[d.month - 1]} {d.day}"
        return s + (f", {d.year}" if d.year != today.year else "")
    s = f"{d.day} {MONTHS_GEN[d.month - 1]}"
    return s + (f" {d.year} года" if d.year != today.year else "")


def _add_months(d, n):
    m = d.month - 1 + n
    y, m = d.year + m // 12, m % 12 + 1
    for day in (d.day, 30, 29, 28):
        try:
            return dt.date(y, m, day)
        except ValueError:
            continue
    return d


def _weekday(today, wd, which):
    """Ближайший такой день недели: «в пятницу» в пятницу — сегодня; «следующую» — через неделю, если «эта» ещё впереди
    на этой неделе — так говорят чаще; «прошлую» — назад."""
    w = (which or "").lower()
    if w.startswith(("прошл", "last")):
        back = (today.weekday() - wd) % 7 or 7
        return today - dt.timedelta(days=back)
    ahead = (wd - today.weekday()) % 7
    if not ahead and not w.startswith(("эт", "this")):
        ahead = 7                               # «во вторник» во вторник — о следующем («сегодня» сказали бы «сегодня»)
    if w.startswith(("следующ", "next")):
        return today + dt.timedelta(days=ahead + 7 if ahead > 0 and wd > today.weekday() else ahead or 7)
    return today + dt.timedelta(days=ahead)


def _is_en(text):
    return not re.search(r"[А-Яа-яЁё]", text or "")


def absolute(fact, today=None):
    """«Завтра у мамы операция» → «17 декабря у мамы операция». Привычки («каждую пятницу») не трогает."""
    text = str(fact or "")
    if not text.strip() or PLAN_MARK.search(text):
        return text                                 # быстрая запись уже с датой плана «(на 16.12.2026, среда)» (capture.py)
    today = today or dt.date.today()
    en = _is_en(text)
    habit = bool(HABIT_RX.search(text))
    rules = EN if en else RU
    for kind, rx in rules:
        def sub(m, kind=kind):
            d = None
            if kind == "today":
                d = today
            elif kind == "tomorrow":
                d = today + dt.timedelta(days=1)
            elif kind == "after_tomorrow":
                d = today + dt.timedelta(days=2)
            elif kind == "yesterday":
                d = today - dt.timedelta(days=1)
            elif kind == "before_yesterday":
                d = today - dt.timedelta(days=2)
            elif kind == "in_n":
                if not m.group(1) and not m.group(2) and m.group(3).lower().startswith(("дн", "день")):
                    return m.group(0)                  # «через день» — это «через раз» (таблетки через день), а не дата
                n = int(m.group(1)) if m.group(1) else (EN_NUM if en else NUM).get((m.group(2) or "").lower(), 1)
                unit = m.group(3).lower()
                if unit.startswith(("дн", "день", "day")):
                    d = today + dt.timedelta(days=n)
                elif unit.startswith(("недел", "week")):
                    d = today + dt.timedelta(days=7 * n)
                elif unit.startswith(("месяц", "month")):
                    d = _add_months(today, n)
                else:
                    d = _add_months(today, 12 * n)
                if unit.startswith(("дн", "день", "day")):
                    return ("on " + day_text(d, today, True)) if en else day_text(d, today)
                return ("around " + day_text(d, today, True)) if en else "около " + day_text(d, today)
            elif kind == "next_week":
                mon = today + dt.timedelta(days=7 - today.weekday())
                return (f"the week of {day_text(mon, today, True)}" if en
                        else f"на неделе с {day_text(mon, today)}")
            elif kind == "this_weekend":
                sat = today + dt.timedelta(days=(5 - today.weekday()) % 7)
                sun = sat + dt.timedelta(days=1)
                return (f"на выходных {sat.day}–{sun.day} {MONTHS_GEN[sun.month - 1]}" if sat.month == sun.month
                        else f"на выходных {day_text(sat, today)} – {day_text(sun, today)}")
            elif kind == "next_month":
                nm = _add_months(today.replace(day=1), 1)
                return f"в {['январе', 'феврале', 'марте', 'апреле', 'мае', 'июне', 'июле', 'августе', 'сентябре', 'октябре', 'ноябре', 'декабре'][nm.month - 1]}" + (f" {nm.year} года" if nm.year != today.year else "")
            elif kind in ("this_year", "next_year", "last_year"):
                y = today.year + {"this_year": 0, "next_year": 1, "last_year": -1}[kind]
                return f"in {y}" if en else f"в {y} году"
            elif kind == "weekday":
                if habit or (not m.group(1) and NEG_RX.search(text[:m.start()])):
                    return m.group(0)                  # «не работает в субботу» — привычка, а не дата (кроме «в эту / следующую»)
                if en:
                    wd = WD_EN[m.group(2).lower()]
                    d = _weekday(today, wd, m.group(1))
                    return f"on {m.group(2).capitalize()}, {day_text(d, today, True)}"
                wd = next(v for k, v in WD.items() if m.group(2).lower().startswith(k))
                d = _weekday(today, wd, m.group(1))
                return f"{WD_NAME[wd]}, {day_text(d, today)},"
            if d is None:
                return m.group(0)
            if en:
                return ("" if m.start() == 0 else "on ") + day_text(d, today, True)
            return day_text(d, today)
        text = rx.sub(sub, text)
    # «в пятницу, 18 декабря, прилетает» в конце фразы — без висящей запятой; заглавная — как у человека
    text = re.sub(r",\s*([.!?])?\s*$", lambda m: m.group(1) or "", text)
    text = re.sub(r",\s*,", ",", text)
    if fact[:1].isupper() and text[:1].islower():
        text = text[:1].upper() + text[1:]
    return text
