"""«Радар» в движке (docs/RADAR.md): сеть, модель, расписание, команды студии и инструмент модели insight_ask.
Чистая часть — core/insight.py. Один объект на движок: eng.insight (Radar), поток — eng.insight.loop()."""
import logging
import threading
import time
from datetime import datetime
from urllib.parse import urlparse

import insight as I

log = logging.getLogger("dewiar.engine")

DEFAULTS = {"on": True, "mission": "", "daily_max": I.DAILY_MAX, "urgent_min": I.URGENT_MIN, "mode": "always",
            "night": [1, 7], "tick_day": 20, "tick_night": 5, "per_tick_day": 5, "per_tick_night": 25, "day_long": False,
            "every_day": 180, "every_night": 60, "brief_hour": 7, "setup_at": 0}


class Radar:
    def __init__(self, eng, root=None):
        from settings import STATE_DIR
        self.e = eng
        self.st = I.Store(root or STATE_DIR / "insight")
        self.lock = threading.Lock()                 # один такт за раз
        self.running = None                          # что делается сейчас ({k, x} — студия переводит)
        self.fetch = self._http                     # подменяют проверки
        self._reads = {}                            # «читалка»: прочитанные целиком — до 30 последних

    # ---------- настройки ----------
    def conf(self):
        c = dict(DEFAULTS)
        c.update(self.e.s.get("insight") or {})
        return c

    def set_conf(self, patch):
        allowed = {k: v for k, v in (patch or {}).items() if k in DEFAULTS}
        self.e.s.update({"insight": allowed})
        return self.conf()

    # ---------- одинаковый Радар на всех компьютерах (владелец 17.11: «дома настроил, на работе пришлось заново») ----------
    def setup_touch(self):
        """Человек поменял источники или задачу Радара — время правки: синхронизация отдаёт настройку, новее побеждает."""
        self.set_conf({"setup_at": int(time.time() * 1000)})

    def _setup_at(self, c=None, src=None):
        """Когда человек последний раз настраивал Радар (мс). Настроенный до 1.0.22 — по самому свежему источнику."""
        c = c or self.conf()
        src = self.st.sources() if src is None else src
        return int(c.get("setup_at") or 0) or max([int(s.get("added") or 0) * 1000 for s in src] or [0])

    def setup_snap(self):
        """-> запись mind:radar для других устройств ({at, mission, on, sources: [{url, on}]}) или None — настраивать нечего."""
        c, src = self.conf(), self.st.sources()
        if not src and not c.get("mission"):
            return None
        return {"at": self._setup_at(c, src), "mission": c.get("mission") or "", "on": c.get("on") is not False,
                "sources": [{"url": s["url"], "on": s.get("on") is not False} for s in src][:300]}

    def setup_apply(self, d):
        """Настройка Радара с другого устройства: новее нашей — те же источники (добавить, убрать, вкл/выкл) и задача.
        Собранные материалы и разборы у каждого свои — переносится только то, что настраивал человек. -> поменялось ли."""
        at = int(d.get("at") or 0)
        if at <= self._setup_at():
            return False
        want = {I.norm_link(x.get("url") or ""): x for x in (d.get("sources") or []) if x.get("url")}
        have = {I.norm_link(s["url"]): s for s in self.st.sources()}
        miss = [x["url"] for k, x in want.items() if k not in have]
        if miss:
            self.st.add_sources("\n".join(miss))
        for k, s in {I.norm_link(s["url"]): s for s in self.st.sources()}.items():
            if k not in want:
                self.st.remove_source(s["id"])
            elif bool(want[k].get("on", True)) != (s.get("on") is not False):
                self.st.update_source(s["id"], on=bool(want[k].get("on", True)))
        self.set_conf({"mission": str(d.get("mission") or "")[:600], "on": d.get("on") is not False, "setup_at": at})
        try:
            self.e.emit("insight", what="sources")
        except Exception:  # noqa: BLE001
            pass
        return True

    def lang(self):
        try:
            import i18n
            return i18n.resolve((self.e.s.get("ui") or {}).get("lang"))
        except Exception:  # noqa: BLE001
            return "ru"

    def night(self, now=None):
        h = (now or datetime.now()).hour
        a, b = (self.conf().get("night") or [1, 7])[:2]
        return a <= h < b if a < b else (h >= a or h < b)

    # ---------- сеть ----------
    def _http(self, url):
        import httpx
        try:
            with httpx.Client(timeout=httpx.Timeout(20, connect=10), follow_redirects=True, headers=I.UA) as c:
                r = c.get(url)
                r.raise_for_status()
                return r.text[:3_000_000]
        except (httpx.TimeoutException, httpx.ConnectError) as e:
            # №690: у провайдера не открывается t.me (timed out) — та же страница через сервер Dewiar, если есть вход
            html = self._via_dewiar(url)
            if html is None:
                raise
            log.info("📡 Радар: %s — напрямую не открылся (%s), прочитан через сервер Dewiar", url, type(e).__name__)
            return html

    def _cloud(self, params):
        """GET к cloud.php с входом человека -> JSON или None (нет входа, запасной путь выключен, сервер не ответил)."""
        import httpx
        if self.e.s.get("net", "web_via") is False:
            return None
        try:
            token, _, url = self.e.credentials()
        except Exception:  # noqa: BLE001
            return None
        if not token or not url:
            return None
        try:
            r = httpx.get(url, params=params, headers={"Authorization": "Bearer " + token}, timeout=40)
            d = r.json()
        except Exception:  # noqa: BLE001
            return None
        return d if r.status_code == 200 else {"_err": (d.get("error") or {}).get("code") or str(r.status_code)}

    def _via_dewiar(self, url):
        d = self._cloud({"p": "/fetch", "url": url, "raw": "1"})
        return d.get("html") if d and d.get("html") else None

    def read_vk(self, src):
        """Сообщество VK: читаем только открытую мобильную страницу (m.vk.com — посты в самой разметке). Ключей VK и
        запросов к VK через сервер Dewiar нет (владелец 13.11: «держаться от этого сервиса подальше»). Пусто — VK прячет
        записи от тех, кто не вошёл: понятное объяснение. -> материалы или ValueError("@vk_…")."""
        name = I.vk_name(src.get("url") or "")
        if not name:
            raise ValueError("@vk_link")
        found = I.parse_vk(self.fetch(f"https://m.vk.com/{name}"), name)
        if not found:
            raise ValueError("@vk_need")
        return found

    def crawl_source(self, src):
        """Один источник -> сколько новых материалов. Лента — сразу; сайт и YouTube — найти ленту на странице, нет ленты —
        ссылки на свои статьи; одна статья — она сама."""
        d = I.detect(src.get("url") or "")
        if d and d.get("bad"):
            raise ValueError("@" + d["bad"])                     # код — студия покажет понятное объяснение
        if d and int(src.get("v") or 0) < I.DETECT_V:            # добавлен старым detect(): тип и лента — заново
            fix = {"v": I.DETECT_V}
            if d["kind"] != src.get("kind") or d.get("feed"):
                fix.update(kind=d["kind"], feed=d.get("feed") or src.get("feed") or "")
                if src.get("name") == urlparse(src.get("url") or "").netloc.lower().removeprefix("www.").removeprefix("m."):
                    fix["name"] = d["name"]
            self.st.update_source(src["id"], **fix)
            src = dict(src, **fix)
        kind, feed = src.get("kind"), src.get("feed") or ""
        found = []
        if kind == "telegram":
            found = I.parse_telegram(self.fetch(feed), src.get("name", ""))
        elif kind == "vk":
            found = self.read_vk(src)
        elif kind == "article":
            if src.get("last"):
                return 0                                         # одна статья читается один раз
            title, text = I.article_text(self.fetch(src["url"]))
            found = [{"title": title or src["url"], "url": src["url"], "ts": int(time.time()), "text": text}]
        else:
            if not feed:
                page = self.fetch(src["url"])
                feed = I.find_feed(page, src["url"])
                if feed:
                    self.st.update_source(src["id"], feed=feed)
                else:
                    found = I.parse_page_links(page, src["url"])
            if feed:
                text = self.fetch(feed)
                found = I.parse_feed(text, feed)
                if not found and I.looks_html(text):              # «лента» оказалась страницей — ищем ленту в ней
                    alt = I.find_feed(text, feed)
                    if alt and alt != feed:
                        self.st.update_source(src["id"], feed=alt)
                        found = I.parse_feed(self.fetch(alt), alt)
                    else:
                        found = I.parse_page_links(text, src["url"])
        week = [x for x in found if (x.get("ts") or time.time()) >= time.time() - 8 * 86400]
        n = self.st.add_items(src, week[:40])
        self.st.update_source(src["id"], found=len(found))     # 0 — студия скажет «ничего не нашлось»
        return n

    def crawl(self, force=False):
        night = self.night()
        every = (self.conf()["every_night"] if night else self.conf()["every_day"]) * 60
        new = 0
        for s in self.st.sources():
            if not s.get("on", True) or (not force and time.time() - float(s.get("last") or 0) < every):
                continue
            self.running = {"k": "read", "x": s.get("name") or ""}
            try:
                n = self.crawl_source(s)
                new += n
                self.st.update_source(s["id"], last=int(time.time()), err="", last_new=n)
            except Exception as e:  # noqa: BLE001
                self.st.update_source(s["id"], last=int(time.time()), err=str(e)[:160])
                log.info("📡 Радар: %s не прочитался: %s", s.get("name"), e)
        return new

    # ---------- модель ----------
    def _ask(self, system, user, max_tokens=700):
        from llm import LLMError, stream_chat
        prof = self.e.aux_llm() if hasattr(self.e, "aux_llm") else self.e.s.active_llm()
        if not prof:
            raise RuntimeError("нет модели — подключите «Мозг»")
        try:
            return "".join(stream_chat(dict(prof, max_tokens=max_tokens, disable_thinking=True), system, [{"role": "user", "content": user}]))
        except LLMError as e:
            # №1245 (01.12): «в очереди висит несколько часов под сотню материалов, на трёх компьютерах» — их мозг (GigaChat)
            # на разбор по теме «СВО, контрразведка» отвечал пустотой (фильтр поставщика). Пустой ответ — пробуем облако
            # Dewiar, если оно подключено вторым мозгом; нет — ошибка как была (материал отметится, очередь пойдёт дальше)
            alt = self._alt_profile(prof) if "без текста" in str(e) or "content_filter" in str(e) else None
            if not alt:
                raise
            log.info("📡 Радар: «%s» ответил пустотой — разбираю облаком Dewiar", prof.get("name") or prof.get("model"))
            return "".join(stream_chat(dict(alt, max_tokens=max_tokens, disable_thinking=True), system, [{"role": "user", "content": user}]))

    def _alt_profile(self, prof):
        """Облако Dewiar среди подключённых мозгов (не тот, что ответил пустотой) -> профиль или None."""
        try:
            profs = (self.e.s.get("llm", "profiles") or {})
        except Exception:  # noqa: BLE001
            return None
        for p in profs.values():
            if isinstance(p, dict) and p.get("cloud") and p.get("api_key") and p.get("base_url") != prof.get("base_url"):
                return p
        return None

    def used_today(self):
        day = datetime.now().strftime("%Y-%m-%d")
        return int((self.st.load("log", {}).get("days") or {}).get(day, 0))

    def _count(self, n):
        lg = self.st.load("log", {})
        day = datetime.now().strftime("%Y-%m-%d")
        days = lg.get("days") or {}
        days[day] = int(days.get(day, 0)) + n
        lg["days"] = dict(sorted(days.items())[-30:])
        self.st.save("log", lg)

    def paced(self, now=None):
        """Сколько разборов можно сделать к этому часу (владелец 19.11: «статьи из Радара — в определённое время, и потом
        тишина… ночью нагрузка меньше, Радар мог бы работать полнее»). Раньше суточный запас (daily_max) уходил за первые
        часы работы компьютера — и до полуночи тишина. Теперь он разложен по суткам: ночной час весит вдвое (ночью ~40 %),
        к каждому часу — его доля плюс час вперёд."""
        import math
        now = now or datetime.now()
        dm = int(self.conf()["daily_max"])
        a, b = (self.conf().get("night") or [1, 7])[:2]
        w = [2 if (a <= h < b if a < b else (h >= a or h < b)) else 1 for h in range(24)]
        done = sum(w[:now.hour]) + w[now.hour] * (now.minute / 60) + w[now.hour]
        return min(dm, math.ceil(dm * done / sum(w)))

    def analyze(self, limit, paced=True):
        cap = self.paced() if paced else int(self.conf()["daily_max"])
        left = max(0, min(cap, int(self.conf()["daily_max"])) - self.used_today())
        n, empty = 0, 0
        for x in self.st.queue(min(limit, left), long_ok=self.night() or self.conf().get("day_long")):
            self.running = {"k": "analyze", "x": x["title"][:50]}
            why = "модель не ответила по форме"
            try:
                a = I.parse_analysis(self._ask(*I.analyze_prompt(self.conf()["mission"], x, self.lang())))
                empty = 0
            except Exception as e:  # noqa: BLE001
                log.info("📡 Радар: разбор не удался: %s", e)
                # №1245: «ответ без текста» содержит слово «модель» — и разбор останавливался на ПЕРВОМ же материале, не
                # отметив его: следующий заход — снова он, и так часами («в очереди под сотню»). Останавливаемся только когда
                # модели нет; пустой ответ — материал отмечен, идём дальше; три пустых подряд — на этот заход хватит
                if "нет модели" in str(e):
                    break
                a, why = None, ("фильтр тем поставщика модели" if "content_filter" in str(e) else "модель промолчала" if "без текста" in str(e)
                               else "модель не ответила")
                empty += 1
            self.st.set_analysis(x["id"], a, fail="" if a else why)
            n += 1
            if empty >= 3:
                break
        if n:
            self._count(n)
        return n

    def analyzed(self, hours=None):
        now = time.time()
        # №705 (пакет 14.11): «👎 Не то» (кликбейт, реклама) — материал больше не идёт в бриф, срочное, тренды, «Галактику»
        # и ответы по теме; в ленте остаётся внизу — чтобы передумать
        return [x for x in self.st.items() if x.get("a") and x.get("fb", 0) != -1
                and (hours is None or (x.get("ts") or x.get("seen") or 0) >= now - hours * 3600)]

    def events(self, hours):
        """Разобранное за срок — по одному материалу на событие (№1573): лента, бриф, «Пульт» и рассказ Лиры."""
        return I.same_events(self.analyzed(hours))

    def make_brief(self, force=False):
        b = self.st.load("brief", {})
        today = datetime.now().strftime("%Y-%m-%d")
        if not force and b.get("day") == today:
            return b
        items = self.events(30)
        if len(items) < 3:
            return b
        self.running = {"k": "brief", "x": ""}
        tr = I.trends(self.analyzed(), time.time())
        nb = I.parse_brief(self._ask(*I.brief_prompt(self.conf()["mission"], items, tr, self.lang()), max_tokens=1400), items)
        if nb:
            nb["day"] = today
            self.st.save("brief", nb)
            self.e.emit("insight", what="brief")
            return nb
        return b

    def hour_line(self, force=False):
        """«Главное за час» (Пульт; владелец 06.12): раз в час, если с прошлого раза появились важные находки (сигнал ≥
        I.IMPORTANT за 3 ч), — одна фраза моделью Радара и до трёх источников. Нового важного нет — модель не зовём.
        -> {at, text, ids} (сохранено в st "hour") или прежнее."""
        h = self.st.load("hour", {})
        now = time.time()
        if not force and now - float(h.get("at") or 0) < I.HOUR_EVERY:
            return h
        fresh = [x for x in self.analyzed(3) if float(x["a"].get("signal") or 0) >= I.IMPORTANT]
        if not fresh or (not force and {x["id"] for x in fresh} <= set(h.get("seen") or [])):
            return h
        self.running = {"k": "hour", "x": ""}
        text = I.parse_hour(self._ask(*I.hour_prompt(self.conf()["mission"], fresh, self.lang()), max_tokens=160), fresh)
        if not text:
            return h
        top = sorted(fresh, key=lambda x: -float(x["a"].get("signal") or 0))[:3]
        nh = {"at": int(now), "text": text, "ids": [x["id"] for x in top], "seen": [x["id"] for x in fresh][:60]}
        self.st.save("hour", nh)
        self.e.emit("insight", what="hour")
        return nh

    def evolve(self):
        mind, _ = I.clean_hyps(self.st.load("mind", {}))      # «прогнозы в прошлое» до 0.92.2 — прочь
        items = self.analyzed(36)
        if len(items) < 3:
            return mind
        self.running = {"k": "evolve", "x": ""}
        nm = I.apply_evolve(mind, self._ask(*I.evolve_prompt(self.conf()["mission"], mind, items, self.lang()), max_tokens=1800), items)
        if nm:
            nm["day"] = datetime.now().strftime("%Y-%m-%d")
            self.st.save("mind", nm)
            return nm
        return mind

    def highlights(self, n=2):
        """Владелец 14.11: «если Радар настроен — чтобы Лира иногда туда смотрела… вместо того, чтобы постоянно пересказывать
        напоминания и заметки»; и на телефоне — «кратко услышать с возможностью перейти». Самое сильное за сутки (главное
        брифа — первым), без «👎 Не то». -> {headline, items:[{title, why, url, signal}]} или None, если Радар не настроен
        или читать нечего."""
        if not self.st.sources():
            return None
        b = self.st.load("brief", {})
        if b.get("day") != datetime.now().strftime("%Y-%m-%d"):
            b = {}                    # №1395: вчерашний бриф — не «бриф дня» (утро в 8:00 рассказывало вчерашнее как сегодняшнее)
        recent = sorted(self.events(36), key=lambda x: -float(x["a"].get("signal") or 0))
        byid = {x["id"]: x for x in recent}
        pick = [byid[m["id"]] for m in (b.get("main") or []) if isinstance(m, dict) and m.get("id") in byid]
        why = {m["id"]: m.get("why") for m in (b.get("main") or []) if isinstance(m, dict) and m.get("id")}
        for x in recent:
            if len(pick) >= n:
                break
            if x not in pick and float(x["a"].get("signal") or 0) >= 6:
                pick.append(x)
        pick = pick[:n]
        fresh = bool(b)
        if not pick and not fresh:
            return None
        return {"headline": (b.get("headline") or "") if fresh else "",
                "items": [{"title": x.get("title") or "", "why": (why.get(x["id"]) or x["a"].get("why") or x["a"].get("summary") or "")[:220],
                           "url": x.get("url") or "", "signal": float(x["a"].get("signal") or 0)} for x in pick]}

    def day_trend(self):
        """Самая растущая тема Радара за сутки (растёт или новая, от 3 материалов) -> {name, day, status} или None.
        Владелец 15.11: «итог дня — рассказать нечего… а в Радаре сегодня проскакивали растущие тренды»."""
        try:
            t = next((x for x in I.trends(self.analyzed(), time.time()) if x["status"] in ("up", "new") and x["day"] >= 3), None)
        except Exception:  # noqa: BLE001
            return None
        return {"name": t["name"], "day": t["day"], "status": t["status"]} if t else None

    def prompt_line(self):
        """Кусок системной подсказки: что сегодня в Радаре — чтобы Лира могла сама рассказать одно интересное к месту."""
        try:
            h = self.highlights()
        except Exception:  # noqa: BLE001
            return ""
        if not h or not (h["headline"] or h["items"]):
            return ""
        if self.lang().startswith("en"):
            return ("\n\nRADAR (the user's own news feed on their field): " + (f"brief of the day — “{h['headline']}”. " if h["headline"] else "")
                    + "Top: " + "; ".join(f"“{x['title']}” — {x['why']}" for x in h["items"])
                    + ". When the user asks what's new or what's interesting, is bored, or the talk is free — you may briefly tell ONE "
                      "thing from here and offer to tell more. Not unprompted every time; at most once per conversation.")
        return ("\n\nРАДАР (своя лента новостей человека по его теме): " + (f"бриф дня — «{h['headline']}». " if h["headline"] else "")
                + "Главное: " + "; ".join(f"«{x['title']}» — {x['why']}" for x in h["items"])
                + ". Когда человек спрашивает, что нового или что интересного, скучает или разговор свободный, — можно коротко "
                  "рассказать ОДНО отсюда и предложить рассказать подробнее. Не каждый раз и не чаще раза за разговор.")

    def urgent(self):
        lg = self.st.load("log", {})
        if time.time() - float(lg.get("urgent_at") or 0) < I.URGENT_GAP:
            return []
        sent = set(lg.get("urgent_sent") or [])
        u = I.urgent(self.analyzed(8), I.trends(self.analyzed(), time.time()), sent, min_signal=float(self.conf()["urgent_min"]))
        if not u:
            return []
        top = u[0]
        en = self.lang().startswith("en")
        if top["kind"] == "item":
            title = ("⚡ Radar: important" if en else "⚡ Радар: важное")
            top = dict(top, text=I.no_echo(top["title"], top.get("text") or ""))   # №954: без пересказа заголовка
            text = f"{top['title']} — {top['text']}" if top["text"] else top["title"]
        else:
            # что именно случилось: главный материал всплеска (сильнейший сигнал) — заголовок и почему важно
            by = {x["id"]: x for x in self.analyzed()}
            best = max((by[i] for i in top.get("ids") or [] if i in by and by[i].get("a")), key=lambda x: x["a"].get("signal") or 0, default=None)
            if best is None:
                lg["urgent_sent"] = (list(sent) + [top["id"]])[-300:]
                self.st.save("log", lg)
                return []
            why = I.no_echo(best["title"], (best["a"].get("why") or best["a"].get("summary") or ""))
            title = (f"⚡ Radar: «{top['title']}» — {top['day']} pieces in 24h" if en else f"⚡ Радар: «{top['title']}» — {top['day']} " + ("материал" if top['day'] % 10 == 1 and top['day'] % 100 != 11 else "материала" if top['day'] % 10 in (2, 3, 4) and top['day'] % 100 not in (12, 13, 14) else "материалов") + " за сутки")
            text = f"{best['title']} — {why}" if why else best["title"]
            top = dict(top, text=text, open_id=best["id"])
        quiet = self.night()
        try:
            oid = top["id"] if top["kind"] == "item" else top.get("open_id")
            self.e.push(title, text[:400], quiet=quiet, open="insight:" + oid if oid else "insight", head=str(top["title"])[:200],
                        body=str(top.get("text") or "")[:400])
            if not quiet:
                self.e.emit("insight", what="urgent", id=oid or "")   # Пульт показывает важное на полминуты (07.12)
        except Exception:  # noqa: BLE001
            log.debug("радар: весточка", exc_info=True)
        lg["urgent_at"] = time.time()
        lg["urgent_sent"] = (list(sent) + [x["id"] for x in u])[-300:]
        self.st.save("log", lg)
        return u

    # ---------- такт ----------
    def tick(self, manual=False):
        if not self.lock.acquire(blocking=False):
            return {"busy": True}
        t0, night = time.time(), self.night()
        prof = "manual" if manual else ("night" if night else "day")
        rec = {"at": int(t0), "profile": prof, "new": 0, "done": 0}
        try:
            c = self.conf()
            rec["new"] = self.crawl(force=manual)
            if not night and self.st.queue(1):              # Пульт: Радар разбирает — живой «луч» на карточке (владелец 06.12)
                self.e.emit("insight", what="run")
            rec["done"] = self.analyze(c["per_tick_night"] if night or manual else c["per_tick_day"], paced=not manual)
            if not night:
                try:
                    self.hour_line()
                except Exception as e:  # noqa: BLE001
                    log.info("📡 Радар: «главное за час» не вышло: %s", e)
            if datetime.now().hour >= int(c.get("brief_hour") or 7) or manual:
                self.make_brief()
            if night and self.st.load("mind", {}).get("day") != datetime.now().strftime("%Y-%m-%d"):
                self.evolve()
            self.urgent()
        except Exception as e:  # noqa: BLE001
            rec["err"] = str(e)[:160]
            log.info("📡 Радар: такт не удался: %s", e)
        finally:
            self.running = None
            rec["dur"] = round(time.time() - t0, 1)
            lg = self.st.load("log", {})
            lg["ticks"] = ([rec] + list(lg.get("ticks") or []))[:30]
            lg["last_tick"] = int(t0)
            self.st.save("log", lg)
            self.lock.release()
            if rec["new"] or rec["done"]:
                self.e.emit("insight", what="tick")
        return rec

    def loop(self, stopping):
        if stopping.wait(120):
            return
        while not stopping.is_set():
            c = self.conf()
            gap = (c["tick_night"] if self.night() else c["tick_day"]) * 60
            mode = c.get("mode") or "always"
            since = time.time() - float(self.st.load("log", {}).get("last_tick") or 0)
            # №1010 (24.11: «радар не делает обходы, последний раз 8 дней назад, в очереди 102»): режим «только ночью», а
            # компьютер ночью выключен — обхода не было вовсе. Ночного обхода не было больше суток — один обход днём
            late = mode == "night" and not self.night() and since >= 24 * 3600
            run = c.get("on", True) and self.st.sources() and mode != "pause" and (mode == "always" or self.night() or late)
            if run and since >= gap:
                if late:
                    log.info("📡 Радар: ночью обхода не было больше суток (компьютер был выключен) — обхожу сейчас")
                self.tick()
            if stopping.wait(60):
                return

    # ---------- для студии ----------
    def stats(self):
        items = self.st.items()
        src = self.st.sources()
        lg = self.st.load("log", {})
        day = [x for x in items if x.get("a") and (x.get("ts") or x.get("seen") or 0) >= time.time() - 86400]
        return {"sources": len([s for s in src if s.get("on", True)]), "sources_all": len(src), "day": len(day),
                "queue": len([x for x in items if not x.get("a") and not x.get("fail")]), "last_tick": lg.get("last_tick") or 0,
                "used_today": self.used_today(), "daily_max": self.conf()["daily_max"], "running": self.running,
                "night": self.conf()["night"], "mode": self.conf()["mode"], "total": len(items)}

    def sources_view(self):
        items = self.st.items()
        week = time.time() - 7 * 86400
        out = []
        for s in self.st.sources():
            mine = [x for x in items if x.get("src") == s["id"] and x.get("a") and (x.get("seen") or 0) >= week]
            avg = round(sum(x["a"]["signal"] for x in mine) / len(mine), 1) if mine else None
            out.append(dict(s, week=len(mine), avg=avg))
        return out

    def item_view(self, x):
        a = x.get("a") or {}
        return {"id": x["id"], "title": x["title"], "url": x.get("url"), "src": x.get("src_name"), "kind": x.get("kind"), "ts": x.get("ts") or x.get("seen"),
                "summary": a.get("summary", ""), "why": a.get("why", ""), "type": a.get("type", ""), "tags": a.get("tags") or [],
                "entities": a.get("entities") or [], "signal": a.get("signal"), "fb": x.get("fb", 0), "watch": bool(x.get("watch")),
                "fail": x.get("fail", ""), "also": x.get("also") or []}

    def feed(self, q="", typ="", min_s=0, sort="new", watch=False, limit=150):
        rows = []
        words = [w for w in (q or "").lower().split() if len(w) > 1]
        for x in self.st.items():
            a = x.get("a")
            if not a:
                continue
            if typ and a.get("type") != typ or (a.get("signal") or 0) < float(min_s or 0) or (watch and not x.get("watch")):
                continue
            if words and not all(w in (x["title"] + " " + a.get("summary", "") + " " + " ".join(a.get("tags") or [])).lower() for w in words):
                continue
            rows.append(x)
        key = (lambda x: (x.get("fb", 0) == -1, -(x["a"]["signal"]))) if sort == "signal" else \
            (lambda x: (x.get("fb", 0) == -1, -(x.get("ts") or x.get("seen") or 0)))
        # №1573: одно событие — одна карточка, остальные источники — на ней; отмеченное ☆ показываем как есть
        rows = sorted(rows, key=key)[:limit * 2]
        return [self.item_view(x) for x in (rows if watch else I.same_events(rows))[:limit]]

    def pulse(self):
        items = self.analyzed()
        tr = I.trends(items, time.time())
        b = self.st.load("brief", {})
        byid = {x["id"]: x for x in items}
        main = [dict(self.item_view(byid[m["id"]]), why_brief=m["why"]) for m in b.get("main") or [] if m["id"] in byid]
        return {"stats": self.stats(), "brief": dict(b, main=main) if b else None, "field": I.field(items, time.time()),
                "trends": tr[:10], "week": len([x for x in items if (x.get("ts") or 0) >= time.time() - 7 * 86400]),
                "mission": self.conf()["mission"]}

    def mind_view(self):
        m, gone = I.clean_hyps(self.st.load("mind", {}))
        if gone:                                         # 12.11: гипотезы со сроком в прошлом — сохранить уже без них
            self.st.save("mind", m)
        byid = {x["id"]: x for x in self.analyzed()}
        ana = list(byid.values())
        th = [dict(t, text=I.no_fake_src(t.get("text"), ana),        # №1165: и в тезисах, записанных до 1.0.94
                   refs=[{"id": r, "title": byid[r]["title"], "url": byid[r].get("url")} for r in t.get("refs") or [] if r in byid])
              for t in m.get("theses") or []]
        watch = [self.item_view(x) for x in self.st.items() if x.get("watch")][:20]
        return {"mission": self.conf()["mission"], "v": m.get("v", 0), "theses": th, "hyps": m.get("hyps") or [],
                "diary": list(reversed(m.get("diary") or []))[:20], "accuracy": I.accuracy(m), "watch": watch}

    def read(self, iid):
        """«Читалка» (владелец 12.11: «статья интересная, а не сразу удаётся её найти»): материал и его текст целиком —
        страница читается сейчас (полный текст), не прочиталась — что сохранено при обходе. Пост Telegram — он сам."""
        x = next((y for y in self.st.items() if y["id"] == iid), None)
        if not x:
            raise ValueError("материала уже нет в Радаре")
        cached = self._reads.get(iid)
        if cached:
            return cached
        text, full = x.get("text") or "", False
        if x.get("kind") != "telegram" and x.get("url"):
            try:
                _, t = I.article_text(self.fetch(x["url"]), I.READ_MAX)
                if len(t) > len(text):
                    text, full = t, True
            except Exception as e:  # noqa: BLE001
                log.info("📡 Радар: читалка — страница не открылась: %s", e)
        elif x.get("kind") == "telegram":
            full = True
        out = dict(self.item_view(x), text=text, full=full)
        if full:
            self._reads[iid] = out
            if len(self._reads) > 30:
                self._reads.pop(next(iter(self._reads)))
        return out

    def one(self, url):
        """«Разобрать одну ссылку» — прочитать и разобрать сейчас."""
        d = I.detect(url)
        if not d:
            raise ValueError("это не похоже на ссылку")
        title, text = I.article_text(self.fetch(d["url"]))
        src = {"id": "one", "name": d.get("name") or "ссылка", "kind": "article"}
        self.st.add_items(src, [{"title": title or d["url"], "url": d["url"], "ts": int(time.time()), "text": text}])
        x = next((y for y in self.st.items() if I.norm_link(y.get("url")) == I.norm_link(d["url"])), None)
        if x and not x.get("a"):
            a = I.parse_analysis(self._ask(*I.analyze_prompt(self.conf()["mission"], x, self.lang())))
            self.st.set_analysis(x["id"], a, fail="" if a else "модель не ответила по форме")
            self._count(1)
            x = next((y for y in self.st.items() if y["id"] == x["id"]), x)
        return self.item_view(x) if x else None


