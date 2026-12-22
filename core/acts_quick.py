"""Действия без модели (часть Engine, чистое ядро 1.0.16): «сколько времени», план дня, «удали задачу», «я позвонил
в банк», звонок и сообщение близким, YouTube, черновик книги, таблица почты, таймеры, заметка или факт сразу
(_capture), ответ одной фразой (_say_quick)."""
from engine_base import *  # noqa: F401,F403 — общие импорты и помощники движка
from acts_base import DRAFT_KINDS, DRAFT_RX
from when import word_day as _word_day



def _list_now(items, new):
    """1.1.64 «Действия возвращают состояние»: после «добавь» — сколько теперь в списке, по файлу (одна строка, как на
    телефоне: 13-notes.js listNow). Пункт в списке один — и так понятно."""
    from outcome import count
    n = len(items or [])
    return f" Теперь там {count(n, 'пункт', 'пункта', 'пунктов')}." if n >= 2 and new else ""

def _day_of_ask(t, now):
    """День в просьбе («завтра», «в пятницу», «12 декабря») -> (дата, (начало, конец)) или None — тем же разбором, что «напомни …»."""
    from when import _day
    try:
        return _day(t, now)
    except Exception:  # noqa: BLE001
        return None


class QuickMixin:
    def _reminder_time_guard(self, asked, args):
        """«Через 20 минут / через полчаса / через 2 часа» — время считаем сами от часов компьютера, а не берём у модели:
        модель могла посчитать от старого времени из разговора (16.10: «сколько времени» — «14:17» в 15:57). Остальное
        (when словами) и так разбирает when.parse по настоящим часам. -> аргументы (исправленные или те же)."""
        said = asked.split("\n\nВложения:", 1)[0]
        if not re.search(r"(?<![а-яё])через\s+(?:\S+\s+){0,3}?(?:секунд|минут|час|полчаса|полтора)", said, re.I) or re.search(r"кажд", said, re.I):
            return args
        from when import parse
        r = parse(said) or parse("напомни " + said)
        if not r or r.get("repeat") or not r.get("at"):
            return args
        mine = r["at"]
        theirs = None
        try:
            from tools import _when
            theirs = _when(args)[0]
        except Exception:  # noqa: BLE001
            pass
        if theirs is not None and abs((theirs - mine).total_seconds()) <= 90:
            return args
        log.warning("🕒 Напоминание: модель поставила %s, а «%s» — это %s; ставлю по часам",
                    theirs and f"{theirs:%d.%m %H:%M}", said[:60], f"{mine:%d.%m %H:%M}")
        out = {k: v for k, v in args.items() if k not in ("when", "in_minutes", "at")}
        out["at"] = f"{mine:%Y-%m-%d %H:%M}"
        return out

    def _clock_cmd(self, text, via=None):
        """«Сколько времени?», «который час?», «какое сегодня число?» — по часам компьютера, без модели (16.10: модель
        ответила «14:17», когда было 15:57 — повторила время из своего прошлого ответа в разговоре). На телефоне — quick()."""
        from engine_base import MONTHS, WEEKDAYS
        t = re.sub(r"[?!.,]+", " ", (text or "").lower().replace("ё", "е"))
        t = re.sub(r"\s+", " ", t).strip()
        t = re.sub(r"^[а-я]+ (?=(?:а |скажи |подскажи )?(?:сколько|который|какое|какой|какая|время)\b)", "", t)   # «Лира, …»
        t = re.sub(r"^(?:а |скажи |подскажи )+|(?: (?:пожалуйста|подскажи|скажи))+$", "", t).strip()
        now = datetime.now()
        if re.fullmatch(r"(?:сколько (?:сейчас )?(?:времени|время)|который (?:сейчас )?час|сколько (?:сейчас )?на часах|время|"
                        r"(?:сколько|который) (?:сейчас )?(?:времени|час) (?:сейчас|у нас))", t):
            self._say_quick(f"Сейчас {now:%H:%M}.", text, via)
            return True
        if re.fullmatch(r"(?:какое|какой|какая) (?:сегодня|сейчас) (?:число|день(?: недели)?|дата)|(?:какое|какая) (?:число|дата) (?:сегодня|сейчас)|"
                        r"какой (?:сегодня )?день недели", t):
            self._say_quick(f"Сегодня {WEEKDAYS[now.weekday()]}, {now.day} {MONTHS[now.month - 1]}.", text, via)
            return True
        # 1.1.30: «какое завтра число», «какой день будет послезавтра» — по часам, как на телефоне (уходило модели)
        m = re.fullmatch(r"(?:какое|какой|какая) (?:(завтра|послезавтра) )?(?:будет )?(?:число|день(?: недели)?|дата)(?: (?:будет )?(завтра|послезавтра))?", t)
        if m and (m.group(1) or m.group(2)):
            k = m.group(1) or m.group(2)
            from when import word_day               # ночью «завтра» — наступающий день (№1253, стенд 16.12)
            d = word_day(k, now)
            self._say_quick(f"{k.capitalize()} {WEEKDAYS[d.weekday()]}, {d.day} {MONTHS[d.month - 1]}.", text, via)
            return True
        # «сколько сейчас времени в Омске» — по часовому поясу, а не модель «в уме» (№131: вычла 3 часа вместо прибавления)
        m = re.fullmatch(r"(?:сколько (?:сейчас )?(?:времени|время)|который (?:сейчас )?час|какое (?:сейчас )?время)(?: сейчас)? (в|во) "
                         r"([а-я][а-я -]{1,30}?)(?: сейчас)?", t)
        if m:
            from tools import world_time
            city = re.sub(r"(^|[ -])([а-я])", lambda x: x.group(1) + x.group(2).upper(), m.group(2))
            said = world_time(city, geocode=False, prep=m.group(1)) or world_time(city, prep=m.group(1))
            if said:
                self._say_quick(said, text, via)
                return True
        return False

    def _plan_cmd(self, text, via=None):
        """План дня без модели (отзыв 17.10: «Запланируй на сегодня: в 13 позвонить в банк, в 16 тренировка…» — модель
        отвечала «записала» и писала в календарь, а в «Делах» пусто): на каждое дело — напоминание (dayplan.parse_plan)."""
        import dayplan
        p = dayplan.parse_plan(text)
        if not p:
            return False
        acts = []
        for x in p["items"]:
            item = self.reminders.add(x["at"], x["text"], None, "reminder")
            self.emit("reminder_set", item=self._reminder_public(item), text="")
            self.emit("tool", name="set_reminder", title="Напоминание", status="done", args={"text": x["text"], "at": f"{x['at']:%Y-%m-%dT%H:%M}"},
                      detail=x["text"], result=f"{x['at']:%d.%m %H:%M} — {x['text']}")
            acts.append("set_reminder")
        log.info("🗓 План дня (без модели): %s", "; ".join(f"{x['at']:%d.%m %H:%M} {x['text']}" for x in p["items"]))
        self._say_quick(dayplan.plan_say(p), text, via, acts=acts)
        return True

    def _task_del_cmd(self, text, via=None):
        """«Удали задачу „Исследование“» — сразу, без модели (экзамен 25.10: модель искала заметки и стёрла файлы,
        а задача осталась; ответила «Удалил»). Нашлась ровно одна задача и у неё нет готовых файлов — удаляем; есть
        файлы или не нашлась — решает модель (спросит, сохранить ли результат)."""
        m = self.TASK_DEL_RX.match((text or "").strip())
        tm = getattr(self, "tasks", None)
        if not m or tm is None:
            return False
        name = m.group("name").strip()
        found = [t for t in tm.tasks.values() if name.lower() in t.title.lower()]
        if len(found) != 1 or found[0].data.get("outputs"):
            return False
        t = found[0]
        title = t.title
        tm.delete(t.id)
        res = f"Задача «{title}» удалена — напоминаний о ней больше не будет."
        self.emit("tool", name="remove_task", title="Задачи: удалить", status="done", args={"name": name}, detail=title, result=res)
        log.info("🗑 Задача удалена (без модели): %s", title)
        self._say_quick(f"Удалил задачу «{title}».", text, via, acts=["remove_task"])
        return True

    def _mark_cmd(self, text, via=None):
        """«Я позвонил в банк», «готово, купил подарок маме», «отметь тренировку» — отметка без модели (отзыв 17.10: для
        съёмки геймификации). Без «отметь / готово» — только если каждое дело совпало с напоминанием из плана."""
        import dayplan
        import done as D
        d = dayplan.parse_done(text)
        if not d:
            return False
        rem = list(self.reminders.items)
        hits = [D.reminder_match(t, rem, ahead=True) for t in d["items"]]
        if not d["explicit"] and not all(hits):
            return False
        lst, closed = [], []
        for t, m in zip(d["items"], hits):
            if m:
                if not m.get("repeat"):
                    self.reminders.remove(m["id"])
                    closed.append(m.get("text") or "")
                else:
                    self.reminders.done_round(m["id"])
                lst.append({"title": m.get("text") or t, "rid": m["id"]})
            else:
                lst.append({"title": t})
        r = self.done.add(lst, "voice")
        self.emit("tool", name="mark_done", title="Дела: сделано", status="done", args={"items": [x["title"] for x in lst]},
                  detail=", ".join(x["title"] for x in lst), result=f"сегодня сделано {r['stats']['today']}")
        self.emit("done", **self.done.public(), fresh=[{"icon": x[3], "name": x[4], "what": x[5]} for x in r["fresh"]], mile=r["mile"],
                  added=[x["title"] for x in r["items"]])
        log.info("✓ Сделано (без модели): %s", "; ".join(x["title"] for x in r["items"]))
        self._say_quick(dayplan.done_say(r, closed), text, via, acts=["mark_done"])
        return True

    def _call_cmd(self, text, via=None):
        """«Позвони Людмиле (по видео)», «набери маме» — человеку из «Близких» звоним сразу, без модели (съёмка 17.10:
        раз позвонила, потом раз за разом «Звоню Людмиле.» — и ничего: модель повторяла прошлый ответ, не вызывая звонка).
        Нет такого человека в «Близких» — решает модель (телефонная книга, мессенджеры). -> обработано ли."""
        t = re.sub(r"[?!.,]+", " ", (text or "").lower().replace("ё", "е"))
        t = re.sub(r"\s+", " ", t).strip()
        m = re.fullmatch(r"(?:[а-я]+ )?(?:пожалуйста )?(?:позвони|набери|звякни|сделай (?:видео)?звонок|видеозвонок)(?: мне)?"
                         r" (?P<who>.+?)(?P<video> (?:по )?(?:видео(?:связи|звонку)?|видеосвязи))?(?: пожалуйста)?", t)
        if not m or getattr(self, "close", None) is None or len(m.group("who").split()) > 3:
            return False
        from close import CloseError
        try:
            p = self.close.person(m.group("who"))
        except CloseError:
            return False
        video = bool(m.group("video"))
        tool_ev = self.emit
        args = {"to": p["name"], "video": video}
        tool_ev("tool", name="close_call", title="Близкие: позвонить", status="run", args=args, detail=p["name"])   # видно в виджете и экзамене
        log.info("🛠  close_call %s (быстро, без модели)", json.dumps(args, ensure_ascii=False))
        try:
            r = self.close.call(p["pid"], video)
        except CloseError as e:
            tool_ev("tool", name="close_call", title="Близкие: позвонить", status="error", error=str(e))
            self._say_quick(f"Не получилось позвонить: {e}", text, via)
            return True
        tool_ev("tool", name="close_call", title="Близкие: позвонить", status="done", detail=p["name"], result=f"звоню {r.get('name')}")
        orig = re.search(r"\s+".join(map(re.escape, m.group("who").split())), (text or "").replace("ё", "е").replace("Ё", "Е"), re.I)
        who = orig.group(0) if orig else m.group("who")                          # как сказал человек: «Людмиле», «маме»
        self._say_quick(f"Звоню {who}" + (" по видео." if video else "."), text, via, acts=["close_call"])
        return True

    def _youtube_cmd(self, text, via=None):
        """«Включи смешное видео на YouTube», «найди на ютубе лекцию про …» — сразу play_youtube, без модели (съёмка 17.10:
        раз сработало, потом раз за разом «Включаю.» — и ничего: модель повторяла прошлый ответ, не вызывая действие)."""
        t = re.sub(r"[?!.,«»\"]+", " ", (text or "").lower().replace("ё", "е"))
        t = re.sub(r"\s+", " ", t).strip()
        yt = r"(?:ютуб[еау]?|ютьюб[еау]?|youtube|you tube)"
        m = (re.fullmatch(rf"(?:[а-я]+ )?(?:пожалуйста )?(?:включи|поставь|найди|открой|покажи)(?: мне)? (?P<q>.+?) (?:на|в|с|из) {yt}(?: пожалуйста)?", t)
             or re.fullmatch(rf"(?:[а-я]+ )?(?:пожалуйста )?(?:включи|поставь|найди|открой|покажи)(?: мне)? (?:на|в) {yt} (?P<q>.+?)(?: пожалуйста)?", t))
        if not m:
            return False
        q = re.sub(r"\b(?:какое-нибудь|какой-нибудь|какую-нибудь|что-нибудь|какое-то|какой-то|мне|нам)\b", " ", m.group("q"))
        q = re.sub(r"^\s*(?:еще|ещё)\s+(?:одно|один|одну|какое|какой|какую)?\s*|^\s*(?:другое|другой|другую|новое|новый|новую)\s+", "", q)   # «ещё одно смешное видео» — ищем «смешное видео»
        q = re.sub(r"\s+", " ", q).strip()
        if not q or len(q) > 120:
            return False
        import tools as T
        self.emit("tool", name="play_youtube", title="YouTube: включить", status="run", args={"query": q}, detail=q)
        log.info("🛠  play_youtube %s (быстро, без модели)", q)
        try:
            res = T.t_play_youtube({"query": q}, {})
        except Exception as e:  # noqa: BLE001
            self.emit("tool", name="play_youtube", title="YouTube: включить", status="error", error=str(e))
            self._say_quick(f"Не получилось открыть YouTube: {e}", text, via)
            return True
        self.emit("tool", name="play_youtube", title="YouTube: включить", status="done", detail=q, result=str(res)[:300])
        say = str(res).replace("Открыл поиск", "Открываю поиск").replace("Открыл на", "Включаю на")
        self._say_quick(say, text, via, acts=["play_youtube"])
        return True

    # 22.12 (№1548: сайт открыли, человек закрыл вкладку, «открой wink» ещё шесть раз — «открыл» словами, без действия):
    # что уже открывали в этом разговоре, повторно открывает программа — «открой wink», «ещё раз», «ты не открыл»
    _AGAIN_RX = re.compile(r"(?:(?:открой|открывай|попробуй|давай|сделай|запусти)(?: ее| его| сайт| страницу)? )?(?:еще раз|снова|заново|повторно)(?: открой| открывай)?(?: пожалуйста)?|"
                           r"(?:ты )?(?:его |ее |сайт |ничего )?не (?:открыл(?:а|ось|ся|ась)?|открывается|вижу сайта?)|(?:я )?(?:его |ее )?закрыл(?:а)?(?: его| ее| вкладку)? открой(?: еще раз| снова)?")
    _OPEN_NAME_RX = re.compile(r"(?:да |давай |ну |пожалуйста |лира )*(?:открой|открывай|открыть|запусти)(?: мне)?(?: снова| опять| еще раз)?(?: сайт| страницу)? (?P<n>[a-zа-я0-9][a-zа-я0-9.\- ]{1,40}?)(?: в браузере)?(?: еще раз| снова| опять| заново)?(?: пожалуйста)?")

    def _site_opened(self, url):
        """Открыли сайт (моделью или командой): помним адрес и имя по домену (wink.ru → «wink» → главная страница сайта)."""
        url = str(url or "").strip()
        if not url:
            return
        url = url if re.match(r"https?://", url) else "https://" + url
        host = re.sub(r"^https?://(?:www\.)?", "", url).split("/")[0].lower()
        o = self.__dict__.setdefault("_opened_sites", {"by": {}, "last": "", "host": "", "at": 0.0})
        root = "/".join(url.split("/")[:3])                 # имя — это сайт, а не прошлый ролик или статья на нём (ревью 1.2.9)
        o["by"].update({n: (root, time.time()) for n in {host, host.split(":")[0].rsplit(".", 1)[0]} if len(n) > 1})
        o["last"], o["host"], o["at"] = url, host, time.time()

    @staticmethod
    def _plain_ask(text):
        t = re.sub(r"[?!,«»\"]+|\.(?=\s|$)", " ", str(text or "").split("\n\nВложения:", 1)[0].lower().replace("ё", "е"))
        return re.sub(r"\s+", " ", t).strip()

    def _reopen_url(self, text):
        """«открой wink», «ещё раз», «ты не открыл» -> адрес, что уже открывали в этом разговоре, или "". По имени — только имя
        домена (не «ссылку», «статью», «её»); «ещё раз» — только если прошлый ответ как раз об этом сайте."""
        o = self.__dict__.get("_opened_sites")
        if not o or not o["last"]:
            return ""
        t = self._plain_ask(text)
        m = self._OPEN_NAME_RX.fullmatch(t)
        if m and m.group("n") in o["by"] and time.time() - o["by"][m.group("n")][1] < 7200:
            return o["by"][m.group("n")][0]
        if self._AGAIN_RX.fullmatch(t) and time.time() - o["at"] < 900:
            said = next((str(x.get("content") or "") for x in reversed(self.history[-4:]) if x.get("role") == "assistant"), "")
            return o["last"] if o["host"] in said.lower() else ""
        return ""

    def _open_link_cmd(self, text, via=None):
        """«Открой в браузере», «открой ссылку», «открой её» — сразу после ответа со ссылкой: открываем ЭТУ ссылку, без модели
        (26.11, владелец: Лира нашла в заметке ссылку на оплату, «Открой в браузере» — модель вызвала show_page, сделала
        страницу-файл, и та открылась в редакторе кода, а не в браузере). Ссылок в ответе нет или их несколько — к модели."""
        t = re.sub(r"[?!.,«»\"]+", " ", (text or "").lower().replace("ё", "е"))
        t = re.sub(r"\s+", " ", t).strip()
        again = self._reopen_url(text)
        if not again and not re.fullmatch(r"(?:да |давай |ага |пожалуйста )?(?:открой|открывай|открыть|перейди)(?: (?:ее|его|ссылку|эту ссылку|страницу|"
                                          r"эту страницу|ее в браузере|его в браузере|это|в браузере|по ссылке))*(?: пожалуйста)?", t):
            return False
        last = next((m.get("content") for m in reversed(self.history[-4:]) if m.get("role") == "assistant" and isinstance(m.get("content"), str)), "")
        urls = list(dict.fromkeys(u.rstrip(".,;:!?)»") for u in re.findall(r"https?://[^\s<>«»\"'`]+", last or "")))
        if not again and len(urls) != 1:
            return False
        import tools as T
        url = again or urls[0]
        self.emit("tool", name="open_url", title="Открыть ссылку", status="run", args={"url": url}, detail=url)
        log.info("🛠  open_url %s (ссылка из прошлого ответа, без модели)", url[:120])
        try:
            T.t_open_url({"url": url}, {})
        except Exception as e:  # noqa: BLE001
            self.emit("tool", name="open_url", title="Открыть ссылку", status="error", error=str(e))
            self._say_quick(f"Не получилось открыть ссылку: {e}", text, via)
            return True
        self.emit("tool", name="open_url", title="Открыть ссылку", status="done", detail=url)
        self._site_opened(url)
        host = re.sub(r"^https?://(?:www\.)?", "", url).split("/")[0]
        self._say_quick(f"Открываю в браузере: {host}.", text, via, acts=["open_url"])
        return True

    def _send_cmd(self, text, via=None):
        """«Отправь Людмиле сообщение: «Привет»», «Напиши Андрею: …», «Отправь сообщение Лёхе. Лёха, привет!» — человеку из
        «Близких» отправляем сразу, без модели (съёмка 17.10: «каждый раз говорит, что отправила, — и ничего»: модель
        повторяла «Отправила …» из разговора, не вызывая отправку). Каждое слово адресата должно указывать на этого
        человека (иначе «письмо Андрею» ушло бы в «Близкие»); почта, Telegram, WhatsApp, SMS — решает модель."""
        m = self._SEND_RX.match(text or "")
        if not m and getattr(self, "close", None) is not None:
            m = self._send_loose(text or "")             # как пишет распознавание: без двоеточия, имя впереди
        if not m or getattr(self, "close", None) is None or re.search(r"почт|письм|e-?mail|телеграм|telegram|whatsapp|вотсап|ватсап|"
                                                                      r"вайбер|viber|смс|sms|эсэмэс|max\b|макс\b", text or "", re.I):
            return False
        from close import CloseError, match_name
        who = (m.group("who") if hasattr(m, "group") else m["who"]).strip()
        try:
            p = self.close.person(who)
        except CloseError:
            g = self.close.group_match(who) if re.match(r"(?:в\s+)?(?:групп|чат)", who, re.I) else None   # «напиши в группу Семья: …»
            if not g:
                return False
            p = {"pid": g["gid"], "name": f"группу «{g['name']}»"}
            who = "в " + p["name"]
        if not p["pid"].startswith("g") and any(match_name(w, [p]) is not p for w in who.split()):
            return False
        msg = (m.group("msg") if hasattr(m, "group") else m["msg"]).strip().strip("«»\"„“ ").strip()
        msg = re.sub(r"[»\"“]\s*\.?$", "", msg).strip()
        if not msg or len(msg) > 2000:
            return False
        msg = msg[:1].upper() + msg[1:]
        tool_ev = self.emit
        args = {"to": p["name"], "text": msg}
        tool_ev("tool", name="close_send", title="Близкие: написать", status="run", args=args, detail=p["name"])
        log.info("🛠  close_send %s (быстро, без модели)", p["name"])                       # текст сообщения — не в журнал
        try:
            self.close.send(p["pid"], msg)
        except CloseError as e:
            tool_ev("tool", name="close_send", title="Близкие: написать", status="error", error=str(e))
            self._say_quick(f"Не получилось отправить: {e}", text, via)
            return True
        tool_ev("tool", name="close_send", title="Близкие: написать", status="done", detail=p["name"], result=f"отправлено {p['name']}")
        self._say_quick(f"Отправил {who}.", text, via, acts=["close_send"])        # в роде персонажа — _g
        return True

    def _send_loose(self, text):
        """«отправь сообщение андрею привет как дела», «а теперь лёхе напиши во сколько встречаемся» — распознавание речи
        не ставит двоеточий (экзамен «как в жизни», 18.10). Адресат — первые 1–3 слова, если это человек из «Близких»
        (каждое слово — про него); остальное — текст. -> {"who", "msg"} или None."""
        from close import CloseError, match_name
        t = re.sub(r"\s+", " ", text).strip()
        cand = []
        m = re.match(r"^(?:[А-ЯЁа-яё]+\s*,\s*)?(?:(?:а|и)\s+)?(?:теперь\s+)?(?:пожалуйста\s+)?(?:отправь|напиши|передай|скинь)(?:\s+пожалуйста)?"
                     r"(?:\s+сообщение)?\s+(?P<rest>.+)$", t, re.I)
        if m:
            w = m.group("rest").split(" ")
            cand += [(" ".join(w[:k]), " ".join(w[k:])) for k in (3, 2, 1) if len(w) > k]
        m = re.match(r"^(?:(?:а|и)\s+)?(?:теперь\s+)?(?P<who>[А-ЯЁа-яё-]+(?:\s+[А-ЯЁа-яё-]+)?)\s+(?:напиши|отправь|передай)\s+(?P<msg>.+)$", t, re.I)
        if m and re.search(r"[еюиу]$", m.group("who").lower()):       # «лёхе напиши» — кому (дательный), а не «Андрей, напиши стих»
            cand.append((m.group("who"), m.group("msg")))
        for who, msg in cand:
            try:
                p = self.close.person(who)
            except CloseError:
                continue
            if all(match_name(x, [p]) is p for x in who.split()) and msg.strip():
                return {"who": who, "msg": msg}
        return None

    def _draft_cmd(self, text, via=None):
        """«Лира, запиши в книгу: герой проснулся рано утром…» — дословно, без модели, в конец заметки «Заметки/Черновики/Книга»
        со временем (идеи пользователей 24.10: «отдельная папка для голосовых — пишу книгу, статью, стихи»). Модель не
        переписывает слова автора; разбирать и собирать черновик потом — в блокноте ИИ-правкой. -> True, если это оно."""
        m = DRAFT_RX.match((text or "").strip())
        if not m:
            return False
        kind = m.group("kind").lower().replace("ё", "е")
        title = (m.group("name") or "").strip() or next(v for k, v in DRAFT_KINDS if kind.startswith(k))
        body = m.group("body").strip()
        body = body[:1].upper() + body[1:]
        if body[-1:] not in ".!?…»\"":
            body += "."
        try:
            self.workspace.save_note(title, body, folder="Черновики", append=True)
        except Exception as e:  # noqa: BLE001
            if "заперта" in str(e):                   # 05.11: черновик заперт — так и говорим, модель не зовём
                self._say_quick(f"Заметка «{title}» заперта — сначала откройте замок.", text, via)
                return True
            log.warning("черновик: %s", e)
            return False
        n = len(body.split())
        w = "слово" if n % 10 == 1 and n % 100 != 11 else "слова" if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else "слов"
        acc = {"Книга": "Книгу", "Статья": "Статью", "Песня": "Песню", "Сказка": "Сказку"}.get(title, title)   # «в «Книгу»»
        self._say_quick(f"Записала в «{acc}» — {n} {w}.", text, via)
        return True

    def _mail_table_cmd(self, text, via=None):
        """№541 (04.11): «подготовь Excel с содержимым почтового ящика: отправитель, дата, тема, с вложением или нет,
        статистика по адресам». Своя модель отвечала по 200 с и вместо файла выдала скрипт на Python. Просьба ясная —
        делаем без модели (mail_table): таблица в «Загрузках» и короткий ответ. -> True, если это оно."""
        t = (text or "").strip()
        if len(t) > 400 or not self.MAIL_TABLE_RX.search(t) or re.search(r"отправ\w*\s+(?:по\s+почте|письм)|рассыл", t, re.I):
            return False
        m = getattr(self, "mail", None)
        if m is None or not m.configured():
            return False                                   # почты нет — пусть модель объяснит, как подключить
        days = None
        md = re.search(r"за\s+(?:последн\w+\s+)?(\d+)\s*(дн|день|недел|месяц)", t, re.I)
        if md:
            days = int(md.group(1)) * {"дн": 1, "ден": 1, "нед": 7, "мес": 30}[md.group(2)[:3].lower()]
        elif re.search(r"за\s+(?:последн\w+\s+)?(?:недел)", t, re.I):
            days = 7
        elif re.search(r"за\s+(?:последн\w+\s+)?месяц", t, re.I):
            days = 30
        self.emit("heard", text=t)
        self.set_state("thinking")

        def run():
            from tools import mail_table_make
            try:
                r = mail_table_make(m, days)
                if not r["path"]:
                    msg = "В ящике писем не нашлось — таблицу не делала."
                else:
                    msg = (f"Готово: таблица «{r['path'].name}» в «Загрузках». Писем — {r['n']}"
                           + (" (первые тысяча — скажите, если нужно больше)" if r["n"] >= r["limit"] else "")
                           + f", с вложениями — {r['att']}, отправителей — {r['senders']}. Второй лист — сколько писем с какого адреса.")
                    try:
                        import export as X
                        if not os.environ.get("DEWIAR_DRY_TOOLS"):
                            X.reveal(r["path"])          # показать файл в папке — искать не придётся
                    except Exception:  # noqa: BLE001
                        pass
            except Exception as e:  # noqa: BLE001
                msg = f"Таблицу по почте сделать не получилось: {e}."
            self._say_quick(msg, t, via)
        threading.Thread(target=run, name="mail-table", daemon=True).start()
        return True

    def _timer_cmd(self, text, via=None):
        """Таймеры голосом, без модели: «сколько осталось (на таймере)?», «добавь минуту / ещё 5 минут к таймеру»,
        «отмени / выключи таймер». Таймеров нет — False (решает модель: «сколько осталось до Нового года» — не сюда)."""
        t = re.sub(r"[?!.,]+", " ", (text or "").lower().replace("ё", "е"))
        t = re.sub(r"^\s*[а-я]+\s+(?=(?:сколько|добав|продли|отмени|выключи|останови|убери|сбрось|еще)\b)", "", t.strip())   # «Лира, …»
        t = re.sub(r"\s+", " ", t).strip()
        timers = sorted((x for x in self.reminders.items if x.get("kind") == "timer" and not x.get("paused")), key=lambda x: x["at"])
        if not timers:
            return False
        now = datetime.now()
        left = lambda x: max(0, int((datetime.fromisoformat(x["at"]) - now).total_seconds()))   # noqa: E731

        def dur(sec, acc=False):
            """-> «4 минуты 29 секунд»; acc — винительный («добавил минуту»)."""
            m, s_ = divmod(sec, 60)
            h, m = divmod(m, 60)
            w = lambda n, a, b, c: f"{n} " + (a if n % 10 == 1 and n % 100 != 11 else b if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else c)  # noqa: E731
            parts = ([w(h, "час", "часа", "часов")] if h else []) + ([w(m, "минуту" if acc else "минута", "минуты", "минут")] if m else []) + \
                    ([w(s_, "секунду" if acc else "секунда", "секунды", "секунд")] if s_ and not h and m < 10 else [])
            out = " ".join(parts) or "меньше секунды"
            return re.sub(r"^1 (минуту|секунду|час)$", r"\1", out) if acc else out
        if re.fullmatch(r"(?:а )?(?:сколько (?:еще |там )?(?:осталось|остается|времени осталось|минут осталось)(?: (?:на|до|у) таймер[а-я]*)?"
                        r"|сколько (?:там )?на таймере|сколько (?:еще|там)|что (?:там )?с таймером|таймер сколько)", t) \
                or (re.search(r"таймер", t) and re.search(r"сколько|осталось", t)):
            if len(timers) == 1:
                msg = f"Осталось {dur(left(timers[0]))}."
            else:
                msg = "Осталось: " + "; ".join(f"{(x.get('text') or 'таймер')[:1].lower()}{(x.get('text') or 'таймер')[1:]} — {dur(left(x))}" for x in timers[:3]) + "."
            self._say_quick(msg, text, via)
            return True
        m = re.fullmatch(r"(?:добавь|прибавь|продли(?: таймер)?(?: на)?|накинь|еще)(?: еще)? (\d+|одну|минуту|две|три|пять|десять|полминуты)?\s*"
                         r"(минут[уы]?|секунд[уы]?)?(?: (?:к|на|в) таймер[а-я]*| таймер[а-я]*)?", t)
        if m and (m.group(1) or m.group(2)) and ("таймер" in t or re.match(r"(?:добавь|прибавь|накинь)", t) or (t.startswith("еще") and (m.group(2) or m.group(1) in ("минуту", "полминуты")))):
            words = {"одну": 1, "минуту": 1, "две": 2, "три": 3, "пять": 5, "десять": 10}
            n = 30 if m.group(1) == "полминуты" else int(m.group(1)) if (m.group(1) or "").isdigit() else words.get(m.group(1) or "минуту", 1)
            sec = n if (m.group(2) or "").startswith("секунд") else n * 60
            x = timers[0]
            new_at = datetime.fromisoformat(x["at"]) + timedelta(seconds=sec)
            self.reminders.update(x["id"], {"at": new_at.replace(microsecond=0).isoformat(timespec="seconds")})
            self._say_quick(f"Добавил {dur(sec, True)}. Теперь осталось {dur(left(dict(x, at=new_at.isoformat())))}.", text, via)
            return True
        mc = re.fullmatch(r"(?:отмени|выключи|останови|убери|сбрось|удали)(?: все)? таймер[а-я]*(?: на (?P<d>.+))?", t)
        if mc:
            gone = timers if " все " in f" {t} " or len(timers) == 1 else timers[:1]
            if mc.group("d") and len(timers) > 1 and " все " not in f" {t} ":
                # 03.12: «отмени таймер на 5 минут» при двух таймерах — тот, что ставили на 5 минут (осталось не больше и ближе всех)
                from when import _norm
                dm = re.fullmatch(r"(\d+|пол)\s*(час|минут|секунд)\w*|(полчаса|минуту|час)", _norm(mc.group("d")).strip())
                if not dm:
                    return False
                if dm.group(3):
                    sec = {"полчаса": 1800, "минуту": 60, "час": 3600}[dm.group(3)]
                else:
                    n = 0.5 if dm.group(1) == "пол" else int(dm.group(1))
                    sec = int(n * {"час": 3600, "минут": 60, "секунд": 1}[dm.group(2)])
                fit = sorted((x for x in timers if left(x) <= sec + 5), key=lambda x: sec - left(x))
                gone = fit[:1] or [min(timers, key=lambda x: abs(left(x) - sec))]
            for x in gone:
                self.reminders.remove(x["id"])
            self._say_quick("Таймер отменён." if len(gone) == 1 else f"Отменил таймеры: {len(gone)}.", text, via)
            return True
        return False

    ALARM_ASK_RX = re.compile(r"^(?:(?:поставь|заведи|включи|установи|сделай|настрой|нужен)\s+)(?:мне\s+)?(?:будильник|будильничек)"
                              r"(?:\s+(?:пожалуйста|мне))*$|^разбуди\s+меня(?:\s+(?:завтра|утром|пожалуйста))*$")

    def _alarm_ask_cmd(self, text, via=None):
        """«Поставь будильник» без времени — спросить «на какое время?» и понять ответ без имени («на 7:30», «на семь»)
        без модели («Базовый разговор» 02.12: уходило модели; так делает и колонка). -> True, если это оно."""
        t = re.sub(r"[?!.,]+", " ", (text or "").lower().replace("ё", "е"))
        t = re.sub(r"^\s*[а-я]+\s+(?=(?:поставь|заведи|включи|установи|сделай|настрой|нужен|разбуди)\b)", "", t.strip())
        t = re.sub(r"\s+", " ", t).strip()
        if self.ALARM_ASK_RX.match(t):
            self._alarm_ask_until = time.monotonic() + 40
            self._say_quick("На какое время поставить будильник?", text, via)
            return True
        if time.monotonic() > float(getattr(self, "_alarm_ask_until", 0) or 0) or len(t) > 40:
            return False
        from when import parse as parse_when
        r = parse_when("разбуди меня " + re.sub(r"^(?:давай|ну|поставь|ставь)\s+", "", t))
        if not r or r.get("kind") != "alarm" or not r.get("at"):
            return False
        self._alarm_ask_until = 0.0
        r["said"] = text
        self._set_reminder_fast(r, via)
        return True

    UNDO_RX = re.compile(r"^(?:нет\s+)?(?:отмени|отмена|отменяй|отбой|не\s+надо|передумал[аи]?)(?:\s+(?:это|его|ее|её|пожалуйста))*$")

    def _undo_due(self, text):
        """«Отмени» сейчас — про только что поставленное (а не «замолчи»)? Слух спрашивает до того, как уснуть."""
        lm = getattr(self, "_last_made", None)
        if not lm or time.monotonic() - lm[2] > 120 or not any(x.get("id") == lm[0] for x in self.reminders.items):
            return False
        t = re.sub(r"\s+", " ", re.sub(r"[?!.,]+", " ", (text or "").lower().replace("ё", "е"))).strip()
        return bool(self.UNDO_RX.match(t))

    def _undo_cmd(self, text, via=None):
        """«Отмени», «не надо» сразу после «поставь таймер / будильник / напомни» (2 минуты) — снять только что
        поставленное, без модели («Базовый разговор» 02.12). Ничего не ставили — False."""
        lm = getattr(self, "_last_made", None)
        if not lm or time.monotonic() - lm[2] > 120:
            return False
        t = re.sub(r"[?!.,]+", " ", (text or "").lower().replace("ё", "е"))
        t = re.sub(r"^\s*[а-я]+\s+(?=(?:нет|отмени|отмена|отменяй|отбой|не|передумал)\b)", "", t.strip())
        t = re.sub(r"\s+", " ", t).strip()
        if not self.UNDO_RX.match(t):
            return False
        x = next((x for x in self.reminders.items if x.get("id") == lm[0]), None)
        self._last_made = None
        if x is None:
            return False
        self.reminders.remove(x["id"])
        self._say_quick({"timer": "Таймер отменён.", "alarm": "Будильник отменён."}.get(lm[1], "Напоминание отменено."), text, via)
        return True

    def _alarm_off_cmd(self, text, via=None):
        """«Отмени будильник», «выключи будильник на завтра», «удали все будильники» — без модели («Базовый разговор»
        02.12: уходило модели, а та могла ответить «Хорошо» и ничего не снять). Звенит сейчас — это alarm_finish, не сюда.
        Будильников нет — False (решает модель)."""
        t = re.sub(r"[?!.,]+", " ", (text or "").lower().replace("ё", "е"))
        t = re.sub(r"^\s*[а-я]+\s+(?=(?:отмени|выключи|отключи|удали|убери|сними)\b)", "", t.strip())    # «Лира, …»
        t = re.sub(r"\s+", " ", t).strip()
        m = re.fullmatch(r"(?:отмени|выключи|отключи|удали|убери|сними)(?: (?P<all>все))? будильник[а-я]*(?: (?:на )?(?P<when>.+))?", t)
        if not m or self.alarm:
            return False
        alarms = sorted((x for x in self.reminders.items if x.get("kind") == "alarm" and not x.get("paused")), key=lambda x: x["at"])
        if not alarms:
            return False
        gone = alarms
        from when import human
        w = m.group("when") or ""
        hh = re.search(r"\b(\d{1,2})(?::(\d{2}))?\b", w)
        if not m.group("all") and (len(alarms) > 1 or hh):
            pick = [x for x in alarms if hh and int(x["at"][11:13]) % 12 == int(hh.group(1)) % 12
                    and (not hh.group(2) or x["at"][14:16] == hh.group(2))] if hh else []
            if hh and not pick:
                # 03.12: «удали будильник на 8», а стоит только на 7:00, — снимался 7:00 (ближайший). Названо время, а
                # такого нет — ничего не снимаем, говорим, какие есть
                try:
                    have = "; ".join(human(datetime.fromisoformat(x["at"])) for x in alarms[:4])
                except (KeyError, ValueError):
                    have = ""
                self._say_quick(f"Будильника на {hh.group(0)} нет." + (f" Стоят: {have}." if len(alarms) > 1 else f" Стоит: {have}." if have else ""), text, via)
                return True
            gone = pick[:1] or alarms[:1]                # сказали время — тот; нет — ближайший
        for x in gone:
            self.reminders.remove(x["id"])
        if len(gone) == 1:
            try:
                at = human(datetime.fromisoformat(gone[0]["at"]))
            except (KeyError, ValueError):
                at = ""
            self._say_quick(f"Будильник {at} снят." if at else "Будильник снят.", text, via)
        else:
            self._say_quick(f"Сняла будильники: {len(gone)}.", text, via)
        return True

    LIST_RX = re.compile(
        r"(?:(?:покажи|открой|прочитай|назови|перечисли|какие|какой|что|есть ли|скажи)\s+)?(?:у меня\s+)?(?:есть\s+)?(?:мои\s+|все\s+)?"
        r"(?P<what>напоминани[еяй]|будильник(?:и|ов)?)(?:\s+(?:у меня|есть|стоят|стоит|поставлены|поставлен|заведены))*"
        r"(?:\s+на\s+(?P<day>сегодня|завтра))?(?:\s+(?:у меня|есть|стоят|стоит))*"
        r"|(?:на сколько|во сколько|когда)\s+(?:у меня\s+)?(?:стоит|поставлен|заведен|зазвонит|прозвенит)?\s*(?P<what2>будильник)"
        r"(?:\s+(?:стоит|поставлен|заведен|зазвонит|прозвенит))?(?:\s+на\s+(?P<day2>сегодня|завтра))?")

    def _alarm_list_cmd(self, text, via=None):
        """«Какие у меня будильники?», «на сколько стоит будильник?», «покажи напоминания» — по списку, без модели (как
        на телефоне с 0.4x; «Базовый разговор» 03.12: на компьютере уходило модели — та могла сказать «чистый лист», не
        посмотрев). Будильник — только будильники; напоминания — и будильники среди них (как на телефоне). Дела по расписанию и
        утренняя сводка — не события, их не перечисляем."""
        # «Лира, …» — имя снимаем только с запятой или известное: глагол («отключи будильник», 03.12) — не имя
        t = re.sub(r"^\s*(?:[а-я]+,|(?:лира|лера|эва|патрик)\s)\s*", "", (text or "").lower().replace("ё", "е"))
        t = re.sub(r"[?!.,]+", " ", t)
        t = re.sub(r"^(?:а |скажи |подскажи )+|(?: (?:пожалуйста|подскажи|скажи))+$", "", re.sub(r"\s+", " ", t).strip()).strip()
        m = self.LIST_RX.fullmatch(t)
        if m:
            alarm = (m.group("what") or m.group("what2") or "").startswith("будильник")
            day = m.group("day") or m.group("day2")
        else:
            from when import list_ask           # сбивчиво: «что-то у меня… что там с напоминаниями? есть что-то?» (стенд 17.12)
            la = list_ask(text)
            if not la:
                return False
            alarm, day = la["alarm"], la["day"]
        from when import human
        now = datetime.now()
        items = []
        for x in self.reminders.items:
            if x.get("paused") or x.get("kind") in ("job", "brief", "timer") or (alarm and x.get("kind") != "alarm"):
                continue
            try:
                at = datetime.fromisoformat(x["at"])
            except (KeyError, ValueError):
                continue
            if day and at.date() != _word_day(day, now):          # ночью «на завтра» — наступающий день (стенд 16.12)
                continue
            items.append((at, x))
        items.sort(key=lambda p: p[0])
        when = f" на {day}" if day else ""
        if not items:
            msg = (f"Будильников{when} нет." if alarm else
                   f"Напоминаний{when} нет. Скажите: «напомни завтра в 9 позвонить маме».")
        elif alarm:
            msg = (f"Будильник — {human(items[0][0])}." if len(items) == 1 else
                   f"Будильников: {len(items)} — " + "; ".join(human(a) for a, _ in items[:5]) + ".")
        else:
            near = "; ".join(f"{human(a)} — {x.get('text') or ''}".rstrip(" —") for a, x in items[:4])
            msg = (f"Одно напоминание: {near}." if len(items) == 1 else f"Напоминаний: {len(items)}. Ближайшие: {near}.")
        log.info("⏰ Список %s без модели: %d", "будильников" if alarm else "напоминаний", len(items))
        self._say_quick(msg, text, via)
        return True

    def _rem_del_cmd(self, text, via=None):
        """«Удали напоминание позвонить врачу», «отмени напоминание про подарок», «удали напоминание, которое было на 18:00»,
        «напоминание про цветы больше не нужно», «то, что я только что просил, — отмени» — снять без модели (общий слой
        when.cancel_ask / cancel_pick, как на телефоне; стенд 17.12: модель говорила «отменила» и не отменяла). Одно
        подходящее — снимаем; на названное время нет ни одного — так и говорим, со списком; иначе (два равных, ничего по
        словам) — решает модель."""
        import done as D
        from when import cancel_ask, cancel_pick, human
        ask = cancel_ask(text)
        if not ask:
            return False
        items = []
        for x in self.reminders.items:
            if x.get("kind") in ("alarm", "timer", "job", "brief") or x.get("paused"):
                continue
            try:
                at = datetime.fromisoformat(x["at"])
                made = datetime.fromisoformat(x["created"]).timestamp() if x.get("created") else 0
            except (KeyError, ValueError):
                continue
            items.append({"id": x["id"], "text": str(x.get("text") or ""), "at": at, "created": made, "x": x})
        res, got = cancel_pick(items, ask, lambda title, desc: D._hit_ok(title, D.stems(desc), desc.split()))
        h, m, sure = ask.get("time") or (0, 0, True)
        at_time = [y for y in items if y["at"].minute == m and (y["at"].hour == h or (not sure and y["at"].hour % 12 == h % 12))]
        if res == "none" and ask.get("time") and items and not at_time:       # на это время нет ничего — так и говорим
            near = "; ".join(f"{human(y['at'])} — {y['text']}" for y in sorted(items, key=lambda y: y["at"])[:3])
            self._say_quick(f"На {h:02d}:{m:02d} напоминаний нет. Сейчас стоят: {near}.", text, via)
            return True
        if res != "one":
            return False
        x = got["x"]
        self.reminders.remove(x["id"])
        name = got["text"].strip()
        self.emit("tool", name="cancel_reminder", title="Напоминание: снять", status="done", args={"text": name}, detail=name, result="снято")
        log.info("🗑 Напоминание снято (без модели): %s", name)
        self._say_quick(f"Напоминание «{name}» ({human(got['at'])}) удалено.", text, via, acts=["cancel_reminder"])
        return True

    def _list_read_cmd(self, text, via=None, c=None):
        """«Что в списке покупок?», «прочитай список дел», «что купить?» — пункты списка сразу, без модели (03.12: у
        компьютера не было чтения списка — модель искала по заметкам). Списка-файла нет — решает модель (поищет).
        Узнаёт общий разбор «Заметок» (capture.parse, тот же на телефоне — 1.1.62)."""
        from capture import parse
        c = c or parse(text)
        if not c or c.get("op") != "list_read":
            return False
        title = c["name"]
        try:
            items = self.workspace.list_items(title)
        except WorkspaceError:
            items = None
        if items is None:
            return False
        if not items:
            msg = f"«{title}» пуст."
        else:
            msg = f"{title} — {len(items)}: " + ", ".join(items[:12]) + (" и другие." if len(items) > 12 else ".")
        log.info("📋 Список «%s» без модели: %d", title, len(items))
        self._say_quick(msg, text, via)
        return True

    PLAYING_RX = re.compile(r"(?:(?:а|скажи|подскажи)\s+)*(?:что\s+(?:сейчас\s+|это\s+|у\s+нас\s+)*(?:играет|звучит|за\s+(?:музыка|песня|станция|радио)(?:\s+играет)?)"
                            r"|какая\s+(?:сейчас\s+|это\s+)*(?:станция|радиостанция|музыка|песня)(?:\s+(?:играет|звучит))?|какое\s+(?:сейчас\s+|это\s+)*радио(?:\s+играет)?)(?:\s+сейчас)?")

    def _playing_cmd(self, text, via=None):
        """«Что сейчас играет?», «какая это станция?» — по плееру, без модели (03.12: уходило модели, а та не знает станции).
        Ничего не играет и не на паузе — False (решает модель: может, спрашивают про музыку в другой программе)."""
        t = re.sub(r"[?!.]+$", "", re.sub(r"\s+", " ", (text or "").strip().lower().replace("ё", "е")))
        t = re.sub(r"^(?:[а-я]+,|(?:лира|лера|эва|патрик))\s+", "", t)
        if not self.PLAYING_RX.fullmatch(t):
            return False
        st = self.radio.status() if getattr(self, "radio", None) is not None else {}
        if st.get("playing") and st.get("station"):
            msg = f"Играет «{st['station']}»."
        elif st.get("paused"):
            msg = f"На паузе «{st['paused']}». Скажите «играй» — продолжу."
        else:
            return False
        self._say_quick(msg, text, via)
        return True

    # №1410 (10.12): задача работала, человек написал «завершим» — ушло «просто разговором» (без действий), задача продолжила
    # и «постоянно обращалась к серверу». «Заверши / закончим / останови задачу / хватит работать» при одной идущей задаче —
    # программа останавливает её сама. Голое «стоп / хватит / останови» — не сюда (это музыка и речь)
    TASK_STOP_RX = re.compile(
        r"(?:(?:давай(?:те)?|ну|так|все|ладно|хорошо|ок|окей)[,\s]+)*"
        r"(?:(?:заверш(?:им|ай(?:те)?|и(?:те)?|аем|ить)|закончи(?:м|те)?|заканчива(?:й|йте|ем))"
        r"(?:\s+(?:эт[уо]|е[её]|задачу|работу|выполнение|вс[её]|на\s+этом|пока|с\s+этим|с\s+задачей))*"
        r"|(?:останови(?:те)?|прекрати(?:те)?|прекраща(?:й|йте|ем)|отмени(?:те)?)\s+(?:эту\s+|фоновую\s+|текущую\s+)?(?:задачу|работу|выполнение)"
        r"|хватит\s+работать|стоп\s+задач[аи])(?:[,\s]+(?:пожалуйста|спасибо))*")

    def _task_stop_cmd(self, text, via=None):
        """«Завершим», «останови задачу» — одна задача в работе (идёт, ждёт ответа или спит до времени): остановить без
        модели. Задач нет или их несколько — False (решает модель: какую)."""
        tm = getattr(self, "tasks", None)
        t = re.sub(r"[?!.…]+$", "", re.sub(r"\s+", " ", (text or "").strip())).lower().replace("ё", "е")
        if tm is None or not (self.TASK_STOP_RX.fullmatch(t) or self.TASK_STOP_RX.fullmatch(re.sub(r"^[а-я]+,\s*", "", t))):
            return False                                   # «Лира, заверши задачу» — обращение не мешает
        from tasks_base import ALIVE
        live = [x for x in list(getattr(tm, "tasks", {}).values()) if getattr(x, "status", "") in ALIVE and not x.data.get("parent")]
        if len(live) != 1:
            return False
        # ревью 1.1.68: «давай закончим, спасибо» — и прощание. Голый глагол — про задачу, только если она сейчас на виду:
        # спросила и ждёт ответа или работает и недавно (10 мин) рассказала о ходе; спящую (по расписанию) — только «останови задачу»
        named = re.search(r"задач|работ|выполнени", t)
        x0 = live[0]
        recent = time.time() - float(x0.data.get("progress_told_at") or 0) < 600 or time.monotonic() < getattr(self, "task_answer_until", 0.0)
        if not named and not (x0.status == "waiting" or (x0.status == "running" and recent)):
            return False
        x = tm.stop(x0.id)
        self.emit("tool", name="stop_task", title="Задачи: стоп", status="done", args={"name": x.title}, detail=x.title,
                  result=f"Задача «{x.title}» остановлена.")
        log.info("⏹ Задача остановлена по просьбе (без модели): %s", x.title)
        self._say_quick(f"Остановила задачу «{x.title}». Что успела — в «Задачах», там же её можно продолжить.", text, via,
                        acts=["stop_task"])
        return True

    REM_MOVE_RX = re.compile(r"(?:перенеси|передвинь|сдвинь|перемести|поменяй|измени)(?:те)?\s+(?:мо[её]\s+)?(?:напоминание\s+)?(?:(?:про|о|об)\s+)?"
                             r"(?P<what>.+?)\s+(?P<when>(?:на|в|во|к)\s+.*\d.*)")

    # класс фраз (tests/no_ask1466_test.py): о подтверждениях — названо прямо («подтверждения», «разрешения», «без вопросов»,
    # «всегда отвечай да») или вся фраза — «(больше) не спрашивай (меня) (каждый раз)»; «не спрашивай, а напиши» — не оно
    NO_ASK_RX = re.compile(r"(?:не\s+(?:надо\s+|нужно\s+)?(?:спрашивай|спрашивать|переспрашивай|переспрашивать|запрашивай|проси|"
                           r"просить)(?:те)?|(?:выполняй|делай|запускай|действуй|работай|продолжай)(?:те)?\s+(?:[а-я]+\s+){0,2}?без)\s+(?:(?:меня|у\s+меня|"
                           r"больше|каждый\s+раз)\s+)*(?:подтвержд\w+|разрешени\w+|вопрос\w*)|"
                           r"всегда\s+(?:отвечай|считай|ставь|говори)\s+[«\"]?да|"
                           r"^(?:(?:больше|впредь|дальше|пожалуйста|и|просто)\s+)*не\s+(?:надо\s+|нужно\s+)?(?:спрашивай|спрашивать|переспрашивай|"
                           r"переспрашивать)(?:те)?(?:\s+(?:меня|у\s+меня|каждый\s+раз|об\s+этом|постоянно|все\s+время|больше|пожалуйста))*$",
                           re.I)

    def _no_ask_cmd(self, text, via=None):
        """№1465, №1466, №1453 (13.12: «говорю „всегда отвечай да“ — соглашается, а через два сообщения снова спрашивает»):
        вопрос «Выполнить?» задаёт программа, а не модель, — правило модели его не отменяет. Отвечает программа и честно: что
        только что спрашивала (команда «только посмотреть» на этом компьютере, действие плагина) — дальше без вопроса; а
        удаление, отправку людям, оплату и команды, которые что-то меняют, спрашиваю всегда. -> True, если ответили."""
        t = re.sub(r"\s+", " ", (text or "").strip().lower().replace("ё", "е"))
        t = re.sub(r"^(?:[а-я]+,\s*)?", "", t).strip(" .!?,")       # «Лира, не спрашивай…»
        if len(t) > 160 or "?" in (text or "") or re.match(r"(?:почему|зачем|как|когда|а\s+почему)\b", t) or not self.NO_ASK_RX.search(t):
            return False
        last = getattr(self, "_last_ask", None) or {}
        # ревью 1.1.84: права без вопроса — только по ясной просьбе о подтверждениях («не спрашивай подтверждения», «всегда
        # отвечай да») и если на прошлый вопрос ответили «да»; «больше не спрашивай меня об этом» — объясняем, ничего не меняя
        # вся фраза — о подтверждениях (не «не проси разрешения у мамы»): после ключевых слов — только «пожалуйста / больше /
        # каждый раз / на это / на команды»
        tail_ = r"(?:\s+(?:пожалуйста|больше|каждый\s+раз|на\s+(?:это|команды|действия)|когда\s+выполняешь(?:\s+действи[ея])?))*"
        explicit = bool(re.fullmatch(r"(?:(?:лира|пожалуйста|и|просто|больше|впредь|дальше)\s+)*(?:не\s+(?:надо\s+|нужно\s+)?(?:спрашивай|"
                                     r"спрашивать|проси|просить|запрашивай)(?:те)?(?:\s+(?:у\s+)?меня)?\s+(?:подтвержд\w+|разрешени\w+)|"
                                     r"всегда\s+(?:отвечай|считай|ставь|говори)\s+[«\"]?да[»\"]?|(?:выполняй|делай|запускай)(?:те)?"
                                     r"(?:\s+(?:все|всё|команды|действия))?\s+без\s+(?:подтвержд\w+|вопрос\w*|разрешени\w+))" + tail_,
                                     re.sub(r"[,.!]", " ", t).split() and " ".join(re.sub(r"[,.!«»\"]", " ", t).split())))
        fresh = bool(last) and explicit and last.get("ok") and time.monotonic() - float(last.get("t") or 0) < 30 * 60
        if fresh and last.get("loc"):
            self.s.update({"tools": {"run_ask": "changes"}})
            log.info("💻 «%s» — команды «только посмотреть» дальше без вопроса", text)
            msg = ("Хорошо: команды, которые только смотрят — список файлов, чтение, поиск, — дальше выполняю без вопроса. Удаление, "
                   "запись и всё, что меняет компьютер, по-прежнему спрошу — это защита. Вернуть вопрос — студия → «Безопасность».")
        elif fresh and last.get("plug"):
            self.s.update({"tools": {"confirm": {last["name"]: False}}})
            log.info("🧩 «%s» — «%s» дальше без вопроса", text, last.get("title"))
            msg = (f"Хорошо: «{last.get('title')}» дальше делаю без вопроса. Вернуть вопрос — студия → «Безопасность».")
        elif fresh and last.get("ro") and last.get("server"):
            try:
                srv = self.toolbox.hooks["servers"]
                s_ = srv.find(last["server"])
                srv.update(s_["id"], {"ask": "changes"})
                msg = (f"Хорошо: на сервере «{s_.get('name')}» команды, которые только смотрят, дальше без вопроса; меняющие — "
                       "по-прежнему спрошу.")
            except Exception:  # noqa: BLE001
                return False
        else:
            msg = ("Спрашиваю «Выполнить?» не я по забывчивости — это защита программы, и правилом её не отменить. Без вопроса "
                   "могу выполнять команды, которые только смотрят, и действия плагинов: ответьте «всегда» на мой вопрос «Выполнить?» "
                   "— и это действие больше не спрошу. Удаление, отправку людям, оплату и команды, которые что-то меняют, спрашиваю "
                   "всегда. Настроить — студия → «Безопасность».")
        self._say_quick(msg, text, via)
        return True

    def _rem_move_cmd(self, text, via=None):
        """«Перенеси напоминание забрать ребёнка на 19:00», «перенеси звонок маме на завтра в 10» — без модели (03.12:
        уходило модели). Только когда названо время цифрами и подходит ровно одно напоминание; иначе — модели
        (у неё change_reminder и вопрос «какое?»). Повтор сохраняется — меняется только время этого раза."""
        import done as D
        from when import human, parse
        t = re.sub(r"[?!.]+$", "", re.sub(r"\s+", " ", (text or "").strip()))
        addr = r"^(?:(?!(?:перенеси|передвинь|сдвинь|перемести|поменяй|измени)(?:те)?,)[А-ЯЁа-яё]+,|(?:[Лл]ира|[Лл]ера|[Ээ]ва|[Пп]атрик))\s+"
        t = re.sub(addr, "", t)                         # «Слушай, …», «Лира, …» — обращение (глагол с запятой — не обращение)
        t = re.sub(r"\s*,?\s*\b(?:пожалуйста|плиз)\b\s*,?", " ", t, flags=re.I).strip()   # вежливость — не часть «что»
        t = re.sub(addr, "", t)
        day_corr = getattr(self, "_rem_day_corr", None)
        if day_corr and day_corr(t, text, via):
            return True
        if self._rem_from_to(t, text, via):
            return True
        if self.REM_FROM_TO_RX.fullmatch(t.lower().replace("ё", "е")):
            return False                     # «с 14:55 на 14:45», а какое — не ясно: решает модель, а не общее «на …» ниже
        return self._rem_move_any(t, text, via)    # 15.12: «перенеси X на …» — частный случай общего переноса

    # Владелец 15.12 (1.1.84, живой тест: «Там я оставлял напоминание про столик на 23 декабря, нужно перенести на 23 января» —
    # модель «перенесла» словами, не вызвав действия). Перенос — один слой, а не фраза: глагол переноса где угодно и в любой
    # форме («перенеси», «нужно перенести», «давай передвинем», «отложи»), новое время — после него («на 23 января»,
    # «на пятницу в 10»), какое напоминание — по словам и по старой дате, если её назвали («про столик на 23 декабря»).
    # Названа только дата — время прежнее. Класс фраз — tests/rem_move_any1215_test.py.
    MOVE_VERB_RX = re.compile(r"(?<![а-я])(?:перенес(?:ти|и|ите|ем|ём)|переноси(?:ть)?|передвин(?:уть|ь|ьте|ем)|сдвин(?:уть|ь|ьте|ем)|"
                              r"перемест(?:ить|и|ите)|отлож(?:ить|и|ите|им)|переставь|переставить|поменя(?:ть|й|йте)\s+(?:дату|день|время)|"
                              r"измени(?:ть)?\s+(?:дату|день|время))(?![а-я])")
    MOVE_WHEN_RX = re.compile(r"(?<![а-я])(?:на|в|во|к)\s+(?P<when>(?:\d|сегодня|завтра|послезавтра|понедельник|вторник|сред|четверг|пятниц|"
                              r"суббот|воскресень|следующ|через)[^,;]*)")
    MOVE_TIME_RX = re.compile(r"\d{1,2}[:.]\d{2}|(?<![а-я])в\s+\d{1,2}(?![\d.])|(?<![а-я])(?:утра|утром|вечера|вечером|дня|днём|днем|ночи|час\w*)(?![а-я])")
    MOVE_GENERIC = {"напо", "оста", "ставил", "там", "нужн", "надо", "можн", "давай", "пожа", "пере", "это", "мне", "меня", "моё", "мое",
                    "свое", "своё", "дату", "день", "врем", "дека", "янва", "февр", "март", "апре", "июня", "июля", "авгу", "сент",
                    "октя", "нояб", "сего", "завт", "посл", "поне", "втор", "сред", "четв", "пятн", "суббо", "суб", "вос"}

    # стенд 16.12: «передвинь стоматолога на час позже», «сдвинь минут на 20 позже» (стало 12:16), «на полчаса раньше» —
    # сдвиг от старого времени этого напоминания, а не «через час» от сейчас
    MOVE_REL_RX = re.compile(r"(?<![а-я])(?:(?:на\s+)?(?P<n>\d{1,3})\s*(?P<u>минут\w*|мин|час\w*)|(?P<u3>минут\w*|час\w*)\s+на\s+(?P<n3>\d{1,3})|"
                             r"(?:на\s+)?(?P<w>часик|час|полчаса|полтора\s+часа|пару\s+часов|пару\s+минут))\s+"
                             r"(?P<dir>позже|попозже|раньше|пораньше)(?![а-я])")
    # «перенеси обратно на 15:00» сразу после «напомни …», без предмета: о только что поставленном (стенд 16.12: «Нет. Зачем ты
    # поставила на 16? Перенеси обратно на 15:00» — модель говорила «перенесла», не перенеся). Слова-связки — не предмет
    MOVE_FILLER = {"нет", "заче", "ты", "пост", "ой", "стоп", "обра", "тогд", "лучш", "его", "ее", "её", "эту", "этот", "так", "вот",
                   "слуш", "лира", "а", "и", "ну", "сраз", "може", "мож", "плиз", "ведь", "же", "не", "хоч", "хочу", "прос", "проси", "дава"}

    def _rem_move_any(self, t, text, via):
        """Перенос напоминания любой фразой (см. MOVE_VERB_RX): одно подходящее — переносим без модели, иначе False."""
        import done as D
        from when import human, parse, _num_words
        low = t.lower().replace("ё", "е")
        mv = self.MOVE_VERB_RX.search(low)
        if not mv:
            return False
        after, before = _num_words(low[mv.end():]), low[:mv.start()]
        if re.search(r"(?<![а-я])(?:папк|файл|календар|встреч\w*\s+в\s+календар)", low):
            return False
        rel, r, mw, bare = self.MOVE_REL_RX.search(after), None, None, None
        if rel:
            n = rel.group("n") or rel.group("n3")
            u = rel.group("u") or rel.group("u3") or ""
            wv = rel.group("w") or ""
            mins = (int(n) * (60 if u.startswith("час") else 1) if n else
                    {"полчаса": 30, "пару минут": 2, "пару часов": 120}.get(re.sub(r"\s+", " ", wv), 90 if wv.startswith("полтора") else 60))
            if not 0 < mins <= 24 * 60:
                return False
            shift = timedelta(minutes=mins if rel.group("dir") in ("позже", "попозже") else -mins)
            cut = rel.start()
        else:
            mw = self.MOVE_WHEN_RX.search(after)
            if not mw:
                return False
            # «обратно на 15» — час, а не 15-е число (стенд 16.12): голое число 0–23 после «на» без месяца и дня
            bare = re.fullmatch(r"(\d{1,2})(?:\s+час\w*)?", mw.group("when").strip(" .,"))
            if bare and not re.match(r"перен|обратн", mv.group(0) + " " + after[:mw.start()].strip()) and "обратно" not in after[:mw.start()]:
                return False                          # «отложи на 10», «сдвинь на 20» — минуты или часы? решает модель (ревью 1.1.90)
            r = parse("напомни в " + bare.group(1) + ":00 ж") if bare and int(bare.group(1)) < 24 else parse("напомни " + mw.group("when") + " ж")
            if not r or r.get("repeat") or r.get("kind") != "reminder" or not r.get("at"):
                return False
            cut = mw.start()
        now = datetime.now()
        old_day = None
        mo = re.search(r"(?<![а-я])(?:на|в|во|с|со)\s+((?:\d{1,2}\s+[а-я]+|сегодня|завтра|послезавтра|понедельник|вторник|среду|четверг|"
                       r"пятницу|субботу|воскресенье)(?:\s+\d{4})?)", before)
        if mo:
            d = _day_of_ask(mo.group(1), now)
            old_day = d[0] if d else None
        words = [w for w in D.stems(re.sub(r"\d+", " ", before + " " + after[:cut])) if w not in self.MOVE_GENERIC and w[:3] not in ("напо",)]
        raw = [x for x in re.split(r"[^a-zа-я0-9]+", (before + " " + after[:cut]).replace("ё", "е")) if 2 < len(x) <= 5]
        sc, recent = [], []
        for x in self.reminders.items:
            if x.get("kind") in ("alarm", "timer", "job", "brief") or x.get("paused") or x.get("repeat"):
                continue
            try:
                at = datetime.fromisoformat(str(x.get("at")))
            except (TypeError, ValueError):
                continue
            if at <= now:
                continue
            s = D._hit_ok(x.get("text"), words, raw) if words else 0.0
            if old_day is not None and at.date() == old_day:
                s += 1.0
            if s > 0:                                  # совпало хоть одно слово-предмет (_hit_ok) или старая дата
                sc.append((s, at, x))
            try:
                made = datetime.fromisoformat(str(x.get("created")))
            except (TypeError, ValueError):
                made = None
            if made and now - made <= timedelta(minutes=15):
                recent.append((made, at, x))
        sc.sort(key=lambda p: -p[0])
        if not sc and len(recent) == 1 and not [w for w in words if w not in self.MOVE_FILLER and w[:4] not in self.MOVE_FILLER]:
            sc = [(1.0, recent[0][1], recent[0][2])]    # без предмета — единственное поставленное за 15 минут; два — неясно
        if not sc or (len(sc) > 1 and sc[1][0] == sc[0][0]):
            return False
        _, at, x = sc[0]
        if rel:
            new = at + shift
        elif bare:                                     # «на 15» — 15:00 того же дня; «на 8» вечером — 20:00 (полдня — как было)
            h = int(bare.group(1))
            new = datetime.combine(at.date(), datetime.min.time()).replace(hour=h + 12 if h < 12 and at.hour >= 12 else h)
            if new.hour == at.hour:
                return False                          # «перенеси на 10», а было 22:00 — тот же час: что имели в виду — решает модель
        elif self.MOVE_TIME_RX.search(mw.group("when")):
            # время без дня («обратно на 15:00») — тот же день, что был; с днём — названный день
            new = r["at"] if _day_of_ask(mw.group("when"), now) else datetime.combine(at.date(), r["at"].time())
        else:
            new = datetime.combine(r["at"].date(), at.time())
        new = new.replace(microsecond=0)
        if new <= now:
            return False
        y = self.reminders.update(x["id"], {"at": new.isoformat(timespec="seconds")})
        name = str((y or x).get("text") or "").strip()
        self.emit("tool", name="change_reminder", title="Напоминание: изменить", status="done", args={"text": name, "when": human(new)},
                  detail=name, result=human(new))
        log.info("⏰ Напоминание перенесено (без модели, любая фраза): %s %s → %s", name, at, new)
        self._say_quick(f"Перенесла: «{name}» — {human(new)}.", text, via, acts=["change_reminder"])
        return True

    REM_FROM_TO_RX = re.compile(r"(?:перенеси|передвинь|сдвинь|перемести|поменяй|измени)(?:те)?\s+(?P<what>.*?)\s*"
                                r"с\s+(?P<a>\d{1,2})[:.](?P<am>\d{2})\s+на\s+(?P<b>\d{1,2})[:.](?P<bm>\d{2})")

    # №1481 (владелец 14.12): «напомни не в 18 часов, а лучше в 22», «не на 18, а на 22», «давай не в 7 а в 8:30» — поправка
    # времени только что поставленного: то же, что «перенеси с 18:00 на 22:00» (класс фраз — tests/rem_fix1481)
    REM_CORR_RX = re.compile(r"(?:(?:напомни|поставь)(?:те)?\s+)?(?:мне\s+)?(?:давай(?:те)?\s+)?(?P<what>.*?)\s*(?:(?<=\s)|^)не\s+(?:в|во|на|к)\s+"
                             r"(?P<a>\d{1,2})(?:[:.](?P<am>\d{2}))?(?:\s*час\w*)?(?:\s+(?:вечера|дня|утра))?\s*,?\s*а\s+"
                             r"(?:лучше\s+|давай(?:те)?\s+|можно\s+|надо\s+)?(?:в|во|на|к)\s+(?P<b>\d{1,2})(?:[:.](?P<bm>\d{2}))?"
                             r"(?:\s*час\w*)?(?:\s+(?P<bs>вечера|дня|утра))?")

    # стенд 16.12: «ой, стоп. Не надо мне на 13:48. Посылка должна быть на 13:10, ничего больше не трогай», «не ставь на 7,
    # давай на 8» — та же поправка, без «а»: «не надо на A» и дальше «на B»
    # ревью 1.1.90: только о только что поставленном (_rem_from_to: за 15 минут), связка между A и B — короткая, и не «на 7
    # человек», «на 7 марта» («мне не нужно к 7 на работу, к 9 пойду» переносило давнее напоминание на 21:00)
    _NOT_HOUR = r"(?!\s*(?:человек|чел|раз|штук|шт|рубл|руб|доллар|евро|минут|январ|феврал|март|апрел|ма[йя]|июн|июл|август|сентябр|октябр|ноябр|декабр))"
    REM_NOTNEED_RX = re.compile(r"(?P<what>.{0,40}?)\s*(?:(?<=\s)|^)не\s+(?:надо|нужно|ставь|ставьте)\s+(?:мне\s+)?(?:в|во|на|к)\s+"
                                r"(?P<a>\d{1,2})(?:[:.](?P<am>\d{2}))?(?!\d|[:.]\d)" + _NOT_HOUR + r"[^\d]{0,60}?(?<![а-я])(?:в|во|на|к)\s+"
                                r"(?P<b>\d{1,2})(?:[:.](?P<bm>\d{2}))?(?!\d|[:.]\d)" + _NOT_HOUR +
                                r"(?:\s*час\w*)?(?:\s+(?P<bs>вечера|дня|утра))?[^\d]{0,40}")

    # №1481 (15.12): «напомни не завтра, а в пятницу», «не сегодня, а завтра» — поправка ДНЯ только что поставленного: время то же
    _DAY_W = r"(?:сегодня|завтра|послезавтра|(?:в|во)\s+[а-я]+|\d{1,2}\s+[а-я]+)"
    REM_DAY_CORR_RX = re.compile(r"(?:(?:напомни|поставь)(?:те)?\s+)?(?:мне\s+)?(?:(?:давай(?:те)?|нет|ой)\s*,?\s+)*не\s+(?P<a>" + _DAY_W +
                                 r")\s*,?\s*а\s+(?:лучше\s+|давай(?:те)?\s+|можно\s+|надо\s+)?(?P<b>" + _DAY_W + r")")

    def _rem_day_corr(self, t, text, via):
        """«Не завтра, а в пятницу» сразу после «напомни завтра в 9 …» — то самое напоминание (поставлено за 15 минут, на день
        «а») — на день «б» в то же время, без модели. Дни разбирает тот же when._day, что «напомни …»; не дни («не в 9, а в
        10») — False (это _rem_from_to). Подходящих нет или новое время прошло — False (решает модель)."""
        from when import human
        m = self.REM_DAY_CORR_RX.fullmatch(t.lower().replace("ё", "е").strip(" .!"))
        if not m:
            return False
        now = datetime.now()
        da, db = _day_of_ask(m.group("a"), now), _day_of_ask(m.group("b"), now)
        if not da or not db or da[0] == db[0]:
            return False
        near = []
        for x in self.reminders.items:
            if x.get("kind") in ("alarm", "timer", "job", "brief") or x.get("paused") or x.get("repeat"):
                continue
            try:
                at, made = datetime.fromisoformat(str(x.get("at"))), datetime.fromisoformat(str(x.get("created")))
            except (TypeError, ValueError):
                continue
            if at.date() == da[0] and now - made <= timedelta(minutes=15):
                near.append((made, x, at))
        if not near:
            return False
        near.sort(key=lambda p: p[0])
        _, x, at = near[-1]                                # последнее поставленное — о нём и речь
        new = datetime.combine(db[0], at.time())
        if new <= now:
            return False
        y = self.reminders.update(x["id"], {"at": new.isoformat(timespec="seconds")})
        name = str((y or x).get("text") or "").strip()
        self.emit("tool", name="change_reminder", title="Напоминание: изменить", status="done", args={"text": name, "when": human(new)},
                  detail=name, result=human(new))
        log.info("⏰ Напоминание: день поправлен (без модели): %s %s → %s", name, at, new)
        self._say_quick(f"Перенесла: «{name}» — {human(new)}.", text, via, acts=["change_reminder"])
        return True

    def _rem_from_to(self, t, text, via):
        """Владелец 05.12: «перенеси время выхода на автобус сегодня с 14:55 на 14:45» — старое время само говорит, какое
        напоминание: ближайшее в 14:55 (за сутки вперёд). Одно такое (или одно из них подходит по словам) — переносим на 14:45
        того же дня, без модели. Иначе — False (решает модель; set_reminder при «перенеси» и там станет переносом)."""
        import done as D
        from when import human
        m = self.REM_FROM_TO_RX.fullmatch(t.lower().replace("ё", "е"))
        corr = notneed = None
        if not m:
            m = corr = self.REM_CORR_RX.fullmatch(t.lower().replace("ё", "е"))
            if not m:
                m = corr = notneed = self.REM_NOTNEED_RX.fullmatch(t.lower().replace("ё", "е"))
            if not m:
                return False
        a, b = (int(m.group("a")), int(m.group("am") or 0)), (int(m.group("b")), int(m.group("bm") or 0))
        if not (a[0] < 24 and a[1] < 60 and b[0] < 24 and b[1] < 60):
            return False
        now = datetime.now()
        # стенд 10.12 (Qwen, rem_move1205 2/5): «перенеси выход на автобус ЗАВТРА с 14:55 на 14:45» в 13:55 — до напоминания
        # 25 часов, окно «сутки вперёд» его не видело, и переносила модель (или говорила «перенесла», не перенеся). День в
        # просьбе (сегодня / завтра / в пятницу / 12 декабря) — тот самый день; без дня — ближайшее за неделю
        what = m.group("what")
        dd = _day_of_ask(what, now)
        if dd:
            what = (what[:dd[1][0]] + " " + what[dd[1][1]:]).strip()
        near = []
        for x in self.reminders.items:
            if x.get("kind") in ("alarm", "timer", "job", "brief") or x.get("paused"):
                continue
            try:
                at = datetime.fromisoformat(str(x.get("at")))
            except (TypeError, ValueError):
                continue
            # поправка «не в 7, а в 8» говорит часы без «утра/вечера»: 7 — это и 7:00, и 19:00
            hit = (at.hour, at.minute) == a or (corr is not None and a[0] < 12 and (at.hour, at.minute) == (a[0] + 12, a[1]))
            if notneed is not None:                   # «не надо на 13:48 …» — только о только что поставленном
                try:
                    if now - datetime.fromisoformat(str(x.get("created"))) > timedelta(minutes=15):
                        continue
                except (TypeError, ValueError):
                    continue
            if hit and at >= now - timedelta(minutes=1) and \
                    (at.date() == dd[0] if dd else at <= now + timedelta(days=7)):
                near.append((x, at))
        w = D.stems(what)
        if len(near) > 1 and w:
            near = [p for p in near if D._hit_ok(p[0].get("text"), w) >= 0.5] or near
        if len(near) != 1:
            return False
        x, at = near[0]
        if corr is not None and b[0] < 12 and at.hour >= 12 and corr.group("bs") != "утра":   # «не в 18, а в 9» — 21:00, тот же вечер
            b = (b[0] + 12, b[1])
        new = at.replace(hour=b[0], minute=b[1], second=0, microsecond=0)
        # через полночь («с 00:05 на 23:55» — на 10 минут раньше, а не почти на сутки позже): ближайший к старому времени
        new = min((new + timedelta(days=d) for d in (-1, 0, 1)), key=lambda c: abs((c - at).total_seconds()))
        if new <= now:
            return False
        y = self.reminders.update(x["id"], {"at": new.isoformat(timespec="seconds")})
        name = str((y or x).get("text") or "").strip()
        self.emit("tool", name="change_reminder", title="Напоминание: изменить", status="done", args={"text": name, "when": human(new)},
                  detail=name, result=human(new))
        log.info("⏰ Напоминание перенесено (без модели, «с … на …»): %s %s → %s", name, at, new)
        self._say_quick(f"Перенесла: «{name}» — {human(new)}.", text, via, acts=["change_reminder"])
        return True

    NOTES_SHOW_RX = re.compile(r"(?:(?:покажи|открой|прочитай|выведи|какие|что)\s+)?(?:(?:у\s+меня\s+)?(?:есть\s+)?(?:в\s+)?)?(?:мои\s+|все\s+)?"
                               r"(?:заметк(?:и|ах))(?:\s+(?:у\s+меня|есть))?")

    def _notes_show_cmd(self, text, via=None):
        """«Что у меня в заметках?», «покажи заметки» — сколько и последние три названия, без модели (как на телефоне;
        03.12: на компьютере уходило модели). Заметки — файлы папки «Заметки», новые сверху."""
        t = re.sub(r"[?!.]+$", "", re.sub(r"\s+", " ", (text or "").strip().lower().replace("ё", "е")))
        t = re.sub(r"^(?:[а-я]+,|(?:лира|лера|эва|патрик))\s+", "", t)
        if not self.NOTES_SHOW_RX.fullmatch(t):
            return False
        try:
            base = self.workspace.safe("Заметки")
            fs = sorted((p for p in base.rglob("*") if p.is_file() and p.suffix.lower() in (".md", ".txt")
                         and not any(x.startswith(".") for x in p.relative_to(base).parts)), key=lambda p: -p.stat().st_mtime)
        except (OSError, WorkspaceError):
            return False
        k = len(fs)
        if not k:
            msg = "Заметок пока нет. Скажите: «запиши в заметки…»"
        else:
            w = "заметка" if k % 10 == 1 and k % 100 != 11 else "заметки" if k % 10 in (2, 3, 4) and k % 100 not in (12, 13, 14) else "заметок"
            names = [" ".join(p.stem.split()[:5]) for p in fs[:3]]
            msg = f"Вот ваши заметки — {k} {w}, новые сверху: " + ", ".join(f"«{x}»" for x in names) + (" и другие." if k > 3 else ".")
        self._say_quick(msg, text, via)
        return True

    # стенд 16.12: «Удали заметку «Проверка моста»», «удали заметку про Гродно» — модель звала delete_files (часто без путей) и
    # просила подтвердить; заметки и так уходят в корзину. Одна заметка подходит по названию — в корзину сразу, честно сказав,
    # что её можно вернуть; несколько или ни одной — решает модель (класс — tests/notes1216_test.py)
    def _note_del_cmd(self, text, via=None):
        """«Удали заметку про Гродно», «у меня где-то была заметка про Гродно… удали её» — общий слой с телефоном
        (capture.parse_del / note_pick ↔ noteparse.js; стенд 17.12: 0 из 10 у модели). Одна заметка подходит по названию —
        в корзину сразу, честно сказав, что её можно вернуть; несколько или ни одной — решает модель."""
        from capture import parse_del, note_pick
        d = parse_del(text)
        if not d:
            return False
        notes = self.workspace.notes(limit=100000)
        k = note_pick([str(n.get("title") or "") for n in notes], d["what"])
        if k is None:
            return False
        n = notes[k]
        try:
            self.workspace.remove(n["path"])
        except WorkspaceError as e:
            self._say_quick(f"Заметку «{n.get('title')}» не удалила: {e}.", text, via)
            return True
        self.emit("tool", name="delete_note", title="Заметка: удалить", status="done", args={"path": n["path"]}, detail=n.get("title"),
                  result="в корзине")
        log.info("🗑 Заметка в корзину (без модели): %s", n["path"])
        self._say_quick(f"Удалила заметку «{n.get('title')}» — она в корзине, вернуть можно оттуда.", text, via, acts=["delete_note"])
        return True

    def _list_del_cmd(self, text, via=None, c=None):
        """«Вычеркни молоко из списка покупок», «удали хлеб и сыр из покупок» — пункты из списка сразу, без модели (03.12:
        уходило модели, а та правила файл как придётся). Списка или пункта нет — решает модель. Узнаёт общий разбор
        «Заметок» (capture.parse)."""
        from capture import parse
        c = c or parse(text)
        if not c or c.get("op") != "list_del":
            return False
        title, items = c["name"], c["items"]
        try:
            r = self.workspace.list_remove(title, items)
        except WorkspaceError as e:
            self._say_quick(str(e)[:1].upper() + str(e)[1:] + ".", text, via)
            return True
        if not r or not r[1]:
            return False
        self.emit("note_saved", kind="list", title=title, path=r[0], text=", ".join(r[1]))
        log.info("✂ Вычеркнула из «%s»: %s", title, "; ".join(r[1]))
        self._say_quick(f"Вычеркнула из «{title}»: {', '.join(r[1])}.", text, via)
        return True

    def _note_folder(self, name):
        """«в папку работу» — уже есть «Работа»: та же, что на телефоне (13-notes.js folderName) — без учёта регистра или
        по первым пяти буквам; иначе — как сказано."""
        f = re.sub(r"\s+", " ", re.sub(r'[\\/:*?"<>|«»]+', " ", str(name or ""))).strip()[:40]
        if not f:
            return ""
        try:
            have = [p.name for p in self.workspace.safe("Заметки").iterdir() if p.is_dir()]
        except (OSError, WorkspaceError):
            have = []
        lo = f.lower()
        return next((x for x in have if x.lower() == lo), None) or next((x for x in have if len(f) >= 5 and x.lower()[:5] == lo[:5]),
                                                                    f[:1].upper() + f[1:])     # точное совпадение — главнее

    def _capture(self, c, said, via=None):
        """Заметка, пункт списка или факт о пользователе — сразу в папку ассистента, без модели."""
        if c["op"] == "list_del":
            return self._list_del_cmd(said, via, c)
        if c["op"] == "list_read":
            return self._list_read_cmd(said, via, c)
        if c["op"] == "list_more":                    # «и ещё туда же яйца» — в тот список, куда только что добавляли (стенд 16.12)
            last = getattr(self, "_list_last", None)
            if not last or time.time() - last[1] > (30 * 60 if c.get("there") else 5 * 60):
                return False                          # какой список — не ясно: решает модель
            c = {"op": "list", "name": last[0], "items": c["items"]}
        try:
            if c["op"] == "note":
                rel = self.workspace.save_note(c["title"], c["text"], self._note_folder(c.get("folder") or ""))
                got = "/".join(Path(rel).parts[1:-1])          # куда легла на самом деле («Задачи», «Финансы» — в корень «Заметок»)
                msg = f"Записал в папку «{got}»: «{c['title']}»." if got else f"Записал: «{c['title']}»."
                card = {"kind": "note", "title": c["title"], "path": rel, "text": c["text"]}
            elif c["op"] == "list":
                rel, new = self.workspace.list_add(c["name"], c["items"])
                self._list_last = (c["name"], time.time())
                msg = (f"Добавил в «{c['name']}»: {', '.join(new)}." if new else f"Это уже есть в «{c['name']}».")
                msg += _list_now(self.workspace.list_items(c["name"]), new)
                card = {"kind": "list", "title": c["name"], "path": rel, "text": ", ".join(c["items"])}
            else:
                msg = self.workspace.remember(c["fact"])
                if c.get("day") and msg != "Это я уже знаю.":     # план с датой — назвать её: человек сразу слышит, как поняли
                    from when import human
                    day = re.sub(r",?\s+в\s+\d{1,2}:\d\d$", "", human(datetime.combine(c["day"], datetime.min.time())))
                    msg = f"Запомнил — {day}."
                rel = "Память/Обо мне.md"
                card = {"kind": "fact", "title": "Память о вас", "path": rel, "text": c["fact"]}
        except WorkspaceError as e:
            if "заперта" in str(e):                   # 05.11: список заперт — честно, без модели
                self._say_quick(f"Заметка «{c.get('name') or c.get('title')}» заперта — сначала откройте замок.", said, via)
                return True
            log.info("Быстрая заметка не записалась (%s) — спрошу модель", e)
            return False
        log.info("📝 %s → %s", c["op"], rel)
        self.emit("note_saved", **card)
        self._say_quick(msg, said, via)
        return True

    def _say_quick(self, msg, said, via=None, then=None, note=None, acts=None, keep=True):
        """Ответить одной фразой без модели (поставил напоминание, записал заметку) и запомнить в разговоре.
        then() — когда фраза сказана (и если её не перебили): «спрячься» прячет виджет уже после «Прячусь».
        note — как получен ответ (расчёт с числами): только в историю, чтобы на «как ты посчитал?» модель знала."""
        msg = self._g(msg)                                  # в роде персонажа: «Выключила музыку»
        log.info("⚡ %s → %s", redact(said), redact(msg))      # быстрый ответ без модели — тоже в журнал
        self._last_quick = (said, time.monotonic())          # «а теперь?» / «ещё раз» сразу после — повторить (engine_answer.ask)
        if via:
            via["done"](msg)
            # из мессенджера — тоже в разговор: иначе на «а теперь?» модель не знает, о чём речь (24.10)
            self.history += [{"role": "user", "content": said, "t": time.time()}, {"role": "assistant", "content": msg, "who": self.s.get("persona"), "quick": True}]
            self._conv_after()
            return
        self.emit("heard", text=said)
        self.emit("answer", text=msg, done=True)
        q = queue.Queue()
        q.put(msg)
        q.put(None)
        with self._turn_lock:
            self._cancel_locked()
            self.turn_n += 1
            turn = Turn(self.turn_n)
            self.turn = turn
        if keep:                                         # keep=False — ход игры («Морской бой»): в разговор не пишем
            # в разговор — сразу, а не после озвучки (экзамен ПК 0.81.1: «17% от 2350 — 399,5», следующий вопрос «объясни, как
            # посчитал» пришёл раньше, чем фраза договорилась, — и модель ответила «я ничего не считал, мы только начали»)
            self.history += [{"role": "user", "content": said, "t": time.time()}, {"role": "assistant", "content": msg + (f" (Расчёт: {note}.)" if note else ""),
                                                             "who": self.s.get("persona"), "quick": True, **({"acts": list(acts)} if acts else {})}]
            self._conv_after()

        # 02.12, 20:22 (владелец: «„Лира, включи музыку“ — спрашивает какую, отвечаю — не слушает; снова прошу — снова
        # спрашивает»): быстрый ответ-вопрос («Какую музыку включить?») закрывал разговор — ответ без имени не слышали.
        # Спросили — ждём ответ, как после вопроса модели (engine_answer: «ваша очередь»), не меньше 8 с
        mic_ok = not getattr(self, "muted", False) and not getattr(self, "_mic_pause", 0)
        ask_back = bool(re.search(r"\?(?:\s|$)", msg)) and mic_ok
        # «Базовый разговор» (02.12): быстрый ответ держит разговор, как ответ модели («какая погода?» — «а завтра?» без
        # имени). Кроме: играет музыка (в микрофоне — песня, а не человек), «спасибо» / сон (then), ход игры (keep=False)
        talk_on = keep and then is None and mic_ok

        def run():
            self._speak_worker(turn, q)
            radio = getattr(self, "radio", None)                # «Включаю …» — к концу фразы станция уже играет
            music = radio is not None and bool(getattr(radio, "playing", False) or getattr(radio, "station", None))
            live = not turn.cancel.is_set() and time.monotonic() >= getattr(self, "_echo_until", 0.0) and not (music and not ask_back)
            secs = float(self.s.get("audio", "follow_up_seconds") or 0)
            secs = max(8.0, secs) if ask_back else secs if talk_on else 0.0
            wait = live and secs > 0
            with self._turn_lock:
                if self.turn is turn:
                    self.turn = None
                    if wait:
                        self.follow_up_until = time.monotonic() + secs
                        self._follow_win = (time.monotonic(), self.follow_up_until)   # №1421: и после быстрого ответа
                        if ask_back:
                            self._invited_until = self.follow_up_until + 30
                    self.set_state("listening" if wait else "idle")
            if wait:
                self.emit("turn", seconds=round(secs, 1))          # «ваша очередь», как после ответа модели
            if then and not turn.cancel.is_set():
                then()
        threading.Thread(target=run, daemon=True).start()
