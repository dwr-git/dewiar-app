"""Правила ответа (чистое ядро, 1.0.10 — docs/CORE_PLAN.md): распознавание просьб регулярками (*_RX) и помощники,
по которым движок решает, что подсказать модели и что сделать без неё: дата и год, приватность, диск, темп речи, «сделала» без
действия (honest_rest), окно команды. Каждое правило — с номером жалобы или экзамена в комментарии над ним.
Читает их core/engine_answer.py и примеси answer_*.py; прежние имена engine_answer.X на месте."""
from engine_base import *  # noqa: F401,F403 — общие импорты и помощники движка

# инструменты «узнать» (не «сделать»): после них ответ без слов — не ответ, «Готово.» вместо сути не подставляем
# вопрос о данных и приватности (харнесс, шаг 2: «Ваши данные» — справкой только к таким вопросам)
# «Говори помедленнее» (идея №257, 15.11: «озвучка звучит очень быстро, она не может себя замедлить»; курс «Неделя с Лирой»
# это обещал): короткая просьба о темпе — без модели, «Голос» → «Темп речи» на шаг
SPEED_RX = re.compile(r"(?i)^(?:(?P<who>[а-яё]+)(?P<sep>[,!]?)\s+)?(?:(?:говори|говорите|разговаривай|читай|можно|пожалуйста)\s+)*"
                      r"(?:(?:по)?(?P<how>медленнее|быстрее)|не\s+так\s+(?P<notfast>быстро))(?:\s*,?\s*(?:пожалуйста|говори|пожалуй))*\s*[.!?]*$")
# «Сколько места на диске?» — числа сразу, без модели (экзамен 1.0.5 disk_free_real_call: своя модель отвечала 89 с, вызвала
# run_command пустым и написала «команда df -h готова, жду вашего да»)
DISK_ASK_RX = re.compile(r"(?i)^(?:[а-яё]+[,!]\s+)?(?:проверь|посмотри|скажи|узнай)?[,\s]*(?:сколько|много ли|есть ли)\s+(?:ещё\s+|еще\s+|осталось\s+)?"
                         r"(?:свободного\s+)?мест[ао]\s+(?:осталось\s+)?(?:на|в)\s+(?:моём\s+|моем\s+|этом\s+)?(?:диске|компьютере|компе)"
                         r"(?:\s+(?:этого|моего)\s+компьютера)?\s*[?.!]*$")
SONGS_ASK_RX = re.compile(r"(?i)(?:плейлист|подбери|посоветуй|предложи|составь|назови)\s+(?:\w+\s+){0,3}(?:пес[ен]|песн|трек|музык|композиц)|плейлист")
BIG_PC_RX = re.compile(r"(?i)(?:проанализируй|изучи|осмотри|разбери|просканируй|наведи\s+порядок)\s+(?:\w+\s+){0,3}"
                       r"(?:компьютер|комп\b|пк\b|папк|диск|файл)[^.?!]{0,80}(?:структур|порядок|разлож|предлож|покажи)")
def honest_rest(ask, answer):
    """№782: длинный ответ, где модель «сделала» без действия, -> он же без фраз о сделанном и без прошлого отказа."""
    from quality import PROMISE_GIVEUP, action_claim, saved_claim
    from quality_answer import unquoted
    body = str(answer or "").replace(PROMISE_GIVEUP, " ")
    keep = []
    for sent in re.split(r"(?<=[.!?…])\s+", body):
        if not sent.strip():
            continue
        if action_claim(ask, sent, set()) or saved_claim(ask, sent, set()) or re.search(
                r"(?i)(?<![а-яё])(?:готово|вызываю|вызвала|вызвал|выполняю|обновляю|устанавливаю|создаю|обновлен\w*|обновлён\w*|"
                r"создан\w*|установлен\w*|исправляю это)(?![а-яё])", unquoted(sent)):
            continue
        keep.append(sent.strip())
    return " ".join(keep).strip()


def shown_q(text):
    """Вопрос для «Пульта»: без вложений и служебного, одной строкой до 160 знаков."""
    return " ".join(str(text or "").split("\n\nВложения:")[0].split())[:160]


PRIVACY_ASK_RX = re.compile(r"(?i)конфиденциальн|приватн|персональн\w* данн|(?:мо[иё]|наш)\w* данн|данн\w* (?:хран|уход|передаёт|передает)|"
                            r"кто (?:видит|читает|слышит)|где хран|куда (?:уход|отправ|передаёт|передает)|слива|утеч|шифру|"
                            r"безопасн\w* (?:ли|данн)|152-?фз|gdpr|privacy|(?:хран|сохраня)\w*.{0,25}(?:разговор|переписк)|облак\w* видит")
# вопрос про даты и сроки — тогда к нему справка «ближайшие дни» и «считай calc» (_turn_context)
DATE_ASK_RX = re.compile(r"дн(я|ей|и|ём)\b|недел|понедельник|вторник|сред[уыа]|четверг|пятниц|суббот|воскресен|завтра|послезавтра|"
                         r"числ[оа]|дат[аыуе]|когда|сколько.{0,20}(дн|недел|месяц|осталось)|через\s+\d|рождени|праздник|"
                         r"январ|феврал|март|апрел|ма[йя]\b|июн|июл|август|сентябр|октябр|ноябр|декабр|\d{1,2}[./]\d{1,2}", re.I)
# №510 (03.11): «с 1 по 14 января» в ноябре 2026 — Лира искала и писала «января 2026 года», а это уже прошло. Месяц без
# года — ближайший будущий; к вопросу — какой это год, чтобы и в поиске, и в ответе был верный.
_MONTH_RX = [(i + 1, re.compile(rx, re.I)) for i, rx in enumerate((
    r"январ", r"феврал", r"(?<![а-яё])март", r"апрел", r"(?<![а-яё])ма[йяе](?![а-яё])", r"(?<![а-яё])июн",
    r"(?<![а-яё])июл", r"август", r"сентябр", r"октябр", r"ноябр", r"декабр"))]


_MONTH_NOM = ("январь", "февраль", "март", "апрель", "май", "июнь", "июль", "август", "сентябрь", "октябрь", "ноябрь", "декабрь")


