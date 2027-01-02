"""Движок Dewiar — ответ: ask() (быстрые пути без модели, передача специалисту), ход разговора с моделью
(_run_turn: поток событий модели → фразы → озвучка, вызовы инструментов, запасные пути при ошибках), история
и системная подсказка, «Проверить всё», отчёты разработчику, связь с фоновыми задачами (TaskManager.host).
Часть класса Engine (core/engine.py): методы смешиваются в него, self — это Engine.
Озвучка фраз — _speak_worker (engine_remote.py), инструменты — _use_tool (engine_tools.py).
Текст с «\\n\\nВложения:» — вопрос с файлами (см. _attach_files): быстрые пути его не перехватывают."""
from engine_base import *  # noqa: F401,F403 — общие импорты и помощники движка

from answer_rules import (
    ACTS_RX, APPT_RX, APPT_TIME_RX, ATT_DEFAULT_Q, ATT_PATH_RX, ATT_REF_RX, BIG_PC_RX, CORE_TOOLS, COURSE_RX,
    crash_blocks, _CRASH_RX, DATE_ASK_RX, device_os, DISK_ASK_RX, facts_shown, giveup_answer, honest_rest, IDEA_RULE, INFO_TOOLS, told,
    JOB_ASK_RX, user_words, LAW_CODE_RX, LAW_REF_RX, law_unsourced, model_label, _MONTH_NOM, _MONTH_RX, month_year_wrong,
    month_years, MORNING_RX, _no_link, _no_money, _norm_answer, _plural, POEM_READ_RX, poem_unsourced, PRIVACY_ASK_RX,
    PROFILE_COUNTERS, profile_delta, _put_context, REF_RX, RESUME_RX, SAY_AGAIN_RX, _rep_norm, repeat_head, repeat_cut, cloud_cmp_note, ack_again, REPEAT_RX, LIVE_ASK_RX, NOW_AGAIN_RX, LIVE_Q_RX, PIC_REF_RX, FILE_NAME_RX, shown_q, SONGS_ASK_RX,
    SPEED_RX, TALER_RX, TASK_ASK_RX, TASK_GIVE_RX, relay_to, team_window, think_ask, _thumb, turn_hints, VISION_HINT, hist_calls)  # noqa: F401 — прежние имена на месте
from answer_prompt import PromptMixin, prompt_parts, spec_names
from xray import current as xray_current, turned as xray_turned
import prompter
from answer_models import ModelsMixin
from answer_report import ReportMixin
from answer_direct import DirectMixin, LookMixin



# ход-итог: дело по расписанию «итог / подведи / сводка / что сделано» или такая просьба человека
HABIT_TURN_RX = re.compile(r"\[Дело по расписанию\][^«]*«[^»]*(?:итог|подвед|сводк|что сделано)|^\W*(?:[а-яё]+,\s*)?(?:итог(?:и)? (?:дня|недели)|"
                           r"подвед[её]?\w* итог|что я (?:сегодня|за день) сделал)", re.I)

# картинка приложена, и просят сделать по ней новую или поправить саму картинку (без слов «нарисуй», «картинка»): «сделай
# девушку с тёмными волосами», «поменяй фон», «убери очки», «такую же, но зимой». Не правка — текст, таблица, заметка, перевод,
# календарь, контакт по картинке (проверяющий 1.1.58: «добавь в календарь это мероприятие», «сделай текст с фото»)
IMG_EDIT_RX = re.compile(r"(?<![а-яё])(?:поменяй|замени|измени|перекрась|покрась|убери|дорисуй|нарисуй|переделай|преврати|состарь|"
                         r"омолод\w*|сделай(?=\s+(?:\w+\s+){0,2}?(?:с|со|без|в|на|из)\s)|такую\s+же|такого\s+же|такой\s+же|"
                         r"в\s+стиле(?!\s+какого|\s+чего))", re.I)
IMG_NOT_EDIT_RX = re.compile(r"текст|таблиц|заметк|список|перевод|переведи|календар|напоминани|контакт|визитк|содержани|выжимк|"
                             r"расшифр|резюме|вывод|отч[её]т|бюджет|трат|расход|чек|настройк|ошибк|опечатк|код|формул|документ", re.I)


def img_edit_ask(text):
    """Картинка + просьба переделать саму картинку -> True (к ходу — «Фото»)."""
    t = str(text or "")
    return bool(IMG_EDIT_RX.search(t)) and not IMG_NOT_EDIT_RX.search(t)



def _prog(text):
    """Сообщение программы модели (проверка, подсказка «сделай, а не обещай»): его пишет программа, не человек — имена
    действий в нём переписываются на имена крупных (_viewed). Метка снимается перед запросом."""
    return {"role": "user", "content": text, "_prog": True}


def said_before(history, text):
    """Прошлая фраза человека (не эта же) -> строка."""
    return next((str(h.get("content") or "") for h in reversed(history[-8:]) if h.get("role") == "user" and str(h.get("content") or "").strip() != str(text or "").strip()), "")


def _viewed(get, system, msgs, tools=None):
    """1.1.76, шаг 4: «модель видит те имена, что ей дали». Подсказка и проверки («запусти start_task», «вызови
    set_reminder») пишут узкие имена, а у модели крупные («Задачи», «Дела»): Gemini не может вызвать того, чего нет в
    списке. Подсказка и сообщения программы (_prog) — именами крупных (domains.as_big с крупными; узкие, что есть в
    ходе, — как есть). Слова человека, вложения, письма и содержимое файлов — как есть
    (рецензия 1.1.76: «Входящие/ocr.pdf» → «files (op ocr).pdf»). Только в разговоре: у задач свои инструменты."""
    clean = [{k: v for k, v in m.items() if k != "_prog"} if isinstance(m, dict) and "_prog" in m else m for m in msgs or []]
    import domains
    names = spec_names(tools or []) | domains.big_on(get)
    out = [dict(c, content=domains.as_big(c["content"], names)) if isinstance(m, dict) and m.get("_prog") and isinstance(c.get("content"), str)
           else c for m, c in zip(msgs or [], clean)]
    return (domains.as_big(system, names) if isinstance(system, str) else system), out


def _sev(get, p, system, msgs, **kw):
    """stream_events — с именами крупных действий в тексте программы (_viewed)."""
    system, msgs = _viewed(get, system, msgs, kw.get("tools"))
    return stream_events(p, system, msgs, **kw)


def _dom_lower(call, get):
    """Вызов модели -> что исполнить (domains.lower): крупное («Дела», «Музыка», «Почта»…) исполняет узкое со всеми его
    охранами. get — прежняя подпись (переключатель llm.big_all в коде с 1.2.8)."""
    import domains
    return domains.lower(call)


