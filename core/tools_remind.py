"""Напоминания, будильники, таймеры и дела по расписанию: класс Reminders и действия модели над ними."""

import json
import re
import threading
import time
import uuid

from datetime import datetime, timedelta
from settings import STATE_DIR
from tools_base import log, ToolError


class Reminders:
    """Напоминания, будильники, таймеры и дела по расписанию (kind="job", см. jobs.py): разовые и с повтором
    (when.next_time). Файл reminders.json в STATE_DIR; поток _loop раз в секунду вызывает on_fire для наступивших.
    on_change — после каждой записи (синхронизация с телефоном и сервером, sync.py). Изменения — под _lock: зовут из разных потоков."""

    def __init__(self, on_fire):
        self.path = STATE_DIR / "reminders.json"
        self.on_change = None
        self.on_fire = on_fire
        self.skip_late = None          # ("id@время") -> True, если опоздавшее напоминание уже пришло в Telegram с сервера
        self.on_wake = None            # компьютер проснулся или Dewiar запустился — сверить с телефоном (sync), прежде чем звенеть
        self.hold_until = 0.0          # до этого времени опоздавшие ждут: телефон мог уже прозвенеть и удалить их (28.10)
        self._lock = threading.Lock()
        try:
            self.items = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.items = []
        fixed = 0
        # исправление старых записей: «В будни - Обед» с повтором «каждый день» -> только будни (как _fix_days при создании)
        for it in self.items:
            rep = it.get("repeat")
            if isinstance(rep, dict) and rep.get("kind") == "daily":
                rep2, text = _fix_days({}, rep, it.get("text") or "")
                if rep2 is not rep:
                    it["repeat"], it["text"] = rep2, text
                    try:
                        from when import next_time
                        if datetime.fromisoformat(it["at"]).weekday() not in rep2["days"]:
                            it["at"] = next_time(rep2, datetime.now()).replace(microsecond=0).isoformat(timespec="seconds")
                    except (ValueError, KeyError, TypeError):
                        pass
                    fixed += 1
        if fixed:
            log.info("Напоминания: %d повторов «в будни/выходные» исправлено", fixed)
            try:
                self._save()
            except OSError:
                pass
        threading.Thread(target=self._loop, name="reminders", daemon=True).start()

    def _save(self):
        """Записать атомарно (через .tmp) и сообщить on_change. Вызывать под _lock."""
        self.items.sort(key=lambda x: x["at"])
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.items, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)
        if self.on_change:
            try:
                self.on_change(list(self.items))
            except Exception as e:  # noqa: BLE001
                log.warning("Напоминания: %s", e)

    def add(self, when: datetime, text, repeat=None, kind="reminder", extra=None):
        """-> копия записи. kind: reminder | alarm | timer | job; extra — поля дела по расписанию (deliver, brief, preset)
        и вложения: note — путь заметки с картинками и файлами в папке ассистента, note_id — её id синхронизации
        (заметка пришла с телефона), см. Engine._reminder_note."""
        with self._lock:
            # план «Качество», шаг 3 — повтор действия не удваивает мир (как трата, 1.1.68): то же напоминание или будильник —
            # то же время до минуты, тот же текст и повтор — уже стоит; возвращаем его, а не второе такое же (повтор просьбы,
            # «ты же не поставила!», модель вызвала дважды). Таймеры — нет: «ещё один таймер на 5 минут» бывает нарочно
            if kind in ("reminder", "alarm"):
                key = when.replace(second=0, microsecond=0).isoformat(timespec="minutes")
                norm = re.sub(r"[^\w]+", " ", (text or "Напоминание").lower().replace("ё", "е")).strip()
                for x in self.items:
                    if x.get("kind", "reminder") == kind and not x.get("paused") and str(x.get("at") or "")[:16] == key \
                            and (x.get("repeat") or None) == (repeat or None) \
                            and re.sub(r"[^\w]+", " ", str(x.get("text") or "").lower().replace("ё", "е")).strip() == norm:
                        # ревью 1.1.69: новое несёт то, чего у прежнего нет (картинки — note, лекарство — care…) — дописываем
                        # в прежнее, а не теряем: «картинка будет в напоминании» и «выпили?» остаются правдой
                        add_ = {k: v for k, v in (extra or {}).items() if k in ("note", "note_id", "care", "care_n", "care_of",
                                "care_root", "care_at", "deliver", "preset") and v not in (None, "") and not x.get(k)}
                        if add_:
                            x.update(add_)
                            self._save()
                        return dict(x, exists=True)
            item = {"id": uuid.uuid4().hex[:6], "at": when.replace(microsecond=0).isoformat(timespec="seconds"),
                    "text": (text or "Напоминание").strip(), "repeat": repeat or None, "kind": kind,
                    "created": datetime.now().isoformat(timespec="seconds")}
            item.update({k: v for k, v in (extra or {}).items() if k in ("deliver", "brief", "preset", "note", "note_id", "title",
                         "care", "care_n", "care_of", "care_root", "care_at", "who", "only_new") and v not in (None, "")})   # care — лекарство (senior.py)
            # владелец 25.11 (третий раз, №980): «активная Лира, напоминание ставил через неё — в уведомлении Патрик». Кто
            # ставил — с записью, и через синхронизацию на телефон (там его лицо и имя в уведомлении), а не «текущий» телефона
            if "who" not in item and callable(getattr(self, "who", None)):
                try:
                    w = str(self.who() or "")[:40]
                    if w:
                        item["who"] = w
                except Exception:  # noqa: BLE001
                    pass
            self.items.append(item)
            self._save()
            return dict(item)

    def get(self, rid):
        return next((dict(x) for x in self.items if x["id"] == rid), None)

    # ---------- «услышали» на одном устройстве — замолчать на всех (владелец 01.12) ----------
    ACK_KEEP = 6 * 3600          # столько отметка живёт в синхронизации (потом уходит удалением)

    @staticmethod
    def ack_base(rid):
        """Отложенное («-s2», 1.0.x телефона) — то же напоминание."""
        return re.sub(r"-s\d*$", "", str(rid or ""))

    def acks(self):
        """{id напоминания: когда услышали (мс)} за ACK_KEEP — для синхронизации (sync_snap: «reminder:ack-<id>»)."""
        if not hasattr(self, "_acks"):
            try:
                self._acks = {str(k): int(v) for k, v in json.loads((STATE_DIR / "reminder_acks.json").read_text(encoding="utf-8")).items()}
            except (OSError, ValueError, AttributeError):
                self._acks = {}
        cut = (time.time() - self.ACK_KEEP) * 1000
        return {k: v for k, v in self._acks.items() if v >= cut}

    def ack(self, rid, at_ms=None, push=True):
        """Напоминание «услышали» здесь (Готово, Отложить, Стоп) — отметка уходит своим устройствам: телефон перестаёт звенеть
        и убирает уведомление сам (владелец 01.12: «на компе нажал Сделано, а телефон не перестаёт, пока не разблокирую»)."""
        base = self.ack_base(rid)
        if not base:
            return
        acks = self.acks()
        acks[base] = int(at_ms or time.time() * 1000)
        self._acks = acks
        try:
            (STATE_DIR / "reminder_acks.json").write_text(json.dumps(acks), encoding="utf-8")
        except OSError:
            pass
        if push and self.on_change:
            try:
                self.on_change(list(self.items))
            except Exception as e:  # noqa: BLE001
                log.warning("Напоминания: %s", e)

    @staticmethod
    def job_sig(x):
        """Чем одно дело по расписанию совпадает с другим: готовое (preset) или текст, повтор, время дня, куда отвечать.
        30.10 (владелец: «Итог дня в 21:00 запустился два раза подряд») — два одинаковых дела в списке выполнялись оба."""
        try:
            hm = datetime.fromisoformat(x["at"]).strftime("%H:%M")
        except (KeyError, ValueError, TypeError):
            hm = ""
        what = (x.get("preset") or "").strip() or re.sub(r"\W+", " ", str(x.get("text") or "").lower().replace("ё", "е")).strip()
        return (what, json.dumps(x.get("repeat") or None, sort_keys=True, ensure_ascii=False), hm, x.get("deliver") or "")

    def job_twin(self, sig):
        with self._lock:
            return next((dict(x) for x in self.items if x.get("kind") == "job" and self.job_sig(x) == sig), None)

    def dedupe_jobs(self):
        """Одинаковые дела по расписанию — оставить первое (раньше созданное). -> сколько убрано."""
        with self._lock:
            seen, keep = set(), []
            for x in sorted(self.items, key=lambda r: str(r.get("created") or "")):
                if x.get("kind") == "job":
                    sig = self.job_sig(x)
                    if sig in seen:
                        continue
                    seen.add(sig)
                keep.append(x)
            n = len(self.items) - len(keep)
            if n:
                ids = {x["id"] for x in keep}
                self.items = [x for x in self.items if x["id"] in ids]
                self._save()
            return n

    def upsert(self, item):
        """Синхронизация (sync.py): напоминание с другого устройства — с тем же id (создать или заменить поля).
        Переносятся только at, text, repeat, kind, paused и note_id (заметка с вложениями; нет ключа — не трогаем)."""
        with self._lock:
            cur = next((x for x in self.items if x["id"] == item["id"]), None)
            if cur is not None and cur.get("kind") == "job":
                return dict(cur)                      # дела по расписанию не синхронизируются — их поля (deliver, brief…) не трогаем
            if cur is None:
                cur = {"id": item["id"], "created": datetime.now().isoformat(timespec="seconds")}
                self.items.append(cur)
            for k in ("at", "text", "repeat", "kind", "paused", "note_id", "who"):
                if k in item and (k != "who" or item[k]):        # кто ставил — не стираем пустым
                    cur[k] = item[k]
            if not cur.get("note_id"):
                cur.pop("note_id", None)
            if not cur.get("paused"):
                cur.pop("paused", None)
            self._save()
            return dict(cur)

    def snooze(self, item, when):
        """«Отложить на N минут» (07.12, человек: «если даёшь отсрочку — происходит дублирование, в итоге 5 дел
        сдублировалось»): раньше каждое «Отложить» заводило новое напоминание с новым id, а прежнее возвращалось
        синхронизацией с телефона. Теперь разовое переезжает под тем же id, у повторяющегося (оно остаётся в
        расписании) — одна отложенная копия <id>-s: следующее «Отложить» двигает её же. Как на телефоне
        (AlarmActivity.snoozeLater). -> копия записи."""
        base = self.ack_base(item.get("id"))
        with self._lock:
            rule = next((x for x in self.items if x["id"] == base), None)
            rep = bool(item.get("repeat")) or bool(rule and rule.get("repeat"))
            nid = base + "-s" if rep else base
            cur = next((x for x in self.items if x["id"] == nid), None)
            if cur is None:
                cur = {"id": nid, "created": datetime.now().isoformat(timespec="seconds")}
                self.items.append(cur)
            cur.update(at=when.replace(microsecond=0).isoformat(timespec="seconds"), text=(item.get("text") or "Напоминание").strip(),
                       repeat=None, kind=item.get("kind") or "reminder")
            for k in ("note", "note_id", "care", "care_n", "care_of", "care_root", "care_at", "who"):
                if item.get(k) not in (None, ""):
                    cur[k] = item[k]
            self._save()
            return dict(cur)

    def remove(self, rid):
        """Удалить ровно этот id (без поиска по тексту, как у cancel)."""
        with self._lock:
            n = len(self.items)
            self.items = [x for x in self.items if x["id"] != rid]
            if len(self.items) != n:
                self._save()
                return True
            return False

    def update(self, rid, patch):
        with self._lock:
            for x in self.items:
                if x["id"] == rid:
                    if "text" in patch and patch["text"] != x.get("text") and "title" not in patch:
                        x.pop("title", None)                 # поручение переписали — прежнее короткое имя ему уже не подходит
                    for k in ("text", "at", "repeat", "paused", "kind", "deliver", "last_run", "last_ok", "last_error", "note", "note_id", "title", "seen", "err_said", "only_new"):
                        if k in patch:
                            x[k] = patch[k]
                    self._save()
                    return dict(x)
        return None

    def done_round(self, rid, now=None):
        """«Сделано» по повторяющемуся напоминанию: звонки этого круга больше не нужны (№927: «каждый месяц с 15 по 19…
        пока не будет выполнено» звенело и после «Готово») — следующее с нового круга (when.after_done). -> новое время
        или None (ничего не меняли)."""
        from when import after_done
        x = self.get(rid)
        if not x or not x.get("repeat"):
            return None
        try:
            nxt = after_done(x["repeat"], datetime.fromisoformat(x["at"]), now or datetime.now())
        except (KeyError, ValueError, TypeError):
            return None
        if nxt:
            self.update(rid, {"at": nxt.isoformat(timespec="seconds")})
        return nxt

    def find(self, query):
        """Записи по id или по тексту: запрос входит в текст или текст — в запрос («отмени напоминание про обед»)."""
        q = re.sub(r"\s+", " ", str(query or "").lower().replace("ё", "е")).strip()
        if not q:
            return []
        exact = [x for x in self.items if x["id"] == q]
        if exact:
            return exact
        texts = ((x, re.sub(r"\s+", " ", str(x.get("text") or "").lower().replace("ё", "е")).strip()) for x in self.items)
        return [x for x, t in texts if q in t or (t and t in q)]     # пустой текст записи совпал бы с любым запросом

    def cancel(self, rid):
        """Удалить все записи, найденные find (по id или тексту) -> найдено ли."""
        with self._lock:
            hit = {x["id"] for x in self.find(rid)}
            if not hit:
                return False
            self.items = [x for x in self.items if x["id"] not in hit]
            self._save()
            return True

    LATE_HOLD = 90                     # с — сколько опоздавшие ждут сверки с телефоном после пробуждения (не дольше)
    hold_from = 0.0

    def release_hold(self, since=None):
        """Сверка прошла (обмен, начатый после пробуждения) или её не будет (синхронизации нет) — опоздавшие звенят сразу."""
        if since is None or since >= self.hold_from:
            self.hold_until = 0.0

    def _loop(self):
        """Раз в секунду: наступившие — разовые удалить, повторяющиеся перенести; on_fire вызывается уже вне _lock.
        28.10 (владелец): компьютер спал всю ночь — утром разом прозвенело вчерашнее «Зарядить часы» (на телефоне оно уже
        прозвенело) и выполнился вчерашний «Итог дня». Теперь после пробуждения (или запуска) опоздавшие ждут LATE_HOLD с:
        on_wake сверяет с телефоном — удалённое там здесь уже не прозвенит; что звенеть — решает ядро (дела с большим
        опозданием пропускаются: _on_reminder)."""
        from when import next_after
        last = 0.0
        while True:
            time.sleep(1)
            mono = time.monotonic()
            if not last or mono - last > 60 or abs(time.time() - getattr(self, "_wall", time.time()) - (mono - last)) > 60:
                self.hold_until, self.hold_from = mono + self.LATE_HOLD, mono   # запустились или проснулись: сначала сверка
                if self.on_wake:
                    try:
                        threading.Thread(target=self.on_wake, daemon=True).start()
                    except Exception:  # noqa: BLE001
                        pass
            last, self._wall = mono, time.time()
            now = datetime.now().replace(microsecond=0)
            due = []
            with self._lock:
                for x in list(self.items):
                    if x.get("paused"):
                        continue
                    at = datetime.fromisoformat(x["at"])
                    if at <= now:
                        late_s = (now - at).total_seconds()
                        if late_s > 300 and mono < self.hold_until:
                            continue                                  # опоздавшее — после сверки с телефоном
                        fired = dict(x, late=late_s > 300, late_s=int(late_s))   # опоздало (компьютер спал или был выключен)
                        due.append(fired)
                        if x.get("repeat"):
                            nxt = next_after(x["repeat"], at)
                            while nxt <= now:                       # компьютер спал — пропущенные повторы не копим
                                nxt = next_after(x["repeat"], nxt)
                            x["at"] = nxt.isoformat(timespec="seconds")
                        else:
                            self.items.remove(x)
                if due:
                    self._save()
            for x in due:
                if x.get("late") and self.skip_late:
                    try:
                        if self.skip_late(f"{x['id']}@{x['at']}"):
                            log.info("Напоминание «%s» уже пришло в Telegram, пока компьютер был выключен", x.get("text"))
                            continue
                    except Exception:  # noqa: BLE001
                        log.debug("проверка напоминания с сервера", exc_info=True)
                try:
                    self.on_fire(x)
                except Exception:  # noqa: BLE001
                    log.exception("напоминание")

    def occurrences(self, days=14, limit=400):
        """Будущие срабатывания на days дней вперёд (с повторами) -> [{"id": "id@время", "at": unix, "text"}] — для сервера,
        который пришлёт их в Telegram, если компьютер выключен. Дела (job) не отдаём: их выполняет только компьютер.
        Не больше 60 повторов одной записи."""
        from when import next_after
        now, end = datetime.now(), datetime.now() + timedelta(days=days)
        out = []
        with self._lock:
            items = [dict(x) for x in self.items]
        for x in items:
            if x.get("paused") or x.get("kind") == "job":
                continue
            try:
                at = datetime.fromisoformat(x["at"])
            except (ValueError, KeyError, TypeError):
                continue
            for _ in range(60):
                if at > end:
                    break
                if at >= now - timedelta(minutes=1):
                    out.append({"id": f"{x['id']}@{at.isoformat(timespec='seconds')}", "at": int(at.timestamp()),
                                "text": x.get("text") or ("Будильник" if x.get("kind") == "alarm" else "Напоминание")})
                if not x.get("repeat"):
                    break
                at = next_after(x["repeat"], at)
        out.sort(key=lambda r: r["at"])
        return out[:limit]

    def done_elsewhere(self, occ):
        """Срабатывание «id@время» уже случилось на сервере: разовое — убрать, с повтором — перейти к следующему."""
        from when import next_after
        rid, _, when = str(occ).partition("@")
        with self._lock:
            for x in list(self.items):
                if x["id"] == rid and x["at"] == when:
                    if x.get("repeat"):
                        nxt = next_after(x["repeat"], datetime.fromisoformat(when))
                        while nxt <= datetime.now():
                            nxt = next_after(x["repeat"], nxt)
                        x["at"] = nxt.isoformat(timespec="seconds")
                    else:
                        self.items.remove(x)
                    self._save()
                    return True
        return False


