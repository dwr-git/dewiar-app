"""Действия — вопрос «да/нет» (часть Engine, чистое ядро 1.0.16): спросить голосом и кнопками, разобрать ответ,
короткое «да» в ответ на вопрос, ответ задаче в чате."""
from engine_base import *  # noqa: F401,F403 — общие импорты и помощники движка
from acts_base import confirm_word


class ConfirmMixin:
    def _just_agreed(self, turn):
        """Этот ход — короткое «да / давай / запускай» в ответ на вопрос ассистента (его прошлая реплика кончилась «?»,
        не раньше 5 минут назад)? Тогда первое «Выполнить?» за ход уже отвечено (№478). Опасное (защита просит
        подтверждения сама) — спрашиваем всё равно; вызывающий это проверяет."""
        # «Ещё раз»/«Изменить» в «Чате» (рецензия 0.86): переспрошенное «да» — не согласие на новое действие
        if getattr(turn, "replay", False) or time.monotonic() - float(getattr(self, "_chat_replay", 0) or 0) < 60:
            return False
        said = (getattr(turn, "asked", None) or "").strip()
        if not said or "\n\nВложения:" in said or len(said) > 60 or len(re.findall(r"[\wё]+", said)) > 6:
            return False
        if confirm_word(said) is not True:
            return False
        cut = getattr(self, "_confirm_cut", None)
        if cut and time.monotonic() - cut[0] < 180 and getattr(turn, "n", 0) == cut[2] + 1:   # только следующий ход
            # №625–628: перебили, пока я спрашивала «выполнить?», и человек тут же ответил «да» — это и есть ответ
            self._confirm_cut = None
            return True
        last = next((m for m in reversed(getattr(self, "history", None) or []) if m.get("role") == "assistant"), None)
        if not last or not str(last.get("content") or "").rstrip().endswith("?"):
            return False
        return time.monotonic() - float(getattr(self, "last_turn_time", 0) or 0) < 300

    # Человек сам, прямыми словами попросил ровно это, а действие — только для себя и обратимо: второй раз не спрашиваем
    # (экзамен 24.12: «Создай навык…» — «жду твоё „да“», 0 из 5; то же правило, что у «напомни», 19.11). Только повеление в начале
    # фразы: «не создавай», «как создать навык?», «ты создала?» — не просьба (рецензия 24.12)
    _BEGIN = (r"^(?:[а-яёa-z]{2,20},\s*)?(?:(?:пожалуйста|давай|ну|а|и|теперь|слушай)[\s,]+){0,3}")
    _DIRECT_ASK = {
        "create_skill": re.compile(_BEGIN + r"(?:создай|сделай|добавь|заведи)(?:те)?[\s,]+(?:(?:мне|себе|новый|ещё|еще|один|свой|такой|пожалуйста)[\s,]+){0,3}навык(?![а-яё])", re.I),
        "plugin_enable": re.compile(_BEGIN + r"(?:включи|подключи|активируй)(?:те)?(?![а-яё])", re.I),
    }

    def _asked_for(self, turn, name, args):
        """Просьба этого хода — прямо об этом действии? Навык — только новый: переписать готовый без вопроса нельзя; плагин — только
        названный. Служебный ход (поручение от персонажа, дело по расписанию) — слова программы, а не человека."""
        rx = self._DIRECT_ASK.get(name)
        said = str(getattr(turn, "asked", "") or "").split("\n\nВложения:")
        first = re.split(r"(?<=[.!?])\s", said[0].strip(), maxsplit=1)[0]
        if not rx or len(said) > 1 or getattr(turn, "quiet", False) or getattr(turn, "raw", False) or "?" in first or not rx.search(first):
            return False
        if ((self.s.get("tools", "confirm") or {}).get(name) if getattr(self, "s", None) is not None else None):
            return False                                   # человек сам поставил «всегда спрашивать» (студия → «Безопасность»)
        if name == "create_skill":
            nm = re.sub(r"[^\w.-]+", "-", str((args or {}).get("name") or "").strip().lower()).strip("-.")[:64]      # как Skills.save
            return bool(nm) and nm not in (getattr(getattr(self, "skills", None), "items", None) or {nm: 1})
        p = (getattr(getattr(self, "plugins", None), "items", None) or {}).get(str((args or {}).get("id") or "")) or {}
        words = [w[:max(4, len(w) - 2)] for w in re.findall(r"[а-яёa-z]{4,}", str(p.get("name") or "").lower())]
        return bool(words) and all(w in first.lower() for w in words)

    def _confirm(self, turn, question, sentences, timeout=None, always=False, again=0):
        """Спросить голосом и кнопками, дождаться «да»/«нет». -> True — согласились («always» — «всегда»), False — «нет»,
        None — ответа не дождались (молчание — не отказ: №478).
        Ответ приходит из другого потока через pending_confirm (_answer_confirm или кнопка). Голосом — сперва ждём,
        пока договорится уже начатый ответ, затем ждём timeout секунд: 30, а в текстовом режиме (читают и жмут кнопку,
        №478: 15 с не хватало) — 90."""
        if timeout is None:
            timeout = 90 if (getattr(self, "s", None) is not None and self.s.get("ui", "text_mode")) else 30
        if turn.via and turn.via.get("confirm"):             # вопрос из Telegram — и подтверждение там же, кнопками
            box = {"event": threading.Event(), "answer": False}
            self.pending_confirm = box
            self.emit("confirm", text=question)
            turn.via["confirm"](question)
            box["event"].wait(300)
            self.pending_confirm = None
            self.emit("confirm_done", ok=box["answer"])
            log.info("Подтверждение (Telegram): %s", "да" if box["answer"] else "нет")
            return box["answer"] and not turn.cancel.is_set()
        plug = always == "plugin"                            # №1213: действие плагина — «всегда» запоминает именно его
        loc = always == "local"                              # №1466: терминал этого компьютера — «только посмотреть»
        if again:                                            # не первый вопрос за ход — коротко (полный — на экране)
            ask_ = "Выполнить и это?" if plug else "Ещё команда — выполнить?" if always or "сервер" in question else "Выполнить и это?"
        else:
            ask_ = _spoken_question(question) + (" Скажите «да», «нет» или «всегда» — и это действие плагина больше не буду "
                                                 "спрашивать." if plug else
                                                 " Скажите «да», «нет» или «всегда» — тогда команды, которые только смотрят, "
                                                 "на этом компьютере больше не буду спрашивать." if loc else
                                                 " Скажите «да», «нет» или «всегда» — тогда команды, которые только "
                                                 "смотрят, на этом сервере больше не буду спрашивать." if always
                                                 else " Скажите «да» или «нет».")
        # №625–628: вопрос — слова программы, не модели: при перебивании он не должен попасть в историю её словами
        turn.sys_said = list(getattr(turn, "sys_said", None) or []) + [ask_]
        sentences.put(ask_)
        drained = threading.Event()
        sentences.put(("sync", drained))
        drained.wait(30)
        if turn.cancel.is_set():
            return False
        box = {"event": threading.Event(), "answer": False, "always": False}
        self.pending_confirm = box
        self.emit("confirm", text=question, always=bool(always),
                  **({"always_title": "Это действие плагина — дальше без вопроса"} if plug else
                     {"always_title": "Команды «только посмотреть» на этом компьютере — дальше без вопроса"} if loc else {}))
        self.follow_up_until = time.monotonic() + timeout
        early, turn.said_early = getattr(turn, "said_early", ""), ""
        if not (early and self._answer_confirm(early)):    # ответили, пока вопрос ещё звучал (ears_turns)
            self.set_state("listening")
        answered = box["event"].wait(timeout)
        self.pending_confirm = None
        self.emit("confirm_done", ok=box["answer"])
        log.info("Подтверждение: %s", ("всегда" if box.get("always") else "да") if box["answer"] else "нет" if answered or turn.cancel.is_set() else "без ответа")
        self.set_state("thinking")
        if not answered and not turn.cancel.is_set():
            return None
        return "always" if box["answer"] and box.get("always") and always else box["answer"]

    def _task_reply(self, text, how="chat"):
        """№551: задача спросила, а человек ответил в чате («разрешаю», «дай права», «папка — D:\\Bot») — ответ уходит ей,
        а не новым вопросом в разговор. В первые 2 минуты после вопроса — любой короткий ответ без имени персонажа, потом —
        похожий на ответ (да/нет, разрешение, папка, путь). -> True, если передали."""
        tm = getattr(self, "tasks", None)
        wt = tm.waiting() if tm is not None and (text or "").strip() else None
        if wt is None or len(re.findall(r"[\wё]+", text)) > 40:
            return False
        if find_name(text, self.aliases, strict=True)[0]:
            return False                                   # «Патрик, …» — это разговор с персонажем
        if self._task_stop_cmd(text, how):
            return True                                    # №1410: «завершим» — не ответ задаче, а «останови её»
        fresh = time.monotonic() < getattr(self, "task_answer_until", 0.0)
        if not (fresh or confirm_word(text) is not None or self.TASK_REPLY_RX.search(text)):
            return False
        self.task_answer_until = 0.0
        try:
            self.tasks.answer(wt.id, text.strip())
        except ValueError:
            return False
        log.info("Ответ в задачу «%s» (%s): %s", wt.title, how, text.strip()[:80])
        self.emit("answer", text=self._g(f"Передала в задачу «{wt.title}»."), done=True)
        return True

    def _answer_confirm(self, text):
        """Разобрать услышанное как ответ на вопрос _confirm. -> True, если фраза была ответом и вопрос закрыт."""
        box = self.pending_confirm
        if not box:
            return False
        if re.search(r"больше не спрашива|без вопрос|не спрашивай", _norm(text)) or "всегда" in set(re.findall(r"[\wё]+", _norm(text))):
            box["answer"] = box["always"] = True
        else:
            v = confirm_word(text)
            if v is None:
                return False                   # непонятный ответ — ждём дальше
            box["answer"] = v
        box["event"].set()
        return True
