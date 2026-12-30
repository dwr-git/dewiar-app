"""Движок Dewiar: вызов инструментов с подтверждением, напоминания и будильник, синхронизация устройств, деньги.
Примесь класса Engine (core/engine.py): методы смешиваются в него, self — это Engine.
Состав: _use_tool/_confirm (политика, защита и вопрос «да/нет» голосом или кнопками Telegram); звонок будильника
(_on_reminder → _alarm_loop → alarm_finish) и голосовые «отложи/понял»; команды студии для напоминаний и дел;
быстрые ответы без модели (_capture, _say_quick, _money_cmd); сводка месяца для календаря (calendar_month).
Связи: разбор времени — when.py, расписание дел — jobs.py, деньги — money.py, синхронизация — sync.py и cloud.php.

Части (чистое ядро, 1.0.16): acts_confirm — «да/нет»; acts_quick — команды без модели; acts_alarm — напоминания и
будильник; acts_devices — свои устройства; acts_day — деньги и календарь; acts_base — слова просьб и помощники. Здесь —
_use_tool (политика, защита, вызов) и то, что рядом с ним: файлы напоминаний, источники ответа, передача специалисту."""
from engine_base import *  # noqa: F401,F403 — общие импорты и помощники движка
import os
import modules


from acts_base import (
    art_page, _att_word, BRACKET_READ, CAPTURE_FOLDER, CONFIRM_NO, confirm_word, CONFIRM_YES, _CONFIRM_YES_RX,
    DRAFT_KINDS, DRAFT_RX, GEN_IMG_RX, NOTE_ASK_RX, NOTE_TOOLS, _PIC, QUERY_TOOLS, REMIND_ASK_RX, ROUTE_MAX, ROUTINE_HEAD,
    UPDATE_ASK_RX)  # noqa: F401 — прежние имена на месте
from acts_confirm import ConfirmMixin
import outside_guard as OG
from acts_files import FilesQuickMixin
from acts_quick import QuickMixin
from acts_alarm import AlarmMixin
from acts_devices import DevicesMixin
from acts_day import DayMixin

def cancel_mismatch(rem, asked, args):
    """№1312 (04.12, Миша): «через 35 минут уточнение по поводу мероприятий в субботу, я уже уточнил, отмени» — модель
    отменила «16:38 — пора выключать комп и бежать на автобус», а «Уточнить по поводу мероприятия на субботу» на 16:00
    осталось; сказала «отменила». Отменяем то, о чём просят: выбранное не делит с просьбой ни одного слова, а другое
    напоминание делит хотя бы два — не отменяем, подсказываем подходящее. -> текст для модели или "" (всё в порядке)."""
    if rem is None:
        return ""
    import done as D
    try:
        picked = rem.find(str(args.get("id") or args.get("text") or ""))
        items = list(getattr(rem, "items", []) or [])
    except Exception:  # noqa: BLE001
        return ""
    ask = set(D.stems(asked))
    if not picked or not ask:
        return ""
    over = lambda x: len(ask & set(D.stems(x.get("text") or "")))
    if any(over(x) for x in picked):
        return ""
    best = max((x for x in items if x not in picked), key=over, default=None)
    if best is None or over(best) < 2:
        return ""
    names = ", ".join("«" + str(x.get("text") or "")[:60] + "»" for x in picked[:2])
    return (f"Не отменено: {names} — не то, о чём просит человек. По его словам подходит «{str(best.get('text') or '')[:80]}» "
            f"(id {best.get('id')}, {str(best.get('at') or '')[:16].replace('T', ' ')}) — отмени его (cancel_reminder с этим id), "
            "а если сомневаешься — коротко спроси.")


# «перенеси», «сдвинь», «на 10 минут раньше», «поменяй время» — просьба изменить уже поставленное, а не поставить новое
MOVE_ASK_RX = re.compile(r"(?:перенес|передвин|сдвин|перемест|отодвин)\w*|(?:поменя|измени)\w*\s+(?:\w+\s+)?время|\bраньше\b|\bпозже\b", re.I)
_TXT = lambda t: re.sub(r"[^\wа-яё]+", " ", str(t or "").lower().replace("ё", "е")).strip()


def move_instead(rem, asked, args):
    """Владелец 05.12: «перенеси время выхода на автобус сегодня с 14:55 на 14:45» — модель вызвала set_reminder (с выдуманным
    cancel_id), и в «Делах» стало два «Выйти на автобус». Просьба — перенести, а вызов — поставить новое с тем же текстом:
    переносим то, что есть (change_reminder). -> аргументы change_reminder или None (ставить новое, как раньше)."""
    if rem is None or not MOVE_ASK_RX.search(str(asked or "")) or args.get("repeat"):
        return None
    try:                                               # время — тем же разбором, что у set_reminder (when / at / in_minutes)
        from tools_remind import _when
        dt, rep, _t, kind = _when(dict(args))
    except Exception:  # noqa: BLE001
        return None
    if rep or kind != "reminder" or dt <= datetime.now():
        return None
    mon = ("января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря")
    when = f"{dt.day} {mon[dt.month - 1]} в {dt:%H:%M}"
    try:
        items = [x for x in (getattr(rem, "items", []) or []) if x.get("kind") not in ("alarm", "timer", "job", "brief") and not x.get("paused")]
    except Exception:  # noqa: BLE001
        return None
    for k in ("cancel_id", "replace_id", "old_id", "id"):            # модель сама назвала, какое заменить
        hit = [x for x in items if str(x.get("id")) == str(args.get(k) or "")]
        if hit:
            return {"id": hit[0]["id"], "when": when}
    same = [x for x in items if _TXT(x.get("text")) and _TXT(x.get("text")) == _TXT(args.get("text"))]
    return {"id": same[0]["id"], "when": when} if len(same) == 1 else None