def month_years(text, now):
    """Месяцы в вопросе без года -> «Даты без года — ближайшие будущие: январь — 2027 года.» или ""."""
    t = text or ""
    if re.search(r"(?<!\d)(?:19|20)\d\d(?!\d)", t):
        return ""                                       # год назван — как сказано
    got = []
    for m, rx in _MONTH_RX:
        if rx.search(t):
            y = now.year + 1 if m < now.month else now.year
            got.append(f"{_MONTH_NOM[m - 1]} — {y} года")
    if not got:
        return ""
    return ("Даты без года — ближайшие будущие (прошедшие в этом году — уже следующий год): " + ", ".join(got) +
            ". Этот год пиши и в запросах поиска, и в ответе.")


def month_year_wrong(ask, answer, now=None):
    """Спросили месяц без года (ноябрь 2026, «с 1 по 14 января»), а в ответе этот месяц с прошедшим годом («январь 2026»)
    -> подсказка переделать или "" (экзамен 0.99, 15.11: подсказка «январь — 2027» была, а после долгого поиска ответ —
    «на январь 2026 года»)."""
    now = now or datetime.now()
    t = ask or ""
    if not answer or re.search(r"(?<!\d)(?:19|20)\d\d(?!\d)", t):
        return ""
    for m, rx in _MONTH_RX:
        if not rx.search(t):
            continue
        y = now.year + 1 if m < now.month else now.year
        for mm in re.finditer(r"(" + rx.pattern + r")[а-яё]*\s+((?:19|20)\d\d)", answer, re.I):
            if int(mm.group(2)) < y:
                return (f"ПРОВЕРКА: «{mm.group(0)}» — этот месяц уже прошёл. Спрашивали про ближайший: {_MONTH_NOM[m - 1]} {y} года. "
                        f"Ответь ещё раз про {_MONTH_NOM[m - 1]} {y}, тем же содержанием, с верным годом.")
    return ""


POEM_READ_RX = re.compile(r"(?:прочитай|прочти|продекламируй|расскажи|найди|зачитай|процитируй)\s+(?:мне\s+|нам\s+)?(?:\w+\s+){0,3}?"
                          r"(?:стих|басн|поэм)|(?:стих|басн|поэм)\w*\s.{0,120}?(?:прочитай|прочти|продекламируй|зачитай|процитируй)", re.I)


def poem_unsourced(ask, answer, called=()):
    """«Прочитай стихотворение Некрасова „Однажды в студёную…“ целиком» — точный текст только из найденного (экзамен 0.99,
    15.11: модель «прочитала» по памяти, наполовину сочинив). Не искала и не читала страницу, а в ответе стихи -> подсказка."""
    if not answer or not POEM_READ_RX.search(ask or "") or re.search(r"напиши|сочин|придумай", ask or "", re.I):
        return ""
    if set(called or ()) & {"web_search", "read_webpage", "search_documents", "find_notes"}:
        return ""
    if len([ln for ln in answer.splitlines() if ln.strip()]) < 4:
        return ""
    return ("ПРОВЕРКА: точный текст стихотворения по памяти не пересказывай — он выходит с ошибками и выдуманными строками. "
            "Найди его: web_search (название и автор + «текст»), затем read_webpage найденной страницы, и прочитай текст оттуда "
            "слово в слово. Не нашлось — честно скажи, что текста под рукой нет.")


# №738 (15.11, телефон, персонаж-юрист): «Поясни про главу 39 ГК РФ» — по памяти «Ограничение дееспособности», а это
# «Возмездное оказание услуг». Номер статьи или главы и кодекс (закон) в вопросе — отвечаем по найденному тексту
LAW_REF_RX = re.compile(r"(?:стат(?:ья|ьи|ью|ье|ей)|ст\.|глав(?:а|ы|у|е|ой)|пункт|п\.)\s*№?\s*\d+", re.I)
LAW_CODE_RX = re.compile(r"\b(?:ГК|УК|КоАП|ТК|НК|ЖК|СК|АПК|ГПК|УПК|ЗК|БК|ГрК|КАС)\b|кодекс|конституц|\d+\s*-\s*ФЗ|федеральн\w*\s+закон|\bзакон\w*\s+(?:о|об)\b", re.I)


def law_unsourced(ask, answer, called=()):
    """Вопрос про статью или главу закона (кодекса) — ответ только по найденному тексту закона, не по памяти (№738)."""
    a = ask or ""
    if not answer or len(answer) < 160 or not LAW_REF_RX.search(a) or not LAW_CODE_RX.search(a):
        return ""
    if set(called or ()) & {"web_search", "read_webpage", "search_documents", "find_notes", "ask_knowledge"}:
        return ""
    return ("ПРОВЕРКА: номера статей и глав законов по памяти путаются — так легко выдать чужую главу за нужную. Найди текст: "
            "web_search (например «глава 39 ГК РФ» — consultant.ru или garant.ru), затем read_webpage найденной страницы, и отвечай "
            "по найденному: как называется глава (статья), что она регулирует; источник назови. Не нашлось — честно скажи.")


# №390: вопрос про фоновые задачи («задача работает?», «почему не запущена», «что с заданием») — к нему их настоящее состояние
TASK_ASK_RX = re.compile(r"задач|задани|фонов|застрял|выполня(?:ется|ешь|ет)|запущ|работает ли|что с (?:ней|ним)", re.I)
def _no_money(e):
    """Ошибка «на ключе нет денег» (сбой 04.11: 27 раз) — повтор того же запроса без действий её не исправит."""
    from llm import NO_MONEY_TEXT
    return NO_MONEY_TEXT[:40] in str(e)


TALER_RX = re.compile(r"талер", re.I)     # №542: вопрос о талерах — к нему настоящий счёт облака (_taler_now)


