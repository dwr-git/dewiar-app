"""«Куда вопрос» — направления хода (план 06.12 «Лира умная и надёжная», быстрая дорожка, шаг 1 — только замер).

Владелец 06.12: «почти каждый раз что-то срабатывает не так». В обычном ходе модель видит до 80 действий (16 тыс. токенов
подсказки), а надёжно средняя модель выбирает из 4–10. Задумка: код решает, к какому направлению вопрос, — эксперт этого
направления видит 3–8 своих действий. Прежде чем что-то менять, мерим на настоящих ходах: сколько ходов укладывается в одно
направление, угадывают ли его слова вопроса, сколько действий модели предложено и сколько вызвано. Ничего не меняет в ответе —
только счётчик в пульсе (health.dom_note) и строка в пакете разработчика.

Направление действия: ядро (25 действий) разложено здесь по смыслу; модули и пачки (modules.py) — сами направления."""
import re

import modules

# ядро — по смыслу (эти действия у модели всегда; задумка — давать их по направлению)
CORE = {
    "reminders": ("set_reminder", "list_reminders", "cancel_reminder", "change_reminder", "mark_done", "done_report",
                  "calendar_list", "schedule_job", "dela"),
    "notes": ("save_note", "find_notes", "update_note", "notes"),
    "memory": ("remember", "write_diary"),
    "info": ("weather", "web_search", "read_webpage", "calc", "world_time"),
    "apps": ("open_app", "open_url", "set_volume", "widget"),
    "help": ("app_help", "app_update"),
}
# служебные — не дело, а «прочитать навык / попросить действия»
META = frozenset({"more_tools", "use_skill", "read_skill_file"})

WORDS = {
    "reminders": r"напомн|напомин|будильник|разбуди|таймер|календар|встреч|расписани|(?:мои|какие|список|план\w*|сколько)\s+дел|"
                 r"дела\s+на|на\s+завтра|завтра в|отмени|перенеси|отмет",
    "notes": r"заметк|запиши|запишите|список|покупк|купить|блокнот|вычеркни|допиши|сохрани текст",
    "memory": r"запомни|помнишь|обо мне|меня зовут|я живу|забудь|дневник",
    "info": r"погод|температур|градус|дожд|зонт|найди|поищи|в интернете|что такое|кто такой|сколько будет|посчитай|"
            r"который час|сколько времени|новост|курс|https?://",
    "apps": r"открой|запусти|громче|тише|громкость|звук|спрячь|покажись|виджет",
    "help": r"как (?:мне |тебя )?(?:настро|включ|подключ|сделать в)|где (?:в|найти|настро)|что ты умеешь|обнови|версия|студи|раздел",
}

_TOOL = {t: d for d, ts in CORE.items() for t in ts}


def of_tool(name):
    """Направление действия: ядро — по CORE, модуль или пачка — её id, «mcp_…» — mcp, неизвестное — other; служебное — None."""
    n = str(name or "")
    if n in META or n.startswith("cmd:"):
        return None
    if n in _TOOL:
        return _TOOL[n]
    g = modules.pack_of(n)
    if g is not None:
        return g["id"]
    return "mcp" if n.startswith("mcp_") else "other"