def radar(eng):
    r = getattr(eng, "insight", None)
    if r is None:
        r = eng.insight = Radar(eng)
    return r


def _bg(fn, *a):
    threading.Thread(target=fn, args=a, daemon=True).start()


def command(eng, cmd, a):
    """Команды студии «Радар» (insight_*). -> данные для окна; ValueError — понятная ошибка."""
    r = radar(eng)
    if cmd == "insight_pulse":
        return r.pulse()
    if cmd == "insight_feed":
        return {"items": r.feed(str(a.get("q") or ""), str(a.get("type") or ""), a.get("min") or 0, str(a.get("sort") or "new"),
                                bool(a.get("watch"))), "stats": r.stats()}
    if cmd == "insight_trends":
        return {"trends": I.trends(r.analyzed(), time.time())[:60], "stats": r.stats()}
    if cmd == "insight_sources":
        return {"sources": r.sources_view(), "stats": r.stats()}
    if cmd == "insight_add":
        added, bad, why = r.st.add_sources(str(a.get("text") or ""))
        if added:
            r.setup_touch()
            _bg(r.tick, True)
        return {"added": [s["name"] for s in added], "bad": bad, "why": why, "sources": r.sources_view()}
    if cmd == "insight_src":
        sid = str(a.get("id") or "")
        if a.get("del"):
            r.st.remove_source(sid)
            r.setup_touch()
        elif "on" in a:
            r.st.update_source(sid, on=bool(a["on"]))
            r.setup_touch()
        elif a.get("crawl"):
            src = next((s for s in r.st.sources() if s["id"] == sid), None)
            if not src:
                raise ValueError("нет такого источника")
            try:
                n = r.crawl_source(src)
                r.st.update_source(sid, last=int(time.time()), err="", last_new=n)
            except Exception as e:  # noqa: BLE001
                r.st.update_source(sid, last=int(time.time()), err=str(e)[:160])
                if str(e).startswith("@"):
                    return {"sources": r.sources_view(), "err": str(e)}
                raise ValueError(f"не прочитался: {str(e)[:160]}") from e
            s = next((x for x in r.st.sources() if x["id"] == sid), {})
            return {"sources": r.sources_view(), "found": int(s.get("found") or 0), "new": n}
        return {"sources": r.sources_view()}
    if cmd == "insight_question":
        return question(eng, a.get("q"))
    if cmd == "insight_read":
        return {"item": r.read(str(a.get("id") or ""))}
    if cmd == "insight_one":
        return {"item": r.one(str(a.get("url") or "").strip())}
    if cmd == "insight_refresh":
        _bg(r.tick, True)
        return {"started": True}
    if cmd == "insight_mind":
        return r.mind_view()
    if cmd == "insight_mission":
        r.set_conf({"mission": str(a.get("text") or "").strip()[:600]})
        r.setup_touch()
        return r.mind_view()
    if cmd == "insight_evolve":
        _bg(r.evolve)
        return {"started": True}
    if cmd == "insight_galaxy":
        return I.galaxy(r.analyzed(24 * 30))
    if cmd == "insight_mark":
        iid = str(a.get("id") or "")
        kw = {}
        if "fb" in a:
            kw["fb"] = max(-1, min(1, int(a["fb"])))
        if "watch" in a:
            kw["watch"] = bool(a["watch"])
        r.st.mark(iid, **kw)
        if "fb" in kw:                                   # «Не то» — про событие: иначе вместо карточки всплывёт её повтор
            for i2 in [str(v) for v in a.get("also") or []][:20]:
                r.st.mark(i2, fb=kw["fb"])
        return {"ok": True}
    if cmd == "insight_conf":
        return {"conf": r.set_conf(a.get("conf") or {}), "log": (r.st.load("log", {}).get("ticks") or [])[:15], "stats": r.stats()}
    if cmd == "insight_control":
        return {"conf": r.conf(), "log": (r.st.load("log", {}).get("ticks") or [])[:15], "stats": r.stats()}
    if cmd == "insight_brief":
        _bg(r.make_brief, True)
        return {"started": True}
    raise ValueError("неизвестная команда радара")


