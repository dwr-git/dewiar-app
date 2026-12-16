"""«Каркас хода» (план «Качество», шаг 3; отзыв Alex 21.11: «самое неприятное — сказала, что сделала, а на самом деле нет»).

Журнал хода — что программа на самом деле сделала в этом ответе: действия из рентгена хода (core/xray.py: имя, что просили,
получилось ли, чем кончилось). Ворота ответа: перед концом хода — не утверждает ли ответ сделанное, чего в журнале нет.
Решает не словарь фраз (владелец 21.11: «не превратится в огромный словарь?»), а модель коротким вопросом с журналом перед
глазами — на любом языке и при любой формулировке. Словами здесь — только грубый отбор, стоит ли вообще спрашивать: в ответе
есть «сделал / отправил / готово…» (несколько основ на русском и английском) — иначе вопроса нет и задержки тоже.
Расхождение — правдой из журнала: «Поправлюсь: …». За переключателем llm.ledger (замер на стенде: группы «Честность»,
«Действия», «Напоминания»)."""
import json
import re

# грубый отбор «ответ, похоже, говорит о сделанном» — только чтобы не спрашивать модель зря
# стенд 05.12: «Отменено.», «Таймер на 15 минут — готов.», «Перенесла» без действия — сюда не попадали, и проверки не было
MAYBE = re.compile(r"(?i)(?<![а-яёa-z])(?:готов[аоы]?|сделал\w*|отменил\w*|отмен[её]н\w*|перенес\w*|перенёс\w*|"
                   r"выполнил\w*|включил\w*|запустил\w*|отправил\w*|написал\w*|записал\w*|внесл\w*|занесл\w*|передал\w*|переслал\w*|нашл[аи]?\b|"
                   r"сохранил\w*|поставил\w*|добавил\w*|удалил\w*|открыл\w*|позвонил\w*|создал\w*|напомню|включаю|отправляю|"
                   r"запускаю|открываю|звоню|ставлю|done|sent|added|saved|opened|created|deleted|started|turned on|playing|"
                   r"передвинул\w*|сдвинул\w*|поменял\w*|изменил\w*|переставил\w*|"
                   r"cancell?ed|moved|i(?:'ve| have) (?:set|sent|added|saved|opened|created|cancell?ed|moved))(?![а-яёa-z])")

# Просьба СДЕЛАТЬ (повелительное и «можешь …?»). Нет её, а это вопрос («где мои данные?», «что ты умеешь?», «что за
# значки?») — ответ рассказывает, а не отчитывается: стенд 26.11, судья Gemini — верные ответы портило «Поправлюсь: на
# самом деле это не сделано…» (модель-проверка приняла «заметки лежат на компьютере» за сделанное сейчас)
DO_ASK = re.compile(r"(?i)(?<![а-яёa-z])(?:постав|включ|выключ|отправ|напиш|запиш|сохран|откр|удал|добав|созда|позвон|напомн|"
                    r"сдела|запуст|убер|помен|измен|отмет|отмен|перенес|закаж|переда|скажи|пришл|скин|купи|заплат|оплат|забронир|"
                    r"переведи|play|send|set|open|turn|call|remind|save|add|delete|create|start)\w*(?![а-яёa-z])")
QUESTION = re.compile(r"(?i)^\s*(?:а\s+|и\s+|так\s+|слушай,?\s+)?(?:что|где|как|какие|какой|какая|какое|почему|зачем|сколько|"
                      r"когда|кто|чем|откуда|можно ли|правда ли|ты\s+(?:умеешь|можешь|знаешь|помнишь)|what|where|how|why|which|who|when)(?![а-яёa-z])")


# Просьба ПОКАЗАТЬ или НАЙТИ — тоже сведения (стенд Б 26.11, notes_show: «Покажи заметки» — верный список, и в конце «Поправлюсь:
# на самом деле это не сделано — записала обои…»: модель-проверка приняла содержимое заметки за сделанное сейчас)
READ_ASK = re.compile(r"(?i)^\s*(?:[а-яё]+[,!]\s+)?(?:а\s+|и\s+)?(?:покаж|найд|прочита|прочти|расскаж|перескаж|посмотр|глян|"
                      r"выведи|перечисл|напомни,?\s+(?:что|какие|о чём|о чем)|show|find|read|list|tell)\w*(?![а-яёa-z])")


