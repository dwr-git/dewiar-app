"""Движок Dewiar: лёгкий режим для слабого компьютера, прокси к серверам Dewiar, облако Dewiar и автоматический выбор
«мозга», базы знаний персонажа, распознавание аудиофайлов и голосовых из Telegram, голосовой ответ в Telegram.
Примесь класса Engine (core/engine.py): методы смешиваются в него, self — это Engine.
Связи: net.py (прокси), cloud.py и cloud.php (облако, /netcfg, /models), device.py (мощность, план лёгкого режима),
account.py (вход dewiar.pro, базы знаний). _ensure_brain и _account_cloud сами меняют настройки «Мозга»;
ручной выбор модели (_brain_manual, ставит engine_commands.py) _ensure_brain час не перебивает."""
from engine_base import *  # noqa: F401,F403 — общие импорты и помощники движка

# «готово» — о результате фоновой задачи, которой ещё нет; «сообщу, когда будет готово» — честно (Engine._early_done)
EARLY_DONE_RX = re.compile(r"(?<![а-яё])(готово|готова|готов|сделал[аи]?|сделано|закончил[аи]?|вот\s+(?:она|он|ваш[аи]?|тво[яй]|"
                           r"презентаци|отч[её]т|документ))(?![а-яё])")
LATER_RX = re.compile(r"сообщ|когда\s+(?:будет|закончу|всё)|как\s+только|в\s+фоне|займ[её]т|начал|взял|приступ|уже\s+работа|работаю")