# поручение дела по расписанию само просит фоновую задачу («запусти задачу…», «в фоне») — только тогда start_task (№1295)
TASK_JOB_RX = re.compile(r"(?:запуст|начн|начина|постав|созда|заведи)\w*\s+(?:[а-яё]+\s+){0,2}задач|в\s+фоне|фонов\w*\s+задач|start_task", re.I)

class ToolsMixin(ConfirmMixin, QuickMixin, FilesQuickMixin, AlarmMixin, DevicesMixin, DayMixin):
    # ---------- инструменты ----------

    def _note_asked(self, asked):
        """Просили записать — этой фразой или переспросом о недавней просьбе (№1522: три прошлые фразы, за 20 минут)."""
        from acts_base import note_asked
        # 20 минут — от самой просьбы (ревью 1.2.2: не от последнего хода — болтовня не продлевает старую просьбу);
        # у записи без времени (после перезапуска: conv.save хранит не всё) — по последнему ходу
        now, fresh = time.time(), time.monotonic() - (getattr(self, "last_turn_time", 0) or 0) < 20 * 60
        prev = [m.get("content") for m in (getattr(self, "history", None) or [])[-8:] if m.get("role") == "user"
                and (now - m["t"] < 20 * 60 if isinstance(m.get("t"), (int, float)) else fresh)]
        return note_asked(asked, prev)

    def _use_tool(self, turn, call, sentences):  # noqa: C901
        """Выполнить вызов инструмента от модели: политика (выключен / спросить), защита от опасного, подтверждение,
        запуск. Шлёт события «tool» в окно. -> результат инструмента или текст для модели (отказ, ошибка, защита)."""
        name, args = call["name"], call["args"]
        on, need_confirm = self.toolbox.policy(name)
        title = self.toolbox.title(name)
        log.info("🛠  %s %s", name, redact(json.dumps(args, ensure_ascii=False))[:200])
        if not on:
            m = modules.of(name)
            if m is not None and self.toolbox.fuse.tripped(m["id"]):    # предохранитель (1.0): не «выключен пользователем»
                return (f"«{m['title']}» сейчас на паузе после сбоя и вернётся сама через несколько минут — скажи это человеку "
                        "одной фразой; остальное работает.")
            t_en = (self.s.get("tools") or {}).get("enabled", {}) if getattr(self, "s", None) is not None else {}
            if t_en.get(name) is False or (name in __import__("tools").DEFAULT_OFF and not t_en.get(name)):
                return f"Инструмент {name} выключен пользователем."
            # рецензия 1.1.76: «Файлы» op print на сервере — принтера нет, а не «выключил пользователь»
            return (f"Действие {name} здесь недоступно (на этом устройстве его нет или оно не подключено) — скажи это человеку "
                    "одной фразой, без догадок о причине.")
        if isinstance(args, dict) and args.get("_truncated"):
            # GitHub #45 (19.11): ответ модели оборвался по лимиту длины посреди аргументов, llm.py их «закрыл» (repair_json),
            # а чат выполнял как есть — save_note сохранял начало заметки и отвечал «Записал». Чтение и поиск — можно (хуже
            # не будет), а то, что меняет данные, с обрезанными аргументами не делаем: модели — почему и как повторить
            args = call["args"] = {k: v for k, v in args.items() if k != "_truncated"}
            if name not in BRACKET_READ:
                log.warning("✂ %s: аргументы оборвались по лимиту длины — не выполняю", name)
                turn.tools_err = getattr(turn, "tools_err", []) + [(name, "не выполнено: ответ оборвался по лимиту длины")]
                return (f"Не выполнено: твой ответ оборвался по лимиту длины посреди аргументов {name} — они дошли не целиком, "
                        "а с обрезанными данными я ничего не меняю. Повтори вызов короче: длинный текст — частями (сначала начало, "
                        "потом продолжение тем же инструментом или update_note). Человеку не говори, что сделано.")
        from tools import TOOLS as _BUILTIN
        if name in _BUILTIN and hasattr(self, "health_use"):   # «чем пользуются» (13.11): какие встроенные умения зовёт модель —
            self.health_use("t:" + name)                   # только имя (плагины и MCP — свои имена людей, их не считаем)
        asked = getattr(turn, "asked", None)
        # дело по расписанию (via_job): его шаги в окнах не показываем — человеку только итог или ничего (владелец 11.11:
        # «запустились какие-то процессы — „Навык — готово“, а результата нет, непонятно, что это и зачем»)
        _temit = (lambda **kw: None) if getattr(turn, "via_job", False) else (lambda **kw: self.emit("tool", **({"args": args} if kw.get("status") in ("error", "declined") else {}), **kw))
        if name == "start_task" and isinstance(args, dict) and getattr(turn, "via_job", False):
            # №1295 (03.12, «баланс тает на глазах»): утренняя сводка сама запускала фоновую задачу «Вечерний дайджест» —
            # десятки шагов по 20–40 тыс. токенов (0,5–2,5 млн за раз) на своём ключе, каждое утро. Дело по расписанию —
            # короткий ответ; фоновая задача — только если о ней само поручение («запусти задачу…»)
            job = re.search(r"\[Дело по расписанию\][^«]*«([^»]*)»", str(asked or ""))
            if not (job and TASK_JOB_RX.search(job.group(1))):
                log.info("🧵 Дело по расписанию: фоновую задачу без просьбы о ней не запускаю")
                return ("Не запущено: в деле по расписанию фоновые задачи не запускаю — они долгие и тратят много обращений к "
                        "модели. Ответь сам, коротко, по тому, что уже есть; о задаче не говори.")
            args = dict(args, _unattended=True)           # дело по расписанию: спросить «начинаю?» некого (HARNESS 7)
        if name in QUERY_TOOLS and isinstance(args, dict) and not str(args.get("query") or "").strip() and asked:
            # экзамен 0.38.49: find_notes({}) — модель потеряла аргументы, и «вспомни, что я говорил про работу» искало
            # «ничего»; тема — из самой просьбы («…про работу» → «работу»), иначе просьба целиком
            m = re.search(r"(?<![а-яё])(?:про|насч[её]т|об?|по поводу)\s+([^\s,.?!]+(?:\s+[^\s,.?!]+)?)", asked, re.I)
            args["query"] = (m.group(1) if m else asked).strip()[:200]
            if name == "show_images":                  # «сгенерь картинку …» — искать само «…», без просьбы
                args["query"] = GEN_IMG_RX.sub(" ", args["query"]).strip(" \t\"«»") or args["query"]
            log.info("🛠  %s без запроса — беру из просьбы: %s", name, redact(args["query"]))
        if name == "save_note" and asked:
            from quality import APPT_NOTE, appt_ask
            if appt_ask(asked) and not getattr(turn, "appt_told", False):      # второй раз за ход не спорим: модель видит разговор целиком (№1583)
                turn.appt_told = True                  # дело со временем — в «Дела», а не в заметки (отчёт №94, 19.10)
                log.info("📝 дело со временем — не в заметки, а напоминанием")
                return APPT_NOTE
        if name in ("save_note", "update_note") and asked is not None and not self._note_asked(asked) \
                and not (name == "update_note" and UPDATE_ASK_RX.search(asked)):
            # стихи, список идей, ответ на вопрос — в чат, а не в заметки без спроса (экзамен 11.10: «записала это в
            # заметку», хотя просили просто четверостишие)
            log.info("📝 save_note без просьбы записать — не пишу")
            # экзамен 17.10: на «Не записано» модель сказала человеку «Не вышло, система не дала сохранить» — это не сбой
            return ("Записывать не нужно: пользователь не просил сохранять. Это не ошибка — ничего о записи и сбоях не "
                    "говори, просто ответь на вопрос прямо в чате (список — пунктами в самом ответе).")
        if name == "set_reminder" and asked and isinstance(args, dict):
            args = self._reminder_time_guard(asked, args)
            ch = move_instead(getattr(self, "reminders", None), asked, args)
            if ch:                                     # просили перенести — переносим то, что есть, а не ставим второе
                log.warning("✋ set_reminder при «перенеси» — переношу имеющееся %s: %s", ch["id"], ch["when"])
                name, args = "change_reminder", ch
        if name == "cancel_reminder" and asked and isinstance(args, dict):
            why = cancel_mismatch(getattr(self, "reminders", None), asked, args)
            if why:
                log.warning("✋ cancel_reminder: %s", why[:160])
                return why
        if name in ("run_command", "server_run") and not str((args or {}).get("command") or "").strip():
            # экзамен 0.99 (15.11): run_command {} — пустой вызов, а человеку «Выполнить?» с пустой командой и «жду вашего
            # да»; «сколько места на диске» так и не узнали. Пустой вызов — не вопрос человеку, а подсказка модели
            log.info("🛠 %s без команды — не спрашиваю «Выполнить?»", name)
            _temit(name=name, title=title, status="error", error="без команды")
            return ("Команда пустая — ничего не выполнено, человека не спрашивай. Место на диске, память, нагрузка — "
                    "system_status (сразу, без вопроса). Разобрать папки и предложить структуру — start_task. Иначе вызови "
                    "run_command снова, с самой командой в поле command.")
        blocked, force, warn_q = self.toolbox.guard(name, args)
        if blocked:
            log.warning("🛡 Защита: %s %s — %s", name, json.dumps(args, ensure_ascii=False)[:200], blocked)
            _temit(name=name, title=title, status="error", error="защита: " + blocked)
            return (f"Защита Dewiar не дала это сделать: {blocked}. Объясни пользователю коротко и спокойно, что такое "
                    "ассистент не удаляет и не делает (это может сломать компьютер или стереть важное), и предложи "
                    "безопасный вариант — например, назвать конкретные файлы, которые убрать в корзину.")
        if need_confirm and not force and self.toolbox.auto_ok(name, args):
            need_confirm = False                       # команды «только посмотреть» (напр. на сервере) — без вопроса, если так настроено
        # рецензия 0.86 (№603): вызов, записанный текстом «[Вызов инструмента: …]», — не настоящий вызов модели; его можно
        # подсунуть. Только чтение — сразу, всё, что пишет людям, меняет данные или дом, — через «Выполнить?», всегда
        br_strict = bool(call.get("bracket")) and name not in BRACKET_READ
        if br_strict and name == "set_reminder" and REMIND_ASK_RX.search(asked or ""):
            # владелец 19.11: «попросил на завтра напомнить, а она зачем-то спросила разрешение». Напоминание — только себе:
            # никому не пишет и ничего не стирает, а «напомни» человек сказал сам — это и есть разрешение
            br_strict = False
        if br_strict:
            log.info("🛠 %s записан текстом — спрашиваю «Выполнить?»", name)
            need_confirm = True
        # проверка безопасности 22.11 (outside_guard): после чтения текста извне — незнакомый адрес и сообщение человеку
        # только с «да»; адрес домашней сети — только названный человеком
        why = OG.check(name, args, asked or "", getattr(turn, "seen_out", ()), getattr(turn, "outside", False),
                       searched=getattr(turn, "outside_by", set()) == {"web_search"})
        if why == OG.NOT_FOUND and name == "read_webpage":
            log.info("🛡 %s — не открываю: %s", name, why)
            _temit(name=name, title=title, status="error", error="адреса нет в найденном")
            return OG.READ_NO
        if name == "create_skill" and str(args.get("name") or "").strip().lower() in getattr(turn, "skills_made", ()):
            # экзамен 24.12 (skill_create_782): создан — и тут же второй такой вызов: «Выполнить?», в ответе «готово» и «жду вашего „да“» разом
            log.info("↺ create_skill «%s» уже сделан в этом ходе — не повторяю", args.get("name"))
            return "Этот навык уже создан в этом ходе и работает — второй раз не нужно, подтверждать нечего. Скажи одной фразой, что готово, и где его поправить: студия → «Плагины» → «Навыки»."
        if need_confirm and not force and not br_strict and not getattr(turn, "outside", False) and self._asked_for(turn, name, args):
            log.info("🛠 %s — человек сам об этом попросил, без «Выполнить?»", name)
            need_confirm = False
        if why and not need_confirm:
            log.info("🛡 %s — спрашиваю «Выполнить?»: %s", name, why)
            need_confirm = True
        if need_confirm and not force:
            # стенд 29.11 (rep_skill_missing, Qwen): run_command({}) — пустая команда, и человеку «Жду вашего „да“ — кнопкой
            # «Выполнить»» на ничего. Без обязательных полей спрашивать нечего — модели сразу ошибка, человека не тревожим
            try:
                from tools import TOOLS as _TT
                sch = (_TT.get(name) or (None, {}))[1] or {}
                miss = [k for k in sch.get("required") or [] if not str((args or {}).get(k) or "").strip()]
            except Exception:  # noqa: BLE001
                miss = []
            if miss:
                log.info("🛠 %s без %s — не спрашиваю «Выполнить?», возвращаю модели", name, ", ".join(miss))
                return (f"Ошибка: {name} вызван без {', '.join(miss)} — ничего не выполнено и человека не спрашивали. Если это "
                        "действие и правда нужно — вызови его заново с заполненными полями; не нужно — ответь словами, что нашла. "
                        "Не проси человека подтвердить или сказать «да»: подтверждать нечего (стенд 08.12: «Подтверди «да», и я "
                        "посмотрю» на пустую команду). Чего не нашла — так и скажи и спроси название.")
        if need_confirm or force:
            question = warn_q or self.toolbox.describe(name, args)
            # №353 (пакет 27.10 12:22): разбор сервера — двадцать команд подряд, и каждая — «На сервере … выполнить?
            # Подробности — на экране. Скажите «да» или «нет»» целиком, в ответе это читалось как «зациклился». Вторая и
            # дальше за ход — коротко; команда «только посмотреть» — можно ответить «всегда»: такие на этом сервере
            # дальше без вопроса (тот же выбор, что в студии → «Серверы» → «спрашивать только изменения»).
            ro = name == "server_run" and not force and self.toolbox.server_readonly(args)
            # №1465, №1466, №1453: терминал этого компьютера — команда «только посмотреть» тоже может стать «всегда»
            loc = (name == "run_command" and not force and not ro and not why and not warn_q and not br_strict
                   and getattr(self.toolbox, "local_readonly", lambda a: False)(args))
            # №1213 (30.11, «Домашний кинотеатр»: «каждый раз просит разрешение на плагин… как включить один раз»): действие
            # плагина — тоже «всегда»: это действие этого плагина дальше без вопроса (studio → «Безопасность» — вернуть вопрос)
            plug = not force and not ro and bool(getattr(self, "mcp", None)) and self.mcp.has(name) and not why and not warn_q
            n_conf = getattr(turn, "confirms", 0)
            turn.confirms = n_conf + 1
            if not force and not n_conf and not br_strict and self._just_agreed(turn):
                # №478 (ПК 0.76): модель спросила словами «запустить?», человек ответил «да» — и тут же второй вопрос
                # «Выполнить?», который никто не ждал: 15 с тишины — и «отказ». Только что согласились — это и есть ответ
                log.info("Подтверждение: да (только что ответили «%s» на вопрос)", (turn.asked or "")[:20])
                ok = True
            else:
                turn.asking = title or name                 # №625–628: что ждёт разрешения (если перебьют на вопросе)
                ok = self._confirm(turn, question, sentences, always="plugin" if plug else "local" if loc else ro, again=n_conf)
                # №1466: «не спрашивай подтверждения» сразу после — о каком действии речь (acts_quick._no_ask_cmd)
                self._last_ask = {"name": name, "title": title or name, "loc": bool(loc), "plug": bool(plug), "ro": bool(ro),
                                  "server": str(args.get("server") or "") if ro else "", "t": time.monotonic(), "ok": bool(ok)}
                turn.asking = ""
            if ok == "always" and plug:
                self.s.update({"tools": {"confirm": {name: False}}})
                log.info("🧩 «%s» — дальше без вопроса (ответили «всегда»)", title or name)
            elif ok == "always" and loc:
                self.s.update({"tools": {"run_ask": "changes"}})
                log.info("💻 Команды «только посмотреть» на этом компьютере — дальше без вопроса (ответили «всегда»)")
            elif ok == "always":
                try:
                    srv = self.toolbox.hooks["servers"]
                    s_ = srv.find(str(args.get("server") or ""))
                    srv.update(s_["id"], {"ask": "changes"})
                    log.info("🖥 «%s»: команды «только посмотреть» — дальше без вопроса", s_.get("name"))
                except Exception as e:  # noqa: BLE001
                    log.info("сервер: «всегда» не сохранилось: %s", e)
            if ok is None:                             # промолчали — это не «нет» (№478: «отвечаю „да“ — считает отказом»)
                _temit(name=name, title=title, status="error", error="ответа не было — спрошу ещё раз")
                # экзамен 1.0.22 (skill_create_782): «Выполнить?» без ответа — а в ответе «Создала навык». Не сделано — записываем,
                # чтобы проверка «сказала, что сделала» (failed_claim) это поймала
                turn.tools_err = getattr(turn, "tools_err", []) + [(name, "не выполнено: человек ещё не ответил «да» на «Выполнить?»")]
                return ("Пользователь не ответил на вопрос «Выполнить?» — ответа не дождалась, это НЕ отказ. Ничего не делай; "
                        "одной фразой скажи, что ждёшь его «да» (кнопкой «Выполнить» или словами), и спроси ещё раз. "
                        "Не говори, что он отказался.")
            if not ok:
                _temit(name=name, title=title, status="declined")
                return "Пользователь отказался. Ничего не делай и коротко подтверди отказ."
        detail = _tool_detail(name, args)
        _temit(name=name, title=title, status="run", args=args, detail=detail)
        try:
            import tools_base                           # дело по расписанию — «выполни сам»: навык-сценарий отдаёт шаги (Tools.run)
            tools_base.CALL.job = bool(getattr(turn, "via_job", False) or getattr(turn, "raw", False))
            try:
                res = self.toolbox.run(name, args)
            finally:
                tools_base.CALL.job = False
            turn.tools_ok = getattr(turn, "tools_ok", []) + [name]
            if name == "create_skill":
                turn.skills_made = getattr(turn, "skills_made", ()) + (str(args.get("name") or "").strip().lower(),)
            if name == "open_url":
                self._site_opened(args.get("url"))
            if name == "show_images" and asked and GEN_IMG_RX.search(asked):
                # отчёт 70: «сгенерь картинку „Жека-пулемёт“» — показали найденные в интернете и выдали за ответ; рисовать
                # картинки Dewiar не умеет — пусть модель скажет это честно
                art = next((n for n in (self.mcp.status().get("artist-main") or {}).get("tools") or [] if n == "art_draw"), "") \
                    if getattr(self, "mcp", None) else ""
                note = ("\n\nВАЖНО: это картинки, найденные в интернете, а не нарисованные. Рисовать ты умеешь сама — плагином "
                        "«Художник» (действие …art_draw): нарисуй то, что просили, а найденное покажи только как примеры."
                        if art else
                        "\n\nВАЖНО: это картинки, найденные в интернете, а не нарисованные. Рисовать (генерировать) картинки "
                        "Dewiar пока не умеет — скажи об этом честно одной фразой и предложи найденные как похожие; "
                        "нарисовать сама сможешь, если включить плагин «Художник» (студия → «Плагины») — предложи. "
                        "Не говори «нарисовала» и «сгенерировала».")
                res = dict(res, text=str(res.get("text", "")) + note) if isinstance(res, dict) else str(res) + note
            if name == "set_reminder" and asked and "\n\nВложения:" in asked and isinstance(res, str):
                res = self._reminder_link_files(turn, res)
            if re.search(r"art_(?:draw|animate)$", name):     # «Художник»: посмотреть на рисунок глазами (владелец 12.11)
                bad = self.eyes_page(art_page(res["text"] if isinstance(res, dict) else str(res)), str(args.get("title") or asked or ""))
                if bad:
                    note = (f"\n\nПОСМОТРЕЛА НА РИСУНОК (снимок экрана): {bad}. Поправь рисунок (тот же title, replace=true) — "
                            "это недоработка, а не вкус.")
                    res = dict(res, text=str(res.get("text", "")) + note) if isinstance(res, dict) else str(res) + note
            out = res["text"] if isinstance(res, dict) else str(res)
            if name in FACT_TOOLS and out.strip():          # что узнала — коротко в историю разговора (engine_answer)
                turn.facts = (getattr(turn, "facts", []) + [fact_line(name, args, out)])[-FACTS_PER_TURN:]
            from outcome import out_of
            _temit(name=name, title=title, status="done", detail=detail, result=out[:1500], outcome=out_of(res),
                   # экзамен: судье — то, что видела модель, а не начало (24.12: новость из середины страницы судья счёл выдумкой)
                   **({"full": out[:9000]} if len(out) > 1500 and os.environ.get("DEWIAR_EXAM_LAUNCH") else {}))   # журнал хода (1.1.53)
            if name in NOTE_TOOLS:                          # №633: удалила или поправила заметку — открытый список «Заметок» освежается
                self.emit("notes_changed")
            log.info("   ↳ %s", (res["text"] if isinstance(res, dict) else res)[:160].replace("\n", " "))
            turn.seen_out = (getattr(turn, "seen_out", []) + [out[:30000]])[-20:]
            if getattr(turn, "via_job", False):            # №1388: дело-проверка помнит, какие письма уже видело (job_watch)
                import job_watch
                job_watch.note(turn, name, out, args)
            mcp_ = getattr(self.toolbox, "mcp", None)
            if name in OG.OUTSIDE or (mcp_ is not None and mcp_.has(name)):
                turn.outside_by = getattr(turn, "outside_by", set()) | {name}
                turn.outside = True                         # чужой текст в ходе: дальше — outside_guard.check
                res = OG.mark(res)
            return res
        except (ToolError, SkillError, MCPError) as e:
            log.info("   ↳ Ошибка: %s", redact(str(e))[:200].replace("\n", " "))    # №316 (пакет 27.10): в журнале не было видно, чем кончилось
            _temit(name=name, title=title, status="error", error=str(e))
            turn.tools_err = getattr(turn, "tools_err", []) + [(name, redact(str(e))[:300])]   # №573: не выдавать за сделанное
            return f"Ошибка: {e}"
        except Exception as e:  # noqa: BLE001
            log.exception("инструмент %s", name)
            shut = folder_blocked(e)                        # Windows не дала записать (№1321; пакет 30.12 — «запомни»): сказать, что делать
            why = folder_blocked_note(shut) if shut else str(e)
            _temit(name=name, title=title, status="error", error=why)
            turn.tools_err = getattr(turn, "tools_err", []) + [(name, redact(why)[:300])]
            return f"Ошибка: {why}"

    def _reminder_link_files(self, turn, res):
        """Модель поставила напоминание в ответ на сообщение с картинками или файлами («вот скрины, напомни завтра
        обсудить их с Сашей») — те же вложения кладём в заметку и привязываем к напоминанию: в срок они в окне.
        -> результат инструмента с пометкой для модели."""
        from engine_answer import ATT_PATH_RX, REF_RX
        m = re.search(r"\(id ([0-9a-f]+)\)", res)
        item = self.reminders.get(m.group(1)) if m else None
        if not item:
            return res
        note = getattr(turn, "att_note", None)
        if note is None:
            data = []
            for rel in dict.fromkeys(ATT_PATH_RX.findall(turn.asked.split("\n\nВложения:", 1)[1])):
                try:
                    data.append((Path(rel).name, self.workspace.safe(rel).read_bytes()))
                except Exception:  # noqa: BLE001
                    continue
            if not data:
                return res
            r = {"text": item["text"], "at": datetime.fromisoformat(item["at"])}
            try:
                note = self._reminder_note_from(r, turn.asked, data, chat=False)
            except Exception as e:  # noqa: BLE001
                log.info("Вложения к напоминанию не легли: %s", e)
                return res
            turn.att_note = note
        patch = {"note": note["path"]}
        if item["text"] in ("Напоминание", "") or REF_RX.match(item["text"]):
            patch["text"] = note["path"].rsplit("/", 1)[-1][:-3]          # «напомни об этом» — название по вложениям
        self.reminders.update(item["id"], patch)
        n = len(note["att"])
        log.info("📎 К напоминанию «%s» — вложения сообщения (%d)", item["text"], n)
        return res + f" Вложения из сообщения ({n}) приложены к напоминанию — в срок они будут прямо в окне напоминания; можно так и сказать."


    TASK_REPLY_RX = re.compile(r"разреш|дай|даю|доступ|права?\b|папк|можно|нельзя|не надо|не нужно|путь|лежит|находится|"
                               r"[a-z]:\\|/home/|~/", re.I)

    def note_files_out(self, rel, paths):
        """Фото и файлы заметки отсюда — своим телефонам (E2E, Close.natt_share), чтобы напоминание с картинками открывалось
        и там. Через 5 с одним конвертом: студия кладёт файлы по одному, а конвертов в час у облака немного."""
        if getattr(self, "close", None) is None or not paths:
            return
        with self._natt_lock():
            q = self.__dict__.setdefault("_natt_out", {})
            q.setdefault(rel, []).extend(p for p in paths if p not in q.get(rel, []))
            t = self.__dict__.get("_natt_t")
            if t is not None:
                t.cancel()
            self._natt_t = threading.Timer(5, self._natt_out_run)
            self._natt_t.daemon = True
            self._natt_t.start()

    def _natt_lock(self):
        return self.__dict__.setdefault("_natt_lk", threading.Lock())

    def _natt_out_run(self):
        with self._natt_lock():
            q, self._natt_out = dict(self.__dict__.get("_natt_out") or {}), {}
        for rel, paths in q.items():
            try:
                files = [(p, self.workspace.safe(p)) for p in paths]
                files = [(r, f) for r, f in files if f.is_file()]
                sy = getattr(self, "sync", None)
                sid = sy.note_sid(rel) if sy is not None else ""
                if files and sid:
                    self.close.natt_share(sid, rel.rsplit("/", 1)[-1][:-3], files)
            except Exception as e:  # noqa: BLE001 — нет связи или входа: на телефоне останется заметка без картинок
                log.info("вложения заметки — телефону: не отправились: %s", e)

    def capture_save(self, text, files, images):
        """«Закинуть идею» (окно capture.html по Ctrl+Alt+N): без модели и без голоса. «Напомни завтра в 10 …» —
        напоминание (с картинками — в их заметке, как _reminder_with_files), остальное — заметка в «Заметки/Идеи»
        с картинками и файлами. -> {kind, title, when?, path?, att}."""
        import base64
        from when import parse as parse_when
        data = []
        for k, im in enumerate(images[:12]):
            mime = im[5:im.index(";")] if im.startswith("data:") and ";" in im[:40] else "image/jpeg"
            ext = {"image/png": ".png", "image/webp": ".webp", "image/gif": ".gif"}.get(mime, ".jpg")
            files.append({"name": time.strftime("Снимок %d.%m %H-%M-%S") + (f" ({k + 1})" if k else "") + ext, "b64": im})
        for f in files[:12]:
            raw = str(f.get("b64") or "")
            try:
                b = base64.b64decode(raw.split(",", 1)[1] if raw.startswith("data:") else raw)
            except ValueError:
                continue
            if b:
                data.append((Path(str(f.get("name") or "файл")).name or "файл", b))
        text = re.sub(r"[ \t]+\n", "\n", str(text or "")).strip()
        if not text and not data:
            raise ValueError("пусто — напишите мысль или вставьте картинку")
        r = parse_when(text) if re.match(r"(?i)\s*(напомни|напоминай|разбуди|будильник|таймер|засеки)", text) else None
        if r:
            from when import human
            if data:
                self._reminder_note_from(r, text, data, chat=False)
            item = self.reminders.add(r["at"], r["text"], r["repeat"], r["kind"], extra={"note": r.get("note")})
            pub = self._reminder_public(item)
            self.emit("reminder_set", item=pub, text="")
            log.info("💡 Идея → напоминание %s: %s (вложений %d)", human(r["at"]), r["text"], len(data))
            return {"kind": "reminder", "title": item["text"], "when": pub["when"], "id": item["id"], "att": pub.get("att", 0)}
        first = text.split("\n", 1)[0].strip()
        words = re.sub(r"[.!?…:;—].*$", "", first).split()          # название — до первой точки, двоеточия, тире
        title = (" ".join(words[:7]) + ("…" if len(words) > 7 else "")).strip(" ,:;—-") if words else time.strftime("Идея %d.%m %H-%M")
        note = self.workspace.note_with_files(title, text, data, folder=CAPTURE_FOLDER)
        if note["att"]:
            self.note_files_out(note["path"], [x["path"] for x in note["att"]])
        sy = getattr(self, "sync", None)
        if sy is not None:
            sy.soon.set()
        self.emit("note_saved", kind="note", title=note["path"].rsplit("/", 1)[-1][:-3], path=note["path"], text=text[:200])
        self.emit("notes_changed")
        log.info("💡 Идея → %s (вложений %d)", note["path"], len(note["att"]))
        return {"kind": "note", "title": note["path"].rsplit("/", 1)[-1][:-3], "path": note["path"], "att": len(note["att"])}

    def _turn_sources(self, items):
        """search_documents нашёл файлы — запомнить их у текущего хода; после ответа под ним — источники (_sources_done)."""
        turn = getattr(self, "turn", None)
        if turn is None:
            return
        have = {x["key"] for x in getattr(turn, "sources", [])}
        turn.sources = getattr(turn, "sources", []) + [x for x in items if x["key"] not in have]

    def _sources_done(self, turn, answer):
        """Источники ответа: файлы из поиска по документам, которые ответ называет (имя или его начало); не назвал ни
        одного, а файл один — он. -> [{kind: file, name, key, label}] (их показывают виджет и «Чат»: нажать — открыть)."""
        src = getattr(turn, "sources", None) or []
        if not src or not (answer or "").strip():
            return []
        low = answer.lower().replace("ё", "е")

        def named(x):
            stem = Path(x["name"]).stem.lower().replace("ё", "е")
            return stem and (stem in low or (len(stem) > 12 and stem[:12] in low) or x["name"].lower() in low)
        hit = [x for x in src if named(x)]
        if not hit and len({x["key"] for x in src}) == 1:
            hit = src[:1]
        return [{"kind": "file", "name": x["name"], "key": x["key"], "label": x["label"]} for x in hit[:4]]





    MAIL_TABLE_RX = re.compile(r"(?=.*(?:excel|эксел|ексел|xlsx|таблиц))(?=.*(?:почт|письм|ящик|inbox))"
                               r"(?=.*(?:подготов|сдела|выгруз|созда|состав|сформир|собер|собери|экспорт|нужн))", re.I | re.S)

    # ---------- «Поручения» с телефона руководителя (0.56) ----------

    TEAM_CMDS = ("assign", "accept", "back", "cancel", "remind", "message")


    SNOOZE_RX = re.compile(r"\b(отлож\w*|перенес\w*|позже|потом|ещ[её]\s+\d+|через\s+\d+|через\s+(?:минуту|полчаса|час)|дай\s+поспать|не\s+сейчас)\b")
    ACK_WORDS = {"выпил", "выпила", "выпью", "принял", "приняла", "пью",          # лекарство (режим «Для старших»)
                 "понял", "поняла", "понятно", "хорошо", "ок", "окей", "ладно", "готово", "сделал", "сделала", "выключи",
                 "выключай", "отключи", "спасибо", "да", "встаю", "встал", "встала", "иду", "всё", "все"}

    REMIND_ASK = re.compile(r"\b(?:напомни|напомина|напомнить|разбуди|будильник|таймер|засеки)", re.I)

    def _route(self, text):
        """Главный помощник передаёт вопрос специалисту команды (код — Кодеру, письмо — Лире, «включи» — Джарвису…).
        Только если сейчас говорит главный и в студии включено «Команда специалистов». → id или None."""
        if self.s.get("team", "route") is False:
            return None
        cur = self.personas.get(self.s.get("persona"))
        if not cur.get("main"):
            return None
        # №566: «прикрепил .md с задачей — вверху Лира, а отвечает Ирис»: в тексте приложенного файла нашлось «книгу» — и вопрос
        # ушёл библиотекарю. Специалиста выбираем по словам самого человека: без вложений и не по длинной вставке (документ,
        # промпт, письмо целиком — это не короткая просьба к специалисту, отвечает тот, с кем говорят)
        own = str(text or "").split("\n\nВложения:", 1)[0].strip()
        if not own or len(own) > ROUTE_MAX or own.count("\n") > 6:
            return None
        # слова в кавычках — чужие или пример, а не тема просьбы (экзамен 24.12: «отвечу так: „вёл проект запуска приложения…“» ушло
        # третьему персонажу посреди разговора)
        low = _norm(re.sub(r"«[^»]*»|[“„][^”“]*[”“]|\"[^\"\n]*\"", " ", own))
        if not low.strip():
            return None
        # №980, четвёртый раз (26.11): «напомни обсудить…», «напомни определиться…» уходили Патрику («обсуд», «определиться»),
        # и напоминание приходило на телефон от него. Напоминание, будильник, таймер — дело главного, не тема для специалиста
        if self.REMIND_ASK.search(low):
            return None
        order = ["agent", "lira", "jarvis", "eva", "patrik"]
        others = sorted((p for p in self.personas.all() if p.get("route") and p["id"] != cur["id"]),
                        key=lambda p: order.index(p["id"]) if p["id"] in order else -1)   # свои и из галереи — первыми
        for p in others:
            try:
                if re.search(p["route"], low):
                    return p["id"]
            except re.error:
                continue
        return None


    AGENDA_Q = re.compile(r"по\s+плану|\bплан(?:ы|ов)?\s+(?:на|у\s+(?:нас|меня))|как(?:ие|ой)\s+(?:у\s+(?:нас|меня)\s+)?(?:сегодня\s+|завтра\s+)?(?:план|дела)"
                          r"|что\s+(?:у\s+(?:нас|меня)\s+)?(?:на\s+|в\s+)?(?:сегодня|завтра|послезавтра|эт\w+\s+недел\w+)(?:\s*\?|\s*$|\s+(?:по\s+плану|запланирован|в\s+календаре))"
                          r"|расписани\w+|что\s+(?:у\s+(?:нас|меня)\s+)?запланирован|мои\s+дела|чем\s+(?:я\s+)?занят|повестк\w+\s+дня"
                          r"|что\s+мне\s+(?:сегодня\s+|завтра\s+)?(?:надо|нужно)\s+(?:сделать|успеть)"
                          # экзамен 14.10: «что у меня в среду?» — день недели (и память «встреча в среду» тоже)
                          r"|(?:что|какие\s+планы|как\w*\s+дела)\s+(?:у\s+(?:нас|меня)\s+)?(?:на\s+|в\s+|во\s+)"
                          r"(?:понедельник|вторник|сред\w|четверг|пятниц\w|суббот\w|воскресень\w)", re.I)
    WEEKDAY_Q = (("понедельник", 0), ("вторник", 1), ("сред", 2), ("четверг", 3), ("пятниц", 4), ("суббот", 5), ("воскресен", 6))


    JOB_LATE_MAX = 2 * 3600            # с: дело по расписанию, опоздавшее больше, — пропускаем (вчерашний итог дня утром не нужен)
    JOB_TITLES = {"brief": "Утренняя сводка", "fx": "Курс валют", "evening": "Итог дня", "week": "Итоги недели",
                  "news": "Главные новости", "weather": "Погода и что надеть"}