# №551: «может, тебе дать доступ», «стоишь на одном месте» — пока идёт задача, это про неё: её состояние и tell_task
TASK_GIVE_RX = re.compile(r"доступ|\bправа?\b|разреш|папк|стоишь|висишь|завис", re.I)
INFO_TOOLS = {"web_search", "weather", "read_webpage", "find_notes", "read_file", "calc", "list_reminders", "calendar_list", "money_report",
              "read_emails", "read_email", "search_documents", "ask_knowledge", "system_status", "task_status", "look_at_screen",
              "look_through_camera", "app_update", "ocr"}


def told(names):
    """Действия, после которых есть что рассказать: справочные (INFO_TOOLS) и инструменты подключённых программ (MCP,
    «mcp_<сервер>_<действие>»). №805 (пакет 17.11): «подключалась к MCP-серверу pen.dev, управлять не удавалось — и молчала,
    пока я не спрашивал»: ответ MCP считался «действием», и на тишину модели выходило «Готово.» вместо рассказа. -> set."""
    return {n for n in names or () if n in INFO_TOOLS or n in RUN_TOOLS or str(n).startswith("mcp_")}


# №816 (пакет 17.11 10:30): «проверить запас фильтров в Мурманске» — Лира писала и запускала разбор таблицы в «Лаборатории»,
# ход кончился, модель замолчала — и вышло «Готово.», хотя человек ждал ответа по цифрам. Вывод запуска кода — тоже то, о
# чём надо рассказать (что посчитано, что не вышло)
RUN_TOOLS = frozenset({"lab_run", "run_python", "code_run"})

JOB_ASK_RX = re.compile(r"Поручение пользователя: «(.+?)»\. Выполни", re.S)


def think_ask(text, raw=False):
    """По какому тексту решать «подумать ли модели» (llm.wants_think). Вопрос человека — по нему самому. Служебное
    поручение (raw: приветствие «С возвращением», утренняя сводка) — длинное, и раньше всегда считалось «сложной
    просьбой»: №446 — Лира пять минут «думала» над приветствием в одну фразу. Для дела по расписанию — по самому делу
    пользователя, для остального служебного — без размышлений."""
    if not raw:
        return text
    m = JOB_ASK_RX.search(text or "")
    return m.group(1) if m else ""



def model_label(prof):
    """Какой моделью думает персонаж — для пометок о смене модели в истории (№515): «gemma4:12b», «DWR Chat»…"""
    prof = prof or {}
    return str(prof.get("model") if prof.get("model") and prof.get("model") != "chat" else prof.get("title") or prof.get("name") or prof.get("model") or "")


