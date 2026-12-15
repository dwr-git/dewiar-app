"""Ночная уборка памяти (1.1.85 «Память», шаг 2): «Обо мне» без прошедшего, без повторов и противоречий, простыми словами.

Факты копятся годами: «17 декабря у мамы операция» через месяц — уже прошлое, но всё ещё в подсказке; «Живу в Минске» и
«Переехал в Гродно» лежат рядом, и модель не знает, где правда; модель пишет «Пользователь любит кофе» вместо «Любит кофе».
Ночью, вместе с ночным обходом (night.py), программа — без модели и без интернета — наводит порядок:

  • прошедшее — в «Память/Было.md»: факт с датой, который был планом (записан до этой даты), когда дата прошла; дни
    рождения и годовщины не трогаем (они каждый год), «с 1 декабря работает…» — тоже (это не событие, а начало);
  • повторы — один, самый новый;
  • противоречия о себе — новое заменяет старое, старое — в историю «(раньше: …)» (её же ведёт workspace.remember):
    где живёт, где работает, как зовут, сколько лет; «Любит кофе» → «Не любит кофе»;
  • простые слова: «Пользователь любит кофе» → «Любит кофе» («Со слов пользователя:» — источник, его не трогаем).

Перед уборкой — копия файла (STATE_DIR/memory_backup, 7 последних). Уборка, которая убрала бы больше половины фактов,
не делается: так не бывает, значит, что-то не так. Итог — фраза на утро (night.py) и строка в «Здоровье».

tidy(body, today) -> {"body": новый текст фактов, "past": [строки в «Было»], "changes": {"past", "dupes", "merged", "plain"}}
plain(fact) -> факт простыми словами (зовёт и workspace.remember).
"""
import datetime as dt
import re

MONTHS = ("января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря")
LINE_RX = re.compile(r"^- (.+?)(?: _\((\d\d)\.(\d\d)\.(\d{4})\)_)?\s*$")
HIST_RX = re.compile(r"\s*\(раньше: (.+?)(?:; менял\w* \d+ раз\w*)?\)\s*\.?\s*$")
YEARLY_RX = re.compile(r"рожд|родил|юбиле|годовщин|именин|свадьб|праздну|памят\w* день|день памяти|(?<![а-яё])др(?![а-яё])|"
                       r"birthday|born|anniversar|wedding", re.I)
# дата начала состояния, а не событие: «с 1 декабря работает», «начиная с 5 мая», «since March 3»
START_RX = re.compile(r"(?:^|\s)(?:с|со|начиная с|since|from)\s+$", re.I)
# дата — «5 мая», «19–20 декабря», «5 января 2027 года»: число отдельно («2 машины» — не 2 мая), месяц целым словом
DATE_RX = re.compile(r"(?<!\d)(\d{1,2})(?:\s*[–-]\s*(\d{1,2}))?\s+(" + "|".join(MONTHS) + r")(?![а-яё])(?:\s+(\d{4})(?:\s+года)?)?", re.I)
DATE_EN_RX = re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2})(?!\d)(?:,\s*(\d{4}))?", re.I)
EN_M = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")

# «простые слова»: подлежащее-ярлык модели в начале факта
PLAIN = [   # подлежащее — целым словом, дальше — глагол или тире («Юзернейм…», «Хозяин квартиры — Пётр» не трогаем)
    (re.compile(r"^пользовател[ья]\s+зовут(?![а-яё])", re.I), "Зовут"),
    (re.compile(r"^у\s+пользовател[яь](?![а-яё])\s+(?:есть\s+)?", re.I), "Есть "),
    (re.compile(r"^(?:пользователь|пользовательница)(?![а-яё])\s*(?:[—–-]\s*|(?=[а-яё]))", re.I), ""),
    (re.compile(r"^the user\s+(?=[a-z])(?!'s)", re.I), ""),
]

# противоречия о себе: слот → выражение значения (новое заменяет старое)
SLOTS = [   # значение — имя собственное (с заглавной или в кавычках): «живу в квартире», «работаю в выходные» — не место
    ("city", re.compile(r"^(?i:я\s+)?(?i:живу|живёт|живет|переехал[аи]?|переехали)\s+(?i:в|во)\s+([А-ЯЁA-Z«\"].*?)\s*\.?$")),
    ("work", re.compile(r"^(?i:я\s+)?(?i:работаю|работает)\s+(?i:в|во|на)\s+([А-ЯЁA-Z«\"].*?)\s*\.?$")),
    ("name", re.compile(r"^(?:меня\s+)?[Зз]овут\s+([А-ЯЁA-Z][\wё-]+)\s*\.?$")),
    ("age", re.compile(r"^(?:[Мм]не\s+)?(\d{1,3})\s+(?:год|года|лет)\s*\.?$")),
]
NEG_RX = re.compile(r"^(?:не|never|doesn't|does not)\s+", re.I)