class BrainMixin:
    # ---------- слабый компьютер: лёгкий режим ----------

    def _stt_local(self):
        """Своё распознавание: на слабом компьютере — лёгкий Vosk, иначе GigaAM."""
        return "vosk" if self.s.get("device", "light") else "gigaam"

    def _tts_local(self):
        """Свой синтез речи: на слабом компьютере — Piper, иначе Vosk."""
        return "piper" if self.s.get("device", "light") else "vosk"

    def _cloud_stt_ok(self):
        """Есть ключ Dewiar и облако умеет распознавать речь (stt_ok узнаём в _ensure_brain по /models)."""
        return bool(self.s.get("cloud", "key") and self.s.get("cloud", "stt_ok"))

    def _net_conf(self):
        """Для net.py: -> (прокси, [адреса серверов Dewiar]). Прокси — свой из настроек, иначе выданный Dewiar
        (если включён). Адреса — сайт аккаунта, облако, обновления, преднастройка и сайт, на который входим сейчас:
        через прокси ходят только к ним."""
        acc = getattr(self, "account", None)
        extra = [(acc.data.get("server") if acc else "") or "", self.s.get("cloud", "url") or "", self.s.get("updates", "url") or "",
                 (self.s.get("provision") or {}).get("url", "") or "", self._net_try]
        own = self.s.get("net", "proxy") or ""
        # 13.11 (владелец: после сна «прокси не пустил: просит логин и пароль (407)» на каждый вопрос, помог только
        # перезапуск): логин прокси Dewiar устарел — пока не взят свежий, к серверам Dewiar напрямую, без него
        stale = getattr(self, "_px_stale", False)
        dw = self.s.get("net", "dewiar_secret") or "" if self.s.get("net", "dewiar") and not stale else ""
        # запасной путь: прокси Dewiar, полученный заранее, — только если напрямую dewiar.pro не открылся (net._DirectFirst)
        rv = self.s.get("net", "dewiar_secret") or "" if self.s.get("net", "reserve") is not False and not stale else ""
        return own or dw, extra, rv, bool(dw and not own)       # 4-е — прокси выдан Dewiar: в подсказках его адрес не показываем

    def _host_px_conf(self):
        """Для net.bind_hosts: {сервер модели: прокси} из профилей моделей (поле «Прокси» в студии → «Мозг»). Облако Dewiar —
        мимо (у него свой путь: «Сеть»), свой компьютер и домашняя сеть — тоже."""
        import net
        out = {}
        for p in (self.s.get("llm", "profiles") or {}).values():
            px = str((p or {}).get("proxy") or "").strip()
            if not px or p.get("cloud"):
                continue
            h = net.host_of(p.get("base_url") or "")
            if not h or h in ("localhost", "127.0.0.1", "::1") or net._private_host(h) or h.endswith("dewiar.pro"):
                continue
            try:
                out[h] = net.normalize_proxy(px)
            except net.NetError:
                log.debug("прокси профиля «%s» не разобран", p.get("name"))
        return out

    def _lan_fetch(self):
        """Дома — напрямую: спросить у сайта его адрес в домашней сети (cloud.php ?p=/lan, со входом или ключом) и
        передать net.set_lan; сохраняется в net.lan — после перезапуска действует сразу. Раз в 10 минут (_brain_watch)."""
        from cloud import CloudError, fetch
        key = (self.s.get("cloud", "key") or "").strip() or (self.account.token() if self.account.logged_in() else "")
        if not key:
            return
        server = (self.account.data.get("server") or "").rstrip("/")
        url = self.s.get("cloud", "url") or self.account.service_url("cloud") or (server + "/dwrapp/cloud.php" if server else "")
        if not url.endswith("cloud.php"):
            return
        try:
            d = fetch(url, key, "/lan", timeout=20)
        except CloudError as e:
            log.debug("Адрес сайта в домашней сети не узнал: %s", e)
            return
        lan = {"public": url[:-len("cloud.php")], "base": d.get("base") or "", "id": d.get("id") or ""} if d.get("base") else {}
        if lan != (self.s.get("net", "lan") or {}):
            self.s.update({"net": {"lan": lan}})
        import net
        net.set_lan(lan.get("public", ""), lan.get("base", ""), lan.get("id", ""))

    def _dewiar_proxy_fetch(self, force=False):
        """«Использовать прокси Dewiar»: прокси выдаёт cloud.php (/netcfg) тем, у кого есть ключ или вход аккаунтом.
        Получаем и сохраняем заранее, пока сайт открывается: если провайдер потом закроет сайт, прокси уже будет.
        Обновляем не чаще раза в 6 часов (force — сейчас). -> текст ошибки или ""."""
        auto = not self.s.get("net", "dewiar") and self.s.get("net", "reserve") is not False   # запасной путь — заранее, тихо
        if not self.s.get("net", "dewiar") and not auto:
            return ""
        if not force and time.time() - float(self.s.get("net", "dewiar_at") or 0) < 6 * 3600 and self.s.get("net", "dewiar_secret"):
            return ""
        if auto and not force and time.time() - float(self.s.get("net", "dewiar_try") or 0) < 6 * 3600:
            return ""                                    # запасной не выдали (раздача выключена, нет ключа) — не спрашиваем чаще
        from cloud import CloudError, fetch
        key = (self.s.get("cloud", "key") or "").strip() or (self.account.token() if self.account.logged_in() else "")
        if not key:
            return "" if auto else "прокси Dewiar выдаётся тем, кто вошёл аккаунтом dewiar.pro или подключил ключ Dewiar"
        server = (self.account.data.get("server") or "").rstrip("/")
        url = self.s.get("cloud", "url") or self.account.service_url("cloud") or (server + "/dwrapp/cloud.php" if server else "")
        if auto:
            self.s.update({"net": {"dewiar_try": time.time()}})
        try:
            d = fetch(url, key, "/netcfg", timeout=15)
        except CloudError as e:
            (log.debug if auto else log.info)("🌐 Прокси Dewiar не получен: %s", e)
            if getattr(e, "code", "") == "proxy_off":
                # №1229 (01.12): раздачу выключил администратор — галочка «Использовать прокси Dewiar» и «Запасной путь» в
                # «Сети» обещают то, чего нет («Прокси Dewiar сейчас не раздаётся» красным). Помним: студия их прячет и
                # предлагает свой прокси; раздачу включат — следующий запрос (раз в 6 ч или галочкой) снимет метку
                self.s.update({"net": {"dewiar_off": time.time(), "dewiar": False, "dewiar_secret": ""}})
                return "" if auto else "off"
            return "" if auto else str(e)
        import net
        try:
            px = net.normalize_proxy(d.get("proxy") or "")
        except net.NetError as e:
            return str(e)
        self.s.update({"net": {"dewiar_secret": px, "dewiar_at": time.time(), "dewiar_off": 0}})
        self._px_stale = False                           # свежий логин — снова можно через прокси Dewiar
        log.info("🌐 Прокси Dewiar получен%s: %s", " (запасной путь, если dewiar.pro не откроется)" if auto else "", net.hide(px) or "раздача выключена")
        return ""

    def _proxy_auth_stale(self):
        """Прокси ответил 407: если это прокси Dewiar (свой или запасной путь) — свежий логин с сайта, в фоне и не чаще
        раза в 10 минут (net.on_proxy_auth). Свой прокси человека — тут не поможем: ошибку увидит в «Сети»."""
        if not self.s.get("net", "dewiar_secret") or self.s.get("net", "proxy"):
            return False                                 # свой прокси человека (или прокси Dewiar нет) — не наш логин
        self._px_stale = True                            # до свежего логина — напрямую (_net_conf), не повторять 407
        if time.time() - float(getattr(self, "_px_auth_at", 0) or 0) < 600:
            return False
        self._px_auth_at = time.time()
        log.info("🌐 Прокси ответил 407 — беру свежий логин прокси Dewiar")
        threading.Thread(target=self._dewiar_proxy_fetch, kwargs={"force": True}, daemon=True).start()
        return True

    def net_cmd(self, cmd, a):
        """Команды студии «Сеть»: net (состояние), net_proxy (свой прокси — сохраняем, только если через него открывается
        сервер обновлений), net_dewiar (галочка прокси Dewiar). -> состояние для окна, с проверкой связи."""
        import net
        from updater import DEFAULT_URL
        url = self.s.get("updates", "url") or DEFAULT_URL           # latest.json — лёгкий публичный файл на сервере Dewiar
        cur = self.s.get("net", "proxy") or ""
        if cmd == "net_proxy":
            try:
                px = net.normalize_proxy(a.get("proxy", ""))
            except net.NetError as e:
                raise ValueError(str(e)) from e
            if px == "" or a.get("proxy", "").strip() == net.hide(cur):   # выключить / не трогать скрытый пароль
                px = "" if px == "" else cur
            if px:
                r = net.check(url, px)
                if not r["proxy"][0]:
                    raise ValueError(f"через этот прокси {net.host_of(url)} не открывается ({r['proxy'][1]}) — не сохраняю")
            self.s.update({"net": {"proxy": px}})
            log.info("🌐 Прокси для серверов Dewiar: %s", net.hide(px) or "выключен")
            self.emit("settings", settings=self.s.snapshot())
            cur = px
        err = ""
        if cmd == "net_dewiar":                                  # галочка «Использовать прокси Dewiar»
            on = bool(a.get("on"))
            self.s.update({"net": {"dewiar": on}})
            err = self._dewiar_proxy_fetch(force=True) if on else ""
            log.info("🌐 Прокси Dewiar: %s", ("включён" if not err else f"включён, но не получен: {err}") if on else "выключен")
            self.emit("settings", settings=self.s.snapshot())
        if cmd == "net_reserve":                                 # «Запасной путь, если dewiar.pro не открывается»
            on = bool(a.get("on"))
            self.s.update({"net": {"reserve": on}})
            err = self._dewiar_proxy_fetch(force=True) if on and not self.s.get("net", "dewiar") else ""
            self.emit("settings", settings=self.s.snapshot())
        eff = self._net_conf()[0]
        r = {"proxy": net.hide(cur), "on": bool(eff), "hosts": list(net.current()[1]), "check_url": url,
             "reserve": self.s.get("net", "reserve") is not False, "reserve_ready": bool(net.reserve()),
             "reserve_used": bool(net._reserve_bad),
             "dewiar": bool(self.s.get("net", "dewiar")), "dewiar_ready": bool(self.s.get("net", "dewiar_secret")),
             "dewiar_error": "" if err == "off" else err, "dewiar_off": bool(self.s.get("net", "dewiar_off")),
             "via": "own" if cur else ("dewiar" if eff else ""),
             "sys_socks4": net.SOCKS4_HINT.format(px=net.hide(net.SOCKS4["seen"])) if net.SOCKS4["seen"] and not cur else ""}
        if cmd not in ("net", "net_dewiar", "net_reserve") or (cmd == "net_dewiar" and a.get("on")):
            r["check"] = net.check(url, eff)
        return r

    def _cloud_caps(self):
        """Умеет ли облако распознавание и озвучку — спросить сервер сейчас (/models). Без ключа или связи — как было."""
        if not self.s.get("cloud", "key"):
            return
        from cloud import fetch
        try:
            md = fetch(self.cloud.url, self.cloud.key, "/models")
        except Exception as e:  # noqa: BLE001 — нет связи: остаётся прежнее
            log.info("☁ Что умеет облако — не узнал: %s", e)
            return
        im = md.get("images") if isinstance(md.get("images"), dict) else {}
        img = {"gen": bool(im.get("gen")), "edit": bool(im.get("edit"))}   # 1.1.48 «Фото»: рисует / правит фото облако сейчас
        if bool(md.get("stt")) != bool(self.s.get("cloud", "stt_ok")) or bool(md.get("tts")) != bool(self.s.get("cloud", "tts_ok")) \
                or img != (self.s.get("cloud", "img") or {"gen": False, "edit": False}):
            self.s.update({"cloud": {"stt_ok": bool(md.get("stt")), "tts_ok": bool(md.get("tts")), "img": img}})
            self.emit("settings", settings=self.s.snapshot())
        if img.get("gen") and hasattr(self, "_photo_auto"):
            self._photo_auto(img)

    def device_status(self):
        """Мощность компьютера, лёгкий режим, кто распознаёт речь и совет для окна."""
        from device import measure
        d = dict(getattr(self, "device", None) or measure())
        stt, tts = self.s.get("stt") or {}, self.s.get("tts") or {}
        remote = stt.get("engine") == "remote" and (stt.get("remote") or {}).get("base_url")
        d.update(light=bool(self.s.get("device", "light")), stt=stt.get("engine"), tts=tts.get("engine"),
                 stt_server=bool(remote), logged_in=self.account.logged_in(), cloud=bool(self.s.get("cloud", "key")),
                 cloud_stt=self._cloud_stt_ok(), account_stt=bool(self.account.service_url("stt")),
                 cloud_tts=bool(self.s.get("cloud", "key") and self.s.get("cloud", "tts_ok")), account_tts=bool(self.account.service_url("tts")))
        d["advice"] = self._device_advice(d)
        m = getattr(self, "mem", None) or {}
        d["mem"] = {"tight": bool(m.get("tight")), "free": m.get("free"), "total": m.get("total"), "swap": m.get("swap"),
                    "text": m.get("text", "") if m.get("tight") else ""}
        return d

    def _device_advice(self, d):
        """Совет слабому компьютеру: как переложить распознавание речи на сервер Dewiar. Мощности хватает — ""."""
        if d["level"] == "ok":
            return ""
        if d["stt_server"]:
            return "Речь распознаёт сервер Dewiar — компьютеру легко."
        if d["logged_in"] or d["cloud"]:
            return "Включите «Распознавать речь на сервере Dewiar» — компьютеру станет совсем легко."
        return ("Совет: войдите аккаунтом dewiar.pro (студия → «Dewiar» → «Войти») — думать и распознавать речь "
                "будет сервер Dewiar, а компьютеру останутся только микрофон и динамики.")

    def _device_check(self):
        """При запуске: слабый компьютер, а лёгкий режим ещё не решали для этого «железа» (device.sig — отпечаток
        железа) — включаем и объясняем уведомлением."""
        from device import measure
        try:
            d = self.device = measure()
        except Exception as e:  # noqa: BLE001
            log.info("Мощность компьютера не узнал: %s", e)
            self.device = {"ram": 0, "free": 0, "cores": 0, "level": "ok", "why": "", "sig": ""}
            return
        log.info("Компьютер: %.1f ГБ памяти (свободно %.1f), ядер %s — %s", d["ram"], d["free"], d["cores"],
                 {"ok": "мощности хватает", "weak": "слабый", "very_weak": "очень слабый"}[d["level"]])
        if d["level"] == "ok" or self.s.get("device", "sig") == d["sig"]:
            return
        done = self.set_light(True)
        st = self.device_status()
        text = (f"На этом компьютере мало мощности ({d['why']}) — включил лёгкий режим"
                + (": " + ", ".join(done) if done else "") + ". " + st["advice"])
        self.s.update({"device": {"notice": text}})
        threading.Timer(12.0, lambda: self._push_quiet("Компьютеру тяжело — включил лёгкий режим", text)).start()

    def _push_quiet(self, title, text):
        """Уведомление, но не поверх знакомства: идёт знакомство — дождаться его конца (до 5 минут)."""
        for _ in range(300):
            if not getattr(self, "_intro_running", False):
                break
            time.sleep(1.0)
        # №1199 (30.11): «написал Лире в MAX — на компьютере выскочило окно с лицом, хотя было скрыто»: совпало с весточкой
        # «Компьютеру не хватает памяти», а громкая весточка поднимает виджет из трея. Служебные — тихо: строкой, без окна
        self.push(title, text, telegram=False, quiet=True)

    # ---------- памяти не хватает прямо сейчас (открыто много других программ) ----------

    def _memory_watch(self):
        """Фоновый поток: раз в минуту — хватает ли памяти (device.pressure). Тесно две проверки подряд — один раз
        объяснить, кто занимает память и что сделать (не чаще раза в 6 часов; выключается настройкой device.mem_warn).
        Состояние — в self.mem (для студии). Опасно (critical: ещё чуть-чуть, и рабочий стол замрёт) — разгружаемся
        сразу, без второй проверки, а пока тесно, проверяем каждые 10 с. Сколько занимает сам Dewiar (ядро и окна,
        memcap.dewiar_memory) — в self.mem["dewiar"] и в журнале при заметном росте: отчёты несут цифры."""
        from device import pressure, pressure_text, top_memory
        from memcap import dewiar_memory
        if self.stopping.wait(float(os.environ.get("DEWIAR_MEM_WAIT") or 120)):
            return
        streak, told, calm, said = 0, 0.0, 0, (0.0, 0.0, 0.0)
        while not self.stopping.is_set():
            p = {}
            try:
                p = pressure()
                streak = streak + 1 if p["tight"] else 0
                if p.get("critical"):
                    streak = max(streak, 2)
                own = dewiar_memory()
                if (abs(own["core"] - said[0]) >= 0.5 or abs(own["ui"] - said[1]) >= 0.5
                        or time.monotonic() - said[2] > 3600):
                    said = (own["core"], own["ui"], time.monotonic())
                    log.info("🧠 Dewiar занимает: ядро %.1f ГБ, окна %.1f ГБ (больше всех — %s, %.1f ГБ); свободно %.1f ГБ из %.1f",
                             own["core"], own["ui"], own["biggest"][0] or "—", own["biggest"][1], p["free"], p["total"])
                prev = getattr(self, "mem", None) or {}
                self.mem = dict(p, streak=streak, dewiar=own,
                                text=prev.get("text", "") if p["tight"] else "")   # совет живёт, пока тесно
                tight = streak >= 2
                if bool(self.status.get("tight")) != tight:   # окна берегут ресурсы: облик почти неподвижен, лишнее не рисуется
                    self.status["tight"] = tight
                    log.info("🧠 Память %s — анимации окон %s", "на пределе" if tight else "снова есть", "на минимуме" if tight else "как обычно")
                    self.emit("status", status=self.status)
                calm = 0 if p["tight"] else calm + 1
                if self.s.get("device", "light_auto") and calm >= 30:
                    # лёгкий режим включался сам из-за памяти, а полчаса уже свободно — возвращаем точное распознавание
                    self.s.update({"device": {"light_auto": False}})
                    log.info("🧠 Памяти снова хватает полчаса — выключаю лёгкий режим, который включала сама")
                    self.set_light(False)
                if streak >= 2 and self.s.get("device", "mem_warn") is not False and (not told or time.monotonic() - told > 6 * 3600):
                    told = time.monotonic()
                    top = top_memory(3, skip=())
                    st = self.device_status()
                    auto = ""
                    if not st["light"] and self.s.get("device", "auto_light") is not False:
                        # компьютер уже ждёт память — не только советуем, а сами разгружаемся (это обратимо)
                        self.s.update({"device": {"light_auto": True}})
                        done = self.set_light(True)
                        st = self.device_status()
                        auto = ("Перехожу в лёгкий режим" + (": " + ", ".join(done) if done else "") + " — освободится "
                                "память. Когда станет свободнее, верну как было; вернуть сразу — студия → «Dewiar.pro» → «Лёгкий режим». ")
                    text = auto + pressure_text(p, top, light=st["light"], advice=st.get("advice", ""))
                    self.mem["text"] = text
                    log.warning("🧠 Памяти мало: свободно %.2f ГБ из %.1f, подкачка %s%%, PSI %s; больше всех: %s", p["free"], p["total"],
                                p["swap"], p["psi"], ", ".join(f"{k} {v} ГБ" for k, v in top) or "—")
                    self._push_quiet("Компьютеру не хватает памяти", text)
            except Exception as e:  # noqa: BLE001
                log.debug("проверка памяти: %s", e)
            every = float(os.environ.get("DEWIAR_MEM_EVERY") or 60)
            if p.get("tight") or (p.get("psi10") or 0) >= 10:
                every = min(every, 10.0)                  # тесно — следим чаще, чтобы успеть до «замирания»
            if self.stopping.wait(every):
                return

    def set_light(self, on):
        """Лёгкий режим вкл/выкл -> [что сделано, словами]. Запоминает отпечаток железа: выключили сами — для этого
        компьютера _device_check больше не включает. Перестраивает движки речи; при выключении догружает GigaAM."""
        from device import light_plan
        sig = (getattr(self, "device", None) or {}).get("sig", "")
        done = []
        if on:
            plan, done = light_plan(self.s.get("stt"), self.s.get("tts"), cloud_stt=self._cloud_stt_ok(),
                                    account_stt=self.account.service_url("stt"))
            self.s.update({"device": {"light": True, "sig": sig, "light_stt": plan.get("stt") or ""}})
            self._apply_light_stt(plan.get("stt"))
            if plan.get("tts") == "piper":
                self.s.update({"tts": {"engine": "piper"}})
        else:
            self.s.update({"device": {"light": False, "sig": sig, "notice": ""}})
            st = self.s.get("stt") or {}
            rem = st.get("remote") or {}
            if st.get("engine") == "vosk":
                self.s.update({"stt": {"engine": "gigaam"}})
                done.append("распознавание — снова точный GigaAM")
            elif (st.get("engine") == "remote" and self.s.get("device", "light_stt") in ("cloud", "account")
                  and (rem.get("cloud") or rem.get("from_account"))):
                # №689 (13.11): лёгкий режим отдал речь серверу Dewiar, а выключаясь, возвращал только голос — распознавание
                # так и оставалось на сервере («у меня стоит локальное, а там — сервер Dewiar»). Отдал лёгкий режим — он и вернёт.
                self.s.update({"stt": {"engine": "gigaam", "remote": {"cloud": False, "from_account": False}}})
                done.append("распознавание — снова своё (GigaAM)")
            self.s.update({"device": {"light_stt": ""}})
            # голос Piper, потому что Vosk на этом компьютере не успевал за речью (engine_remote._vosk_slow, auto_piper), —
            # остаётся Piper: иначе после лёгкого режима снова минуты на загрузку и секунды на фразу (пакет 22.10, №185)
            if self.s.get("tts", "engine") == "piper" and not self.s.get("tts", "auto_piper"):
                self.s.update({"tts": {"engine": "vosk"}})
                done.append("голос — снова Vosk")
        log.info("Лёгкий режим %s: %s", "включён" if on else "выключен", ", ".join(done) or "без изменений")
        self.apply_engines()
        if not on and isinstance(self.stt, GigaAMSTT) and not self.stt.ready:
            threading.Thread(target=self._background_loads, daemon=True).start()
        elif not on:
            self.ensure_voice(self.s.get("persona"))
        self.emit("settings", settings=self.s.snapshot())
        self.emit("device", **self.device_status())
        return done

    def _apply_light_stt(self, how):
        """Куда отдать распознавание: cloud — облако по ключу, account — сервер распознавания аккаунта, vosk — свой Vosk."""
        if how == "cloud":
            self.cloud.set_stt(True)
        elif how == "account":
            self.s.update({"stt": {"engine": "remote", "remote": {"base_url": self.account.service_url("stt"),
                                                                  "api_key": self.account.token(), "model": "gigaam-v3",
                                                                  "language": "ru", "from_account": True}}})
        elif how == "vosk":
            self.s.update({"stt": {"engine": "vosk"}})

    def _light_upgrade(self):
        """Слабый компьютер распознаёт речь лёгким Vosk, а появился вход или ключ Dewiar — отдаём речь серверу."""
        if not self.s.get("device", "light") or self.s.get("stt", "engine") != "vosk":
            return
        if time.time() - float(self.s.get("device", "stt_slow_at") or 0) < 86400:
            return                                        # сервер недавно был медленным — сутки не переключаем (№331)
        how = "cloud" if self._cloud_stt_ok() else "account" if self.account.service_url("stt") else ""
        if not how:
            return
        self.s.update({"device": {"light_stt": how}})
        self._apply_light_stt(how)
        self.apply_engines()
        self.s.update({"device": {"notice": "", "stt_auto": True}})
        self.emit("settings", settings=self.s.snapshot())
        self.emit("device", **self.device_status())
        self.push("Речь распознаёт сервер Dewiar", "Компьютер слабый — теперь распознаёт сервер: быстрее и точнее.", telegram=False)

    def _stt_timing(self, stt, ms):
        """№331 (пакет 27.10): слабый компьютер сам отдал речь серверу («быстрее и точнее»), а сервер распознавал по
        21–25 с на фразу (вечер, нагрузка, VPN). Три медленные фразы подряд (> 8 с) — возвращаем свой Vosk и сутки
        не переключаем. Только если на сервер переключили мы сами, а не человек."""
        if not self.s.get("device", "stt_auto"):
            return
        slow = getattr(self, "_stt_slow_n", 0)
        self._stt_slow_n = slow + 1 if ms > 8000 else 0
        if self._stt_slow_n < 3:
            return
        self._stt_slow_n = 0
        log.info("Речь на сервере распознаётся медленно (%d мс) — возвращаю распознавание на этот компьютер (Vosk)", ms)
        if self.s.get("cloud", "stt"):
            try:
                self.cloud.set_stt(False)
            except Exception:  # noqa: BLE001
                pass
        self._apply_light_stt("vosk")
        self.s.update({"device": {"stt_auto": False, "stt_slow_at": time.time()}})
        self.apply_engines()
        self.emit("settings", settings=self.s.snapshot())
        self.push("Речь снова распознаёт этот компьютер", "Сервер Dewiar сейчас распознаёт медленно — вернул распознавание сюда, так быстрее.", telegram=False)

    def _cloud_key_gone(self):
        """Ключ dw- удалили или перевыпустили на сайте. Вошли аккаунтом — переходим на облако по аккаунту (один раз,
        под _key_gone_lock: ошибку ключа ловят несколько потоков сразу). -> True, если думаем по аккаунту."""
        if not self.account.logged_in() or self.s.get("cloud", "account"):
            return False
        with self._key_gone_lock:
            if self.s.get("cloud", "account"):
                return True
            was_active = self.s.get("llm", "active") == "dewiar-cloud"
            old = (self.s.get("cloud", "key") or "")[-4:]
            self.s.update({"cloud": {"key": "", "account": False}})
            self._account_cloud(force_active=was_active, quiet=True)
            if not self.s.get("cloud", "account"):
                return False
        log.info("☁ Ключ Dewiar …%s больше не действует — думаю по аккаунту dewiar.pro", old)
        self.push("Ключ Dewiar больше не действует", "Его удалили на сайте — теперь думаю по аккаунту dewiar.pro, ничего делать не нужно.",
                  telegram=False)
        return True

    BRAIN_FLAP_QUIET = 6 * 3600                 # №591: после сказанного «не отвечает» — столько часов о разрывах молчим

    def _brain_flap(self, kind, title, text):
        """№591 (06.11, нестабильный интернет): «Лира постоянно сообщает поверх всех окон: соединение с таким-то мозгом
        восстановлено, потеряно; вылезает посреди экрана, а спрятать нельзя» — в журнале три «не отвечает → снова на
        связи» за полдня, каждый раз окно Windows и виджет из трея. Теперь спокойно: тихо (без окна системы, виджет не
        поднимается), строкой в виджете; «не отвечает» — один раз за BRAIN_FLAP_QUIET, «снова на связи» — только после
        сказанного «не отвечает». Повторные разрывы — только в журнал. kind — "down" | "back"."""
        now = time.monotonic()
        if kind == "down":
            if now - getattr(self, "_brain_down_at", -1e9) < self.BRAIN_FLAP_QUIET:
                log.info("🧠 Снова переключился на модели Dewiar — о разрыве уже говорил, не тревожу")
                return
            self._brain_down_at, self._brain_down_open = now, True
            self._brain_note = f"{title}: {text}"
            self.note(self._brain_note)
            self.push(title, text, telegram=False, quiet=True)
            return
        if not getattr(self, "_brain_down_open", False):
            log.info("🧠 Модель снова на связи — о разрыве не говорили, молчу")
            return
        self._brain_down_open = False
        if (self.status or {}).get("note") == self._g(getattr(self, "_brain_note", "")):
            self.note("")
        self.push(title, text, telegram=False, quiet=True)

    def _ensure_brain(self, why="start"):
        """Рабочий «мозг» сам, без настроек. Есть вход dewiar.pro или ключ Dewiar, а модель не выбрана или не отвечает
        (например, домашний сервер из преднастроенной сборки вне дома) — переключаемся на модели Dewiar и помним
        прежнюю в llm.auto_from; она снова ответила — возвращаемся к ней. Ручной выбор за последний час не трогаем.
        Речь: свой GigaAM не загрузился, а облако умеет распознавать — отдаём речь серверу Dewiar (тот же GigaAM).
        Вызывается при запуске, после входа, после подключения ключа и раз в 10 минут (_brain_watch). Ходит в сеть."""
        from cloud import CloudError, PROFILE_ID, fetch
        import egress
        if egress.local_only():                                # стоп-кран: в модели Dewiar сами не переключаемся
            return
        if not (self.account.logged_in() or self.s.get("cloud", "key")):
            return
        with self._brain_lock:
            active = self.s.get("llm", "active") or ""
            profiles = self.s.get("llm", "profiles") or {}
            back = self.s.get("llm", "auto_from") or ""
            if active and active not in profiles:
                # активная модель указывает на удалённый профиль (например, профиль облака убрали, а выбор остался) —
                # это «модель не выбрана», а не выбор человека
                log.info("🧠 Активной модели «%s» нет в «Мозге» — считаю, что модель не выбрана", active)
                self.s.update({"llm": {"active": ""}})
                active = ""

            def alive(pid):
                """Отвечает ли модель профиля: две попытки списка моделей — сервер мог моргнуть."""
                prof = profiles.get(pid)
                if not prof:
                    return False
                for i in range(2):
                    try:
                        list_models(prof, timeout=4)
                        return True
                    except LLMError:
                        if i == 0:
                            self.stopping.wait(2)
                    except Exception:  # noqa: BLE001
                        return False
                return False
            if active == PROFILE_ID and back and back in profiles and alive(back):
                self.s.update({"llm": {"active": back, "auto_from": ""}})        # свой сервер снова отвечает — к нему
                log.info("🧠 «%s» снова отвечает — думаю им", profiles[back].get("name", back))
                self._brain_flap("back", "Ваша модель снова на связи", f"Думаю моделью «{profiles[back].get('name', back)}».")
                self.emit("settings", settings=self.s.snapshot())
                return
            # ручной выбор модели час не перебиваем; но «никакой модели» человек не выбирает — её чиним всегда
            manual = bool(active) and time.monotonic() - getattr(self, "_brain_manual", -1e9) < 3600
            if active != PROFILE_ID and not manual and not (active and alive(active)):
                was = profiles.get(active, {}).get("name", active) if active else ""
                if (self.s.get("llm", "active") or "") != active or \
                        (active and time.monotonic() - getattr(self, "_brain_manual", -1e9) < 3600):
                    return                                     # пока проверяли, модель выбрали сами — не спорим
                # №940 (21.11: «когда падает мой сервер, приложение перекидывает на облако Dewiar… все галочки страховки
                # сняла, но оно всё равно переключается»): своя модель или свой сервер не отвечает — в облако только с
                # согласия («Если своя модель не отвечает — через Dewiar»); Dewiar Server дома и сервис по ключу — по «Подстраховке»
                if active:
                    from health import brain_kind
                    kind = brain_kind(profiles.get(active) or {})
                    home = active == "dewiar-home" or str((profiles.get(active) or {}).get("name") or "").startswith("Dewiar Server")
                    if self.s.get("llm", "key_fallback") is False or \
                            (kind in ("local", "server") and not home and not self.s.get("llm", "own_fallback")):
                        log.info("🧠 «%s» не отвечает — в облако Dewiar не перехожу: подстраховка выключена", was)
                        return
                if self.account.logged_in() and (not self.s.get("cloud", "key") or self.s.get("cloud", "account")):
                    self._account_cloud(force_active=True, quiet=True)
                elif self.s.get("cloud", "key") and PROFILE_ID in profiles:
                    self.s.update({"llm": {"active": PROFILE_ID}})
                elif self.s.get("cloud", "key"):
                    # ключ есть, а моделей Dewiar в «Мозге» нет (например, восстановили копию настроек, сделанную до
                    # подключения: ключ остался, список моделей старый) — подключаем заново тем же ключом
                    key = self.s.get("cloud", "key")
                    try:
                        self.cloud.connect(key, self.cloud.url, account=bool(self.s.get("cloud", "account")) or not key.lower().startswith("dw-"))
                        log.info("☁ Ключ Dewiar был, а моделей в «Мозге» не было — подключил заново")
                    except CloudError as e:
                        log.info("☁ Ключ Dewiar есть, моделей нет, подключить не вышло: %s", e)
                if self.s.get("llm", "active") == PROFILE_ID:
                    if active:
                        self.s.update({"llm": {"auto_from": active}})
                    log.info("🧠 %s — думают модели Dewiar (%s)", f"«{was}» не отвечает" if was else "модель не выбрана", why)
                    msg = ((f"«{was}» сейчас не отвечает — " if was else "") + "подключил модели Dewiar"
                           + (" по вашему аккаунту." if self.s.get("cloud", "account") else " по ключу.")
                           + (" Когда ваш сервер ответит, вернусь к нему сам." if was else ""))
                    if was:
                        self._brain_flap("down", "Думают модели Dewiar", msg)
                    else:
                        self.push("Думают модели Dewiar", msg, telegram=False)
                    self.probe_tools_bg()
                    self.emit("settings", settings=self.s.snapshot())
                    self.emit("cloud", **self.cloud.status())
            # подключено (ключ или вход аккаунтом), а моделей Dewiar в «Мозге» нет, хотя думает своя модель — возвращаем их
            # в список запасным вариантом, не перебивая выбор
            if self.s.get("cloud", "key") and PROFILE_ID not in (self.s.get("llm", "profiles") or {}):
                key = self.s.get("cloud", "key")
                try:
                    self.cloud.connect(key, self.cloud.url, account=bool(self.s.get("cloud", "account")) or not key.lower().startswith("dw-"),
                                       activate=not self.s.get("llm", "active"))
                    log.info("☁ Модели Dewiar вернулись в «Мозг» (%s)", "по аккаунту" if self.s.get("cloud", "account") else "по ключу")
                    self.emit("settings", settings=self.s.snapshot())
                except CloudError as e:
                    log.info("☁ Вернуть модели Dewiar в «Мозг» не вышло: %s", e)
            # распознавание: умеет ли облако речь — спрашиваем у сервера каждый раз; свой GigaAM не загрузился — речь
            # серверу, временно (№513: stt.auto_from помнит выбор человека)
            self._cloud_caps()
            self._stt_temp_server()

    # ---------- №513: временная замена распознавания не перезаписывает выбор человека ----------
    # Пакет 04.11, №513: «после обновления слетают настройки распознавания — переключается на «Сервер Dewiar»». Ключ
    # Dewiar подключался через 6 с после запуска, пока GigaAM ещё грузился (stt_ready=False — «ещё не готов», а не
    # «сломался»), _ensure_brain отдавал речь серверу и записывал это в настройки насовсем. Теперь: на сервер — только
    # если своя модель правда не загрузилась; выбор человека — в stt.auto_from; при следующем запуске и раз в час
    # пробуем свою модель снова и возвращаемся к ней; студия показывает «временно — сервер Dewiar».

    def _own_stt_failed(self):
        """Своя модель распознавания не загрузилась (не «ещё грузится», а ошибка) -> bool."""
        stt = getattr(self, "stt", None)
        if isinstance(stt, GigaAMSTT):
            return not stt.ready and not stt.loading and bool(stt.error)
        from listen import NoSTT
        return isinstance(stt, NoSTT)

    def _stt_temp_server(self, quiet=False):
        """Своя модель (gigaam/vosk) не загрузилась, а облако умеет речь — временно распознаёт сервер Dewiar; выбор
        человека помним в stt.auto_from. -> True, если переключили."""
        st = self.s.get("stt") or {}
        if st.get("engine") not in ("gigaam", "vosk") or not self._own_stt_failed() or not self._cloud_stt_ok():
            return False
        own = st["engine"]
        try:
            self._apply_light_stt("cloud")
        except Exception as e:  # noqa: BLE001
            log.info("🎤 Временно отдать речь серверу не вышло: %s", e)
            return False
        self.s.update({"stt": {"auto_from": own}})
        self._stt_retry_at = time.monotonic()
        self.apply_engines()
        log.info("🎤 Свой %s не загрузился — временно речь распознаёт сервер Dewiar (выбор «%s» сохранён)",
                 "GigaAM" if own == "gigaam" else "Vosk", own)
        if not quiet and not getattr(self, "_stt_was_temp", False):
            self.push("Речь распознаёт сервер Dewiar — временно", "Своя модель распознавания не загрузилась — пока речь "
                      "распознаёт сервер Dewiar (тот же GigaAM). Ваш выбор в «Слухе» сохранён: когда своя модель "
                      "загрузится, вернусь к ней сам.", telegram=False)
        self.emit("settings", settings=self.s.snapshot())
        return True

    def _stt_choice_back(self):
        """При запуске: прошлый раз речь временно распознавал сервер (stt.auto_from) — сначала снова пробуем свою модель
        (выбор человека); не загрузится — _background_loads опять временно отдаст речь серверу, без уведомления."""
        back = self.s.get("stt", "auto_from") or ""
        if not back:
            return False
        st = self.s.get("stt") or {}
        if st.get("engine") != "remote" or not (st.get("remote") or {}).get("cloud"):
            self.s.update({"stt": {"auto_from": ""}})          # человек сам выбрал другое — помнить нечего
            return False
        self.s.update({"stt": {"engine": back, "auto_from": "", "remote": {"cloud": False}}})
        self._stt_was_temp = True
        log.info("🎤 Распознавание — снова «%s», как выбрано в «Слухе» (сервер Dewiar был временной заменой)", back)
        return True

    def _stt_retry_own(self, every=3600):
        """Раз в час (при _brain_watch): речь временно распознаёт сервер — пробуем вернуть свою модель. Рецензия 0.82:
        GigaAM грузится долго и тяжело — не в потоке _brain_watch, а в отдельном (не больше одного сразу), и только если
        модель уже скачана (cached); не загрузилась из-за нехватки памяти — не повторяем.
        -> True, если вернулись сразу (модель уже готова или Vosk); поток загрузки — в self._stt_retry_thread."""
        back = self.s.get("stt", "auto_from") or ""
        if not back:
            return False
        st = self.s.get("stt") or {}
        if st.get("engine") != "remote" or not (st.get("remote") or {}).get("cloud"):
            self.s.update({"stt": {"auto_from": ""}})
            return False
        if time.monotonic() - getattr(self, "_stt_retry_at", -1e9) < every:
            return False
        th = getattr(self, "_stt_retry_thread", None)
        if th is not None and th.is_alive():                  # прошлая попытка ещё грузит — вторую не начинаем
            return False
        self._stt_retry_at = time.monotonic()
        if back == "gigaam":
            name = self._asr_name() if hasattr(self, "_asr_name") else (st.get("gigaam_model") or "gigaam-v3-e2e-rnnt")
            g = self.gigaam if getattr(self, "gigaam", None) and self.gigaam.model_name == name else GigaAMSTT(name)
            if not g.ready:
                if getattr(g, "oom", False):
                    log.info("🎤 Свой GigaAM не загрузился из-за нехватки памяти — не повторяю, распознаёт сервер Dewiar")
                    return False
                if not g.cached():
                    log.info("🎤 Свой GigaAM не скачан — в фоне не качаю, пока распознаёт сервер Dewiar")
                    return False
                self._stt_retry_thread = threading.Thread(target=self._stt_retry_load, args=(g, back), name="stt-retry", daemon=True)
                self._stt_retry_thread.start()
                return False
            self.gigaam = g
        elif getattr(self, "vosk_stt", None) is None:
            return False
        return self._stt_back_own(back)

    def _stt_retry_load(self, g, back):
        """Поток: загрузить свой GigaAM (с пониженным приоритетом) и, если вышло, вернуть выбор человека."""
        try:
            try:
                from engine_base import low_priority
                low_priority()
            except Exception:  # noqa: BLE001
                pass
            if not g.load():
                log.info("🎤 Свой GigaAM всё ещё не загружается (%s) — пока распознаёт сервер Dewiar", g.error or "без причины")
                return
            self.gigaam = g
            self._stt_back_own(back)
        except Exception:  # noqa: BLE001
            log.exception("распознавание: возврат своей модели")

    def _stt_back_own(self, back):
        """Своя модель готова — вернуть выбор человека (если он не выбрал другое, пока грузили). -> bool."""
        if (self.s.get("stt", "auto_from") or "") != back:      # пока грузили, человек выбрал сам
            return False
        self.s.update({"stt": {"engine": back, "auto_from": "", "remote": {"cloud": False}}})
        self.apply_engines()
        self.status["stt_ready"] = getattr(self.stt, "ready", True)
        log.info("🎤 Своя модель распознавания загрузилась — снова распознаёт этот компьютер («%s»)", back)
        self.push("Речь снова распознаёт этот компьютер", "Своя модель распознавания загрузилась — вернул ваш выбор из «Слуха».",
                  telegram=False)
        self.emit("settings", settings=self.s.snapshot())
        return True

    def _brain_watch(self):
        """Фоновый поток: через 20 с после запуска (сеть и вход уже есть) и затем раз в 10 минут — проверить «мозг»
        и освежить прокси Dewiar. Сроки меняются переменными DEWIAR_BRAIN_WAIT/DEWIAR_BRAIN_EVERY (для проверок)."""
        if self.stopping.wait(20 if not self.wav_input else float(os.environ.get("DEWIAR_BRAIN_WAIT") or 86400)):
            return
        why = "запуск"                                         # причина в журнале: первый раз — запуск, дальше — проверка раз в 10 минут
        while not self.stopping.is_set():
            try:
                self._lan_fetch()                              # дома — к сайту напрямую, без прокси (до остального: оно ходит туда же)
            except Exception as e:  # noqa: BLE001
                import httpx
                if isinstance(e, (httpx.HTTPError, OSError)):  # №917: сеть оборвалась — не сбой программы и не отчёт «сам при сбое»
                    log.info("Адрес сайта в домашней сети не узнал: %s", e)
                else:
                    log.exception("адрес сайта в домашней сети")
            try:
                self._ensure_brain(why)
            except Exception:  # noqa: BLE001
                log.exception("мозг: проверка")
            try:
                self._stt_retry_own()                          # №513: речь временно у сервера — раз в час пробуем свою модель
            except Exception:  # noqa: BLE001
                log.exception("распознавание: возврат своей модели")
            why = "проверка"
            try:
                self._dewiar_proxy_fetch()                     # прокси Dewiar (если включён) — свежий, пока сайт открывается
            except Exception:  # noqa: BLE001
                log.exception("прокси Dewiar")
            self._disk_check()

            if self.stopping.wait(float(os.environ.get("DEWIAR_BRAIN_EVERY") or 600)):
                return

    def _disk_check(self):
        """Отчёт №395 (29.10): диск заполнился — звук, настройки и временные файлы перестали работать, а человек видел
        только «Микрофон недоступен». Места меньше 300 МБ — говорим прямо (в виджете и уведомлением, не чаще раза в 6 ч)."""
        free = disk_free_mb()
        if free is None or free >= float(os.environ.get("DEWIAR_DISK_MIN_MB") or 300):
            return False
        if time.monotonic() - getattr(self, "_disk_warned", -1e9) > 6 * 3600:
            self._disk_warned = time.monotonic()
            log.warning("💾 Мало места на диске: %.0f МБ", free)
            self.note(disk_full_note())
            try:
                self.push("Dewiar: диск заполнен", disk_full_note(), telegram=False)
            except Exception:  # noqa: BLE001
                pass
        return True

    # ---------- заявка на Dewiar из программы и перенос кодом ----------

    def _cloud_connected(self, r, why):
        """После подключения ключа: студия видит профиль, модель проверяется на инструменты, мозг — в порядке."""
        self.s.update({"llm": {"auto_from": ""}})
        self.emit("settings", settings=self.s.snapshot())
        self.probe_tools_bg()
        self._light_upgrade()
        threading.Thread(target=self._ensure_brain, args=(why,), daemon=True).start()
        return r

    def join_send(self, name, contact, note=""):
        """Заявка на модели Dewiar: одобрят (или само) — ключ подключится сам (_join_loop). -> ответ облака без секрета."""
        import cloud as C
        url = self.s.get("cloud", "url") or C.DEFAULT_URL
        d = C.join_send(url, (name or "").strip(), (contact or "").strip(), (note or "").strip(), ids=C.device_ids(self.s))
        self.s.update({"cloud": {"join": {"id": d.get("id"), "secret": d.get("secret"), "url": url}}})
        if d.get("key"):
            self._join_done(d["key"], d)
        return {k: v for k, v in d.items() if k not in ("secret", "key")}

    def join_check(self):
        """Заявку одобрили? -> {status, text} (ключ — сразу подключается)."""
        import cloud as C
        j = self.s.get("cloud", "join") or {}
        if not j.get("id"):
            return {"status": ""}
        try:
            d = C.join_status(j.get("url") or C.DEFAULT_URL, j["id"], j.get("secret", ""))
        except C.CloudError as e:
            if "не найдена" in str(e):
                self.s.update({"cloud": {"join": {"id": 0, "secret": "", "url": ""}}})
                return {"status": "gone", "text": "Заявка не нашлась — отправьте новую."}
            raise
        if d.get("status") == "ok" and d.get("key"):
            self._join_done(d["key"], d)
        elif d.get("status") == "no":
            self.s.update({"cloud": {"join": {"id": 0, "secret": "", "url": ""}}})
            self.emit("settings", settings=self.s.snapshot())
        return {k: v for k, v in d.items() if k != "key"}

    def _join_done(self, key, d):
        j = self.s.get("cloud", "join") or {}
        auto = bool(j.get("auto"))
        if j.get("standby"):                      # запасной мозг для своей модели: подключить, но главной не делать
            r = self.cloud.connect(key, j.get("url", ""), activate=False)
            self.s.update({"cloud": {"join": {"id": 0, "secret": "", "url": "", "auto": False, "standby": False}}})
            self.emit("settings", settings=self.s.snapshot())
            self.emit("cloud", **self.cloud.status())
            log.info("☁ Запасной мозг Dewiar подключён — своя модель остаётся главной")
            self.note("Запасной мозг Dewiar подключён: если своя модель не ответит, отвечу через него.")
            return r
        r = self.cloud.connect(key, j.get("url", ""))
        # №567: заряд остался на прежнем ключе этого компьютера — карточка «Мозга» предложит перенести его сюда
        self.s.update({"cloud": {"join": {"id": 0, "secret": "", "url": "", "auto": False}, "prev": str(d.get("prev") or "")[:20]}})
        self._cloud_connected(r, "автоподключение" if auto else "заявка одобрена")
        import cloud as C
        text = ("Я подключена к мозгу Dewiar и готова. Спросите меня что-нибудь!" if auto else
                "Готово — Dewiar подключён" + (f" («{d.get('reply')}»)" if d.get("reply") else "") + ". Спроси меня что-нибудь!")
        log.info("☁ %s — ключ подключён (%s)", "Автоподключение к Dewiar" if auto else "Заявка на Dewiar одобрена", d.get("gift") or "?")
        self.emit("cloud", **self.cloud.status())
        # 0.82.1 (владелец 04.11: «много новых людей, а донатов нет»): не «бесплатный мозг», а честно — сколько примерно
        # ответов в подарке и где пополнить (или что подарок на этом компьютере уже был)
        self.push("Dewiar подключён", C.gift_text(d) if auto or d.get("gift") else "Заявку одобрили — модели Dewiar работают.", telegram=False)
        try:
            self.announce(text)
        except Exception:  # noqa: BLE001
            pass

    def auto_join(self, why="первый запуск"):
        """Автоподключение (0.69; владелец 29.10: «за наш счёт по умолчанию — важно, чтобы у пользователя всё работало сразу;
        взять хотя бы что-то для узнавания, контакт попросить позже»). Мозга нет, ключа и входа нет, заявки нет — заявка
        auto: имя из системы и устройство, без контакта; сайт одобряет сам, ключ подключается сразу. Не чаще раза в час
        (нет сети — попробуем при следующем вопросе). Выключатель — cloud.auto_join: false. -> True, если ключ уже здесь."""
        import cloud as C
        if self.s.get("cloud", "auto_join") is False or self.s.get("llm", "active") or self.s.get("cloud", "key"):
            return False
        if self.s.get("cloud", "forgot"):            # «Убрать ключ» (0.82.1): ключ не нужен — сами не подключаемся снова
            return False
        if self.account.logged_in() or (self.s.get("cloud", "join") or {}).get("id"):
            return False
        if self.wav_input and not os.environ.get("DEWIAR_AUTOJOIN"):
            return False
        if time.time() - float(self.s.get("cloud", "auto_tried") or 0) < 3600:
            return False
        if not getattr(self, "_auto_lock", None):
            self._auto_lock = threading.Lock()
        if not self._auto_lock.acquire(blocking=False):
            return False
        try:
            self.s.update({"cloud": {"auto_tried": time.time()}})
            url = self.s.get("cloud", "url") or C.DEFAULT_URL
            d = C.join_send(url, _who_am_i(), "", "", device=f"компьютер {OS_NAME}", auto=True, ids=C.device_ids(self.s))
            self.s.update({"cloud": {"join": {"id": d.get("id"), "secret": d.get("secret"), "url": url, "auto": True}, "auto": True}})
            log.info("☁ Автоподключение (%s): заявка №%s — %s", why, d.get("id"), "ключ сразу" if d.get("key") else "ждёт одобрения")
            if d.get("key"):
                self._join_done(d["key"], d)
                return True
        except Exception as e:  # noqa: BLE001 — нет сети или сайт не ответил: пробный разговор, попробуем позже
            log.info("☁ Автоподключение не вышло (%s): %s", why, e)
        finally:
            self._auto_lock.release()
        return False

    def standby_join(self):
        """«Если своя модель не отвечает — отвечать через Dewiar» (29.10): мозга Dewiar ещё нет — заявка, как при
        автоподключении (сайт одобряет сам), но ключ подключается запасным: своя модель остаётся главной. -> True, если готово."""
        import cloud as C
        if (self.s.get("llm", "profiles") or {}).get(C.PROFILE_ID):
            return True
        if self.s.get("cloud", "key") or (self.s.get("cloud", "join") or {}).get("id"):
            return False
        url = self.s.get("cloud", "url") or C.DEFAULT_URL
        d = C.join_send(url, _who_am_i(), "", "", device=f"компьютер {OS_NAME}", auto=True, ids=C.device_ids(self.s))
        self.s.update({"cloud": {"join": {"id": d.get("id"), "secret": d.get("secret"), "url": url, "auto": True, "standby": True}}})
        log.info("☁ Запасной мозг Dewiar: заявка №%s — %s", d.get("id"), "ключ сразу" if d.get("key") else "ждёт одобрения")
        if d.get("key"):
            self._join_done(d["key"], d)
            return True
        return False

    def contact_set(self, name, contact):
        """«Как к вам обращаться и как связаться» — дополнить автоподключение (cloud.php /me/contact). -> ответ сайта."""
        import cloud as C
        if not self.s.get("cloud", "key"):
            raise C.CloudError("сначала подключите Dewiar")
        d = C.fetch(self.cloud.url, self.cloud.key, "/me/contact", body={"name": (name or "").strip(), "contact": (contact or "").strip()})
        self.s.update({"cloud": {"contact_done": True}})
        return d

    def contact_get(self):
        import cloud as C
        if not self.s.get("cloud", "key"):
            return {"auto": False}
        d = C.fetch(self.cloud.url, self.cloud.key, "/me/contact")
        return dict(d, asked=bool(self.s.get("cloud", "contact_done")))

    def _join_loop(self):
        """Фоновый поток: пока ждём заявку — раз в минуту спрашиваем, не одобрили ли (при вводе из wav — не работает)."""
        every = os.environ.get("DEWIAR_JOIN_EVERY")                  # для проверок: опрос и при вводе из wav, чаще
        if (self.wav_input and not every) or self.stopping.wait(1 if every else 15):
            return
        while not self.stopping.is_set():
            if (self.s.get("cloud", "join") or {}).get("id"):
                try:
                    self.join_check()
                except Exception as e:  # noqa: BLE001
                    log.debug("заявка на Dewiar: %s", e)
            if self.stopping.wait(float(os.environ.get("DEWIAR_JOIN_EVERY") or 60)):
                return

    def pair_new(self):
        """«Подключить ещё устройство» (0.56): код из 6 цифр на 10 минут — и для ключа dw-, и для входа аккаунтом
        (новое устройство войдёт тем же аккаунтом без пароля). -> {code, expires, link (QR), app, account}"""
        import cloud as C
        tok, _, url = self.credentials()
        if not tok:
            raise C.CloudError("здесь ещё нет входа в Dewiar — подключите Dewiar или введите код с другого устройства")
        return C.fetch(url or self.cloud.url, tok, "/pair/new", body={})

    def _has_own_brain(self):
        """Работает своя модель (не облако Dewiar)? Тогда код с другого устройства её не трогает."""
        act = self.s.get("llm", "active") or ""
        prof = (self.s.get("llm", "profiles") or {}).get(act) or {}
        return bool(act and prof.get("base_url") and not prof.get("cloud"))

    def pair_claim(self, code, url=""):
        """Код с другого устройства -> это устройство — та же Лира: тот же ключ dw- или вход тем же аккаунтом.
        Своя модель остаётся главной (раньше код её заменял на облако — письмо пользователя 28.10); облако — запасом.
        После — синхронизация сразу. -> {account, login, brain_kept, ...}"""
        import cloud as C
        u = (url or "").strip() or self.s.get("cloud", "url") or C.DEFAULT_URL
        d = C.public(u, "/pair/claim", {"code": re.sub(r"\D", "", str(code))})
        cred = d.get("key") or ""
        if not cred:
            raise C.CloudError("код не подошёл")
        keep = self._has_own_brain()
        if d.get("account"):
            from account import AccountError
            try:
                st = self.account.adopt(re.sub(r"/(?:dwrapp/)?cloud\.php.*$|/dwrapp/?$", "", C.base_of(u)) or "https://dewiar.pro", cred)
            except AccountError as e:
                raise C.CloudError(str(e)) from e
            r = dict(self.cloud.connect(cred, u, account=True, activate=not keep), account=True, login=st.get("login", ""))
        else:
            r = dict(self.cloud.connect(cred, u, activate=not keep), account=False)
        r["brain_kept"] = keep
        sy = getattr(self, "sync", None)
        if sy is not None:
            sy.state["rev"] = 0                      # всё с начала: память, заметки, дела другого устройства — сюда
            sy.soon.set()
        log.info("🔗 Подключено к своему Dewiar кодом с другого устройства (%s)", "аккаунт" if d.get("account") else "ключ")
        return self._cloud_connected(r, "код другого устройства")

    def _cloud_use(self, account=False):
        """«Отвечать моделями Dewiar» (студия, телефон, первый ответ без модели): сделать модели Dewiar активными тем,
        что есть, — своим ключом dw-… или входом аккаунтом dewiar.pro. Ключа нет и вход не выполнен — понятная ошибка.
        account — человек сам выбрал «по входу аккаунтом» (№1459, 12.12: «подключён по логину и паролю, а заряд в
        процентах» — на компьютере остался прежний ключ, и кнопка «по этому входу» подключала снова его): ключ этого
        компьютера уступает аккаунту, баланс — в талерах, как на других устройствах. -> cloud.status() + profile."""
        from cloud import CloudError, PROFILE_ID, key_gone
        switched = False
        if account and self.s.get("cloud", "key") and not self.s.get("cloud", "account"):
            if not self.account.logged_in():
                raise CloudError("войдите в аккаунт dewiar.pro (раздел «Dewiar.pro»)")
            old = self.s.get("cloud", "key") or ""
            log.info("☁ Модели Dewiar — по входу аккаунтом вместо ключа …%s (выбрал человек)", old[-4:])
            # рецензия 1.1.83: ключ уступает аккаунту, только когда вход правда подключился; прежний — в prev_key (его
            # остаток на сайте не пропадает — вернуть или перенести можно им), не вышло — ключ на месте, как был
            self.s.update({"cloud": {"key": "", "account": False, "prev_key": old}})
            try:
                self._account_cloud(force_active=True, quiet=True, strict=True)
            except Exception:
                self.s.update({"cloud": {"key": old, "account": False}})
                try:
                    self.cloud.connect(old, self.cloud.url)
                except Exception:  # noqa: BLE001 — ключ в настройках, облако догонит при следующей проверке
                    pass
                raise
            switched = True
        key, acc = self.s.get("cloud", "key") or "", bool(self.s.get("cloud", "account"))
        if switched:
            pass
        elif key and not acc:
            try:
                self.cloud.connect(key, self.cloud.url)
            except CloudError as e:
                if not (key_gone(e) and self.account.logged_in()):
                    raise
                self.s.update({"cloud": {"key": "", "account": False}})       # свой ключ удалён на сайте — дальше по аккаунту
                key = ""
        if not switched and (not key or acc):
            if not self.account.logged_in():
                raise CloudError("войдите в аккаунт dewiar.pro (раздел «Dewiar.pro») или вставьте ключ Dewiar")
            self._account_cloud(force_active=True, quiet=True, strict=True)
        self.s.update({"llm": {"active": PROFILE_ID, "auto_from": ""}})
        self.emit("settings", settings=self.s.snapshot())
        self.emit("cloud", **self.cloud.status())
        self.probe_tools_bg()
        return dict(self.cloud.status(), profile=PROFILE_ID)

    def _account_cloud(self, force_active=False, quiet=False, strict=False):
        """Вошли аккаунтом dewiar.pro — модели Dewiar Облака по тому же входу: без ключа, со своим зарядом в талерах.
        Своя модель уже выбрана — облако добавляется в «Мозг» запасным вариантом и не перебивает её (force_active —
        сделать облако активным). Действующий свой ключ dw-… не трогаем. quiet — без уведомления."""
        from cloud import CloudError
        if self.s.get("cloud", "key") and not self.s.get("cloud", "account"):
            try:                                       # у человека свой ключ dw-… — не трогаем, если он ещё действует
                from cloud import fetch, key_gone
                fetch(self.cloud.url, self.cloud.key, "/balance")
                return
            except CloudError as e:
                if not key_gone(e):
                    return
                force_active = force_active or self.s.get("llm", "active") == "dewiar-cloud"
                log.info("☁ Свой ключ Dewiar удалён на сайте — облако по аккаунту")
        server = (self.account.data.get("server") or "").rstrip("/")
        url = self.account.service_url("cloud") or (server + "/dwrapp/cloud.php" if server else "")
        active = self.s.get("llm", "active")
        profiles = self.s.get("llm", "profiles") or {}
        mine = bool(active and active in profiles and active != "dewiar-cloud") and not force_active
        try:
            r = self.cloud.connect(self.account.token(), url, account=True, activate=not mine)
        except CloudError as e:
            log.info("☁ Облако по аккаунту недоступно: %s", e)
            if strict:
                raise
            return
        self.emit("settings", settings=self.s.snapshot())
        self.emit("cloud", **self.cloud.status())
        if not mine:
            self.probe_tools_bg()
        self._light_upgrade()
        if not quiet:
            self.push("Модели Dewiar подключены", f"По вашему аккаунту: заряд {r.get('percent', '?')}%"
                      + ("" if not mine else " — выбрать их можно в «Мозге»"), telegram=False)

    def _persona_folders(self):
        """Папки на этом компьютере, подключённые к персонажам как знания (YouTube 27.10) — для индекса knowledge.py.
        «Облако Лиры» (папка «Знания») не в счёт: она и так в индексе."""
        try:
            kn = getattr(self, "knowledge", None)
            rt = str(kn.root.resolve()) if kn is not None else ""
            return list(dict.fromkeys(b["path"] for p in self.personas.all() for b in (p.get("knowledge") or [])
                                      if b.get("kind") == "folder" and b.get("path") and str(Path(b["path"]).resolve()) != rt))
        except Exception:  # noqa: BLE001
            return []

    def _kb_rerank_ok(self):
        """Переставлять найденное реранкером облака Dewiar можно, когда персонаж и так думает облаком Dewiar: отрывки уходят
        туда вместе с вопросом — новых данных на сервер не попадает. Своя модель, ключ сервиса — только поиск на компьютере.
        Выключатель — knowledge.rerank (по умолчанию включено)."""
        try:
            if (self.s.get("knowledge") or {}).get("rerank") is False:
                return False
            prof = self.persona_llm() if hasattr(self, "persona_llm") else self.s.active_llm()
            return bool((prof or {}).get("cloud")) and bool(getattr(getattr(self, "cloud", None), "key", ""))
        except Exception:  # noqa: BLE001
            return False

    def _kb_rerank(self, q, res, keep=6):
        """Кандидаты поиска (до 30) -> лучшие keep по смыслу (реранкер шлюза, /kb/rerank). Замер 19.11 на 12 книгах: в первых
        30 отрывках поиска нужное есть в 29 из 36 вопросов, в первых 6 — в 22. Не вышло — первые keep как есть."""
        if len(res) <= keep:
            return res
        t0 = time.monotonic()
        try:
            from cloud import fetch
            r = fetch(self.cloud.url, self.cloud.key, "/kb/rerank", timeout=6,
                      body={"query": q[:1000], "documents": [x["text"][:1500] for x in res[:40]]})
            order = r.get("order")
        except Exception as e:  # noqa: BLE001
            log.info("📚 Реранкер облака не ответил: %s", e)
            order = None
        if not order:
            return res[:keep]
        top = [res[i] for i in order if isinstance(i, int) and 0 <= i < len(res)][:keep]
        log.info("📚 Реранкер облака: %d → %d за %.1f с", len(res), len(top), time.monotonic() - t0)
        return top or res[:keep]

    def _kb_persona_quiet(self, text):
        """Персонаж со своей базой знаний (книги автора, документы клуба) — заметки человека к вопросу не подмешиваем
        (отзыв 19.11: «цифровой двойник» автора «почему-то заметки мои ещё всосал, хотя не должен был»). Сам просит
        заметки, записи, дневник — подмешиваем как всегда. -> True — не подмешивать."""
        try:
            p = self.personas.get(self.s.get("persona")) or {}
        except Exception:  # noqa: BLE001
            return False
        return bool(p.get("knowledge")) and not KB_NOTES_RX.search((text or "").split("\n\nВложения:")[0])

    def _persona_knowledge(self, text, turn, p=None, quiet=False, hist=None, info=None):
        """У персонажа подключены базы сайта Dewiar (например, «Библия» из публичной библиотеки): перед ответом
        ищем во всех параллельно по вопросу и даём модели найденное — персонаж отвечает по источнику, своим голосом.
        Нужен вход аккаунтом. -> добавка к системной подсказке ("" — баз нет или ход отменён); картинки к найденному
        показываются в фоне. p, quiet, hist — для «Бота персонажа» (pbot.py): чужой персонаж, без событий в окна и
        без картинок, своя переписка вместо истории разговора. info (dict) — что нашлось, для «Проверить ответ»:
        {"found": [...], "empty": [...], "errs": [...]} — подписи баз."""
        if p is None:
            try:
                p = self.personas.get(self.s.get("persona")) or {}
            except Exception:  # noqa: BLE001
                return ""
        emit = (lambda *a, **k: None) if quiet else self.emit
        allb = p.get("knowledge") or []
        q = (text or "").split("\n\nВложения:")[0].strip()
        if not allb or len(q) < 3:
            return ""
        # папка на компьютере — kind "folder" С путём; «Мои папки» на сайте — тоже kind "folder", но с id и без пути
        # (письмо 25.11: «не видит RAG с сайта» — папка сайта уходила в поиск по компьютеру и роняла все знания)
        local = self._persona_local_knowledge(q, [b for b in allb if b.get("kind") == "folder" and b.get("path")], quiet=quiet,
                                              info=info)
        bases = [b for b in allb if not (b.get("kind") == "folder" and b.get("path"))]
        if bases and not self.account.logged_in():
            if info is not None:
                info.setdefault("errs", []).append("базы сайта: не выполнен вход в аккаунт Dewiar")
            return local
        if not bases:
            return local
        from concurrent.futures import ThreadPoolExecutor
        from account import AccountError
        labels = ", ".join(f"«{b.get('label')}»" for b in bases)
        emit("tool", name="knowledge", title=f"Ищу в {labels}", status="run")
        if hist is None:
            hist = [{"role": m["role"], "content": m["content"]} for m in self.history[-4:]
                    if m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str)]

        def one(b):
            try:
                return b, self.account.retrieve(q, b, hist), ""
            except AccountError as e:
                return b, None, str(e)
        t0 = time.monotonic()
        with ThreadPoolExecutor(max_workers=min(4, len(bases))) as ex:
            got = list(ex.map(one, bases))
        if turn is not None and turn.cancel.is_set():
            return ""
        parts, empty, errs, images, srcs = [], [], [], [], []
        per = max(1500, 7000 // max(1, len(bases)))           # ~7000 знаков на все базы, но не меньше 1500 на каждую
        for b, r, err in got:
            if err:
                errs.append(f"«{b.get('label')}»: {err}")
            elif r and r["found"]:
                parts.append(f"### Из «{b.get('label')}»\n{r['context'][:per]}")
                images += r["images"]
                srcs += r["sources"]
            else:
                empty.append(f"«{b.get('label')}»")
        log.info("📚 Базы персонажа (%s): найдено в %d из %d за %.1f с%s", labels, len(parts), len(bases),
                 time.monotonic() - t0, ("; ошибки: " + "; ".join(errs)) if errs else "")
        emit("tool", name="knowledge", title=f"Ищу в {labels}", status="error" if errs and not parts else "done",
                  **({"error": errs[0]} if errs and not parts else {}))
        if info is not None:
            for b, r, err in got:
                info.setdefault("errs" if err else "found" if r and r["found"] else "empty", []).append(
                    f"«{b.get('label')}»" + (f": {err}" if err else ""))
        if images and not quiet:
            threading.Thread(target=self._show_rag_images, args=(images,), daemon=True).start()
        out = ""
        if parts:
            out = ("\n\nТВОЯ БАЗА ЗНАНИЙ (сайт Dewiar) — найдено по вопросу пользователя. Отвечай, опираясь на это: "
                   "где уместно, приводи дословные цитаты и называй источник (книга, глава и стих — или документ и "
                   "страница). Не выдумывай того, чего в найденном нет; если найденное не отвечает на вопрос — скажи "
                   "об этом честно и бережно ответь от себя.\n\n" + "\n\n".join(parts))
            if srcs:
                out += "\n\nИсточники: " + "; ".join(dict.fromkeys(srcs))
        elif empty:
            # «Что ты знаешь?», «о чём ты?» — по таким словам в базе ничего не найти, и персонаж отвечал «в моей базе
            # ничего не нашлось», будто баз нет (письмо 25.11, №985). Теперь он знает, какие базы у него есть
            names = ", ".join(empty)
            one = len(empty) == 1
            out = (f"\n\nТВОИ ЗНАНИЯ — {names} ({'база' if one else 'базы'} на сайте Dewiar). По словам этого вопроса "
                   f"в {'ней' if one else 'них'} ничего не нашлось. "
                   f"Спрашивают, что ты знаешь, о чём можешь рассказать или чем поможешь, — скажи, что отвечаешь по {names}, "
                   "и предложи спросить о конкретном. Вопрос о другом — ответь от себя и одной фразой скажи, что в "
                   f"{names} об этом нет.")
        if errs and not parts:
            out += f"\n\nБаза знаний сейчас недоступна ({errs[0]}). Ответь от себя и коротко скажи, что база не ответила."
        return local + out

    def _persona_local_knowledge(self, q, folders, quiet=False, info=None):
        """Знания персонажа из папок на этом компьютере (YouTube 27.10: «при создании персонажа нет возможности добавить
        знания из локальной папки, только с сервера»): поиск по отрывкам (knowledge.py, BM25) только в его папках, без
        интернета и входа. -> добавка к подсказке ("" — папок нет)."""
        kn = getattr(self, "knowledge", None)
        if not folders or kn is None:
            return ""
        labels = ", ".join(f"«{b.get('label') or Path(b['path']).name}»" for b in folders)
        paths = [b["path"] for b in folders]
        try:
            rr = getattr(self, "_kb_rerank_ok", lambda: False)()   # мозг — облако Dewiar: 30 кандидатов, лучшие 6 — реранкер
            res = kn.search(q, limit=30 if rr else 6, within=paths)
            prev = prev_ask(getattr(self, "history", None) or [], q)
            if len(res) < 3 and prev:                     # «а что было дальше?» — слова прошлого вопроса тоже в поиск
                seen = {(r["path"], r["text"][:80]) for r in res}
                res += [r for r in kn.search(prev + " " + q, limit=6, within=paths) if (r["path"], r["text"][:80]) not in seen]
            res = self._kb_rerank(q, res) if rr else res[:6]
        except Exception as e:  # noqa: BLE001
            log.warning("Знания персонажа (папки): %s", e)
            return ""
        log.info("📚 Папки персонажа (%s): найдено отрывков %d", labels, len(res))
        # отзыв 17.11 (человек с книгами в папке персонажа): «то по книге отвечает, то „дай файлы, я прогоню“, хотя всё в
        # подключённой папке; полез в заметки». Модель не знала, что книги у неё есть, — видела только «ничего не нашлось».
        # Теперь всегда: какие файлы в папке, искать дальше самой (search_documents ищет и в её папках), не просить их у
        # человека и не лезть в его заметки
        files = folder_files(kn, paths)
        have = (f" В них: {', '.join(files[:12])}" + (f" и ещё {len(files) - 12}" if len(files) > 12 else "") + "." if files else "")
        rule = (" Эти файлы уже у тебя — НЕ проси человека прислать их или «полный текст». Нужного нет в отрывках — поищи "
                "сама: search_documents с другими словами (имена, события, названия глав). Нужна вся глава, сюжет целиком "
                "или «что было дальше» — не говори «надо прочитать весь текст», а читай: search_documents с file (имя книги) "
                "и from (номер отрывка), порцию за порцией, сколько нужно для ответа; оглавление книги с номерами глав — "
                "search_documents с одним file. Заметки человека (find_notes) не "
                "трогай, если он сам о них не просит.")
        if quiet:                                     # «Бот персонажа»: действий у него нет — искать дальше нечем
            rule = " Это всё, что нашлось к вопросу, — других поисков не будет."
        if info is not None:
            info.setdefault("found" if res else "empty", []).append(labels)
        if not res:
            busy = any(st.get("busy") for st in getattr(kn, "fstate", {}).values())
            if busy:
                return (f"\n\nТвои папки со знаниями ({labels}) ещё читаются — новые файлы проиндексируются за несколько "
                        f"минут.{have} Скажи об этом честно и предложи спросить чуть позже; не выдумывай.")
            return (f"\n\nТВОИ ПАПКИ СО ЗНАНИЯМИ ({labels}).{have} По словам этого вопроса ничего не нашлось.{rule} "
                    "Не нашла и так — скажи честно, что в этих файлах ответа не нашла; от себя — только с этой оговоркой. "
                    "Спрашивают, что ты знаешь или о чём можешь рассказать, — назови эти папки и файлы.")
        if not quiet:
            self.emit("tool", name="knowledge", title=f"Найдено в {labels}", status="done")
        return (f"\n\nТВОЯ БАЗА ЗНАНИЙ (папки на компьютере пользователя: {labels}).{have} Найдено по вопросу — отвечай, "
                f"опираясь на это, называй файл, откуда взято; чего в найденном нет — не выдумывай.{rule}\n\n"
                + "\n\n".join(f"### Файл «{Path(r['path']).name}»" + (f" · отрывок {r['i'] + 1} из {r['of']}" if r.get("of") else "")
                                + f"\n{r['text'][:1500]}" for r in res)[:7000])

    def _show_rag_images(self, images):
        """Картинки к найденному (гравюры, схемы) — в виджет: скачиваем с сайта с токеном входа (до трёх, каждая
        меньше 3 МБ) и отдаём окну как data:-адреса."""
        import base64
        import httpx
        out = []
        for im in images[:3]:
            try:
                r = httpx.get(im["url"], timeout=20, follow_redirects=True,
                              headers={"Authorization": "Bearer " + self.account.token()})
                ct = r.headers.get("content-type", "")
                if r.status_code == 200 and ct.startswith("image/") and len(r.content) < 3_000_000:
                    out.append({"src": f"data:{ct.split(';')[0]};base64," + base64.b64encode(r.content).decode(),
                                "title": im.get("title") or ""})
            except Exception as e:  # noqa: BLE001
                log.info("Картинка из базы не скачалась (%s): %s", im.get("url"), e)
        if out:
            self.emit("media", items=out)

    def _early_done(self, turn):
        """Фоновую задачу только запустили (start_task), а модель уже говорит «Готово», «Сделал», «Вот презентация» —
        результата ещё нет (отзыв 13.10: «говорит "Сделала!", а результат через 20–60 минут или нет»). -> поправка или ""."""
        if "start_task" not in (getattr(turn, "tools_ok", None) or []):
            return ""
        t = (turn.full or "").lower()
        if not EARLY_DONE_RX.search(t) or LATER_RX.search(t):
            return ""
        log.warning("⚠ Модель сказала «готово» сразу после запуска задачи: %s", turn.full[:120])
        return "Поправлюсь: задача только началась — результат появится позже, я сообщу, когда всё будет готово."

    # Владелец 07.12 (00:4x и 00:52): «сделай в полный рост, а платье — зелёным» и «Сгенерируй фото девушки в зелёном платье» —
    # модель ответила «Готово, фото на экране», не вызвав photo. Сказала «сделала / сделаю» про картинку — рисует программа
    # (как «запомни» за модель): обещание становится правдой, а не поправкой «на самом деле не сделано»
    PIC_SAID = re.compile(r"(?<![а-яё])(?:готов\w*|сделал\w*|сделаю|нарисовал\w*|нарисую|рисую|сгенерировал\w*|сгенерирую|"
                          r"переделал\w*|переделаю|на\s+экране|в\s+«?рисунк)", re.I)
    PIC_NO = re.compile(r"(?<![а-яё])(?:не\s+могу|не\s+буду|не\s+стану|не\s+умею|не\s+получится|не\s+подключ|откажусь|нельзя)", re.I)

    def _photo_for_model(self, said, turn, called, sentences):
        """-> True, если программа пыталась нарисовать и не вышло (поправка уже сказана — «Каркас хода» молчит)."""
        if getattr(turn, "raw", False) or getattr(turn, "greet", False):
            return False
        try:
            import tools_photo
            if not tools_photo.caps(self.s)["gen"]:
                return False
            ans = turn.full or ""
            op = tools_photo.photo_asked(said, self.workspace)
            if not op or not self.PIC_SAID.search(ans) or self.PIC_NO.search(ans) or ans.rstrip().endswith("?"):
                return False
            if op == "edit" and not tools_photo.caps(self.s)["edit"]:
                return False
        except Exception:  # noqa: BLE001
            log.debug("фото за модель: проверка", exc_info=True)
            return False
        ask = re.sub(r"\s+", " ", str(said or "").split("\n\nВложения:")[0]).strip()
        args = {"op": op, "prompt": ask}
        if op == "edit" and tools_photo.attached_images(said):   # правим приложенное, а не последнюю картинку (№1365)
            args["files"] = tools_photo.attached_images(said)
        if op == "make":                                # «шапку для ютуб-канала «…»» — обложка нужного размера с надписью
            import banner
            fmt, title = banner.guess(ask)
            if fmt:
                args.update(format=fmt, text=title)
        log.warning("🖼 Просили %s картинку, модель сказала «сделала», но photo не вызвала — рисую сама", "переделать" if op == "edit" else "нарисовать")
        self.emit("tool", name="photo", title="Фото", status="run", args=args)
        try:
            res = tools_photo.t_photo(args, {"settings": self.s, "workspace": self.workspace, "engine": self})
        except Exception as e:  # noqa: BLE001 — ToolError и сбои сети: честно, одной фразой
            why = re.sub(r"^облако не нарисовало:\s*", "", str(e).split(" — ")[0].strip()) or "генератор не ответил"
            self.emit("tool", name="photo", title="Фото", status="error", args=args, result=f"Ошибка: {why}")
            fix = f"Поправлюсь: картинку я на самом деле не {'переделала' if op == 'edit' else 'нарисовала'} — {why}. Попробовать ещё раз?"
            turn.full = (ans.rstrip() + " " + fix).strip()
            sentences.put(fix)
            return True
        called.add("photo")
        self.emit("tool", name="photo", title="Фото", status="done", args=args, result=res)
        if not re.search(r"на\s+экране|рисунк", ans, re.I):
            note = "Картинка на экране и в «Рисунках» → «Фото»."
            turn.full = (ans.rstrip() + " " + note).strip()
            sentences.put(note)
        return False

    def _fake_reminder(self, said, turn):
        """Модель сказала «поставила напоминание», а инструмент не вызывала (бывает у небольших моделей) — честно
        предупредить, а не оставить человека с несуществующим напоминанием. -> текст предупреждения или ""."""
        if getattr(turn, "raw", False) or getattr(turn, "greet", False):
            # владелец 21.11, 21:08: «С возвращением» — «напоминание… уже поставила на 21:26» (правда: поставлено в 19:26
            # без модели), а следом «⚠ на самом деле не поставлено». Служебное поручение (приветствие, дело по расписанию) —
            # не просьба человека: проверять нечего
            return ""
        if not re.search(r"\bнапомни|\bнапоминай|\bразбуди|будильник на|таймер на|засеки|"
                         r"(?:поставь|сделай|заведи)\s+(?:мне\s+)?(?:будильник|таймер|напоминание)", (said or "").lower()):
            return ""
        if any(n in ("set_reminder", "cancel_reminder", "list_reminders") for n in getattr(turn, "tools_ok", [])):
            return ""
        from quality import remind_placed
        if remind_placed(getattr(turn, "tools_ok", None) or (), getattr(turn, "done_calls", None) or ()):
            return ""                                  # «Дела» (dela) поставили или перенесли — стоит (1.1.68)
        full_ = (turn.full or "").strip()
        if full_.endswith("?") or "Поправлюсь" in full_ or "не поставлено" in full_:
            # №1414 (10.12): «Подтверждаю: напомнить в 14:40… Это верно?» — вопрос, а не «поставила»; и правду уже сказали
            # (ворота хода, REMIND_NOT_SET) — второй раз не говорим
            return ""
        if self._reminder_says_exists(turn.full):
            return ""                                  # о напоминании, которое правда стоит (поставлено раньше), — правда
        if not re.search(r"напомн|постав|установ|готово|сделано|добавил|запланир|будильник|таймер", turn.full.lower()):
            return ""
        log.warning("⚠ Модель сказала, что поставила напоминание, но инструмент не вызвала: %s", said[:120])
        # №1414: без «модель не вызвала инструмент» и «студии» — человеку это ни о чём; что сказать, чтобы встало
        return "⚠ Напоминание пока не поставлено — скажите ещё раз, например: «напомни в 14:40 зайти к Ире», и я поставлю."

    def _reminder_says_exists(self, answer):
        """Ответ называет время, на которое у человека правда стоит напоминание (например, поставленное раньше без модели):
        «уже поставила на 21:26» — правда, а не выдумка. Сверка по списку напоминаний, не по словам."""
        times = set(re.findall(r"\b([01]?\d|2[0-3])[:.]([0-5]\d)\b", answer or ""))
        if not times:
            return False
        try:
            items = list(getattr(self.reminders, "items", None) or [])
        except Exception:  # noqa: BLE001
            return False
        have = set()
        for x in items:
            at = str(x.get("at") or x.get("when") or "")
            m = re.search(r"T(\d{2}):(\d{2})", at)
            if m:
                have.add((str(int(m[1])), m[2]))
        return any((str(int(h)), mm) in have for h, mm in times)

    def _set_reminder_fast(self, r, via=None):
        """«Напомни…» разобрали сами — ставим без модели и подтверждаем одной фразой."""
        from when import describe_repeat, human
        item = self.reminders.add(r["at"], r["text"], r["repeat"], r["kind"], extra={"note": r.get("note")})
        rep = describe_repeat(r["repeat"])
        if item.get("exists") and not r.get("att"):
            # шаг 3 плана: такое уже стоит — «отмени» следом не должно снять единственное (ревью 1.1.69), говорим правду
            what_ = r["text"].rstrip(".")
            from outcome import low as _low
            self._say_quick(f"Уже стоит: {_low(what_)} — {human(r['at'])}" + (f", {rep}" if rep else "") + ".", r.get("said") or r["text"], via)
            return
        self._last_made = (item["id"], r["kind"], time.monotonic())      # «отмени» сразу следом — снять это (acts_quick._undo_cmd)
        if r["kind"] == "timer":
            msg = f"Таймер — {human(r['at'])}."
        elif r["kind"] == "alarm":
            msg = f"Будильник — {human(r['at'])}" + (f", {rep}" if rep else "") + "."
        else:
            msg = (f"Хорошо, буду напоминать {rep}: {r['text'].rstrip('.')}. Первый раз — {human(r['at'])}." if rep else
                   f"Хорошо, напомню {human(r['at'])}: {r['text'].rstrip('.')}.")
        if r.get("att"):                                  # напоминание с картинками (engine_answer._reminder_with_files)
            pics = all(f["kind"] == "image" for f in r["att"])
            many = len(r["att"]) > 1
            msg += (" Картинки будут прямо в напоминании." if pics and many else " Картинка будет прямо в напоминании." if pics
                    else " Файлы будут прямо в напоминании." if many else " Файл будет прямо в напоминании.")
        log.info("⏰ Поставлено (без модели): %s — %s %s", r["text"], r["at"], rep)
        self.emit("reminder_set", item=self._reminder_public(item), text=msg)
        self._say_quick(msg, r.get("said", r["text"]), via)

    def _drain_worker(self, turn, sentences):
        """Вместо озвучки для ответа в Telegram: дома не говорим, только вычитываем очередь фраз и отпускаем метки
        ("sync", Event) — их ждёт, например, _confirm, пока договорится сказанное."""
        while True:
            s = sentences.get()
            if s is None:
                break
            if isinstance(s, tuple):
                s[1].set()

    def _tg_transcribe(self, ogg):
        """Голосовое из Telegram (OGG/Opus) → текст тем же слухом, что дома."""
        from eyes import ffmpeg_path
        exe = ffmpeg_path()
        if not exe:
            raise RuntimeError("нет ffmpeg, чтобы прочитать голосовое")
        kw = {"creationflags": 0x08000000} if os.name == "nt" else {}     # Windows: CREATE_NO_WINDOW — без окна консоли
        r = subprocess.run([exe, "-loglevel", "error", "-i", "pipe:0", "-f", "s16le", "-ac", "1", "-ar", "16000", "pipe:1"],
                           input=ogg, capture_output=True, timeout=120, **kw)
        if r.returncode or not r.stdout:
            raise RuntimeError("голосовое не прочиталось")
        for _ in range(180):                     # программа только запустилась — подождём слух (до 90 с)
            if getattr(self, "vosk_stt", None) is not None or getattr(self, "names_off", False) or self.stopping.is_set():
                break
            time.sleep(0.5)
        stt = self.current_stt()
        if stt is None:
            raise RuntimeError("слух ещё загружается — попробуйте через минуту")
        try:
            return stt.transcribe(r.stdout).strip()
        except Exception as e:  # noqa: BLE001
            if getattr(self, "vosk_stt", None) and stt is not self.vosk_stt:
                log.warning("%s не распознал голосовое (%s) — Vosk", getattr(stt, "name", "?"), e)
                return self.vosk_stt.transcribe(r.stdout).strip()
            raise

    def transcribe_file(self, path, cancel=None, chunk=22.0, progress=None):
        """Аудио или видео любой длины -> [(начало_с, конец_с, текст)]: режем по тихим местам на куски до chunk секунд
        (~22 с уверенно слышит GigaAM) и распознаём тем же слухом, что дома; не вышло — запасным Vosk.
        Работает долго (на чтение файла ffmpeg даётся до 30 мин); cancel прерывает между кусками;
        progress(сделано_с, всего_с) — после каждого куска (плагин «Расшифровка», 1.0.33)."""
        import numpy as np
        from eyes import ffmpeg_path
        exe = ffmpeg_path()
        if not exe:
            raise RuntimeError("нет ffmpeg")
        kw = {"creationflags": 0x08000000} if os.name == "nt" else {}
        r = subprocess.run([exe, "-loglevel", "error", "-i", str(path), "-vn", "-f", "s16le", "-ac", "1", "-ar", "16000", "pipe:1"],
                           capture_output=True, timeout=1800, **kw)
        if r.returncode or not r.stdout:
            raise RuntimeError("не получилось прочитать звук из файла: " + (r.stderr or b"").decode(errors="replace")[-200:])
        for _ in range(180):                          # программа только запустилась — подождём слух (до 90 с)
            if getattr(self, "vosk_stt", None) is not None or getattr(self, "names_off", False) or self.stopping.is_set():
                break
            time.sleep(0.5)
        stt = self.current_stt()
        if stt is None:
            raise RuntimeError("слух ещё загружается — попробуйте через минуту")
        a = np.frombuffer(r.stdout, dtype=np.int16)
        sr, n = 16000, len(a)
        win = int(0.03 * sr)
        energy = np.sqrt(np.convolve(a.astype(np.float32) ** 2, np.ones(win) / win, mode="same")) if n else np.array([])
        out, start = [], 0
        while start < n:
            if cancel is not None and cancel.is_set():
                break
            end = min(n, start + int(chunk * sr))
            if end < n:                                   # конец куска — в самом тихом месте последних 6 с (кусок не короче 8 с)
                lo = max(start + int(8 * sr), end - int(6 * sr))
                seg = energy[lo:end]
                if len(seg):
                    end = lo + int(np.argmin(seg))
            pcm = a[start:end]
            if len(pcm) > sr // 4 and float(np.abs(pcm).max()) > 300:      # тишину и обрывки короче 0,25 с не распознаём
                try:
                    txt = stt.transcribe(pcm.tobytes()).strip()
                except Exception as e:  # noqa: BLE001
                    if getattr(self, "vosk_stt", None) and stt is not self.vosk_stt:
                        txt = self.vosk_stt.transcribe(pcm.tobytes()).strip()
                    else:
                        raise RuntimeError(f"распознавание: {e}") from e
                if txt:
                    out.append((start / sr, end / sr, txt))
            start = end
            if progress is not None:
                try:
                    progress(start / sr, n / sr)
                except Exception:  # noqa: BLE001 — ход работы не должен ронять распознавание
                    pass
        return out

    def _tg_voice_reply(self, answer, bot=None):
        """На голосовое — ещё и голосом: тем же голосом персонажа, файлом OGG/Opus (как голосовые в Telegram)."""
        from eyes import ffmpeg_path
        text = speakable(answer)[:1500]
        exe = ffmpeg_path()
        if not text or not exe:
            return
        voice = self._voice_cfg()
        for eng in self._engines_for_speech(voice):
            try:
                rate, buf = None, bytearray()
                for r_, pcm in eng.synth(pronounce(text, remote=isinstance(eng, RemoteTTS)), voice, 1.0):
                    rate = rate or r_
                    buf += pcm
                if not buf:
                    continue
                kw = {"creationflags": 0x08000000} if os.name == "nt" else {}
                r = subprocess.run([exe, "-loglevel", "error", "-f", "s16le", "-ar", str(rate), "-ac", "1", "-i", "pipe:0",
                                    "-c:a", "libopus", "-b:a", "32k", "-f", "ogg", "pipe:1"],
                                   input=bytes(buf), capture_output=True, timeout=120, **kw)
                if r.returncode == 0 and r.stdout:
                    (bot or self.telegram).send_voice(r.stdout)
                    return
            except Exception as e:  # noqa: BLE001
                log.info("Голосовой ответ в Telegram (%s): %s", type(eng).__name__, e)


def prev_ask(history, q):
    """Прошлый вопрос человека, если нынешний короткий и продолжает его («а дальше?», «кто это сделал?») — его слова тоже
    в поиск по папкам персонажа (отзыв 17.11 «книги»). Длинный самостоятельный вопрос — пусто."""
    if len((q or "").split()) > 8:
        return ""
    asks = [m.get("content") for m in history if m.get("role") == "user" and isinstance(m.get("content"), str)]
    asks = [a for a in asks if a.strip() and a.strip() != (q or "").strip()]
    return asks[-1][:300] if asks else ""


KB_NOTES_RX = re.compile(r"заметк|записк|в записях|мои записи|дневник|напомина|в (?:моей )?памяти|обо мне", re.I)


def folder_files(kn, paths):
    """Имена файлов, уже прочитанных в папки персонажа, — чтобы модель знала, что книги у неё есть (отзыв 17.11 «книги»)."""
    pre = [Path(os.path.expanduser(str(p))).resolve().as_posix().rstrip("/") + "/" for p in paths]
    try:
        keys = list(getattr(kn, "index", {}) or {})
        cloud = kn.root.resolve().as_posix().rstrip("/") + "/" in pre       # «Облако Лиры» — файлы «Знаний» без «@»
    except Exception:  # noqa: BLE001
        return []
    names = sorted({Path(k[1:]).name for k in keys if k.startswith("@") and any(k[1:].startswith(x) for x in pre)}
                   | ({Path(k).name for k in keys if not k.startswith("@")} if cloud else set()))
    return names


def _who_am_i():
    """Имя для автоподключения — как человек назван в системе (полное имя, иначе логин); не вышло — «Без имени»."""
    import getpass
    try:
        user = getpass.getuser()
    except Exception:  # noqa: BLE001
        return "Без имени"
    full = ""
    try:
        if os.name == "nt":
            import ctypes
            n = ctypes.c_ulong(0)
            ctypes.windll.secur32.GetUserNameExW(3, None, ctypes.byref(n))     # NameDisplay: «Михаил Исаев»
            if n.value:
                buf = ctypes.create_unicode_buffer(n.value)
                if ctypes.windll.secur32.GetUserNameExW(3, buf, ctypes.byref(n)):
                    full = buf.value
        else:
            import pwd
            full = (pwd.getpwnam(user).pw_gecos or "").split(",")[0]
    except Exception:  # noqa: BLE001
        full = ""
    return (full or user or "Без имени").strip()[:80]