# «Главное в начале» (06.12): «Напомни завтра позвонить маме» — это дела, хотя «позвонить маме» — слова «Близких». Просьба
# в начале фразы решает направление; остальное — её содержание
HEAD = [
    ("reminders", r"напомни|поставь (?:напоминани|будильник|таймер)|заведи (?:будильник|таймер)|разбуди|"
                  r"(?:какие|что) (?:у меня )?(?:дела|в делах|на (?:сегодня|завтра))|перенеси (?:напоминани|встреч|звонок|дел)|"
                  r"отмени (?:напоминани|будильник|таймер)|посмотри (?:мои )?дела|мои дела"),
    ("notes", r"запиши(?! (?:трат|расход))|сделай заметку|создай заметку|добавь в (?:список|заметк)|что в (?:списке|заметк)|вычеркни|"
              r"допиши в"),
    ("money", r"запиши (?:трат|расход)|потратил|потратила|сколько (?:я )?(?:потратил|ушло|трачу)|мои расходы|бюджет"),
    ("info", r"какая (?:сейчас )?погода|сколько градусов|будет ли дождь|нужен ли зонт|найди в интернете|поищи|сколько будет|"
             r"который час|сколько времени"),
    ("music", r"включи (?:музыку|песню|радио|трек|альбом|плейлист)|поставь (?:музыку|песню|радио)"),
    ("memory", r"запомни|что ты (?:обо мне )?помнишь|забудь"),
    # большие дела — фоновой задачей (стенд 06.12: «Почисти Загрузки от дубликатов» — 0/6: просила «да» на просмотр вместо задачи)
    ("tasks", r"почисти|наведи порядок|разбери (?:папк|документ|файл|загрузк|почт|фото)|разложи (?:файл|документ|фото|по папкам)|"
              r"найди (?:все )?(?:дубликат|повтор|одинаков)|удали (?:дубликат|повтор)|сравни (?:файл|документ|таблиц|договор)|"
              r"подготовь (?:отч[её]т|презентац|таблиц|сводк|документ)|сделай (?:таблиц|отч[её]т|презентац) (?:по|из)"),
    ("mail", r"(?:напиши|отправь|ответь на) (?:(?!про |о |об |от )[а-яё]+ ){0,3}?письм|проверь почту|что (?:в|на|у меня в) почте|есть (?:ли )?(?:новые )?письма|"
             r"прочитай (?:письм|почт)"),
    ("close", r"напиши (?!письм|заметк|статью|текст|пост|код)\w+|позвони|набери|передай|отправь (?:сообщение|смс)|"
              r"скажи (?:маме|папе|жене|мужу|сыну|дочке|дочери|брату|сестре)"),
]
_LEAD = re.compile(r"^\W*(?:(?:лира|патрик|эва|слушай|пожалуйста|а|и|ну|привет|доброе утро|добрый (?:день|вечер))[,!.\s]+)*", re.I)


def _head1(t):
    for d, rx in HEAD:
        if re.match(rx, t):
            # «Какая погода и поставь будильник на 7» — две просьбы: эксперта нет, ход как раньше
            # вторая просьба — с начала части фразы («…, и поставь», «а потом напомни»), а не внутри первой («напомни позвонить»
            if any(d2 != d and re.search(r"(?:[,;.!?]\s*|\s(?:и|а|потом|затем|ещё|еще)\s+)(?:" + rx2 + ")", t) for d2, rx2 in HEAD):
                return False
            return d
    return None


def head_of(text):
    """Направление по просьбе в начале фразы (после имени и приветствия) или None. Просьба может идти не первым
    предложением (стенд 08.12: «Ты с почтой работаешь? Напиши моему начальнику письмо…» — почта не узналась, и Лира не
    увидела, что почта не подключена): смотрим начало каждого предложения; два разных направления — None, как раньше."""
    t0 = str(text or "").strip().lower().replace("ё", "е")
    parts = [p for p in re.split(r"(?<=[?!.])\s+", t0) if p.strip()][:4]
    for i, part in enumerate(parts):
        d = _head1(_LEAD.sub("", part))
        if d is False:
            return None
        if not d:
            continue
        if i:
            # не первое предложение решает, только если до него — вопросы или приветствие о том же или ни о чём
            # (проверяющий 1.1.58: «Найди рецепт. Запиши ингредиенты» — эксперт «заметки» отрезал бы поиск; «…Бюджет я
            # уточню позже» — не просьба о деньгах)
            prev = parts[:i]
            filler = lambda p: not re.sub(r"\W", "", _LEAD.sub("", p))   # «Слушай.», «Привет!», «Лира,» — не о чём
            if not all(p.rstrip().endswith("?") or filler(p) for p in prev):
                return None
            asked = " ".join(p for p in prev if not filler(p))
            if not set(predict(asked)) <= {d} or not re.match(_VERB, _LEAD.sub("", part)):
                return None
        rest = [_head1(_LEAD.sub("", p)) for p in parts[i + 1:]]
        return None if any(r not in (None, d) for r in rest) else d
    return None


# просьба глаголом — так начинается настоящая просьба в не первом предложении (а не «бюджет…», «мои дела…»)
_VERB = re.compile(r"^(?:напомни|поставь|заведи|разбуди|перенеси|запиши|сделай|создай|добавь|вычеркни|допиши|напиши|отправь|"
                   r"ответь|прочитай|проверь|позвони|набери|передай|почисти|наведи|разбери|разложи|найди|удали|сравни|"
                   r"подготовь|включи|запомни|забудь|скажи)")


