"""Движок Dewiar: быстрые команды без модели — дела по расписанию и утренняя сводка, музыка и радио, умный дом,
сейф, громкость и питание компьютера; плюс фоновые циклы ночного дневника и проверки радиостанций.
Примесь класса Engine (core/engine.py): методы смешиваются в него, self — это Engine.
Команды *_cmd(text) разбирают фразу своим парсером (jobs.py, music.py, smarthome.py, vault.py, pc.py) и возвращают
True, если ответили сами; False — фразу получит модель. Ответ одной фразой — через _say_quick (engine_tools.py)."""
from engine_base import *  # noqa: F401,F403 — общие импорты и помощники движка


JOB_SILENT = "ТИШИНА"                   # итог дела «нового нет» — пользователя не беспокоим


# итог и сводка по расписанию («Итог дня», «итоги недели», «подведи итоги») — без ежедневных привычек (_routine_note)
SUMMARY_JOB_RX = re.compile(r"итог|подвед|сводк|что сделано", re.I)
# №1433 (пакет 11.12: «если у неё не получилось выполнить задачу — зацикливает и сжигает токены»): дело «Найди новые заказы
# (действие плагина «Заказы и тендеры» tenders_scan)» — каждый раз два круга модели по 18 тыс. токенов, чтобы вызвать одно
# действие без аргументов и сказать «нового нет». Такое дело программа выполняет сама: нового нет — без модели вовсе
# Напрямую — только действие без аргументов: имя действия и сразу закрывающая скобка. «(действие плагина «Jira» jira, what=…)»,
# «book_day, when: «сегодня»» — с аргументами, их подставляет модель, как раньше (ревью 1.1.73)
PLUGIN_JOB_RX = re.compile(r"действи\w* плагина «([^»]{1,80})»\s+([\w.-]{1,64})\s*\)")

