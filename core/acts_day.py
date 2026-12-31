"""Деньги и календарь (часть Engine, чистое ядро 1.0.16): «купил … за …», валюта, «Заботливая память», вопросы о планах
(agenda_context), всё по дням месяца (calendar_month)."""
from engine_base import *  # noqa: F401,F403 — общие импорты и помощники движка
from acts_base import ROUTINE_HEAD



MONEY_ANSWER_NOT = re.compile(r"^(?:напомни|поставь|разбуди|будильник|таймер|включи|выключи|открой|найди|позвони|отправь|напиши|"
                              r"скажи|сколько|какая|какой|какие|что|как|где|когда|почему|запиши\s+в\s+заметк|добавь\s+в\s+список)", re.I)


MONEY_ANSWER_TIME = re.compile(r"(?<![а-яё])(?:через|минут[а-яё]*|час[а-яё]*|утра|вечера|ночи|дня|купи|купить|перезвон[а-яё]*)(?![а-яё])", re.I)


def money_answer(text):
    """Ответ на «какую сумму записать?» (1.1.65): короткий, с суммой и не другая просьба («напомни через 5 минут…» — нет).
    Одинаково с 11-commands.js moneyAnswer на телефоне."""
    from money import amounts_in
    s = " ".join(str(text or "").split())
    return len(s.split()) <= 8 and not MONEY_ANSWER_NOT.match(s) and not MONEY_ANSWER_TIME.search(s) and bool(amounts_in(s))

