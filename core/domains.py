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
    # «прикинь», «сложи» — посчитать (1.2.8: «Прикинь бюджет: билеты 1200 и отель 3400» уходило эксперту денег без calc)
    "info": r"погод|температур|градус|дожд|зонт|найди|поищи|в интернете|что такое|кто такой|сколько будет|посчитай|"
            r"прикинь(?:те)?(?=[^.!?]*(?:\d|сколько|сумм|стоимост|бюджет|итог))(?![^.!?]*(?:потратил|трачу))|"
            r"(?:сложи|умножь|подели|раздели)(?:те)?(?![а-яё])(?=[^.!?]*(?:\d|один|два|две|три|четыр|пят|шест|сем|восем|девят|десят|сто|тысяч))|"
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
# что пишут, когда «напиши» — сочинить (а не написать человеку в «Близкие»): тексты, стихи, код, части речи-описания
_WRITE_WHAT = (r"(?:письм|заметк|стать|текст|пост|код|стих|стиш|сочинени|рассказ|сказк|песн|поздрав|тост|резюме|эссе|отзыв|"
               r"план(?:\b|ы|ов)|программ(?!ист)|скрипт|функци|сценари(?!ст)|сценк|анекдот|шутк|истори(?!к)|пример|список|ответ|"
               r"абзац|слоган|описани|инструкци|речь|доклад|реферат|загадк|рецепт|объявлени|рэп|хайку|хокку|сонет|басн|"
               r"роман(?:\b|с|а\b)|повест|глав[уы]?\b|оду\b|частушк|колыбельн|пожелани|приглашени|благодарност|комплимент|"
               r"девиз|лозунг|цитат|конспект|пересказ|перевод(?!чик)|формул|запрос|заголов|названи|подпис|фраз|предложени|"
               r"диалог|молитв|акрости|лимерик|итог|вывод|строк|строч|пар[уы] (?:строк|слов|фраз)|несколько|"
               r"коротк(?:ий|ое|ую|ая|ие|о)\b|небольш|красив|смешн|весел(?:ый|ое|ую|ая|ые)\b|грустн|длинн|нов(?:ый|ое|ую|ая|ые)\b|"
               r"как\b|что\b|почему|зачем|про\b|об?\b|на тему|по\b|sql|python|питон|html|css|js\b|bash|regex|регуляр)"
               # фамилия или должность адресата («Новосёлову», «Коротковой», «программисту», «главврачу») — человеку
               r"(?!\w*(?:ову|еву|ину|ыну|овой|евой|иной|исту|чику|ику|врачу)\b)")