# значения repeat из схемы set_reminder -> повтор в формате when.py
REPEAT_WORDS = {"daily": {"kind": "daily"}, "weekdays": {"kind": "weekly", "days": [0, 1, 2, 3, 4]},
                "weekends": {"kind": "weekly", "days": [5, 6]}, "weekly": {"kind": "weekly"},
                "monthly": {"kind": "monthly"}, "hourly": {"kind": "interval", "minutes": 60}}


# экзамен 24.12 (life_appt_mid1212): модель пишет дату в when — «2026-12-29 12:00», а разбор слов видел в ней одно «12:00» и ставил на
# завтра; человеку при этом сказано «на вторник». Дата ГГГГ-ММ-ДД в when — то же, что at; «вторник 12:00» — «в вторник в 12:00»
_ISO_DAY = re.compile(r"^\W*(?:на\s+)?(\d{4}-\d\d-\d\d)(.*)$", re.S | re.I)
_ISO_TIME = re.compile(r"^[\s,T]*(?:в\s+)?(\d{1,2})(?::(\d\d)(?::\d\d(?:\.\d+)?)?)?\s*(Z|[+-]\d\d:?\d\d)?\s*(?:час[а-я]*)?\s*(утра|дня|вечера|ночи)?\s*(?:\([^()]*\))?\W*$", re.I)
_BARE_WD = re.compile(r"^\s*(понедельник|вторник|сред[ау]|четверг|пятниц[ау]|суббот[ау]|воскресенье)\s*,?\s+(?=(?:в\s+)?\d)", re.I)