def predict(text):
    """Направления по словам вопроса, по порядку: сначала ядро, потом модули и пачки. -> [id]."""
    t = str(text or "")
    out = [d for d, rx in WORDS.items() if re.search(rx, t, re.I)]
    out += [g["id"] for g in modules.groups() if re.search(g["words"], t, re.I) and g["id"] not in out]
    return out


def measure(ask, offered, called):
    """Ход -> {pred, dom, one, hit, top, off, use}: какие направления угаданы словами, какие вызваны делом."""
    pred = predict(ask)
    dom = sorted({d for d in (of_tool(c) for c in called or ()) if d})
    return {"pred": pred, "dom": dom, "one": len(dom) == 1, "hit": bool(dom) and set(dom) <= set(pred),
            "top": len(dom) == 1 and bool(pred) and pred[0] == dom[0],
            "off": len([x for x in offered or () if x not in META]), "use": len({c for c in called or () if of_tool(c)})}


# Эксперт (llm.expert, план 06.12, этап 1, шаг 2): направления, где ход можно отдать модели только с их действиями
EXPERTS = frozenset({"reminders", "notes", "info", "money", "memory", "music", "player", "mail", "close", "tasks"})


BY_WORDS = frozenset({"reminders", "notes", "info", "money", "memory", "mail"})


def expert_of(text):
    """Направление эксперта для вопроса: слова дали ровно одно направление, и оно из EXPERTS. Иначе None — ход как раньше."""
    h = head_of(text)
    if h:
        return h if h in EXPERTS else None
    pred = predict(text)
    # по одним словам — только узкие направления; задачи, «Близкие», музыка — только по просьбе в начале фразы (у их слов
    # широкий охват: «собери дайджест» — плагин, а не фоновая задача)
    return pred[0] if len(pred) == 1 and pred[0] in BY_WORDS else None


def spec_name(x):
    return str(x.get("name") or (x.get("function") or {}).get("name") or "")


DELA_REPLACES = frozenset({"set_reminder", "list_reminders", "cancel_reminder", "change_reminder", "mark_done", "done_report"})


NOTES_REPLACES = frozenset({"save_note", "find_notes", "update_note"})


def with_notes(sub, notes_spec):
    """Эксперт заметок при llm.notes1 (CORE2, шаг 5): вместо трёх узких — одно «Заметки»."""
    return [notes_spec] + [x for x in sub if spec_name(x) not in NOTES_REPLACES and spec_name(x) != "notes"]


MONEY_REPLACES = frozenset({"money_add", "money_find", "money_report"})


def with_money(sub, money_spec):
    """Эксперт денег при llm.money1 (CORE2, шаг 4): вместо трёх узких — одно «Деньги»; исправление (money_fix — с
    подтверждением человека), итоги месяца и «Платежи» остаются своими действиями."""
    return [money_spec] + [x for x in sub if spec_name(x) not in MONEY_REPLACES and spec_name(x) != "money"]


def with_dela(sub, dela_spec):
    """Эксперт дел при llm.dela (CORE2, шаг 3): вместо шести узких — одно «Дела»; календарь и дело по расписанию остаются."""
    return [dela_spec] + [x for x in sub if spec_name(x) not in DELA_REPLACES]


def narrow(specs, dom):
    """Действия хода — только направления dom (и more_tools — выход ко всем). -> список или None, если своих нет."""
    sub = [x for x in specs or () if of_tool(spec_name(x)) == dom or spec_name(x) == "more_tools"]
    return sub if any(spec_name(x) != "more_tools" for x in sub) else None


TRUTH_MAIL = re.compile(r"(?<![а-яё])(?:почт(?!и(?![а-яё])|альон)[аеуыо]\w*|письм\w*|писем|e-?mail|имейл\w*|почтов\w*\s+ящик\w*)", re.I)
TRUTH_SKILL = re.compile(r"(?:мо[йеиюя]\w*|сво[йеиюя]\w*|создал\w*|сделал\w*|прочитай|открой|покажи)\s+(?:\w+\s+){0,2}навык|"
                         r"навык\w*\s+(?:\w+\s+){0,2}(?:который|что)\s+(?:я|мы)\s+(?:создал|сделал|написал)", re.I)


