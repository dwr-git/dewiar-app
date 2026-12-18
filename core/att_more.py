"""«Дочитай» — продолжение присланных файлов программой (1.2.1 «Файлы как у человека»).

№1520 (18.12, Роман, MAX): прислал два документа, Лира прочитала начало (в вопрос модели входит ~24 тыс. знаков), на
«дочитывай всё» модель сочинила путь `C:\\Users\\…\\HomeChats\\…` и ушла в плагин файлов с другим каталогом — ни строчки не
дочитала. Слой: что из присланного осталось непрочитанным, помнит программа; просьба дочитать — следующий кусок сама кладёт
в вопрос модели (с номером и «сколько ещё»), путь модели угадывать не нужно. read_file — тоже по кускам (part).

Состояние — словарь на движке: путь вложения → {"name", "text", "pos", "t"}.
"""
import re
import time

KEEP_S = 2 * 3600            # присланное помнится два часа
CHUNK = 14000                # кусок продолжения в вопрос модели (знаков, на все файлы вместе)
MAX_FILES = 10

# Просьба дочитать (ревью 1.2.1: «Напомни завтра дочитать книгу», «напиши текст полностью», «продолжи историю», «полностью
# согласна» — не о файле). Сильная — глагол чтения с указанием «дальше / до конца / присланное»; слабая — короткая реплика
# «дальше», «а дальше?», «продолжай», «остальное» (только сразу после файла)
READ_VERB = r"(?:до\s*чит\w*|дочит\w*|прочита\w*|прочти|читай|читаем|почитай)"
STRONG_RX = re.compile(
    r"(?<![а-яё])(?:дочит\w*|до\s+читай)(?:\s|[,.!?…]|$)|"
    r"(?<![а-яё])(?:остальн\w*|дальше|до\s+конца|целиком|полностью|всё|все)\s+(?:\w+\s+){0,2}?" + READ_VERB + r"(?![а-яё])|"
    r"(?<![а-яё])" + READ_VERB + r"[\s,]+(?:\w+\s+){0,3}?(?:дальше|до\s+конца|целиком|полностью|всё|все|остальн\w*|втор\w+\s+половин\w*|"
    r"что\s+я\s+(?:прислал|скинул|отправил)\w*|присланн\w*|файл\w*|документ\w*|вложени\w*)(?![а-яё])|"
    r"(?<![а-яё])(?:что|а\s+что)\s+дальше\s+(?:в\s+)?(?:файле|документе|тексте)", re.I)
WEAK_RX = re.compile(r"^\s*(?:(?:а|ну|давай|и)\s+)?(?:дальше|что\s+дальше|продолжай|продолжи|продолжаем|остальное|ещё|еще|"
                     r"следующ\w+\s+(?:кусок|часть))\s*[?!.…]*\s*$", re.I)
NOT_RX = re.compile(r"(?<![а-яё])(?:напомн\w*|напиш\w*|покажи|переведи|включи|песн\w*|истори\w*|сказк\w*|книг\w*)(?![а-яё])", re.I)


def record(state, rel, name, text, shown):
    """Файл прочитан в вопрос: всего text, показано shown знаков."""
    now = time.time()
    _prune(state)
    state.pop("_pend", None)
    state[rel] = {"name": name, "text": text, "pos": min(shown, len(text)), "t": now}
    files = [k for k in state if not k.startswith("_")]
    while len(files) > MAX_FILES:
        old = min(files, key=lambda k: state[k]["t"])
        state.pop(old, None)
        files.remove(old)


WEAK_S = 30 * 60


def wants_more(ask):
    """Просьба дочитать присланное -> "strong" | "weak" | ""."""
    a = str(ask or "").strip()
    if not a or "\n\nВложения:" in a or len(a.split()) > 12 or NOT_RX.search(a):
        return ""
    return "strong" if STRONG_RX.search(a) else "weak" if WEAK_RX.match(a) else ""


def _prune(state):
    now = time.time()
    for k in [k for k, v in state.items() if not k.startswith("_") and now - v.get("t", 0) > KEEP_S]:
        state.pop(k, None)


def next_ctx(state, ask, chunk=CHUNK):
    """Просят дочитать, а непрочитанное есть — текст продолжения для вопроса модели; иначе "". Позиции сдвигаются только
    после ответа (commit): ход оборвали, модель упала — тот же кусок придёт ещё раз, а не следующий (ревью 1.2.1)."""
    state.pop("_pend", None)
    how = wants_more(ask)
    if not state or not how:
        return ""
    _prune(state)
    files = {k: v for k, v in state.items() if not k.startswith("_")}
    if not files:
        return ""
    now = time.time()
    if how == "weak" and now - max(v.get("tw", v["t"]) for v in files.values()) > WEAK_S:
        return ""
    left = [(rel, v) for rel, v in sorted(files.items(), key=lambda kv: kv[1]["t"]) if v["pos"] < len(v["text"])]
    if not left:
        if how != "strong":
            return ""                                    # «продолжай» про сказку — не наше
        names = ", ".join(f"«{v['name']}»" for _, v in sorted(files.items(), key=lambda kv: kv[1]["t"]))
        return f"[Присланные файлы ({names}) уже прочитаны целиком — дочитывать нечего: отвечай по ним.]"
    parts, budget, pend = [], chunk, {}
    for rel, v in left:
        if budget <= 500:
            break
        a, total = v["pos"], len(v["text"])
        piece = v["text"][a:a + budget]
        if a + len(piece) < total:                       # не рвём посреди слова
            cut = piece.rfind("\n")
            if cut < len(piece) // 2:
                cut = piece.rfind(" ")
            if cut > len(piece) // 2:
                piece = piece[:cut]
        b = a + len(piece)
        pend[rel], budget = b, budget - len(piece)
        more = total - b
        parts.append(f"[Продолжение файла «{v['name']}» ({rel}), знаки {a + 1}–{b} из {total}"
                     + (f"; дальше ещё {more} знаков — дочитаю по «дальше»" if more > 0 else "; это конец файла") + "]\n" + piece)
    state["_pend"] = pend
    still = [v["name"] for rel, v in left if pend.get(rel, v["pos"]) < len(v["text"])]
    return ("Программа дочитала присланное сама — продолжение ниже (путь к файлам искать не нужно)"
            + (f"; непрочитанное ещё есть: {', '.join('«' + n + '»' for n in still)} — скажи об этом человеку" if still else "")
            + ".\n" + "\n\n".join(parts))


def commit(state):
    """Ответ по продолжению дан — позиции сдвигаются; «слабое» окно («дальше») отсчитывается заново."""
    pend = state.pop("_pend", None) or {}
    now = time.time()
    for rel, b in pend.items():
        if rel in state:
            state[rel]["pos"], state[rel]["tw"] = b, now


def paths_hint(state):
    """Недавние вложения — строкой для ошибки read_file (модель сочинила путь)."""
    now = time.time()
    rels = [rel for rel, v in sorted(((k, v) for k, v in state.items() if not k.startswith("_")), key=lambda kv: -kv[1]["t"])
            if now - v["t"] <= KEEP_S]
    return "; ".join(rels[:5])