def _when_words(a):
    """when от модели — к словам, которые понимает when.parse; дата ГГГГ-ММ-ДД ЧЧ:ММ уходит в at."""
    w = str(a.get("when") or "").replace("\u202f", " ").replace("\xa0", " ").strip()
    m = _ISO_DAY.match(w)
    if m:
        day, rest = m.groups()
        tm = _ISO_TIME.match(rest)
        if not tm and re.search(r"\d", re.sub(r"\([^()]*\)", "", rest)):
            raise ToolError(f"не понял время «{w[:40]}» — вызови ещё раз с at: ГГГГ-ММ-ДД ЧЧ:ММ")          # угадывать день нельзя
        a["when"] = ""
        if tm:
            h = int(tm.group(1))
            part = (tm.group(4) or "").lower()
            h = h + 12 if part in ("дня", "вечера") and h < 12 else 0 if part == "ночи" and h == 12 else h
            a["at"] = f"{day} {h:02d}:{tm.group(2) or '00'}{(':00' + tm.group(3)) if tm.group(3) else ''}"
        elif not re.search(r"\d{1,2}:\d\d", str(a.get("at") or "")):          # день есть, часа нет — спросить, а не угадать
            raise ToolError(f"не указан час на {day}. Спроси одной короткой фразой, во сколько")
        return
    m = _BARE_WD.match(w)
    if m:
        rest = re.sub(r"^в\s+", "", w[m.end():])
        a["when"] = f"в {m.group(1).lower().replace('среда', 'среду').replace('пятница', 'пятницу').replace('суббота', 'субботу')} в {rest}"