def plain(fact):
    """«Пользователь любит кофе» → «Любит кофе». Остальное — как есть."""
    s = str(fact or "").strip()
    for rx, to in PLAIN:
        s2 = rx.sub(to, s, count=1)
        if s2 != s:
            s = s2.strip()
            break
    if s and s[:1].islower() and str(fact or "").strip()[:1].isupper():
        s = s[:1].upper() + s[1:]
    return s


def _norm(t):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", t.lower().replace("ё", "е"))).strip()


def _event_date(text, written):
    """Дата события в факте (последний день, если «19–20 декабря»; год — из факта или ближайший после записи) и точна ли
    она (False — «около …», «на неделе с …»). -> (date, exact) | (None, None)."""
    low = text.lower()
    pm = re.search(r"\(на (\d\d)\.(\d\d)\.(\d{4})", text)     # метка плана быстрой записи (capture.py, factQuick)
    if pm:
        try:
            return dt.date(int(pm.group(3)), int(pm.group(2)), int(pm.group(1))), True
        except ValueError:
            return None, None
    ms = list(DATE_RX.finditer(low))                  # последняя дата: «10 декабря купила билеты на концерт 20 января»
    m = ms[-1] if ms else None
    d = None
    if m:
        if START_RX.search(low[:m.start()]) and not re.search(r"на неделе с\s*$", low[:m.start()]):
            return None, None
        mon = next(i for i, p in enumerate(MONTHS, 1) if m.group(3).startswith(p))
        day = int(m.group(2) or m.group(1))
        year = int(m.group(4)) if m.group(4) else None
        before = low[:m.start()]
    else:
        ms = list(DATE_EN_RX.finditer(text))
        m = ms[-1] if ms else None
        if not m:
            return None, None
        if START_RX.search(low[:m.start()]) and not re.search(r"the week of\s*$", low[:m.start()]):
            return None, None
        mon = EN_M.index(m.group(1).lower()) + 1
        day, year = int(m.group(2)), int(m.group(3)) if m.group(3) else None
        before = low[:m.start()]
    try:
        if year:
            d = dt.date(year, mon, day)
        else:
            d = dt.date(written.year, mon, day)
            if d < written - dt.timedelta(days=2):        # «5 января», записанное 20 декабря, — следующего года
                d = d.replace(year=written.year + 1)
    except ValueError:
        return None, None
    exact = not re.search(r"(?:около|примерно|around)\s*$", before)
    if re.search(r"на неделе с\s*$|the week of\s*$", before):
        d += dt.timedelta(days=6)
    return d, exact


def _parse(body):
    out = []
    for ln in body.split("\n"):
        m = LINE_RX.match(ln.strip())
        if not m:
            out.append({"raw": ln})
            continue
        text = m.group(1).strip()
        hist = HIST_RX.search(text)
        prev = [x.strip() for x in hist.group(1).split(" → ")] if hist else []
        core = text[:hist.start()].rstrip(" .") if hist else text
        w = None
        if m.group(2):
            try:
                w = dt.date(int(m.group(4)), int(m.group(3)), int(m.group(2)))
            except ValueError:
                w = None
        out.append({"text": text, "core": core, "prev": prev, "written": w, "line": ln.strip()})
    return out


def _line(core, prev, written):
    n = len(prev)
    hist = ""
    if prev:
        word = "раза" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "раз"
        hist = f" (раньше: {' → '.join(prev)}; менялось {n} {word})."
    stamp = f" _({written:%d.%m.%Y})_" if written else ""
    return f"- {core}{hist}{stamp}"


def _slot(core):
    for name, rx in SLOTS:
        m = rx.match(core.strip())
        if m:
            return name, _norm(m.group(1))
    if NEG_RX.match(core):
        return "neg:" + _norm(NEG_RX.sub("", core)), "no"
    return "neg:" + _norm(core), "yes"