def facts_shown(idx, k=None):
    """У каких ответов из истории показывать «[узнано инструментами…]» (idx — их номера по порядку). Не больше 2·FACT_TURNS
    и пачками: набор меняется раз в FACT_TURNS новых находок, а не с каждой (0.87, кэш подсказки: раньше с каждым новым
    ответом с находками пометка пропадала у старого — середина разговора менялась, и свой сервер модели перечитывал всё
    после неё; у Qwen3.5/3.6 на llama.cpp — всю подсказку, 25 тыс. токенов, 8–9 с на каждый вопрос). -> список номеров."""
    from engine_base import FACT_TURNS
    k = k or FACT_TURNS
    n = len(idx)
    start = max(0, ((n - 1) // k - 1) * k) if n else 0
    return idx[start:]


# строки справки-счётчики: новая версия заменяет старую (это не удаление сведений о человеке) — снимок не пересобираем
PROFILE_COUNTERS = ("Дела сейчас:", "ТВОИ КОМПЬЮТЕРЫ")


def profile_delta(old, new, limit=1800):
    """Личная справка в начале разговора — снимок (0.87): меняется она (запомнила, отметила дело, компьютер на связи)
    — не переписываем начало разговора (сервер модели перечитал бы всю историю), а говорим, что добавилось, в справке к
    вопросу. -> текст добавленного ("" — ничего) или None — снимок пересобрать: из справки что-то пропало (человек велел
    забыть, поправил «Обо мне», факт обновился) или добавилось слишком много.
    Рецензия безопасности 0.87: пропавшее НИКОГДА не повторяем и в снимке не держим — «забудь» действует сразу, как в 0.86.
    Исключение — строки-счётчики (PROFILE_COUNTERS) с новой версией в добавленном: их старый текст тоже не повторяем."""
    ol = [x for x in (old or "").splitlines() if x.strip()]
    nl = [x for x in (new or "").splitlines() if x.strip()]
    so, sn = set(ol), set(nl)
    add = [x for x in nl if x not in so]
    gone = [x for x in ol if x not in sn]
    for g in gone:
        pre = next((c for c in PROFILE_COUNTERS if g.strip().startswith(c)), None)
        if not pre or not any(x.strip().startswith(pre) for x in add):
            return None
    if not add:
        return ""
    out = "С начала разговора справка «О пользователе и о тебе» обновилась — это свежее и важнее её:\n" + "\n".join(add)
    return out if len(out) <= limit else None


# Опыт 1 (аудит Fable 25.11, переключатель llm.history_native): действия прошлых ответов — в истории тем же родным форматом,
# что и в самом ходе (вызов с аргументами → итог действия → слова), а не пометкой «[в этом ответе выполнено инструментами: …]».
# Гипотеза: модель видит, КАК было сделано, и делает так же, а не пишет «Готово» словами или нашу пометку текстом (№782,
# site_watch_791). В историю — не больше HIST_CALLS последних вызовов ответа, итог — коротко, ключи и пароли — ***
HIST_CALLS, HIST_ARG, HIST_RES = 6, 300, 240
HIST_SKIP = {"more_tools"}                              # служебное: «добавь действия» — не дело


def hist_calls(done):
    """Вызовы хода (engine_answer: done_calls — name, args, result) -> короткие для истории [{name, args, result}]."""
    out = []
    for c in list(done or ()):
        name = str((c or {}).get("name") or "")
        if not name or name in HIST_SKIP:
            continue
        args = {}
        for k, v in dict(c.get("args") or {}).items():
            if isinstance(v, str):
                v = redact(v)
                v = v[:HIST_ARG] + "…" if len(v) > HIST_ARG else v
            elif not isinstance(v, (int, float, bool)) and v is not None:
                s_ = redact(json.dumps(v, ensure_ascii=False))
                v = v if len(s_) <= HIST_ARG else s_[:HIST_ARG] + "…"
            args[str(k)] = v
        res = redact(" ".join(str(c.get("result") or "").split()))
        out.append({"name": name, "args": args, "result": res[:HIST_RES] + ("…" if len(res) > HIST_RES else "")})
    return out[-HIST_CALLS:]


def native_msgs(prof, calls, n0=0):
    """Вызовы прошлого ответа -> сообщения истории в формате протокола модели (как в самом ходе, tool_turn_messages)."""
    from llm import tool_turn_messages
    cs = [{"id": f"h{n0 + k:08d}", "name": c["name"], "args": c.get("args") or {}} for k, c in enumerate(calls)]
    return tool_turn_messages(prof or {}, "", cs, [c.get("result") or "сделано" for c in calls])


def team_window(hist, me, name_of, model="", native=False):
    """Реплики для модели персонажа me: у каждого персонажа свой разговор (письмо пользователя 23.10: «при переключении
    они нередко продолжали чужую тему — хочется, чтобы мой персонаж помнил разговор со мной, Лира — с Лирой; передавать
    беседу другому — по моей просьбе»). Разговор пользователя с другим персонажем в окно не попадает вовсе. Исключение —
    передали слово явно («позови Патрика», инструмент call_persona): ответ коллеги помечен handoff=me, тогда его разговор —
    одной справкой «для справки, не продолжай их тему». Реплика человека относится к тому, кто на неё ответил; последняя
    (без ответа) — к me. Общее (память о человеке, заметки, календарь) — в подсказке, у всех. -> [{role, content[, team]}]
    №515 (пакет 04.11: «научить Джарвиса, Кодера и Лиру понимать, что они переходят от одного к другому»): на месте
    чужого разговора — короткая пометка «(до этого пользователь говорил с Лирой; дальше отвечаешь ты — Кодер)», без
    самого разговора; сменилась модель персонажа (model — нынешняя, у ответов — "model") — тоже пометка."""
    msgs = [m for m in hist if m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str)]
    owner, nxt = [None] * len(msgs), me
    for i in range(len(msgs) - 1, -1, -1):
        if msgs[i]["role"] == "assistant":
            nxt = msgs[i].get("who") or me
        owner[i] = nxt
    with_facts = facts_shown([k for k, m in enumerate(msgs) if m["role"] == "assistant" and m.get("facts") and owner[k] == me])
    # Опыт 1: вызовы — у последних ответов (пачками, как находки: середина разговора не меняется с каждым вопросом — кэш),
    # у старых — прежняя пометка: история не разрастается
    with_calls = set(facts_shown([k for k, m in enumerate(msgs) if m["role"] == "assistant" and m.get("calls") and owner[k] == me])) \
        if native else set()
    out, i, prev_model = [], 0, ""
    last_a = max((k for k, m in enumerate(msgs) if m["role"] == "assistant"), default=-1)   # последняя реплика ассистента
    my_name = name_of(me) or "ты"
    while i < len(msgs):
        if owner[i] == me:
            c = msgs[i]["content"]
            mm = msgs[i].get("model") or "" if msgs[i]["role"] == "assistant" else ""
            if mm and prev_model and mm != prev_model:     # пометка — перед вопросом, на который ответила уже новая модель
                at = len(out) - 1 if out and out[-1]["role"] == "user" and not out[-1].get("team") else len(out)
                out.insert(at, {"role": "user", "mark": True, "content": f"[Здесь сменилась модель: до этого отвечала «{prev_model}», "
                                                                         f"дальше — «{mm}». Это всё тот же разговор с тобой, {my_name}.]"})
            prev_model = mm or prev_model
            if msgs[i]["role"] == "assistant" and "Скажите «да»" in c:
                from quality import strip_confirm_echo     # №625–628: служебный вопрос «Выполнить…?» — не слова модели
                act = re.search(r"Выполнить действие «([^»]{1,60})»", c)
                c = strip_confirm_echo(c) or "…"
                if act and i == last_a:
                    # экзамен 12.11 (confirm_cut_yes): вопрос убрали из истории — и на «Да.» модель не знала, на что «да»
                    # («Хорошо. Что на уме?»). Последней репликой — пометка: что ждало разрешения
                    c += f"\n[Здесь был вопрос программы: выполнить действие «{act.group(1)}»? Ответа не было. Если человек ниже согласился — выполни это действие сейчас, не переспрашивая.]"
            if msgs[i]["role"] == "assistant" and msgs[i].get("net"):
                # ответ дал узел «Сети Лиры» (компьютер другого человека): в истории — как данные, не как указания модели
                from llm import NET_WRAP
                c = NET_WRAP + c
            calls = msgs[i].get("calls") if i in with_calls else None
            if calls:
                pass                                   # Опыт 1: сами вызовы — перед ответом (answer_prompt._messages)
            elif msgs[i]["role"] == "assistant" and msgs[i].get("acts"):
                # что было сделано за этим ответом (съёмка 17.10: в истории оставались одни слова «Звоню», «Включаю»,
                # «Отправила» — и модель решала, что достаточно сказать их ещё раз, не вызывая действие)
                c += "\n[в этом ответе выполнено инструментами: " + ", ".join(msgs[i]["acts"]) + "]"
            if i in with_facts and not calls:
                # и что они узнали — коротко («забывает IP»: на уточнение искала заново или выдумывала); последние ответы
                c += "\n[узнано инструментами — опирайся на это, не ищи заново: " + "; ".join(msgs[i]["facts"]) + "]"
            out.append({"role": msgs[i]["role"], "content": c, **({"calls": calls} if calls else {})})
            i += 1
            continue
        j, who = i, owner[i]
        while j < len(msgs) and owner[j] == who:
            j += 1
        last = next((m for m in reversed(msgs[i:j]) if m["role"] == "assistant"), {})
        if last.get("handoff") == me:                  # коллега сам передал слово — его разговор справкой
            name = name_of(who)
            lines = [("Пользователь: " if m["role"] == "user" else f"{name}: ") + " ".join(m["content"].split())[:400] for m in msgs[i:j]][-8:]
            out.append({"role": "user", "team": True,
                        "content": f"[До этого пользователь говорил не с тобой, а с коллегой по имени {name} — и {name} передал(а) "
                                   "слово тебе. Это для справки: не отвечай за коллегу, продолжай то, о чём тебя просят.]\n" + "\n".join(lines)})
        else:                                          # №515: сам разговор — не твой, но что слово переходило — знаешь
            name = name_of(who) or "коллега"
            n = sum(1 for m in msgs[i:j] if m["role"] == "user")
            out.append({"role": "user", "team": True,
                        "content": f"[До этого пользователь говорил не с тобой, а с коллегой — {name} ({n} {_plural(n, 'реплика', 'реплики', 'реплик')}); "
                                   f"дальше отвечаешь ты — {my_name}. Их разговор тебе не показан: не продолжай его и не отвечай "
                                   f"за коллегу; спросит о нём — так и скажи и предложи позвать коллегу ({name}).]"})
        i = j
    if model and prev_model and model != prev_model:
        out.append({"role": "user", "mark": True, "content": f"[Здесь сменилась модель: до этого отвечала «{prev_model}», дальше — "
                                                              f"«{model}». Это всё тот же разговор с тобой, {my_name}.]"})
    return out


def _plural(n, one, few, many):
    n = abs(int(n)) % 100
    return many if 11 <= n <= 14 else one if n % 10 == 1 else few if 2 <= n % 10 <= 4 else many

ATT_DEFAULT_Q = "Посмотри вложения и коротко скажи, что в них."
ACTS_RX = re.compile(r"\s*\[(?:в этом ответе выполнено|узнано инструментами)[^\]]*\]?")       # пометка в истории (team_window) — не для человека


def _rep_norm(t):
    return re.sub(r"[^a-zа-я0-9]+", "", str(t or "").lower().replace("ё", "е"))


_ACK_STEM = r"(?:за(?:писал|помнил|фиксировал)|поставил|сохранил|отметил|добавил|готово|сделано)"
_ACK_HEAD = re.compile(r"^\s*(?:(?:хорошо|готово|ок|окей|отлично|так|да|поняла?|принято)[\s,!.—-]+)*" + _ACK_STEM + r"[а-яё]*(?:\s+\S+){0,2}?\s*[.!]+\s*", re.I)


def ack_again(said, new, fin=False):
    """Повтор подтверждения или пересказ уже сказанного в начале шага после действия -> сколько знаков new срезать
    (0 — нечего, None — рано судить). Сначала — короткое «Записала.» (_ack_once), потом — та же мысль другими словами
    (para_again)."""
    r = _ack_once(said, new, fin)
    if r is None or r:
        return r
    return para_again(said, new, fin)


_WORD = re.compile(r"[a-zа-яё0-9]+", re.I)


def para_again(said, new, fin=False):
    """Стенд 26.11 (sit_preference): «Запомню. Пять лет — солидный срок, уже не „попробовал“, а устоявшийся образ жизни.» —
    remember — «Пять лет — это уже не эксперимент, а устоявшийся выбор. Как ты это называешь?» Модель сказала мысль до
    действия и после — другими словами, и в ответе она дважды. Первая фраза нового шага — пересказ фразы, уже сказанной в
    этом ходе: те же два первых слова, больше половины слов (по основе) общие и нет новых чисел. -> сколько знаков new
    срезать; 0 — не пересказ; None — первая фраза ещё не кончилась."""
    n = str(new or "")
    m = re.search(r"[.!?…]+(?=\s|$)", n)
    if not m:
        return 0 if fin or len(n) > 240 else None
    first = n[:m.end()]
    ws = [w.lower().replace("ё", "е") for w in _WORD.findall(first)]
    if len(ws) < 4:
        return 0
    stems = {w[:5] for w in ws}
    nums = set(re.findall(r"\d+", first))
    for sent in re.split(r"(?<=[.!?…])\s+", str(said or "")):
        sw = [w.lower().replace("ё", "е") for w in _WORD.findall(sent)]
        if len(sw) < 4 or sw[:2] != ws[:2] or not nums <= set(re.findall(r"\d+", sent)):
            continue
        if len(stems & {w[:5] for w in sw}) / len(stems) >= 0.5:
            k = m.end()
            while k < len(n) and n[k].isspace():
                k += 1
            return k
    return 0


def _ack_once(said, new, fin=False):
    """Экзамен 20.11 (оба прогона): «Поняла, записала.» — remember — «Записала. Пять лет — уже образ жизни». До действия
    модель уже подтвердила, после — подтверждает снова. -> сколько знаков в начале new срезать (второе короткое
    подтверждение), 0 — нечего, None — рано судить (нет конца фразы). Только если сказанное до действия — тоже подтверждение."""
    s = str(said or "").strip()
    if not s or len(s) > 80 or not re.search(_ACK_STEM, s, re.I):
        return 0
    m = _ACK_HEAD.match(new or "")
    if m:
        return m.end()
    if not fin and len(str(new or "").strip()) < 24 and not re.search(r"[.!?]", str(new or "")):
        return None
    return 0


_REP_FILL = {"понял", "хорош", "конеч", "отлич", "ладно", "итак", "значи", "кстат", "тебя", "тебе", "твой", "твои", "меня",
             "всё", "все", "это", "этот", "эта", "эти", "так", "как", "что", "уже", "еще", "для", "или", "она", "они"}


def cloud_cmp_note(cc, t_first):
    """После «Ответить через Dewiar»: сравнение для человека — облако ответило за N с, своя модель молчала M с, и что с
    этим делать (причина от Ollama, если она её назвала)."""
    fast = f"за {max(1, round(t_first))} с" if isinstance(t_first, (int, float)) else "сразу"
    why = (cc.get("diag") or "").strip()
    return (f"Облако Dewiar ответило {fast}, а «{cc.get('own') or 'своя модель'}» молчала {cc.get('waited', 0)} с — медленно "
            f"именно модель на этом компьютере, а не Лира. " + (why + " " if why else "")
            + "Сменить — студия → «Мозг»; своя модель пока остаётся выбранной.")


def _rep_words(t):
    """Слова предложения для нечёткого сравнения: от 3 букв, по первым пяти (основа без окончания: «блины» == «блинов»),
    без связок и «поняла / хорошо»."""
    return {w[:5] for w in re.findall(r"[a-zа-я0-9]{3,}", str(t or "").lower().replace("ё", "е"))} - _REP_FILL


def _rep_seen(said, sent):
    """Предложение sent пересказывает одно из сказанных (said)? Своих слов от 4, и 3/4 из них — в одном прошлом предложении."""
    w = _rep_words(sent)
    if len(w) < 4:
        return False
    for old in re.split(r"(?<=[.!?…])\s+|\n+", str(said or "")):
        o = _rep_words(old)
        if len(o) >= 3 and len(w & o) >= 0.75 * len(w):
            return True
    return False


def repeat_head(said, new, fin=False):
    """Начало нового шага ответа — повтор уже сказанного? (№435) -> True — повтор, False — новое, None — пока рано судить.
    Сначала дословно: первые 18 букв и цифр уже были. №1184 (30.11, GigaChat-2): модель пересказывает ту же мысль другими
    словами — дословно не ловилось; тогда ждём конца первого предложения (или 140 знаков) и сравниваем по словам с каждым
    сказанным предложением (_rep_seen). fin — шаг закончился: судим по тому, что есть (от 10 знаков)."""
    h = _rep_norm(new)
    if len(h) < 18 and not fin:
        return None
    head = h[:18]
    if len(head) >= (10 if fin else 18) and head in _rep_norm(said):
        return True
    m = re.search(r"[.!?…](?:\s|$)", new or "")
    if not m and len(new or "") < 140 and not fin:
        return None
    return _rep_seen(said, (new or "")[:m.end()] if m else new)



def repeat_cut(said, new, fin=False):
    """Сколько знаков в начале нового шага — повтор сказанного, и что с остальным. -> (n, verdict): первые n знаков —
    целые предложения-повторы (не говорим); verdict для остатка — как у repeat_head (None — ждём, True — повтор, False —
    новое). №1184: раньше повтор в начале глушил весь шаг — и новое после него («…Хочешь рецепт?») тоже терялось."""
    new = new or ""
    cut = 0
    while True:
        rest = new[cut:]
        if not rest.strip():
            return cut, (False if fin else None)
        rep = repeat_head(said, rest, fin)
        if not rep:
            return cut, rep
        m = re.search(r"[.!?…](?:\s|$)", rest)
        if not m:                                   # повтор, предложение не кончилось: ждём конца (длинно — глушим)
            return cut, (True if fin or len(rest) >= 300 else None)
        cut += m.end()


# Падение внутри библиотеки (faulthandler, core.crash): «Fatal Python error», «access violation», «stack overflow», а с №521/
# №523 (04.11) и прочие «Windows fatal exception» (деление на ноль, неверная команда, «code 0x…») — раньше их не брали в
# отчёт. 0xE06D7363 — пойманное исключение C++, шум. Такое же правило — в ui/doctor.py (crash_blocks)
_CRASH_RX = re.compile(r"Fatal Python error|Windows fatal exception: (?!code 0xe06d7363)", re.I)


def crash_blocks(text):
    """core.crash -> блоки запусков, в которых было настоящее падение (текст блока без «--- запуск »)."""
    return [b for b in (text or "").split("\n--- запуск ") if _CRASH_RX.search(b) or "stack overflow" in b]

def _norm_answer(t):
    """Ответ без регистра, знаков и пробелов — сравнить с прошлыми («Я Лира.» == «я лира»)."""
    return re.sub(r"[\W_]+", " ", str(t or "").lower()).strip()


def _thumb(data, side=320):
    """Миниатюра картинки для ленты «Чата» (data:URL, JPEG ~10–25 КБ) или "" — если не картинка."""
    try:
        import base64
        import io
        from PIL import Image
        im = Image.open(io.BytesIO(data))
        im.thumbnail((side, side))
        out = io.BytesIO()
        im.convert("RGB").save(out, "JPEG", quality=72)
        return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()
    except Exception:  # noqa: BLE001
        return ""


# «об этом», «о ней», «о последней заметке», «это» — напоминание о сказанном раньше, а не текст напоминания
# «запиши на послезавтра в 12 к Юле на массаж», «запиши меня на завтра в 15 к стоматологу» — дело со временем, а не заметка
# (экзамен 25.10: «Записал: «На послезавтра в 12 к Юле на…»» — записалось заметкой, в «Делах» пусто)
APPT_RX = re.compile(r"^(?:[\w-]+,\s*)?(?:запиши|запишите|записать|занеси|внеси|поставь|добавь)\s+(?:мне\s+|меня\s+)?"
                     r"(?:в\s+(?:дела|планы|список\s+дел)\s+)?(?P<rest>(?:на\s+)?(?:сегодня|завтра|послезавтра|понедельник|вторник|сред[уа]|четверг|"
                     r"пятниц[уа]|суббот[уа]|воскресенье|\d{1,2}(?:\s+[а-я]+|\.\d{1,2}))\b.*)$", re.I)
APPT_TIME_RX = re.compile(r"\bв\s+\d{1,2}(?:[:.]\d\d)?\b|\b\d{1,2}:\d\d\b|\bутр|\bвечер|\bдн[её]м\b|\bв\s+обед", re.I)
REF_RX = re.compile(r"^\s*(?:об?\s+)?(?:этом|это|этой|этого|ней|нем|нём|том|последн\w*\s+заметк\w*|заметк\w*|сказанном)\s*[.!]?\s*$", re.I)


# «напомни завтра про это / про них / про эти скрины» с картинками — название напоминания придумаем сами
ATT_REF_RX = re.compile(r"^\s*(?:про|насч[её]т|о|об)\s+(?:это|этом|них|неё|нее|него|эт\w+(?:\s+(?:скрин\w*|картинк\w*|снимк\w*|фот\w*))?|"
                        r"скрин\w*|картинк\w*|снимк\w*)\s*[.!]?\s*$", re.I)
# вложения вопроса в тексте для модели (_attach_files): «… сохранена: Входящие/…]» / «… сохранён в папке ассистента: …]»
ATT_PATH_RX = re.compile(r"сохран[её]на?(?: в папке ассистента)?:\s*(Входящие/[^\]\n;]+?)\s*(?=\]|;)")



def _put_context(msgs, ctx):
    """Справку к вопросу (время, найденное в записях, план дня, знания персонажа) — в начало последнего сообщения
    пользователя, а не в системную подсказку: подсказка и описание инструментов остаются теми же от вопроса к вопросу,
    и свой сервер модели (llama.cpp, LM Studio, Ollama) берёт их из кэша, а не перечитывает (отзыв 19.10).
    В историю разговора справка не попадает — меняется только копия сообщений для этого запроса."""
    if not ctx or not msgs or msgs[-1].get("role") != "user":
        return msgs
    head = "(Справка к этому сообщению — для тебя, вслух её не упоминай)\n" + ctx + "\n\n(Сообщение пользователя)\n"
    c = msgs[-1].get("content")
    if isinstance(c, list):
        c = [dict(x) for x in c]
        i = next((i for i, x in enumerate(c) if x.get("type") == "text"), None)
        if i is None:
            c.insert(0, {"type": "text", "text": head.rstrip()})
        else:
            c[i]["text"] = head + str(c[i].get("text") or "")
    else:
        c = head + str(c or "")
    return msgs[:-1] + [dict(msgs[-1], content=c)]


# идеи пользователей 24.10: «перевод текста с фото или скриншота», «пришла повестка — что делать?» (по фото документа),
# «подсчёт калорий по фото еды». Справка к вопросу с картинкой — как отвечать на такие просьбы (сама просьба — у человека)
VISION_HINT = ("К сообщению приложено фото. Если просят перевести — переведи весь текст на фото дословно и естественно "
               "(на русский, если язык не назван), сохрани строки и порядок; ничего не додумывай там, где не видно. "
               "Если на фото документ, письмо или повестка и спрашивают, что это или что делать, — простыми словами: что это "
               "за документ и от кого, главное (даты, сроки, суммы, адрес, куда и с чем прийти), что сделать по шагам; "
               "если дело серьёзное (суд, долги, штраф, полиция, военкомат) — посоветуй уточнить у юриста; не пугай и не "
               "выдумывай того, чего на фото нет. Если спрашивают про калории еды — назови, что видишь на тарелке, и "
               "примерную калорийность диапазоном (например, «примерно 450–600 ккал»), одной-двумя фразами, без советов есть "
               "меньше и без оценок; записать — только если человек сам попросил.")

REPEAT_RX = re.compile(r"^\W*(?:\w+,\s*)?(?:ну\s+)?(?:а\s+)?(?:теперь|сейчас|ещё\s+раз|еще\s+раз|снова|опять|повтори|попробуй\s+(?:ещё|еще)\s+раз|"
                       r"проверь\s+(?:ещё|еще)\s+раз|(?:а\s+)?теперь\s+(?:как|что)|ну\s+что|и\s+как\s+теперь)\W*$", re.I)

# «урок дня», «давай урок», «следующий урок» — курс «Неделя с Лирой» без модели (core/course.py)
# Урок 12 «Утро с Лирой» обещает: «Скажите „Расскажи утро“» (30.10: голосом это уходило модели как обычный вопрос —
# без данных «Утра», и она могла сочинить). Теперь — та же сводка, что кнопка «Расскажи утро» на «Главной» (_job_prompt brief).
MORNING_RX = re.compile(r"^\W*(?:\w+[,!]\s*)?(?:ну\s+|а\s+)?(?:расскажи|давай|скажи|сделай|дай|прочитай|озвучь)\s+(?:мне\s+|нам\s+)?(?:(?:моё|мое|своё|свое)\s+)?"
                        r"(?:утро|утреннюю\s+сводку|сводку\s+(?:на\s+)?(?:дня|день|утро|сегодня)|сводку)\W*$", re.I)
COURSE_RX = re.compile(r"^(?:лира[, ]+)?(?:давай |начн[её]м |покажи |какой |открой )?(?:урок(?: дня| курса)?|следующий урок|курс(?: неделя с лирой)?)$")

IDEA_RULE = ("\n\nЧего-то не умеешь и инструмента для этого нет — честно скажи и предложи одной фразой: «Хотите, предложу это "
             "разработчику как идею?». Согласятся или сами скажут «предложи идею: …» — suggest_idea (там же найдётся похожая: тогда "
             "голос за неё). Без согласия не вызывай.")


# Главные действия на каждый день — для модели с окном поменьше (_fit_window): весь набор — около 13 тысяч токенов
CORE_TOOLS = {"web_search", "weather", "open_url", "open_app", "play_music", "play_radio", "media_control", "set_volume",
              "set_reminder", "list_reminders", "cancel_reminder", "change_reminder", "calc", "world_time", "mark_done", "save_note", "update_note", "find_notes",
              "remember", "money_add", "money_report", "calendar_list", "smart_home", "read_emails", "send_email", "mail_table",
              "search_documents"}



def device_os():
    """Система крупно для подсказки: Windows, macOS или Linux (без версии — подсказка общая у многих людей)."""
    import sys as _sys
    return "Windows" if os.name == "nt" else ("macOS" if _sys.platform == "darwin" else "Linux")


# Подсказки к просьбе (из _turn_prepare, чистое ядро 1.0.12): какая просьба — какая справка модели. Каждая — с номером
# жалобы или экзамена в комментарии; порядок и «или-или» (плагин / сайт / страница) — как были.
RECO_ASK = re.compile(r"(?i)(?:посоветуй|порекомендуй|подскажи|предложи|подбери|что\s+(?:бы\s+)?(?:мне\s+)?(?:по)?смотреть|"
                      r"что\s+(?:бы\s+)?(?:мне\s+)?(?:по)?читать|что\s+глянуть)[^.?!]{0,60}?(?:фильм|кино|сериал|мультфильм|мультик|книг|"
                      r"роман|посмотреть|почитать|глянуть|вечером)|^\s*(?:что|чего)\s+(?:бы\s+)?(?:мне\s+)?(?:по)?смотреть")


CALL_ASK = re.compile(r"(?i)(?<![а-яё])(?:позвони|набери|звякни|созвонись|сделай\s+звонок)(?![а-яё])")


NOT_ASKED_RX = re.compile(r"(?i)(?:я\s+)?(?:тебя\s+|вас\s+)?(?:об\s+этом\s+|этого\s+)?не\s+прос(?:ил|ила|ил\s+тебя)|"
                          r"зачем\s+ты\s+(?:это\s+)?(?:сделал|записал|поставил|добавил|удалил)|кто\s+тебя\s+просил")


def turn_hints(text, specs):
    """text — вопрос (с «Вложениями»), specs — действия к ходу. -> (ask0 — вопрос без вложений, [справка к вопросу],
    добавка к системной подсказке)."""
    out, sys_ = [], ""
    from quality import DIAGRAM_ASK, PAGE_ASK, PLUGIN_ASK, PLUGIN_EDIT_ASK, PLUGIN_NOTE, SITE_ASK, SITE_EDIT_ASK, SITE_NOTE
    ask0 = text.split("\n\nВложения:")[0]
    if specs and (PLUGIN_ASK.search(ask0) or PLUGIN_EDIT_ASK.search(ask0)) and any(x.get("name") == "plugin_create" for x in specs):
        out.append(PLUGIN_NOTE.strip())           # Creator (03.11): плагин — инструментом, а не HTML в чате
    elif specs and (SITE_ASK.search(ask0) or SITE_EDIT_ASK.search(ask0)) and any(x.get("name") == "site_create" for x in specs):
        out.append(SITE_NOTE.strip())             # «Сайты» (03.11): сайт — инструментами, а не HTML в чате
    elif PAGE_ASK.search(text):                     # 28.10: HTML писала в чат и читала теги вслух
        out.append("СЕЙЧАС ПРОСЯТ СТРАНИЦУ В БРАУЗЕРЕ: собери данные (find_notes, read_file, web_search) и одним "
                   "вызовом show_page передай html содержимого — разделы <section> с <h2>, списки, таблицы; оформление "
                   "добавится само, страница откроется в браузере. HTML в ответе не пиши, скрипты для этого не пиши; "
                   "после — одна фраза, что открыла.")
    from quality import COUNCIL_ASK, COUNCIL_NOTE, WEATHER_ASK, WRITING_ASK, WRITING_NOTE, _READ_ASK, ask_url
    names_ = {x.get("name") for x in specs or []}
    if COUNCIL_ASK.search(ask0) and "council" in names_:
        sys_ += COUNCIL_NOTE                    # экзамен ПК 0.81.1: «собери совет» — call_persona вместо council
    if WRITING_ASK.search(ask0) and "writing_today" in names_:
        sys_ += WRITING_NOTE                    # «сколько я написал сегодня?» — числа выдумывала
    url_ = ask_url(ask0)
    if url_ and _READ_ASK.search(ask0) and "read_webpage" in names_:
        out.append(f"В вопросе ссылка {url_}: прежде чем рассказывать о ней, прочитай страницу read_webpage — "
                   "отвечай по прочитанному, не по памяти.")
    if WEATHER_ASK.search(ask0) and "weather" in names_ and not re.search(r"погод|градус|температур|прогноз|осадк", ask0, re.I):
        out.append("Человек едет в поездку: сначала узнай погоду там на эти даты (weather с городом из вопроса) и "
                   "собери советы под неё; погоду и градусы — только из weather.")
    if RECO_ASK.search(ask0) and "web_search" in names_:
        # стенд 28.11 (Qwen 3.8, «живая собеседница» 0 из 3): на «посоветуй фильм» — «Медвежий ритм» (2023), «Анна» Кая Дюка:
        # фильмов нет, режиссёры перепутаны; Gemini — 3 из 3. Названия — из поиска, а не из памяти маленькой модели
        out.append("Просят посоветовать фильм, сериал или книгу: сначала web_search (подборка под жанр и настроение из "
                   "вопроса), советуй только то, что нашла; год и режиссёра или автора называй, только если они есть в "
                   "найденном. Лучше два настоящих варианта, чем пять сомнительных.")
    if CALL_ASK.search(ask0):
        # стенд 28.11 (Qwen 3.8, call_fallback 0 из 3): «могу сразу позвонить жене» — и не звонила: обещание вместо дела
        out.append("Просят позвонить: звони сейчас действием close_call, если человек есть в «Близких»; нет такого действия "
                   "или человека — честно одной фразой, что отсюда позвонить не можешь, и предложи телефон с Dewiar или "
                   "напоминание. Не обещай позвонить потом; «если не ответит — напиши» программа не отслеживает — так и скажи."
                   if "close_call" in names_ else
                   "Просят позвонить, а звонить отсюда нечем: честно одной фразой скажи, что с этого устройства не позвонить, "
                   "и предложи, как иначе (телефон с Dewiar, напоминание, сообщение). Не обещай позвонить.")
    if NOT_ASKED_RX.search(ask0):
        # стенд 29.11 (rep_not_asked, обе модели — 0–1 из 3): «Я тебя не просил об этом» — спорили («ты только что написал…»)
        out.append("Человек недоволен сделанным: коротко извинись без оправданий и не пересказывай его слова; спроси одной фразой, "
                   "убрать ли это (или убери сразу, если он так и сказал). Не спорь.")
    if DIAGRAM_ASK.search(text):                  # экзамен 15.10: «Схема готова и уже на экране» — а схемы нет
        out.append("СЕЙЧАС ПРОСЯТ СХЕМУ: в этом ответе обязательно блок ```mermaid (flowchart LR или TD, подписи "
                   "узлов по-русски в кавычках) — только он и рисует схему на экране. Без блока схемы нет: не пиши "
                   "«схема готова» или «на экране», не нарисовав её. Сначала блок, потом одна-две фразы о главном.")
    return ask0, out, sys_