def _when(a):
    """Аргументы set_reminder -> (когда, повтор, текст, вид). Главное — when по-русски («завтра в 9», «каждый день в 8»):
    разбираем сами (when.parse), не полагаясь на модель; запасные пути — in_minutes, at, repeat. Не поняли — ToolError."""
    from when import next_time, parse
    _when_words(a)
    text = (a.get("text") or "").strip()
    phrase = str(a.get("when") or "").strip()
    if phrase:
        r = parse("напомни " + phrase + " " + text)
        # экзамен ПК 0.81.1: when «завтра в 9», text «Встреча с Ирой — послезавтра в 12» — день брался из текста
        # («послезавтра в 9:00»). when — главное: свой день и час есть в нём — берём их, а из текста только вид (будильник…)
        alone = parse("напомни " + phrase) if text else None
        if alone and re.search(r"\d|через|полчаса|час|утр|вечер|дн[её]м|ночь|полдень|полночь|кажд|будн|выходн", phrase, re.I) \
                and (not r or (alone["at"], alone["repeat"]) != (r["at"], r["repeat"])):
            a["_guessed"] = alone.get("guessed")
            return alone["at"], alone["repeat"], text, (r or alone)["kind"]
        if r:
            a["_guessed"] = r.get("guessed")
            return r["at"], r["repeat"], text or r["text"], r["kind"]
    rep = a.get("repeat")
    if isinstance(rep, str):
        rep = dict(REPEAT_WORDS.get(rep.strip().lower(), {})) or None
    if isinstance(rep, dict) and rep.get("kind") == "interval" and a.get("every_minutes"):
        rep["minutes"] = int(float(a["every_minutes"]))
    if a.get("in_minutes") is not None:
        when = datetime.now() + timedelta(minutes=float(a["in_minutes"]))
        return when, rep, text, "reminder"
    at = re.sub(r"\s+", " ", str(a.get("at") or "").replace("\u202f", " ").replace("\xa0", " ")).strip()
    try:                                                 # «2026-10-15 08:00:00», «…T08:00+03:00», «…Z» — тоже дата
        iso = datetime.fromisoformat(at.replace("Z", "+00:00")) if re.match(r"\d{4}-\d\d-\d\d[T ]\d", at) else None
        if iso is not None:
            at = (iso.astimezone().replace(tzinfo=None) if iso.tzinfo else iso).strftime("%Y-%m-%d %H:%M")
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S", "%H:%M", "%d.%m.%Y %H:%M"):
        try:
            t = datetime.strptime(at, fmt)
            if fmt == "%H:%M":                           # только время — ближайшее: сегодня или завтра
                t = datetime.combine(datetime.now().date(), t.time())
                if t <= datetime.now():
                    t += timedelta(days=1)
            if rep and rep.get("kind") != "interval":
                rep.setdefault("time", f"{t:%H:%M}")
                if rep["kind"] == "weekly" and not rep.get("days"):
                    rep["days"] = [t.weekday()]
                if rep["kind"] == "monthly" and not rep.get("day"):
                    rep["day"] = t.day
            return t, rep, text, "reminder"
        except ValueError:
            continue
    if rep and rep.get("kind") == "interval":
        return next_time(rep, datetime.now()), rep, text, "reminder"
    if re.match(r"(?i)^\W*(?:сейчас|прямо\s+сейчас|сразу|немедленно|через\s+0\b.*|now)\W*$", str(a.get("when") or "")):
        raise ToolError("спроси человека одной фразой, когда напомнить: время он не назвал. Сам время не выдумывай и ещё раз не вызывай")
    raise ToolError("скажи, когда напомнить: when («через 10 минут», «завтра в 9», «каждый день в 8») "
                    "или in_minutes, или at (ГГГГ-ММ-ДД ЧЧ:ММ). Время в просьбе есть («в семь», «в обед») — вызови ещё раз с ним; просят напомнить, а времени нет — "
                    "спроси, когда; просят просто записать дело, срока нет — when: «без срока», ляжет в «Список дел»")


# «в будни» / «по выходным» в тексте или в when
_WEEKDAYS_RX = re.compile(r"(?:^|\s)(?:по\s+будням|в\s+будни|будни|будний\s+день|в\s+рабочие\s+дни|по\s+рабочим\s+дням|рабочие\s+дни)"
                          r"(?=\s|$|[,.:;—-])", re.I)


_WEEKENDS_RX = re.compile(r"(?:^|\s)(?:по\s+выходным|в\s+выходные|выходные(?:\s+дни)?)(?=\s|$|[,.:;—-])", re.I)


def _fix_days(a, rep, text):
    """Модель написала «в будни» в тексте или в when, а повтор поставила «каждый день» — исправляем: только будни
    (или только выходные), а «В будни -» из текста убираем. -> (повтор, текст)."""
    said = f"{a.get('when') or ''} {text}"
    days = [0, 1, 2, 3, 4] if _WEEKDAYS_RX.search(said) else [5, 6] if _WEEKENDS_RX.search(said) else None
    # уже точнее, чем «будни» («по будням, кроме пятницы» -> пн–чт; 30.10: тут пятница возвращалась) — не трогаем
    narrower = rep and rep.get("kind") == "weekly" and rep.get("days") and set(rep["days"]) < set(days or [])
    if days and rep and rep.get("kind") in ("daily", "weekly") and rep.get("days") != days and not narrower:
        rep = dict(rep, kind="weekly", days=days)
    if days:
        text = _WEEKENDS_RX.sub(" ", _WEEKDAYS_RX.sub(" ", text)).strip(" -—–:,.") or text
        text = text[:1].upper() + text[1:]
    return rep, text