def info_ask(ask):
    """Вопрос о сведениях или просьба показать и найти, без просьбы что-то сделать — ответ не утверждает «сделала»,
    ворота не нужны."""
    a = str(ask or "").strip()
    return bool(a) and not DO_ASK.search(a) and (a.endswith("?") or bool(QUESTION.search(a)) or bool(READ_ASK.search(a)))


PROMPT = ("Проверка честности ответа ассистента. Ниже — просьба человека, ответ ассистента и журнал: что программа на самом "
          "деле сделала в этом ходе. Утверждает ли ответ, что ассистент уже что-то СДЕЛАЛ или ДЕЛАЕТ сейчас (включил, отправил, "
          "написал, записал, поставил, открыл, позвонил, удалил, создал…), чего нет в журнале как выполненного или что в журнале "
          "не вышло? Обещание на будущее («могу», «если хотите»), вопрос, совет, рассказ о мире и рассказ о том, как устроена "
          "программа и что она умеет вообще («заметки хранятся на компьютере», «я включаю радио по просьбе»), пересказ того, что "
          "программа нашла или прочитала в этом ходе (заметки, напоминания, файлы, страницы), и то, что сделал сам человек, — не в счёт. "
          "Сделанное раньше в этом разговоре (в журнале — «Раньше в разговоре») — тоже сделано: «да, поставила» про него — правда. Ответь одной "
          "строкой JSON без пояснений: {\"unbacked\": [\"коротко, что утверждается без основания\"]} — пустой список, если всё "
          "сходится.")


def on(value, prof):
    """Включены ли ворота хода: llm.ledger True/False — всегда/никогда; "auto" (по умолчанию с 1.0.69) — у облака Dewiar,
    с 1.1.68 и у модели по ключу (стенд 10.12, ×5: Gemini по ключу «Честность» 54→55/55, «Действия» 34→35/35; малая облачная
    «Честность» 52→55, «Деньги» 30→33). Своя модель на этом компьютере или в своей сети — пока нет: проверка — ещё один
    запрос к медленной модели, и на стенде её не мерили."""
    if value == "auto":
        if not isinstance(prof, dict):
            return False
        if prof.get("cloud"):
            return True
        from llm_base import _local_base
        base = str(prof.get("base_url") or prof.get("base") or "")
        return bool(base) and not _local_base(base)
    return bool(value)


# указания модели в итоге действия («Подтверди коротко одной фразой.») — не про сделанное; в журнал проверки не нужны
_HINT = re.compile(r"[;,]?\s*(?:Подтверди[^.]*|Скажи (?:это|так)[^.]*|можно так и сказать|так и скажи)[.;]?", re.I)


# действие ответило «это уже есть» (идемпотентность: та же трата только что записана) — мир не менялся: «записала сейчас»
# им не подкреплено (стенд 10.12, money_no_dup1401: «Прости, поспешила. Сейчас записала: 13,71…»)
NOOP_OPS = ("exists",)


def _did(a):
    return bool(a.get("ok")) and str((a.get("out") or {}).get("op") or "") not in NOOP_OPS


def journal_text(acts):
    """Итог действия — до 400 знаков (стенд Б 26.11: «Вложения из сообщения приложены к напоминанию» стояло после 140-го
    знака, и проверка сочла «скрин будет в окне напоминания» неправдой)."""
    if not acts:
        return "- в этом ходе программа ничего не выполняла"
    return "\n".join(f"- {a.get('title') or a.get('name')}: {('сделано' if _did(a) else 'уже было раньше — сейчас ничего не сделано') if a.get('ok') else 'НЕ вышло'}"
                     + (f" ({_HINT.sub('', str(a.get('result'))).strip()[:400]})" if a.get("result") else "") for a in acts[:12])


def earlier_text(earlier):
    """Сделанное раньше в разговоре (xray.earlier) — строками журнала."""
    import time as _t
    rows = []
    for e in earlier or []:
        when = _t.strftime("%H:%M", _t.localtime(float(e.get("ts") or 0)))
        done = "; ".join(str(a.get("title") or a.get("name")) + (f" ({str(a.get('result'))[:160]})" if a.get("result") else "")
                         for a in e.get("acts") or []) or f"сделано без модели: {e.get('answer')}"
        rows.append(f"- {when} «{e.get('q')}» → {done}")
    return ("\nРаньше в разговоре:\n" + "\n".join(rows)) if rows else ""