def tidy(body, today=None):
    """Убрать прошедшее, повторы и противоречия; простые слова. body — текст «Обо мне» без шапки."""
    today = today or dt.date.today()
    items = _parse(body or "")
    facts = [x for x in items if "core" in x]
    ch = {"past": 0, "dupes": 0, "merged": 0, "plain": 0}
    past = []
    if not facts:
        return {"body": body, "past": [], "changes": ch}
    # 1) простые слова
    for f in facts:
        p = plain(f["core"])
        if p != f["core"] and p:
            f["core"] = p
            f["dirty"] = True
            ch["plain"] += 1
    # 2) прошедшее: был план (записан до даты), дата прошла (точная — на следующий день, «около» — через неделю)
    for f in facts:
        if not f["written"] or YEARLY_RX.search(f["core"]):
            continue
        d, exact = _event_date(f["core"], f["written"])
        if not d or f["written"] > d:
            continue
        if today > d + dt.timedelta(days=1 if exact else 7):
            f["drop"] = "past"
            past.append(_line(f["core"], f["prev"], f["written"]))
            ch["past"] += 1
    live = [f for f in facts if not f.get("drop")]
    # 3) повторы — один, самый новый (по дате записи, затем по месту в файле)
    order = {id(f): i for i, f in enumerate(live)}
    newest = {}
    for f in live:
        k = _norm(f["core"])
        o = newest.get(k)
        if o is None or (f["written"] or dt.date.min, order[id(f)]) >= (o["written"] or dt.date.min, order[id(o)]):
            if o is not None:
                o["drop"] = "dupe"
                if not f["prev"] and o["prev"]:
                    f["prev"], f["dirty"] = o["prev"], True    # история старой записи — новой (и в файл)
                ch["dupes"] += 1
            newest[k] = f
        else:
            f["drop"] = "dupe"
            ch["dupes"] += 1
    live = [f for f in live if not f.get("drop")]
    # 4) противоречия о себе: тот же слот, другое значение — новое заменяет старое, старое — в историю
    order = {id(f): i for i, f in enumerate(live)}
    by = {}
    for f in live:
        k, v = _slot(f["core"])
        by.setdefault(k, []).append((v, f))
    for k, lst in by.items():
        vals = {v for v, _ in lst}
        if len(lst) < 2 or len(vals) < 2:
            continue
        lst.sort(key=lambda vf: (vf[1]["written"] or dt.date.min, order[id(vf[1])]))
        keep = lst[-1][1]
        chain = []
        for _, f in lst[:-1]:
            chain += f["prev"] + [f["core"]]
            f["drop"] = "merged"
            ch["merged"] += 1
        seen, hist = set(), []
        for x in chain + keep["prev"]:
            if _norm(x) not in seen and _norm(x) != _norm(keep["core"]):
                seen.add(_norm(x))
                hist.append(x)
        keep["prev"] = hist[-5:]
        keep["dirty"] = True
    total = len(facts)
    gone = sum(1 for f in facts if f.get("drop"))
    if gone > 2 and gone * 2 > total:                  # больше половины (и больше двух) — так не бывает, не трогаем
        return {"body": body, "past": [], "changes": {"past": 0, "dupes": 0, "merged": 0, "plain": 0}, "refused": gone}
    out = []
    for x in items:
        if "core" not in x:
            out.append(x["raw"])
        elif x.get("drop"):
            continue
        elif x.get("dirty"):
            out.append(_line(x["core"], x["prev"], x["written"]))
        else:
            out.append(x["line"])
    return {"body": "\n".join(out), "past": past, "changes": ch}


def say(ch):
    """Итог для утренней фразы: «в памяти: 2 прошедших события — в «Было», 1 повтор убран» или ""."""
    parts = []
    if ch.get("past"):
        parts.append(f"{ch['past']} {_w(ch['past'], 'прошедшее событие', 'прошедших события', 'прошедших событий')} — в «Было»")
    if ch.get("dupes"):
        parts.append(f"{ch['dupes']} {_w(ch['dupes'], 'повтор убран', 'повтора убрано', 'повторов убрано')}")
    if ch.get("merged"):
        parts.append(f"{ch['merged']} {_w(ch['merged'], 'устаревший факт', 'устаревших факта', 'устаревших фактов')} — в историю нового")
    if ch.get("plain"):
        parts.append(f"{ch['plain']} {_w(ch['plain'], 'запись', 'записи', 'записей')} — простыми словами")
    return ("в памяти: " + "; ".join(parts)) if parts else ""


def _w(n, one, few, many):
    return one if n % 10 == 1 and n % 100 != 11 else few if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else many