def _rings_too(ctx):
    """Где ещё прозвенит (1.0.36, письмо 18.11: «сказал на компьютере — напомни завтра в час… а на телефоне? там тоже
    напомнит?»): свои устройства, бывшие на связи за неделю, — напоминание приходит к ним синхронизацией и звенит там
    само. -> « Прозвенит и на других ваших устройствах: …» или ""."""
    eng = ctx.get("engine")
    sy = getattr(eng, "sync", None)
    if sy is None:
        return ""
    try:
        st = sy.status or {}
        if not st.get("ok"):
            return ""
        week = time.time() - 7 * 86400
        devs = [d for d in st.get("all") or [] if not d.get("me") and int(d.get("seen") or 0) > week and d.get("app") in ("pc", "phone")]
        hs = getattr(eng, "home_sync", None)
        if hs is not None:
            seen = {d.get("id") for d in devs}
            devs += [d for d in hs.status.get("all") or [] if not d.get("me") and d.get("id") not in seen and int(d.get("seen") or 0) > week]
    except Exception:  # noqa: BLE001
        return ""
    phones = [d.get("name") or "телефон" for d in devs if d.get("app") == "phone"]
    pcs = [d.get("name") or "компьютер" for d in devs if d.get("app") != "phone"]
    names = [f"«{n}»" for n in (phones + pcs)[:4]]
    if not names:
        return ""
    return (" Прозвенит и на других устройствах человека: " + ", ".join(names)
            + (" — где он будет, там и напомнит; если человек спросит, так и скажи." if phones else "."))


_URL = re.compile(r"https?://[^\s<>«»\"')\]]+")


def _with_link(text, ctx):
    """Владелец 01.12: «попросил напомнить по времени перейти по ссылке — напомнила, а ссылку не дала» («Открыть ссылку на
    Instagram Reel» — без самой ссылки; модель её отбросила). Ссылка из просьбы — в само напоминание, программой: в этом
    сообщении есть адрес — он едет с напоминанием; нет, а напоминание «про ссылку» — последний адрес из недавних реплик."""
    text = str(text or "").strip()
    if _URL.search(text):
        return text
    eng = ctx.get("engine")
    asked = str(getattr(eng, "_turn_text", "") or "") if eng is not None else ""
    urls = _URL.findall(asked)
    if not urls and re.search(r"ссылк|линк|перейти\s+по|link", text + " " + asked, re.I) and eng is not None:
        for m in reversed(list(getattr(eng, "history", None) or [])[-8:]):
            c = m.get("content") if isinstance(m, dict) else None
            if isinstance(c, str):
                urls = _URL.findall(c)
                if urls:
                    break
    urls = list(dict.fromkeys(u.rstrip(".,;:!?") for u in urls))[:2]
    return (text + " — " + " ".join(urls)).strip(" —") if urls else text


_REMIND_WORD = re.compile(r"(?i)(?<![а-яё])(?:напомн|напомин|разбуд|будильник|таймер)|remind|wake\s+me|alarm|timer")
_NO_DATE = re.compile(r"(?i)^\W*(?:без\s+(?:срока|времени|даты)|бессрочно|когда-нибудь|no\s+(?:date|deadline|time)|someday)\W*$")


def _undated(a, ctx):
    """«Кошку покормить», «нанять дизайнера» — дело без срока. Напоминание требовало время, и модель говорила «поставила», а дела не было нигде (замер 26.12,
    rep_cat, memory_work). when «без срока» — модель прямо сказала, что срока нет: дело в «Список дел». Сама программа об этом по словам не судит — в
    «Позвонить маме в семь» и «Завтра к врачу и в аптеку» она теряла время (рецензия 1.3.0). -> Done или None."""
    if not _NO_DATE.match(str(a.get("when") or "")) or a.get("at") or a.get("in_minutes") is not None or a.get("repeat"):
        return None
    text = " ".join(str(a.get("text") or "").split()).strip(" .")
    said = str((ctx.get("turn_text") or (lambda: ""))() or "").split("\n\nВложения:")[0]
    ws = ctx.get("workspace")
    if not text or ws is None or _REMIND_WORD.search(said):
        raise ToolError("просят напомнить, а времени нет — спроси человека одной фразой, когда")
    many = bool(re.search(r"[,;:]|(?<![а-яё])и(?![а-яё])", said))
    from when import parse
    if not many and (parse("напомни " + said) or {}).get("at"):      # «Сварить суп в семь вечера» — срок назван, не терять
        raise ToolError("срок в просьбе есть — вызови ещё раз с ним в when")
    from outcome import Done
    from workspace import WorkspaceError
    text = text[0].upper() + text[1:]
    try:
        _, new = ws.list_add("Список дел", [text])
    except WorkspaceError as e:
        raise ToolError(str(e)) from None
    if not new:
        return Done(f"«{text}» уже в «Списке дел». Второй раз не добавляла — скажи это одной фразой.", cap="notes", op="exists", say=f"«{text}» уже в «Списке дел».")
    return Done(f"Записано в «Список дел», без срока: «{text}». " + ("Остальные дела из просьбы тоже запиши, потом скажи одной фразой." if many else "Скажи это одной фразой."),
                cap="notes", op="add", say=None if many else f"Записала в «Список дел»: {text[0].lower() + text[1:]}.")      # дел несколько — ход не закрываем