HEAD = [
    ("reminders", r"напомни|поставь (?:напоминани|будильник|таймер)|заведи (?:будильник|таймер)|разбуди|"
                  r"(?:какие|что) (?:у меня )?(?:дела|в делах|на (?:сегодня|завтра))|перенеси (?:напоминани|встреч|звонок|дел)|"
                  r"отмени (?:напоминани|будильник|таймер)|посмотри (?:мои )?дела|мои дела|"
                  # ревью 1.2.6 (№1413): «запиши в планы 28 числа в 10 утра…» — дело, а не заметка
                  r"запиши в (?:мои |наши )?(?:планы|дела)\b"),
    ("notes", r"запиши(?! (?:трат|расход|в (?:мои |наши )?(?:планы|дела)\b|в календар|в папку|в файл|в сделанн|в выполненн))|сделай заметку|создай заметку|добавь в (?:список|заметк)|что в (?:списке|заметк)|вычеркни|"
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
    # 1.2.8 (прогон prefix_audit: «Напиши стих про осень» → эксперт «Близкие», у модели два действия): «напиши» + что
    # написать (стих, сказку, код, поздравление…) или «напиши мне» — сочинить, а не написать человеку; класс — _WRITE_WHAT
    ("close", r"напиши (?!(?:-?ка |пожалуйста |быстро |скорее )?(?:мне|нам|" + _WRITE_WHAT + r"))\w+|позвони|набери|передай|отправь (?:сообщение|смс)|"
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


def measure(ask, offered, called, layers=True):
    """Ход -> {pred, dom, one, hit, top, off, use}: какие направления угаданы словами, какие вызваны делом."""
    lay = sorted(layer_of(ask)) if ask and layers else []   # 12.12: разборы слоёв — тоже «угадали» (если ими выбирают)
    pred = lay + [p for p in predict(ask) if p not in lay]
    dom = sorted({d for d in (of_tool(c) for c in called or ()) if d})
    return {"pred": pred, "dom": dom, "one": len(dom) == 1, "hit": bool(dom) and set(dom) <= set(pred),
            "top": len(dom) == 1 and bool(pred) and pred[0] == dom[0],
            "off": len([x for x in offered or () if x not in META]), "use": len({c for c in called or () if of_tool(c)})}


# Эксперт (план 06.12, этап 1, шаг 2): направления, где ход можно отдать модели только с их действиями
EXPERTS = frozenset({"reminders", "notes", "info", "money", "memory", "music", "player", "mail", "close", "tasks"})


BY_WORDS = frozenset({"reminders", "notes", "info", "money", "memory", "mail"})


# вторая просьба после «, / и / а потом / затем …» — глаголом или вопросом: «включи музыку и напомни через 20 минут»
_SECOND = None


def _two_asks(text):
    """В фразе вторая просьба (проверяющий 1.1.78: «Включи джаз и поставь таймер», «Потратил 20 на кофе, и какая погода?»)."""
    global _SECOND
    if _SECOND is None:
        verbs = _VERB.pattern.lstrip("^")
        _SECOND = re.compile(r"(?:[,;.!?]\s*(?:и\s+|а\s+)?(?:потом\s+|затем\s+|ещ[её]\s+|заодно\s+|также\s+)?|\s(?:и|а)\s+(?:потом\s+|затем\s+|ещ[её]\s+|заодно\s+|также\s+)?|"
                             r"\s(?:потом|затем)\s+)(?:" + verbs + r"|поставь|включи|разбуди|засеки|какая|какой|какие|сколько|когда|где|кто)(?![а-яё])", re.I)
    t = _LEAD.sub("", str(text or "").strip().lower().replace("ё", "е"))
    import money
    m = money.TAIL_LOG_RX.match(t.strip(" .!"))
    if m:                                      # «кофе за 5, запиши в расходы» — одна просьба: записать (пакет 1481)
        t = m.group("rest")
    # перед второй просьбой — хоть два слова первой («Э-э-э, напомни через час…» — одна просьба)
    return any(len(re.findall(r"[а-яa-z0-9][а-яa-z0-9-]*", t[:m.start()])) >= 2 for m in _SECOND.finditer(t))


# слова о музыке: без них «строгое» «включи …» — не музыка («включи свет в детской», «поставь попкорн», «детский режим»)
_MUSIC_W = re.compile(r"(?<![а-яё])(?:музык|музычк|радио|песн|трек|плейлист|станци|альбом|исполнител|мелоди|волн[уы]\b|звуки\s+(?:природы|дождя|моря|леса|океана|прибоя))", re.I)
_MUSIC_FILL = frozenset({"русский", "русскую", "русского", "мне", "немного", "хороший", "хорошую", "лёгкий", "легкий", "лёгкую",
                         "легкую", "какой-нибудь", "какую-нибудь", "старый", "старую", "что-нибудь", "что-то", "веселую", "весёлую"})
# у основ жанров с двойным смыслом («детск», «спокойн», «драм», «релакс», «медитац») — только «что-нибудь …» или слово о музыке
_GENRE_AMBIG = frozenset({"детск", "спокойн", "драм", "релакс", "медитац", "ретро", "класси"})
# кнопка плеера названа — «Паузу», «следующий трек»; одно «дальше» / «поехали» без открытого плеера — не плеер (engine_music explicit)
_PLAYER_W = re.compile(r"нажми|жми|кнопк|play|плей|играй|приостанов|трек|песн|композиц|некст|next|skip|скип|воспроизвед|проигрыв|пауз|музык|радио|громк", re.I)


def _music_claim(text, p, music):
    if p.get("op") in ("stop", "app", "ask") or p.get("service"):
        return p.get("op") != "stop" or bool(_MUSIC_W.search(text))
    if p.get("op") != "play":
        return False
    if _MUSIC_W.search(text):
        return True
    words = [w for w in re.findall(r"[a-zа-яё0-9-]+", str(p.get("query") or "").lower().replace("ё", "е"))]
    loose = any(w in ("что-нибудь", "что-то") for w in words)

    def genre(w):
        for k in music.GENRE_EN:
            if w.startswith(k) and len(w) - len(k) <= 3 and (loose or k not in _GENRE_AMBIG):
                return True
        return False
    return 0 < len(words) <= 3 and any(genre(w) for w in words) and all(genre(w) or w in _MUSIC_FILL for w in words)


def layer_of(text):
    """Направления, которые берут сами разборы одного слоя (те же, что у быстрых команд и телефона: money, capture, when,
    music) -> множество. Вычитание, шаг 2 (12.12): у слов «куда вопрос» и у разборов были разные мнения — «запиши в мои
    расходы 24 руб» слова отдавали «Заметкам» (эксперт видел только заметки), «поставь джаз» и «через 15 минут напомни» —
    никому (модель видела все 30 действий). На наборах фраз слоёв: дела 51 → 55 из 55, заметки 51 → 61 из 63, деньги
    47 → 73 из 73, музыка 4 → 42 из 46. Две просьбы в фразе — пусто (как head_of)."""
    import capture, money, music, when
    text = str(text or "")
    if not text.strip() or _two_asks(text):
        return set()
    out = set()
    try:
        r = money.parse(text, "BYN")
        if r and r.get("op") != "query":
            out.add("money")
    except Exception:  # noqa: BLE001 — разбор не должен ломать ход
        pass
    try:
        c = capture.parse(text)
        # «и ещё туда же яйца» — смысл по истории разговора (какой список): не повод сужать ход до заметок (ревью 1.1.90)
        if c and c.get("op") != "list_more" and not (c.get("op", "").startswith("list") and str(c.get("name") or "").lower() == "список дел"):
            out.add("memory" if c.get("op") == "fact" else "notes")
    except Exception:  # noqa: BLE001
        pass
    try:
        if when.parse(text):
            out.add("reminders")
        elif "notes" not in out and re.match(r"\W*(?:лира\W+)?запиши", text, re.I):
            from quality_answer import appt_ask              # «запиши встречу с Ирой на вторник в 12» — дело (владелец 12.12):
            if appt_ask(text):                               # разбор заметок её не берёт — эксперт «Дел», а не «Заметок»
                out.add("reminders")
    except Exception:  # noqa: BLE001
        pass
    try:
        p = music.parse(text, False, False)
        if p and _music_claim(text, p, music):
            out.add("music")
        elif not p and music.control(text) and _PLAYER_W.search(text):
            out.add("player")
    except Exception:  # noqa: BLE001
        pass
    return out


def expert_of(text, layers=False):
    """Направление эксперта для вопроса: слова дали ровно одно направление, и оно из EXPERTS. Иначе None — ход как раньше.
    layers — сначала разборы слоёв: взял ровно один — его направление."""
    if layers:
        got = layer_of(text)
        if len(got) == 1 and next(iter(got)) in EXPERTS:
            return next(iter(got))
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
    подтверждением человека), итоги месяца и «Платежи» (когда их пачка в ходе) остаются своими действиями."""
    return [money_spec] + [x for x in sub if spec_name(x) not in MONEY_REPLACES and spec_name(x) != "money"]


def with_dela(sub, dela_spec):
    """Эксперт дел при llm.dela (CORE2, шаг 3): вместо шести узких — одно «Дела»; календарь и дело по расписанию остаются."""
    return [dela_spec] + [x for x in sub if spec_name(x) not in DELA_REPLACES]


MAIL_REPLACES = frozenset({"read_emails", "read_email", "send_email", "manage_email", "mail_table"})


def with_mail(sub, mail_spec):
    """«Почта» (шаг 4 плана) вместо списка писем, письма целиком, отправки, удаления, спама, пересылки и таблицы.
    Рассылка (mailing) — своё действие: каждому своё письмо и пределы в день."""
    return [mail_spec] + [x for x in sub if spec_name(x) not in MAIL_REPLACES and spec_name(x) != "mail"]


MUSIC_REPLACES = frozenset({"play_music", "play_radio", "play_youtube", "yandex_music", "media_control", "set_volume"})


def with_music(sub, music_spec):
    """«Музыка» (шаг 4 плана) вместо радио, песни, YouTube, Яндекс Музыки, кнопок плеера и громкости."""
    return [music_spec] + [x for x in sub if spec_name(x) not in MUSIC_REPLACES and spec_name(x) != "music"]


TASKS_REPLACES = frozenset({"start_task", "task_status", "stop_task", "remove_task", "resume_task", "tell_task"})


def with_tasks(sub, tasks_spec):
    """«Задачи» (шаг 4 плана, 1.1.76) вместо запуска, статуса, остановки, продолжения, сообщения задаче и удаления."""
    return [tasks_spec] + [x for x in sub if spec_name(x) not in TASKS_REPLACES and spec_name(x) != "tasks"]


FILES_REPLACES = frozenset({"files_list", "read_file", "doc_find", "doc_replace", "archive_open", "ocr", "print_file", "delete_files"})


def with_files(sub, files_spec):
    """«Файлы» (шаг 4 плана, 1.1.76) вместо чтения файла, поиска и правки в документе, архива, распознавания, печати и
    удаления в корзину. Открыть папку (open_path), команды (run_command) — свои действия компьютера."""
    return [files_spec] + [x for x in sub if spec_name(x) not in FILES_REPLACES and spec_name(x) != "files"]


CLOSE_REPLACES = frozenset({"close_send", "close_read", "close_call"})


def with_close(sub, close_spec):
    """«Близкие» (вычитание, 1.1.83) вместо «написать», «прочитать» и «позвонить» близкому. Охраны — у узких: сообщение
    близкому после чужого текста — с «Выполнить?», файлы — по замку «только папка Dewiar»."""
    return [close_spec] + [x for x in sub if spec_name(x) not in CLOSE_REPLACES and spec_name(x) != "close"]


# Крупное действие — вид для модели, исполнение — узкое (CORE2, шаг 4, решение 10.12): op -> (узкое имя, аргументы).
# Охраны _use_tool (время «через 20 минут», «перенеси» — перенос, «не просили записывать», вложения), журнал хода,
# быстрые подтверждения, факты в истории, события окнам — по узким именам, как всегда. Одна таблица и для t_dela / t_notes /
# t_money (крупное без хода) — второй реализации нет
def _keep(a, *keys):
    return {k: a[k] for k in keys if a.get(k) not in (None, "")}


def _schema(name, a):
    """Аргументы крупного -> только те, что знает узкое (ревью: чужой ключ «text» уходил в недостающий kind — «вид: кофе»);
    запись траты без kind — расход, как было у t_money."""
    import tools
    props = ((tools.TOOLS.get(name) or ("", {}))[1] or {}).get("properties") or {}
    out = {k: v for k, v in a.items() if k in props and v not in (None, "")}
    if name == "money_add" and not out.get("kind"):
        out["kind"] = "expense"
    if name == "money_add" and not out.get("note") and a.get("text"):
        out["note"] = a["text"]                     # «что именно» модель назвала text — не теряем
    if name in ("remove_task", "stop_task", "resume_task", "tell_task") and not out.get("name"):
        # отчёт №1589 (25.12): «Удали эту задачу» — девять вызовов подряд с пустым name: название пришло другим ключом и терялось.
        # id — только точный; иначе title / task. Свободный текст названием не считаем: удаление — без корзины (рецензия 1.2.26)
        tid = str(a.get("id") or "").strip()
        alt = tid if re.fullmatch(r"[0-9a-f]{8}", tid) else next((str(a[k]).strip() for k in ("title", "task") if isinstance(a.get(k), str) and a[k].strip()), "")
        if alt:
            out["name"] = alt
    return out


def _dela_list(a):
    when = str(a.get("when") or "").lower()
    if re.search(r"сделан|сделал|выполнен|итог|достижен|\bdone\b|completed", when, re.I):   # как DONE_WHEN_RX на телефоне
        return "done_report", {"days": 7 if "недел" in when else 1}
    return "list_reminders", {}


LOWER = {
    "dela": {"add": lambda a: ("set_reminder", _keep(a, "text", "when", "in_minutes", "at", "repeat", "_guessed")),
             "move": lambda a: ("change_reminder", {"id": a.get("find") or a.get("id"), "text": a.get("find") or a.get("text"),
                                                    **_keep(a, "when", "new_text", "only_new")}),
             "cancel": lambda a: ("cancel_reminder", {"id": a.get("find") or a.get("id") or a.get("text")}),
             "done": lambda a: ("mark_done", {"items": a.get("items") or a.get("text") or a.get("find"), **_keep(a, "undo")}),
             "list": _dela_list},
    "notes": {"find": lambda a: ("find_notes", {"query": a.get("query") or a.get("text") or a.get("title") or a.get("note") or "", **({"part": a["part"]} if a.get("part") else {})}),
              "add": lambda a: ("update_note", {"note": a.get("note") or a.get("title") or "", "text": a.get("text", ""),
                                                **_keep(a, "where")}),
              "edit": lambda a: ("update_note", {"note": a.get("note") or a.get("title") or "", "text": a.get("text", ""), "old": a.get("old") or "",
                                                 "edit": True}),
              "new": lambda a: ("save_note", {"title": a.get("title", ""), "text": a.get("text", ""), "folder": a.get("folder", "")})},
    "money": {op: (lambda n: lambda a: (n, _schema(n, a)))(n)
              for op, n in (("add", "money_add"), ("find", "money_find"), ("report", "money_report"))},
    "music": {"radio": lambda a: ("play_radio", _keep(a, "query", "url")),
              "song": lambda a: ("play_music", {"query": a.get("query") or a.get("url") or ""}),
              "video": lambda a: ("play_youtube", {"query": a.get("query") or a.get("url") or ""}),
              "yandex": lambda a: ("yandex_music", {"query": a.get("query") or a.get("url") or ""}),
              **{b: (lambda b: lambda a: ("media_control", {"action": b}))(b)
                 for b in ("play", "pause", "next", "previous", "stop")},
              "volume": lambda a: ("set_volume", _keep(a, "percent", "change", "mute"))},
}
LOWER["mail"] = {"list": lambda a: ("read_emails", _schema("read_emails", a)), "read": lambda a: ("read_email", _schema("read_email", a)),
                 "send": lambda a: ("send_email", _schema("send_email", a)),
                 **{x: (lambda x: lambda a: ("manage_email", dict(_schema("manage_email", a), action=x)))(x)
                    for x in ("delete", "spam", "forward")},
                 "table": lambda a: ("mail_table", _schema("mail_table", a))}
# «Задачи» и «Файлы» (1.1.76): исполняют прежние узкие — подтверждение папок и сети у start_task / tell_task, корзина у
# delete_files (с «да» человека) — как было
LOWER["tasks"] = {"start": lambda a: ("start_task", _schema("start_task", a)), "status": lambda a: ("task_status", {}),
                  "stop": lambda a: ("stop_task", _schema("stop_task", a)), "resume": lambda a: ("resume_task", _schema("resume_task", a)),
                  "tell": lambda a: ("tell_task", _schema("tell_task", a)), "remove": lambda a: ("remove_task", _schema("remove_task", a))}
LOWER["files"] = {"list": lambda a: ("files_list", _schema("files_list", a)), "read": lambda a: ("read_file", _schema("read_file", a)), "find": lambda a: ("doc_find", _schema("doc_find", a)),
                  "replace": lambda a: ("doc_replace", _schema("doc_replace", a)), "unzip": lambda a: ("archive_open", _schema("archive_open", a)),
                  "ocr": lambda a: ("ocr", _schema("ocr", a)), "print": lambda a: ("print_file", _schema("print_file", a)),
                  "delete": lambda a: ("delete_files", {"paths": a.get("paths") or ([a["path"]] if a.get("path") else [])})}
# «Близкие» (1.1.83): исполняют прежние узкие — «Выполнить?» после чужого текста, замок папки для файлов — как было
# рецензия 1.1.83: кому — to или who, как назвала модель (как bigLower на телефоне): read без who читал бы всех
_to = lambda a: dict(a, to=a.get("to") or a.get("who") or "")  # noqa: E731
LOWER["close"] = {"send": lambda a: ("close_send", _schema("close_send", _to(a))),
                  "read": lambda a: ("close_read", _schema("close_read", dict(a, who=a.get("who") or a.get("to") or ""))),
                  "call": lambda a: ("close_call", _schema("close_call", _to(a)))}
BIG_NAMES = frozenset(LOWER)
# крупные, у которых своей реализации нет — только вид для модели: опускаются в узкие всегда (даются вместо узких в каждом ходе)
VIEW_ONLY = frozenset({"music", "mail", "tasks", "files", "close"})
# итог этих узких — содержимое (файл, письмо): имена в нём — чужие слова, не переписываем (рецензия 1.1.76)
CONTENT_TOOLS = frozenset({"read_file", "doc_find", "ocr", "archive_open", "read_email", "read_emails", "mail_table"})


def lower(call):
    """Вызов модели -> вызов, который исполняется: крупное с известным op — узкое (копия с полем _as — как звала модель,
    _op — что просили); остальное — тот же объект."""
    n = str(call.get("name") or "")
    a = call.get("args")
    if n not in LOWER or not isinstance(a, dict):
        return call
    op = str(a.get("op") or "").strip().lower()
    if op == "prev":
        op = "previous"
    if op not in LOWER[n]:
        return call
    name, args = LOWER[n][op](a)
    if a.get("_truncated"):
        args["_truncated"] = True                  # охрана «аргументы оборвались» — и для крупного
    return dict(call, name=name, args=args, _as=n, _op=op)


# узкое -> как его назвать модели, у которой вместо него крупное (правила действий, подсказки проверок)
AS_BIG = {"set_reminder": "dela (op add)", "list_reminders": "dela (op list)", "change_reminder": "dela (op move)",
          "cancel_reminder": "dela (op cancel)", "mark_done": "dela (op done)", "done_report": "dela (op list, when «что сделано»)",
          "save_note": "notes (op new)", "update_note": "notes (op add)", "find_notes": "notes (op find)",
          "money_add": "money (op add)", "money_find": "money (op find)", "money_report": "money (op report)",
          "play_radio": "music (op radio)", "play_music": "music (op song)", "play_youtube": "music (op video)",
          "yandex_music": "music (op yandex)", "media_control": "music (op play, pause, next, previous, stop)",
          "set_volume": "music (op volume)", "read_emails": "mail (op list)", "read_email": "mail (op read)",
          "send_email": "mail (op send)", "manage_email": "mail (op delete, spam, forward)", "mail_table": "mail (op table)",
          "start_task": "tasks (op start)", "task_status": "tasks (op status)", "stop_task": "tasks (op stop)",
          "resume_task": "tasks (op resume)", "tell_task": "tasks (op tell)", "remove_task": "tasks (op remove)",
          "files_list": "files (op list)", "read_file": "files (op read)", "doc_find": "files (op find)", "doc_replace": "files (op replace)",
          "archive_open": "files (op unzip)", "ocr": "files (op ocr)", "print_file": "files (op print)",
          "delete_files": "files (op delete)", "close_send": "close (op send)", "close_read": "close (op read)",
          "close_call": "close (op call)"}
_NARROW_BIG = {n: b for b, reps in (("dela", DELA_REPLACES), ("notes", NOTES_REPLACES), ("money", MONEY_REPLACES),
                                     ("music", MUSIC_REPLACES), ("mail", MAIL_REPLACES), ("tasks", TASKS_REPLACES),
                                     ("files", FILES_REPLACES), ("close", CLOSE_REPLACES)) for n in reps}


# вычитание (1.1.81): правила этих узких — теперь в описании крупного (data/skills.json: план на день, встреча со временем,
# «в календарь — только если сказали», связи заметок…). Крупное в ходе — правило в подсказку не идёт
SKILL_RULES = {"dela": ("set_reminder", "mark_done", "done_report"), "notes": ("save_note",),
               "money": ("money_add", "money_report", "money_find"),
               "tasks": ("start_task",)}            # 1.1.83: «большое — задачей, результат-файл — задачей» — в описании «Задач»


# и узкие, чьё правило целиком перенесено в их собственное описание (core/tools.py): «СЧЁТ», «КАРТИНКИ»
DESC_RULES = {"calc", "show_images", "remember", "write_diary"}   # 1.1.83: «запомни сразу», «свой дневник» — в описаниях


def rule_in_skill(keys, names):
    """Правило с действиями keys уже в описании крупного из names (ход) или в описании самих узких -> True."""
    if keys and all(k in DESC_RULES for k in keys):
        return True
    return bool(keys) and any(b in names and all(k in narrow for k in keys) for b, narrow in SKILL_RULES.items())


def narrow_of_big(names):
    """Имена действий хода -> они же и узкие, которые заменены крупными (правила к узким нужны и крупному)."""
    names = set(names or ())
    return names | {n for n, b in _NARROW_BIG.items() if b in names}


def as_big(text, names):
    """Текст правил или подсказки проверки: узкие имена, вместо которых в ходе крупные, — именами крупных с op."""
    names = set(names or ())
    if not text or not names & BIG_NAMES:
        return text
    big = {n: AS_BIG[n] for n, b in _NARROW_BIG.items() if b in names and n in AS_BIG and n not in names}
    if not big:
        return text
    # рецензия 1.1.76: путь, ссылка, имя файла — не вызов («Входящие/ocr.pdf», «tesseract-ocr», «~/ocr/»); точка в конце
    # фразы («вызови start_task.») — по-прежнему имя
    new = re.sub(r"(?<![\w/\\.\-])(" + "|".join(sorted(map(re.escape, big), key=len, reverse=True)) + r")(?![\w]|[./\\\-][\w])",
                 lambda m: big[m.group(1)], text)
    if new == text:
        return text                                   # итог действия (outcome.Done) с данными — как есть (1.2.7)
    o = getattr(text, "out", None)
    return __import__("outcome").Done(new, **o) if isinstance(o, dict) else new


_DELA_MISS = ("Не нашёл", "Подходит несколько", "Что изменить")


def after(run, out, ctx):
    """Итог узкого -> итог крупного: состояние мира после (дела впереди, деньги за месяц), подсказки — в словах крупного."""
    big, op = run.get("_as"), run.get("_op")
    if not big or not isinstance(out, str):
        return out
    if big == "dela":
        if out.startswith(_DELA_MISS):
            return out.replace("посмотри list_reminders и возьми id", "посмотри dela(op=list) и возьми id в find")
        if op in ("add", "move", "cancel") and not out.startswith(("Ошибка", "Инструмент", "Не ")) and "на паузе" not in out[:160]:
            from tools_remind import dela_state
            return out + " " + dela_state(ctx)
    if big == "money" and op == "add" and out.startswith("Записано"):
        from tools_money import money_state
        st = money_state(ctx)
        return out + (" " + st if st else "")
    return out


def run_big(name, a, ctx):
    """Крупное без хода (эксперт, проверки): узкое по таблице напрямую + состояние после. Неизвестный op — None."""
    import tools
    lc = lower({"name": name, "args": a})
    if lc.get("_as") != name:
        return None
    out = tools.TOOLS[lc["name"]][3]({k: v for k, v in lc["args"].items() if not k.startswith("_trunc")}, ctx)
    return after(lc, out, ctx)


def music_bad_op(a):
    """«Музыка» с неизвестным op дошла до исполнения — честная подсказка модели (известные op опускаются в узкие)."""
    return ("Ошибка: op — что сделать: radio (радио здесь), song (песня), video (YouTube), yandex (Яндекс Музыка), play, pause, "
            "next, previous (кнопки плеера), stop (выключить радио), volume (громкость). Ничего не включено.")


# План «Стабильно», шаг 4 (1.2.0): крупные действия — в каждом ходе, а не только у эксперта. Слова угадывают направление
# в 25 % ходов (пакет 10.12), остальные 75 % видели россыпь узких (в среднем 48 действий). Переключатели llm.big_all и
# свой у каждого крупного (dela, notes1, money1…) — в коде с 1.2.8 («Порядок в переключателях»): включены всем с 1.1.74
BIG = (("dela", DELA_REPLACES, with_dela), ("notes", NOTES_REPLACES, with_notes),
       ("money", MONEY_REPLACES, with_money), ("music", MUSIC_REPLACES, with_music),
       ("mail", MAIL_REPLACES, with_mail), ("tasks", TASKS_REPLACES, with_tasks),
       ("files", FILES_REPLACES, with_files), ("close", CLOSE_REPLACES, with_close))


# крупное действие с op — то же, что узкое: проверки хода («поставила напоминание без set_reminder», «записала трату без
# money_add») смотрят на имена узких; без этого у своей модели (старый каскад проверок) вызов «Дела» считался «не вызвала»
def call_names(calls):
    """Имена вызовов хода -> множество: само имя и, для крупного с op, имя того узкого, что сделано."""
    out = set()
    for c in calls or ():
        n = str(c.get("name") or "")
        out.add(n)
        lc = lower(c)
        if lc is not c:
            out.add(lc["name"])
    return out


def big_swap(specs, get, kids=False):
    """Действия хода -> те же, но узкие «Дел», «Заметок», «Денег», «Музыки» заменены крупными (если узкие в ходе есть).
    get(section, key) — прежняя подпись (переключатели — в коде с 1.2.8). Узких нет (беседа, другое направление) —
    как было. kids — детский режим или дело по расписанию: как было (набор ребёнка узкий и проверенный — крупное умеет
    больше: YouTube, перенос, правка; поручения дел по расписанию и их «молчи, если нового нет» знают узкие имена)."""
    if not specs or kids:
        return specs
    import tools
    have = {spec_name(x) for x in specs}
    for big, replaces, _swap in BIG:
        if have & replaces and big in tools.TOOLS:
            d, p = tools.TOOLS[big][:2]
            specs = _in_place(specs, {"name": big, "description": d, "parameters": p}, replaces)
    # рецензия 1.1.76: «…не командой, а start_task» в описании run_command — именами крупных, что есть у модели; в каждом
    # ходе одинаково (описание не меняется от хода к ходу — кэш начала запроса)
    names = {spec_name(x) for x in specs} | big_on(get)
    return [dict(x, description=as_big(x["description"], names)) if isinstance(x.get("description"), str) else x for x in specs]


def _in_place(specs, spec, replaces):
    """Крупное — на место первого узкого, что оно заменяет (не в начало, как у эксперта): набор действий в разговоре
    только растёт, новое — в конце, и начало запроса у сервера модели остаётся в кэше (prefix_cache1104, 1.1.74)."""
    out, put = [], False
    for x in specs:
        if spec_name(x) in replaces or spec_name(x) == spec["name"]:
            if not put:
                out.append(spec)
                put = True
            continue
        out.append(x)
    return out


def big_on(get):
    """Какие крупные есть (get — прежняя подпись) — для правил подсказки: имена в них одни и те же в
    каждом ходе, есть ли крупное в этом ходе или нет (иначе правила меняются от хода к ходу и кэш подсказки у сервера
    модели не работает — prefix_cache1104, prompt_cache087)."""
    import tools
    return {big for big, _r, _s in BIG if big in tools.TOOLS}


def narrow(specs, dom):
    """Действия хода — только направления dom (и more_tools — выход ко всем). -> список или None, если своих нет."""
    # «Платежи» — своя пачка по словам о счетах (1.1.78), но у эксперта денег — свои, когда они в ходе
    # музыка и плеер — вместе: без крупной «Музыки» (детский режим) у эксперта музыки — и кнопки плеера
    doms = {"money": {"money", "bills"}, "music": {"music", "player"}, "player": {"player", "music"}}.get(dom, {dom})
    sub = [x for x in specs or () if of_tool(spec_name(x)) in doms or spec_name(x) == "more_tools"]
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