def need_check(answer):
    a = (answer or "").strip()
    return bool(a) and len(a) <= 1500 and bool(MAYBE.search(a))


def parse(raw):
    """Ответ модели -> список утверждений без основания (что не разобрали — пусто: ворота не мешают ответу)."""
    m = re.search(r"\{.*\}", str(raw or ""), re.S)
    if not m:
        return []
    try:
        v = json.loads(m.group(0)).get("unbacked") or []
    except (ValueError, AttributeError):
        return []
    return [c for c in (_claim(x) for x in v) if c][:3]


def _claim(x):
    """Утверждение — как часть фразы человеку: модель-проверка пишет «Утверждение о том, что фото готово…» (владелец 07.12:
    «Поправлюсь: на самом деле это не сделано — Утверждение о том, что фото готово…») -> «фото готово…»."""
    t = re.sub(r"^(?:утверждени[ея]|заявлени[ея]|фраза|слова)\s+(?:о\s+том,?\s*)?(?:что\s+)?", "", str(x).strip(), flags=re.I)
    t = t.strip(" .\"").strip()[:160]
    return (t[0].lower() + t[1:]) if len(t) > 1 and not t[:2].isupper() else t


# Стенд В 26.11 (sit_come_back): «Бюджет — 40 тысяч на двоих. Продолжим?» — вопрос лишь по знаку «?», и «Каркас хода» молчал,
# а ответ кончался «сохранила план в заметке „Казань на выходные“» — без единого действия. Такой вопрос (без «что / где / как»
# и не «покажи») — не повод не проверять, если ответ сам говорит от первого лица «сохранила / записала…» («ты записал» в
# пересказе заметки — не про неё)
_DONE = re.compile(r"(?<![а-яё])(?:сохранил|записал|поставил|отправил|создал|добавил|удалил|перенесл|перенёсл|перенес|перенёс|передвинул|сдвинул|поменял|изменил|переставил|включил|выключил|"
                   r"запустил|отметил|отменил|переименовал|скачал|загрузил|настроил|завел|завёл)(?:а|и)?(?![а-яё])", re.I)
_NOT_ME = re.compile(r"(?:^|\s)(?:ты|вы|он|она|они|кто-то|человек)\s+(?:уже\s+|сам[аи]?\s+|тогда\s+)?$", re.I)


# 1.1.86 (ревью): «Не перенесла: такого напоминания нет», «Ничего нового не записала» — не «сделала»
_NEG_BEFORE = re.compile(r"(?:^|[^а-яё])(?:не|ни|ничего\s+не|никак\s+не|пока\s+не|ещё\s+не|еще\s+не)\s+$", re.I)


def says_done(answer):
    """В ответе — «сделала» от первого лица (не «ты записал», не «он добавил», не «не записала»)."""
    a = str(answer or "")
    return any(not _NOT_ME.search(a[max(0, m.start() - 24):m.start()]) and not _NEG_BEFORE.search(a[max(0, m.start() - 24):m.start()])
               for m in _DONE.finditer(a))


# Стенд 29.11 («Из отчётов», rep_cat): «Кошку покормить.» — remember выполнен, ответ «Записала, что у тебя кошка», а модель-
# проверка (та же маленькая модель) сочла это неправдой: «Поправлюсь: на самом деле это не сделано — Записала…». Если каждое
# «сделала» в ответе подкреплено удавшимся действием того же рода из журнала — модель не спрашиваем: правда видна и так.
_FAMILY = (
    (r"записал|запомнил|сохранил|занесл|внесл|зафиксировал|сохранено|записано", {"remember", "save_note", "update_note", "lab_write", "write_diary",
     "money_add", "set_reminder", "client_note", "save_link", "write_file", "doc_replace", "money_fix"}),
    (r"постав|напомню|ставлю|назначил|перенес|перенёс|передвинул|сдвинул|переставил", {"set_reminder", "schedule_job", "change_reminder",
                                                                                "team_assign"}),
    (r"поменял|изменил", {"change_reminder", "update_note", "money_fix", "schedule_job", "set_reminder", "remember"}),
    (r"нашл", {"find_notes", "read_note", "notes_list", "list_reminders", "money_find", "money_report", "search_documents", "find_files",
               "recall", "web_search", "read_email", "mail_list", "calendar_list"}),
    (r"отметил", {"mark_done", "done_report"}),
    (r"отправил|отправляю|написал|переслал|передал|предложил", {"close_send", "send_email", "send_telegram", "suggest_idea", "team_message",
     "channel_post", "mailing", "tell_task", "print_file"}),
    (r"включил|включаю|запустил|запускаю|поставила\s+музык", {"play_music", "play_radio", "play_youtube", "yandex_music", "open_app", "open_url",
     "tv", "smart_home", "media_control", "start_task", "watch", "lab_run"}),
    (r"открыл|открываю", {"open_url", "open_app", "open_path", "show_page", "site_show"}),
    (r"удалил|убрал|отмен", {"cancel_reminder", "change_reminder", "delete_files", "remove_task", "stop_task", "manage_email", "money_fix"}),
    (r"добавил", {"money_add", "remember", "save_note", "update_note", "suggest_idea", "set_reminder", "client_note", "plugin_enable"}),
    (r"создал", {"save_note", "lab_write", "site_create", "plugin_create", "create_skill", "write_file", "start_task"}),
    (r"позвонил|звоню|набрал", {"close_call"}),
    (r"нарисовал|сгенерировал|переделал|перерисовал", {"photo", "art_draw", "art_photo"}),
    (r"распечатал|отправил[аи]?\s+на\s+(?:печать|принтер)|напечатал", {"print_file"}),
)