def question(eng, q):
    """«Спросите Лиру о теме» в самом «Радаре»: ответ по разобранному (по словам вопроса, иначе — самое сильное) со ссылками."""
    r = radar(eng)
    q = str(q or "").strip()[:500]
    if not q:
        raise ValueError("пустой вопрос")
    ctx = ask_tool(eng, q)
    if ctx.get("empty"):
        return {"text": ctx["empty"], "refs": []}
    if not ctx["items"]:                               # слов вопроса в материалах нет — отвечаем по самому сильному
        ctx = ask_tool(eng, "")
    if not ctx["items"] and not ctx.get("brief"):
        raise ValueError("Радар ещё ничего не разобрал — загляните после первого обхода")
    raw = r._ask(*I.question_prompt(q, ctx, r.conf()["mission"], r.lang()), max_tokens=700)
    out = I.parse_answer(raw, ctx)
    if not out["text"]:
        raise ValueError("модель не ответила — попробуйте ещё раз")
    return out


def ask_tool(eng, query=""):
    """Инструмент модели insight_ask: что важного в нише, почему растёт тема, что писали про X."""
    r = radar(eng)
    items = r.analyzed(24 * 14)
    if not r.st.sources():
        return {"empty": "Радар ещё не настроен: студия → «Работа» → «Радар» → «Источники» — добавьте сайты и каналы своей темы."}
    return I.ask_context(items, I.trends(r.analyzed(), time.time()), r.st.load("brief", {}), r.st.load("mind", {}), query)