def t_reminder(a, ctx):
    from when import describe_repeat, human
    undated = _undated(a, ctx)
    if undated is not None:
        return undated
    when, rep, text, kind = _when(a)
    rep, text = _fix_days(a, rep, text)
    if rep and rep.get("kind") == "weekly" and rep.get("days") and when.weekday() not in rep["days"]:
        from when import next_time
        when = next_time(rep, datetime.now())              # первый раз — в ближайший подходящий день
    moved = ""
    if rep and when < datetime.now() - timedelta(minutes=1):          # «по будням в 17:30», а уже 17:43 — первый раз
        from when import next_time                                    # в следующий подходящий, а не звонок сразу (№56)
        when = next_time(rep, datetime.now())
        moved = f" Сегодня это время уже прошло — первый раз {human(when)}; так и скажи."
    elif not rep and when < datetime.now() - timedelta(minutes=1):     # это время уже прошло («на 17:00», а сейчас 17:26) —
        while when < datetime.now():                                  # ставим на ближайшее такое же время, а не в прошлое
            when += timedelta(days=1)
        moved = " Это время сегодня уже прошло — поэтому на завтра; так и скажи."
    text = _with_link(text, ctx)
    item = ctx["reminders"].add(when, text or "Напоминание", rep, kind)
    from when import guess_note
    from outcome import Done, low
    guessed = a.pop("_guessed", None)
    # фраза человеку (1.1.53, журнал хода) — из того, что правда поставлено; час без «утра/вечера» — решает модель (guess_note)
    w_, rp_, what_ = human(when), (f", {describe_repeat(rep)}" if rep else ""), item["text"]
    say = (f"{what_} — {w_}{rp_}." if what_.lower() in ("будильник", "напоминание", "таймер") else f"Напомню {w_}{rp_}: {low(what_)}.")
    if moved:
        say = "Сегодня это время уже прошло — " + (f"первый раз {w_}{rp_}: {low(what_)}." if rep else low(say))
    if item.get("exists"):                               # шаг 3 плана: такое уже стоит — так и говорим (журнал: не «поставила сейчас»)
        return Done(f"Такое напоминание уже стоит: «{item['text']}» — {human(when)} (id {item['id']}). Второе не ставлю — скажи "
                    "коротко, что оно уже стоит.", cap="dela", op="exists", say=f"Уже стоит: {low(what_)} — {w_}{rp_}.",
                    state={"id": item["id"], "at": item.get("at"), "text": item["text"], "repeat": bool(rep), "kind": kind or "reminder"})
    return Done(f"Напоминание «{item['text']}» поставлено: {human(when)}" + (f", {describe_repeat(rep)}" if rep else "") +
                f" (id {item['id']}).{moved}" + (_rings_too(ctx) if kind in (None, "", "reminder") else "") + " Подтверди коротко одной фразой."
                + guess_note({"guessed": guessed}),
                cap="dela", op="add", say=None if guessed else say,
                state={"id": item["id"], "at": item.get("at"), "text": item["text"], "repeat": bool(rep), "kind": kind or "reminder"})


def t_schedule_job(a, ctx):
    """Дело по расписанию, которое делает сам ассистент (проверить почту, прислать курс, собрать новости) и сообщает
    итог; в срок не звонит человеку, а выполняет (engine_music._run_job). Отчёт №137, 20.10: «проверяй почту и сообщай
    о важном» становилось напоминанием человеку «проверь почту» каждый час — инструмента для такого дела у модели не было."""
    from when import describe_repeat, human, parse
    task = " ".join(str(a.get("task") or "").split()).strip(" .")
    phrase = str(a.get("when") or "").strip()
    if not task or not phrase:
        raise ToolError("нужны task — что делать тебе, и when — когда, с повтором («каждый день в 9», «по будням с 9 до 18 каждый час»)")
    r = parse("напоминай " + phrase + " " + task) or parse("напоминай " + phrase)
    if not r or not r.get("repeat"):
        raise ToolError("when — с повтором: «каждый день в 9», «по будням с 9 до 18 каждый час», «каждые 2 часа»; разовое дело — "
                        "сделай сейчас или set_reminder")
    deliver = a.get("deliver") if a.get("deliver") in ("telegram", "max", "voice") else "voice"
    title = " ".join(str(a.get("title") or "").split())[:80]           # имя для людей (дело плагина: «Дача: заморозки и полив»)
    only_new = a.get("only_new") is True                               # №1388: «говори, только если новое» — свойство дела
    item = ctx["reminders"].add(r["at"], task[0].upper() + task[1:], r["repeat"], "job",
                                {"deliver": deliver, "brief": False, "title": title, "only_new": only_new})
    from when import guess_note
    return (f"Дело «{item['text']}» заведено: {describe_repeat(r['repeat'])}, первый раз {human(r['at'])} (id {item['id']}). "
            "В срок его выполнишь ты сам и сообщишь итог"
            + (" в Telegram" if deliver == "telegram" else " в Max" if deliver == "max" else " голосом")
            + (" — только если появилось новое: у проверки почты без новых писем программа промолчит сама" if only_new else "")
            + ". Подтверди одной фразой" + (" и скажи, что без нового промолчишь" if only_new else "") + "."
            + guess_note(r))


def job_short(text, n=80):
    """Короткое имя дела по расписанию для людей — из поручения модели (№557, 05.11: на «Главной» строкой ехало целиком
    «Посмотри прогноз погоды (weather) для города «Балашов» на 2 дня. Если ночью до 0° …»): первая фраза, без ссылок
    и названий инструментов в скобках («(weather)», «(web_search, read_webpage)»), не длиннее n знаков."""
    t = re.sub(r"https?://\S+", "", str(text or ""))
    t = re.sub(r"\s*\((?:[a-z][a-z0-9_]*(?:\s*[,/]\s*[a-z][a-z0-9_]*)*)\)", "", t)
    t = " ".join(t.split())
    t = re.split(r"(?<=[.!?…;])\s+(?=[А-ЯЁA-Z«\"])|\s*\n", t, maxsplit=1)[0].strip(" .;,")
    if len(t) > n:
        t = t[:n].rsplit(" ", 1)[0].rstrip(" ,;:—–-") + "…"
    return t or "Дело по расписанию"