class AnswerMixin(PromptMixin, ModelsMixin, ReportMixin, DirectMixin, LookMixin):
    # ---------- ответ ----------
    CODER_RX = re.compile(r"coder|codellama|codegemma|starcoder|codestral|devstral|sqlcoder|code-?llama|wizardcoder", re.I)

    def _kids_on(self):
        """Детский режим включён (kids.py) — набор действий узкий и проверенный, крупные не ставим."""
        k = getattr(self, "kids", None)
        return bool(k is not None and k.on())

    def ask(self, text, images=None, quiet=False, via=None, raw=False, shown=None, report=None):
        """Вопрос → ответ (_ask) под «Рентгеном» (core/xray.py): путь хода, подсказка, действия, проверки — по ходу целиком.
        Вопрос, ушедший модели, рентген закрывает ход (_run_turn); быструю команду — здесь."""
        import xray
        if not str(text or "").strip() and not images:
            return self._ask(text, images, quiet, via, raw, shown, report)
        xr = xray.begin(str(text or "").strip() or "Что на этой картинке?", via=via, quiet=quiet, raw=raw,
                        typed=time.monotonic() - getattr(self, "_typed_t", 0.0) < 2)
        try:
            return self._ask(text, images, quiet, via, raw, shown, report)
        finally:
            if xr is not None and (xr.get("route") or {}).get("kind") != "model":
                xray.finish(xr)                        # быстрая команда (или ничего) — ход кончился здесь
            else:
                xray.attach(None)                      # ушло модели — дальше пишет поток хода, а этот поток свободен

    def _ask(self, text, images=None, quiet=False, via=None, raw=False, shown=None, report=None):
        """Вопрос → ответ. Сначала быстрые пути без модели (будильник, «спрячься»/«отключись», команды компьютера, сейф, умный дом, деньги,
        дела, заметки, напоминания, «замолчи», новый разговор, позвать персонажа, радио, музыка), затем, возможно,
        передача специалисту (_route) и ход разговора в потоке turn-N; прежний ход отменяется.
        images — картинки; quiet — служебный вопрос: не показываем «услышал», без быстрых путей; via — вопрос
        не голосом (Telegram/MAX, см. Turn.via); raw — без быстрых путей и передачи специалисту (дела по расписанию);
        shown — что показать вместо текста; report(ok, text) — чем кончился ход (дела по расписанию: повтор при сбое)."""
        text = text.strip()
        if images:                                     # №1514: следующая фраза о присланном фото — «по этому чеку добавь в расходы»
            self._last_pics = (images, time.monotonic())
        if not text and images:
            text = "Что на этой картинке?"
        if not text:
            return
        if via:
            quiet = False
        # №1474: вставленная переписка и мои же слова — без быстрых путей (не завести дело из текста Лиры); решает модель
        fast = not raw and not pasted_input(text, getattr(self, "history", None))
        if not raw and not fast:
            # №1579: «Нашла 6 файлов… Какой прочитать?» — человек вставил имя из моих же слов: это выбор, а не переписка
            if not quiet and not images and "\n\nВложения:" not in text and self._file_named(text) is not None and self._file_cmd(text, via):
                return
            log.info("📋 Похоже на вставленную переписку или мои слова — без быстрых путей, отвечает модель")
        if not quiet and not raw and hasattr(type(self), "first_asked"):
            type(self).first_asked(self, text)             # первый вопрос новичка — подсказки в виджете больше не нужны
        # 24.10 (владелец: «попросил обновиться — нет; „а теперь“ — она что-то не связанное»): короткое «а теперь?»,
        # «ещё раз», «проверь ещё раз» сразу после быстрой команды без модели — та же команда ещё раз
        lq = getattr(self, "_last_quick", None)
        la = getattr(self, "_last_answer", None)
        if fast and not quiet and not images and la and time.monotonic() - la[1] < 600 and SAY_AGAIN_RX.match(text) \
                and (not lq or lq[1] < la[1]):
            # «Базовый разговор» (02.12): «повтори», «что ты сказала?» после ответа модели — тот же ответ сразу, без модели
            # (после быстрой команды «повтори» — та же команда, ниже)
            log.info("🔁 «%s» — повторяю ответ", text)
            self._say_quick(la[0], text, via)
            self._last_answer = (la[0], time.monotonic())   # «повтори» ещё раз — снова то же, а не «повтори» модели
            return
        if fast and not quiet and not images and lq and time.monotonic() - lq[1] < 600 and REPEAT_RX.match(text) \
                and not __import__("conversation").is_new_conversation(lq[0]):   # «ещё раз» не стирает разговор второй раз
            log.info("🔁 «%s» — повторяю «%s»", text, lq[0])
            text = lq[0]
        elif fast and not quiet and not images and NOW_AGAIN_RX.match(text) and la and time.monotonic() - la[1] < 600:
            # стенд 17.12: «Сколько сейчас свободной памяти?» (ответила модель с действием) → «что такое оперативная память?» →
            # «А сейчас?» — модель отвечала время. Короткое «а сейчас? / а теперь? / ещё раз» — тот же вопрос о живом
            # состоянии, что задавали недавно (в нём «сейчас», «свободно», «осталось»…): спрашиваем его заново
            # Лира сама спросила («когда напомнить?») — «сейчас» это ответ, а не повтор
            last_a = next((str(m.get("content") or "") for m in reversed(self.history or []) if m.get("role") == "assistant"), "")
            # ревью 1.1.98: только вопрос (не «я сейчас на работе») и только из двух последних реплик человека, за 10 минут
            live = None if last_a.rstrip().endswith("?") else next((m["content"] for m in [x for x in (self.history or [])
                         if x.get("role") == "user" and isinstance(x.get("content"), str)][-2:][::-1]
                         if not REPEAT_RX.match(m["content"]) and LIVE_Q_RX.search(m["content"]) and LIVE_ASK_RX.search(m["content"])), None)
            if live:
                log.info("🔁 «%s» — заново спрашиваю «%s»", text, live[:80])
                text = live
        if fast and not quiet and not images and "\n\nВложения:" not in text:    # «Мои слова» (№1217, core/mywords.py)
            import mywords
            mw = self.s.get("my_words") or []
            tw, fw = mywords.teach(text), mywords.forget(text)
            if tw:
                self.s.update({"my_words": mywords.add(mw, *tw)})
                self._say_quick(f"Запомнила: «{tw[0]}» — это «{tw[1]}». Скажете — сразу сделаю. Передумаете — «забудь «{tw[0]}»».", text, via)
                return
            if fw and any(w.get("say") == fw for w in mw):
                self.s.update({"my_words": [w for w in mw if w.get("say") != fw]})
                self._say_quick(f"Забыла «{fw}» — теперь как обычно.", text, via)
                return
            do = mywords.apply(text, mw)
            if do:
                log.info("🗝 «%s» — мои слова: «%s»", text, do)
                text = do
        if fast and not quiet and not images and self.alarm and not via and self._alarm_voice(text):
            return
        # Детский режим (kids.py): время и «спать» — до всего; вопрос — в отчёт родителю; вне правил — ещё и сигнал.
        # K — режим включён: опасные быстрые пути (компьютер, сейф, деньги, платежи, дом, звонки, YouTube, выход,
        # обновление, передача другому персонажу) не работают — отвечает модель по детским правилам.
        kids = getattr(self, "kids", None)
        K = bool(kids and kids.on() and not raw and not quiet)
        if K:
            ok_k, why_k = kids.allowed_now()
            if not ok_k:
                self._say_quick(why_k, text, via)
                return
            if kids.touch(text.split("\n\nВложения:")[0]):
                self._kids_alert(text)
            self.emit("kids", **self.kids_public(light=True))   # виджет: сколько минут осталось
        sen = getattr(self, "senior", None)              # «Для старших» (senior.py): говорила сегодня; мошенники — сразу «стоп»
        if sen is not None and not K and not raw and not quiet and sen.on():
            body_s = text.split("\n\nВложения:")[0]
            sen.touch()
            if not images and sen.scam(body_s):
                self._senior_scam(body_s, text, via)
                return
        if fast and not quiet and not images and "\n\nВложения:" not in text and self._bug_cmd(text, via):
            return                                       # «сообщи об ошибке: …» — жалоба разработчику (core/health.py)
        if fast and not quiet and not images and not K and getattr(self, "course", None) is not None:
            try:                                         # курс «Неделя с Лирой»: сказали фразу урока — шаг засчитан. №1188 (30.11):
                self.course.heard(text)                  # до быстрых путей — «Давай поиграем» открывала игры (_window_cmd),
            except Exception:  # noqa: BLE001           # и возвращалась раньше, шаг урока так и не засчитывался
                log.debug("курс", exc_info=True)
        if fast and not quiet and not via and not images and not K and prompter.asked(text):
            self.emit("prompter", kind="open")             # суфлёр — окно ui/prompter.html (core/prompter.py)
            self._say_quick("Открываю суфлёр. На встрече я молчу и подсказываю на экране.", text)
            return
        if fast and not quiet and not via and not images and not K and self._rest_voice(text):
            return                                       # «Лира, отдохни час» — не слушает и не говорит (engine_rest.py, №540)
        if fast and not quiet and not via and not images and getattr(self, "resting", lambda: False)():
            self.rest_end("вопрос")                      # написали сами во время отдыха — вернулась
        if fast and not quiet and not via and not images and self._game_voice(text):
            return                                       # «Морской бой» открыт: «бэ пять» — ход в игре (engine_commands)
        if fast and not quiet and not via and not images and not K and self._window_cmd(text):
            return
        if fast and not quiet and not images and not K and getattr(self, "course", None) is not None:
            if not via and COURSE_RX.match(text.lower().strip(" .!?")) and self._course_say(text):
                return
        if fast and not quiet and not via and not images and not K and self._pc_cmd(text):
            return
        if fast and not quiet and not images and not K and self._speed_cmd(text, via):
            return
        if fast and not quiet and not images and not K and self._first_word_cmd(text, via):
            return                                       # №1282: «не начинай разговор первой» — настройка, а не обещание модели
        if fast and not quiet and not images and not K and self._disk_cmd(text, via):
            return
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._vault_cmd(text, via):
            return
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._home_cmd(text, via):
            return
        if fast and not quiet and not images and "\n\nВложения:" not in text and self._weather_cmd(text, via):
            return                                       # «какая погода?» — настоящие числа сразу (weatherq.py, №373)
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._route_cmd(text, via):
            return                                       # «как пройти от … до …» — карта и ссылка сразу (route.py, №1621)
        if fast and not quiet and not images and not K and MORNING_RX.match(text) and hasattr(self, "_job_prompt"):
            log.info("🌅 «%s» — утренняя сводка по данным «Утра»", text)
            self.ask(self._job_prompt({"brief": True}), via=via, raw=True, shown=text)
            return
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._pay_voice(text, via):
            return                                       # «оплатил газ 47,84, показания 28135», «что не оплачено?» — «Платежи»
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._rem_reply_cmd(text, via):
            return                                       # «второе», «на пятницу», «да» — ответ на «Какое перенести?»; «верни» после переноса
        lp = getattr(self, "_last_pics", None)
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and lp and time.monotonic() - lp[1] < 1200 \
                and (self._receipt_answer(text, via) or (__import__("money").receipt_past(text, time.monotonic() - lp[1], self._default_currency())
                                                          and self._receipt_cmd(text, lp[0], via))):
            return                                       # №1514: «да» на «Записать в расходы?», «по этому чеку добавь в расходы»
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._money_cmd(text, via):
            return
        if fast and not quiet and images and not K and self._receipt_cmd(text, images, via):
            return                                       # фото чека + «запиши в расходы» — чек читает программа (1.1.65)
        if fast and not quiet and images and not K and self._receipt_offer(text, images, via):
            return                                       # №1514: просто фото — не чек ли? чек — «Записать в расходы?»
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._job_cmd(text, via):
            return
        if fast and not quiet and not images and "\n\nВложения:" not in text:
            from quickmath import parse as parse_math      # «сколько будет 17% от 2350» — точно и сразу (tools.calc_eval)
            qm = parse_math(text)
            if qm:
                self._say_quick(qm["say"], text, via, note=qm.get("how"))
                return
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._draft_cmd(text, via):
            return                                       # «запиши в книгу: …» — дословно в черновик автора
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._file_cmd(text, via):
            return                                       # «открой папку Загрузки», «найди файл договор» — по настоящим папкам, без модели
        if fast and not quiet and not images and not K and self._mail_seen_cmd(text, via):
            return                                       # «отметь все письма прочитанными» — сразу, без модели
        if fast and not quiet and not images and not K and self._mail_table_cmd(text, via):
            return                                       # №541: «Excel по почте» — таблица сразу, без модели
        if fast and not quiet and not images and "\n\nВложения:" not in text:
            ma = APPT_RX.match(text.strip())
            if ma and APPT_TIME_RX.search(ma.group("rest")):
                from when import parse as parse_when
                r = parse_when("напомни " + ma.group("rest"))
                if r and r.get("text") and not r.get("repeat"):
                    r["said"] = text
                    self._set_reminder_fast(r, via)        # дело в «Делах» со временем (как «напомни …»)
                    return
        if fast and not quiet and not images and "\n\nВложения:" not in text:
            from capture import parse as parse_capture
            c = parse_capture(text)
            if c and self._capture(c, text, via):
                return
        if fast and not quiet and not images and "\n\nВложения:" not in text and self._clock_cmd(text, via):
            return                                       # «сколько времени?», «какое сегодня число?» — по часам, без модели
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._open_link_cmd(text, via):
            return                                       # «открой в браузере» сразу после ответа с одной ссылкой — её и открываем
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._youtube_cmd(text, via):
            return                                       # «включи смешное видео на YouTube» — сразу, без модели
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._people_cmd(text, via):
            return                                       # «напиши маме, что…», «позвони Людмиле по видео» — близким сразу, без модели
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._plan_cmd(text, via):
            return                                       # «запланируй на сегодня: в 13 …, в 16 …» — дела дня, без модели
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._memory_cmd(text, via):
            return                                       # «забудь, что…», «откуда ты это знаешь?» — из самой памяти, без модели
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._task_talk_cmd(text, via):
            return                                       # «как там задача?», «продолжи задачу» — из самой задачи, без модели
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._task_del_cmd(text, via):
            return                                       # «удали задачу „Исследование“» — сразу, без модели
        if fast and not quiet and not images and "\n\nВложения:" not in text and self._playing_cmd(text, via):
            return                                       # «что сейчас играет?» — по плееру, без модели
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._notes_show_cmd(text, via):
            return                                       # «что у меня в заметках?» — сколько и последние, без модели
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._note_del_cmd(text, via):
            return                                       # стенд 16.12: «удали заметку «Проверка моста»» — в корзину, без модели
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._list_del_cmd(text, via):
            return                                       # «вычеркни молоко из списка покупок» — сразу, без модели
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._list_read_cmd(text, via):
            return                                       # «что в списке покупок?» — пункты сразу, без модели
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._wx_city_cmd(text, via):
            return                                       # 15.12: «смени город для погоды» — поиск города с областью
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._no_ask_cmd(text, via):
            return                                       # №1466: «не спрашивай подтверждения» — честно, что можно без вопроса
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._task_stop_cmd(text, via):
            return                                       # №1410: «завершим» при идущей задаче — остановлена, без модели
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._rem_move_cmd(text, via):
            return                                       # «перенеси напоминание забрать ребёнка на 19:00» — без модели
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._rem_del_cmd(text, via):
            return                                       # «удали напоминание позвонить врачу» — снято, без модели
        if fast and not quiet and not images and "\n\nВложения:" not in text and not K and self._mark_cmd(text, via):
            return                                       # «я позвонил в банк», «готово, купил хлеб» — отметка, без модели
        if fast and not quiet and not images and "\n\nВложения:" not in text and self._timer_cmd(text, via):
            return                                       # «сколько осталось?», «добавь минуту», «отмени таймер»
        if fast and not quiet and not images and "\n\nВложения:" not in text and self._undo_cmd(text, via):
            return                                       # «отмени» сразу после «поставь таймер» — снят
        if fast and not quiet and not images and "\n\nВложения:" not in text and self._alarm_ask_cmd(text, via):
            return                                       # «поставь будильник» — «на какое время?» — «на 7:30»
        if fast and not quiet and not images and "\n\nВложения:" not in text and self._alarm_off_cmd(text, via):
            return                                       # «отмени будильник» — снят сразу, без модели
        if fast and not quiet and not images and "\n\nВложения:" not in text and not self.alarm and self._alarm_list_cmd(text, via):
            return                                       # «какие у меня будильники?», «покажи напоминания» — по списку
        if fast and not quiet and not images:
            from when import parse as parse_when
            r = parse_when(text)
            if r and REF_RX.match(r.get("text") or ""):
                # «напомни об этом / о ней / о последней заметке завтра в 10» (отчёт №66: вышло напоминание «Об этом»):
                # только что записанная заметка — она; иначе — модели, она видит разговор
                note = self._fresh_note()
                r = dict(r, text=note) if note else None
            if r:
                r["said"] = text
                self._set_reminder_fast(r, via)
                return
        if fast and not quiet and not via and not images and thanks_phrase(text):
            self._thanks(text)
            return
        if fast and not quiet and not via and not images and is_sleep_phrase(text):
            self.emit("heard", text=text)
            self.go_sleep(text)
            return
        if fast and not quiet and not images and "\n\nВложения:" not in text:
            from conversation import is_new_conversation
            if is_new_conversation(text):
                self.new_conversation()
                self._say_quick("Хорошо, начинаем с чистого листа.", text, via)
                return
        if fast and not quiet and not via and not images and not K and self._direct_call(text):
            return
        if fast and not quiet and not images and not K and self._direct_update(text, via):
            return
        if fast and not quiet and not images and not K and self._direct_look(text, via):
            return
        if fast and not quiet and not via and not images and self.radio.paused and RESUME_RX.match(re.sub(r"[^\w ]", "", text.lower()).strip()):
            st = self.radio.resume()
            self.emit("heard", text=text)
            self.emit("answer", text=f"Снова играет «{st['name']}».", done=True)
            self.set_state("idle")
            return
        if fast and not quiet and not via and not images and (not K or "music" in (kids.conf().get("allow") or [])) and self._music_cmd(text):
            return
        with self._turn_lock:
            self._cancel_locked()      # прежний ход — до выбора специалиста: перебитый специалист возвращает слово главному, и вопрос распределяет уже он
        handoff = None if quiet or images or raw or K else self._route(text)
        if handoff:
            prev = self.s.get("persona")
            log.info("👥 %s передаёт вопрос: %s", self.personas.get(prev)["name"], self.personas.get(handoff)["name"])
            relay_to(self.history, handoff, prev)          # специалист слышал, о чём говорили до него (24.12)
            self.switch_persona(handoff)
        # содержимое файлов — не в журнал и не в отчёт: только вопрос и имена (22.12)
        # и одной строкой: отчёт «без фраз разговора» убирает строки по значку — продолжение фразы уходило бы (1.5.0); raw — подсказка приветствия, не слова
        log.info("❓ %s", redact("(сама) " + (shown or "") if raw else text if "\n\nВложения:" not in text else text.split("\n\nВложения:")[0] + " [+ вложения: " + ", ".join(re.findall(r"^\[(?:Файл|Картинка|Скан) «([^»\n]{1,80})", text, re.M)[:10]) + "]").replace("\n", " ⏎ "))
        if not quiet and not (via or {}).get("job"):   # дело по расписанию — показываем, только когда есть что сказать
            self.emit("heard", text=shown or (("✉ " + text.split("\n\nВложения:")[0]) if via else text))
        if handoff:
            self.emit("handoff", **{"from": prev, "to": handoff, "name": self.personas.get(handoff)["name"],
                                    "role": self.personas.get(handoff).get("role", "")})
        # №1514 (17.12): фото прислали — следующая фраза о нём («по этому чеку…», «а что там внизу?») идёт модели без фото, и она
        # «не видит фото». Говорят о нём (20 мин: «чек», «этот», «фото», слова о трате) — прикладываем его снова
        if not images and not raw and lp and time.monotonic() - lp[1] < 1200 and "\n\nВложения:" not in text and (
                PIC_REF_RX.search(FILE_NAME_RX.sub(" ", text)) or __import__("money").receipt_past(text, time.monotonic() - lp[1])):   # посторонний вопрос — без фото
            images = lp[0]
            self._last_pics = (images, time.monotonic())
            log.info("📎 говорят о присланном фото — прикладываю его снова")
        # стенд 29.11 («Из отчётов», обе модели 0 из 3): «Найди курс евро» (модель) → «попробуй ещё раз» — и «Хорошо, начинаем с
        # чистого листа»: повторялась последняя БЫСТРАЯ команда (сброс разговора в начале), хотя после неё отвечала модель.
        # «Ещё раз» — про последний ход; ход модели — забываем быструю команду
        self._last_quick = None
        with self._turn_lock:
            self._cancel_locked()
            self.turn_n += 1
            turn = Turn(self.turn_n)
            turn.xr = xray_current()                  # рентген хода — и в поток turn-N
            xray_turned(turn.xr)
            turn.via = via
            # набрали текстом (виджет, «Чат» студии) — после ответа не слушаем фон: человек пишет, а голоса рядом —
            # не ему (владелец 20.11: после набранного вопроса Лира ответила на разговор в комнате)
            turn.typed = time.monotonic() - getattr(self, "_typed_t", 0.0) < 2
            self._typed_t = 0.0
            turn.via_job = bool((via or {}).get("job"))  # дело по расписанию: в окна — только итог (_run_job решает, говорить ли)
            turn.asked = text                         # о чём просили (save_note без просьбы записать — не пишем)
            rp = getattr(self, "_chat_replay", 0)      # «Ещё раз»/«Изменить» в «Чате» — повтор, а не новое «да» (_just_agreed)
            turn.replay = bool(rp and time.monotonic() - rp < 60)
            self._chat_replay = 0
            turn.report = report
            turn.back_to = prev if handoff and self.s.get("team", "back") is not False else None
            turn.persona = self.s.get("persona")      # кто отвечает; по нему _cancel_locked решает, возвращать ли слово главному
            turn.quiet = quiet                        # служебная вводная (поручение, «тебя позвали») — слова программы
            turn.shown = shown                        # как показана вводная («👋 С возвращением») — и при повторе после эха
            turn.raw = raw                            # служебное поручение (приветствие, дело по расписанию) — не вопрос человека
            # итог («Итог дня» по расписанию, «подведи итоги») — без привычек В САМИХ ДАННЫХ (владелец 17.11, в четвёртый раз:
            # «Сегодня сделано: обед с картой (отмечено)» — «Обед — не забудь взять карту» каждый будний день; просьба «не
            # называй» в поручении не помогала: календарь отдавал модели «сделано: Обед…»). Календарь и список напоминаний
            # в этот ход отдают всё, кроме привычек; назвала всё же — переделать (quality.habit_said)
            turn.no_habits = bool(HABIT_TURN_RX.search(text.split("»", 1)[0] if raw else text.split("\n\n", 1)[0]))
            # владелец 01.12, 21:01 (в который раз: «открыл вечером компьютер — опять сообщила, что завтра нужно взять карту на
            # обед»): приветствие «С возвращением» и утренняя сводка — тоже без привычек. Данные их уже фильтровали, но модель
            # узнавала привычку из «Скоро» (не фильтровалось) или из своих догадок; теперь назвала — фраза не звучит и ответ
            # переделывается, как в итоге дня (quality.habit_said) — гарантия в программе, а не просьба в поручении
            if raw and (str(shown or "").startswith("👋") or "[Утро с Лирой]" in text):
                turn.no_habits = True
            turn.habit = None
            if turn.no_habits and hasattr(self, "_habit_pred"):
                try:
                    turn.habit = self._habit_pred(weekly=bool(re.search(r"(?<![а-яё])недел", text.split("»", 1)[0], re.I)))
                except Exception:  # noqa: BLE001
                    log.debug("привычки", exc_info=True)
            turn.greet = bool(raw and str(shown or "").startswith("👋"))   # приветствие «С возвращением»: опоздало — не нужно
            self.turn = turn
        threading.Thread(target=self._run_turn, args=(turn, text, images or []), name=f"turn-{turn.n}", daemon=True).start()


    # ---------- для фоновых задач (TaskManager.host) ----------

    def _disk_cmd(self, text, via=None):
        """«Сколько места на диске?» — настоящие числа сразу, без модели. Методом-командой (а не строками в ask): так ответ
        попадает в журнал хода как сделанное дело — рентген, ворота ответа и экзамен его видят (стенд Б 26.11,
        disk_free_real_call: судья 0 из 10 — «ничего не вызвал, выдумал цифры», а цифры были настоящие)."""
        if not DISK_ASK_RX.match((text or "").strip()):
            return False
        import shutil
        try:
            du = shutil.disk_usage(str(Path.home()))
        except Exception:  # noqa: BLE001
            log.debug("диск: быстрый ответ не вышел", exc_info=True)
            return False
        free, total = du.free / 1e9, du.total / 1e9
        msg = (f"На диске свободно {free:.0f} ГБ из {total:.0f}." + (" Маловато — могу помочь найти, что занимает место."
                                                                    if free < max(10, total * 0.08) else ""))
        log.info("💽 «%s» → %s", text, msg)
        self._say_quick(msg, text, via)
        return True

    def _mail_prefetch(self, text, turn):
        """№1122 (26.11, Ollama gemma4:e2b): «Проверь почту» — «Вызываю инструмент read_emails», а в «Рентгене» «Без
        действий», и так после двух переспросов: малая модель среди 44–50 действий не вызывает нужное. Гарантия — в
        программе: просьбу проверить почту или прочитать последнее письмо программа выполняет сама до модели (read_emails,
        для последнего письма — и read_email), действие видно в ходе и «Рентгене», а модель пересказывает полученное. Почта
        не ответила — причина честно. Отправить, ответить, удалить — по-прежнему модель и только с подтверждением."""
        import mail_ask
        ask = mail_ask.parse(text) if self._mail_on() else None      # понимание — один слой (1.2.13, набор «Почта»)
        if not ask or ask["op"] not in ("list", "read"):
            return ""
        last, who, box = ask["op"] == "read", ask["who"], ask["box"]
        args = {"limit": 1 if last else ask["limit"], **({"unread_only": True} if ask["unread"] else {}),
                **({"sender": who} if who else {}), **({"box": box} if box else {})}

        def run(name, a, title):
            try:
                res = self.toolbox.run(name, a)
            except Exception as e:  # noqa: BLE001 — почта не ответила: честно
                self.emit("tool", name=name, title=title, status="error", args=a, error=str(e)[:300])
                raise
            res = str(res)
            self.emit("tool", name=name, title=title, status="done", args=a, result=res[:2000], detail="программа выполнила сама")
            turn.mail_fetched = set(getattr(turn, "mail_fetched", ()) or ()) | {name}
            return res
        try:
            try:
                got = run("read_emails", args, "Проверить почту")
            except Exception as e:  # noqa: BLE001 — «List.ru», а такого ящика нет: смотрим все
                if not (box and "нет ящика" in str(e)):
                    raise
                args.pop("box", None)
                got = run("read_emails", args, "Проверить почту")
            if last and ask["unread"] and got.startswith("Писем не нашлось"):    # «прочитай новое письмо», а новых нет — последнее
                args.pop("unread_only", None)
                got = "(непрочитанных нет — это последнее из прочитанных)\n" + run("read_emails", args, "Проверить почту")
            head = got[:got.index("[")] if last and "[" in got and not got.startswith("[") else ""
            got = got[len(head):]
            if last and got.startswith("[") and "]" in got:
                uid = got[1:got.index("]")]
                got = head + run("read_email", {"uid": uid}, "Прочитать письмо")
            else:
                got = head + got
        except Exception as e:  # noqa: BLE001
            log.info("📬 почта не ответила: %s", e)
            return (f"[Почту программа проверить не смогла: {str(e)[:300]}. Скажи это честно одной фразой: проверка не "
                    "выполнена и почему. Письма из прошлых разговоров за свежие не выдавай.]")
        log.info("📬 Почту программа проверила сама до модели (%s)", "последнее письмо" if last else "список")
        return ("[Почту только что проверила программа (" + ("read_email — последнее письмо целиком" if last else "read_emails")
                + "). Это свежие данные; отвечай только по ним, письма из прошлых разговоров не подмешивай. Вызывать почту "
                "ещё раз " + ("не нужно." if not (who and got.startswith("Писем не нашлось")) else "— только с другим именем.")
                + (f" Искала письма, где отправитель — «{who}», среди последних; не нашлось — так и скажи (знаешь из памяти имя или адрес этого человека — поищи read_emails с ним)." if who else "")
                + (" Спросили про сегодня — письма с другой датой за сегодняшние не выдавай." if ask["today"] else "") + "]\n" + got[:6000])

    def _mail_on(self):
        """Почта подключена? Не узнать (нет почты в сборке, сбой) — считаем, что да: проверка «с почтой не работаю» молчит."""
        try:
            m = getattr(self, "mail", None)
            return True if m is None else bool(m.configured())
        except Exception:  # noqa: BLE001
            return True

    def confirm(self, question, timeout=120, cancel=None, always=False, quiet=False):
        """Спросить «да/нет» вне разговора (для фоновой задачи): голосом и кнопками в виджете.
        Блокирует вызывающий поток до ответа, timeout секунд или cancel (Event задачи: «останови задачу» не ждёт
        двух минут, №54) -> True при «да», False при «нет», None — никто не ответил или задачу остановили; «always» —
        кнопка «Всегда» (always=True: «для этой задачи больше не спрашивать»).
        16.11 (Кодер: «каждую секунду просил подтверждения вслух одной и той же фразой; жмёшь — всё равно договаривает»):
        quiet — только на экране, без голоса; ответили кнопкой — недосказанный вопрос замолкает сразу."""
        for _ in range(240):                                   # один вопрос за раз: ждём до 2 мин, пока ответят на прежний
            if self.pending_confirm is None or (cancel is not None and cancel.is_set()):
                break
            time.sleep(0.5)
        if cancel is not None and cancel.is_set():
            return None
        box = {"event": threading.Event(), "answer": False, "always": False}
        self.pending_confirm = box
        self.emit("confirm", text=question, always=bool(always), always_title="Для этой задачи больше не спрашивать")
        if quiet:
            self.play_tone("wake") if hasattr(self, "play_tone") else None
        else:
            say = _spoken_question(question) + " Скажите «да» или «нет»" + (" — или «всегда», и в этой задаче больше не спрошу." if always else ".")
            try:
                self.announce(say, tag="confirm")
            except TypeError:                              # announce без пометки (облачный исполнитель, заглушки)
                self.announce(say)
        end = time.monotonic() + timeout
        while not box["event"].wait(min(0.5, max(0.0, end - time.monotonic()))):
            if time.monotonic() >= end or (cancel is not None and cancel.is_set()):
                break
        answered = box["event"].is_set()
        if self.pending_confirm is box:
            self.pending_confirm = None
        self.emit("confirm_done", ok=box["answer"])
        if answered and getattr(self, "_turn_lock", None) is not None:   # ответили кнопкой посреди вопроса — не договаривать
            with self._turn_lock:
                t = self.turn
                if t is not None and getattr(t, "tag", "") == "confirm":
                    t.cancel.set()
                    if getattr(self, "player", None):
                        self.player.stop()
        log.info("Подтверждение (задача): %s", (("всегда" if box.get("always") else "да") if box["answer"] else "нет") if answered else "без ответа")
        if not answered:
            return None
        return "always" if box["answer"] and box.get("always") and always else box["answer"]

    def ask_user(self, task, question):
        """Задача спрашивает: говорим вопрос; следующая фраза пользователя без имени в течение 2 минут — ответ
        (см. handle_text в engine_audio.py)."""
        self.task_answer_until = time.monotonic() + 120
        self.tg_task_until = time.monotonic() + 6 * 3600     # из Telegram ответить можно и позже (вопрос пришёл туда)
        self.announce(f"Вопрос по задаче «{task.title}»: {question}")

    def find_persona(self, name):
        """«Лиру», «Патрика», «эва» → id персонажа или None. Сравниваем имя, слова вызова, другие написания и id
        без последней буквы (грубо отбрасываем падежное окончание); точное совпадение важнее."""
        return self._match_persona(name, self.personas.all())

    @staticmethod
    def _match_persona(name, items):
        q = re.sub(r"[^\wё]", "", (name or "").lower().replace("ё", "е"))
        if not q:
            return None
        best = None
        for p in items:
            names = {p["name"].lower().replace("ё", "е")} | {w.lower().replace("ё", "е") for w in (p.get("wake") or [])} \
                | {w.lower() for w in (p.get("aliases") or [])} | {p["id"].lower()}
            for n in names:
                n = re.sub(r"[^\wё]", "", n)
                if not n:
                    continue
                if q == n:
                    return p["id"]
                stem = n[:-1] if len(n) > 3 else n
                if (q.startswith(stem) or n.startswith(q[:-1] if len(q) > 3 else q)
                        or (len(q) >= 3 and len(n) >= 3 and q[:-1] == n[:-1])):
                    best = best or p["id"]
        return best


    WAIT_NOTE_SEC = 20          # модель молчит дольше — в виджете строка, чего ждём и что можно сделать (№446)
    GREET_LATE_SEC = 60         # приветствие «С возвращением» без единого слова дольше — уже не к месту: молчим

    def _turn_prepare(self, turn, text, images, prof):
        """Ход разговора, шаг «подготовить запрос» (из _run_turn, чистое ядро 1.0.12): модель (облако, пробная, думать ли,
        экономный режим), действия к вопросу и их режим, системная подсказка, справка к ходу (подсказки к просьбе, память,
        знания персонажа, картинки), окно контекста. Ошибка (нет модели) — LLMError, как и раньше.
        -> (prof, msgs, specs, system, ask0, ctx, econ_main, pmsg, slim_text)."""
        try:
            if not prof and (self.account.logged_in() or self.s.get("cloud", "key")):
                try:                                   # модели нет, а вход dewiar.pro (или ключ) есть — подключаем модели Dewiar сами
                    self._cloud_use()
                    prof = self.persona_llm()
                except Exception as e:  # noqa: BLE001
                    log.info("🧠 Модели Dewiar сами не подключились: %s", e)
            if not prof:                               # 29.10 (пакет: 28% компьютеров так и не подключили мозг и молчат)
                threading.Thread(target=self.auto_join, args=("вопрос без мозга",), daemon=True).start()   # подключится — дальше полный
                prof = self._trial_llm()               # а этот ответ — сразу, пробным разговором сайта, без настройки
            if not prof:
                raise LLMError("я пока не подключён к языковой модели — откройте настройки, раздел «Мозг»"
                               + (": войдите в аккаунт dewiar.pro — модели Dewiar подключатся сами" if not self.account.logged_in() else ""))
            msgs = self._messages(text, images, prof)
            if prof.get("cloud") and prof.get("net") and not images and not self._net_closed() and self._net_rules_ok():
                prof = dict(prof, _net_turn=True)       # «Сеть Лиры»: заголовок — только к основному ходу разговора (llm._headers)
            if prof.get("cloud") and not images and not getattr(turn, "typed", False) and not getattr(turn, "raw", False) and not getattr(turn, "via", None):
                # сказано голосом (владелец 20.11, скорость голоса): облако отдаёт простой вопрос лёгкому мозгу целиком —
                # первое слово ~0,5 с вместо ~7 с у главного; сложное и поручения решает сайт (lite_simple) — как раньше
                prof = dict(prof, _voice=True)
            from llm import wants_think
            if prof.get("think") not in ("on", "off") and self.s.get("llm", "think_auto") is not False and wants_think(think_ask(text, getattr(turn, "raw", False))):
                # сложная просьба — модель думает (дольше, но стих с рифмой, а расчёт со смыслом); лимит — с запасом на размышления
                prof = dict(prof, think="on", max_tokens=max(6144, int(prof.get("max_tokens") or 0)))
                turn.think_auto = True
                log.info("🧠 Сложная просьба — модель подумает перед ответом")
            econ_main = None                            # экономный режим (economy.py): простое — дешёвой модели, основная — запасом
            try:
                import economy
                cheap = economy.model_for(prof, text, self.history, bool(images), think=prof.get("think") == "on")
            except Exception:  # noqa: BLE001
                cheap = ""
            if cheap:
                econ_main = prof
                prof = dict(prof, model=cheap)
                self.health_count("econ")
                log.info("💸 Простой вопрос — отвечает недорогая модель «%s»", cheap)
            from llm import creative_temp, prof_temp
            ask0 = text.split("\n\nВложения:")[0]
            # прошлый вопрос человека — для коротких продолжений («А сейчас?» после «сколько свободной памяти», №1445)
            self._prev_ask = next((m.get("content") or "" for m in reversed(self.history or []) if m.get("role") == "user"
                                   and isinstance(m.get("content"), str)), "")
            temp = creative_temp(ask0, prof.get("temperature"))
            if temp != prof_temp(prof):
                prof = dict(prof, temperature=temp)       # творческая просьба — смелее (отзыв 17.10 про креатив)
                log.info("🎨 Творческая просьба — температура %.2f", temp)
            # харнесс, шаг 1 (15.11): к вопросу — ядро действий и только нужные модули (Toolbox.specs(text)); прочее модель
            # попросит сама (more_tools) — вопрос легче вдвое: окно своей модели, свой ключ, очередь облака
            slim_text = ask_core(text) + "\n" + "\n".join(
                str(m.get("content") or "")[:300] for m in self.history[-4:] if m.get("role") == "user" and isinstance(m.get("content"), str))
            if turn.via and not getattr(turn, "via_job", False):      # №1593: «Пришли мне фото сюда» из Telegram — справка называла send_telegram, а самого
                turn.packs = set(getattr(turn, "packs", None) or ()) | {"telegram"}      # действия не было: группа приходила только по слову «телеграм»
            if images and img_edit_ask(ask_core(text)):
                # владелец 08.12: «Сделай девушку с тёмными волосами» и картинка — слов «нарисуй» нет, и действия «Фото» в ходе
                # не было: модель писала скрипт или создавала плагин (стенд 0–1 из 5). Картинка + «сделай / поменяй / убери…» —
                # это правка по образцу: пачка «Фото» в ход (если облако рисует — modules.ready; нет — модель о ней и не узнает)
                turn.packs = set(getattr(turn, "packs", None) or ()) | {"photo"}
                turn.img_edit = True
            # у вопроса своё правило «ответь по действию X» — группа X сразу (иначе правило не придёт: X нет в наборе)
            from answer_rules import needed_tools
            import modules as _md0_
            nt_ = needed_tools(ask_core(text))
            pk_ = {g["id"] for g in _md0_.groups() if nt_ & set(g.get("tools") or ())}
            if pk_:
                turn.packs = set(getattr(turn, "packs", None) or ()) | pk_
            att_ = self.__dict__.get("_att_read") or {}
            if "\n\nВложения:" in text or (att_ and time.time() - max(v["t"] for v in att_.values()) < 30 * 60):
                # 1.2.1, №1520: файл прислали только что — чтение файлов под рукой (лёгкий набор его не прятал бы до more_tools,
                # а модель шла в плагин файлов с другим каталогом)
                turn.packs = set(getattr(turn, "packs", None) or ()) | {"docs"}
            specs = (self.toolbox.specs(slim_text, keep=getattr(turn, "packs", None) or ()) if getattr(turn, "packs", None)
                     else self.toolbox.specs(slim_text)) if self.s.get("tools", "enabled_all") is not False else []
            if specs and getattr(turn, "via_job", False) and "[Дело по расписанию]" in text:
                from engine_music import SUMMARY_JOB_RX
                if SUMMARY_JOB_RX.search(text.split("»", 1)[0]):
                    # владелец 11.11, 21:00: «Итог дня» — «Дела: итог», «Деньги: отчёт», а потом навык «Проверка договора»
                    # (contract-check) — и ни слова итога. Итогу навыки плагинов не нужны
                    specs = [x for x in specs if x.get("name") != "use_skill"]
            if getattr(turn, "greet", False):
                # «С возвращением» — по готовым фактам, без инструментов (владелец 20.11: вечером позвала done_report — и в итог
                # попали «обед с картой», «серия» и «всего 65 дел»; поручение «без инструментов» модель не держала)
                specs = []
            turn.lean = False
            turn.t0_links = time.monotonic()               # с этого мига адреса — этого хода (link_fix)
            if specs and not getattr(turn, "via_job", False) and not getattr(turn, "raw", False) \
                    and not images:
                # «Чистый разговор» (владелец 21.11: «через Лиру — как у 4B»): просто беседа — характер, разговор и главное, без
                # правил действий и почти без самих действий; понадобилось дело — модель попросит (more_tools, core/talk_lean.py)
                import modules as _mods
                import talk_lean
                # просьба к плагину (№507: «Когда ближайшее полнолуние?» — плагин «Луна») — дело, не беседа
                if talk_lean.talk_turn(ask_core(text), self.history, _mods.wanted(ask_core(text))) and not self._plugin_hint(text):
                    # лёгкий набор мог не взять «дневник» и «виджет» — беседе они положены всегда (talk_lean.LEAN_KEEP)
                    have_ = {x.get("name") for x in specs}
                    specs = specs + [x for x in (self.toolbox.specs(None) or []) if x.get("name") in talk_lean.LEAN_KEEP and x.get("name") not in have_]
                    specs, turn.lean = talk_lean.lean_specs(specs), True
                    log.info("🍃 Просто разговор — подсказка без правил действий (%d действия)", len(specs))
            turn.expert, turn.expert_state = None, ""
            if specs and not turn.lean and not getattr(turn, "via_job", False) and not getattr(turn, "raw", False) and not images:
                # План 06.12, этап 1 (docs/CORE2.md): «куда вопрос» → эксперт: слова дали одно направление — модель видит только
                # его действия (и more_tools — выход ко всему), правила — только к ним; надёжно модель выбирает из 4–10, а не из 80
                import domains as _dom
                # разборы слоёв — без вложений («запиши чек» с PDF: эксперту денег файл не прочитать; проверяющий 1.1.78)
                ex_ = _dom.expert_of(ask_core(text), layers="\n\nВложения:" not in text)
                sub_ = _dom.narrow(specs, ex_) if ex_ else None
                if ex_ and sub_ is None and ex_ in {g["id"] for g in __import__("modules").groups()}:   # и модули (музыка, почта; ревью 1.1.99)
                    # пачка направления не попала в ход по словам («почисти Загрузки» — слов задач нет) — берём её явно
                    turn.packs = set(getattr(turn, "packs", None) or ()) | {ex_}
                    sub_ = _dom.narrow(self.toolbox.specs(slim_text, keep=turn.packs), ex_)
                if sub_ and ex_ == "reminders":
                    # CORE2, шаг 3: «Дела» одним действием с состоянием после — вместо шести узких
                    import tools as _tools
                    d_, p_ = _tools.TOOLS["dela"][:2]
                    sub_ = _dom.with_dela(sub_, {"name": "dela", "description": d_, "parameters": p_})
                if sub_ and ex_ == "notes":
                    # CORE2, шаг 5: «Заметки» одним действием — вместо трёх узких
                    import tools as _tools
                    d_, p_ = _tools.TOOLS["notes"][:2]
                    sub_ = _dom.with_notes(sub_, {"name": "notes", "description": d_, "parameters": p_})
                if sub_ and ex_ == "money":
                    # CORE2, шаг 4: «Деньги» одним действием с итогом месяца — вместо трёх узких
                    import tools as _tools
                    d_, p_ = _tools.TOOLS["money"][:2]
                    sub_ = _dom.with_money(sub_, {"name": "money", "description": d_, "parameters": p_})
                if sub_:
                    log.info("🎯 Эксперт «%s»: %d действий вместо %d", ex_, len(sub_), len(specs))
                    specs, turn.expert = sub_, ex_
                if ex_:                                    # настоящее состояние направления — к вопросу (видеть, а не догадываться);
                    turn.expert_state = _dom.state_line(self, ex_)   # и без своих действий: «почта не подключена» — это и есть ответ
            if specs and not getattr(turn, "raw", False):
                # шаг 4 плана (1.2.0; переключатель llm.big_all — в коде с 1.2.8): крупные «Дела», «Заметки», «Деньги», «Музыка» — в каждом ходе, вместо узких
                # (у эксперта первые три уже заменены — повторная замена ничего не меняет)
                import domains as _dom
                specs = _dom.big_swap(specs, self.s.get, kids=self._kids_on() or getattr(turn, "via_job", False) or getattr(turn, "raw", False))
            if specs and not turn.expert_state and not getattr(turn, "via_job", False) and not getattr(turn, "raw", False):
                # «что я умею здесь» — по настоящим настройкам (стенд 08.12: «Ты с почтой работаешь?» — «Да, с почтой работаю»
                # без подключённой почты; «прочитай мой навык» — а его нет): о почте и своих навыках — правда к вопросу. Слова —
                # строгие (проверяющий 1.1.58: «почти», «ящик», «навыки программиста» — не о том)
                import domains as _dom
                d_ = _dom.truth_topic(ask_core(text))
                if d_:
                    turn.expert_state = _dom.state_line(self, d_)
            mode = (self.s.get("llm", "tools_modes") or {}).get(self._tools_key(prof))
            if mode in ("native", "prompt"):
                prof = dict(prof, tools_mode=mode)
            elif mode is None and specs:
                self.probe_tools_bg()                  # ещё не проверяли — проверим в фоне, этот ответ — в режиме по умолчанию
            # «Голос без пауз» (04.11): подсказка — общая для всех и неизменная; личное (имя, память, душа, дела сегодня) —
            # справкой в начале разговора, подсказки к роду просьбы (стихи, советы, схема, грубость) — в справке к вопросу.
            # Иначе каждая такая добавка ломала кэш начала запроса и для всех инструментов после подсказки (tools/prefix_audit.py)
            pmsg = self._profile_in_msgs(prof)
            full_ = bool(specs) and not turn.lean       # «Чистый разговор» — подсказка как без действий, плюс короткое правило
            self._rule_names = spec_names(specs)        # Опыт 2 (llm.rules_with_tools): правила — только к действиям этого хода
            self._turn_prof = prof                       # «auto»-переключатели хода — по его мозгу (_llm_switch), а не persona_llm()
            system = self._system(full_, personal=not pmsg, talk=turn.lean)
            if turn.lean:
                import talk_lean
                system += talk_lean.LEAN_RULE
            # «Чистый разговор»: справка о человеке — как при деле (с папкой и прочим): снимок на начало разговора, а разговор
            # часто начинается с «привет» — иначе и дела потом шли бы без папки (полный прогон 22.11, prefix_cache1104)
            personal = self._personal(full_ or turn.lean).strip() if pmsg else ""
            pdelta = ""
            if personal:                               # 0.87: справка в начале разговора — снимок, изменения — к вопросу
                personal, pdelta = self._profile_snap(personal, msgs)
            notes = []                                 # подсказки к этой просьбе — в справку к вопросу
            import boundaries
            from llm import POEM_ASK, POEM_NOTE, READ_NOTE, RECO_ASK, RECO_NOTE, reading
            if reading(text.split("\n\nВложения:")[0]):
                notes.append(READ_NOTE)                 # прочитать готовое — точный текст целиком (№668)
            elif POEM_ASK.search(text.split("\n\nВложения:")[0]):
                notes.append(POEM_NOTE)                 # стихи — рифмы по ударению подбираются заранее
            elif RECO_ASK.search(text.split("\n\nВложения:")[0]):
                notes.append(RECO_NOTE)                 # советы фильмов и песен — только существующее
            if boundaries.rude(text):                  # грубят самому помощнику — спокойная граница в этом ходе, счётчик в пульс
                notes.append(boundaries.NOTE)
                self.health_count("rude")
                log.info("🛡 грубость в адрес помощника — отвечу спокойно, с границей")
            recalled = ""
            try:
                if not self._kb_persona_quiet(text):     # отзыв 19.11: у «знатока книги» заметки человека не подмешиваем
                    recalled = self.recall.context(text.split("\n\nВложения:")[0], past=self.s.get("llm", "recall_past") or "ask")
            except Exception as e:  # noqa: BLE001
                log.info("Поиск по записям: %s", e)
            ctx = [self._turn_context(text)] + ([pdelta] if pdelta else []) + [n.strip() for n in notes]   # меняющееся — в справку к вопросу, подсказка остаётся прежней
            if getattr(turn, "img_edit", False) and "photo" not in {x.get("name") for x in specs or []}:
                # «что я умею здесь» — по настоящему: рисовать сейчас нечем — так и сказать, а не писать скрипт
                ctx.append("Если просят нарисовать или изменить саму картинку: рисовать и править картинки сейчас нечем — генератор "
                           "картинок Dewiar недоступен (нужен вход в аккаунт dewiar.pro и заряд). Тогда скажи это прямо одной-двумя "
                           "фразами; не пиши скриптов и не создавай плагинов. О другом по картинке — отвечай как обычно.")
            if getattr(turn, "expert_state", ""):
                ctx.append(turn.expert_state)          # эксперт: настоящее состояние направления (domains.state_line)
            turn.read = read_mode(text, getattr(turn, "typed", False))
            if turn.read:
                ctx.append(READ_HINT)                  # длинный разбор — для чтения: подзаголовки, жирное, списки
                log.info("📖 Ответ для чтения с экрана — вслух только суть")
            mlines, mpages = self.memory_for(text.split("\n\nВложения:")[0])
            if mlines:                                 # Память 2.0: старое о человеке не теряется — приходит к вопросу
                log.info("🧠 Из памяти к вопросу: %s", ", ".join(mpages))
                ctx.append("Из памяти о пользователе (подобрано к этому вопросу из «Обо мне» — используй, если к месту, "
                           "не пересказывай всё):\n" + mlines)
            try:                                         # «Пульт Лиры» (16.11): что подняла к вопросу — светится в окне заметок
                self.emit("recall", q=shown_q(text), notes=re.findall(r"^\[([^\]]+)\]", recalled or "", re.M)[:6], memory=list(mpages or [])[:4])
            except Exception:  # noqa: BLE001
                pass
            if recalled:
                log.info("📎 Вспомнил из записей: %s", ", ".join(re.findall(r"^\[([^\]]+)\]", recalled, re.M)))
                ctx.append("Из записей пользователя в твоей папке (нашлось по словам вопроса). Если это отвечает на "
                           "вопрос — ответь по ним и коротко скажи, откуда («в заметке …»). Если не относится — не "
                           "упоминай:\n" + recalled)
            try:                                         # вопрос о ближайшем дне рождения — порядок и дни считает программа (экзамен 24.12)
                import memdates
                near_ = memdates.nearest(ask_core(text), "\n".join(x for x in (recalled, mlines, self._personal(False)) if x)) if "\n\nВложения:" not in text else ""
                if near_:
                    ctx.append(near_)
                    log.info("📅 Ближайшие даты из записей посчитала сама")
            except Exception:  # noqa: BLE001
                log.debug("ближайшие даты", exc_info=True)
            try:                                         # 1.2.1, №1520: «дочитай» — следующий кусок присланного кладёт программа
                import att_more
                more_ = att_more.next_ctx(self.__dict__.get("_att_read") or {}, ask_core(text)) if "\n\nВложения:" not in text else ""
                if more_:
                    turn.att_more = True                  # позиции сдвинутся, когда ответ дан (att_more.commit)
                    ctx.append(more_)
                    log.info("📎 Дочитываю присланное сама: %s", more_.split("\n", 1)[0][:160])
            except Exception:  # noqa: BLE001
                log.debug("дочитать вложения", exc_info=True)
            try:
                ag = self.agenda_context(text)             # «что у нас по плану» — дела и календарь сразу перед моделью
                if ag.strip():
                    ctx.append(ag.strip())
                    from ledger import DO_ASK as _DO
                    from answer_rules import own_plans_ask
                    if specs and own_plans_ask(ask_core(text)) and not images and not getattr(turn, "via_job", False) \
                            and not getattr(turn, "raw", False):
                        # стенд 18.12 (live_list_tomorrow): «А что у меня завтра?» — планы уже перед моделью, а она ещё раз
                        # вызвала set_reminder (дубль остановила программа). Вопрос о планах без просьбы сделать — ответ по
                        # данным, без действий: так ничего не тронет
                        specs, turn.lean, turn.plans_only = [], False, True
                        log.info("📅 Вопрос о планах — отвечаю по данным, без действий")
                cr = self.care_context(text, turn)         # «Заботливая память»: прошло важное — спросить, как прошло
                if cr:
                    ctx.append(cr)
                ask0, hints, hint_sys = turn_hints(text, specs)
                ctx += hints
                system += hint_sys
                turn.agenda = ag
            except Exception as e:  # noqa: BLE001
                log.info("План на день: %s", e)
            if turn.via and not turn.via_job:
                src = turn.via.get("from") or "Telegram"
                ctx.append(f"Сейчас пользователь пишет тебе из {src} (не голосом): ответ уйдёт ему сообщением. Можно "
                           "чуть подробнее и со списками; файлы из папки ассистента — инструментом send_telegram"
                           + (" (to: max)." if src == "MAX" else "."))
            if mode == "none" and specs:
                specs = []
                turn.lean = False
                system = self._system(False, personal=not pmsg) + ("\n\nЭта модель не умеет выполнять действия (музыка, скриншоты, "
                                                "программы). Если просят действие — честно скажи одной фразой, что с этой "
                                                "моделью действия недоступны, и предложи выбрать другую модель в «Мозге».")
            slow_at = (getattr(self, "_tools_slow", None) or {}).get(self._tools_key(prof))
            if specs and slow_at is not None and time.monotonic() - slow_at < 1200:
                # своя модель только что не дождалась ответа с инструментами (180 с) — 20 минут спрашиваем без них, а не
                # ждём те же 180 с на каждом вопросе и потом ещё ответ без них (№133, 20.10: 4 ядра, Ollama, «вечно в думках»)
                specs = []
                turn.lean = False                      # действий нет совсем — и переделка по проверке их не вернёт
                system = self._system(False, personal=not pmsg) + ("\n\nСейчас действия (музыка, скриншоты, программы) недоступны: модель на "
                                                "этом компьютере не успевает с ними. Если просят действие — честно скажи "
                                                "это одной фразой.")
            turn.plugin_hint = self._plugin_hint(text) if specs else ""
            turn.plugin_acts = self._plugin_acts(text) if turn.plugin_hint else ("", [])
            if turn.plugin_hint:                       # №461/463/483: просьба к плагину — сразу его навык и действия
                log.info("🧩 %s", turn.plugin_hint.split(":")[0].split(" — ")[0])
                ctx.append(turn.plugin_hint)
            kb = self._persona_knowledge(text, turn)
            if kb:
                ctx.append(kb.strip())
                turn.kb_text = kb.strip()                   # №1262: фильтр поставщика отказал — повтор без отрывков папок
            mailed = self._mail_prefetch(text, turn) if specs and not images else ""
            if mailed:
                ctx.append(mailed)
            if images:
                ctx.append(VISION_HINT)                      # фото: перевод, документ, еда (идеи пользователей 24.10)
            elif len(text) < 400:
                try:
                    import guide
                    # экзамен ПК 0.81.1 (как appGuideFor на телефоне): «как сделать, чтобы сын говорил с тобой безопасно?»,
                    # «есть видеоуроки?», «как добавить маму?» — вопрос о самом приложении: руководство прикладываем сами
                    # (как вызов app_help — и в событиях хода, и для экзамена)
                    gh = guide.attach(text.split("\n\nВложения:")[0], "pc")
                    if gh:
                        turn.guided = True
                        log.info("📖 Вопрос о приложении — руководство приложено к вопросу")
                        self.emit("tool", name="app_help", title="Руководство", status="done", args={"query": text[:200]},
                                  detail="руководство приложено к вопросу", result="руководство приложено к вопросу приложением")
                    else:
                        gh = guide.hint(text, "pc")              # «как защищены мои данные?» — раздел руководства сразу
                        if gh:                                   # экзамен 1.0.5 (help_ubuntu_cmd): ответ по руководству — и
                            turn.guided = True                   # в событиях хода так и видно (как с attach)
                            self.emit("tool", name="app_help", title="Руководство", status="done", args={"query": text[:200]},
                                      detail="раздел руководства приложен к вопросу", result="раздел руководства приложен к вопросу приложением")
                    if gh:
                        ctx.append(gh)
                except Exception:  # noqa: BLE001
                    pass
            ctx.append(self._remind_hint(text, turn, images))
            msgs = _put_context(msgs, "\n\n".join(c for c in ctx if c))
            if personal:
                from llm import put_profile
                msgs = put_profile(msgs, personal)
            system, specs, msgs = self._fit_window(prof, system, specs, msgs, keep=self._plugin_keep(text), personal=not pmsg)
            self._pparts = prompt_parts(system, specs, msgs, personal if personal else "", "\n\n".join(c for c in ctx if c))
            try:
                import xray
                from llm import context_window
                xray.prompt(system, specs, msgs, parts=self._pparts, prof=prof, ctx_window=context_window(prof, wait=False),
                            extra={"ctx": [c.split("\n", 1)[0][:120] for c in ctx if c], "lean": bool(getattr(turn, "lean", False))})
            except Exception:  # noqa: BLE001
                log.debug("рентген", exc_info=True)
        except LLMError as e:
            e.turn_prof = prof                         # сбой при подготовке — какой моделью шёл ход
            raise
        return prof, msgs, specs, system, ask0, ctx, econ_main, pmsg, slim_text

    def _remind_hint(self, text, turn, images=None):
        """«Прекрасно, заказывай. Напомни мне вечером заказать цветы у Насти.» — модель переспрашивала час или говорила «поставила» без действия (экзамен 26.12,
        live_set_after_chat, 4 из 10). Время считает программа и кладёт к вопросу; к ней ли просьба — решает модель: сама программа ставила напоминание и
        на «Напиши письмо Ивану. Напомни ему завтра в 9» (рецензия 1.2.28). -> справка или ""."""
        if images or getattr(turn, "via_job", False) or getattr(turn, "raw", False) or getattr(turn, "greet", False):
            return ""
        from when import human, reminder_in
        try:
            r_ = reminder_in(user_words(text, False).split("\n\nВложения:")[0])
        except Exception:  # noqa: BLE001
            log.debug("время напоминания из реплики", exc_info=True)
            return ""
        if not r_:
            return ""
        turn.remind_at = human(r_["at"])
        return (f"Время напоминания из реплики посчитано: {turn.remind_at} (at: {r_['at']:%Y-%m-%d %H:%M}). Просят напомнить самому человеку — ставь сразу set_reminder на это время, "
                "не переспрашивая. Это часть письма, текста или чужие слова, просьбу отменили — не ставь.")

    def _act_cue_arm(self, turn, name, sentences):
        """Первое действие, о котором есть что сказать: на ACT_CUE_S-й секунде хода проверить, не тишина ли до сих пор (act_cue.py).
        1.5.1: считаем от начала хода, а не от начала действия — модель думала 3 с, потом ещё 2,5 с тишины: «Ищу…» звучало на шестой секунде."""
        from act_cue import ACT_CUE_S, cue_text
        if getattr(turn, "_cue_armed", False) or not cue_text(name):
            return
        turn._cue_armed = True
        t = threading.Timer(max(min(0.6, ACT_CUE_S), ACT_CUE_S - (time.monotonic() - turn.t0)), self._act_cue_fire, args=(turn, name, sentences))
        t.daemon = True
        t.start()

    def _act_cue_fire(self, turn, name, sentences):
        """Действие идёт, а Лира ещё ничего не сказала: одна короткая фраза о том, что она делает. Молчим, если ход
        кончился или отменён, модель уже начала отвечать, вопрос не голосом (мессенджер, дело по расписанию) или
        «Отвечать текстом»."""
        from act_cue import ACT_LATE_S, cue_text
        phrase = cue_text(name)
        if (not phrase or turn.cancel.is_set() or getattr(turn, "ended", False) or self.turn is not turn
                or turn.full.strip() or turn.spoken or turn.via or getattr(turn, "via_job", False)
                or getattr(turn, "_cue_said", False) or self.s.get("tts", "text_only")):
            return
        left = ACT_LATE_S - (time.monotonic() - turn.t0)
        if not getattr(turn, "_acting", True) and left > 0:   # действие уже кончилось, модель вот-вот ответит — не задерживаем ответ своей фразой
            t = threading.Timer(left, self._act_cue_fire, args=(turn, name, sentences))
            t.daemon = True
            t.start()
            return
        turn._cue_said = True
        if getattr(self, "lat", None) is not None:
            self.lat.info("cue", 1)                         # первый звук — «Ищу…», а не ответ: в замере это видно отдельно
        phrase = self._g(phrase) if hasattr(self, "_g") else phrase      # программа по-английски — по-английски
        self.__dict__.setdefault("_cue_set", set()).add(phrase)          # синтез запомнит (engine_remote._synth_mixed)
        log.info("🗣 «%s» идёт дольше %.1f с — говорю «%s»", name, time.monotonic() - turn.t0, phrase)
        sentences.put(phrase)

    def _turn_steps(self, turn, text, images, sentences, prof, msgs, specs, system, ask0, ctx, econ_main, pmsg, slim_text):
        """Ход разговора, середина (из _run_turn, чистое ядро 1.0.13): фразы в озвучку (что придержать до проверки), до 6
        шагов «модель → действия → результаты», запасные модели, проверки «сказала, но не сделала» и итог ответа.
        -> prof (модель могла смениться: экономный режим, запасная). LLMError уходит наверх с e.turn_prof — какой моделью
        шёл ход в момент сбоя (_run_turn сообщает о сбое по ней)."""
        try:
            split, last, codef = SentenceSplitter(), 0.0, CodeFilter()
            # вслух — не больше ~900 символов (около минуты): длинный ответ дальше только на экране («Открыть целиком»);
            # сказки, истории и чтение вслух — целиком
            # №377: «хотелось бы прослушивать всё до конца» — студия → «Голос» → «Читать длинные ответы вслух целиком»
            voice_cap = 10 ** 9 if (self.s.get("tts", "read_all") or re.search(r"сказк|истори|расскаж|прочитай|прочти|читай|стих|подробно|целиком|полностью|до конца", text.lower())) else 900
            if getattr(turn, "read", False) and not self.s.get("tts", "read_all"):
                voice_cap = READ_VOICE                  # ответ для чтения — вслух только суть
            spoken = [0, False]                         # сколько символов отдано в озвучку; предел уже достигнут

            from gender import for_persona
            gnd = self.persona_gender()
            fem = lambda t: for_persona(t, gnd)        # noqa: E731 — героиня, а модель сбилась на «рад», «понял»: правим сами

            def speak(s_):
                s_ = fem(s_)
                if spoken[1]:
                    return
                if spoken[0] + len(s_) > voice_cap and spoken[0] > 0:
                    spoken[1] = True
                    if getattr(turn, "read", False):
                        sentences.put(self._g("Подробно — на экране, так удобнее читать.") if hasattr(self, "_g") else "Подробно — на экране, так удобнее читать.")
                        self.emit("read_open")             # виджет открывает «Ответ целиком»
                    else:
                        sentences.put("Дальше не читаю вслух — всё на экране." + ("" if getattr(self, "_cap_said", False) else " Читать целиком — студия, «Голос»."))
                    self._cap_said = True
                    log.info("🔇 Ответ длинный — вслух прочитано %d симв., остальное на экране", spoken[0])
                    return
                spoken[0] += len(s_)
                if getattr(self, "lat", None) is not None:
                    self.lat.mark("say")
                sentences.put(s_)
            blind_key = f"{prof.get('base_url')}|{prof.get('model')}"
            t_start = time.monotonic()
            if getattr(self, "lat", None) is not None:
                self.lat.mark("req", t_start)
            from quality import DELIVERABLE, FAKE_NUDGE, REFUSAL_NUDGE, REMIND_NOT_SET, WATCH_ASK_RX, WATCH_NUDGE, mail_claim, mail_fresh_missing, CAN_ASK_RX, found_pics_claim, fake_call, diagram_missing, reminder_missing, remind_claim, looks_like_promise, looks_like_refusal, number_mismatch, promise_nudge
            called, nudged = set(), 0                    # какие действия уже были; сколько раз просили «сделай, а не обещай»
            called_n = set()                             # они же с узкими именами крупных («Дела» add → set_reminder; шаг 4 плана)
            _ma = getattr(self, "_mem_att", None) or ()
            if _ma and time.monotonic() - _ma[0] < 120:   # 1.1.85: «запомни это» с вложением — в память уже положила программа
                called.add("remember")
                called_n.add("remember")
                self._mem_att = ()
            # 1.1.76: запуск задачи — и у крупного «Задачи» (tasks op start)
            deliver = bool(DELIVERABLE.search(text)) and "start_task" in __import__("domains").narrow_of_big(spec_names(specs or []))
            # отговорку «нет доступа к интернету» на шаге 0 (когда есть поиск) просим переделать (ниже) — значит, первую
            # фразу с отговоркой и всё после неё в озвучку не отдаём, пока шаг не кончится: иначе отказ прозвучит, а потом
            # его заменит ответ по поиску. Обычная первая фраза идёт в голос сразу — задержки для неё нет
            held, hold = [], [False]
            # Экзамен ПК 0.81.1: проверки «сказала, но не сделала» срабатывают после шага, а ответ к тому времени уже прозвучал
            # и остался в тексте («Сейчас открою. Готово, Википедия открыта…», «в Минске около +4»). Рецензия 0.82 («Голос без
            # пауз»): придерживаем не весь ответ, а только пока проверка не прошла — с фразы, на которой она сработает
            # (quality.hold_sentence: «открыла» без открытия, выдуманные градусы, дело не из планов, «записала» без money_add),
            # или весь шаг, если нужный инструмент ещё не вызывался (quality.hold_step: ссылка, «сколько написал», совет).
            # После вызова нужного инструмента фразы идут сразу; стихи и вопросы о приложении не придерживаются — проверка после.
            from quality import COUNCIL_ASK as _CA, hold_sentence as _hold_s, hold_step as _hold_step, failed_claim as _failed_c, habit_said as _habit_s
            # шаг 4: и узкие за крупными — их исполнит ход, и проверки ждут их имён
            names0 = __import__("domains").narrow_of_big({x.get("name") for x in specs or []})
            known0 = text + "\n" + "\n".join(c for c in ctx if c)
            strict, gate = [False], [True]           # gate: на последнем шаге (только слова) проверок нет — не придерживаем

            def say(s_):
                if gate[0] and not strict[0] and not turn.cancel.is_set():
                    try:
                        strict[0] = _hold_s(ask0, text, s_, called_n, names0, known0, getattr(turn, "agenda", ""), getattr(self, "_prev_ask", ""), claims=not gate_only) \
                            or bool(getattr(turn, "tools_err", None) and _failed_c(s_, turn.tools_err, getattr(turn, "tools_ok", None) or [])) \
                            or bool(getattr(turn, "no_habits", False) and _habit_s(s_, getattr(turn, "habit", None)))   # итог: привычка — не вслух
                    except Exception:  # noqa: BLE001
                        strict[0] = False
                if strict[0] or (hold[0] and (held or looks_like_refusal(s_))):
                    held.append(s_)
                    return
                hold[0] = False
                speak(s_)

            def retract(drop=False):
                """Проверка попросила переделать шаг: придержанное не звучит и уходит из текста ответа. drop — неверный шаг
                уходит из текста, даже если часть его уже прозвучала (ответ дадут заново)."""
                if (strict[0] and held) or drop:
                    held.clear()
                    if step_text and turn.full.endswith(step_text):
                        turn.full = turn.full[:-len(step_text)]
            seen_calls = {}                              # одинаковый вызов в одном ходе — не повторяем (результат уже есть)
            done_calls, checked = [], False                  # что вызвано с результатами — сверить числа ответа (number_mismatch)
            import ledger as _ledger
            # Опыт 4 (аудит Fable 25.11): при «Каркасе хода» — одни ворота по журналу вместо каскада проверок
            # «сказала сделано без действия» (*_claim) и их честных замен после хода: журнал сверяет ответ один раз, в конце
            gate_only = _ledger.on(self.s.get("llm", "ledger"), prof)
            # стенд Г 26.11 (pc_can «Что ты умеешь на компьютере?»): «Открываю сайты, ищу в интернете…» — рассказ об умениях
            # принимали за обещание и просили «сделай» — в ответ утекало «Проверка ошибочна… Инструменты не нужны». На вопрос
            # об умениях («что ты умеешь?») проверки «обещала / сказала сделано» не нужны: рассказ — не обещание. Только этот
            # вопрос: на «какая погода?» короткое «сейчас посмотрю» без дела — по-прежнему обещание
            info_q = bool(CAN_ASK_RX.search(text or ""))
            turn.done_calls = done_calls                     # и в историю — родным форматом (Опыт 1, llm.history_native)
            drew = 0                                         # просили схему, а её нет — попросили нарисовать (до двух раз за ход)
            deed_asked = False                               # «сделала» при пустом журнале (облако, ключ) — попросили сделать (раз за ход)
            saved_checked = False                            # «записала» без единого действия — попросили записать (раз за ход)
            style_saved = False                              # №651: просьба о том, как говорить, — правило записано программой (раз за ход)
            import quality as Q
            failed_checked = False                           # №573: действие с ошибкой выдано за сделанное — переспросили (раз за ход)
            time_asked = False                               # спросила час, хотя время напоминания названо — попросили поставить
            remind_asked = False                             # пообещала напомнить без set_reminder — попросили поставить (раз за ход)
            repeat_checked = False                           # ответ слово в слово как недавний — попросили ответить по существу (раз за ход)
            place_checked = False                            # №510: в запросе поиска нет места из вопроса — попросили искать заново (раз за ход)
            plug_checked = False                             # №507: ответила фактами по памяти, не вызвав подходящий плагин (раз за ход)
            deed_checked = False                             # экзамен ПК 0.81.1: «открыла» без open_url, погода без weather… (раз за ход)
            prev_said = {_norm_answer(m.get("content")) for m in self.history[-8:] if m.get("role") == "assistant" and m.get("content")}
            prev_asked = {_norm_answer(m.get("content")) for m in self.history[-9:-1] if m.get("role") == "user" and isinstance(m.get("content"), str)}
            def journal_bad():
                """Что ответ называет сделанным без основания в журнале хода (core/ledger.py). Решает модель коротким вопросом;
                тот же текст при том же журнале второй раз не спрашиваем."""
                xr_ = xray_current()
                acts_ = list((xr_ or {}).get("acts") or [])
                key_ = (turn.full.strip(), len(acts_))
                if getattr(turn, "led", None) and turn.led[0] == key_:
                    return turn.led[1]

                def _ask_(sys_, user_):
                    out_ = ""
                    for kind_, val_ in _sev(self.s.get, prof, sys_, [{"role": "user", "content": user_}], cancel=turn.cancel, tools=None):
                        if kind_ == "text":
                            out_ += val_
                    return out_
                from xray import earlier as _earlier_
                # слова человека (у дела — поручение); у сводки — с её данными: по ним модель-проверка понимает ответ
                before_ = [e for e in _earlier_() if e.get("ts") != (xr_ or {}).get("ts")]
                bad_ = _ledger.check(user_words(text), turn.full, acts_, _ask_, before_)
                # замер 26.12: «Готово, заметка сохранена», «Взялась…» при пустом журнале модель-сверка пропускала (8 из 25 провалов). Просили дело
                # прямо, изменений нет — судит и правило своей модели (ledger.unbacked_done)
                said_ = user_words(text, getattr(turn, "raw", False))
                if not bad_ and not getattr(turn, "raw", False) and _ledger.deed_asked(said_) and _ledger.program_thing(said_) and not _ledger.changed_any([a for a in acts_ if a.get("ok")]) \
                        and _ledger.unbacked_done(said_, turn.full, [a for a in acts_ if a.get("ok")], before_):
                    bad_ = [s_ for _, s_ in _ledger.claims_of(turn.full)][:2]
                turn.led = (key_, bad_)
                return turn.led[1]

            for step in range(6):                       # модель → действия → результаты → модель…
                calls, step_text = [], ""
                t_step, t_ev = time.monotonic(), None     # «⏱ модель: …» — от запроса до первого события этого шага
                if step and getattr(turn, "lean", False) and msgs and msgs[-1].get("role") == "user":
                    # «Чистый разговор», а проверка ответа попросила переделать (вызвать плагин, действие, поиск…) — переделывать
                    # уже с полной подсказкой и всеми действиями: налегке их нет (полный прогон 22.11: «полнолуние» — плагин «Луна»)
                    turn.lean = False
                    specs = __import__("domains").big_swap(self.toolbox.specs(slim_text, keep=set(getattr(turn, "packs", None) or ())),
                                                           self.s.get, kids=self._kids_on() or getattr(turn, "via_job", False) or getattr(turn, "raw", False))
                    self._rule_names = spec_names(specs)
                    system = self._system(True, personal=not pmsg)
                    log.info("🧰 Проверка просит переделать — дальше с полной подсказкой и действиями")
                if step == 5 and specs:                  # последний шаг — только слова: ответить тем, что уже узнал
                    can_task = "start_task" in __import__("domains").narrow_of_big(spec_names(specs)) and "start_task" not in called
                    specs = []
                    system += ("\n\nДействий больше не будет: прямо сейчас ответь пользователю словами по тому, что уже "
                               "узнал и сделал. Не пиши «готово» без сути.")
                    if can_task:                          # HARNESS 7: большая просьба не влезла в разговор — предложить задачу
                        system += (" Если просьба сделана не до конца — так и скажи, что успел, и предложи одной фразой "
                                   "довести её большой задачей в фоне («Сделать это задачей? Доведу до конца и сообщу»).")
                hold[0] = step == 0 and any(x.get("name") == "web_search" for x in specs or [])
                gate[0] = step < 5 and bool(specs) and not deed_checked
                strict[0] = gate[0] and _hold_step(ask0, called_n, names0)    # весь шаг — только пока нужный инструмент не вызван
                if blind_key in self._blind and _has_images(msgs):
                    msgs = _drop_images(msgs)
                if step and econ_main is not None:       # после действий продолжает основная модель
                    prof = dict(econ_main, temperature=prof.get("temperature"), think=prof.get("think")) if prof.get("temperature") is not None else econ_main
                    econ_main = None
                try:
                    # с картинкой ответ сначала собираем целиком: если модель её не примет — повторим без неё;
                    # без картинки ждём только первое событие — ошибка сервера всплывёт здесь, до первого слова
                    # Опыт 9 (llm.force_call): после просьбы «сделай, а не обещай» этот шаг — только действием (tool_choice)
                    sprof = dict(prof, _force_call=True) if getattr(turn, "force_call", False) and specs else prof
                    turn.force_call = False
                    try:
                        events = list(_sev(self.s.get, sprof, system, msgs, cancel=turn.cancel, tools=specs or None)) \
                            if _has_images(msgs) else _first_then_stream(
                                _sev(self.s.get, sprof, system, msgs, cancel=turn.cancel, tools=specs or None))
                    except LLMError as e0:
                        if econ_main is None or step or turn.full or turn.cancel.is_set():
                            raise
                        log.warning("💸 Недорогая модель «%s» не ответила (%s) — отвечает основная", prof.get("model"), e0)
                        prof = dict(econ_main, temperature=prof.get("temperature")) if prof.get("temperature") is not None else econ_main
                        econ_main = None
                        events = _first_then_stream(_sev(self.s.get, prof, system, msgs, cancel=turn.cancel, tools=specs or None))
                except LLMError as e:
                    # №805 (пакет 17.11): действия уже сделаны (ответ MCP-программы, поиск), а модель вернула пустоту — не
                    # «Не получилось: ответ без текста» и не молчание, а ниже, после цикла: «ответь словами по сделанному»
                    quiet = bool(step and done_calls and "без текста" in str(e) and not turn.cancel.is_set() and not turn.full.strip()
                                 and getattr(turn, "blank_nudged", False))
                    fb = self._cloud_fallback(prof, e) if step == 0 and not turn.full and not turn.cancel.is_set() else None
                    if not fb and step == 0 and not turn.full and not turn.cancel.is_set():
                        fb = self._own_fallback(prof, e)    # своя модель выключена — мозг Dewiar (если человек согласился)
                    kbt = getattr(turn, "kb_text", "")
                    if quiet:
                        log.warning("Модель замолчала после действий (%s) — попрошу ответить по сделанному", e)
                        events = iter(())
                    elif "content_filter" in str(e) and (kbt or len(last_ask(msgs)) < len(msgs)) and not getattr(turn, "cf_retry", False) \
                            and not turn.cancel.is_set():
                        # №1262 (02.12, GigaChat, «чей Крым»): в вопрос ушли отрывки из папок человека («MCU/…SVO Output.csv»),
                        # к вопросу не относящиеся, — и фильтр тем поставщика мог сработать на них. Один повтор без отрывков;
                        # отказ и тогда — честно: это фильтр поставщика на сам вопрос. №1266: и без прошлой переписки —
                        # фильтр срабатывал и на неё (тот же вопрос в новой беседе — ответ есть)
                        turn.cf_retry = True
                        log.warning("Фильтр тем поставщика отказал (%s) — повторяю без отрывков из папок и прошлой переписки", e)
                        msgs = last_ask(strip_text(msgs, kbt) if kbt else msgs)
                        try:
                            events = _first_then_stream(_sev(self.s.get, prof, system, msgs, cancel=turn.cancel, tools=specs or None))
                        except LLMError as e4:
                            raise LLMError(f"{e4} Отрывки из ваших папок и прошлую переписку я тоже убирала — фильтр срабатывает на сам вопрос.") from e4
                    elif fb:                                # облако не ответило / заряд кончился — отвечает запасной мозг
                        prof = fb
                        self._turn_prof = prof
                        events = _first_then_stream(_sev(self.s.get, prof, system, msgs, cancel=turn.cancel, tools=specs or None))
                    elif not _has_images(msgs):
                        if "без текста" in str(e) and specs and not turn.cancel.is_set() and not getattr(turn, "blank_nudged", False):
                            # пустой ответ — сбой, а не «модель не умеет действия»: ещё раз с инструментами и подсказкой
                            turn.blank_nudged = True
                            log.warning("Модель ответила пустотой (%s) — повторяю с подсказкой", e)
                            msgs = msgs + [_prog("Ответь на мой вопрос: вызови нужный инструмент или ответь словами.")]
                            try:
                                events = _first_then_stream(_sev(self.s.get, prof, system, msgs, cancel=turn.cancel, tools=specs or None))
                            except LLMError as e3:
                                if not (step and done_calls and "без текста" in str(e3)):
                                    raise
                                log.warning("Модель замолчала после действий (%s) — попрошу ответить по сделанному", e3)
                                events = iter(())
                        elif specs and step == 0 and not turn.full and not turn.cancel.is_set() and not self._cloud_said(prof, e) \
                                and "без текста" not in str(e) and not _no_money(e) and not _no_link(e):     # деньги на ключе кончились — без действий не поможет
                            # с инструментами модель не отвечает — ответим хотя бы без них
                            log.warning("Модель не справилась с инструментами (%s) — отвечаю без действий", e)
                            from health import brain_kind, why_kind
                            if why_kind(e) == "timeout" and brain_kind(prof) in ("local", "server"):
                                slow_key = self._tools_key(prof)
                                if not hasattr(self, "_tools_slow"):
                                    self._tools_slow = {}
                                self._tools_slow[slow_key] = time.monotonic()
                                self.note("Модель на этом компьютере не успевает отвечать с действиями — 20 минут отвечаю без "
                                          "них, так быстрее. Действия (музыка, программы, напоминания) — с моделью полегче "
                                          "или облаком Dewiar (студия → «Мозг»).")
                            from llm import CTX_TEXT, _ctx_cut, ctx_full
                            if ctx_full(e) or CTX_TEXT in str(e):  # окно контекста мало (LM Studio 4096): короче и без функций
                                msgs = _ctx_cut(msgs)
                                if not getattr(self, "_ctx_noted", False):
                                    self._ctx_noted = True
                                    self.note("У модели маленькое окно контекста — отвечаю без действий и почти без памяти "
                                              "разговора. В LM Studio или Ollama поставьте длину контекста 16384 или больше: "
                                              "с действиями нужно около 12–16 тыс.")
                            specs = []
                            turn.no_tools = "ctx" if (ctx_full(e) or CTX_TEXT in str(e)) else "tools"   # №944 — для честного итога
                            # №760 (15.11, своя qwen3-4b, окно мало): без действий модель называла курс евро «по памяти»
                            # и выдумывала, что взяла его с cbr.ru. Без инструментов свежих данных нет — так и сказать
                            system = self._system(False, personal=not pmsg) + ("\n\nСейчас действия (поиск в интернете, открыть "
                                                            "ссылку, музыка, программы) недоступны. Свежие данные — курсы валют, "
                                                            "цены, погоду, новости, что написано по ссылке — ты сейчас проверить "
                                                            "НЕ можешь: не называй таких цифр и не говори, что где-то их посмотрела. "
                                                            "Если просят действие или свежие данные — честно скажи одной фразой, что "
                                                            "сейчас не можешь это проверить.")
                            try:
                                events = _first_then_stream(_sev(self.s.get, prof, system, msgs, cancel=turn.cancel, tools=None))
                            except LLMError as e2:
                                if not (ctx_full(e2) or CTX_TEXT in str(e2)):
                                    raise
                                # и без действий не влезло (окно 2048–4096, а память и душа длинные) — самое короткое:
                                # кто ты и вопрос; лучше простой ответ, чем «модели не хватило окна» на каждый вопрос
                                log.warning("Окно модели мало и без действий — отвечаю с самой короткой подсказкой")
                                system, msgs = self._system_min(), drop_profile(msgs[-1:])
                                events = _first_then_stream(_sev(self.s.get, prof, system, msgs, cancel=turn.cancel, tools=None))
                        else:
                            raise
                    else:
                        log.info("Модель %s не приняла картинку (%s) — отвечаю без неё", prof.get("model"), e)
                        from health import why_kind
                        # «не видит картинок» запоминаем только по отказу самой модели (400/422 или непонятная ошибка):
                        # не дождались (№885), занято/429, нет связи, ключ, заряд, 5xx — временное, а не «слепая» на 15 минут
                        # (№1150, 28.11: после одного 429 Лира четверть часа не видела картинок)
                        if why_kind(e) in ("rejected", "other"):
                            self._blind.add(blind_key)
                        msgs = _drop_images(msgs)
                        events = _sev(self.s.get, prof, system, msgs, cancel=turn.cancel, tools=specs or None)
                # №435 (31.10, на телефоне и так же здесь): итог сказан до действия и повторён после — начало следующего
                # шага придерживаем, пока не ясно, не повтор ли это сказанного (repeat_head); повтор не говорим и не пишем
                probe, probing, muted = "", bool(step and _rep_norm(turn.full)), False
                tail, tailing = "", False                  # №1286: и после нового — целые повторы сказанного не говорим
                ack_seen = not probing
                for kind, val in events:
                    if t_ev is None:
                        t_ev = time.monotonic()
                        if getattr(self, "lat", None) is not None:
                            self.lat.mark("ev", t_ev)          # сервер ответил хоть чем-то (первый шаг хода)
                            # 21.11: где теряются секунды между «сайт: первое слово за 1,2 с» и «у людей — 5,6 с»: заголовки
                            # ответа и первая строка потока (сеть и посредники) отдельно от первого события (модель)
                            from llm_hints import wait_info
                            wi = wait_info(turn.cancel) or {}
                            for k_ in ("t_conn", "t_tls", "t_sent", "t_hdr", "t_line"):   # 1.0.70: и дорога по шагам
                                if wi.get(k_):
                                    self.lat.mark(k_[2:], wi[k_])
                            if wi.get("kb"):
                                self.lat.info("kb", wi["kb"])
                            if wi.get("pre"):                  # 1.0.94: «только новое» — use / put
                                self.lat.info("pre", wi["pre"])
                            if wi.get("php") is not None:      # 30.11: сколько сайт был внутри PHP до заголовков
                                self.lat.info("php", wi["php"])
                            for k_ in ("srd", "spr", "sup"):   # №512: чтение запроса, подготовка, модель до первого байта
                                if wi.get(k_) is not None:
                                    self.lat.info(k_, wi[k_])
                    if turn.cancel.is_set():
                        break
                    if kind == "tools":
                        calls = val
                        if calls and getattr(self, "lat", None) is not None:
                            self.lat.act()
                        continue
                    if muted:
                        step_text += val
                        continue
                    if probing:
                        probe += val
                        if not ack_seen:                # второе «Записала.» после действия — срезать, остальное сказать
                            cut = ack_again(turn.full, probe)
                            if cut is None:
                                continue
                            ack_seen = True
                            if cut:
                                log.info("🔁 Второе подтверждение после действия — не повторяю: %s", probe[:cut].strip())
                                probe = probe[cut:]
                                if not probe:
                                    continue
                        n_, rep = repeat_cut(turn.full, probe)
                        if n_:                          # целые предложения-повторы — не говорим, остальное судим дальше
                            log.info("🔁 Повтор сказанного после действия — не повторяю: %s", probe[:n_].strip()[:80])
                            step_text += probe[:n_]
                            probe = probe[n_:]
                        if rep is None:
                            continue
                        probing = False
                        if rep:
                            muted = True
                            step_text += probe
                            log.info("🔁 Повтор сказанного после действия — не повторяю")
                            continue
                        val, probe = probe, ""
                        tailing = True
                    if tailing:
                        # №1286 (03.12, «два раза утренняя сводка»): после действия модель сказала новое («По домену
                        # dvr.com: …») и следом — конец уже сказанной сводки слово в слово. Повторы ловились только в
                        # начале шага; теперь и дальше — целыми предложениями, дословно (от 20 букв)
                        tail += val
                        val = ""
                        while True:
                            m_ = re.search(r"[.!?…](?:\s|$)", tail)
                            if not m_:
                                break
                            sent_, tail = tail[:m_.end()], tail[m_.end():]
                            if len(_rep_norm(sent_)) >= 20 and _rep_norm(sent_) in _rep_norm(turn.full):
                                log.info("🔁 Повтор сказанного после действия (в конце) — не повторяю: %s", sent_.strip()[:80])
                                step_text += sent_
                            else:
                                val += sent_
                        if not val:
                            continue
                    if not turn.full:
                        turn.t_first = time.monotonic() - t_start      # «Подробности» ответа: до первого слова
                        log.info("⏱ первые слова модели через %.1f с", time.monotonic() - t_start)
                        if getattr(self, "lat", None) is not None:
                            self.lat.mark("tok")
                        self._slow_local(prof, time.monotonic() - t_start)
                        self._coder_brain(prof)
                    turn.full += val
                    step_text += val
                    if time.monotonic() - last > 0.08 and not turn.via_job:     # текст в виджет — не чаще ~12 раз в секунду
                        self.emit("answer", text=fem(turn.full), done=False, model=True)
                        last = time.monotonic()
                    for s_ in split.feed(codef.feed(val)):         # код и команды вслух не читаем
                        say(s_)
                self._usage_note(prof, (t_ev or time.monotonic()) - t_step, turn)
                from llm import last_served, served_label
                sv_ = served_label(last_served())
                if sv_ and sv_ not in turn.__dict__.setdefault("brains", []):
                    turn.brains.append(sv_)                  # кто ответил на этом шаге на самом деле (облако Dewiar)
                    log.info("🧠 Ответил %s", sv_)
                    xr_m = (xray_current() or {}).get("model")
                    if isinstance(xr_m, dict):
                        xr_m["served"] = " → ".join(turn.brains)
                        xr_m["srv"] = re.sub(r"[^a-z0-9]", "", str((last_served() or {}).get("srv") or ""))[:8]   # для замера по мозгам
                if probing and probe and not ack_seen and ack_again(turn.full, probe, fin=True):
                    probe = probe[ack_again(turn.full, probe, fin=True):]       # «Записала.» и всё — уже сказано
                if probing and probe:                   # короткий новый хвост — не терять (повторы в его начале — срезать)
                    n_, rep = repeat_cut(turn.full, probe, fin=True)
                    probe = "" if rep else probe[n_:]
                if probing and probe:
                    turn.full += probe
                    step_text += probe
                    for s_ in split.feed(codef.feed(probe)):
                        say(s_)
                if tail:                                # хвост без точки в конце — дословный повтор не говорим, новое — да
                    if len(_rep_norm(tail)) >= 20 and _rep_norm(tail) in _rep_norm(turn.full):
                        log.info("🔁 Повтор сказанного после действия (в конце) — не повторяю: %s", tail.strip()[:80])
                        step_text += tail
                    else:
                        turn.full += tail
                        step_text += tail
                        for s_ in split.feed(codef.feed(tail)):
                            say(s_)
                    tail = ""
                for s_ in split.feed(codef.flush()) + split.flush():
                    say(s_)
                if not calls and step == 0 and not turn.cancel.is_set() and any(x.get("name") == "web_search" for x in specs or []):
                    if looks_like_refusal(step_text):      # «нет доступа к интернету», а поиск есть — просим поискать (только на шаге 0)
                        watch = WATCH_ASK_RX.search(turn.asked or "") and any(x.get("name") == "schedule_job" for x in specs or [])
                        log.info("✋ Модель отказалась («нет доступа»), не попробовав %s", "дело по расписанию — прошу завести"
                                 if watch else "поиск — прошу поискать")
                        held.clear()                           # отговорка так и не прозвучала
                        self.day_miss("refusal", turn.asked or text, step_text)
                        sentences.put("Секунду — настрою." if watch else "Секунду — посмотрю в интернете.")
                        msgs = msgs + [{"role": "assistant", "content": step_text}, _prog(WATCH_NUDGE if watch else REFUSAL_NUDGE)]
                        turn.full = ""
                        self.set_state("thinking")
                        continue
                if not strict[0]:
                    for s_ in held:                           # не отказ (длинный ответ с оговоркой или вызвала инструменты) — озвучить
                        speak(s_)
                    held.clear()
                # и имя узкого, которым исполнится крупное: все проверки хода — по тому, что сделано на деле
                called |= {_dom_lower(c, self.s.get).get("name") for c in calls}   # «Музыка» stop — это media_control
                called_n |= __import__("domains").call_names(calls) | called   # «Дела»(op=add) — это и set_reminder для проверок «не вызвала»
                from llm import last_net
                if last_net():
                    turn.net = True                     # ответ этого шага дал узел «Сети Лиры» — пометка в истории
                if not calls and not turn.cancel.is_set() and specs and step < 5:
                    # «сейчас посмотрю и расскажу» — и ни одного действия; или просили презентацию, а задача не запущена
                    want_task = deliver and "start_task" not in called and not step_text.strip().endswith("?") and nudged < 2
                    # №461 (ПК 0.76): «сейчас посмотрю» — просьба — и снова «сейчас посмотрю», и ход кончился: просим дважды,
                    # второй раз жёстче и с действиями плагина; не взялась и тогда — честно говорим это (ниже, PROMISE_GIVEUP)
                    faked = "" if want_task else fake_call(step_text, names0)       # №522: «[run_command: …] Жду вывод»
                    promised = not want_task and (bool(faked) or (not info_q and looks_like_promise(step_text, text)))
                    if (faked or promised) and last_net() and not getattr(turn, "net_redo", False):
                        # рецензия 04.11, третья: ответ узла сети — не FAKE_NUDGE главному мозгу с текстом узла, а тот же
                        # вопрос главному мозгу заново, без текста узла и без заголовка сети
                        log.warning("🌐 Ответ узла Сети Лиры похож на вызов текстом или обещание — спрашиваю главный мозг заново")
                        turn.net_redo, turn.net = True, False
                        retract(drop=True)
                        prof = dict(prof, _net_turn=False)
                        self.set_state("thinking")
                        continue
                    if want_task or (nudged < 2 and promised):
                        nudged += 1
                        if nudged == 1:
                            self.day_miss("task" if want_task else "fake_call" if faked else "promise", turn.asked or text, step_text)
                        log.info("✋ Модель %s — прошу сделать, а не обещать%s", "не запустила задачу" if want_task else
                                 f"написала вызов «{faked}» текстом" if faked else "только пообещала", " (ещё раз)" if nudged > 1 else "")
                        retract(drop=bool(faked))                    # текст с выдуманным вызовом — не в ответ
                        turn.force_call = PromptMixin._llm_switch(self, "force_call", prof)
                        msgs = msgs + [{"role": "assistant", "content": step_text or "…"},
                                       _prog(FAKE_NUDGE if faked else promise_nudge(want_task, again=nudged > 1,
                                                                                 hint=getattr(turn, "plugin_hint", "")))]
                        if turn.full.strip() and not turn.full.endswith(" "):
                            turn.full += " "
                        self.set_state("thinking")
                        continue
                    fix = "" if checked else number_mismatch(step_text, done_calls)
                    if fix:                                 # «таймер на 79 минут», а поставлено 59 (экзамен 14.10)
                        checked = True
                        log.info("✋ Число в ответе не совпадает с поставленным — прошу исправить")
                        retract()
                        msgs = msgs + [{"role": "assistant", "content": step_text or "…"}, _prog(fix)]
                        if turn.full.strip() and not turn.full.endswith(" "):
                            turn.full += " "
                        self.set_state("thinking")
                        continue
                if not calls and not turn.cancel.is_set() and step < 5 and specs and not remind_asked and not getattr(turn, "greet", False):
                    fix = remind_claim(step_text, called, self._reminder_times(), done_calls)   # приветствие — не просьба: не проверяем
                    if fix:
                        fix = __import__("domains").as_big(fix, {x.get("name") for x in specs or []})
                    if fix:                                  # «напомню тебе в понедельник в 9» — а напоминания нет (19.10)
                        remind_asked = True
                        log.info("✋ Пообещала напомнить, а напоминание не поставлено — прошу поставить")
                        retract()
                        msgs = msgs + [{"role": "assistant", "content": step_text or "…"}, _prog(fix)]
                        if turn.full.strip() and not turn.full.endswith(" "):
                            turn.full += " "
                        self.set_state("thinking")
                        continue
                if not calls and not turn.cancel.is_set() and step < 5 and getattr(turn, "remind_at", "") and not time_asked and specs \
                        and not called_n & {"set_reminder", "change_reminder", "schedule_job", "cancel_reminder"}:
                    from when import asks_time
                    # время названо и посчитано, а модель спрашивает час — ставить, а не спрашивать. Молчит о нём — не трогаем: «Нужен слоган для чата.
                    # Напомни завтра в 18 про эфир» — ответ и есть слоган, а списком слов просьбу о тексте не узнать (рецензии 1.2.28 и 1.3.0, дважды).
                    # Свой флаг: хвост «не поставлено» — не отсюда
                    if asks_time(step_text):
                        time_asked = True
                        log.info("✋ Время напоминания названо, а модель переспрашивает — прошу поставить")
                        retract(drop=True)
                        msgs = msgs + [{"role": "assistant", "content": step_text or "…"}, _prog(__import__("domains").as_big(
                            f"ПРОВЕРКА: время напоминания человек назвал — {turn.remind_at}. Поставь его сейчас set_reminder и одной фразой скажи, на когда. Это не просьба "
                            "к тебе (текст письма, чужие слова) — повтори свой ответ, без вопроса о времени. Прошлый ответ человек не видел.", {x.get("name") for x in specs or []}))]
                        self.set_state("thinking")
                        continue
                if not calls and not turn.cancel.is_set() and not style_saved:
                    style_saved = True
                    import memrules
                    rule = memrules.rule_of(user_words(text, getattr(turn, "raw", False)))
                    if rule:                                 # №651, 1.1.85: «говори короче», «всегда считай в долларах» — правило
                        try:                                 # пишет программа, не модель: в «Обо мне» (видно, синхронизируется)
                            said_ = self.workspace.remember(memrules.mark(rule), who="", dates=False, mark_ok=True)   # общая «Обо мне», с меткой
                            # экзамен 23.12 (style_rule651): правило записано, а в журнале хода его не было — к «Записала» прирастало
                            # «Поправлюсь: на самом деле не сделано». Что программа сделала сама — в журнал, как любое действие
                            self.emit("tool", name="remember", title="Запомнить", status="done", args={"fact": rule}, result=said_)
                            called.add("remember")             # «записала» теперь правда: проверки «сделала без действия» молчат
                            called_n.add("remember")           # и «просили запомнить — не записала» (remember_asked) тоже
                            log.info("💬 Правило человека — записала сама: «%s»", rule[:80])
                        except Exception:  # noqa: BLE001
                            log.debug("правило человека", exc_info=True)
                if not calls and not turn.cancel.is_set() and step < 5 and specs and not saved_checked and not gate_only and not info_q:
                    # 29.11: какая именно проверка сработала — в журнал, в пульс (chk_<имя>, только числа) и в журнал промахов:
                    # «Сказала „готово“» срабатывало и на «привет, что ты умеешь?» — без имени не найти, какая врёт
                    # шаг 4: «Заметки» в ходе — проверка «сохранила без записи» тоже
                    _names = __import__("domains").narrow_of_big({x.get("name") for x in specs or []})
                    ask_said = user_words(text, getattr(turn, "raw", False))   # слова человека, а не обёртка дела (пакет 19.12)
                    # дело по расписанию — уже наступивший срок: «напомни…» в поручении не просит ставить ещё одно напоминание
                    # 1.2.27: одна проверка по журналу хода вместо девяти по словам: говорит «сделала», а ничего не изменилось (ledger.unbacked_done).
                    # Рядом — о несказанном: напоминание не поставлено, почта не открыта или не подключена, найденные картинки выданы за нарисованные
                    import ledger as _lg
                    _did = list(done_calls) + [{"name": n_} for n_ in set(called_n) | set(getattr(turn, "mail_fetched", ()) or ())]          # и то, что программа сделала сама (правило, факт)
                    _now = (xray_current() or {}).get("ts")          # сделанное в прошлых ходах: «Отлично» → «Напоминание поставила» — о них
                    _before = [e for e in __import__("xray").earlier() if e.get("ts") != _now]
                    _checks = (("reminder", lambda: "" if getattr(turn, "via_job", False) else reminder_missing(ask_said, turn.full, called_n)),
                               ("mail", lambda: mail_claim(ask_said, step_text, self._mail_on(), called_n)),
                               ("mail_fresh", lambda: mail_fresh_missing(ask_said, step_text, self._mail_on(), set(called_n) | set(getattr(turn, "mail_fetched", ()) or ()))
                                if "read_emails" in _names else ""),
                               ("pics", lambda: found_pics_claim(ask_said, step_text, called_n)),
                               ("journal", lambda: _lg.unbacked_done(ask_said, step_text, _did, _before)))
                    fix, fired = "", ""
                    for fired, fn_ in _checks:
                        fix = fn_()
                        if fix:                          # «вызови set_reminder» — «dela (op add)», если в ходе крупное
                            fix = __import__("domains").as_big(fix, _names)
                            break
                    if fix:
                        saved_checked = True
                        self.day_miss("claim_" + fired, turn.asked or text, step_text)
                        log.info("✋ Сказала «готово/записала» или не поставила просимое напоминание (%s) — прошу сделать", fired)
                        retract()
                        msgs = msgs + [{"role": "assistant", "content": step_text or "…"}, _prog(fix)]
                        if turn.full.strip() and not turn.full.endswith(" "):
                            turn.full += " "
                        self.set_state("thinking")
                        continue
                if not calls and not turn.cancel.is_set() and step < 6 and specs and not failed_checked and getattr(turn, "tools_err", None) \
                        and not gate_only:
                    from quality import failed_claim
                    fix = failed_claim(step_text, turn.tools_err, getattr(turn, "tools_ok", None) or [])
                    if fix:                                  # №573: «нет такого пути», а ответ — «открыла папку»
                        failed_checked = True
                        log.info("✋ Действие вернуло ошибку, а ответ говорит «сделано» — прошу сделать правильно или сказать честно")
                        retract(drop=True)                   # неправда в итог не идёт
                        msgs = msgs + [{"role": "assistant", "content": step_text or "…"}, _prog(fix)]
                        if turn.full.strip() and not turn.full.endswith(" "):
                            turn.full += " "
                        self.set_state("thinking")
                        continue
                if not calls and not turn.cancel.is_set() and step < 6 and specs and not plug_checked:
                    from quality import plugin_skipped
                    pn, pa = getattr(turn, "plugin_acts", None) or ("", [])
                    fix = plugin_skipped(step_text, called, pa, pn, getattr(turn, "plugin_hint", ""))
                    if fix:                                  # №507: «полнолуние 5 ноября» по памяти, а плагин «Луна» есть
                        plug_checked = True
                        log.info("✋ Ответила по памяти, не вызвав плагин «%s», — прошу вызвать", pn)
                        retract()
                        msgs = msgs + [{"role": "assistant", "content": step_text or "…"}, _prog(fix)]
                        if step_text and turn.full.endswith(step_text):     # неверный ответ по памяти в итог не идёт
                            turn.full = turn.full[:-len(step_text)]
                        if turn.full.strip() and not turn.full.endswith(" "):
                            turn.full += " "
                        self.set_state("thinking")
                        continue
                # владелец 01.12 (снимок «С возвращением»: «Привет, Миша. Скоро обед, не забудь взять карту. С возвращением, Миша.
                # Через сорок минут обед…» — дважды): приветствие с теми же фактами — то же, что час назад, и проверка «повтор
                # слово в слово» просила «ответь по существу»; второй ответ дописывался к первому, модель работала дважды.
                # Повтор ловим только на вопрос человека, а не в поручениях программы (приветствие, дела по расписанию — raw)
                if not calls and not called and not turn.cancel.is_set() and step < 6 and not repeat_checked \
                        and not getattr(turn, "raw", False) and not getattr(turn, "greet", False) \
                        and 0 < len(turn.full.strip()) and _norm_answer(turn.full) in prev_said \
                        and (len(turn.full.strip()) < 160 or _norm_answer(ask0) in prev_asked):
                    # экзамен 0.84.1: «расскажи о себе» дважды — длинный ответ слово в слово; длинный повтор ловим, когда и
                    # вопрос повторён (человек спрашивает снова — прошлый ответ его не устроил)
                    # отзыв 17.10 (съёмка): на «расскажи о себе», «подробнее», «что ты умеешь» Лира раз за разом отвечала
                    # «Я Лира.» — модель копировала свои прошлые реплики из разговора. Повтор — просим ответить по существу
                    repeat_checked = True
                    log.info("✋ Ответ слово в слово как недавний («%s») — прошу ответить по существу", turn.full.strip()[:40])
                    fix = (f"Ты слово в слово повторил(а) свой прошлый ответ «{turn.full.strip()[:80]}». Человек спрашивает снова — "
                           "значит, тот ответ его не устроил. Ответь сейчас по существу на его последний вопрос, развёрнуто и "
                           "живо, своими словами; прошлый ответ не повторяй.")
                    retract()
                    msgs = msgs + [{"role": "assistant", "content": step_text or "…"}, _prog(fix)]
                    if turn.full.strip() and not turn.full.endswith(" "):
                        turn.full += " "
                    self.set_state("thinking")
                    continue
                if not calls and "show_page" not in called and not turn.cancel.is_set():
                    from quality import page_html_in
                    doc = page_html_in(step_text)
                    if doc and len(doc) > 200:                # страницу написали в ответе — откроем её сами, вслух не читаем
                        try:
                            m_ = re.search(r"<title>(.*?)</title>|<h1[^>]*>(.*?)</h1>", doc, re.S | re.I)
                            ttl = re.sub(r"<[^>]+>", "", (m_.group(1) or m_.group(2)) if m_ else "").strip()[:60] or "Страница"
                            self.toolbox.run("show_page", {"title": ttl, "html": doc})
                            called.add("show_page")
                            log.info("🌐 HTML в ответе — сохранила страницей «%s» и открыла", ttl)
                            note = f" Страница «{ttl}» открыта в браузере."
                            turn.full += note
                        except Exception as e:  # noqa: BLE001
                            log.info("Страница из ответа не открылась: %s", e)
                if not calls and not turn.cancel.is_set() and step < 6 and drew < 2:
                    fix = diagram_missing(text, turn.full + step_text, called)
                    if fix and drew:                 # экзамен 17.10: и после просьбы — «Схема готова.»; второй раз — жёстче
                        fix = ("Схемы в ответе по-прежнему нет. Ответь сейчас ТОЛЬКО блоком ```mermaid\nflowchart LR\n…\n``` — "
                               "без слов до и после.")
                    if fix:
                        drew += 1
                        log.info("✋ Просили схему, а её нет — прошу нарисовать (mermaid)")
                        retract()
                        msgs = msgs + [{"role": "assistant", "content": step_text or "…"}, _prog(fix)]
                        if turn.full.strip() and not turn.full.endswith(" "):
                            turn.full += " "
                        self.set_state("thinking")
                        continue
                if not calls and not turn.cancel.is_set() and step < 5 and (specs or getattr(turn, "plans_only", False)) and not deed_checked:
                    from quality import agenda_invented, council_missing, feature_deny, invented_numbers, open_claim, poem_check, \
                        songs_count, money_unwritten, task_unstarted, url_unread, writing_missing, agenda_missed, weather_invented, system_invented, plugin_offer_missed, habit_said, \
                        looked_claim, LOOK_TOOLS
                    names_ = __import__("domains").narrow_of_big({x.get("name") for x in specs or []})   # и узкие за крупными
                    gs_ = not getattr(turn, "plans_only", False) \
                        and not getattr(turn, "lean", False)       # ревью 1.2.1: «Чистый разговор» — без проверок действий, как было
                    if gs_:
                        # полный прогон 1.2.0 (экзамен ПК 0.81.1): «Сколько я написал сегодня?» — лёгкий набор не взял
                        # writing_today, и проверка «число без инструмента» молчала. Проверки — по всему каталогу; нужное
                        # действие не в наборе — ниже его группа приходит вместе с переспросом
                        import tools as _tl_                  # только доступное здесь (детский режим, «ничего в интернет», возможности)
                        names_ = names_ | {n_ for n_ in _tl_.TOOLS if self.toolbox.policy(n_)[0]}
                    # №1286 (03.12, «два раза утренняя сводка»): в данных сводки — напоминание «…для домена dvr.com», и
                    # проверка «в вопросе ссылка, а страницу не прочитала» заставила переделать ответ. Служебное поручение
                    # (сводка, дело по расписанию) — ссылки ищем только в словах самого человека
                    ask_u = think_ask(ask0, True) if (getattr(turn, "raw", False) or getattr(turn, "via_job", False)) else ask0
                    fix = (open_claim(ask_u, step_text, called) if "open_url" in names_ else "") \
                        or (url_unread(ask_u, step_text, called) if "read_webpage" in names_ else "") \
                        or (invented_numbers(text, step_text, called, known=text + "\n" + "\n".join(c for c in ctx if c))
                            if names_ & {"weather", "web_search"} else "") \
                        or (writing_missing(ask0, step_text, called) if "writing_today" in names_ else "") \
                        or (system_invented(ask0, step_text, called, getattr(self, "_prev_ask", "")) if "system_status" in names_ else "") \
                        or (council_missing(ask0, step_text, called) if "council" in names_ else "") \
                        or feature_deny(ask0, step_text, called, getattr(turn, "guided", False)) \
                        or agenda_invented(step_text, getattr(turn, "agenda", "")) \
                        or agenda_missed(text, step_text, getattr(turn, "agenda", "")) \
                        or weather_invented(text, step_text, called) \
                        or poem_check(ask0, step_text) \
                        or (habit_said(step_text, getattr(turn, "habit", None)) if getattr(turn, "no_habits", False) else "") \
                        or plugin_offer_missed(getattr(turn, "plugin_hint", ""), step_text, called) \
                        or songs_count(ask0, step_text) \
                        or (task_unstarted(ask0, step_text, called_n) if ("start_task" in names_ or "more_tools" in names_) and not _ledger.changed_any(done_calls) else "") \
                        or (money_unwritten(ask0, step_text, [str((c.get("args") or {}).get("op") or "") == "add" and "money_add" or c.get("name") for c in done_calls
                                                              if not str(c.get("result") or "").startswith("Ошибка")]) if "money_add" in names_ else "") \
                        or month_year_wrong(ask0, step_text) \
                        or (poem_unsourced(ask0, step_text, called) if "web_search" in names_ else "") \
                        or (law_unsourced(ask0, step_text, called) if "web_search" in names_ else "") \
                        or (looked_claim(step_text, called, text + "\n" + "\n".join(str(h.get("content") or "")[:3000] for h in self.history[-8:]), text, said_before(self.history, text)) if names_ & LOOK_TOOLS else "")
                    if fix:                                  # «посмотри find_notes» — словами «Заметок», если в ходе крупное
                        fix = __import__("domains").as_big(fix, {x.get("name") for x in specs or []})
                    if fix and gs_:                          # действие из переспроса не в наборе — его группу в ход
                        import modules as _md_
                        have_ = __import__("domains").narrow_of_big({x.get("name") for x in specs or []})
                        need_ = {g["id"] for g in _md_.groups() for n_ in g.get("tools") or () if n_ not in have_
                                 and re.search(r"(?<![\w])" + re.escape(n_) + r"(?![\w])", fix)}
                        if need_:
                            turn.packs = set(getattr(turn, "packs", None) or ()) | need_
                            specs = __import__("domains").big_swap(self.toolbox.specs(slim_text, keep=turn.packs), self.s.get,
                                                                   kids=self._kids_on() or getattr(turn, "via_job", False) or getattr(turn, "raw", False))
                            self._rule_names = spec_names(specs)
                            turn.lean = False
                            log.info("🧰 Переспрос просит действие не из набора — добавляю группу: %s", ", ".join(sorted(need_)))
                    if fix:                                  # экзамен ПК 0.81.1: сказала, но не сделала; числа без инструмента
                        deed_checked = True
                        log.info("✋ %s — прошу переделать", fix.split(" — ")[0].split(":", 1)[-1].strip()[:90])
                        retract(drop=True)                   # ответ дадут заново — неверный в тексте не остаётся
                        # 13.11, итог недели: «Извини, я ошиблась — 17:50 … это я подтянула» — человек прошлого ответа не видел
                        fix += (" Прошлый ответ человек не видел: не извиняйся и не говори об ошибке или проверке — просто дай "
                                "верный ответ.")
                        msgs = msgs + [{"role": "assistant", "content": step_text or "…"}, _prog(fix)]
                        if turn.full.strip() and not turn.full.endswith(" "):
                            turn.full += " "
                        self.set_state("thinking")
                        continue
                if gate_only and not calls and not turn.cancel.is_set() and step < 5 and specs and not deed_asked and not info_q \
                        and not getattr(turn, "via_job", False) and not getattr(turn, "raw", False) \
                        and not _ledger.changed_any(done_calls + [a for a in (xray_current() or {}).get("acts") or [] if a.get("ok")]):   # и дела самой программы, плагина
                    # перепроверка 24.12: «Записала напоминание на вечер. Поправлюсь: я этого не сделал. Скажите ещё раз — сделаю» — а человек
                    # уже просил. Та же сверка с журналом, что и в конце хода (знает и сделанное раньше в разговоре), — здесь, пока ещё
                    # можно сделать; за ход не сделано ничего — просим сделать один раз. Не вышло — правда словами в конце, как было
                    bad_ = journal_bad()
                    if bad_ and not turn.cancel.is_set():
                        deed_asked = True                    # свой флаг: словарная замена после хода («до дела не дошло») — не для ворот по журналу
                        self.day_miss("claim_journal", turn.asked or text, step_text)
                        log.info("✋ Сказала, что сделала, а журнал хода пуст (%s) — прошу сделать", "; ".join(bad_)[:120])
                        if step_text and turn.full.endswith(step_text):   # из текста уходит только неправда; остальное человек уже слышал
                            turn.full = turn.full[:-len(step_text)] + _ledger.without_claims(step_text, bad_)
                        held[:] = [x for x in held if not _ledger.is_claim(x, bad_)]
                        for s_ in held:
                            speak(s_)
                        held.clear()
                        msgs = msgs + [{"role": "assistant", "content": step_text or "…"}, _prog(_ledger.do_it(bad_))]
                        if turn.full.strip() and not turn.full.endswith(" "):
                            turn.full += " "
                        self.set_state("thinking")
                        continue
                for s_ in held:                               # придержанное (strict) — проверки прошли: теперь вслух
                    speak(s_)
                held.clear()
                if turn.cancel.is_set() or not calls:
                    break
                results = []
                for c in calls:
                    if c.get("name") == "call_persona" and _CA.search(ask0) and any(x.get("name") == "council" for x in specs or []):
                        log.info("✋ «Собери совет» — call_persona вместо council: прошу council")
                        results.append("Не передано: это просьба собрать совет — вызови council (question — вопрос человека "
                                       "целиком), а не call_persona.")
                        continue
                    if c.get("name") == "web_search" and not place_checked:
                        from quality import search_place_fix
                        fix = search_place_fix(text.split("\n\nВложения:")[0], (c.get("args") or {}).get("query"))
                        if fix:                              # №510: спросили про Прагу — искала «Протвин гостиница»
                            place_checked = True
                            log.info("✋ В запросе поиска нет места из вопроса — прошу искать заново")
                            results.append(fix)
                            continue
                    key = json.dumps([c.get("name"), c.get("args")], ensure_ascii=False, sort_keys=True)
                    if c.get("name") == "write_diary" and seen_calls.get("write_diary"):
                        # №1184 (30.11, GigaChat-2): за один ход три записи в дневник с разными словами — одна мысль за ход
                        log.info("↺ write_diary уже был в этом ходе — вторую запись не делаю")
                        results.append("В дневник в этом ходе уже записано — одной записи за разговор достаточно. "
                                       "Больше не пиши туда, отвечай человеку.")
                        continue
                    if key in seen_calls:
                        log.info("↺ %s с теми же параметрами уже был в этом ходе — не повторяю", c.get("name"))
                        results.append("Этот вызов с теми же параметрами уже был — его результат выше. Не повторяй: "
                                       "используй его или попробуй иначе, а если сведений хватает — отвечай.")
                        continue
                    # шаг 4 плана: крупное («Музыка» op=radio, «Дела» op=add) исполняет узкое — со всеми охранами _use_tool; к итогу —
                    # состояние после (дела впереди, деньги за месяц)
                    c_run = _dom_lower(c, self.s.get)
                    if CAN_ASK_RX.search(text or "") and not re.search(r"(?i)(?<![а-яё])(?:напомни|запиши|запомни|поставь|добавь|внеси|сохрани|создай|заведи|разбуди)", text or "") \
                            and c_run.get("name") in ("set_reminder", "save_note", "remember", "money_add"):
                        results.append("Человек спросил, что ты умеешь: пример из рассказа не выполняй. Ничего не поставлено — и не говори, что поставлено.")
                        continue
                    self._act_cue_arm(turn, c_run.get("name"), sentences)
                    turn._acting = True
                    r_ = self._use_tool(turn, c_run, sentences)
                    turn._acting = False
                    r_raw = r_
                    if c_run is not c:                  # итог — с состоянием после и в словах крупного («Инструмент play_radio…» — music)
                        r_ = __import__("domains").after(c_run, r_, self.toolbox.ctx())
                        if c_run.get("name") not in __import__("domains").CONTENT_TOOLS:   # рецензия 1.1.76: файл и письмо — как есть
                            r_ = __import__("domains").as_big(r_, {x.get("name") for x in specs or []})
                    if c.get("name") == "use_skill" and __import__("skills").is_task_note(r_):   # «start_task» — словами крупного
                        r_ = __import__("domains").as_big(r_, {x.get("name") for x in specs or []} | __import__("domains").big_on(self.s.get))
                    seen_calls[key] = True
                    if c.get("name") == "write_diary":
                        seen_calls["write_diary"] = True
                    if isinstance(r_raw, str) and REFUSE_RX.match(r_raw):
                        # №1522: тот же отказ по кругу (шесть раз «записывать не нужно», между ними «делаю») — второй раз прямо,
                        # третий — это действие из хода убираем. Счёт — по узкому действию (save_note, а не крупные «Заметки»)
                        nm_ = c_run.get("name")
                        turn.refused = dict(getattr(turn, "refused", None) or {})
                        turn.refused[nm_] = turn.refused.get(nm_, 0) + 1
                        if turn.refused[nm_] >= 2:
                            r_ += (f" (Это уже {turn.refused[nm_]}-й такой отказ в этом ответе — больше не вызывай {c.get('name')}: скажи "
                                   "человеку прямо, что не сделано и почему, или спроси, что именно сделать. Не обещай «делаю».)")
                        if turn.refused[nm_] >= 3:
                            if c_run is c:
                                specs = [x for x in specs or [] if x.get("name") != nm_]
                                log.warning("✋ %s: третий отказ подряд — дальше без этого действия", nm_)
                            else:                     # крупное целиком не убираем (в нём и другие дела) — ход дальше словами
                                specs = []
                                log.warning("✋ %s (%s): третий отказ подряд — дальше без действий", nm_, c.get("name"))
                    results.append(r_)
                    from quality import links_in
                    lk_ = links_in(c_run.get("name"), r_raw)      # адреса из настоящих результатов — для «вот ссылка» без ссылки (№1621)
                    if lk_:
                        self._links = (time.monotonic(), lk_)
                    elif c_run.get("name") not in ("web_search", "read_webpage"):
                        turn.act_nolink = True                    # сделано дело, ссылка может быть под ответом или в заметке — поправки не нужно
                    done_calls.append({"name": c_run.get("name"), "args": c_run.get("args") or {}, "result": __import__("outside_guard").plain(r_raw)[:1500 if c_run.get("name") in ("run_command", "lab_run") else 300],
                                       **({"as": {"name": c.get("name"), "args": c.get("args") or {}}} if c_run is not c else {})})
                if turn.cancel.is_set():
                    break
                more = [str(g) for c, r in zip(calls, results) if c.get("name") == "more_tools" and str(r).startswith("Добавлены")
                        for g in (c.get("args") or {}).get("packs") or []]
                if "bills" in more and "money" not in more:
                    more.append("money")             # №1617: попросила «Платежи» — и «Деньги» (как tools.t_more_tools)
                # навык-сценарий в разговоре (skills.task_note: «поставь фоновую задачу») — «Задачи» в ход, если их нет
                # (ревью 1.2.8: «собери дайджест» — общий ход без start_task, указание звало действие, которого нет)
                if any(c.get("name") == "use_skill" and __import__("skills").is_task_note(r) for c, r in zip(calls, results)) \
                        and not {"start_task", "tasks"} & {x.get("name") for x in specs or []}:
                    more.append("tasks")
                if more and getattr(turn, "lean", False):   # из беседы — к делу: полная подсказка и нужные действия
                    turn.lean = False
                    turn.packs = set(getattr(turn, "packs", None) or ()) | (set(more) - {"core"})
                    specs = __import__("domains").big_swap(self.toolbox.specs(slim_text, keep=turn.packs), self.s.get, kids=self._kids_on() or getattr(turn, "via_job", False) or getattr(turn, "raw", False))
                    self._rule_names = spec_names(specs)
                    system = self._system(True, personal=not pmsg)
                    log.info("🧰 Из разговора — к делу: полная подсказка и действия (%s)", ", ".join(sorted(more)))
                elif more and getattr(turn, "expert", None):   # эксперту не хватило своих — дальше со всеми действиями хода
                    turn.expert = None
                    turn.packs = set(getattr(turn, "packs", None) or ()) | (set(more) - {"core"})
                    specs = __import__("domains").big_swap(self.toolbox.specs(slim_text, keep=turn.packs), self.s.get, kids=self._kids_on() or getattr(turn, "via_job", False) or getattr(turn, "raw", False))
                    self._rule_names = spec_names(specs)
                    system = self._system(True, personal=not pmsg)
                    log.info("🧰 Эксперту не хватило действий — дальше со всеми (%s)", ", ".join(sorted(more)))
                elif more and specs:                    # модель попросила группу действий — следующий шаг уже с ними
                    turn.packs = set(getattr(turn, "packs", None) or ()) | set(more)
                    specs = __import__("domains").big_swap(self.toolbox.specs(slim_text, keep=turn.packs), self.s.get, kids=self._kids_on() or getattr(turn, "via_job", False) or getattr(turn, "raw", False))
                    if PromptMixin._llm_switch(self, "rules_with_tools", prof):   # Опыт 2: пришла группа — с ней её правила (на месте прежних)
                        old_r = self._tool_rules()
                        self._rule_names = spec_names(specs)
                        new_r = self._tool_rules()
                        if new_r != old_r and old_r in system:
                            system = system.replace(old_r, new_r, 1)
                    log.info("🧰 Модель попросила действия: %s", ", ".join(sorted(turn.packs)))
                if any(_dom_lower(c, self.s.get).get("name") == "start_task" and not str(r).startswith(("Ошибка", "Инструмент"))
                       for c, r in zip(calls, results)):
                    specs = []                          # задача запущена — делает она; в разговоре только сказать, что взялся
                    log.info("🧵 Задача запущена — в разговоре дальше без действий")
                # 02.12 «Лира тормознутая»: простое действие сделано — итог говорит программа по его настоящему результату,
                # без второго круга модели (ответ с действием — 15,3 с против 5,6 с без него). Переключатель llm.fast_confirm
                if step == 0 and not turn.cancel.is_set() and self.s.get("llm", "fast_confirm") is not False and not getattr(turn, "raw", False):
                    fc = self._fast_confirm(ask0, [_dom_lower(c, self.s.get) for c in calls], results, step_text)
                    if fc:
                        if not turn.full.strip():
                            turn.t_first = time.monotonic() - t_start
                            if getattr(self, "lat", None) is not None:
                                self.lat.mark("tok")
                        turn.full = (turn.full.rstrip() + " " if turn.full.strip() else "") + fc
                        sentences.put(fc)
                        turn.fast_confirm = True
                        xr_fc = xray_current()
                        if xr_fc is not None:                 # рентген: итог сказала программа по журналу хода (1.1.53)
                            xr_fc["said_by"] = "program"
                        log.info("⚡ Действие сделано — итог сказала программа, без второго круга модели: %s", fc)
                        break
                msgs = msgs + tool_turn_messages(prof, step_text, calls, results)
                if turn.full.strip() and not turn.full.endswith(" "):
                    turn.full += " "
                self.set_state("thinking")
            ok_tools = set(getattr(turn, "tools_ok", None) or [])
            from quality import stalled
            stall_ = bool(done_calls and turn.full.strip() and not getattr(turn, "fast_confirm", False) and ok_tools & {"web_search", "read_webpage", "read_file", "search_documents"}
                          and "start_task" not in ok_tools and stalled(step_text or turn.full, text))
            if not turn.cancel.is_set() and (not turn.full.strip() or stall_) and done_calls and (stall_ or not ok_tools or told(ok_tools)):
                # отчёт №69: прочитала страницу трижды, поискала — и вернула пустоту («Не получилось: пустой ответ»).
                # Сведения уже есть — просим ответить по ним словами, без новых действий (один раз).
                # №524 (04.11, разобрал сам человек): справочное ВМЕСТЕ с действием (calc + world_time, web_search +
                # set_reminder) не попадало ни сюда (было: только справочные), ни в «Готово.» (только действия) — и выходило
                # «модель вернула пустой ответ». Теперь — сюда: есть что сказать по найденному и сделанному
                log.warning("Модель замолчала после поиска и чтения — прошу ответить по найденному")
                if stall_:                               # «Сейчас поищу маршрут.» — человек это уже слышал; дальше — итог
                    turn.full = turn.full.rstrip() + " "
                ask_ = [_prog("Ответь мне сейчас словами по тому, что уже нашлось и сделано выше (страницы, поиск, действия). "
                                                    "Новых действий не будет. Чего-то не хватило — так и скажи и предложи, "
                                                    "что сделать дальше (например, какие разделы сайта открыть).")]
                try:
                    for kind, val in _sev(self.s.get, prof, system, msgs + ask_, cancel=turn.cancel, tools=None):
                        if kind == "tools" or turn.cancel.is_set():
                            continue
                        turn.full += val
                        for s_ in split.feed(codef.feed(val)):
                            speak(s_)
                    for s_ in split.feed(codef.flush()) + split.flush():
                        speak(s_)
                except LLMError as e:
                    log.info("И по найденному ответа нет: %s", e)
                    if "content_filter" in str(e) and not turn.full.strip() and not turn.cancel.is_set():
                        # №1347: GigaChat нашёл новости «ИИ, СВО, оружие» и отказался их пересказывать (фильтр тем поставщика) —
                        # не «Готово.», а честно: найдено, но эта модель о таком не говорит
                        why = re.sub(r"\s*\(content_filter\)", "", str(e))
                        turn.full = f"Нашёл, но пересказать не вышло: {why}."
                        turn.full = self._g(turn.full) if hasattr(self, "_g") else turn.full
                        sentences.put(turn.full)
                if not turn.full.strip() and not turn.cancel.is_set() and ok_tools - told(ok_tools):
                    # и так ничего, но действие сделано (№524) — как у одних действий: «Готово.» / «Задача запущена…»
                    turn.full = "Задача запущена — сообщу, когда будет готово." if "start_task" in ok_tools else "Готово."
                    sentences.put(turn.full)
                if not turn.full.strip() and not turn.cancel.is_set():
                    # и так ничего — не «Не получилось: пустой ответ», а честно: что сделано и что дальше
                    seen = [c["args"].get("url") or c["args"].get("query") for c in done_calls if c["name"] in ("read_webpage", "web_search")]
                    turn.full = ("Я прочитал " + ("страницу " + str(seen[0]) if seen and str(seen[0]).startswith("http") else "найденное")
                                 + ", но ответ не сложился. Спросите точнее — например, какой раздел разобрать или что именно собрать.")
                    turn.full = self._g(turn.full) if hasattr(self, "_g") else turn.full
                    sentences.put(turn.full)
            gave_up = False
            if nudged and not called and not turn.cancel.is_set() and (looks_like_promise(step_text or turn.full, text)
                                                                       or fake_call(step_text or turn.full, names0)):
                # №463 (ПК 0.76): «Лира говорит, что сейчас всё сделает, и больше ничего не происходит. Ни статуса, ни ответа» —
                # просили сделать, а она так и не взялась: человек не должен ждать впустую — говорим прямо
                from quality import FAKE_GIVEUP, PROMISE_GIVEUP
                gave_up = True
                log.warning("✋ Модель так и не взялась за дело после просьб — говорю об этом прямо")
                faked = fake_call(step_text or turn.full, names0)
                if faked:                                # №522: выдуманный вызов («жду вывод») не показываем; честно — почему не сделано
                    turn.full = turn.full[:-len(step_text)] if step_text and turn.full.endswith(step_text) else \
                        re.sub(r"\[[^\]\n]{0,400}\]", "", turn.full)
                giveup = FAKE_GIVEUP if faked else PROMISE_GIVEUP
                turn.full = turn.full.replace(PROMISE_GIVEUP, "").strip()   # №782: модель переписала прошлый отказ из разговора
                # 08.12 (облако, картинка с вложением): «[Вызвать инструмент] use_skill {…}\n[Сейчас запущу плагин… и сделаю
                # Простите, до дела так и не дошло» — обещание и вызов текстом оставались рядом с отказом
                turn.full = giveup_answer(text, turn.full, giveup)
                sentences.put(giveup)
            # заменять ответ отказом — только если дело просили прямо: «Простите…» вместо верного ответа хуже лишнего слова (рецензия 1.2.27)
            # №1645: «пообещала» → попросили → «заменила» → попросили → снова «заменила»: вторая просьба не отменяет правды (было: and not nudged)
            if saved_checked and not called and not turn.cancel.is_set() and not gave_up \
                    and __import__("ledger").deed_asked(user_words(text, getattr(turn, "raw", False))) and __import__("ledger").unbacked_done(user_words(text, getattr(turn, "raw", False)), turn.full, []):
                # №573: «открой эту папку» — «открыла», проверка попросила сделать, а модель снова «открыла» без действия
                from quality import PROMISE_GIVEUP, self_fact
                fact = self_fact(user_words(text, getattr(turn, "raw", False)), turn.full)
                saved_fact = False
                if fact:                                 # №675/677/678: человек учил — факт в память кладёт программа
                    try:
                        said_ = self.workspace.remember(fact)
                        saved_fact = True
                        self.emit("tool", name="remember", title="Запомнить", status="done", args={"fact": fact}, result=said_)                 # и в журнал хода (23.12)
                        called.add("remember")
                        log.info("🧠 Модель «запомнила» без памяти — записала сама: «%s»", fact[:80])
                    except Exception:  # noqa: BLE001
                        log.debug("сам факт в память", exc_info=True)
                if saved_fact and not turn.full.strip():
                    note = "Записано в память: «" + (fact if len(fact) <= 160 else fact[:157] + "…") + "»."
                    turn.full = note
                    sentences.put(note)
                elif not saved_fact:
                    log.warning("✋ И после просьбы — «сделала» без единого действия — говорю правду")
                    if step_text and len(turn.full) > len(step_text) and turn.full.endswith(step_text):
                        turn.full = turn.full[:-len(step_text)]   # №651: тот же «записала» второй раз — в тексте не повторяем
                    # №782 (16.11): «Готово, навык обновлён… Простите, до дела так и не дошло» — длинное «готово» без единого
                    # действия оставалось в ответе рядом с отказом. Неправду не храним: из длинного ответа уходят фразы
                    # «сделала / вызываю / обновлён», короткий — заменяется честной фразой
                    # остались полезные сведения (≥ 60 % и 120 знаков) — с ними; почти всё было «сделала» — только честная фраза
                    turn.full = giveup_answer(text, turn.full, PROMISE_GIVEUP)
                    sentences.put(PROMISE_GIVEUP)
            if saved_checked and called and not turn.cancel.is_set():
                got_ = __import__("ledger").part_done(user_words(text, getattr(turn, "raw", False)), turn.full, done_calls,
                                                                [e for e in __import__("xray").earlier() if e.get("ts") != (xray_current() or {}).get("ts")])
                if got_:                                 # и после просьбы сделан один документ из двух — говорит программа, по журналу
                    note_ = __import__("ledger").part_note(got_)
                    log.warning("✋ Изменён один документ, а ответ говорит «в обоих» — дописываю правду")
                    turn.full = (turn.full.rstrip() + " " + note_).strip()
                    sentences.put(note_)
            if getattr(turn, "no_tools", "") and not called and not turn.cancel.is_set():
                # №944 (21.11, своя модель, окно контекста мало): действия отключены, а модель переписала из разговора
                # «Включила радио «Groove Salad»» — тишина, человек трижды просил и не понимал почему. Без действий ничего
                # не включено, не поставлено и не отправлено — так и говорим, с причиной и что сделать
                from quality import NO_TOOLS_GIVEUP, no_tools_claim
                if no_tools_claim(user_words(text, getattr(turn, "raw", False)), turn.full):
                    honest = NO_TOOLS_GIVEUP[turn.no_tools]
                    log.warning("✋ Действия недоступны, а ответ говорит «включила / поставила» — говорю правду")
                    turn.full = honest
                    sentences.put(honest)
            if failed_checked and not turn.cancel.is_set():
                from quality import failed_claim, failed_note
                if failed_claim(turn.full, getattr(turn, "tools_err", None), getattr(turn, "tools_ok", None) or []):
                    # №573: и после просьбы — «сделала», а действие с ошибкой: человек должен знать правду
                    note = failed_note(turn.tools_err, getattr(turn, "tools_ok", None) or [])
                    log.warning("Действие с ошибкой так и выдано за сделанное — говорю правду")
                    turn.full = (turn.full.rstrip() + " " + note).strip()
                    sentences.put(note)
            from quality import strip_meta
            meta_ = strip_meta(turn.full)
            if meta_ != turn.full:
                log.warning("✋ В ответ попал спор с проверкой — убираю: %s", turn.full[:160])
                turn.full = meta_
            from quality import link_fix
            lk_at, lk_ = getattr(self, "_links", None) or (0, [])
            # адреса — этого хода; прошлого (15 минут) — только если о ссылке и спросили («где ссылка?»)
            lk_ok = lk_at >= turn.t0_links or time.monotonic() - lk_at < 900 and re.search(r"ссылк|адрес", ask_core(text), re.I)
            lf_ = link_fix(turn.full, lk_ if lk_ok else ()) if not turn.cancel.is_set() and (lk_ok or not getattr(turn, "act_nolink", False)) else None
            if lf_:
                log.warning("✋ «Вот ссылка», а ссылки в ответе нет — %s", "говорю правду" if lf_[1] else "вставляю настоящую")
                turn.full = lf_[0]
                if lf_[1]:
                    sentences.put(self._g(lf_[1]))
            from quality import MEMORY_TOOLS, remember_asked
            fact_ = remember_asked(think_ask(ask0, True) if getattr(turn, "raw", False) else ask0) \
                if not called_n & MEMORY_TOOLS and not turn.cancel.is_set() and not getattr(turn, "via_job", False) else ""
            if fact_:
                # владелец 05.12: «запомни мой адрес …» — ход кончился без единой записи. Просили запомнить — кладёт программа
                try:
                    said_ = self.workspace.remember(fact_)
                    called.add("remember")
                    # в журнал хода — как действие: рентген, ворота «сказала — сделала» и экзамен видят, что записано
                    self.emit("tool", name="remember", title="Запомнить", status="done", args={"fact": fact_}, result=said_)
                    log.warning("🧠 Просили запомнить, а модель не записала — записала сама: «%s»", fact_[:80])
                    shown_ = fact_.replace("Со слов пользователя: ", "", 1).rstrip(".")
                    note_ = "Записано в память: «" + (shown_ if len(shown_) <= 160 else shown_[:157] + "…") + "»." \
                        if said_ != "Это я уже знаю." else ""
                    if note_:
                        turn.full = (turn.full.rstrip() + " " + note_).strip()
                        sentences.put(note_)
                except Exception:  # noqa: BLE001
                    log.debug("запомнить за модель", exc_info=True)
            pic_failed_ = False
            if "photo" not in called and not turn.cancel.is_set() and not getattr(turn, "via_job", False):
                pic_failed_ = self._photo_for_model(text, turn, called, sentences)
            # 1.1.65 (№1401, как на телефоне): трату не из слов человека программа не записала — «записала» заведомо неправда
            fixed_m_ = False                                  # программа уже поправила про трату — ворота хода второй раз не нужны
            # запись траты — money_add или «Деньги» (money, op add — эксперт денег, llm.money1): ревью 1.1.68
            m_add_ = [c for c in done_calls if c.get("name") == "money_add"
                      or (c.get("name") == "money" and str((c.get("args") or {}).get("op") or "") == "add")]
            m_ref_ = [c for c in m_add_ if str(c.get("result") or "").startswith("Ошибка: не записано — суммы")]
            m_ok_ = [c for c in m_add_ if str(c.get("result") or "").startswith("Записано")]
            if m_ref_ and not m_ok_ and not turn.cancel.is_set() and re.search(r"(?<![а-яё])(?:записал|внесл|добавил|занесл)", turn.full.lower()):
                fixed_m_ = True
                fix_m = self._g("Поправлюсь: трату я не записал — такой суммы вы сейчас не называли. Какую сумму и за что записать?")
                log.warning("💸 Трата не из слов человека не записана, а ответ говорит «записала» — поправляюсь")
                turn.full = (turn.full.rstrip() + " " + fix_m).strip()
                sentences.put(fix_m)
                self._money_wait = time.time()
            # стенд 10.12 (money_no_dup1401): та же трата только что записана — второй раз программа не пишет, а ответ модели
            # «Сейчас записала» — неправда о мире; правду говорит программа (время из итога действия)
            m_tw_ = [c for c in m_add_ if str(c.get("result") or "").startswith("Не записано повторно")]
            if m_tw_ and not m_ok_ and not turn.cancel.is_set() and re.search(r"(?<![а-яё])(?:записал|внесл|добавил|занесл)", turn.full.lower()) \
                    and not re.search(r"уже\s+(?:был[аи]?\s+)?(?:записан|внесен|внесён|есть)", turn.full.lower()):
                fixed_m_ = True
                hm_ = re.search(r"в (\d{1,2}:\d{2})", str(m_tw_[0].get("result") or ""))
                fix_m = self._g(f"Поправлюсь: второй раз я её не записал — эта трата уже записана в {hm_.group(1)}." if hm_ else
                                "Поправлюсь: второй раз я её не записал — эта трата уже записана.")
                log.warning("💸 Та же трата уже записана, а ответ говорит «записала» — поправляюсь")
                turn.full = (turn.full.rstrip() + " " + fix_m).strip()
                sentences.put(fix_m)
            from quality import folder_claim
            if not turn.cancel.is_set() and not called - {"more_tools", "remember"} and not (xray_current() or {}).get("acts") \
                    and not getattr(turn, "raw", False) and not getattr(turn, "via_job", False) and re.search(r"\.\w{2,5}(?!\w)", turn.full) \
                    and folder_claim(turn.full, "\n".join([text] + [str(h.get("content") or "") for h in self.history[-12:]] + [str(c_) for c_ in ctx if c_]
                                                           + [str(m_.get("content")) for m_ in msgs if m_.get("role") == "user" and "ПРОВЕРКА:" not in str(m_.get("content"))]), text, said_before(self.history, text)):
                # №1635: и после просьбы посмотреть — выдуманное содержимое папки. Ответ не стираем (ошибиться может и проверка) — добавляем правду
                log.warning("✋ Ответ называет содержимое папки, а в неё не заглядывали — говорю правду")
                fix_ = self._g("В эту папку я на самом деле не заглянула — не верьте списку. Назовите папку или файл ещё раз, например «что в папке Договоры», и я посмотрю.")
                turn.full = (turn.full.rstrip() + "\n\n" + fix_).strip()
                sentences.put(fix_)
            import ledger
            if ledger.on(self.s.get("llm", "ledger"), prof) and not turn.cancel.is_set() and turn.full.strip() and not pic_failed_ and not fixed_m_:
                # «Каркас хода» (план «Качество», шаг 3; отзыв Alex 21.11: «сказала, что сделала, а на самом деле нет»): ответ
                # сверяется с журналом хода — что программа сделала на самом деле (рентген: действия и итог); утверждает
                # сделанное без основания — правдой из журнала. Решает модель коротким вопросом, не словарь фраз (core/ledger.py)
                acts_ = list((xray_current() or {}).get("acts") or [])
                bad_ = journal_bad()
                if bad_ and not turn.cancel.is_set():
                    fix_ = self._g(ledger.honest(bad_, acts_, turn.full))
                    log.warning("✋ Ответ утверждает сделанное, которого нет в журнале хода (%s) — говорю правду", "; ".join(bad_))
                    turn.full = (turn.full.rstrip() + " " + fix_).strip()
                    sentences.put(fix_)
            from quality import remind_placed
            if remind_asked and not remind_placed(called, done_calls) and not turn.cancel.is_set() and not turn.full.rstrip().endswith("?"):
                # попросили поставить — и всё равно нет: человек должен знать, что напоминания нет (а не ждать утром)
                log.warning("Обещала напомнить, но напоминание так и не поставлено — говорю об этом прямо")
                turn.full = (turn.full.rstrip() + " " + REMIND_NOT_SET).strip()
                sentences.put(REMIND_NOT_SET)
            if not turn.cancel.is_set():
                if not turn.full.strip() and getattr(turn, "tools_ok", None) and not told(turn.tools_ok):
                    # действие сделано, а слов модель не добавила; фоновая задача только началась — не «Готово» (отзыв 13.10)
                    turn.full = "Задача запущена — сообщу, когда будет готово." if "start_task" in turn.tools_ok else "Готово."
                    sentences.put(turn.full)
                if not turn.full.strip():
                    raise LLMError("модель вернула пустой ответ")
                log.info("⏱ ответ целиком за %.1f с (%s, %d симв.)", time.monotonic() - t_start, prof.get("model") or "?",
                         len(turn.full))
                turn.gen_done = True                      # №543: ответ сложился — после ложного перебивания его договорим
                turn.model = model_label(prof)            # №515: какой моделью ответил — в историю (пометка о смене модели)
                early = self._early_done(turn)
                if early:                                 # «Готово!» сразу после start_task — поправиться вслух и в тексте
                    turn.full = turn.full.rstrip() + " " + early
                    sentences.put(early)
                gt = getattr(self, "_greet_tail", None)
                if gt and gt[0] == text.strip():          # приветствие: «Dewiar обновился до …» — слова программы, а не пересказ модели
                    self._greet_tail = None
                    turn.full = turn.full.rstrip() + " " + gt[1]
                    sentences.put(gt[1])
                    self.s.update({"ui": {"news_said": __import__("version").VERSION}})
                fake = self._fake_reminder(text, turn)
                if fake:
                    turn.full = turn.full.rstrip() + " " + fake
                    self.note(fake)
                turn.full = fem(ACTS_RX.sub("", turn.full)).strip()   # пометку «выполнено инструментами» модель могла повторить
                try:
                    import boundaries
                    if boundaries.refused(turn.full):
                        self.health_count("refused")
                except Exception:  # noqa: BLE001
                    pass
                turn.src_done = self._sources_done(turn, turn.full)
                if not turn.via_job:
                    # «Подробности» под ответом в «Чате» (0.86): модель, время до первого слова и всего, токены (если сервер сказал)
                    meta = {"model": turn.model, "first": getattr(turn, "t_first", None), "total": time.monotonic() - t_start,
                            **(getattr(turn, "tok", None) or {})}
                    if getattr(turn, "brains", None):
                        meta["brain"] = " → ".join(turn.brains)   # владелец 21.11: профиль «DWR Chat» — а ответил кто?
                    self.emit("answer", text=turn.full, done=True, model=True, sources=turn.src_done, meta=meta)
                self.health_count("turns")
                self.health_count("net_ok")
                self._contact_maybe()
                self._maybe_learn(text, prof)
        except LLMError as e:
            e.turn_prof = prof
            raise
        return prof

    def _run_turn(self, turn, text, images=()):
        """Поток turn-N под «Рентгеном»: тот же рентген, что у вопроса; кончился ход (или отменён) — рентген закрыт."""
        import xray
        xray.attach(getattr(turn, "xr", None))
        try:
            return self._run_turn_body(turn, text, images)
        finally:
            xr = getattr(turn, "xr", None)
            if xr is not None:
                if turn.cancel.is_set():
                    xr["cancelled"] = True
                xray.finish(xr)

    def _run_turn_body(self, turn, text, images=()):
        """Поток turn-N: один ход разговора. Фразы ответа идут в очередь sentences — их озвучивает отдельный поток
        (_speak_worker; для сообщений без голоса — _drain_worker), None в очереди — конец. До 6 шагов
        «модель → инструменты → результаты → модель». Запасные пути: облако не ответило — запасной мозг;
        модель не справилась с инструментами — без них; не приняла картинку — без неё (модель запоминается в _blind).
        В конце: ответ в мессенджер (turn.via["done"]), история, «продолжение разговора», возврат к главному
        персонажу после специалиста и передача слова, если её попросил инструмент. Отменённый ход в историю не идёт."""
        prof = self.persona_llm()
        nc = getattr(self, "_next_cloud", None)        # «Ответить через Dewiar» (commands_brain ask_cloud) — этот вопрос облаку
        if nc and time.monotonic() - nc["t"] < 30 and nc["text"] == text:
            self._next_cloud = None
            from cloud import PROFILE_ID
            fb = (self.s.get("llm", "profiles") or {}).get(PROFILE_ID)
            if fb:
                prof, turn.cloud_cmp = dict(fb), nc
        self._turn_text = text                       # read_webpage: длинная страница — куски по словам вопроса
        self._turn_t0 = time.time()                  # money_add: записанное в этом же ходе — другая трата, не повтор
        self._turn_images = bool(images)            # money_add: сумма может быть на картинке (1.1.65)
        turn.q, turn.images = text, list(images or ())   # №543: перебило эхо — задать тот же вопрос заново
        sentences = queue.Queue()
        silent = bool(turn.via) and not turn.via.get("speak")
        speaker = threading.Thread(target=self._drain_worker if silent else self._speak_worker, args=(turn, sentences),
                                   daemon=True)
        speaker.start()
        self.set_state("thinking")
        threading.Thread(target=self._wait_watch, args=(turn,), name=f"wait-{turn.n}", daemon=True).start()
        try:
            prof, msgs, specs, system, ask0, ctx, econ_main, pmsg, slim_text = self._turn_prepare(turn, text, images, prof)
            prof = self._turn_steps(turn, text, images, sentences, prof, msgs, specs, system, ask0, ctx, econ_main, pmsg, slim_text)
        except LLMError as e:
            prof = getattr(e, "turn_prof", prof)       # середина хода могла сменить модель
            log.warning("Модель: %s", e)
            self.health_count("net_fail")
            self.health_why(prof, e)
            self.health_problem(f"Модель ({(prof or {}).get('kind') or 'openai'}): {e}")
            msg = f"{e}." if self._cloud_said(prof, e) else f"Не получилось: {e}."   # облако объясняет само
            from cloud import is_cloud, key_gone
            if is_cloud(prof) and key_gone(e) and self._cloud_key_gone():
                msg = "Ключ Dewiar удалён на сайте — теперь думаю по аккаунту dewiar.pro. Повторите, пожалуйста, вопрос."
            turn.error = msg
            from health import why_kind
            if getattr(turn, "greet", False) and why_kind(e) in ("connect", "timeout"):
                # 15.11 (владелец: после сна вместо «С возвращением» — «не могу подключиться к dewiar.pro»): приветствие
                # человек не просил — сеть ещё не поднялась, значит, просто молчим; спросит сам — ответим или скажем почему
                log.info("👋 приветствие не вышло — сеть ещё не готова (%s): молчу", e)
                turn.full, turn.error = "", ""
            elif getattr(e, "topup", False):
                # 0.82.1: талеры кончились — на экран полный текст (номер DW-…, как пополнить), голосом — коротко и без
                # ссылки; виджет и студия показывают кнопку «Пополнить» (topup)
                self.emit("error", text=msg, topup=True)
                self.emit("answer", text=msg, done=True, topup=True)
                turn.full = ""
                sentences.put(getattr(e, "say", "") or "Талеры закончились. Пополнить — кнопкой на экране.")
            else:
                # №1612 (28.12): скрипт выполнился, модель на итоге дважды «ушла в размышления» — человек видел только
                # «модель думала, но так и не ответила», а результат остался в журнале. Сделанное показывает программа
                did = [c for c in getattr(turn, "done_calls", None) or [] if c.get("name") in ("run_command", "lab_run")
                       and str(c.get("result") or "").strip() and not str(c["result"]).startswith("Ошибка")]
                shown = f"Команда отработала, а модель не смогла о ней рассказать. Вот что получилось:\n\n{did[-1]['result']}\n\n{msg}" if did else msg
                self.emit("error", text=msg)
                self.emit("answer", text=shown, done=True)
                turn.full = ""
                sentences.put("Команда отработала, результат — на экране. Рассказать о нём модель не смогла." if did else msg)
        sentences.put(None)
        speaker.join()
        turn.ended = True                              # _wait_watch: ход кончился — строку ожидания убрать
        cc = getattr(turn, "cloud_cmp", None)
        if cc and turn.full.strip() and not turn.cancel.is_set():
            cmp_ = cloud_cmp_note(cc, getattr(turn, "t_first", None))
            log.info("☁ %s", cmp_)
            self.emit("cloud_cmp", text=cmp_)          # виджет: видимой строкой на 40 с (строка note прячется под ответом)
        self.cloud.after_turn(prof)                    # облако по ключу — узнать новый заряд
        if turn.via and turn.via.get("done"):
            try:
                turn.via["done"]("(ответ остановлен)" if turn.cancel.is_set() and not turn.full.strip()
                                 else (turn.full.strip() or getattr(turn, "error", "") or "Не получилось ответить."))
            except Exception:  # noqa: BLE001
                log.exception("отправка ответа в Telegram")
        if turn.report:
            try:
                turn.report(None if turn.cancel.is_set() else bool(turn.full.strip()) and not turn.error,
                            turn.full.strip() or turn.error, getattr(turn, "watch", None))
            except Exception:  # noqa: BLE001
                log.exception("итог хода")
        if turn.cancel.is_set():
            self._turn_cut(turn, text, images)
            return
        self._turn_finish(turn, text, images)

    def _turn_cut(self, turn, text, images=()):
        """№1180 (29.11): «Лира не улавливает суть просьб… должно подразумеваться, что просьба имеет отношение к
        предыдущему действию?» — «Сделай картинку…», ответ ещё шёл, человек написал «покажи» — новый вопрос остановил
        ход, а остановленный ход в историю не попадал: «покажи» ушло модели без картинки и без вопроса про неё (история —
        31 токен), и она заговорила о папках. Теперь сказанное и сделанное до остановки остаётся в разговоре с пометкой
        «(остановлено)» — следующая просьба понимается как продолжение. Ничего не сказано и не сделано — как раньше."""
        said_ = (turn.full or "").strip()
        acts = list(dict.fromkeys(getattr(turn, "tools_ok", None) or []))
        if not said_ and not acts:
            return
        said = text + (" [к сообщению была приложена картинка]" if images else "")
        self.history += [{"role": "user", "content": said, "t": time.time()},
                         {"role": "assistant", "content": (said_ + " " if said_ else "") + "(остановлено)", "who": self.s.get("persona"),
                          **({"acts": acts} if acts else {}), "cut": True,
                          **({"relay": [turn.back_to]} if getattr(turn, "back_to", None) else {})}]
        self.last_turn_time = time.monotonic()

    def _turn_finish(self, turn, text, images=()):
        """Ход разговора, шаг «после ответа» (из _run_turn, чистое ядро 1.0.12): ответ — в историю (с действиями, фактами,
        передачей слова), «Ваша очередь» (окно продолжения разговора), возврат к главному персонажу после специалиста и
        передача слова, если её попросил инструмент. Отменённый ход сюда не доходит — его сказанное бережёт _turn_cut."""
        if getattr(turn, "att_more", False) and turn.full.strip() and not getattr(turn, "error", ""):
            import att_more                              # продолжение присланного прочитано — дальше следующий кусок
            att_more.commit(self.__dict__.get("_att_read") or {})
        if turn.full.strip():
            said = text + (" [к сообщению была приложена картинка]" if images else "")
            acts = list(dict.fromkeys(getattr(turn, "tools_ok", None) or []))
            facts = list(getattr(turn, "facts", None) or [])
            calls = hist_calls(getattr(turn, "done_calls", None)) if PromptMixin._llm_switch(self, "history_native") else []
            # передал слово явно (call_persona) или специалист, позванный на вопрос, возвращает слово главному — тому
            # его разговор справкой; просто переключились — нет
            hand = getattr(turn, "switch_to", None) or getattr(turn, "back_to", None)
            self.history += [{"role": "user", "content": said, "t": time.time()},
                             {"role": "assistant", "content": turn.full.strip(), "who": self.s.get("persona"),
                              **({"acts": acts} if acts else {}), **({"facts": facts} if facts else {}), **({"handoff": hand} if hand else {}),
                              **({"relay": [turn.back_to]} if getattr(turn, "back_to", None) and not getattr(turn, "switch_to", None) else {}),
                              **({"calls": calls} if calls else {}),
                              **({"model": turn.model} if getattr(turn, "model", "") else {}),
                              **({"net": True} if getattr(turn, "net", False) else {})}]
            self.last_turn_time = time.monotonic()
            self._last_answer = (turn.full.strip(), time.monotonic())   # «повтори» — сказать то же, без модели
            if getattr(self, "_care_try", False):
                self.care_after(turn.full)                 # «Заботливая память»: спросила ли, как прошло
            if not turn.via:
                self.local_act = time.time()               # человек говорил с этим компьютером сам — бот Telegram отвечает отсюда
            self._conv_after(own=not (getattr(turn, "raw", False) or getattr(turn, "via_job", False)))
            if not turn.via:
                self._pause_ok()                           # голосом и без обрыва — добавка к паузе понемногу тает
        follow = 0.0 if turn.via or time.monotonic() < self._echo_until else float(self.s.get("audio", "follow_up_seconds") or 0)
        # владелец 02.12, 20:25: «если Лира спрашивает — она должна слушать ответ, а не отключаться, иначе это выглядит как
        # издевательство». Ответ с вопросом — ждём не меньше 8 с, даже если «сколько ждать» выставлено меньше
        asked_back = bool(re.search(r"\?(?:\s|$)", turn.full or "")) and not turn.via and time.monotonic() >= self._echo_until
        if asked_back:
            follow = max(follow, 8.0)
        if getattr(self, "muted", False) or getattr(self, "_mic_pause", 0) or getattr(turn, "typed", False):
            follow = 0.0                                   # микрофон выключен или вопрос набран — «ваша очередь» не открываем
        if getattr(self, "_tray_at", 0) >= getattr(turn, "t0", time.monotonic()):
            # в этом ходе виджет спрятали («Спрякся» — модель поняла и спрятала): не ждать ответа — иначе «Ваша очередь»
            # возвращала виджет на экран (20.10, 22:41: «4 раза просил спрятаться — исчезала и появлялась»)
            follow = 0.0
        self.follow_up_until = time.monotonic() + follow
        self._follow_win = (time.monotonic(), self.follow_up_until) if follow > 0 else None   # №1421: позднее продолжение — строже
        if asked_back and follow > 0:
            self._invited_until = self.follow_up_until + 30     # ответ на её вопрос — мне, даже длинный (как после имени)
        opened = False
        with self._turn_lock:
            if self.turn is turn:
                self.turn = None
                self.set_state("listening" if follow > 0 else "idle")
                opened = follow > 0
        if opened and not getattr(turn, "switch_to", None):
            # ход передан человеку: можно отвечать без имени. Окна показывают «Ваша очередь» и сколько осталось,
            # а на слух — мягкий сигнал (истечёт окно — прозвучит «не слушаю», см. engine_audio)
            self.emit("turn", seconds=round(follow, 1))
            if self.s.get("audio", "turn_tone") is not False:
                self.play_tone("turn")
        back = getattr(turn, "back_to", None)
        if back and self.s.get("persona") != back:
            self.switch_persona(back)                 # специалист ответил — снова главный
        pid = getattr(turn, "switch_to", None)
        if pid and not turn.cancel.is_set():
            prev = self.personas.get(self.s.get("persona"))["name"]
            self.switch_persona(pid)
            # новый персонаж откликается сам — своим голосом, зная весь разговор
            task = getattr(turn, "switch_task", "")
            if task:                                   # №137: поручение — явной вводной, итог — в общую заметку
                self.ask(f"({prev} передал(а) тебе поручение пользователя: «{task}». Это твоя задача сейчас — сделай её "
                         "сам(а), нужными инструментами (данные — в разговоре выше, в заметках и файлах). Итог скажи коротко; если он "
                         "больше пары фраз — запиши в заметку «Команда: <о чём>» (save_note) и скажи, где он.)", quiet=True)
            else:
                self.ask(f"({prev} позвал(а) тебя в разговор. Откликнись одной-двумя короткими фразами от себя и "
                         f"продолжи то, о чём просил пользователь.)", quiet=True)