class DayMixin:
    # ---------- деньги: «купил … за …», «получил зарплату …», «сколько я потратил …» ----------

    def _default_currency(self):
        """Валюта из настроек («Календарь» → «Деньги» → «Валюта»), иначе — страна из настроек системы."""
        c, auto = (self.s.get("money", "currency") or "").strip().upper(), self._auto_currency()
        return c or auto

    def _auto_currency(self):
        """«Как в системе»: сначала валюта, в которой человек сам ведёт деньги (Money.usual_currency — записи общие для его
        устройств, 12.12: на Mac с другим поясом выходили российские рубли), потом догадка по системе (регион Windows, язык
        и формат, часовой пояс; №422) — она считается раз за запуск."""
        m = getattr(self, "money", None)
        from money import RUB_HOME, region_currency
        if getattr(self, "_auto_cur", None) is None:
            self._auto_cur = region_currency("RUB")
        try:
            own = m.usual_currency(home=self._auto_cur) if m is not None else ""
        except Exception:  # noqa: BLE001
            own = ""
        # выбрана не своя валюта (Минск, доллары) — «рубли» всё равно свои: белорусские; в Украине — гривны (рецензия 1.2.24)
        RUB_HOME[0] = next((c for c in (own, self._auto_cur) if c in ("BYN", "UAH")), "RUB")
        return own or self._auto_cur

    def _money_cmd(self, text, via=None):
        """Записать доход/расход, отменить последнюю запись (не старше 3 дней) или ответить «сколько потратил».
        -> True, если фраза разобрана и ответ дан без модели."""
        from money import fmt, parse, parse_more
        from money import CURRENCIES, currency_cmd, RUB_HOME
        cc = currency_cmd(text, "BYN" if "BYN" in (self._default_currency(), self._auto_currency()) else RUB_HOME[0])
        if cc:                                             # «валюта по умолчанию — рубли» (№1581): раньше отвечала «хорошо», а настройка оставалась прежней
            self.s.update({"money": {"currency": cc}})
            self.emit("settings", settings=self.s.snapshot())
            self._say_quick(f"Хорошо. Валюта — {cc} ({CURRENCIES[cc][0]}): в ней записываю, если другая не названа.", text, via)
            return True
        c = parse(text, self._default_currency())
        last = getattr(self, "_money_last", None)
        if not c and last and time.time() - last["ts"] < 15 * 60:
            c = parse_more(text, last, self._default_currency())      # «И ещё 1250 на кафе» — следом за записью
        # 1.1.65: спросили «какую сумму записать?» — ответ («26 рублей, магазин») — это трата
        if (not c or c["op"] == "query") and time.time() - getattr(self, "_money_wait", 0) < 180 and money_answer(text):
            a_ = parse("запиши в расходы " + text, self._default_currency())   # только запись — не «как дела?» и не новый вопрос
            if a_ and a_["op"] in ("add", "multi"):
                c = a_
        if not c:
            return False
        if c["op"] == "ask":                            # «запиши в расходы» без суммы (№1401: стало заметкой «В расходы»)
            # №1374: «отлично, добавь в мои расходы» сразу после «чек из Евроопта, итого 21 руб.» — сумма уже прозвучала:
            # решает модель (запись пройдёт проверку суммы по прошлому обмену), а не вопрос «какую сумму?» (ревью 1.1.66)
            from money import amounts_in
            if time.monotonic() - float(getattr(self, "last_turn_time", 0) or 0) < 600 and any(
                    amounts_in(str(m.get("content") or "")) for m in (getattr(self, "history", None) or [])[-2:]
                    if isinstance(m.get("content"), str) and not str(m.get("content")).startswith("Какую сумму записать")):
                return False
            self._money_wait = time.time()
            self._say_quick("Какую сумму записать и на что? Например: «26 рублей, магазин». Или пришлите фото чека.", text, via)
            return True
        self._money_wait = 0
        if c["op"] == "fix":
            return self._money_fix(c, text, via)
        if c["op"] == "add":
            from money import again
            more = again(text) or re.search(r"(?<![а-яё])(?:ещ[её]|плюс)(?![а-яё])", str(text or "").lower())
            # 15.12 (пакет 1481): «потратил на гугл 20 рублей», следом «…20 долларов» — та же трата в другой валюте: это
            # поправка, а не вторая запись (было: две)
            from money import CUR_IN
            # ревью 1.1.84: валюту меняем, только если её назвали явно («…20 долларов»), и рубли с рублями — не поправка
            named = bool(re.search(CUR_IN, str(text or "").lower()))
            re_ = None if more or not named or not hasattr(self.money, "respelled") else \
                self.money.respelled(c["kind"], c["amount"], c["currency"], c["date"], c["note"])
            if re_ and {str(re_.get("currency")).upper(), str(c["currency"]).upper()} == {"BYN", "RUB"}:
                re_ = None
            if re_:
                y = self.money.update(re_["id"], {"currency": c["currency"]})
                self.emit("money_saved", **y)
                self._money_last = {"ts": time.time(), "kind": y["kind"], "currency": y["currency"], "category": y["category"]}
                self._say_quick(f"Исправил валюту: {fmt(y['amount'], y['currency'])} — {self._money_what(y)} (было "
                                f"{fmt(re_['amount'], re_['currency'])}). Второй записи нет.", text, via)
                return True
            # та же трата слово в слово через минуту (не расслышал ответ, повторил) — не дубль, как у модели (money_no_dup1401)
            tw = None if more or not hasattr(self.money, "twin") else self.money.twin(c["kind"], c["amount"], c["currency"], c["date"], c["note"] or text)
            if tw:
                hm = time.strftime("%H:%M", time.localtime(float(tw.get("created") or 0)))
                kw = "доход" if tw["kind"] == "income" else "расход"
                self._say_quick(f"Эта трата уже записана в {hm}: {kw} {fmt(tw['amount'], tw['currency'])} — "
                                f"{self._money_what(tw)}. Второй раз не записываю; "
                                "если это ещё одна такая же — скажите «ещё одна».", text, via)
                return True
            it = self.money.add(c["kind"], c["amount"], c["currency"], c["category"], c["note"], c["date"], said=text)
            self._money_last = {"ts": time.time(), "kind": it["kind"], "currency": it["currency"], "category": it["category"]}
            what = "доход" if it["kind"] == "income" else "расход"
            today = datetime.now().date()
            d = datetime.fromisoformat(it["date"]).date()
            # пометку даты — по самой дате записи, не по «не сегодня»: иначе любой другой день назывался бы «вчера»
            day = "" if d == today else " (вчера)" if d == today - timedelta(days=1) else f" ({d:%d.%m})"
            msg = f"Записал {what}{day}: {fmt(it['amount'], it['currency'])} — {it['category'].lower()}" + \
                  (f", {it['note']}" if it["note"] and it["note"].lower() not in it["category"].lower() else "") + "."
            self.emit("money_saved", **it)
            self._say_quick(msg, text, via)
            return True
        if c["op"] == "multi":                          # «хлеб за 3 и молоко за 4» — каждая трата своей записью (стенд 07.12)
            saved = []
            for x in c["items"]:
                it = self.money.add(x["kind"], x["amount"], x["currency"], x["category"], x["note"], x["date"], said=text)
                self.emit("money_saved", **it)
                saved.append(it)
            last_it = saved[-1]
            self._money_last = {"ts": time.time(), "kind": last_it["kind"], "currency": last_it["currency"], "category": last_it["category"]}
            what = "доходы" if last_it["kind"] == "income" else "расходы"
            parts = "; ".join(f"{it['note'] or it['category'].lower()} — {fmt(it['amount'], it['currency'])}" for it in saved)
            self._say_quick(f"Записал {what}, {len(saved)} записи: {parts}." if len(saved) < 5 else f"Записал {what}, {len(saved)} записей: {parts}.",
                            text, via)
            return True
        if c["op"] == "undo":
            last = self.money.last()
            if not last or time.time() - last.get("created", 0) > 3 * 86400:
                return False
            self.money.delete(last["id"])
            self.emit("money_saved", deleted=last["id"])
            self._say_quick(f"Удалил запись: {fmt(last['amount'], last['currency'])} — {last['category'].lower()}.", text, via)
            return True
        if c["op"] == "query":
            s, e = c["period"]
            if not self.money.summary(s.isoformat(), e.isoformat())["count"]:
                return False                     # записей нет — пусть ответит модель: о деньгах могли говорить в разговоре
            self._say_quick(self.money.answer(c), text, via)
            return True
        return False

    FIX_RECENT = 30 * 60                                 # «не 20, а 25» без названия — о записи за последние полчаса
    FIX_NEAR = 3 * 60                                    # «нет, в долларах» (без суммы) — только сразу после записи

    @staticmethod
    def _money_what(it):
        from money import show_category
        n = str(it.get("note") or "").strip()
        return n.lower() if n else show_category(it.get("category") or "", it.get("kind") or "expense", "").lower()

    def _money_fix(self, c, text, via=None):
        """Поправка или удаление записи словами (money.fix_of; владелец 15.12: «оставил расход, потом попытался отменить или
        откорректировать — Лира не понимала и не видела его»). Запись находит программа: названная словами («трату гугл») —
        за месяц; не названа («не 20 рублей, а 20 долларов») — последняя, если она за полчаса и «было» с ней сходится.
        Ничего не нашлось или «было» не то — False (решает модель: у неё money_find и вопрос «какую?»); похожих
        несколько — спросить, какую. -> True, если ответ дан."""
        from money import _clean_note, amount_of, fmt
        rows = []
        if c.get("find"):
            f = c["find"]
            amt = amount_of(f) if re.search(r"\d", f) else None
            start = (datetime.now().date() - timedelta(days=31)).isoformat()
            rows = self.money.find(start, None, amount=amt, text=_clean_note(f), kind=c.get("kind") or "")
        else:
            # ревью 1.1.84: «нет, в долларах» после вопроса о курсе меняло валюту траты получасовой давности. Неназванная
            # запись: «было» с суммой («не 20, а 25») — сверка по сумме, полчаса; без суммы — только сразу после разговора о
            # деньгах (последняя запись или поправка — не дольше FIX_NEAR назад)
            last = self.money.last()
            was = c.get("was") or [None, None]
            ml = getattr(self, "_money_last", None) or {}
            near = time.time() - float(ml.get("ts") or 0) <= self.FIX_NEAR
            if last and time.time() - float(last.get("created") or 0) <= (self.FIX_RECENT if was[0] is not None else self.FIX_NEAR) \
                    and (was[0] is not None or near):
                rows = [last]
        if not rows:
            return False
        if len(rows) > 1:
            lst = "; ".join(f"{fmt(x['amount'], x['currency'])} — {self._money_what(x)} ({x['date'][8:10]}.{x['date'][5:7]})" for x in rows[:5])
            w0, a0 = self._money_what(rows[0]), fmt(rows[0]["amount"], rows[0]["currency"]).split()[0]
            if c["act"] == "delete":
                msg = f"Нашёл похожих записей: {len(rows)} — {lst}. Какую удалить? Скажите с суммой, например «удали трату {w0} {a0}»."
            else:
                msg = f"Нашёл похожих записей: {len(rows)} — {lst}. Какую исправить? Скажите с суммой, например «исправь трату {w0} {a0} на …»."
            self._say_quick(msg, text, via)
            return True
        x = dict(rows[0])
        if c["act"] == "delete":
            self.money.delete(x["id"])
            self.emit("money_saved", deleted=x["id"])
            self._say_quick(f"Удалил запись: {fmt(x['amount'], x['currency'])} — {self._money_what(x)}.", text, via)
            return True
        was, to = c.get("was"), c.get("to") or [None, None]
        rub = ("BYN", "RUB")
        if was and ((was[0] is not None and abs(float(was[0]) - float(x["amount"])) > 0.011) or
                    (was[1] and was[1] != x["currency"] and not (was[1] in rub and x["currency"] in rub))):
            return False                                    # «было 40», а записано 25 — не о ней
        patch = {}
        if to[0] is not None and abs(float(to[0]) - float(x["amount"])) > 0.001:
            patch["amount"] = to[0]
        if to[1] and to[1] != x["currency"]:
            patch["currency"] = to[1]
        if not patch:
            self._say_quick(f"Так и записано: {fmt(x['amount'], x['currency'])} — {self._money_what(x)}.", text, via)
            return True
        y = self.money.update(x["id"], patch)
        self.emit("money_saved", **y)
        self._money_last = {"ts": time.time(), "kind": y["kind"], "currency": y["currency"], "category": y["category"]}
        self._say_quick(f"Исправил: {fmt(y['amount'], y['currency'])} — {self._money_what(y)} (было {fmt(x['amount'], x['currency'])}).",
                        text, via)
        return True

    def _receipt_twin(self, r, text, via):
        """Этот чек уже записан (та же сумма и день за 20 минут) — второй раз не пишем и говорим, что он есть."""
        from money import again, fmt
        tw = None if again(text) else self.money.twin("expense", r["amount"], r["currency"], r["date"], within=1200)
        if tw:
            self._say_quick(f"Этот чек уже записан: {fmt(tw['amount'], tw['currency'])} — {str(tw['category']).lower()}.", text, via)
        return bool(tw)

    def _receipt_read(self, image, ask):
        """Ответ модели о чеке; оборвался раньше итога («{"receipt": true, "tot», №1563) — прочитать ещё раз."""
        from money import receipt_of
        out = self.vision_ask(image, ask, "Ты точно читаешь кассовые чеки.")
        if not receipt_of(out) and re.match(r"[^{]*\{[^}]*$", out or ""):
            log.info("🧾 ответ о чеке оборвался — читаю ещё раз")
            out = self.vision_ask(image, ask, "Ты точно читаешь кассовые чеки.")
        return out

    def _receipt_cmd(self, text, images, via=None):
        """Фото чека + «запиши в расходы» — чек читает программа одним вопросом к модели со зрением (money.RECEIPT_ASK) и
        записывает итог (1.1.65; №1401: модель вызывала запись без суммы, второй круг падал — «HTTP 400»). Не про трату,
        нет модели со зрением или чек не прочитан — False (ответит модель, как раньше)."""
        from money import RECEIPT_ASK, fmt, parse, receipt_agrees, receipt_intent, receipt_of
        # №1420: не только «запиши в расходы» — любые слова о трате при фото (сумма, «чек», «магазин»; распознавание путает)
        if not images or not receipt_intent((text or "").split("\n\nВложения:")[0]):
            return False
        c = parse(text, self._default_currency()) or {}
        try:
            out = self._receipt_read(images[0], RECEIPT_ASK)
        except Exception as e:  # noqa: BLE001
            log.info("🧾 чек не прочитан: %s", e)
            return False
        r = receipt_of(out, self._default_currency())
        if c.get("op") == "add" and (not r or not receipt_agrees(r["amount"], c.get("amount"))):
            # на фото не чек или сумма чека не та, что названа («потратил 12, остальное не моё») — слова человека главнее
            # итога: записываем по словам, как телефон (ревью 1.1.71; округление «на 30» при 29,87 — это тот же чек)
            return self._money_cmd((text or "").split("\n\nВложения:")[0], via)
        if not r:
            self._money_wait = time.time()
            self._say_quick("Не вижу на фото итога чека — назовите сумму, и я запишу.", text, via)
            return True
        if self._receipt_twin(r, text, via):
            return True
        it = self.money.add("expense", r["amount"], r["currency"], r["category"], r["note"], r["date"], said=text)
        self.emit("money_saved", **it)
        self._money_last = {"ts": time.time(), "kind": it["kind"], "currency": it["currency"], "category": it["category"]}
        d = datetime.fromisoformat(it["date"]).date()
        day = "" if d == datetime.now().date() else f" ({d:%d.%m})"
        log.info("🧾 чек → %s %s, %s", it["amount"], it["currency"], it["note"])
        self._say_quick(f"Записал расход по чеку{day}: {fmt(it['amount'], it['currency'])} — {it['category'].lower()}"
                        + (f", {it['note']}" if it["note"] and it["note"].lower() not in it["category"].lower() else "") + ".", text, via)
        return True

    # №1514 (17.12, владелец: «если приходит просто фото… Лира должна понять сама, что это чек»): фото без просьбы — программа
    # сначала смотрит, не чек ли это; чек — итог и «Записать в расходы?»; «да / запиши / добавь» — запись (как телефон
    # receiptOffer / receiptAnswer). Не чек — фото уходит модели, как раньше
    PHOTO_PLAIN_RX = re.compile(r"^(?:(?:ну|вот|а|и|лира|смотри|глянь|посмотри|взгляни|оцени|держи|лови|на|это|фото|фотка|снимок|чек|"
                                r"пожалуйста|что\s+(?:это|тут|здесь|скажешь|на\s+этой\s+картинке))[\s,.!?]*)*$", re.I)

    def _receipt_offer(self, text, images, via=None):
        from money import RECEIPT_ASK, fmt, receipt_intent, receipt_of
        body = (text or "").split("\n\nВложения:")[0].lower().replace("ё", "е").strip()
        if not images or receipt_intent(body) or not self.PHOTO_PLAIN_RX.match(body):
            return False
        try:
            out = self._receipt_read(images[0], RECEIPT_ASK)
        except Exception as e:  # noqa: BLE001
            log.info("🧾 фото не прочитано: %s", e)
            return False
        r = receipt_of(out, self._default_currency())
        if not r:
            return False                               # не чек — отвечает модель (она видит фото)
        self._receipt_wait = (r, time.time())
        log.info("🧾 на фото чек: %s %s — спрашиваю, записать ли", r["amount"], r["currency"])
        self._say_quick(f"Это чек{' — ' + r['note'] if r.get('note') else ''}, итого {fmt(r['amount'], r['currency'])}. Записать в расходы?", text, via)
        return True

    def _receipt_answer(self, text, via=None):
        from money import parse, receipt_follow, receipt_yes
        w = getattr(self, "_receipt_wait", None)
        if not w or time.time() - w[1] > 600:
            return False
        t = (text or "").lower().replace("ё", "е").strip()
        if re.match(r"^\s*(?:нет|не\s+надо|не\s+нужно|не\s+записывай|отмена|не)(?![а-яё])", t):
            self._receipt_wait = None
            self._say_quick("Хорошо, не записываю.", text, via)
            return True
        if re.search(r"(?<![а-яё])не\s+(?:[а-яё]+\s+)?(?:пиши|записывай|добавляй|вноси|заноси|надо|нужно)(?![а-яё])", t):
            self._receipt_wait = None                  # «в расходы это не пиши»
            self._say_quick("Хорошо, не записываю.", text, via)
            return True
        if (parse(text, self._default_currency()) or {}).get("op") == "add" or not (receipt_yes(t) or receipt_follow(t)):
            return False                               # назвал свою сумму или другое — по его словам
        from money import fmt
        r = w[0]
        self._receipt_wait = None
        if self._receipt_twin(r, text, via):
            return True
        it = self.money.add("expense", r["amount"], r["currency"], r["category"], r["note"], r["date"], said=text)
        self.emit("money_saved", **it)
        self._money_last = {"ts": time.time(), "kind": it["kind"], "currency": it["currency"], "category": it["category"]}
        log.info("🧾 чек → %s %s, %s (по «да»)", it["amount"], it["currency"], it["note"])
        self._say_quick(f"Записал расход по чеку: {fmt(it['amount'], it['currency'])} — {it['category'].lower()}"
                        + (f", {it['note']}" if it["note"] and it["note"].lower() not in it["category"].lower() else "") + ".", text, via)
        return True

    def care_on(self):
        """«Заботливая память» (care.py) включена? (настройка care.on, по умолчанию — да; в детском режиме — нет)"""
        kids = getattr(self, "kids", None)
        return (self.s.get("care") or {}).get("on", True) is not False and not (kids and kids.on())

    def care_live(self):
        """«Живее» (проба care.live): о чём спросить, решает модель в тишине (care_live.py)."""
        return self.care_on() and (self.s.get("care") or {}).get("live") is True and getattr(self, "care2", None) is not None

    def _care_rows(self):
        """Реплики последних дней для care_live: [{at, u, a, mine}]; mine — разговор с нынешним персонажем."""
        import datetime as dt

        import care_live
        out, me, today = [], self.persona_name(), dt.date.today()
        key = lambda pid=None: tuple((self.persona_llm(pid) or {}).get(k) for k in ("base_url", "model"))      # noqa: E731
        same, others = key(), {}                           # сказанное персонажу с другой моделью (своей, локальной) этой модели не отдаём
        for p in self.personas.all() if len((self.s.get("llm", "persona") or {})) else ():
            others[p.get("name")] = key(p.get("id")) != same
        for i in range(care_live.DAYS, -1, -1):
            d = today - dt.timedelta(days=i)
            for r in self.diary.log.read(d):
                if r.get("self"):
                    continue                               # подсказка приветствия, дело по расписанию — не слова человека
                try:
                    at = dt.datetime.combine(d, dt.time.fromisoformat(r.get("t") or "00:00"))
                except ValueError:
                    continue
                out.append({"at": at, "u": r.get("u"), "a": r.get("a"), "mine": not r.get("who") or r["who"] == me, "private": others.get(r.get("who"), False)})
        return out

    def care_think(self):
        """В тишине: подумать, о чём уместно спросить (раз в день и после нового разговора). -> думали ли."""
        if not self.care_live() or not self.care2.due():
            return False
        prof = self.persona_llm()                          # та же модель, с которой человек говорит, а не общая: его слова не уходят другой
        if not prof:
            return False
        from llm import stream_chat
        conf = dict(prof, max_tokens=220, temperature=0, think="off", disable_thinking=True, _bg=True)
        self.care2.think(lambda system, user: "".join(stream_chat(conf, system, [{"role": "user", "content": user}])))
        return True

    def care_after(self, answer):
        """Ответ готов: подсказку давали — спросила ли."""
        if getattr(self, "_care_try", False):
            self._care_try = False
            log.info("💛 Заботливая память: %s", "спросила" if self.care2.after(answer) else "не спросила")

    def care_context(self, text, turn=None):
        """Сказанное — событие на будущее? Запомнить. Прошло важное — строка для модели «спроси, как прошло» (один раз)."""
        care = getattr(self, "care", None)
        if care is None or not self.care_on():
            return ""
        if turn is not None and getattr(turn, "via_job", False):
            self._care_try = False
        if turn is not None and (getattr(turn, "via_job", False) or getattr(turn, "raw", False)):
            return ""                                      # дело по расписанию и подсказка приветствия — не слова человека
        q = (text or "").split("\n\nВложения:")[0]
        if self.care_live():
            try:
                care.note(q)                               # прежний список живёт: выключат «Живее» — события этих дней не потеряны
            except Exception:  # noqa: BLE001
                pass
            line = "" if turn is None or getattr(turn, "via", None) else self.care2.offer(q)     # в Telegram сама не спрашивает
            self._care_try = bool(line)
            return line
        try:
            it = care.note(q)
            if it:
                log.info("💛 Заботливая память: событие (%s) — спрошу потом, как прошло", it["day"])
            line, ids = care.context()
            if line:
                care.mark(ids)
                log.info("💛 Заботливая память: спрошу, как прошло")
            return line
        except Exception:  # noqa: BLE001
            log.debug("заботливая память", exc_info=True)
            return ""

    def agenda_context(self, text):
        """Вопрос о планах («что у нас по плану», «какие дела на завтра», «расписание на неделю») — дела, напоминания и
        встречи календаря на эти дни сразу в подсказку модели. Раньше модель отвечала «достаю календарь — одну секунду»
        и не вызывала инструменты (отчёт 14.10): данные уже перед ней — отвечать есть чем. -> текст для системной подсказки или ""."""
        t = (text or "").split("\n\nВложения:")[0]
        if not self.AGENDA_Q.search(t) or "[Утро с Лирой]" in t:
            # утренняя сводка несёт свои данные «Утра» (экзамен 0.99, 15.11: справка о планах взяла «завтра» из наших же
            # слов «ни в планах на завтра» и показала только завтрашний пустой день — сводка сказала «дел нет», а в 23:58 «мама»)
            return ""
        today = datetime.now().date()
        # дни — по словам человека, а не по нашим же пояснениям к поручению (там «в планах на завтра», «на следующую неделю»)
        low = re.split(r"\n\n(?:Повторяющиеся кажд(?:ый|ую)|ПРОВЕРКА:)", t)[0].lower()
        from when import word_day                   # ночью «завтра» — по тому же правилу, что и «напомни завтра» (стенд 16.12)
        if "послезавтра" in low:
            days = [word_day("послезавтра")]
        elif "завтра" in low:
            days = [word_day("завтра")]
        elif re.search(r"следующ\w*\s+недел", low):        # «на следующую неделю» — с понедельника по воскресенье
            mon = today + timedelta(days=7 - today.weekday())
            days = [mon + timedelta(days=i) for i in range(7)]
        elif re.search(r"(?<![а-яё])недел", low):          # «на неделю», но не «на понедельник» (в нём тоже «недел»)
            days = [today + timedelta(days=i) for i in range(7)]
        elif any(w in low for w, _ in self.WEEKDAY_Q):
            wd = next(n for w, n in self.WEEKDAY_Q if w in low)
            first = today + timedelta(days=(wd - today.weekday()) % 7)
            days = [first] + ([first + timedelta(days=7)] if first == today else [])   # в саму среду «в среду» — и сегодня, и через неделю
        else:
            days = [today] + ([today + timedelta(days=1)] if datetime.now().hour >= 18 else [])
        names = {today: "сегодня", today + timedelta(days=1): "завтра", today + timedelta(days=2): "послезавтра"}
        if datetime.now().hour < 4:                 # ночью сегодняшняя дата — это и «сегодня», и «завтра» (после сна; ревью 1.1.90)
            names = {today: "сегодня; после сна — «завтра»", today + timedelta(days=1): "послезавтра"}
        months, lines, routine = {}, [], []
        # итог по расписанию («Итог дня», «Итоги недели»): привычки и дела по расписанию — отдельно, с пометкой «не называй»
        # (13.11, владелец: итог недели перечислил еженедельные виклик, бэкап и выключение компьютера). Время их остаётся в
        # справке — проверка «время выдумано» их узнает, а «дел нет» их не считает.
        rids = set()
        # и приветствие «С возвращением» (владелец 01.12, 20:56, снова: «…а завтра к 12:28 не забудь карту на обед» — вечером
        # справка о планах давала модели и завтрашний день вместе с ежедневным делом «Обед, не забудь взять карту»)
        greet = bool(re.search(r"\[(?:Пользователь вернулся к компьютеру|Вечер, пользователь вернулся)", t))
        if ("[Дело по расписанию]" in t and re.search(r"итог|подвед|сводк|что сделано", t, re.I) or greet) and hasattr(self, "_habits"):
            try:
                rids = self._habits(weekly=bool(re.search(r"(?<![а-яё])недел", low)))[0]
            except Exception:  # noqa: BLE001
                rids = set()
            rids = rids or {"—"}
        now_hm = datetime.now().strftime("%H:%M")
        try:                                             # память: «в среду в 15:00 встреча» записана с датой «(на 14.10.2026, среда)»
            mem = [x.strip(" -*\t") for x in (self.workspace.memory_get() or "").splitlines() if x.strip()]
        except Exception:  # noqa: BLE001
            mem = []
        for d in days:
            head0 = f"{d.strftime('%d.%m')} ({names.get(d) or ['пн', 'вт', 'ср', 'чт', 'пт', 'сб', 'вс'][d.weekday()]})"
            remembered = [x for x in mem if d.strftime("%d.%m.%Y") in x]
            for x in remembered[:6]:
                lines.append(f"{head0} из твоей памяти: {x[:200]}")
            key = (d.year, d.month)
            if key not in months:
                try:
                    months[key] = self.calendar_month(d.year, d.month)["days"]
                except Exception as e:  # noqa: BLE001
                    log.info("План на день: календарь не прочитался: %s", e)
                    months[key] = {}
            items = [x for x in months[key].get(d.isoformat(), []) if x.get("type") in ("reminder", "event", "task") and not x.get("paused")]
            items.sort(key=lambda x: x.get("time") or "")
            head = f"{d.strftime('%d.%m')} ({names.get(d) or ['пн', 'вт', 'ср', 'чт', 'пт', 'сб', 'вс'][d.weekday()]})"
            if not items:
                if not remembered:
                    lines.append(f"{head}: ничего не запланировано")
                continue
            for x in items:
                kind = {"event": "встреча" + (f" ({x['cal']})" if x.get("cal") else ""), "task": "задача"}.get(x["type"]) or \
                    ("дело по расписанию (выполнится само)" if x.get("kind") in ("job", "brief") else "напоминание")
                tm = (x.get("time") or "") + (f"–{x['end']}" if x.get("end") else "")
                past = d == today and (x.get("done") or (x.get("time") and x["time"] < now_hm))
                if rids and x.get("type") == "reminder" and (str(x.get("id") or "") in rids or x.get("kind") in ("job", "brief")):
                    routine.append(f"{head} {tm} {x.get('title', '')}")
                    continue
                lines.append(f"{head} {tm} {kind}: {x.get('title', '')}" + (f", {x['place']}" if x.get("place") else "")
                             + (" — уже прошло" if past else "") + (", повторяется" if x.get("repeat") else ""))
        log.info("📅 Вопрос о планах — даю модели дела и календарь (%d стр.)", len(lines))
        return ("\n\nПЛАНЫ ПОЛЬЗОВАТЕЛЯ (напоминания, дела по расписанию и встречи календаря — уже получены, это свежие данные): "
                "отвечай по ним сразу, без вызова инструментов и без «сейчас посмотрю». Записанное в твоей памяти — тоже планы, называй их. "
                "Сначала то, что впереди, по времени; "
                "прошедшее — одной фразой или не упоминай; ничего нет — так и скажи. Ничего не выдумывай.\n" + "\n".join(lines)
                + (f"\n{ROUTINE_HEAD}: " + "; ".join(routine[:40]) if routine else ""))

    def calendar_month(self, year, month):
        """Всё по дням месяца: напоминания (будущие и сработавшие), деньги, заметки, дневник, задачи."""
        import calendar as _cal
        from when import next_after
        first = datetime(year, month, 1)
        last = datetime(year, month, _cal.monthrange(year, month)[1], 23, 59, 59)
        days = {}

        def put(day, item):
            days.setdefault(day, []).append(item)
        from when import describe_repeat
        for r in self.reminders.items:                          # будущие (с повторами — все случаи в месяце)
            try:
                at = datetime.fromisoformat(r["at"])
            except (KeyError, ValueError):
                continue
            n = 0
            job = r.get("kind") == "job"
            title = self.job_label(r) if job else r["text"]
            while at <= last and n < 400:                        # предел — чтобы частый повтор не раздул месяц и не зациклил
                if at >= first:
                    put(at.date().isoformat(), {"type": "reminder", "id": r["id"], "time": at.strftime("%H:%M"),
                                                "title": title, "text": r["text"],
                                                "kind": r.get("kind") or "reminder", "repeat": bool(r.get("repeat")),
                                                "repeat_text": describe_repeat(r.get("repeat")) if r.get("repeat") else "",
                                                "paused": bool(r.get("paused")), "deliver": r.get("deliver") or "",
                                                # дни недели повтора (0 — пн) — календарь даёт их поменять (30.10)
                                                "rdays": list(range(7)) if (r.get("repeat") or {}).get("kind") == "daily"
                                                else list((r.get("repeat") or {}).get("days") or []) if (r.get("repeat") or {}).get("kind") == "weekly" else []})
                if not r.get("repeat"):
                    break
                at = next_after(r["repeat"], at)
                n += 1
        # сделанные дела (done.py; идея №41: «дела и напоминания — в календаре, выполненные — со статусом „выполнено“»):
        # закрытое напоминание — его же прозвеневшая строка с пометкой closed, остальное — отдельной строкой «выполнено»
        closed = {}
        try:
            for x in list(getattr(self, "done", None).items if getattr(self, "done", None) else []):
                t = datetime.fromtimestamp(int(x["at"]) / 1000)
                if first <= t <= last:
                    closed.setdefault((x.get("rid") or "", t.date().isoformat()), []).append((x, t))
        except Exception:  # noqa: BLE001
            log.debug("календарь: сделанное", exc_info=True)
        for h in self._reminder_log():                          # что уже звенело — в назначенное время (опоздавшее тоже)
            when = h.get("due") or h.get("at", "")
            d = when[:10]
            if first.date().isoformat() <= d <= last.date().isoformat():
                same = closed.get((h["id"], d)) if h.get("id") else None
                it = {"type": "reminder", "time": when[11:16], "title": h.get("title") or h.get("text", ""), "done": True, "rid": h.get("id") or "",
                      "kind": h.get("kind") or "reminder", "skipped": bool(h.get("skipped")),
                      "fired": h["at"][:16] if h.get("due") and not h.get("skipped") else ""}
                if same:                                        # закрыли «сделано» в тот же день
                    x, t = same.pop(0)
                    it.update(closed=True, closed_at=t.strftime("%H:%M"), did=x["id"], skipped=False)
                put(d, it)
        for (_rid, d), xs in closed.items():
            for x, t in xs:
                put(d, {"type": "reminder", "kind": "done", "time": t.strftime("%H:%M"), "title": x.get("title") or "Дело",
                        "done": True, "closed": True, "closed_at": t.strftime("%H:%M"), "did": x["id"], "rid": x.get("rid") or ""})
        for m in self.money.list(first.date().isoformat(), last.date().isoformat()):
            put(m["date"], {"type": "money", "id": m["id"], "kind": m["kind"], "amount": m["amount"],
                            "currency": m["currency"], "title": m["note"] or m["category"], "category": m["category"]})
        root = self.workspace.root
        for folder, typ in (("Заметки", "note"), ("Дневник", "diary")):
            base = root / folder
            if not base.is_dir():
                continue
            for p in base.rglob("*.md"):
                try:
                    mt = datetime.fromtimestamp(p.stat().st_mtime)
                except OSError:
                    continue
                if typ == "diary":
                    try:
                        mt = datetime.fromisoformat(p.stem[:10])
                    except ValueError:
                        pass
                if first <= mt <= last:
                    put(mt.date().isoformat(), {"type": typ, "title": p.stem if typ == "note" else "Дневник",
                                                "path": p.relative_to(root).as_posix(), "time": mt.strftime("%H:%M")})
        try:
            for e in self.calendars.events(first, last + timedelta(seconds=1)):
                d = e["start"]
                while d.date() <= min(e["end"] - timedelta(seconds=1), last).date():   # многодневные — на каждый день
                    if d >= first:
                        put(d.date().isoformat(), {"type": "event", "time": "" if e["allday"] else e["start"].strftime("%H:%M"),
                                                   "end": "" if e["allday"] else e["end"].strftime("%H:%M"), "title": e["title"],
                                                   "place": e.get("place", ""), "cal": e["cal"], "color": e["color"]})
                    d = datetime.combine(d.date() + timedelta(days=1), datetime.min.time())
                    if not e["allday"] and d >= e["end"]:
                        break
        except Exception as e:  # noqa: BLE001
            log.debug("календари: %s", e)
        try:                                                   # «Команда»: сроки поручений, сделанное — с «✓»
            if (self.s.get("features") or {}).get("team"):
                for d, it in self.team.calendar(first, last):
                    put(d, it)
        except Exception:  # noqa: BLE001
            log.debug("календарь: команда", exc_info=True)
        try:                                                   # планы из памяти с датой: «встреча в среду» (capture.plan_day)
            from capture import PLAN_DAY
            for line in self.workspace.memory_get().splitlines():
                m = PLAN_DAY.search(line)
                if not m:
                    continue
                d = f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
                if first.date().isoformat() <= d <= last.date().isoformat():
                    t = re.sub(r"^\s*-\s*(?:Со слов пользователя:\s*)?", "", line[:m.start()]).strip(" .")
                    hm = re.search(r"\b(?:в|к)\s+(\d{1,2})[:.](\d\d)\b", t)
                    put(d, {"type": "event", "time": f"{int(hm.group(1)):02d}:{hm.group(2)}" if hm else "", "end": "",
                            "title": t[:1].upper() + t[1:], "place": "", "cal": "Память", "color": ""})
        except Exception:  # noqa: BLE001
            log.debug("календарь: планы из памяти", exc_info=True)
        try:
            for t in self.tasks.list():
                d = (t.get("created") or "")[:10]
                if first.date().isoformat() <= d <= last.date().isoformat():
                    put(d, {"type": "task", "id": t.get("id"), "title": t.get("title", ""), "status": t.get("status_ru", "")})
        except Exception:  # noqa: BLE001
            pass
        for v in days.values():
            v.sort(key=lambda x: (x.get("time") or "99", x["type"]))
        return {"year": year, "month": month, "days": days,
                "money": self.money.summary(first.date().isoformat(), last.date().isoformat()),
                "currency": self._default_currency(), "currency_auto": self._auto_currency(),
                "currency_set": (self.s.get("money", "currency") or "").strip().upper()}