def t_change_reminder(a, ctx):
    """Изменить напоминание (30.10, владелец: «попросил Лиру — сказала „сейчас внесу“, а ничего не изменилось»: инструмента
    правки не было). id или text — какое; when — новое время и повтор словами; new_text — новый текст."""
    from when import describe_repeat, human, next_time, parse
    import rem_move as RM
    rs = ctx["reminders"]
    hit = rs.find(a.get("id") or a.get("text") or "")
    if not hit:                                       # «звонок врачу» ↔ «Позвонить врачу» — те же слова, что понимает голосовой перенос
        c = [{"id": x["id"], "text": x.get("text") or "", "at": x.get("at"), "alarm": False} for x in rs.items if x.get("kind") != "timer"]
        k, g = RM.pick({"alarm": False, "old": [], "new": [], "words": RM.text_words(a.get("id") or a.get("text")), "rem": True, "corr": False}, c)
        if k == "maybe":                              # совпало не всё: «Позвонить в банк» — не «Позвонить маме»
            return (f"Не изменено: точно такого нет, похоже — «{g['text']}» (id {g['id']}). Спроси, его ли, — и тогда укажи id.")
        hit = [x for x in rs.items if x["id"] in ([g["id"]] if k == "one" else [y["id"] for y in g])]
    if not hit:
        return "Не нашёл такого напоминания — посмотри list_reminders и возьми id."
    if len(hit) > 1:
        return "Подходит несколько: " + "; ".join(f"{x['id']}: {x['text']}" for x in hit[:6]) + ". Укажи id."
    x, patch = hit[0], {}
    if str(a.get("new_text") or "").strip():
        patch["text"] = str(a["new_text"]).strip()[:300]
    r = None
    was = datetime.fromisoformat(str(x["at"])) if x.get("at") else datetime.now()
    if str(a.get("when") or "").strip():
        # 22.12: «на пятницу» ставило 9:00 вместо прежнего часа, «в 10» — на сегодня вместо того же дня, а повтор при новом часе
        # пропадал. Время — относительно этого напоминания (rem_move.by_when); новый повтор («по будням в 9») — как раньше
        w = RM.by_when(a["when"], {"at": was, "repeat": x.get("repeat")})
        rep = x.get("repeat")
        if w and w.get("err") == "past":
            return f"Не перенесено: {human(w['at'])} уже прошло. Спроси, на когда перенести «{x.get('text')}» (сейчас — {human(was)})."
        if w and w.get("err") == "repeat":
            return (f"Не перенесено: «{x.get('text')}» повторяется ({describe_repeat(rep)}). Спроси: поменять время или дни для всех раз "
                    "или поставить отдельное напоминание на этот день.")
        if w and "at" in w:
            patch["at"] = w["at"].replace(microsecond=0).isoformat(timespec="seconds")
        elif w and isinstance(rep, dict) and rep.get("time"):
            rep = dict(rep, time=f"{w['h']:02d}:{w['m']:02d}")
            at = was.replace(hour=w["h"], minute=w["m"], second=0, microsecond=0)
            patch.update(at=(at if at > datetime.now() else next_time(rep, datetime.now())).isoformat(timespec="seconds"), repeat=rep)
        else:
            r = parse("напомни " + str(a["when"]).strip() + " " + (patch.get("text") or x.get("text") or ""))
            if not r:
                raise ToolError("не понял время — скажи, например: «по будням, кроме пятницы, в 17:50»")
            when, rep = r["at"], r["repeat"]
            if rep and when < datetime.now() - timedelta(minutes=1):
                when = next_time(rep, datetime.now())
            patch.update(at=when.replace(microsecond=0).isoformat(timespec="seconds"), repeat=rep)
    if isinstance(a.get("only_new"), bool):
        # №1388: «не говори, если новых писем нет» про уже заведённое дело — свойство этого дела, а не новое дело
        if x.get("kind") != "job":
            return "only_new — только для дел по расписанию (schedule_job), а это напоминание человеку."
        patch["only_new"] = a["only_new"]
    if not patch:
        return "Что изменить? Нужен when (время и повтор), new_text или only_new."
    y = rs.update(x["id"], patch)
    from when import guess_note
    from outcome import Done
    gn = guess_note(r) if r else ""
    w_ = human(datetime.fromisoformat(y['at'])) + (f", {describe_repeat(y['repeat'])}" if y.get("repeat") else "")
    if set(patch) == {"only_new"}:
        quiet = "Если нового нет — промолчу." if y.get("only_new") else "Буду сообщать итог каждый раз, даже если нового нет."
        return Done(f"Изменено дело «{y['text']}»: {quiet} (id {y['id']}). Подтверди коротко.", cap="dela", op="move",
                    say=f"Хорошо: «{job_short(y['text'], 60)}» — {quiet[0].lower() + quiet[1:]}",
                    state={"id": y["id"], "only_new": bool(y.get("only_new"))})
    was_ = f", было {human(was)}" if patch.get("at") and x.get("at") else ""
    return Done(f"Изменено: «{y['text']}» — {w_}{was_} (id {y['id']}). Подтверди коротко." + gn,
                cap="dela", op="move", say=None if gn else f"Перенёс: «{y['text']}» — {w_}{was_}.",
                state={"id": y["id"], "at": y.get("at"), "text": y["text"]})


def t_list_reminders(a, ctx):
    from when import describe_repeat, human
    items = [x for x in ctx["reminders"].items if not x.get("paused")]
    turn = getattr(ctx.get("engine"), "turn", None)
    habit = getattr(turn, "habit", None) if getattr(turn, "no_habits", False) else None
    if habit is not None:                                       # ход-итог (engine_answer): привычки и дела по расписанию — не события
        items = [x for x in items if x.get("kind") not in ("job", "brief") and not habit(x.get("text"), x.get("id"))]
    if not items:
        return "Напоминаний нет."
    # №1423/1424 (пакет 11.12): модель не отличала напоминание (человеку — сказать текст) от дела по расписанию (выполняю сама) —
    # «каждое утро собирай сводку и клади в папку» правила как напоминание, и сводка не собиралась. Теперь — пометкой в строке
    return "\n".join(f"{x['id']}: {human(datetime.fromisoformat(x['at']))} — {x['text']}" +
                      (f" ({describe_repeat(x['repeat'])})" if x.get("repeat") else (" (разово)" if x.get("kind") == "job" else "")) +
                      (" · дело по расписанию: в срок выполняю сама" if x.get("kind") == "job" else
                       " · напоминание: в срок только скажу текст" if _task_like(x.get("text")) else "") for x in items)


# текст напоминания похож на поручение Лире («найти и собрать…», «проверяй почту», «присылай сводку») — а это напоминание
_TASK_TEXT = re.compile(r"(?<![а-яё])(?:найти|найди|собрать|собери|сохран\w*|подготов\w*|проверя\w*|провер(?:ь|ить)|присыла\w*|"
                        r"пришли|сообща\w*|следи|отслежива\w*|сводк\w*|дайджест\w*|отч[её]т\w*)(?![а-яё])", re.I)


def _task_like(text):
    return bool(_TASK_TEXT.search(str(text or "")))


def t_cancel_reminder(a, ctx):
    """№1312: в ответе — что именно отменено (было «Отменил.» — и модель сказала «отменила» про другое напоминание)."""
    q = a.get("id") or a.get("text") or ""
    gone = ctx["reminders"].find(q)
    if not gone or not ctx["reminders"].cancel(q):
        return "Не нашёл такого напоминания."
    from outcome import Done
    return Done("Отменено: " + "; ".join(f"«{x.get('text') or ''}» ({str(x.get('at') or '')[:16].replace('T', ' ')})" for x in gone[:3])
                + ". Скажи человеку, что именно отменено.", cap="dela", op="cancel",
                say="Отменил: " + ", ".join(f"«{x.get('text') or ''}»" for x in gone[:3]) + ".",
                state={"gone": [x.get("id") for x in gone[:3]]})


def _items_arg(v):
    if isinstance(v, (list, tuple)):
        return [str(x).strip() for x in v if str(x or "").strip()][:12]
    return [x.strip() for x in re.split(r"\s*[;\n]\s*", str(v or "")) if x.strip()][:12]


MARK_ASK_RX = re.compile(r"(?i)\?\s*$|^\s*(?:что|какие|какой|сколько|когда|где|есть ли|расскажи|покажи|напомни,? что)\b")


MARK_DONE_RX = re.compile(r"(?i)сдела[лн]|готово|выполн|отмет|закр[ыо]|\b[а-яё]{3,}(?:л|ла|ли)\b")