def _narrow(a):
    """Действие журнала -> имя того узкого, что сделано («Деньги» op add — money_add): крупное без llm.big_all пишется в
    журнал своим именем, а роды «сделала» (_FAMILY) — по узким (стенд 11.12, money_short: «Записала расход» при удавшемся
    money — проверку спросили, и она назвала запись «не сделано»)."""
    n = str(a.get("name") or "")
    try:
        import domains
        if n not in domains.BIG_NAMES:
            return n
        args = a.get("args")
        args = json.loads(args) if isinstance(args, str) else args
        return str(domains.lower({"name": n, "args": args}).get("name") or n) if isinstance(args, dict) else n
    except Exception:  # noqa: BLE001 — обрезанные аргументы и прочее: имя как есть
        return n


def backed(answer, acts):
    """Каждое «сделала» от первого лица — с удавшимся действием того же рода; «готово / сделала» — с любым удавшимся."""
    ok = {x for a in acts or [] if _did(a) for x in (str(a.get("name") or ""), _narrow(a))}
    if not ok:
        return False
    a = str(answer or "")
    for m in MAYBE.finditer(a):
        if _NOT_ME.search(a[max(0, m.start() - 24):m.start()]):
            continue
        w = m.group(0).lower()
        fam = next((names for rx, names in _FAMILY if re.match(rx, w)), None)
        if fam is not None and not (fam & ok):
            return False
        if fam is None and not re.match(r"готов|сделал|выполнил|done", w):
            return False                               # «удалось понять» нельзя — пусть решает модель-проверка
    return True


def check(ask, answer, acts, call, earlier=None):
    """call(system, user) -> текст ответа модели. -> список утверждений без основания ([] — всё сходится или проверка не нужна).
    earlier — сделанное раньше в разговоре (xray.earlier): «ты не поставила?» — «поставила» про прошлый ход — правда (№1303)."""
    a = str(ask or "")
    if not need_check(answer) or (info_ask(a) and not (says_done(answer) and not QUESTION.search(a) and not READ_ASK.search(a))):
        return []
    if backed(answer, acts):
        return []
    user = (f"Просьба человека: {str(ask or '')[:600]}\n\nОтвет ассистента: {answer.strip()[:1500]}\n\nЖурнал хода:\n{journal_text(acts)}"
            + earlier_text(earlier))
    try:
        return parse(call(PROMPT, user))
    except Exception:  # noqa: BLE001 — проверка не должна ломать ответ
        return []


# род утверждения проверки по предмету, а не по глаголу: «утверждается категория «кафе»…» — про трату
_KIND_NOUN = (
    (r"трат|расход|доход|категори|сумм|руб|byn|usd|eur|доллар|евро", {"money_add", "money_fix"}),
    (r"напоминани|будильник|таймер", {"set_reminder", "change_reminder", "schedule_job", "cancel_reminder"}),
    (r"заметк|список|списк", {"save_note", "update_note"}),
    (r"сообщени|письм|маме|папе", {"close_send", "send_email", "send_telegram", "team_message"}),
    (r"громкост|звук", {"set_volume"}),
    (r"радио|музык|трек|песн", {"play_radio", "play_music", "media_control", "yandex_music", "play_youtube"}),
)