class MusicMixin:
    # ---------- дела по расписанию и утренняя сводка ----------

    def _job_cmd(self, text, via=None):
        """«Каждое утро присылай в Telegram …» — завести дело по расписанию; «сводку сейчас» — выполнить сразу.
        Бот не подключён — дело всё равно заводится, но с ответом голосом."""
        from jobs import parse
        from when import describe_repeat, human
        c = parse(text)
        if not c:
            return self._job_only_new(text, via)
        if c["op"] == "brief_now":
            if via:
                return False                              # из Telegram — обычным ответом модели (там же и сводка)
            self.emit("heard", text=text)
            threading.Thread(target=self._run_job, args=({"text": "Утренняя сводка", "brief": True, "deliver": "voice"},),
                             daemon=True).start()
            return True
        deliver = c["deliver"]
        note = ""
        bot = self._bot_for(deliver)
        if bot is not None and not bot.paired():
            deliver, note = "voice", f" {bot.TITLE} пока не подключён — пока буду говорить голосом (подключить: студия → «Подключение»)."
        import job_watch
        only_new = job_watch.only_new_said(text)          # №1388: «…говори, только если новое» — свойство дела, вслух в подтверждении
        item = self.reminders.add(c["at"], c["task"], c["repeat"], "job", {"deliver": deliver, "brief": c["brief"], "only_new": only_new})
        # подтверждение — что это делает помощник сам, а не напоминание человеку (экзамен 25.10: «каждый час буду говорить
        # голосом — „Проверяй почту…“» судья принял за напоминание «проверь почту» — так и человек мог понять)
        tell = f"пришлю в {bot.TITLE}" if bot is not None and deliver != "voice" else "скажу голосом и покажу в виджете"
        if only_new:
            tell = f"{tell}; если нового нет — промолчу"
        msg = (f"Хорошо, беру это на себя: {describe_repeat(c['repeat'])} — «{item['text']}». Что получится — {tell}. "
               f"Первый раз — {human(c['at'])}.{note} Отменить — в студии, «Напоминания».")
        self.emit("reminder_set", item=self._reminder_public(item))
        self._say_quick(msg, text, via)
        return True

    def _job_only_new(self, text, via=None):
        """«Не говори ничего, если новых писем нет» про уже заведённое дело (№1388; стенд 08.12 — 1/5: модель записывала это в
        память и обещала молчать, а дело не менялось). Гарантия программы: фраза из класса ONLY_NEW_RX без нового расписания →
        свойство only_new у дел-проверок почты (о письмах сказано) или у единственного дела; иначе — модели с change_reminder."""
        import job_watch
        t = str(text or "")
        if len(t) > 200 or not job_watch.only_new_said(t):
            return False
        # проверяющий 1.1.57: вопрос («почему ты молчишь, если…?»), диктовка («Напиши Маше: не пиши мне, если…») и другие
        # просьбы («напомни…», «запиши в заметку…», «удали дело…») — не про тишину дела: модели
        if "?" in t or ":" in t or re.match(r"^\W*(?:[а-яё]+,\s*)?(?:почему|зачем|напиши|отправь|ответь|перешли|напомни|запиши|"
                                             r"добавь|передай|удали|отмени|убери|сотри)", t, re.I):
            return False
        jobs = [x for x in self.reminders.items if x.get("kind") == "job" and not x.get("paused")]
        mail = re.compile(r"почт|письм|писем|ящик|e-?mail|имейл|мейл", re.I)
        # тишина без нового есть только у проверки почты (job_watch.verdict): «промолчу» обещаем лишь ей — иначе модели
        hit = [x for x in jobs if mail.search(str(x.get("text") or ""))]
        if not mail.search(t) and not (len(jobs) == 1 and hit and re.search(r"(?<![а-яё])нов(?:ое|ого|ых|ые|ыми)(?![а-яё])", t, re.I)):
            hit = []
        if not hit:
            return False
        from tools_remind import job_short
        for x in hit:
            if x.get("only_new") is not True:
                self.reminders.update(x["id"], {"only_new": True})
            self.emit("reminder_set", item=self._reminder_public(self.reminders.get(x["id"]) or x))
        names = ", ".join(f"«{job_short(x.get('text') or '', 60)}»" for x in hit[:3])
        self._say_quick(f"Хорошо: {names} — если нового нет, промолчу.", text, via)
        return True

    WX_CITY_RX = re.compile(r"^\W*(?:[а-яё]+,\s*)?(?:смени|поменяй|измени|выбери|укажи|настрой|поправь|исправь)(?:те)?\s+(?:мне\s+)?(?:мой\s+|свой\s+)?"
                            r"(?:город|место)(?:\s+(?:для|в)\s+(?:погод\w*|прогноз\w*))?\W*$|^\W*(?:ты\s+)?(?:показываешь|говоришь|берешь|берёшь)\s+"
                            r"(?:погоду\s+)?(?:не\s+(?:тот|того|в\s+том)\s+(?:город|города|городе|регион|место))\W*$", re.I)

    def _wx_city_cmd(self, text, via=None):
        """15.12 (человек из Сибири: прогноз «как будто совсем не тот регион»): «смени город для погоды», «показываешь погоду не
        того города» — открыть поиск города с областью и страной («Утро с Лирой» в студии), а не гадать словами."""
        if not self.WX_CITY_RX.match(text or ""):
            return False
        if via:
            self._say_quick("Свой город для погоды выберите в студии: «Главная» → «Утро с Лирой» — найдите город и выберите его из списка с "
                            "областью.", text, via)
            return True
        self.emit("wxcity")
        self._say_quick("Открыла поиск города: найдите свой и выберите из списка — дальше погода будет по нему.", text, via)
        return True

    def _route_cmd(self, text, via=None):
        """«Как пройти от … до …», «построй маршрут на машине до вокзала» — карта сразу, без модели, и ссылка в ответе (№1621)."""
        import route as RT
        c = RT.parse_ask(text)
        if not c or self.toolbox.policy("route")[0] is False:
            return False
        r = RT.plan_ask(c, str((self.s.get("morning") or {}).get("city") or "").split(",")[0].strip())
        opened = False
        if not via:                                          # из Telegram — ссылкой: карта на чужом экране ни к чему
            try:
                import tools_base
                tools_base.launch(["xdg-open", r["url"]])
                opened = True
            except Exception as e:  # noqa: BLE001 — нет браузера: останется ссылка
                log.info("🗺 карта не открылась: %s", e)
        msg = RT.say_ask(r, opened)
        self._links = (time.monotonic(), [("Маршрут на карте", r["url"])])
        self.emit("tool", name="route", title="Карта: маршрут", status="done", args={"to": r["b"], "from": r["a"], "mode": r["mode"]}, detail=msg, result=msg)
        self._say_quick(msg, text, via)
        return True

    def _weather_cmd(self, text, via=None):
        """«Какая погода?», «погода в Минске завтра», «сколько градусов на улице» — сразу настоящие числа, без модели
        (№373: маленькая модель погоду не искала и выдумывала). Город: названный → «Утро» (morning.city) → память;
        нет нигде — спросим. Названный город, если своего нет, запоминаем в «Утро»."""
        import weatherq as W
        c = W.parse(text)
        if not c and time.monotonic() - float(getattr(self, "_wx_at", 0) or 0) < 120:
            # «Базовый разговор» (02.12): «какая погода в Минске?» — ответ; «а завтра?», «а в Москве?» следом — та же погода
            m = re.match(r"^\W*(?:(?:а|и|ну)\s+)?(?P<day>завтра|послезавтра|сегодня)?\s*(?:(?P<pre>в|во)\s+(?P<city>[А-ЯЁа-яё][\w-]+(?:\s+[\w-]+)?))?\s*(?:что|как)?\W*$",
                         (text or "").strip(), re.I)
            if m and (m.group("day") or m.group("city")):
                city = m.group("city") and f"{m.group('pre')} {m.group('city')}" or getattr(self, "_wx_city", "")
                c = W.parse(f"погода {city} {m.group('day') or ''}".strip())
        if not c:
            return False
        web = (getattr(getattr(self, "toolbox", None), "hooks", None) or {}).get("dewiar_web")   # запасной путь через сервер Dewiar
        mine = str((self.s.get("morning") or {}).get("city") or "").strip()
        phrase, pre = c["city"], c.get("pre", False)
        if not phrase:
            phrase, pre = mine, False
        if not phrase:
            try:
                phrase, pre = W.memory_place(self.workspace.memory_get())
            except Exception:  # noqa: BLE001
                phrase = ""
        if not phrase:
            self._say_quick("В каком вы городе? Скажите, например: «погода в Минске» — я запомню и дальше буду говорить сразу.", text, via)
            return True
        try:
            place = W.place_for(phrase, self, web)       # выбранный человеком город — по его координатам, без поиска (15.12)
            if place is None:
                if c["city"]:
                    return False                          # «погода в доме…» — не город: пусть ответит модель
                self._say_quick(f"Не нашла город «{phrase}». Скажите: «погода в …» — с названием города.", text, via)
                return True
            f = W.forecast(place, web)
        except W.WeatherError as e:
            log.info("🌦 погода: %s", e)
            self._say_quick("Прогноз сейчас не получить — сервис погоды не отвечает. Попробуйте через минуту.", text, via)
            return True
        if c["city"] and not mine:
            self.s.update({"morning": {"city": W.stored(place)}})
            log.info("🌦 город для погоды и «Утра»: %s", W.stored(place))
        where = ("в " + phrase if pre else place["name"]) if not phrase.lower().startswith(("в ", "во ")) else phrase
        if place.get("many") and not place.get("chosen") and place.get("admin1") and place["admin1"] != place["name"]:
            where += f" ({place['admin1']})"              # тёзок несколько — какой взят, видно сразу (15.12: «не тот регион»)
        msg = W.say(where, f, c["day"], c.get("ask"))
        self._wx_at, self._wx_city = time.monotonic(), ("в " + phrase if pre and not phrase.lower().startswith(("в ", "во ")) else phrase)
        self.emit("tool", name="weather", title="Погода", status="done", args={"city": W.stored(place), "days": 3}, detail=msg,
                  result=msg + f" Ветер {f['wind']} км/ч, ощущается как {W.deg(f['feels'])}.")   # число ветра — и для «а ветер?» следом
        self._say_quick(msg, text, via, note=f"Прогноз Open-Meteo для {W.stored(place)}: ветер {f['wind']} км/ч, ощущается как {W.deg(f['feels'])}°; "
                        + "; ".join(f"день {i}: {W.deg(x['min'])}…{W.deg(x['max'])}°, {x['sky']}, осадки {x['rain']}%" for i, x in enumerate(f["days"])))
        return True

    def _bot_for(self, deliver):
        """Куда присылать дело: telegram / max → бот; голосом — None."""
        return {"telegram": self.telegram, "max": self.max}.get(deliver or "")

    def _brief_context(self, net=True):
        """Данные для утренней сводки текстом — «Утро с Лирой» (morning.py): дата, погода (числами, если в «Утре» задан
        город), встречи и дела на сегодня, сотрудники, клиенты, почта, деньги, фоновые задачи, ночной обход.
        Заодно — свежее утро своему телефону (конверт own {morning}): там сводка дня дополнится клиентами и почтой."""
        import morning
        from money import fmt
        now = datetime.now()
        d = morning.gather(self, net=net)
        if net and not d.get("weather") and not d.get("city"):
            # города в «Утре» нет — из памяти («живу в Минске»), сами: модель без данных погоду выдумывала (экзамен ПК 0.81.1)
            try:
                import weatherq as W
                mc = W.memory_place(self.workspace.memory_get())[0]
                if mc:
                    d["weather"] = morning.weather(mc, self)
            except Exception:  # noqa: BLE001
                log.debug("утро: город из памяти", exc_info=True)
        self._morning_last = d
        # №1056 (телефон, 25.11): «Среда началась. Сегодня четверг» — завтрашний день недели называем прямо
        lines = [f"Сегодня {now:%d.%m.%Y}, {morning.WD[now.weekday()]} (завтра — {morning.WD[(now.weekday() + 1) % 7]}), "
                 f"сейчас {now:%H:%M}."]
        if not d.get("weather"):
            lines.append("Погода: данных нет" + ("" if d.get("city") else " (город не задан)") + " — о погоде, температуре и городе "
                         "не говори ничего, не угадывай.")
        t = d.get("today")
        cal_ok = t is not None                     # №1143 (28.11): календарь не прочитался — это не «дел нет»
        t = t or {}
        # владелец 12.11 (и 28.10 — про итог дня): «зачем мне в утренней сводке каждый будний день „не забыть карту в
        # столовую“?» — привычки (каждый день и по будням) и сами дела по расписанию (итог дня, эта сводка) — не дела дня
        hids, htexts = self._habits() if hasattr(self, "_habits") else (set(), set())
        norm = lambda v: re.sub(r"[^\wё]+", " ", str(v or "").lower().replace("ё", "е")).strip()   # noqa: E731
        hn = {norm(v) for v in htexts}
        todo = [x for x in t.get("todo") or [] if x.get("kind") != "job" and str(x.get("id") or "") not in hids
                and norm(x.get("title")) not in hn]
        lines.append("Дела и напоминания на сегодня: " + ("; ".join(f"{x['time']} {x['title']}".strip() for x in todo) or "нет") + "."
                     if cal_ok else "Дела и напоминания на сегодня: календарь сейчас не прочитался — о делах дня не говори "
                     "«их нет»; скажи коротко, что список дел посмотреть не получилось.")
        if len(todo) < len(t.get("todo") or []):
            lines.append("Повторяющиеся каждый день напоминания-привычки и дела по расписанию (итог дня и т. п.) — не дела дня: "
                         "не называй их, даже если узнаешь о них сама.")
        if t.get("meet"):
            lines.append("Встречи и события из календаря: " + "; ".join(f"{x['time'] or 'весь день'} {x['title']}" + (f" ({x['place']})" if x["place"] else "") for x in t["meet"]) + ".")
        rest = morning.context(dict(d, today=None, tasks=dict(d["tasks"], wait=[]) if d.get("tasks") else None))
        if rest:
            lines.append(rest)
        y = (now.date() - timedelta(days=1)).isoformat()
        sy = self.money.summary(y, y)
        sm = self.money.summary(now.date().replace(day=1).isoformat(), now.date().isoformat())
        for c in sm["by_currency"][:3]:              # №1143: несколько валют — каждая (не только первая)
            cy = next((x for x in sy["by_currency"] if x["currency"] == c["currency"]), None)
            lines.append(f"Деньги: вчера потрачено {fmt(cy['expense'] if cy else 0, c['currency'])}; с начала месяца доходы "
                         f"{fmt(c['income'], c['currency'])}, расходы {fmt(c['expense'], c['currency'])}.")
        try:
            tasks = [t for t in self.tasks.list() if t.get("status") in ("running", "waiting", "sleeping")]
            if tasks:
                lines.append("Фоновые задачи в работе: " + "; ".join(t.get("title", "") for t in tasks[:3]) + ".")
            wait = [t for t in tasks if t.get("status") == "waiting" and t.get("question")]
            if wait:
                lines.append("Задача ждёт ответа пользователя: " + "; ".join(f"«{t.get('title', '')}» — {t.get('question', '')[:120]}" for t in wait[:2]) + ".")
        except Exception:  # noqa: BLE001
            pass
        try:
            night = self.night.morning_note()             # один раз: что было ночью (night.py)
            if night:
                lines.append("Ночной обход (скажи одной спокойной фразой, без технических слов): " + night)
        except Exception:  # noqa: BLE001
            pass
        self.morning_share(d)
        return "\n".join(lines)

    def _morning_loop(self):
        """Утром (с 6 до 12), раз в день — своё утро телефону заранее: откроете приложение — сводка уже с погодой, клиентами
        и почтой с компьютера. Нет своих устройств — own_send просто ничего не отправит."""
        if self.stopping.wait(90):
            return
        while not self.stopping.is_set():
            now = datetime.now()
            if 6 <= now.hour < 12 and getattr(self, "_morning_day", None) != now.date() and getattr(self, "close", None):
                try:
                    if self.credentials()[0]:
                        import morning
                        self._morning_day = now.date()
                        self.morning_share(morning.gather(self, net=True))
                except Exception:  # noqa: BLE001
                    log.debug("утро: своим устройствам", exc_info=True)
            if self.stopping.wait(900):
                return

    def morning_share(self, d=None):
        """Утро — своим устройствам (телефон дополнит им свою сводку дня). Раз в полчаса, не чаще; шифр на устройствах."""
        close = getattr(self, "close", None)
        if close is None or time.time() - getattr(self, "_morning_sent", 0) < 1800:
            return
        import morning
        d = d or getattr(self, "_morning_last", None) or morning.gather(self, net=False)
        self._morning_sent = time.time()
        body = {k: d.get(k) for k in ("date", "city", "weather", "team", "clients", "mail")}
        threading.Thread(target=close._own_quiet, args=({"morning": dict(morning.public(body), dev=self.device_name())},), daemon=True).start()

    JOB_NAMES = {"brief": "Утренняя сводка", "fx": "Курс валют", "evening": "Итог дня", "week": "Итоги недели",
                 "news": "Главные новости", "weather": "Погода и что надеть"}

    @classmethod
    def job_name(cls, item):
        """Короткое имя дела для уведомления (29.10, пользователи: «чтобы само условие не прописывалось в сообщении — только
        ответ»): готовое дело — его название, даже если текст поправили; своё — начало поручения без ссылок, до 40 знаков."""
        if item.get("brief"):
            return "Утренняя сводка"
        if cls.JOB_NAMES.get(item.get("preset") or ""):
            return cls.JOB_NAMES[item["preset"]]
        if item.get("title"):                           # имя дела (плагин: «Дача: заморозки и полив», №557)
            return str(item["title"])[:60]
        t = re.sub(r"https?://\S+", "", str(item.get("text") or "Дело по расписанию"))
        t = re.split(r"[.:;(\n]|\s[—–-]\s", t, maxsplit=1)[0].strip(" ,") or "Дело по расписанию"
        return t if len(t) <= 40 else t[:40].rsplit(" ", 1)[0].rstrip(" ,") + "…"

    @staticmethod
    def _week_job(item):
        """Итоги недели (готовое дело или своё «итог недели») — привычки в нём шире: всё еженедельное."""
        return item.get("preset") == "week" or bool(re.search(r"(?<![а-яё])недел", str(item.get("text") or ""), re.I))

    def _job_prompt(self, item):
        """Поручение модели для дела по расписанию (или утренней сводки) — модель выполняет его сама, без вопросов."""
        if item.get("brief"):
            return (self._brief_context() + "\n\n"
                    "[Утро с Лирой] Составь по этим данным короткую утреннюю сводку для пользователя: поздоровайся по "
                    "имени, если знаешь; погода — только если она есть в данных, числами оттуда; погоды в данных нет — "
                    "пропусти её совсем (не называй город и градусы, не выдумывай); встречи, дела и напоминания на сегодня; "
                    "если есть — сотрудники (что просрочено, что ждёт проверки), клиенты, которые ждут, важные письма от "
                    "людей (рассылки не перечисляй) — по одной фразе; коротко про деньги; одна добрая фраза на день. "
                    "4–8 коротких предложений, без списков с символами, без вопросов. Если есть навык morning-brief — "
                    "следуй его указаниям (use_skill)." + (self._routine_note(silent=False) if hasattr(self, "_routine_note") else ""))
        routine = ""
        if SUMMARY_JOB_RX.search(item.get("text", "")) and hasattr(self, "_routine_note"):
            routine = self._routine_note(weekly=MusicMixin._week_job(item))
        chat = ""
        if item.get("deliver") in ("telegram", "max"):   # в мессенджер — как пользователи и просили: строки со смайликами
            chat = (" Ответ уйдёт в мессенджер: без заголовка и без повтора поручения; каждый пункт — отдельной строкой, "
                    "в начале строки — подходящий по смыслу смайлик (💵 доллар, 💶 евро, 🪙 биткоин и криптовалюта, 🌤 погода, "
                    "📰 новость, ✅ сделано, 🗓 планы, 💸 траты). Без Markdown: без звёздочек и решёток.")
        return (f"[Дело по расписанию] Поручение пользователя: «{item.get('text', '')}». Выполни его сам прямо сейчас — "
                "используй инструменты (поиск в интернете, чтение страниц, почта, заметки, календарь calendar_list, бюджет "
                "money_report). Ответь готовым коротким сообщением с результатом: без вопросов, без «я могу…», без "
                f"пересказа поручения. Сейчас {datetime.now():%d.%m.%Y %H:%M}. Если поручение — проверка (почта, новые "
                f"сообщения, цены, наличие, новости по теме) и нового или важного нет — ответь ровно одним словом: {JOB_SILENT}. "
                "Тогда пользователя не беспокоим вовсе. Навык с пометкой «фоновой задачей» здесь — тоже use_skill и его шаги "
                "сам, без start_task." + chat + routine)

    def _habits(self, weekly=False):
        """Напоминания-привычки (каждый день, через интервал, три и больше дней в неделю) -> (их id, их тексты).
        weekly — для итогов недели: всё, что повторяется каждую неделю (13.11, владелец: «итог недели рассказал про
        постоянные еженедельные события, которые всегда прописаны» — виклик по пятницам, бэкап, выключение компьютера);
        и сами дела по расписанию тоже."""
        try:
            items = [x for x in self.reminders.items if not x.get("paused")]
        except Exception:  # noqa: BLE001
            items = []
        # 13.11: «по будням, кроме пятницы, в 17:50» (4 дня) — тоже привычка; раньше считали с 5 дней
        # 20.11 (владелец, снова: «рассказывает о напоминаниях, которые каждый день — бред»; «А — пора выключать комп и бежать
        # на автобус» по двум дням недели прошла в итог): привычка — повторяющееся два и больше дней в неделю. Раз в неделю
        # (планёрка в понедельник) — событие недели, о нём в планах на завтра сказать можно; раз в месяц — тоже
        # 01.12 (владелец, в который раз — «завтра к 12:28 не забудь карту на обед»): «Обед, не забудь взять карту» у него —
        # не напоминание, а ДЕЛО по расписанию (каждый будний день в 12:28), и дела в привычки не попадали — фильтр и проверка
        # его не знали. Теперь повторяющееся дело — тоже привычка; его «название» — короткое имя дела (job_name), а не всё
        # поручение: по длинному тексту проверка ловила бы посторонние фразы
        hs = [x for x in items if x.get("repeat") and (weekly or not x.get("brief") and not (
                  x.get("kind") == "job" and (x.get("preset") in ("evening", "week") or SUMMARY_JOB_RX.search(str(x.get("text") or "")))))
              and ((x["repeat"].get("kind") in ("daily", "interval"))
                   or (x["repeat"].get("kind") == "weekly" and (weekly or len(x["repeat"].get("days") or []) >= 2)))]
        name = lambda x: (MusicMixin.job_name(x) if x.get("kind") == "job" else str(x.get("text") or "")).strip().rstrip("…")   # noqa: E731
        return {str(x.get("id")) for x in hs if x.get("id")}, {name(x) for x in hs if name(x)}

    def _habit_pred(self, weekly=False):
        """-> habit(title, rid): привычка ли — напоминание каждый день или 3+ дня в неделю (как «Обед — не забудь взять
        карту» по будням), похожее по названию, или то, что журнал «сделано» видел в 2+ прежних днях за три недели (привычка
        могла быть только на телефоне — у её напоминания свой id, компьютер его не знает)."""
        ids, texts = self._habits(weekly)
        norm = lambda t: re.sub(r"[^\wё]+", " ", str(t or "").lower().replace("ё", "е")).strip()   # noqa: E731
        hn = {norm(t) for t in texts} - {""}
        # 16.11 (владелец, снова «не забыл взять карту на обед»): привычка могла быть только на телефоне (у его напоминания
        # свой id, компьютер его не знает) или называться чуть иначе. Привычка — и то, что сам журнал «сделано» видит в
        # другие дни: тот же текст или то же напоминание — в 2 и больше прежних днях за три недели.
        days = {}
        today = datetime.now().date()
        for x in list(getattr(getattr(self, "done", None), "items", None) or []):
            try:
                d = datetime.fromtimestamp(int(x.get("at") or 0) / 1000).date()
            except (TypeError, ValueError, OverflowError, OSError):
                continue
            if d >= today or (today - d).days > 21:
                continue
            for k in (("t", norm(x.get("title"))), ("r", str(x.get("rid") or ""))):
                if k[1]:
                    days.setdefault(k, set()).add(d)

        def _today(x, day):
            try:
                return datetime.fromtimestamp(int(x.get("at") or 0) / 1000).date() == day
            except (TypeError, ValueError, OverflowError, OSError):
                return False

        hstems = [{w[:4] for w in h.split() if len(w) >= 4} for h in hn]

        def part_of(t):
            """Кусок привычки своими словами: «обед, карту взяла» модель отметила двумя делами — «Обед» и «Карту взяла»
            (экзамен 20.11, в пятый раз «карту» в итоге дня). Короткая отметка (до 3 слов), у которой хотя бы половина
            слов — из привычки (по первым 4 буквам). «Отправила договор Вектору» при привычке «проверить договор» — 1 из 3, нет."""
            ws = [w for w in t.split() if len(w) >= 4]
            if not ws or len(t.split()) > 3:
                return False
            # №1145 (28.11): «Оплатить счёт» при привычке «Оплатить интернет» — совпал только глагол; дело — разное.
            # В счёт идут слова-предметы (карту, обед), а не одни глаголы (оплатить, взяла)
            verb = lambda w: re.search(r"(ть|ться|ла|ло|ли|лся|лась)$", w)   # noqa: E731
            return any(sum(w[:4] in hs and not verb(w) for w in ws) * 2 >= len(ws) for hs in hstems if hs)

        def habit(title, rid=""):
            t, r = norm(title), str(rid or "")
            return bool((r and r in ids) or (t and (t in hn or any(len(h) >= 8 and (h in t or t in h) for h in hn) or part_of(t)
                                                     or len(days.get(("t", t), ())) >= 2)) or (r and len(days.get(("r", r), ())) >= 2))
        habit.today = [str(x.get("title")) for x in list(getattr(getattr(self, "done", None), "items", None) or [])
                       if str(x.get("title") or "").strip() and _today(x, today) and habit(x.get("title"), x.get("rid"))]
        habit.titles = sorted(hn | {k[1] for k, v in days.items() if k[0] == "t" and len(v) >= 2})
        return habit

    def _done_no_habits(self, st):
        """Сделанное сегодня без привычек (29.10, владелец: «„С возвращением“ опять рассказала, как я взял карту на обед и
        выключил компьютер» — итог дня при возвращении брал отметки «сделано» у ежедневных напоминаний)."""
        if not st:
            return st
        habit = MusicMixin._habit_pred(self)
        keep = [x for x in st.get("items") or [] if not habit(x.get("title"), x.get("rid"))]
        return dict(st, items=keep, today=len(keep))

    def _routine_note(self, silent=True, weekly=False):
        """28.10 (владелец: «каждый день „не забыть карту“ и „выключить комп“ — мне не нужно, чтобы итог дня каждый раз
        говорил, что завтра опять взять карту»): ежедневные и будничные напоминания-привычки и сами дела по расписанию
        (этот итог тоже) в итогах не упоминаются; кроме них ничего не было — итог молчит. weekly — итог недели: и всё
        еженедельное (13.11)."""
        habits = sorted(self._habits(weekly)[1])[:16]
        what = "Повторяющиеся каждую неделю и чаще дела и напоминания" if weekly else "Повторяющиеся каждый день напоминания-привычки"
        when = "в планах на следующую неделю" if weekly else "в планах на завтра"
        return (f"\n\n{what}" + (" (" + "; ".join(f"«{h[:60]}»" for h in habits) + ")" if habits else "")
                + f" и сами дела по расписанию (утренняя сводка, этот итог) — не события: не упоминай их ни в сделанном, ни в "
                f"оставшемся, ни {when}, и не говори, что их пропустил(а). Говори только о разовых делах, встречах, отметках "
                "«сделано» не по привычкам и тратах. Если разовых дел впереди нет — так и скажи одной фразой. Сделанное — дела "
                "пользователя, не твои: «ты проверил», не «проверила». Только факты из данных: без догадок («ужин позади»), "
                "без серий, «всего дел» и достижений."
                + (f" Если, кроме привычек, сказать нечего — ответь ровно одним словом: {JOB_SILENT}." if silent else ""))

    JOB_RETRY_MIN = (5, 15)            # дело не удалось (модель или сеть) — ещё попытки через столько минут

    @staticmethod
    def job_nothing(text):
        """Итог дела — «нового нет»? Тогда молчим (пакет 27.10: «если писем нет — она всё равно появляется: „Тихо. Новых
        писем нет.“ — хотелось бы, чтобы даже не вылезала»). Слово-знак ТИШИНА или короткое «новых писем нет»."""
        t = re.sub(r"[\s.!…«»\"*_]+", " ", (text or "").lower().replace("ё", "е")).strip()
        if not t or t in ("тишина", "тихо"):
            return True
        return len(t) < 90 and bool(re.fullmatch(r"(?:(?:тихо|пока|сегодня|сейчас|ничего)\W*)*(?:новых |непрочитанных )?(?:писем|сообщений|"
                                                   r"новостей|изменений|ничего нового)(?: (?:нет|не пришло|не появилось|не было))?\W*"
                                                   r"(?:нет|не пришло|не появилось|не было)?\W*", t)) and bool(re.search(r"нет|не (?:пришл|появ|был)|ничего", t))

    def _job_direct(self, item, attempt=0):
        """Дело — действие плагина без аргументов («… (действие плагина «Заказы и тендеры» tenders_scan)»)? -> (данные, текст)
        его итога, вызванного программой без модели; иначе или при сбое вызова — None (тогда как раньше, через модель).
        Только у установленного плагина, только действие, которое и модели разрешено без вопроса (только читает или серверу
        доверяют), и не на паузе предохранителя. Повтор дела после сбоя модели — с тем же итогом, действие второй раз не
        зовём (оно могло отметить найденное как виденное — иначе новое потерялось бы)."""
        m = PLUGIN_JOB_RX.search(str(item.get("text") or ""))
        P, mcp = getattr(self, "plugins", None), getattr(self, "mcp", None)
        if not m or P is None or mcp is None:
            return None
        cache = self.__dict__.setdefault("_job_direct_cache", {})
        if attempt and item.get("id") in cache:
            return cache[item.get("id")]
        cache.pop(item.get("id"), None)
        name, tool = m.group(1).strip().lower(), m.group(2)
        try:
            inst = P.installed() if hasattr(P, "installed") else list(getattr(P, "items", {}).values())
        except Exception:  # noqa: BLE001
            return None
        p = next((x for x in inst if str(x.get("name") or "").strip().lower() == name and x.get("mcp")), None)
        if p is None:
            return None
        key = next((k for k, (s, t) in (mcp._index().items() if hasattr(mcp, "_index") else [])
                    if s.cfg.get("plugin") == p["id"] and t.get("name") == tool), None)
        tb = getattr(self, "toolbox", None)
        if key is None or tb is None:
            return None
        on, need_ok = tb.policy(key)
        if not on or need_ok:
            return None                                 # выключено, на паузе или требует «Выполнить?» — решает модель с вопросом
        try:
            from plugin_pages import shape
            r = shape(mcp.plugin_call(p["id"], tool, {}, wait=20, timeout=180))
        except Exception as e:  # noqa: BLE001 — не вышло само — пусть попробует модель, как раньше
            log.info("🗓 действие плагина «%s» %s без модели не вышло (%s) — как раньше, через модель", p.get("name"), tool, e)
            return None
        if r.get("is_error"):
            return None
        parts = r.get("parts") or []
        data = next((x["data"] for x in parts if x.get("type") == "data" and isinstance(x.get("data"), dict)), None)
        raw = "\n".join(str(x.get("text") or "") if x.get("type") == "text" else json.dumps(x.get("data"), ensure_ascii=False)
                        for x in parts if x.get("type") in ("text", "data") and not (x.get("type") == "data" and x.get("data") is data))
        cache[item.get("id")] = (data, raw)
        return data, raw

    def _job_direct_quiet(self, item, title, data):
        """Итог действия плагина без нового («new»: 0) — молчим и модель не зовём. Все источники с ошибкой — строкой в
        виджете раз в сутки (молча человек не узнал бы, что площадка не отдаёт список). -> True, если дело закрыто."""
        if not isinstance(data, dict) or data.get("error") or "new" not in data:
            return False
        try:
            new = int(data.get("new") or 0)
        except (TypeError, ValueError):
            return False
        if new or data.get("new_good") or data.get("new") is None:
            return False
        src = [s for s in data.get("sources") or [] if isinstance(s, dict)]
        bad = [s for s in src if s.get("problem")]
        today = datetime.now().date().isoformat()
        if src and len(bad) == len(src) and item.get("err_said") != today:
            s0 = bad[0]
            self.note(f"🗓 {title}: площадки не отдали список — {s0.get('source') or 'источник'}: {str(s0.get('problem'))[:160]}", ttl=60)
            item["err_said"] = today
        log.info("🗓 «%s»: нового нет — сказала программа, без модели", title)
        try:
            self.reminders.update(item.get("id"), {"last_run": datetime.now().isoformat(timespec="seconds"), "last_ok": True,
                                                   "last_error": "", **({"err_said": today} if item.get("err_said") == today else {})})
        except Exception:  # noqa: BLE001
            pass
        return True

    def _run_job(self, item, attempt=0):
        """Выполнить дело (в своём потоке): подождать до 3 минут, пока ассистент свободен (не перебивать разговор
        и будильник), и ответить туда, куда просили; бот не подключён — голосом. Не удалось — повтор через
        JOB_RETRY_MIN; все попытки мимо — уведомление и запись в журнал сбоев. Итог — в самом деле (last_run,
        last_ok, last_error: студия, «Напоминания», и ночной разбор)."""
        end = time.monotonic() + 180
        while time.monotonic() < end and (self.turn is not None or self.state in ("speaking", "thinking") or self.alarm):
            time.sleep(1.0)
        title = MusicMixin.job_name(item)
        if self._eve_done_today(item):
            log.info("🗓 «%s»: итог дня уже подвели при возвращении — второй раз не повторяю", title)
            try:
                self.reminders.update(item.get("id"), {"last_run": datetime.now().isoformat(timespec="seconds"), "last_ok": True, "last_error": ""})
            except Exception:  # noqa: BLE001
                pass
            return
        prompt = self._job_prompt(item)
        if not item.get("brief"):
            d = self._job_direct(item, attempt)
            if d is not None:
                data, raw = d
                if self._job_direct_quiet(item, title, data):
                    return
                # новое есть — модели только пересказать: действие уже выполнено (второй вызов — лишний круг и токены)
                prompt += ("\n\nДействие плагина программа уже выполнила — вызывать его снова не нужно. Его результат: "
                           + (json.dumps(data, ensure_ascii=False) if data else raw)[:6000])
        log.info("🗓 По расписанию: %s%s", title, f" (попытка {attempt + 1})" if attempt else "")
        bot = self._bot_for(item.get("deliver"))
        to_bot = bot is not None and bot.paired()
        res, ev = {}, threading.Event()

        def report(ok, text, watch=None):
            res.update(ok=ok, text=text, watch=watch)
            ev.set()
        if item.get("brief"):                            # утренняя сводка — всегда есть что сказать: голосом сразу
            if to_bot:
                self.ask(prompt, via={"done": lambda _a: None, "speak": False}, raw=True, shown=f"🗓 {title}", report=report)
            else:
                self.ask(prompt, raw=True, shown=f"🗓 {title}", report=report)
        else:                                            # остальное — тихо; итог решаем ниже: «нового нет» — молчим
            self.ask(prompt, via={"done": lambda _a: None, "speak": False, "job": True}, raw=True, shown=f"🗓 {title}", report=report)
        ev.wait(900)
        ok, text = res.get("ok"), res.get("text") or "нет ответа за 15 минут"
        quiet = ""
        if ok and not item.get("brief"):
            # №1388 (08.12): «просил не говорить, если новых писем нет, — всё равно вылазит: „новых нет, последнее было…“».
            # Дело-проверка помнит письма, которые уже видело: нового в списке нет — молчим, что бы ни написала модель
            import job_watch
            quiet, seen = job_watch.verdict(item.get("text"), item.get("seen"), res.get("watch"), item.get("only_new") is True)
            if seen != list(item.get("seen") or []):
                item["seen"] = seen
                try:
                    self.reminders.update(item.get("id"), {"seen": seen})
                except Exception:  # noqa: BLE001
                    pass
        if quiet == "err":
            # ящик не ответил, у остальных нового нет: сказать один раз в сутки (проверяющий 1.1.55 — молча человек не узнал бы,
            # что ящик сломан; каждый час — тот же №1388)
            today = datetime.now().date().isoformat()
            if item.get("err_said") == today:
                quiet = "quiet"
            else:
                quiet = ""
                if self.job_nothing(text):             # модель сказала только «новых нет» — о сбое скажет программа
                    text = job_watch.err_text(res.get("watch")) + " Новых писем в остальных ящиках нет."
                item["err_said"] = today               # отметка — когда сообщение правда уходит (ниже: бот или голос)
                try:
                    self.reminders.update(item.get("id"), {"err_said": today})
                except Exception:  # noqa: BLE001
                    pass
        if quiet and not SUMMARY_JOB_RX.search(item.get("text", "")):
            log.info("🗓 «%s»: в почте ничего нового с прошлой проверки — не беспокою (модель хотела сказать: %s)", title, text[:80])
        elif ok and not item.get("brief") and self.job_nothing(text):
            log.info("🗓 «%s»: нового нет — не беспокою", title)
            if SUMMARY_JOB_RX.search(item.get("text", "")) or item.get("preset") in ("evening", "week"):
                # владелец 11.11: «в 21:00 что-то запустилось — и всё, результат нулевой, непонятно, что это и зачем»:
                # итог молчит (сегодня только привычки) — строкой в виджете, без голоса
                # владелец 15.11: «рассказать нечего — успех; а в Радаре сегодня росли темы — могла бы рассказать»: тогда
                # вместо «нечего» — одна строка о растущей теме (без голоса, как и было)
                tr = getattr(self, "insight", None)
                tr = tr.day_trend() if tr is not None else None
                if tr:
                    self.note(f"🗓 {title}: из дел — ничего нового. В «Радаре» {'новая тема' if tr['status'] == 'new' else 'растёт тема'} "
                              f"«{tr['name']}» — {tr['day']} {__import__('mymusic')._plural(tr['day'], 'материал', 'материала', 'материалов')} за сутки")
                else:
                    self.note(f"🗓 {title}: сегодня, кроме привычных дел, рассказать нечего")
        elif ok and to_bot:
            bot.send(text)                               # только ответ: поручение и заголовок в чат не пишем (29.10)
            self.emit("push", title=f"🗓 {title}", text=text[:300], critical=False)
        elif ok and not item.get("brief"):
            self.emit("heard", text=f"🗓 {title}")
            self.announce(text)                          # в окно и голосом, с сигналом — как напоминание
        if ok and not item.get("brief") and not MusicMixin._week_job(item) and (
                item.get("preset") == "evening" or SUMMARY_JOB_RX.search(str(item.get("text") or ""))):
            self._eve_said = datetime.now().date()       # итог сегодня подведён — «С возвращением» его не повторит
        if ok is None and ev.is_set():
            return                                       # ход перебили (человек заговорил) — не сбой и не повтор
        try:
            self.reminders.update(item.get("id"), {"last_run": datetime.now().isoformat(timespec="seconds"), "last_ok": bool(ok),
                                                   "last_error": "" if ok else text[:200]})
        except Exception:  # noqa: BLE001
            pass
        if ok:
            return
        self.health_problem(f"Дело по расписанию: {text[:200]}", kind="job")
        # модели не хватает окна контекста — настройка, а не случайность: повтор через 5 и 15 минут упадёт так же
        # (отчёт №407, 29.10: 173 неудачи дела за сутки — каждое по три раза)
        # и деньги на ключе сервиса кончились (пакет 30.10: 16 неудач за день у одного дела) — до пополнения тоже
        # и ключ отклонён (пакет 29.11: 115 неудач за день у 5 устройств) — повтор через 5 и 15 минут тот же отказ
        from llm import BAD_KEY_TEXT, CTX_TEXT, NO_MONEY_TEXT
        permanent = CTX_TEXT[:40] in text or NO_MONEY_TEXT[:40] in text or BAD_KEY_TEXT[:30] in text
        if attempt < len(self.JOB_RETRY_MIN) and not permanent:
            log.info("🗓 «%s» не удалось (%s) — повторю через %d мин", title, text[:120], self.JOB_RETRY_MIN[attempt])
            if not self.stopping.wait(self.JOB_RETRY_MIN[attempt] * 60 * float(os.environ.get("DEWIAR_JOB_RETRY_SCALE", "1"))):
                self._run_job(item, attempt + 1)
            return
        msg = f"Не получилось выполнить «{title}»: {text[:200]}. Попробую в следующий раз по расписанию."
        if to_bot:
            bot.send(f"⚠ {msg}")
        self.emit("push", title="⚠ Дело по расписанию не выполнено", text=msg[:300], critical=True)

    # ---------- музыка: свой список радиостанций, без модели ----------

    def _music_service(self):
        """Где включать музыку: выбор в «Руках»; «сам выберу» — в Яндекс Музыке, если её открывали за последние полчаса."""
        sv = self.s.get("music", "service") or "auto"
        if sv in ("radio", "yandex", "youtube"):
            return sv
        name, at = getattr(self, "_music_app", ("", 0.0))
        return name if name and time.monotonic() - at < 1800 else "radio"

    def _player_cmd(self, act, text):
        """Кнопки открытого плеера (Яндекс Музыка, браузер): «играй», «пауза», «следующий трек» — без модели и без кликов."""
        import tools as _tools
        try:
            msg = _tools.t_media({"action": act}, self.toolbox.hooks)
        except _tools.ToolError as e:
            msg = str(e)[:1].upper() + str(e)[1:]
        msg = self._g(msg)
        log.info("🎛 %s → %s", text, msg)
        self.emit("heard", text=text)
        self.emit("answer", text=msg + ".", done=True)          # без голоса — музыку и так слышно
        self.history += [{"role": "user", "content": text, "t": time.time()}, {"role": "assistant", "content": msg + ".", "who": self.s.get("persona")}]
        self.set_state("idle")
        return True

    def _musical(self, query):
        """Похож ли запрос на музыку: жанр или настроение (music.SYN, GENRE_EN), станция из списка, слова «песня, трек,
        альбом, группа…»."""
        from music import GENRE_EN, SYN
        q = query.lower().replace("ё", "е")
        if re.search(r"\b(?:песн|трек|альбом|групп|исполнител|плейлист|музык|радио|станци|волн|саундтрек|хит)", q):
            return True
        words = re.findall(r"[а-яa-z0-9]+", q)
        if any(w.startswith(k) for w in words for k in list(SYN) + list(GENRE_EN)):
            return True
        try:
            return bool(self.music.match(query))
        except Exception:  # noqa: BLE001
            return False

    def _yandex_cmd(self, query, text):
        """Открыть поиск в Яндекс Музыке (приложение или сайт) и ответить без модели. Пустой query — просто открыть.
        Из запроса убираются лишние слова, а «электронную музыку» превращаем в «электронная музыка» — как жанр."""
        import tools as _tools
        words = query.split()
        q = " ".join(re.sub(r"(\w{3,})ую$", r"\1ая", w) for w in words       # «электронную» → «электронная»
                     if w not in ("музыку", "музыка", "музычку", "мне", "пожалуйста", "что-нибудь", "какую-нибудь", "*"))
        if q and any(w.startswith("музык") for w in words) and re.search(r"ая$", q):
            q += " музыка"
        _tools.t_yandex_music({"query": q}, self.toolbox.hooks)
        app = _tools.yandex_music_installed()
        msg = (f"Открываю в Яндекс Музыке: «{q}». Нажмите на трек — или скажите «играй»." if q else
               "Открываю Яндекс Музыку." if app else "Открываю Яндекс Музыку на сайте.")
        self._say_quick(msg, text)
        return True

    # ---------- свои радиостанции (№359, 27.10: «Где можно добавлять потоки радио? В моём случае — радио нашего города»;
    # «включи радио Железо-ФМ https://…» и файл fefm.m3u играли не то) ----------
    _URL_RX = re.compile(r"https?://[^\s<>\"'«»]+")
    _NAME_DROP = re.compile(r"(?<![\w-])(?:включи(?:те)?|поставь(?:те)?|запусти(?:те)?|играй|сыграй|послушаем|послушать|давай|"
                            r"добавь|запомни|сохрани|пожалуйста|радио|радиостанци\w*|станци\w*|поток\w*|эфир|с|из|по|файла|файл|"
                            r"ссылк\w*|эту|это|этот|мне|лира|вот|как|под\s+названием|называется|назови|её|ее|его)(?![\w-])", re.I)

    def radio_custom_save(self, name, url, logo="", tags=""):
        """Своя станция (и ♥ на вкладке «Радио»): та же ссылка или то же название — заменить, новые — сверху (до 30)."""
        name = re.sub(r"\s+", " ", str(name or "")).strip(" .,:;—–-")[:80]
        url = str(url or "").strip()
        if not url.startswith(("http://", "https://")):
            raise ValueError("нужна ссылка на поток: http://… или https://…")
        if not name:
            name = re.sub(r"^www\.|^online\.|^stream\.|^radio\.", "", re.sub(r"^https?://", "", url).split("/")[0].split(":")[0]).split(".")[0] or "Своя станция"
        cur = [x for x in (self.s.get("radio_custom") or []) if isinstance(x, dict)
               and x.get("url") != url and str(x.get("name", "")).lower() != name.lower()]
        st = {"name": name, "url": url}
        logo, tags = str(logo or "").strip(), re.sub(r"\s+", " ", str(tags or "")).strip()[:80]
        if logo.startswith(("http://", "https://")):
            st["logo"] = logo[:400]
        if tags:
            st["tags"] = tags
        self.s.update({"radio_custom": [st] + cur[:29]})
        return st

    # ---------- вкладка «Радио» в студии (0.64; владелец 28.10: «может ещё радио добавить или как-то совместить»):
    # мои станции (♥ и свои по ссылке), популярные из нашего списка, жанры и поиск по каталогу radio-browser ----------
    def _rd_row(self, s, mine):
        url = s.get("url", "")
        return {"name": s.get("name", ""), "url": url, "tags": " ".join(str(s.get("tags") or "").replace(",", " ").split()[:4]),
                "logo": s.get("logo") or self.radio_logos.get(s.get("name", "")), "fav": url in mine,
                "dead": self.radio_health.dead(url), "country": s.get("country", "")}

    def _rd_now(self):
        st = self.radio.station or self.radio.paused or {}
        return "" if st.get("_mine") else st.get("url", "")

    def radio_home(self):
        own = [x for x in (self.s.get("radio_custom") or []) if isinstance(x, dict) and x.get("url")]
        mine = {x["url"] for x in own}
        base = self.music.data()["stations"]
        self.radio_logos.fill_async([x["name"] for x in base], lambda: self.emit("radio_logos"))
        return {"mine": [self._rd_row(x, mine) for x in own], "top": [self._rd_row(x, mine) for x in base if x["url"] not in mine],
                "genres": self.music.genres(), "now": self._rd_now(), "paused": bool(self.radio.paused and not self.radio.playing)}

    def radio_find(self, q, limit=30):
        """Поиск по каталогу: без повторов (одна станция в каталоге бывает много раз), рабочие ссылки."""
        from radio import RadioError, search
        q = str(q or "").strip()[:80]
        if not q:
            return []
        try:
            rows = search(q, limit=limit + 20)
        except RadioError as e:
            raise ValueError("каталог радиостанций сейчас не отвечает — проверьте интернет") from e
        mine = {x.get("url") for x in (self.s.get("radio_custom") or []) if isinstance(x, dict)}
        seen, out = set(), []
        for x in rows:
            k = re.sub(r"\W+", "", x["name"].lower())
            if not x["name"] or k in seen or not str(x["url"]).startswith(("http://", "https://")):
                continue
            seen.add(k)
            out.append(self._rd_row(x, mine))
        return out[:limit]

    def radio_play_one(self, a):
        """Плитка на вкладке «Радио»: станция из нашего списка или своя — как голосом (молчит — подскажем); из каталога —
        именно она, без подмены другой."""
        url = str(a.get("url") or "").strip()
        if not url.startswith(("http://", "https://")):
            raise ValueError("нужна ссылка на поток")
        known = next((x for x in self.music.stations() if x["url"] == url), None)
        st = dict(known) if known else {"name": str(a.get("name") or "Радио")[:80], "url": url,
                                         "tags": str(a.get("tags") or "")[:80], "_cat": True}
        st["logo"] = st.get("logo") or str(a.get("logo") or "") or self.radio_logos.get(st["name"])
        self._play_station([st], "", "Включаю «{}».")
        return True

    def _radio_url_cmd(self, text):
        """Ссылка на поток или плейлист .m3u/.pls во вложении + «включи / запомни» -> играет и запоминает своей станцией."""
        body, _, att = (text or "").partition("\n\nВложения:")
        low = body.lower()
        title, urls = "", []
        if att and re.search(r"#EXTM3U|\[playlist\]|#EXTINF|^File1=", att, re.I | re.M):
            m = re.search(r"#EXTINF:[^,\n]*,([^\n]+)", att) or re.search(r"^Title1=(.+)$", att, re.M)
            title = m.group(1).strip() if m else ""
            urls = [u for u in self._URL_RX.findall(att) if not re.search(r"\.(?:png|jpe?g|gif|webp)$", u, re.I)]
        else:
            urls = self._URL_RX.findall(body)
        if not urls:
            return False
        play = re.search(r"включи|поставь|запусти|играй|сыграй|послуша|давай", low)
        keep = re.search(r"добав|запомни|сохрани", low)
        if not (play or keep) or (not att and not re.search(r"радио|станц|поток|эфир|fm|фм", low + " " + urls[0].lower())):
            return False                                   # просто ссылка в разговоре — решит модель
        url = urls[0].rstrip(".,;)»")
        name = title or " ".join(self._NAME_DROP.sub(" ", self._URL_RX.sub(" ", body)).split()).strip(" .,:;—–-«»\"")
        st = self.radio_custom_save(name, url)
        log.info("📻 Своя станция «%s» — %s", st["name"], url)
        self.emit("radio", **self.radio.status())
        if not play:
            self._say_quick(f"Запомнил станцию «{st['name']}». Включить — «включи {st['name']}».", text)
            return True
        st = dict(st, tags="своя", own=True)
        n = st["name"].replace("{", "(").replace("}", ")")
        self._play_station([st], text, "Включаю «{}». Запомнил — дальше просто скажите «включи " + n + "».")
        return True

    def _music_cmd(self, text):
        """«Включи музыку» → спросим жанр; «поставь джаз», «что-нибудь спокойное», «дальше», «выключи музыку».
        «Играй», «пауза», «следующий трек» — кнопки открытого плеера; «… в Яндекс Музыке» — там."""
        from music import control, genre_tag, parse
        try:
            if self._radio_url_cmd(text):                  # своя станция по ссылке или файлу .m3u (№359)
                return True
        except ValueError as e:
            self._say_quick(str(e)[:1].upper() + str(e)[1:] + ".", text)
            return True
        try:
            if self._mine_cmd(text):                       # своя папка с музыкой: «поставь мою музыку», «что играет»
                return True
        except Exception as e:  # noqa: BLE001
            log.info("Моя музыка: %s", e)
        act = control(text)
        if act == "play" and self.radio.playing and not self.radio.sounding and time.monotonic() - self.radio.last_at > 8:
            last = self.radio.station or self.radio.last         # «играет», а звука нет — станция зависла: включаем заново
            log.info("📻 «%s» — радио молчит (звук не приходит), перезапускаю", text)
            self.radio.stop()
            if last:
                rest = [x for x in self.music.stations() if x["url"] != last.get("url")]
                self._play_station([last] + rest[:3], text, "Радио молчало — включаю заново: «{}».")
                return True
        if act == "play" and self.radio.playing:          # «играй», а радио уже играет — скажем что и как громко
            st, v = self.radio.station or {}, round(self.radio.volume * 100)
            msg = f"Уже играет «{st.get('name', 'радио')}»" + (f", но тихо — громкость радио {v}%. Скажите «громче»." if v <= 20
                                                                else f", громкость радио {v}%.")
            log.info("📻 %s → %s", text, msg)
            self._say_quick(msg, text)
            return True
        if act and not (self.radio.playing or self.radio.paused):
            import tools as _tools
            explicit = re.search(r"нажми|жми|кнопк|play|плей|трек|песн|воспроизвед|проигрыв|пауз", text.lower())
            # №1156 (28.11): прямая голосовая команда — по тем же правам, что и у модели: «Кнопки плеера» выключены — не жмём
            if (explicit or (_tools.media_players() or 0) > 0 or self._music_service() == "yandex") and self.toolbox.policy("media_control")[0]:
                return self._player_cmd(act, text)
            if act == "play":                             # ни радио, ни открытого плеера: снова последняя станция
                last = self.radio.last
                if last:
                    tags = set(last.get("tags", "").split())
                    rest = [x for x in self.music.stations() if x["url"] != last.get("url")]
                    rest.sort(key=lambda x: not (tags & set(x["tags"].split())))
                    log.info("📻 «%s» — плеера нет, включаю последнюю станцию «%s»", text, last.get("name"))
                    self._play_station([last] + rest[:3], text, "Включаю «{}».")
                    return True
                g = self.music.genres()[:6]                # ничего ещё не играло — спросим, что включить
                self._music_asked = time.monotonic() + 45
                self._say_quick("Что включить? Например: " + ", ".join(g) + " — или скажите название станции.", text)
                return True
        asked = time.monotonic() < self._music_asked
        failed_recently = time.monotonic() - getattr(self, "_music_failed", -1e9) < 120     # «другую» после неудачи — тоже про радио
        c = parse(text, active=self.radio.playing or bool(self.radio.paused) or failed_recently, asked=asked)
        if not c:
            return False
        op = c["op"]
        if op == "app":
            return self._yandex_cmd("", text)
        if op == "play" and c.get("strict") and not c.get("service") and re.match(r"^\W*(?:\w+\W+)?(?:давай|хочу|можно)\b", text.lower()) \
                and not self._musical(c.get("query") or ""):
            # №341 (пакет 27.10): «Лира, давай заполним расписание преподавателя» ушло поиском в Яндекс Музыку, «можно
            # вопрос» и «хочу узнать курс доллара» — тоже «играть». «Давай / хочу / можно» без музыки в запросе — не про
            # музыку: решит модель
            return False
        if op == "play" and not self.radio.playing and (c.get("service") or self._music_service()) in ("yandex", "youtube"):
            sv = c.get("service") or self._music_service()
            if sv == "yandex" and (c.get("service") or not re.search(r"радио|станци|волн", text.lower())):   # №341: «включи радио» — радио
                return self._yandex_cmd(c["query"], text)
            if not c["strict"] and not re.search(r"радио|станц|волн", text.lower()):
                import tools as _tools
                q = " ".join(w for w in c["query"].split() if w not in ("музыку", "музыка", "музычку"))
                _tools.t_play_music({"query": q}, self.toolbox.hooks)
                self._say_quick(f"Открываю YouTube Music{': «' + q + '»' if q else ''}.", text)
                return True
        if op == "ask" and self._music_service() == "yandex" and not re.search(r"радио|станци|волн", text.lower()):
            return self._yandex_cmd("", text)
        q = c.get("query") or ""
        # 02.12 (владелец: «снова прошу включить музыку — опять спрашивает какую»): уже спросили, а человек повторил
        # «включи музыку» — значит, всё равно какую: играем последнюю станцию (нет — первую из списка), а не спрашиваем снова
        if op == "ask" and asked or op == "ask" and re.search(r"(?<![а-яё])(?:любую|какую-?нибудь|какую-?то)\s+музык", text.lower()) or \
                op == "play" and not c.get("strict") and re.search(r"люб|нибудь|(?<![а-яё])что-то|какую-то", q.lower()) and not re.sub(
                r"(?<![а-яё])(?:любую|любой|любое|какую|какой|что|нибудь|то|музыку|музыка|музычку|мне|пожалуйста|уже|ну)(?![а-яё])|\W", "", q.lower()):
            # №944 (21.11): «включи любую музыку» уходило модели; у человека окно контекста мало, действий нет — и она
            # «включила радио» словами, а было тихо. «Любую» — это к нам: последняя станция, а нет — первые из списка
            last = self.radio.last
            sts = self.music.stations()
            pick = ([last] if last else []) + [x for x in sts if not last or x["url"] != last.get("url")]
            if pick:
                log.info("📻 «%s» — любая музыка: «%s»", text, pick[0].get("name"))
                self._music_asked = 0.0
                self._play_station(pick[:4], text, "Включаю «{}».")
                return True
        if op == "stop":
            if not (self.radio.playing or self.radio.paused):
                return False                              # играет что-то другое (браузер, плеер) — решит модель
            self.radio.stop()
            self.radio.paused = None
            self._say_quick("Выключил музыку.", text)
            self.emit("radio", **self.radio.status())
            return True
        if op == "ask":
            g = self.music.genres()[:6]
            self._music_asked = time.monotonic() + 45
            self._say_quick("Какую музыку включить? Например: " + ", ".join(g) + " — или скажите название станции.", text)
            return True
        if op == "prev":
            # «назад» — станция, что играла до этой (запоминаем при «дальше»); раньше ничего не было — предыдущая по списку
            cur = self.radio.station or self.radio.paused or self.radio.last
            back = getattr(self, "_rd_back", None) or []
            prv = back.pop() if back else None
            if not prv:
                st = self.music.stations()
                urls = [x["url"] for x in st]
                if not st or not cur or cur.get("url") not in urls:
                    self._say_quick("Назад некуда — эта станция первая.", text)
                    return True
                prv = st[(urls.index(cur["url"]) - 1) % len(st)]
            self._rd_fwd = cur
            self._play_station([prv], text, "Возвращаю: «{}».")
            return True
        if op == "next":
            cur = self.radio.station or self.radio.paused or self.radio.last
            nxt = self.music.next_after(cur)
            if not nxt:
                return False
            if cur:                                       # для «назад» (до 10 станций)
                self._rd_back = (getattr(self, "_rd_back", None) or [])[-9:] + [cur]
            tags = set((cur or {}).get("tags", "").split())
            rest = [x for x in self.music.stations() if x["url"] not in (nxt["url"], (cur or {}).get("url"))]
            rest.sort(key=lambda x: not (tags & set(x["tags"].split())))        # сначала тот же жанр
            self._play_station([nxt] + rest[:3], text, "Переключаю: «{}».")
            return True
        q = c["query"]
        if re.search(r"ютуб|youtube|spotify|спотиф|яндекс|\bвк\b|вконтакт|песн|трек|клип|альбом|видео|фильм|сериал", q):
            return False                                  # конкретная песня или сервис — это к модели (YouTube и т. п.)
        found = self.music.match(q)
        tag = "" if c["strict"] else genre_tag(q)
        if not found:
            if c["strict"] or not (re.search(r"радио|станц|волн|\bфм\b|\bfm\b", text.lower()) or tag):
                return False
            try:                                          # «включи радио Европа плюс», «включи электронную музыку» — каталог
                from radio import pick, search
                by_tag = bool(tag and not re.search(r"радио|станц|волн|\bфм\b|\bfm\b", text.lower()))
                found = search(tag, as_tag=True) if by_tag else search(q)
                best = found[0] if by_tag and found else pick(found, q)
                found = [best] + [x for x in found if x is not best] if best else []
            except Exception as e:  # noqa: BLE001
                log.info("Радио: каталог недоступен: %s", e)
                found = []
            if not found:
                if re.search(r"радио|станц|волн|\bфм\b|\bfm\b", text.lower()) and q.strip():
                    # №359: не нашли — так и сказать и подсказать, как добавить свою, а не включать что попало
                    self._say_quick(f"Не нашёл станцию «{q.strip()}». Пришлите ссылку на поток или файл .m3u — включу и "
                                    "запомню. Свои станции — ещё в студии: «Музыка» → «Свои радиостанции».", text)
                    return True
                return False
        self._music_asked = 0.0
        self._play_station(found[:4], text, "Включаю «{}».")
        return True

    def _home_cmd(self, text, via=None):
        """Умный дом без модели: «включи свет в спальне», «весь свет на 30 процентов», «кондиционер на 22»,
        «запусти сценарий Спокойной ночи». Только если такое устройство (или сценарий) правда есть. Дома — Яндекс
        и Home Assistant (self.homes): команда идёт туда, где устройство нашлось точнее."""
        if not self.homes.connected():
            return False
        from smarthome import HomeError, parse
        c = parse(text)
        if not c:
            return False
        try:
            info = self.homes.info()
            if c["op"] == "read":
                # «какая температура в спальне» (отчёт №362): показание датчика, без модели. Ни комнаты, ни устройства
                # с таким словом — это не про дом («температура в Москве» — погода), отдаём дальше.
                from smarthome import PROPS, prop_text
                found, vals = self.homes.readings(c["target"], c["what"], info)
                if not found:
                    return False
                place = c["target"][:1].upper() + c["target"][1:]
                if vals:
                    v = vals[0]
                    msg = f"{place} {prop_text(v, with_name=c['what'] != 'temperature')}."
                    if v.get("updated") and time.time() - float(v["updated"]) > 3 * 3600:
                        msg += f" Это данные от {time.strftime('%d.%m %H:%M', time.localtime(float(v['updated'])))} — датчик давно не присылал новых."
                else:
                    msg = (f"{place} нет датчика, который знает {PROPS.get(c['what'], ('это',))[0]}"
                           " — в умном доме я его не вижу.").replace("знает температура", "знает температуру")
            elif c["op"] == "scenario":
                sc = self.homes.scenario(c["target"], info)
                if not sc:
                    return False
                self.homes.run_scenario(sc)
                msg = f"Запустил сценарий «{sc['name']}»."
            else:
                devs = self.homes.match(c["target"], info)
                if not devs:
                    return False
                n = self.homes.act(devs, c["op"], c.get("value"))
                rooms = sorted({d.get("room_name") for d in devs if d.get("room_name")})
                what = (devs[0]["name"] if len(devs) == 1 else
                        ("свет" if all(str(d.get("type", "")).startswith("devices.types.light") for d in devs) else f"{len(devs)} устройства"))
                where = f" ({', '.join(rooms)})" if rooms and len(devs) > 1 else ""
                verb = {"on": "Включил", "off": "Выключил", "brighter": "Сделал ярче", "dimmer": "Приглушил",
                        "warm": "Сделал теплее" if (c.get("value") or 0) < 0 else "Сделал холоднее"}.get(c["op"])
                if c["op"] == "brightness":
                    msg = f"{what[:1].upper() + what[1:]}{where} — яркость {c['value']}%."
                elif c["op"] == "temperature":
                    msg = f"{what[:1].upper() + what[1:]} — {c['value']}°."
                else:
                    msg = f"{verb}: {what}{where}." if n == len(devs) else f"{verb}: {what}{where} — ответили {n} из {len(devs)}."
        except HomeError as e:
            msg = f"Умный дом: {e}."
        log.info("🏠 %s → %s", text, msg)
        self._say_quick(msg, text, via)
        return True

    def _vault_cmd(self, text, via=None):
        """Сейф: «запомни пароль от вайфая: кот123», «какой пароль от вайфая?». Безопасность: значение не читается
        вслух, не пишется в журнал и не попадает в историю разговора (а значит — и в модель); на экране ответ помечен
        secret. Из мессенджеров (via: Telegram, MAX) значение НЕ отдаём: переписка хранится у мессенджера и на его
        серверах, телефон с открытым чатом видят другие — только «есть в сейфе, посмотрите на экране компьютера»
        (аудит 19.10, SECURITY.md «Ключи и пароли»). Положить в сейф оттуда можно — с советом удалить сообщение."""
        from vault import parse
        c = parse(text)
        if not c:
            return False
        try:
            if c["op"] == "save":
                self.vault.put(c["name"], c["value"])
                log.info("🔐 В сейф: «%s»", c["name"])
                said = f"{c['name']}: •••"
                msg = f"Положил в сейф: «{c['name']}». Это видно только вам — студия, «Сейф паролей»."
                if via:
                    msg += " Сообщение с паролем осталось в переписке — удалите его там."
                spoken = f"Положил в сейф: {c['name'].lower()}."
            else:
                gen = re.sub(r"[^\wё ]", "", c["name"].lower()).strip() in ("пароль", "пароли", "пин", "пин-код", "пинкод", "коды", "логин")
                x = None if gen else self.vault.find(c["name"])
                said = text
                names = [i["name"] for i in self.vault.list()]
                if x is None and (not gen or not names):
                    return False                         # в сейфе нет — пусть ответит модель (может, это в заметках)
                if x is None:
                    msg = ("В сейфе: " + ", ".join(f"«{n}»" for n in names[:8]) + (" и другие" if len(names) > 8 else "") +
                           ". Какой нужен?") if names else "В сейфе пока пусто. Скажите, например: «запомни пароль от вайфая: …»."
                    spoken = msg
                else:
                    log.info("🔐 Из сейфа: «%s»%s", x["name"], " — в мессенджер не отдаю" if via else "")
                    if via:
                        msg = spoken = (f"🔐 «{x['name']}» есть в сейфе, но в переписку пароли не отправляю — их видно другим и они "
                                        f"хранятся у мессенджера. Посмотрите на экране компьютера: студия → «Сейф паролей».")
                    elif x.get("kind") == "page":           # секретная страница — целиком в студии, не в облачке ответа
                        msg = f"🔐 «{x['name']}» — секретная страница в сейфе. Откройте: студия → «Сейф паролей»."
                        spoken = f"{x['name']} — это страница в сейфе, откройте её в студии."
                    else:
                        msg = f"🔐 {x['name']}: {x['value']}"
                        spoken = f"{x['name']} — на экране."
        except Exception as e:  # noqa: BLE001
            log.warning("Сейф: %s", e)
            msg = spoken = f"Сейф не открылся: {e}"
            said = f"{c['name']}: •••" if c["op"] == "save" else text     # и при ошибке пароль на экран не выводим
        msg, spoken = self._g(msg), self._g(spoken)
        if via:
            via["done"](msg)
            return True
        self.emit("heard", text=said if c["op"] == "save" else text)
        self.emit("answer", text=msg, done=True, secret=True)
        q = queue.Queue()
        q.put(spoken)
        q.put(None)
        with self._turn_lock:
            self._cancel_locked()
            self.turn_n += 1
            turn = Turn(self.turn_n)
            self.turn = turn

        def run():
            self._speak_worker(turn, q)
            with self._turn_lock:
                if self.turn is turn:
                    self.turn = None
                    self.set_state("idle")
        threading.Thread(target=run, daemon=True).start()
        return True

    def _pc_cmd(self, text):
        """«Громче», «тише», «громкость 40», «выключи звук», «выключи компьютер», «отмени выключение» — без модели."""
        from pc import parse
        import tools as _tools
        c = parse(text)
        if not c:
            return False
        if c["op"] == "volume" and c.get("change") and self.radio.playing \
                and self._radio_step(c["change"] > 0, text):
            return True                                        # играет радио — громче/тише само радио, как у колонки
        if c["op"] == "volume":
            if getattr(self, "server", False):             # сервер: своего звука нет — честно и с уточнением
                self._say_quick("Здесь, на сервере, у меня нет звука — делать тише нечего. Что именно сделать тише: "
                                "музыку или звук на телефоне, компьютере?", text)
                return True
            on, _conf = self.toolbox.policy("set_volume")
            if not on:
                return False
            args = {k: v for k, v in c.items() if k != "op"}
            try:
                msg = _tools.t_volume(args, {})
            except Exception as e:  # noqa: BLE001
                log.warning("громкость: %s", e)
                msg = "Не получилось изменить громкость: " + _tools.human_error(e)
            log.info("🔊 %s → %s", text, msg)
            self.emit("heard", text=text)
            self.emit("answer", text=msg + ".", done=True)          # без голоса — громкость слышно и так
            self.set_state("idle")
            return True
        on, _conf = self.toolbox.policy("power")
        if not on:
            return False
        if c["op"] == "power_cancel":
            was = self.power.cancel()
            self.emit("power", cancelled=True)
            self._say_quick("Отменил, компьютер не выключаю." if was else "Выключение и так не запланировано.", text)
            return True
        act = c["action"]

        def go():
            msg = self.power.schedule(act, on_error=lambda m: self.note(m))
            self.emit("power", action=act, seconds=60 if act in ("shutdown", "reboot", "logout") else 0)
            log.info("⏻ %s → %s", text, act)
            return msg
        if not _conf:
            self._say_quick(go(), text)
            return True
        # №1155 (28.11): в «Умениях» у питания включено «спрашивать» — и голосовая команда спрашивает, как и модель.
        # Отмену выключения — без вопроса (выше)
        what = {"shutdown": "Выключить компьютер", "reboot": "Перезагрузить компьютер", "logout": "Выйти из системы",
                "sleep": "Отправить компьютер в сон", "hibernate": "Отправить компьютер в сон", "lock": "Заблокировать экран"}.get(act, "Выполнить: " + act)
        self.emit("heard", text=text)
        self.set_state("idle")

        def run():
            ok = self.confirm(what + "?", timeout=60)
            if not ok:
                self.announce("Хорошо, не трогаю." if ok is False else "Ответа нет — ничего не делаю.")
                return
            self.announce(go())
        threading.Thread(target=run, name="power-ask", daemon=True).start()
        return True

    def _obsidian_index_info(self):
        """Данные для оглавления DEWIAR.md в хранилище Obsidian: имя персонажа и последние 7 дней дневника."""
        from diary import human_date
        titles = (getattr(self, "diary", None) and self.diary.data.get("titles")) or {}
        days = []
        for p in sorted((self.workspace.root / "Дневник").glob("*.md"), reverse=True)[:7]:
            t = titles.get(p.stem) or {}
            try:
                days.append({"day": p.stem, "label": human_date(p.stem), "title": t.get("title", ""), "mood": t.get("mood", "")})
            except ValueError:
                continue
        return {"name": self.persona_name(), "days": days}

    def diary_ask(self, instruction, material):
        """Ночная запись: модель пишет голосом текущего персонажа (его подсказка и «Обо мне»), без инструментов."""
        prof = self.aux_llm() if hasattr(self, "aux_llm") else self.s.active_llm()      # №1576; день — со всеми персонажами: чужому облаку его не отдаём
        if not prof:
            raise ValueError("нет модели — подключите её в «Мозге»")
        return "".join(stream_chat(dict(prof, max_tokens=1600), self._system(False),
                                   [{"role": "user", "content": instruction + "\n\n---\n\n" + material}]))

    def _diary_loop(self):
        """Фоновый поток: ночью (после diary.hour, по умолчанию 3:00) — или утром, как только компьютер проснулся, —
        запись о прожитом дне; раз в неделю по дневнику обновляется «душа» персонажа. Пишем, только когда
        с ассистентом не говорили 10 минут. Проверка — раз в 10 минут; первая — через 90 с после запуска
        (DEWIAR_DIARY_WAIT — для проверок; при вводе из wav-файла, т. е. в тестах, цикл фактически не работает)."""
        first = float(os.environ.get("DEWIAR_DIARY_WAIT") or (90 if not self.wav_input else 3600 * 24))
        if self.stopping.wait(first):
            return
        try:
            self.diary.log.prune()
        except Exception:  # noqa: BLE001
            pass
        # №289, №309 (пакет 27.10): проверка шла раз в 90 с (min(600, first)), а неудачная запись (нет заряда, сетевая папка)
        # тут же повторялась — модель звали каждые полторы минуты часами. Теперь раз в 10 минут, после сбоя — через 30
        step = float(os.environ.get("DEWIAR_DIARY_WAIT") or 600)
        while not self.stopping.is_set():
            failed = False
            try:
                on = self.s.get("diary", "night")
                quiet = self.turn is None and (not self.last_turn_time or time.monotonic() - self.last_turn_time > 600)
                hour = self.s.get("diary", "hour")
                day = self.diary.pending(hour=3 if hour in (None, "") else int(hour)) if on is not False and quiet else None
                if day and self.s.active_llm():
                    got = self.diary.write(day)
                    if got:
                        self.emit("diary", **got)
                        name = self.persona_name()
                        if self.soul.due(name) and self.soul.update(name):     # раз в неделю — и душа по дневнику
                            self.emit("soul", name=name)
            except Exception as e:  # noqa: BLE001
                failed = True
                log.warning("🌙 дневник: ночная запись не получилась: %s", e)
            try:                                         # «Заботливая память», живее: о чём уместно спросить (care_live.py)
                if quiet:
                    self.care_think()
            except Exception as e:  # noqa: BLE001
                log.info("💛 заботливая память: подумаю позже — %s", str(e)[:120])
            try:                                         # ночной обход — в то же тихое время (night.py)
                hour = self.s.get("diary", "hour")
                if quiet and self.night.due(hour=3 if hour in (None, "") else int(hour)):
                    got = self.night.run()
                    self.emit("night", **{k: got[k] for k in ("day", "note", "path", "repaired", "left")})
            except Exception as e:  # noqa: BLE001
                failed = True
                log.warning("🌙 ночной обход не получился: %s", e)
            if self.stopping.wait(step * 3 if failed and not os.environ.get("DEWIAR_DIARY_WAIT") else step):
                return

    # ---------- «сам замечает и сам начинает»: вернулись к компьютеру — коротко о главном ----------

    def _welcome_loop(self):
        """Фоновый поток: раз в 5 с — сколько не трогали мышь и клавиатуру (presence.idle_seconds). Отошли дольше
        welcome.away_min минут и вернулись — _welcome_back. При вводе из wav-файла (тесты) не работает."""
        if self.wav_input or self.stopping.wait(30):
            return
        import presence
        self._away = presence.Away()
        slept, woke = presence.slept_total(), False
        while not self.stopping.is_set():
            try:
                now_, slept = presence.slept_total() - slept, presence.slept_total()
                woke = woke or now_ > 20                  # компьютер спал (№1591): эхоподавление после сна не работало
                if woke and self.state == "idle" and self.turn is None and getattr(self, "hold", None) is None and not self.alarm \
                        and not getattr(getattr(self, "recorder", None), "active", False):
                    # заняты (диктофон, будильник, разговор) или обновляли только что — попробуем на следующем тике
                    woke = bool(self.status.get("aec_real")) and not self._aec_reload("Компьютер проснулся", wait=5.0)
                self._away.away_after = max(5, int(self.s.get("welcome", "away_min") or 20)) * 60
                idle = presence.idle_seconds()
                gone = self._away.feed(idle)
                if gone:
                    self._welcome_back(gone)
                self._auto_update_tick(idle)
                self._listen_watchdog()
            except Exception as e:  # noqa: BLE001
                log.debug("приветствие: %s", e)
            if self.stopping.wait(5):
                return

    def _auto_update_tick(self, idle):
        """Раз в минуту: скачанное обновление поставить самим, пока человека нет (updater.auto_due) — событие update_auto
        виджету (ставит он: установщик и перезапуск — в сеансе рабочего стола). Одна версия — одно событие за запуск."""
        import time as _t
        if _t.monotonic() - float(getattr(self, "_auto_upd_t", 0) or 0) < 60:
            return False
        self._auto_upd_t = _t.monotonic()
        up = getattr(self, "updater", None)
        a = getattr(up, "available", None) if up else None
        if not a or getattr(self, "_auto_upd_ver", "") == a.get("version"):
            return False
        try:
            running = any(t.get("status") == "running" for t in self.tasks.list())
        except Exception:  # noqa: BLE001
            running = False
        import updater as U
        busy = bool(self.turn is not None or self.alarm or self.meeting)
        if not U.auto_due(self.s, a, idle, self.state, busy, running):
            return False
        self._auto_upd_ver = a.get("version")
        log.info("⬆ Обновление %s — вас нет %d мин: ставлю сама", a.get("version"), int((idle or 0) // 60))
        self.emit("update_auto", version=a.get("version"), path=a.get("path"))
        d = getattr(up, "dir", None)
        if d is not None and U.nowin(d.parent):         # №1349: окон нет — ставит интерфейс по файлу-просьбе
            U.want_install(d.parent, a)
        return True

    def _listen_watchdog(self):
        """Владелец 12.11: после утренней сводки виджет без конца показывал «Я вас слушаю», а микрофон выключен. Окно
        «ваша очередь» закрывает поток слуха (engine_audio), а когда слух не идёт (микрофон выключен и поток закрыт, камера
        держит микрофон) — закрывать было некому. Раз в 5 с: «слушаю», окно истекло, слух 3 с не обрабатывал звук — покой."""
        if self.state != "listening" or self.turn is not None or getattr(self, "hold", None) is not None:
            return False
        now = time.monotonic()
        if now < float(getattr(self, "follow_up_until", 0) or 0) + 3 or now - float(getattr(self, "_listen_live", 0) or 0) < 3:
            return False
        log.info("🎤 «Слушаю», а слух не идёт (микрофон выключен или поток закрыт) — окно истекло, возвращаюсь в покой")
        self.follow_up_until = 0.0
        self._mute_pass = False
        self.set_state("idle")
        return True

    def _upcoming(self, hours=2):
        """Дела и встречи сегодня в ближайшие hours часов -> [("HH:MM", что)]."""
        now = datetime.now()
        items = self.calendar_month(now.year, now.month)["days"].get(now.date().isoformat(), [])
        lo, hi = f"{now:%H:%M}", f"{now + timedelta(hours=hours):%H:%M}" if (now + timedelta(hours=hours)).date() == now.date() else "23:59"
        # привычки (каждый день, по будням, отмечаемые изо дня в день) — не новость при возвращении (владелец 01.12: «Привет,
        # Миша. Скоро обед, не забудь взять карту» — «Скоро» шло мимо фильтра привычек)
        habit = self._habit_pred() if hasattr(self, "_habit_pred") else (lambda t, r="": False)
        out = [(x["time"], x["title"]) for x in items if x.get("type") in ("reminder", "event") and x.get("time")
               and lo <= x["time"] <= hi and not x.get("done") and not (x.get("type") == "reminder" and habit(x.get("title"), x.get("id")))]
        return sorted(out)

    def _eve_job_pending(self, now=None):
        """Сегодня ещё будет (или опоздал и выполнится) «Итог дня» по расписанию: дело-итог (не недели), не на паузе, сегодня
        не выполнялось, время — уже прошло или в ближайшие 3 часа."""
        now = now or datetime.now()
        try:
            items = list(self.reminders.items)
        except Exception:  # noqa: BLE001
            return False
        for x in items:
            if x.get("kind") != "job" or x.get("paused") or x.get("brief") or MusicMixin._week_job(x):
                continue
            if not (x.get("preset") == "evening" or SUMMARY_JOB_RX.search(str(x.get("text") or ""))):
                continue
            if str(x.get("last_run") or "")[:10] == now.date().isoformat():
                continue
            try:
                at = datetime.fromisoformat(str(x.get("at") or ""))
            except ValueError:
                continue
            if at.date() == now.date() and at <= now + timedelta(hours=3):
                return True
        return False

    def _eve_done_today(self, item):
        """Дело — «Итог дня», а итог сегодня уже подвели при возвращении — второй раз не подводим (20.11)."""
        if item.get("brief") or MusicMixin._week_job(item):
            return False
        if not (item.get("preset") == "evening" or SUMMARY_JOB_RX.search(str(item.get("text") or ""))):
            return False
        return getattr(self, "_eve_said", None) == datetime.now().date()

    def _welcome_back(self, gone, wait=3.0):
        """Человек вернулся после gone секунд. Молчим, если: выключено, микрофон выключен, созвон, звенит будильник,
        идёт разговор, виджет спрятали и с тех пор не звали, нет модели. Иначе — presence.plan решает, есть ли что
        сказать, и модель говорит это голосом персонажа (1–4 фразы). -> True, если заговорили."""
        import presence
        if self.s.get("welcome", "on") is False or self.muted or self.meeting or self.alarm or self._intro_running:
            return False
        if self.stopping.wait(wait):                     # дать человеку сесть; заговорил сам — не перебиваем
            return False
        if self.turn is not None or self.state not in ("idle", "listening") or not self.s.active_llm():
            return False
        if getattr(self, "_tray_at", 0) > (self.last_turn_time or 0):
            return False                                 # «спрячься» — значит, просили не мешать
        try:                                             # 1.0.36 «одна Лира»: говорили на телефоне или другом компьютере —
            other = self.others_act()                    # отлучка — с того разговора, а не «не было 18 часов»
        except Exception:  # noqa: BLE001
            other = 0
        if other and 0 <= time.time() - other < gone:
            log.info("👋 здесь не было %s, но с Лирой говорили на другом устройстве %s назад", presence._hm(gone), presence._hm(time.time() - other))
            gone = max(0.0, time.time() - other)
        try:
            tasks = self.tasks.list()
        except Exception:  # noqa: BLE001
            tasks = []
        try:
            upcoming = self._upcoming()
        except Exception:  # noqa: BLE001
            upcoming = []
        last = getattr(self, "_welcome_at", None)
        try:
            done = self._done_no_habits(self.done.stats())
        except Exception:  # noqa: BLE001
            done = None
        news_fact = ""
        try:                                             # обновились, а студию с «Что нового» не открывали — скажет сама
            import news as _news
            ui = self.s.get("ui") or {}
            if ui.get("welcome") == "done" and ui.get("news_said") != VERSION and ui.get("news_seen") != VERSION:
                news_fact = _news.say_fact(_news.releases(ui.get("news_seen") or ui.get("news_said") or "", VERSION, "pc", 3))
        except Exception:  # noqa: BLE001
            news_fact = ""
        care_line, care_ids = "", []
        try:                                             # «Заботливая память»: прошло важное событие — спросить, как прошло
            if getattr(self, "care", None) is not None and self.care_on():
                care_line, care_ids = (self.care2.offer(), ["live"]) if self.care_live() else self.care.context()
        except Exception:  # noqa: BLE001
            care_line, care_ids = "", []
        # итог дня — один: впереди (или опоздал и вот-вот выполнится) «Итог дня» по расписанию — при возвращении его не
        # подводим и сводку дня вечером не даём (владелец 20.11: включил компьютер в 21:32 — итог «С возвращением», а через
        # минуту опоздавший «Итог дня» повторил его)
        eve_job = self._eve_job_pending()
        p = presence.plan(gone, datetime.now() - timedelta(seconds=gone), tasks, upcoming, last, dstat=done,
                          eve_said=datetime.now().date() if eve_job else getattr(self, "_eve_said", None),
                          day_brief=not eve_job, news=news_fact, care=care_line)
        if not p:
            log.info("👋 вернулись через %s — сказать нечего, молчим", presence._hm(gone))
            return False
        self._welcome_at = datetime.now()
        if care_ids and care_line and care_line in p["facts"]:
            if self.care_live():
                self._care_try = True                     # спросила ли — решит готовый ответ (care_after)
            else:
                self.care.mark(care_ids)
        if p["kind"] == "eve":
            self._eve_said = self._welcome_at.date()
        ctx = ""
        if p["kind"] == "day":
            try:
                ctx = self._brief_context()
            except Exception:  # noqa: BLE001
                ctx = ""
            try:                                         # курс «Неделя с Лирой»: раз в день — предложить урок
                line = self.course.offer_line() if getattr(self, "course", None) else ""
                if line:
                    p["facts"].append(line)
            except Exception:  # noqa: BLE001
                log.debug("курс: предложение", exc_info=True)
        log.info("👋 вернулись через %s — %s", p["gone"], "сводка дня" if p["kind"] == "day" else "итог дня" if p["kind"] == "eve" else "; ".join(p["facts"]))
        self._greeted_at = time.time()                 # №1354: ответ «я тебя не звал» сразу после — выключить приветствие
        ask_ = presence.prompt(p, ctx)
        self._greet_tail = (ask_.strip(), p["tail"]) if p.get("tail") else None    # №1647: строку об обновлении добавит программа, дословно
        self.ask(ask_, raw=True, shown="👋 С возвращением")
        return True

    def _radio_check_loop(self):
        """Фоновый поток: через 40 с после запуска и затем раз в 6 часов — какие станции списка играют в этой сети
        (результат использует _play_station, чтобы не ждать на молчащих)."""
        if self.stopping.wait(40 if not self.wav_input else 3600 * 24):
            return
        while not self.stopping.is_set():
            try:
                self.radio_health.check_all(self.music.stations())
            except Exception as e:  # noqa: BLE001
                log.debug("проверка станций: %s", e)
            if self.stopping.wait(6 * 3600):
                return

    def _station_renew(self, st, limit=3):
        """Станция списка молчит — она же в каталоге radio-browser (название то же или начинается так же), живые адреса.
        -> [станция с прежним названием и новым url] (пусто — не нашлась или каталог недоступен)."""
        try:
            from radio import search
            name = str(st.get("name") or "").strip()
            low = name.lower().replace("ё", "е")
            known = self.radio_health.alias(st.get("url"))
            out = [known] if known and not self.radio_health.dead(known) else []    # уже находили — первым
            exact, near = [], []
            from concurrent.futures import ThreadPoolExecutor
            ex = ThreadPoolExecutor(max_workers=1)
            try:                                       # каталог не ответил за 4 с — сразу другая станция, не ждём
                rows = ex.submit(search, name, 8).result(timeout=4)
            finally:
                ex.shutdown(wait=False)
            for x in rows or []:
                n = str(x.get("name") or "").lower().replace("ё", "е").strip()
                u = x.get("url") or ""
                if not u or u == st.get("url") or self.radio_health.dead(u):
                    continue
                if n == low:
                    exact.append(u)                    # «Русское Радио» — та же
                elif n.startswith((low + " ", low + ".", low + " (")):
                    near.append(u)                     # «Русское Радио (Москва)» — её же вещание
            urls = list(dict.fromkeys(out + exact + near))[:limit]
            return [dict(st, url=u, _cat=True) for u in urls]
        except Exception as e:  # noqa: BLE001
            log.info("Радио: каталог недоступен: %s", e)
            return []

    def _play_station(self, cands, said, phrase):
        """Сказать «Включаю …» и запустить станцию в фоновом потоке; нет 2 секунд звука за 11 с — следующая из cands.
        Станции, которые в этой сети молчат (фоновая проверка), — в конце: не ждём на них. Свой список кончился —
        пробуем каталог radio-browser; молчат две и больше — диагностика (ffmpeg, сеть) и сообщение пользователю."""
        first0 = cands[0]
        cands = self.radio_health.order(cands)
        renew = None
        if cands[0] is not first0 and not first0.get("own") and not first0.get("_cat"):
            # 15.11 (№739, №741: в списке молчат 6 из 23 — у станций сменились адреса потоков): та же станция по новому
            # адресу из каталога radio-browser — раньше, чем другая станция
            renew = first0
            st = first0
        elif cands[0] is not first0:
            log.info("📻 «%s» сейчас не отвечает (проверка) — сначала «%s»", first0.get("name"), cands[0].get("name"))
            phrase = "«" + first0.get("name", "") + "» сейчас не отвечает — включаю «{}»."
            st = cands[0]
        else:
            st = cands[0]
        self._say_quick(phrase.format(st["name"]), said)

        def run():
            why = ""
            alts = list(cands)
            if renew is not None:
                fresh = self._station_renew(renew)
                if fresh:
                    log.info("📻 «%s»: старый адрес молчит — пробую из каталога: %s", renew["name"], ", ".join(x["url"] for x in fresh))
                    alts = fresh + alts
            first = renew or cands[0]
            tried = set()
            i = -1
            while alts:
                s = alts.pop(0)
                if s["url"] in tried:
                    continue
                tried.add(s["url"])
                i += 1
                try:
                    self.radio.play(s)
                except Exception as e:  # noqa: BLE001
                    log.info("Радио: %s", e)
                    self.note(f"Радио: {e}")
                    return
                gen = self.radio._gen
                from radio import BPS as _B
                end = time.monotonic() + 11.0             # успех — 2 секунды звука подряд (https-поток стартует не сразу)
                while time.monotonic() < end and self.radio.playing and self.radio.got < _B * 2:
                    if self.radio._gen != gen:
                        return
                    time.sleep(0.25)
                if self.radio._gen != gen or self.radio.paused:   # пользователь сказал «стоп»/«пауза» или включил другое
                    return
                if self.radio.playing and self.radio.got >= _B * 2:
                    self.radio_health.mark(s["url"], True)
                    if renew is not None and s.get("_cat") and s.get("name") == renew.get("name"):
                        self.radio_health.alias(renew["url"], s["url"])    # в следующий раз — сразу по новому адресу
                    v = round(self.radio.volume * 100)
                    quiet = f" Громкость радио всего {v}% — скажите «громче»." if v <= 20 else ""
                    if i:
                        self.note(f"«{first['name']}» не ответила — играет «{s['name']}».{quiet}")
                    elif quiet:
                        self.note(quiet.strip())
                    return
                why = self.radio.failed or why
                log.warning("Радио: станция «%s» не играет: %s", s["name"], self.radio.failed or "нет звука")
                if not (self.radio.failed or "").startswith("ffmpeg"):    # сломан ffmpeg — дело не в станции
                    self.radio_health.mark(s["url"], False, self.radio.failed or "нет звука")
                if self.radio.playing:
                    self.radio.stop()
                if not alts and not s.get("_cat") and not s.get("own"):   # свой список молчит — каталог (своя станция по ссылке — без подмены)
                    try:
                        from radio import search
                        q = (first.get("tags") or "").split()[0:1] or [first.get("name", "")]
                        found = [dict(x, _cat=True) for x in (search(first.get("name", "")) or []) + (search(q[0]) or [])]
                        alts = [x for x in found if x["url"] not in tried][:4]
                        if alts:
                            log.info("Радио: пробую каталог — %s", ", ".join(x["name"] for x in alts))
                    except Exception as e:  # noqa: BLE001
                        log.info("Радио: каталог недоступен: %s", e)
            self._music_failed = time.monotonic()
            if first.get("own") and len(tried) == 1:      # своя станция по ссылке молчит — не подменяем её чужой
                self.note(f"«{first['name']}» не играет" + (f" ({why})" if why else "") + ". Проверьте ссылку на поток — "
                          "она открывается в браузере? Поправить или убрать — студия → «Музыка» → «Свои радиостанции».")
                return
            if len(tried) >= 2:                               # молчат все — дело не в станциях: где поломка?
                from eyes import ffmpeg_path
                from radio import diagnose
                where, fix = diagnose(ffmpeg_path(), first["url"])
                log.warning("Радио: проверка — %s; %s", where, fix)
                self.note(f"Радио не играет: {where}. {fix[0].upper() + fix[1:]}.")
                self.announce(f"Радио не играет, и дело не в станциях: {where}. {fix[0].upper() + fix[1:]}.")
                return
            self.note("Радиостанции не отвечают" + (f" ({why})" if why else "") + ". Проверьте интернет или скажите другую станцию.")
        threading.Thread(target=run, name="music", daemon=True).start()