# дело впереди: фраза начинается или кончается неопределённой формой («Кошку покормить», «Пить воду») и ни слова о том, что сделано
_INF = r"(?!(?:кровать|скатерть|часть|память|девять|десять|пять|шесть|мать|есть|ночь|дочь|речь|помощь|опять|вспять)(?![а-яё]))[а-яё]+(?:ать|ять|ить|еть|уть|ыть|оть|сть|зть|сти|йти|дти|чь)(?:ся|сь)?"
AHEAD_RX = re.compile(rf"(?i)^\W*(?:не\s+)?{_INF}(?![а-яё])|(?<![а-яё]){_INF}\W*$")
AHEAD_NOT_RX = re.compile(r"(?i)вычеркн|зачеркн|заверш|засч|галочк|плюсик|зач[её]т|удалось|смог|успел|прочь|✅|✔|☑|сдела[лн]|готов|выполн|отмет|закр[ыо]|[—–-]\s*вс[её]\W*$|"
                          r"(?<![а-яё])[а-яё]{3,}(?:л|ла|ли|ена|ено|ены|ана|ано|аны|ита|ито|иты|ыта|ыто|ыты)(?![а-яё])")


def t_mark_done(a, ctx):
    """Отметить дела сделанными (done.py): подходящее разовое напоминание на сегодня закрывается, повторяющееся остаётся."""
    import done as D
    dn = ctx.get("done")
    if dn is None:
        raise ToolError("журнал дел недоступен")
    items = _items_arg(a.get("items") or a.get("text"))
    if not items:
        raise ToolError("не понял, какое дело отметить — спроси коротко")
    eng = ctx.get("engine")
    if a.get("undo"):
        today, gone = list(reversed(dn.stats()["items"])), []
        for t in items:
            w = D.stems(t)
            x = next((i for i in today if i not in gone and any(s in w for s in D.stems(i["title"]))), None) \
                or (next((i for i in today if i not in gone), None) if len(items) == 1 else None)
            if x:
                dn.undo(x["id"])
                gone.append(x)
        if eng is not None and gone:
            eng.emit("done", **dn.public())
        from outcome import Done
        return (Done(f"Отметка снята: {', '.join('«' + x['title'] + '»' for x in gone)}. Сегодня сделано {dn.stats()['today']}.",
                     cap="dela", op="undone", say=f"Снял отметку: {', '.join('«' + x['title'] + '»' for x in gone)}.",
                     state={"today": dn.stats()["today"]})
                if gone else "Среди сегодняшних отметок такого нет.")
    # экзамен 1.0.5 (plan_today): «Что у нас по плану?» — модель «закрыла» «Полить цветы» и сказала, что дел нет. Отмечать —
    # только когда человек сам сказал, что сделал; вопрос без «сделал/готово/отметь» и без глагола в прошедшем — не отметка
    said = ""
    try:
        said = str((ctx.get("turn_text") or (lambda: ""))() or "")
    except Exception:  # noqa: BLE001
        said = ""
    if said and MARK_ASK_RX.search(said) and not MARK_DONE_RX.search(said):
        raise ToolError("человек спрашивает о делах, а не говорит, что сделал, — ничего не отмечено. Просто ответь, что "
                        "впереди (list_reminders / план дня), без отметок")
    # экзамен 24.12 (rep_cat): «Кошку покормить.» — отметила сделанным. Одно неопределённое действие — дело впереди, а не сделанное
    if said and len(said.split()) <= 6 and AHEAD_RX.search(said) and not AHEAD_NOT_RX.search(said):
        raise ToolError("это дело ещё впереди — ничего не отмечено. Одной короткой фразой спроси, когда напомнить")
    rem = ctx.get("reminders")
    closed, lst = [], []
    for t in items:
        m = D.reminder_match(t, list(rem.items) if rem is not None else [], ahead=True)
        if m:
            if not m.get("repeat"):
                rem.remove(m["id"])
                closed.append(m.get("text") or "")
            else:
                rem.done_round(m["id"])
            lst.append({"title": m.get("text") or t, "rid": m["id"]})
        else:
            lst.append({"title": t})
    r = dn.add(lst, "pc")
    if eng is not None:
        eng.emit("done", **dn.public(), added=[x["title"] for x in r["items"]])   # №1437: без значков и рубежей
    from outcome import Done
    return Done(D.say(r, closed), cap="dela", op="done", say=D.said(r),
                state={"today": (r.get("stats") or {}).get("today"), "closed": closed})


def t_done_report(a, ctx):
    import done as D
    dn = ctx.get("done")
    if dn is None:
        raise ToolError("журнал дел недоступен")
    try:
        days = int(float(a.get("days") or 1))
    except (TypeError, ValueError):
        days = 1
    turn = getattr(ctx.get("engine"), "turn", None)
    habit = getattr(turn, "habit", None) if getattr(turn, "no_habits", False) else None
    return D.report(dn, days, skip=habit)                      # ход-итог — без отметок у привычек


# ---------- «Дела» одним действием (план 06.12, этап 1, шаг 3 — docs/CORE2.md) ----------
# Эксперт «дела» видел 9 узких действий (поставить, список, отменить, изменить, отметить, итог, календарь, дело по
# расписанию, more_tools) и выбирал между похожими: «перенеси» — change или cancel+set, «что у меня завтра» — список или
# календарь. «Дела» — одно действие: что сделать (op) и о чём; в ответе — что сделано и как дела выглядят ТЕПЕРЬ
# (ближайшие), чтобы модель говорила по состоянию мира, а не по памяти. Внутри — те же функции, что и раньше (одно место
# правды); переключатель llm.dela (стенд), по умолчанию — как было.
DELA_OPS = ("add", "move", "cancel", "done", "list")


def dela_state(ctx, n=3):
    """Ближайшие дела после действия: «Теперь впереди: сегодня в 14:30 — …; завтра в 9:00 — …» или «Впереди дел нет.»"""
    from when import human
    rs = ctx.get("reminders")
    items = [x for x in (list(rs.items) if rs is not None else []) if not x.get("paused") and x.get("kind") != "job"]
    def at(x):
        try:
            return datetime.fromisoformat(x["at"])
        except (KeyError, TypeError, ValueError):
            return datetime.max
    items = sorted((x for x in items if at(x) >= datetime.now() - timedelta(minutes=1)), key=at)[:n]
    if not items:
        return "Впереди дел нет."
    return "Теперь впереди: " + "; ".join(f"{human(at(x))} — {x.get('text') or 'напоминание'}" for x in items) + "."


def t_dela(a, ctx):
    """«Дела» без хода (вызов без хода): та же таблица op -> узкое, что в ходе (domains.LOWER), и состояние после."""
    import domains
    out = domains.run_big("dela", a or {}, ctx)
    if out is None:
        raise ToolError("op — что сделать: add (поставить), move (перенести или изменить), cancel (отменить), done (отметить "
                        "сделанным), list (показать)")
    return out