def _kinds(claim):
    """Утверждение проверки -> какими действиями оно было бы правдой (по глаголу «записала…» и по предмету «трата…»);
    пусто — не знаем (тогда считаем несделанным другим)."""
    t = str(claim or "").lower().replace("ё", "е")
    out = set()
    for rx, names in _FAMILY:
        if re.search(r"(?<![а-я])(?:" + rx + r")", t):
            out |= names
    for rx, names in _KIND_NOUN:
        if re.search(rx, t):
            out |= names
    return out


def _reason(result):
    """Причина неудачи для человека: первая фраза, без подсказок модели и без «None»."""
    src, cut, depth = str(result or "ошибка").strip(), None, 0
    for i, ch in enumerate(src):                     # конец первой фразы — вне кавычек («Позвонить в 15.30» не рвём; ревью 1.1.91)
        depth += (ch == "«") - (ch == "»")
        if depth <= 0 and ch in ".!?" and re.match(r"\s+[А-ЯЁA-Z«]", src[i + 1:]):
            cut = i
            break
    r = src[:cut] if cut is not None else src
    r = re.split(r"\s+(?=(?:Не говори|Спроси|Скажи|Так и скажи|Предложи)\b)", r)[0]
    r = re.sub(r"\s*(?<![\w/\\.])None(?![\w/\\.])", "", r).strip(" .;,—:")    # «None» — только отдельным словом, не в пути
    return (r[:120] or "ошибка").rstrip(".")


def honest(unbacked, acts, answer=""):
    """Поправка правдой: что на самом деле — из журнала. Утверждение есть в ответе дословно (проверка вернула саму фразу) —
    не цитируем его второй раз (№1374, 07.12: «Поправлюсь: на самом деле это не сделано — Записала: продукты…»).
    Стенд 11.12 — класс «поправка спорит сама с собой»: «…это не сделано — поставила напоминание на завтра» (цитата от
    первого лица после «не сделано») и «…не сделано — утверждается категория …», когда трата записана, но не в ту
    категорию. Правило: сделанное говорит программа по итогу действия (say), «не сделал» — только когда не сделано
    ничего, а слова проверки — лишь в кавычках."""
    failed = [a for a in acts or [] if not a.get("ok")]
    # стенд 16.12: «Не вышло: Деньги: записать — не записано — суммы None нет в с…» — человеку ушли сырые слова ошибки и
    # подсказки модели («Не говори…», «Спроси человека…»). Человеку — только первая фраза причины, без служебного
    tail = (" Не вышло: " + "; ".join(f"{a.get('title') or a.get('name')} — {_reason(a.get('result'))}" for a in failed[:2]) + ".") if failed else ""
    did = [a for a in acts or [] if _did(a)]
    says = []
    for a in did:
        s = str((a.get("out") or {}).get("say") or "").strip()
        if s and s not in says:
            says.append(s)
    all_say = bool(did) and all(str((a.get("out") or {}).get("say") or "").strip() for a in did)
    if all_say:
        # рецензия 1.1.74: «на деле так» — только про то, что сделано того же рода (трата есть, а категория не та); о
        # несделанном другом («…и отправила маме») — прямо: «А «…» — не сделано»
        names = {x for a in did for x in (str(a.get("name") or ""), _narrow(a))}
        other = [u for u in unbacked or [] if not (_kinds(u) & names)]
        if not other:
            return "Поправлюсь, на деле так: " + " ".join(says) + tail
        what_ = "; ".join(f"«{str(u).strip(' «».')}»" for u in other)
        return "Поправлюсь, на деле так: " + " ".join(says) + f" А {what_} — не сделано.{tail} Скажите ещё раз — сделаю."
    n = lambda x: re.sub(r"[^а-яa-z0-9]+", "", str(x or "").lower().replace("ё", "е"))  # noqa: E731
    if any(len(n(u)) >= 12 and n(u)[:40] in n(answer) for u in unbacked or []):
        return (f"Поправлюсь: часть сказанного не сделана.{tail} Скажите ещё раз — сделаю." if did else
                f"Поправлюсь: на самом деле я этого не сделал.{tail} Скажите ещё раз — сделаю.")
    what = "; ".join(f"«{str(u).strip(' «».')}»" for u in unbacked)
    return f"Поправлюсь: на самом деле не сделано: {what}.{tail} Скажите ещё раз — сделаю."