def truth_topic(text):
    """О почте или своём навыке спросили не просьбой («Ты с почтой работаешь?», «прочитай мой навык») -> "mail" | "skills"
    | None — тогда к вопросу правда о настройках (state_line)."""
    t = str(text or "")
    if TRUTH_SKILL.search(t):
        return "skills"
    if TRUTH_MAIL.search(t) and not re.search(r"почт\w*\s+росси|почтой\s+росси", t, re.I):
        return "mail"
    return None


def state_line(engine, dom):
    """Настоящее состояние направления — эксперту к вопросу (как у Claude: видеть мир, а не догадываться). Стенд 06.12:
    «Напиши Андрею» — Андрея нет в «Близких», а «передала»; письмо без почты — «готово». -> строка или ""."""
    try:
        if dom == "reminders":
            items = [x for x in (getattr(getattr(engine, "reminders", None), "items", None) or []) if x.get("kind") != "job"]
            items = sorted(items, key=lambda x: str(x.get("at") or ""))[:8]
            if not items:
                return "Сейчас в делах ничего не стоит."
            return "Сейчас в делах (ближайшие): " + "; ".join(
                f"«{str(x.get('text') or '')[:60]}» — {str(x.get('at') or '')[:16].replace('T', ' ')}" + (" (повтор)" if x.get("repeat") else "")
                for x in items) + "."
        if dom == "tasks":
            tm = getattr(engine, "tasks", None)
            run = [t for t in (tm.list() if tm is not None else []) if str(t.get("status") or "") in ("running", "waiting", "paused")][:5]
            head = ("Это большая работа — делай её фоновой задачей (start_task): цель, папка, что сделать; удалять — только после "
                    "«да» человека, в корзину. Не проси «да» на то, чтобы просто посмотреть, и не пиши «нашла», пока задача не сделала.")
            return head + (" Сейчас идут задачи: " + "; ".join(f"«{str(t.get('title') or '')[:60]}»" for t in run) + "." if run else "")
        if dom == "mail":
            m = getattr(engine, "mail", None)
            on = True if m is None else bool(m.configured())
            return ("Почта подключена." if on else "Почта НЕ подключена: письма не читаются и не отправляются. Скажи это прямо; "
                    "подключить — студия → «Подключение» → «Почта». Текст письма можешь написать в ответе, но не говори «отправила».")
        if dom == "skills":
            # стенд 08.12 («Я создал навык по проводке — прочитай»; его нет): 0–3 из 5 — пустой run_command и «нажми
            # Выполнить» вместо правды. Свои навыки — списком: какого нет, того нет
            sk = getattr(engine, "skills", None)
            if sk is None:
                return ""
            mine = [x for x in sk.catalog() if not x.get("builtin") and not x.get("plugin") and x.get("enabled", True)]
            if not mine:
                return ("Своих навыков у пользователя нет (только встроенные). Если он говорит, что создал навык, — скажи прямо, "
                        "что не нашла его, и предложи создать или прислать файл; не проси «да» на поиск и не запускай команды.")
            return ("Свои навыки пользователя: " + "; ".join(f"«{x['title'] or x['name']}» ({x['name']})" for x in mine[:20])
                    + ". Прочитать — use_skill с именем; названного нет в списке — так и скажи, не ищи командами и не проси «да».")
        if dom == "close":
            c = getattr(engine, "close", None)
            if c is None:
                return ""
            st = c.state()
            names = [str(p.get("name") or "")[:30] for p in st.get("people") or [] if p.get("name")]
            groups = [str(g.get("name") or "")[:30] for g in st.get("groups") or [] if g.get("name")]
            if not names and not groups:
                return ("В «Близких» никого нет: написать или позвонить через Dewiar некому. Скажи это прямо и предложи пригласить "
                        "(студия → «Близкие» → «Пригласить»); не говори «передала».")
            return ("В «Близких»: " + ", ".join(names[:20]) + (f"; группы: {', '.join(groups[:6])}" if groups else "")
                    + ". Кого здесь нет — тому через Dewiar не написать: скажи прямо, не говори «передала».")
    except Exception:  # noqa: BLE001 — состояние не узнать — эксперт работает и без него
        return ""
    return ""

