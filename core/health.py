"""«Здоровье» и жалобы: как программа живёт у людей и что им мешает (сервер — cloud.php, вкладка «Здоровье»).

Пульс (/pulse): через ~2,5 минуты после запуска и раз в 6 часов — случайный номер установки (report.dev), версия,
система, железо, где думает (local | server | cloud | dewiar | none — без адресов и ключей), запуски (за сколько
секунд слух готов, когда загрузилось всё, пик нагрузки процессора на старте, первый ли запуск), счётчики ответов и
неудачных запросов к модели, сбои по подписям (ERROR в журнале и ошибки модели). Ни разговоров, ни файлов, ни ключей.
Выключается настройкой report.pulse. Что не ушло (нет связи) — копится в STATE_DIR/health.json.

Жалоба (кнопка «Сообщить о проблеме» в виджете и студии, или голосом «сообщи об ошибке: …»): слова человека, снимок
экрана (по желанию — снимается до открытия студии, виден перед отправкой), подпись для «Помощников проекта»
(report.who) и отчёт как у «Отправить отчёт». Номер и секрет жалобы — в STATE_DIR/complaints.json: раз в 6 часов
программа спрашивает /report/status и, когда разработчик ответил или исправил, говорит человеку спасибо."""
import base64
import io
import json
import os
import platform
import re
import secrets
import threading
import time

from engine_base import STATE_DIR, VERSION, log, mask_personal
from llm_base import brain_kind  # noqa: F401 — прежнее имя health.brain_kind на месте

PULSE_EVERY = 6 * 3600
# «сообщи об ошибке: …», «передай разработчику, что …», «пожалуйся разработчику: …», «отправь жалобу …»
BUG_RX = re.compile(r"^(?:(?:сообщи|передай|напиши|отправь|скажи)\s+(?:разработчик\w*\s+)?(?:об?\s+)?(?:ошибк\w*|проблем\w*|баг\w*|сбо\w*)"
                    r"|отправь\s+жалобу(?:\s+разработчик\w*)?|пожалуйся(?:\s+разработчик\w*)?|(?:передай|скажи|напиши)\s+разработчик\w*)"
                    r"(?:\s*[:,.—-]\s*|\s+)?(?:что\s+)?(.*)$", re.I | re.S)


# Жалоба оборвалась на паузе (отчёт №90, 19.10: «передай разработчику приложения что» — распознавание закончило фразу
# на вдохе, и «приложения что» ушло разработчику; человек: «меня до конца дослушай»). Хвост — служебное слово или
# суть короче двух слов — не отправляем, а переспрашиваем и следующую фразу дописываем к началу.
BUG_LEAD = re.compile(r"^(?:разработчик\w*\s*[,:—-]?\s*)?(?:(?:этого\s+|этой\s+)?(?:приложени\w*|программ\w*|dewiar\w*|девиар\w*|деви\s+ар\w*|лиры|ассистент\w*)\s*[,:]?\s*)?(?:что\s+|о\s+том,?\s+что\s+)?", re.I)
BUG_TAIL = {"что", "чтобы", "и", "а", "но", "или", "в", "во", "на", "про", "о", "об", "у", "с", "со", "к", "ко", "по", "за",
            "для", "из", "от", "до", "когда", "если", "потому", "как", "где", "это", "вот", "ну", "типа", "не", "очень",
            "приложения", "программы", "мне", "меня", "там", "тут", "так"}


KB_BUCKETS = (8, 16, 24, 40, 9999)


def _med(v):
    v = sorted(v)
    return round(v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2, 2)


def bug_split(t):
    """№1164 (28.11): «да что за ерунда? сообщи о проблеме разработчикам» уходило модели — просьба не в начале фразы.
    Просьба последним предложением -> (начало, совпадение BUG_RX) | None."""
    m = BUG_RX.match(t)
    if m:
        return "", m
    parts = re.split(r"(?<=[.!?…])\s+", t.strip())
    if 1 < len(parts) <= 4:
        m = BUG_RX.match(parts[-1])
        if m:
            return " ".join(parts[:-1]).strip(), m
    return None


def bug_note(raw):
    """-> (суть жалобы, оборвалась ли). «приложения что» → ("", True); «радио молчит» → ("радио молчит", False)."""
    s = (raw or "").strip().strip(" .,:;—-")
    s = BUG_LEAD.sub("", s, count=1).strip(" .,:;—-")
    words = re.findall(r"[\w-]+", s.lower().replace("ё", "е"))
    if len(s) < 4 or not words:
        return "", True
    if words[-1] in BUG_TAIL:
        return (s if len(words) > 2 else ""), True
    return s, False


def _proc_start():
    """Когда запустился процесс (секунды эпохи): psutil, иначе /proc (Linux), иначе — сейчас."""
    try:
        import psutil
        return psutil.Process().create_time()
    except Exception:  # noqa: BLE001
        pass
    try:
        ticks = os.sysconf("SC_CLK_TCK")
        start = int(open("/proc/self/stat").read().rsplit(")", 1)[1].split()[19]) / ticks
        btime = next(int(ln.split()[1]) for ln in open("/proc/stat") if ln.startswith("btime"))
        return btime + start
    except Exception:  # noqa: BLE001
        return time.time()


def _boot_launch():
    """Запуск вместе с системой: флаг от интерфейса (--autostart → DEWIAR_AUTOSTART, Windows и Mac запускают ядро сами) или
    ядро стартовало в первые 3 минуты после включения (Linux — служба systemd при входе)."""
    if os.environ.get("DEWIAR_AUTOSTART") == "1":
        return True
    try:
        if os.name == "nt":
            import ctypes
            f = ctypes.WinDLL("kernel32").GetTickCount64
            f.restype = ctypes.c_ulonglong
            up = f() / 1000.0
        else:
            up = float(open("/proc/uptime", encoding="ascii").read().split()[0])
    except Exception:  # noqa: BLE001
        return False
    return up < 180


def _cpu_total():
    """(занято, всего) тиков процессора всей машины — для доли нагрузки между двумя замерами; нет данных — None."""
    try:
        import psutil
        t = psutil.cpu_times()
        busy = sum(getattr(t, f, 0.0) for f in ("user", "nice", "system", "irq", "softirq", "steal"))
        return busy, busy + t.idle + getattr(t, "iowait", 0.0)
    except Exception:  # noqa: BLE001
        pass
    try:
        v = [int(x) for x in open("/proc/stat").readline().split()[1:]]
        idle = v[3] + (v[4] if len(v) > 4 else 0)
        return sum(v) - idle, sum(v)
    except Exception:  # noqa: BLE001
        return None


WHY_RX = (("timeout", r"не ответил вовремя|timed? ?out|таймаут"), ("connect", r"подключ|connect|resolve|сеть|network|refused|нет интернета"),
          ("context", r"окна контекста|context"), ("busy", r"много людей|занят|429|503|busy"), ("balance", r"заряд|талер|402|quota"),
          ("key", r"ключ|401|403|forbidden"), ("rejected", r"отклонил|400|422|413"), ("server", r"\b5\d\d\b|недоступн"))


def why_kind(err):
    """Почему не ответила модель — одним словом для «Здоровья» (пакет 20.10: «запросов в сеть неудачных 10,7 %» — а каких?)."""
    t = str(err).lower()
    return next((k for k, rx in WHY_RX if re.search(rx, t)), "other")


def clean_text(s, n=300):
    """Текст сбоя без личного: домашняя папка, адреса, ключи — заменены."""
    s = str(s)
    home = os.path.expanduser("~")
    if home and home != "~":
        s = s.replace(home, "~")
    s = re.sub(r"(Bearer\s+)[\w.-]+", r"\1***", s)
    s = re.sub(r"\bdw-[a-z0-9-]{6,}", "dw-***", s, flags=re.I)
    s = re.sub(r"(://[^/\s:@]+:)[^@\s/]+@", r"\1***@", s)
    s = re.sub(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b", "<почта>", s)
    s = re.sub(r"\b(?!127\.0\.0\.1\b)\d{1,3}(?:\.\d{1,3}){3}\b", "<ip>", s)      # адреса машин — нет; «этот компьютер» — пусть видно
    return s.strip()[:n]


def complaint_watch(c, now=None):
    """Спрашивать ли сайт об этой жалобе (29.10, владелец: «не будет ли так, что мы забыли ответить, а вопрос висит вечно и
    лишние запросы?»): без секрета или старше 60 дней — нет; ответили по существу («исправлено», «не ошибка» или «прочитана»
    со словами ответа) — ещё неделю (вдруг допишем), потом нет; остальное — да."""
    if not c.get("s"):
        return False
    age = (now or time.time()) - c.get("ts", 0)
    if age > 60 * 86400:
        return False
    answered = c.get("status") in ("fixed", "no") or (c.get("status") == "seen" and c.get("reply"))
    return not answered or age < 7 * 86400


def complaints_every(lst, base=600.0, now=None):
    """Как часто спрашивать об ответах -> секунды или 0 (быстро не спрашиваем — хватит пульса раз в 6 часов): есть жалоба без
    ответа моложе 2 дней — раз в base (10 мин), моложе 14 дней — раз в час; старше — только с пульсом; старше 60 — никогда."""
    now = now or time.time()
    waiting = [now - c.get("ts", 0) for c in lst if complaint_watch(c, now) and not (c.get("status") in ("fixed", "no") or c.get("reply"))]
    if not waiting:
        return 0
    young = min(waiting)
    return base if young < 2 * 86400 else 3600.0 if young < 14 * 86400 else 0


BUG_MAX = 5                     # №546 (04.11: «нельзя отправить несколько снимков, а если можно — вижу только один»)


def _bug_list(obj):
    """Снимки к жалобе, которую сейчас пишут: свежие (до 30 минут), не больше BUG_MAX."""
    lst = [b for b in (getattr(obj, "_bugs", None) or []) if time.time() - b["ts"] < 1800]
    obj._bugs = lst[-BUG_MAX:]
    return obj._bugs


def _bug_pub(lst):
    return [{"id": b["id"], "preview": b["preview"]} for b in lst]


# «Рентген дороги» (1.0.70): дорога до dewiar.pro из России, Беларуси и других стран разная (ТСПУ, №977). Страна — только
# двухбуквенный код, из настроек системы (Windows — «Страна или регион»; Linux и Mac — часовой пояс), не по адресу.
_TZ_CC = {"Europe/Minsk": "BY", "Europe/Kiev": "UA", "Europe/Kyiv": "UA", "Asia/Almaty": "KZ", "Asia/Qostanay": "KZ",
          "Asia/Aqtobe": "KZ", "Asia/Aqtau": "KZ", "Asia/Atyrau": "KZ", "Asia/Oral": "KZ", "Asia/Qyzylorda": "KZ",
          "Asia/Tashkent": "UZ", "Asia/Samarkand": "UZ", "Asia/Bishkek": "KG", "Asia/Tbilisi": "GE", "Asia/Yerevan": "AM",
          "Asia/Baku": "AZ", "Europe/Chisinau": "MD", "Asia/Dushanbe": "TJ", "Asia/Ashgabat": "TM", "Europe/Riga": "LV",
          "Europe/Vilnius": "LT", "Europe/Tallinn": "EE", "Asia/Jerusalem": "IL", "Europe/Berlin": "DE", "America/New_York": "US"}
_TZ_RU = re.compile(r"^(Europe/(Moscow|Kaliningrad|Samara|Volgograd|Saratov|Ulyanovsk|Astrakhan|Kirov)|Asia/(Yekaterinburg|Omsk|"
                    r"Novosibirsk|Barnaul|Tomsk|Novokuznetsk|Krasnoyarsk|Irkutsk|Chita|Yakutsk|Khandyga|Vladivostok|Ust-Nera|"
                    r"Magadan|Sakhalin|Srednekolymsk|Kamchatka|Anadyr))$")
_CC = [None]


def device_country():
    """Двухбуквенный код страны этого компьютера или "" (не знаем) — один раз за запуск."""
    if _CC[0] is not None:
        return _CC[0]
    cc = ""
    try:
        if os.name == "nt":
            import ctypes
            k = ctypes.windll.kernel32
            gid = k.GetUserGeoID(16)                                    # GEOCLASS_NATION
            buf = ctypes.create_unicode_buffer(8)
            if gid != -1 and k.GetGeoInfoW(gid, 4, buf, 8, 0):          # GEO_ISO2
                cc = buf.value
        else:
            tz = os.environ.get("TZ") or ""
            if not tz:
                try:
                    tz = os.path.realpath("/etc/localtime").split("zoneinfo/", 1)[1]
                except (IndexError, OSError):
                    tz = ""
            tz = tz.lstrip(":")
            cc = "RU" if _TZ_RU.match(tz) else _TZ_CC.get(tz, "")
    except Exception:  # noqa: BLE001
        cc = ""
    _CC[0] = cc.upper() if re.fullmatch(r"[A-Za-z]{2}", cc or "") else ""
    return _CC[0]


class HealthMixin:
    _health_lock = None

    # ---------- учёт ----------

    def health_begin(self):
        """Из start(): запомнить начало, следить за нагрузкой процессора первые 2 минуты, запустить пульс и проверку жалоб."""
        self._health_lock = threading.Lock()
        self._h = self._health_load()
        self._h_t0 = _proc_start()
        # первый запуск после обновления — отдельно: новые файлы (сотни МБ) проверяет антивирус, Python заново собирает
        # байткод — такой запуск медленный не из-за программы (пакет 20.10: «0.38.90 — 37 с», а это были обновления)
        upd = False
        try:
            lv = STATE_DIR / "last_version"
            prev = lv.read_text(encoding="utf-8").strip() if lv.exists() else ""
            upd = bool(prev) and prev != VERSION
            if prev != VERSION:
                lv.write_text(VERSION, encoding="utf-8")
        except OSError:
            pass
        # auto — запуск вместе с системой (--autostart, 20.11): такие дни в воронке — не «открыл и молчит»
        self._h_start = {"ts": int(time.time()), "first": (self.s.get("ui", "intro") or "") == "", "v": VERSION, "upd": upd,
                         "auto": _boot_launch()}
        self._h_marks = {}
        took = getattr(getattr(self, "updater", None), "took", None)
        if took:                                         # №1270: обновление Windows — от «Обновить» до запуска новой версии
            self.health_lag("upd", took)
        if self.wav_input and not os.environ.get("DEWIAR_PULSE_URL"):
            return                                       # прогон по wav-файлу — не пульс человека
        threading.Thread(target=self._cpu_watch, name="health-cpu", daemon=True).start()
        threading.Thread(target=self._pulse_loop, name="pulse", daemon=True).start()
        threading.Thread(target=self._complaints_loop, name="complaints", daemon=True).start()

    def health_mark(self, stage):
        """Этап запуска: «ready» — слух работает (можно звать по имени), «full» — загрузилось всё (GigaAM, голос)."""
        if getattr(self, "_h_marks", None) is None or stage in self._h_marks:
            return
        sec = round(time.time() - self._h_t0, 1)
        self._h_marks[stage] = sec
        log.info("⏱ Запуск: %s за %.1f с", {"ready": "слух готов", "full": "всё загружено"}.get(stage, stage), sec)
        self._start_done()

    def _cpu_watch(self):
        """Пик нагрузки процессора всей машины (окна по 5 с) первые 2 минуты после запуска."""
        peak, prev = 0, _cpu_total()
        end = time.monotonic() + float(os.environ.get("DEWIAR_CPU_WATCH", "120"))
        while prev and time.monotonic() < end and not self.stopping.wait(5.0):
            cur = _cpu_total()
            if cur and cur[1] > prev[1]:
                peak = max(peak, round(100 * (cur[0] - prev[0]) / (cur[1] - prev[1])))
            prev = cur
        self._h_marks["cpu"] = peak
        self._start_done()

    def _start_done(self):
        """Запуск записан, когда есть и «слух готов» (или 10 минут прошло), и пик процессора."""
        m = self._h_marks
        if "saved" in m or "cpu" not in m or ("ready" not in m and time.time() - self._h_t0 < 600):
            return
        m["saved"] = True
        st = dict(self._h_start, ready_s=m.get("ready", 0.0), full_s=m.get("full", 0.0), cpu=m.get("cpu", 0))
        with self._health_lock:
            self._h["starts"] = (self._h.get("starts") or [])[-9:] + [st]
            self._health_save()

    # «Первая минута» компьютера (20.11; воронка: 221 за неделю закрыли в первые 10 минут, ни о чём не спросив, — а что они
    # успели увидеть, не знали). Как у телефона (04-health.js fsMark): события первого запуска — секунды от старта, вид
    # приветствия; без текстов. Окно — 10 минут первого запуска; закрыли раньше первого пульса — пульс уходит при выходе.
    FIRST_KEYS = ("greet", "tries", "try", "ask", "answer", "fail", "nudge", "mic_no", "quit")

    def first_mark(self, e, kind=""):
        st = getattr(self, "_h_start", None)
        if self._health_lock is None or not st or not st.get("first") or e not in self.FIRST_KEYS:
            return
        sec = int(time.time() - st["ts"])
        if sec > 600:
            return
        with self._health_lock:
            f = self._h.setdefault("first", {})
            if e not in f:
                f[e] = sec
                if kind and re.fullmatch(r"[a-z]{2,10}", kind):
                    f["kind"] = kind
                self._health_save()

    def health_quit(self):
        """Выход из программы: в первые 10 минут первого запуска — «закрыли» и пульс сразу (иначе такой запуск не виден)."""
        st = getattr(self, "_h_start", None)
        if not st or not st.get("first") or time.time() - st["ts"] > 600 or self._health_lock is None:
            return
        self.first_mark("quit")
        if getattr(self, "_pulse_sent", False):
            return
        t = threading.Thread(target=self.pulse_send, name="pulse-quit", daemon=True)
        t.start()
        t.join(timeout=4)                                # выход не ждёт дольше: нет связи — так нет

    DAY_MISS_KEEP = 7 * 86400

    def day_miss(self, kind, ask, said=""):
        """«Ум Лиры», шаг 3 — сначала замер: промах хода (promise — пообещала и не сделала, fake_call — написала вызов
        текстом, task — не запустила задачу, refusal — «нет доступа», не попробовав, correction — человек поправил) — в пульс
        (miss_<kind>) и в журнал промахов STATE_DIR/misses.jsonl (7 дней; просьба и сказанное — по 160 знаков). Из него ночью
        будут «Уроки дня»; сейчас — сколько их и каких."""
        self.health_count("miss_" + str(kind))
        if kind in ("promise", "fake_call"):                  # и по мозгу, что отвечал (у заглушек проверок — нет счётчика)
            try:
                self._qual_miss(3 if kind == "promise" else 4)
            except AttributeError:
                pass
        try:
            import json as _json
            from pathlib import Path
            f = Path(STATE_DIR) / "misses.jsonl"
            now = time.time()
            rows = []
            if f.exists():
                for ln in f.read_text(encoding="utf-8").splitlines()[-400:]:
                    try:
                        r = _json.loads(ln)
                    except ValueError:
                        continue
                    if now - float(r.get("t") or 0) < self.DAY_MISS_KEEP:
                        rows.append(ln)
            rows.append(_json.dumps({"t": int(now), "kind": kind, "ask": str(ask or "")[:160], "said": str(said or "")[:160]},
                                    ensure_ascii=False))
            f.write_text("\n".join(rows) + "\n", encoding="utf-8")
        except Exception:  # noqa: BLE001
            log.debug("журнал промахов", exc_info=True)

    def health_count(self, what, n=1):
        """Счётчик для пульса: turns — ответы, net_ok / net_fail — удачные и неудачные запросы к модели, rude / refused —
        грубость к помощнику и его отказы (boundaries.py; только числа)."""
        if self._health_lock is None:
            return
        with self._health_lock:
            self._h[what] = int(self._h.get(what, 0)) + n
        if what == "turns" and hasattr(self, "first_mark"):
            self.first_mark("answer")

    def health_lag(self, kind, sec):
        """Идея №507 (02.12): «задача с телефона доходит до компьютера за десятки минут, а иногда часы» — сначала мерим:
        сколько секунд от «поручила на телефоне» до «компьютер взял» (task — задачи и печать). Только числа, до 40 за пульс."""
        if self._health_lock is None:
            return
        with self._health_lock:
            v = self._h.setdefault("lag", {}).setdefault(str(kind)[:12], [])
            if len(v) < 40:
                v.append(round(max(0.0, float(sec)), 1))

    @staticmethod
    def _qual_kind(rec):
        """«Где думает» для замера по мозгам: dewiar_main, local, cloud… (как в qual_note)."""
        kind = str(((rec or {}).get("model") or {}).get("kind") or "?")[:12]
        srv = str(((rec or {}).get("model") or {}).get("srv") or "")
        return f"{kind}_{srv}"[:24] if srv else kind

    def _qual_miss(self, i):
        """План «Качество», шаг 4 (03.12): «пообещала и не сделала» (i=3) и «вызов текстом» (i=4) — по мозгам, в тот же
        счётчик qual, что и ходы: в пакете 40,8 и 33,6 на 100 — общей цифрой, а у кого из мозгов — не видно."""
        if self._health_lock is None:
            return
        try:
            from xray import current
            kind = self._qual_kind(current() or {})
            with self._health_lock:
                v = self._h.setdefault("qual", {}).setdefault(kind, [0, 0, 0, 0, 0])
                v.extend([0] * (5 - len(v)))
                v[i] += 1
        except Exception:  # noqa: BLE001
            log.debug("промах по мозгам", exc_info=True)

    def qual_note(self, rec):
        """Шаг 4 плана «Качество» (21.11): качество ответа модели по «где думает» — ходов, сколько поправили проверки ответа
        («✋»: сказала, что сделала, а нет; пообещала; выдумала…), сколько вышли пустыми. Из рентгена хода (xray.on_finish).
        Только числа: {kind: [ходов, поправлено, пусто]}."""
        try:
            if (rec.get("route") or {}).get("kind") != "model" or rec.get("cancelled") or self._health_lock is None:
                return
            kind = self._qual_kind(rec)                # облако Dewiar: кто ответил — основной, лёгкий, сервер «Мощностей» (21.11)
            ans = (rec.get("answer") or {}).get("text") or ""
            with self._health_lock:
                q = self._h.setdefault("qual", {})
                v = q.setdefault(kind, [0, 0, 0, 0, 0])
                v[0] += 1
                v[1] += 1 if rec.get("checks") else 0
                v[2] += 0 if ans.strip() else 1
        except Exception:  # noqa: BLE001
            log.debug("качество по мозгам", exc_info=True)

    def dom_note(self, rec):
        """План 06.12 «Лира умная и надёжная», шаг 1 — замер «куда вопрос» (domains.py): ходы модели — сколько с действиями,
        сколько уложились в одно направление, угадали ли его слова вопроса (и первым ли), сколько действий предложено и вызвано;
        ходы без действий — сколько действий было предложено зря. Только числа: {n, one, hit, top, off, use, t0, off0, by}."""
        try:
            if (rec.get("route") or {}).get("kind") != "model" or rec.get("cancelled") or self._health_lock is None:
                return
            import domains
            offered = list(((rec.get("prompt") or {}).get("tools")) or [])
            called = [a.get("name") for a in rec.get("acts") or [] if a.get("name")]
            m = domains.measure(rec.get("q") or "", offered, called)
            with self._health_lock:
                d = self._h.setdefault("dom", {})
                if not m["dom"]:
                    d["t0"] = int(d.get("t0", 0)) + 1
                    d["off0"] = int(d.get("off0", 0)) + m["off"]
                    return
                for k in ("one", "hit", "top"):
                    d[k] = int(d.get(k, 0)) + (1 if m[k] else 0)
                d["n"] = int(d.get("n", 0)) + 1
                d["off"] = int(d.get("off", 0)) + m["off"]
                d["use"] = int(d.get("use", 0)) + m["use"]
                by = d.setdefault("by", {})
                for x in m["dom"]:
                    v = by.setdefault(x[:16], [0, 0])
                    v[0] += 1
                    v[1] += 0 if x in m["pred"] else 1       # вызвали, а слова вопроса это направление не угадали
        except Exception:  # noqa: BLE001
            log.debug("куда вопрос", exc_info=True)

    def health_cache(self, u, prof=None):
        """«Голос без пауз» (04.11): запрос к модели — сколько токенов в подсказке и сколько сервер взял из кэша начала
        запроса (llm.last_usage). Для пульса — суммы: n — запросов с подсчётом, k — из них сервер сказал про кэш, ptok и
        cached — токены (по k), by — то же по «где думает». Только числа."""
        if self._health_lock is None or not u or not u.get("prompt"):
            return
        kind = brain_kind(prof) if prof else "?"
        with self._health_lock:
            pc = self._h.setdefault("pcache", {})
            pc["n"] = int(pc.get("n", 0)) + 1
            pc["ptok_all"] = int(pc.get("ptok_all", 0)) + int(u["prompt"])
            if u.get("cached") is not None:
                pc["k"] = int(pc.get("k", 0)) + 1
                pc["ptok"] = int(pc.get("ptok", 0)) + int(u["prompt"])
                pc["cached"] = int(pc.get("cached", 0)) + int(u["cached"])
                b = pc.setdefault("by", {}).setdefault(kind, [0, 0, 0])
                b[0] += 1
                b[1] += int(u["prompt"])
                b[2] += int(u["cached"])
            parts = getattr(self, "_pparts", None)              # из чего подсказка (prompt_parts) — один раз на ход
            if isinstance(parts, dict):
                self._pparts = None
                pp = pc.setdefault("parts", {})
                pp["n"] = int(pp.get("n", 0)) + 1
                for k in ("sys", "tools", "prof", "hist", "ask"):
                    pp[k] = int(pp.get(k, 0)) + int(parts.get(k) or 0)

    def health_use(self, what, n=1):
        """«Чем пользуются» (0.67): сколько раз за день собирали «Совет ИИ», отвечал «Бот персонажа»… — только числа, чтобы
        решать, что развивать дальше (владелец 29.10: «бот на сервере — когда будут цифры»)."""
        if self._health_lock is None:
            return
        with self._health_lock:
            u = self._h.setdefault("uses", {})
            u[what] = int(u.get(what, 0)) + n

    def _uses(self):
        """Счётчики с прошлого пульса и состояние: бот подключён и включён, есть ли свои тексты в «Пишу»."""
        with self._health_lock:
            u = dict(self._h.get("uses") or {})
        try:
            pb = getattr(self, "pbot", None)
            if pb is not None and pb.connected():
                u["pbot_on"] = 1 if pb.opt("on") else 0
        except Exception:  # noqa: BLE001
            pass
        try:
            w = getattr(self, "writing", None)
            if w is not None and w.d.get("files"):
                u["writing"] = 1
        except Exception:  # noqa: BLE001
            pass
        return u

    def health_why(self, prof, err):
        """Сбой ответа модели — в разбивку «где думает : почему» (dewiar:timeout, local:connect…), только числа."""
        if self._health_lock is None:
            return
        k = f"{brain_kind(prof)}:{why_kind(err)}"
        if hasattr(self, "first_mark"):
            self.first_mark("fail")
        with self._health_lock:
            w = self._h.setdefault("net_why", {})
            if k in w or len(w) < 40:
                w[k] = int(w.get(k, 0)) + 1

    def health_problem(self, text, kind="error"):
        """Сбой в пульс: одна подпись (числа и пути — одинаковые) — один счётчик. И в журнал сбоев (incident) —
        с временем, для ночного разбора."""
        if self._health_lock is None:
            return
        text = clean_text(text)
        self.incident(kind, text)
        sig = re.sub(r"\d+", "#", re.sub(r"(?:[A-Za-z]:)?[\\/][^\s:;,]+", "PATH", text))[:160]
        with self._health_lock:
            pr = self._h.setdefault("problems", {})
            if sig not in pr and len(pr) >= 30:
                return
            p = pr.setdefault(sig, {"text": text, "n": 0})
            p["n"] += 1
            p["text"] = text
            self._h["errors"] = int(self._h.get("errors", 0)) + 1

    def incident(self, kind, text):
        """Журнал сбоев STATE_DIR/incidents.jsonl: {ts, kind, text, v} — строка на сбой, без разговоров и файлов
        (text уже прошёл clean_text). Больше 512 КБ — старая половина отрезается. Читает night.py."""
        rec = json.dumps({"ts": int(time.time()), "kind": kind, "text": clean_text(text, 300), "v": VERSION}, ensure_ascii=False)
        f = STATE_DIR / "incidents.jsonl"
        try:
            with self._health_lock or threading.Lock():
                with open(f, "a", encoding="utf-8") as fh:
                    fh.write(rec + "\n")
                if f.stat().st_size > 512 * 1024:
                    lines = f.read_text(encoding="utf-8").splitlines()
                    f.write_text("\n".join(lines[len(lines) // 2:]) + "\n", encoding="utf-8")
        except OSError:
            pass

    def incidents(self, since=0):
        """Сбои из журнала новее since (секунды эпохи)."""
        out = []
        try:
            for ln in (STATE_DIR / "incidents.jsonl").read_text(encoding="utf-8").splitlines():
                try:
                    r = json.loads(ln)
                except ValueError:
                    continue
                if r.get("ts", 0) > since:
                    out.append(r)
        except OSError:
            pass
        return out

    def _health_load(self):
        try:
            return json.loads((STATE_DIR / "health.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _health_save(self):
        try:
            (STATE_DIR / "health.json").write_text(json.dumps(self._h, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    # ---------- пульс ----------

    def health_dev(self):
        """Случайный номер этой установки (не имя компьютера) — чтобы сервер считал устройства, а не людей."""
        dev = self.s.get("report", "dev") or ""
        if not re.match(r"^[a-z]{2}-[a-z0-9]{8,40}$", dev):
            dev = ("sv-" if getattr(self, "server", False) else "pc-") + secrets.token_hex(8)
            self.s.update({"report": {"dev": dev}})
        return dev

    def _cloud_base(self):
        from cloud import DEFAULT_URL, base_of
        return (os.environ.get("DEWIAR_REPORT_URL") or base_of(self.s.get("cloud", "url") or DEFAULT_URL)).split("?", 1)[0]

    def pulse_payload(self):
        from device import cores, ram_gb
        from engine_base import OS_NAME
        with self._health_lock:
            h = json.loads(json.dumps(self._h))
        try:
            hw = {"cores": cores(), "ram_gb": round(ram_gb(), 1), "arch": platform.machine()}
        except Exception:  # noqa: BLE001
            hw = {}
        return {"dev": self.health_dev(), "app": "server" if getattr(self, "server", False) else "desktop", "version": VERSION,
                "os": f"{OS_NAME} {platform.machine()}", "hw": hw, "brain": brain_kind(self.s.active_llm()),
                "uptime_h": round((time.time() - self._h_t0) / 3600, 1), "starts": h.get("starts") or [],
                "turns": h.get("turns", 0), "net_ok": h.get("net_ok", 0), "net_fail": h.get("net_fail", 0), "errors": h.get("errors", 0),
                "rude": h.get("rude", 0), "refused": h.get("refused", 0), "net_why": h.get("net_why") or {},
                "problems": [{"sig": k, "text": mask_personal(v["text"]), "n": v["n"]} for k, v in (h.get("problems") or {}).items()],
                "lat": self._lat_summary(), "uses": self._uses(), "pcache": h.get("pcache") or {}, "first": h.get("first") or {},
                "misses": {k[5:]: v for k, v in h.items() if k.startswith("miss_") and isinstance(v, int)},   # «Ум Лиры», шаг 3: замер
                "qual": h.get("qual") or {},                     # «Качество», шаг 4: по «где думает» [ходов, поправлено, пусто]
                "dom": h.get("dom") or {},                       # 06.12: «куда вопрос» — замер направлений (dom_note)
                "lag": h.get("lag") or {}}                       # №507: секунды от телефона до компьютера (health_lag)

    def _lat_how(self):
        """Чем думает ассистент — для разбивки задержки голоса (dewiar, local, cloud…)."""
        try:
            return brain_kind(self.s.active_llm())
        except Exception:  # noqa: BLE001
            return ""

    def _lat_summary(self):
        """«Голос без пауз»: медианы задержек с прошлого пульса (latency.py) и итог по «где думает»."""
        lat = getattr(self, "lat", None)
        if lat is None or not lat.samples:
            return {}
        from latency import Latency
        xs = list(lat.samples)
        out = Latency.summary(xs)
        by = {}
        for x in xs:
            by.setdefault(x.get("how") or "?", []).append(x["total"])
        out["by"] = {k: [len(v), Latency.summary([{"total": t} for t in v])["total"][0]] for k, v in list(by.items())[:6]}
        # 21.11 (пакет: первая строка потока 5,3 с при «первом слове модели» у сайта 1,2 с — но в это число входят и своя
        # модель, и ключ сервиса): путь до сервера — по «где думает», чтобы облако Dewiar было видно отдельно
        net = {}
        for x in xs:
            if "line" in x:
                net.setdefault(x.get("how") or "?", []).append(x)
        if net:
            out["net_by"] = {k: [len(v), Latency.summary([{"total": 0, "hdr": y.get("hdr", 0), "line": y["line"]} for y in v]).get("hdr"),
                                 Latency.summary([{"total": 0, "line": y["line"]} for y in v]).get("line"),
                                 Latency.summary([{"total": 0, "sent": y["sent"]} for y in v if "sent" in y]).get("sent")]
                             for k, v in list(net.items())[:6]}
        # 1.0.93: облако Dewiar — заголовки ответа по размеру запроса (сжатого, КБ): ступенька после ~16 КБ — это сеть
        # по пути (ТСПУ), а не сайт; тогда лечится тем, что запрос короче, а не сервером
        kb = {}
        for x in xs:
            if x.get("how") == "dewiar" and "hdr" in x and x.get("kb"):
                b = next(str(u) for u in KB_BUCKETS if float(x["kb"]) <= u)
                kb.setdefault(b, []).append(x["hdr"])
        if kb:
            out["kb_by"] = {b: [len(v), _med(v)] for b, v in kb.items()}
        # 30.11: облако Dewiar — заголовки ответа делим на «внутри PHP» (сайт сказал X-Dewiar-Php) и всё остальное: сеть,
        # входной nginx, очередь PHP-FPM. Без поправки на часы: оба отрезка меряет одна сторона
        # 06.12 (голос): живое соединение (llm._pooled) — заголовки, когда соединение уже было открыто, и когда открывали новое
        dw = [x for x in xs if x.get("how") == "dewiar" and "hdr" in x and "sent" in x]
        ru_ = [x["hdr"] for x in dw if "conn" not in x]
        if ru_:
            fr_ = [x["hdr"] for x in dw if "conn" in x]
            out["reuse"] = [len(ru_), _med(ru_), len(fr_), _med(fr_) if fr_ else 0]
        ed = [x for x in xs if x.get("how") == "dewiar" and "hdr" in x and "php" in x]
        if ed:
            out["edge"] = [len(ed), _med([max(0.0, x["hdr"] - x["php"]) for x in ed]), _med([x["php"] for x in ed])]
            st = [x for x in ed if "srd" in x and "sup" in x]   # №512: из чего «внутри PHP» — чтение, подготовка, модель
            if st:
                out["edge"] += [len(st), _med([x["srd"] for x in st]), _med([x.get("spr", 0) for x in st]), _med([x["sup"] for x in st])]
        cl = [x for x in xs if x.get("how") == "dewiar" and x.get("kb")]
        if cl:                                           # 1.0.94: сколько запросов ушло «только новым»
            out["pre"] = [sum(1 for x in cl if x.get("pre") in ("use", "part")), len(cl)]   # 1.1.3: «part» — дослали 1–2 новых куска
        import llm
        fl = list(llm.FLOW)
        if fl:                                           # 29.12: ответов от 200 знаков, из них пришли одним куском (< 0,3 с на весь ответ)
            out["flow"] = [len(fl), sum(1 for n_, s_ in fl if s_ < 0.3), _med([s_ for n_, s_ in fl])]
            llm.FLOW.clear()
        out["cc"] = device_country()                     # «Рентген дороги» (1.0.70): дорога — по странам
        out["_n"] = len(xs)
        return out

    def pulse_send(self):
        """Отправить пульс; ушёл — счётчики с нуля. -> True, если сервер принял."""
        import egress
        if self.s.get("report", "pulse") is False or egress.local_only():   # стоп-кран — пульс ждёт
            return False
        import httpx
        body = self.pulse_payload()
        try:
            r = httpx.post(os.environ.get("DEWIAR_PULSE_URL") or self._cloud_base() + "?p=/pulse", json=body, timeout=20)
            if r.status_code >= 400:
                log.info("💓 Пульс не принят: %s", r.status_code)
                return False
        except httpx.HTTPError as e:
            log.info("💓 Пульс не ушёл: %s", e)
            return False
        with self._health_lock:                          # вычесть отправленное (пока шёл запрос, могло прибавиться)
            for k in ("turns", "net_ok", "net_fail", "errors", "rude", "refused"):
                self._h[k] = max(0, int(self._h.get(k, 0)) - int(body.get(k, 0)))
            for k, v in (body.get("misses") or {}).items():   # промахи не вычитались: каждый пульс слал их заново (пакет 27.12: «почта — 286,9 на 100»)
                if "miss_" + k in self._h:
                    self._h["miss_" + k] = max(0, int(self._h["miss_" + k]) - int(v))
                    if not self._h["miss_" + k]:
                        del self._h["miss_" + k]
            w = self._h.get("net_why") or {}
            for k, n in body["net_why"].items():
                if k in w:
                    w[k] = int(w[k]) - int(n)
                    if w[k] <= 0:
                        del w[k]
            sent = {p["sig"]: p["n"] for p in body["problems"]}
            pr = self._h.get("problems") or {}
            for sig, n in sent.items():
                if sig in pr:
                    pr[sig]["n"] -= n
                    if pr[sig]["n"] <= 0:
                        del pr[sig]
            q = self._h.get("qual") or {}
            for kind, v in (body.get("qual") or {}).items():           # качество по мозгам — вычесть отправленное
                if kind in q:
                    q[kind] = [max(0, int(q[kind][i]) - int(v[i])) for i in range(3)]
                    if not q[kind][0]:
                        del q[kind]
            dm, sent_dm = self._h.get("dom") or {}, body.get("dom") or {}
            for k in ("n", "one", "hit", "top", "off", "use", "t0", "off0"):   # «куда вопрос» — вычесть отправленное
                if k in dm:
                    dm[k] = max(0, int(dm[k]) - int(sent_dm.get(k, 0)))
            for k, v in (sent_dm.get("by") or {}).items():
                if k in (dm.get("by") or {}):
                    dm["by"][k] = [max(0, int(dm["by"][k][i]) - int(v[i])) for i in range(2)]
                    if not dm["by"][k][0]:
                        del dm["by"][k]
            lg = self._h.get("lag") or {}
            for kind, v in (body.get("lag") or {}).items():            # задержки доставки — убрать отправленные
                if kind in lg:
                    lg[kind] = lg[kind][len(v):]
                    if not lg[kind]:
                        del lg[kind]
            self._h["starts"] = (self._h.get("starts") or [])[len(body["starts"]):]
            st = getattr(self, "_h_start", None) or {}
            if body.get("first") and time.time() - st.get("ts", 0) > 600:
                self._h.pop("first", None)            # «Первая минута» досчитана и ушла — дальше не нужна
            pc, sent_pc = self._h.get("pcache") or {}, body.get("pcache") or {}
            for k in ("n", "k", "ptok_all", "ptok", "cached"):     # кэш подсказки: вычесть отправленное
                if k in pc:
                    pc[k] = max(0, int(pc[k]) - int(sent_pc.get(k, 0)))
            for kind, v in (sent_pc.get("by") or {}).items():
                b = (pc.get("by") or {}).get(kind)
                if b:
                    pc["by"][kind] = [max(0, int(b[i]) - int(v[i])) for i in range(3)]
                    if not pc["by"][kind][0]:
                        del pc["by"][kind]
            sp, pp = sent_pc.get("parts") or {}, pc.get("parts")
            if isinstance(pp, dict):                              # из чего подсказка — тоже вычесть отправленное
                for k in ("n", "sys", "tools", "prof", "hist", "ask"):
                    pp[k] = max(0, int(pp.get(k, 0)) - int(sp.get(k, 0)))
                if not pp.get("n"):
                    pc.pop("parts", None)
            if pc and not pc.get("n"):
                self._h.pop("pcache", None)
            u = self._h.get("uses") or {}
            for k, n in (body.get("uses") or {}).items():
                if k in u and k not in ("pbot_on", "writing"):
                    u[k] = int(u[k]) - int(n)
                    if u[k] <= 0:
                        del u[k]
            self._health_save()
        lat = getattr(self, "lat", None)
        if lat is not None and (body.get("lat") or {}).get("_n"):
            with lat._lock:                              # отправленные ходы — забыть
                lat.samples = lat.samples[int(body["lat"]["_n"]):]
        self._pulse_sent = True
        log.info("💓 Пульс отправлен: запусков %d, ответов %d, сбоев %d", len(body["starts"]), body["turns"], len(body["problems"]))
        return True

    def _pulse_loop(self):
        """Поток pulse: первый — через 2,5 минуты (запуск уже измерен), дальше раз в 6 часов; там же — ответы на жалобы."""
        wait = float(os.environ.get("DEWIAR_PULSE_WAIT", "150"))
        while not self.stopping.wait(wait):
            try:
                self.pulse_send()
            except Exception as e:  # noqa: BLE001
                log.info("💓 пульс: %s", e)
            try:
                self.complaints_check()
            except Exception as e:  # noqa: BLE001
                log.info("🐞 ответы на жалобы: %s", e)
            wait = float(os.environ.get("DEWIAR_PULSE_EVERY", PULSE_EVERY))

    # ---------- жалобы ----------

    def _bug_cmd(self, text, via=None):
        """Голосом или сообщением: «сообщи об ошибке: радио не включается» — жалоба без снимка экрана (журнал — да).
        Сказали только «сообщи об ошибке» — переспросить и следующую фразу (40 с) считать жалобой. -> True, если это было оно."""
        t = text.strip()
        m0 = re.match(r"^([\w-]+)\s*,\s*(.+)$", t, re.S)          # написали с обращением: «Лира, сообщи об ошибке…»
        if m0:
            try:
                names = {str(p.get("name", "")).lower() for p in self.personas.all()}
            except Exception:  # noqa: BLE001
                names = set()
            if m0.group(1).lower() in names:
                t = m0.group(2).strip()
        wait = getattr(self, "_bug_wait", 0)
        if wait and time.monotonic() - wait < 40:
            self._bug_wait = 0
            if re.fullmatch(r"(?i)\s*(отмена|отмени|не надо|ничего|передумал\w*|забудь)\W*", t):
                self._say_quick("Хорошо, не отправляю.", text, via)
                return True
            ctx, self._bug_ctx = getattr(self, "_bug_ctx", ""), ""
            if ctx and re.fullmatch(r"(?i)\s*(да|ага|угу|давай|передай|отправь|конечно|да,?\s*(?:передай|отправь|это)|yes|yeah|sure|ok|okay)\W*", t):
                note = ctx                                # «да» — жалоба о разговоре выше (№1164: «сообщи о проблеме разработчикам»)
            else:
                note = (getattr(self, "_bug_prefix", "") + " " + t).strip()
            self._bug_prefix = ""
        else:
            sp = bug_split(t)
            if not sp:
                return False
            pre, m = sp
            note, cut = bug_note(m.group(1))
            rest = re.sub(r"(?i)^разработчик\w*", "", m.group(1).strip(" .,:;—-!?")).strip(" .,:;—-!?")
            ctx = self._bug_context() if cut and not rest else ""
            if pre and not note and not ctx:
                note, cut = bug_note(pre)
            if cut:
                self._bug_wait, self._bug_prefix = time.monotonic(), note
                self._bug_ctx = ((pre + " ") if pre else "") + "Проблема в разговоре выше, последние вопросы: " + ctx if ctx else ""

                def listen():
                    self.follow_up_until = time.monotonic() + 15
                    self.set_state("listening")
                ask = "Слушаю — договорите, что передать разработчику." if note else \
                    "Передать разработчику то, что сейчас было в разговоре? Скажите «да» — или расскажите, что случилось." if ctx else \
                    "Что случилось? Расскажите одной-двумя фразами — передам разработчику."
                self._say_quick(ask, text, via, then=None if via else listen)
                return True

        def send():
            try:
                r = self.complaint_send(note, self.s.get("report", "who") or "", shot=False, via="сообщением" if via else "голосом")
                msg = f"Передал разработчику — жалоба №{r['id']}. Когда ответят или исправят, скажу. Спасибо, что помогаете!"
            except Exception as e:  # noqa: BLE001
                msg = f"Не получилось отправить: {e}. Можно в студии: «О программе» → «Сообщить о проблеме»."
            self._say_quick(msg, text, via)
        threading.Thread(target=send, name="complaint", daemon=True).start()
        return True

    def _bug_context(self):
        """Последние вопросы человека, если разговор шёл в последние 10 минут (подробности — в «Рентгене» отчёта)."""
        conv = getattr(self, "conv", None)
        if time.time() - float(getattr(conv, "last", 0) or 0) > 600:
            return ""
        asks = [str(x.get("content") or "") for x in getattr(self, "history", None) or []
                if isinstance(x, dict) and x.get("role") == "user" and isinstance(x.get("content"), str)][-2:]
        return "; ".join("«" + " ".join(a.split("\n\nВложения:")[0].split())[:160] + "»" for a in asks if a.strip())

    def bug_shot_drop(self, sid):
        """Убрать один снимок из жалобы (× на превью). -> {"shots": [...]}."""
        self._bugs = [b for b in _bug_list(self) if b["id"] != sid]
        return {"shots": _bug_pub(self._bugs)}

    def bug_shot(self, image=None, add=False):
        """Снимок экрана для жалобы — до того, как откроется студия (виден человеку перед отправкой, можно не прикладывать).
        image — своя картинка (data:-адрес): вставили из буфера (Ctrl+V) или перетащили в форму (№139, 20.10: «нельзя
        скриншот из буфера к отчёту приложить»). add — из формы жалобы: снимок добавляется к уже приложенным (до 5, №546);
        без add (кнопка жалобы в виджете) — новая жалоба, прежние снимки забываются.
        -> {"ok", "preview": data:-адрес уменьшенной копии, "shots": [{id, preview}]} или {"ok": False, "error"}."""
        if add and len(_bug_list(self)) >= BUG_MAX:
            return {"ok": False, "error": f"не больше {BUG_MAX} снимков к одной жалобе — уберите лишний (×)",
                    "shots": _bug_pub(_bug_list(self))}
        from eyes import EyesError, capture_screen
        from tools import desktop_env
        from PIL import Image, UnidentifiedImageError
        if image:
            try:
                raw = base64.b64decode(str(image).split(",", 1)[-1], validate=False)
                if len(raw) > 25 * 1024 * 1024:
                    return {"ok": False, "error": "картинка больше 25 МБ"}
                Image.open(io.BytesIO(raw)).verify()
            except (ValueError, UnidentifiedImageError, OSError):
                return {"ok": False, "error": "это не картинка"}
        else:
            try:
                raw = capture_screen(desktop_env())
            except (EyesError, OSError) as e:
                if not add:
                    self._bug, self._bugs = None, []
                    # жучок виджета: студия откроется после — пусть форма скажет, почему снимка нет (Mac без «Записи
                    # экрана», 06.12 №1361: «жук не работает, скриншот не делается»)
                    self._bug_err = (time.time(), str(e))
                    self.emit("bug_shot", error=str(e))     # студия уже открыта — скажет сразу
                return {"ok": False, "error": str(e), "shots": _bug_pub(_bug_list(self))}
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        im.thumbnail((1600, 1600))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=80, optimize=True)
        small = im.copy()
        small.thumbnail((960, 960))                  # №387 (28.10): «сильно сжимаются скриншоты» — превью чётче; уходит полный (1600)
        sb = io.BytesIO()
        small.save(sb, "JPEG", quality=84)
        prev = "data:image/jpeg;base64," + base64.b64encode(sb.getvalue()).decode()
        b = {"id": f"{time.time():.6f}", "ts": time.time(), "jpeg": buf.getvalue(), "preview": prev, "seen": False}
        self._bugs = (_bug_list(self) if add else []) + [b]
        self._bug_err = None
        self._bug = self._bugs[0]
        shots = _bug_pub(self._bugs)
        self.emit("bug_shot", preview=prev, shots=shots)
        return {"ok": True, "preview": prev, "shots": shots}

    def bug_state(self):
        """Студия при открытии: свежий (до 5 минут) снимок для жалобы, ещё не показанный, — {preview} или {}."""
        lst = _bug_list(self)
        b = lst[0] if lst else None
        err = getattr(self, "_bug_err", None)
        if not b and err and time.time() - err[0] < 300:
            self._bug_err = None
            return {"error": err[1]}
        if not b or time.time() - b["ts"] > 300 or b["seen"]:
            return {}
        b["seen"] = True
        return {"preview": b["preview"], "shots": _bug_pub(lst)}

    def complaint_send(self, note, who="", shot=True, via="кнопкой", talk=True):
        """Жалоба разработчику: слова человека (обязательно), снимок экрана (если снят и shot), подпись для «Помощников»,
        отчёт с журналом. -> {"id"}; ошибка — ValueError с понятным текстом."""
        note = (note or "").strip()
        if len(note) < 3:
            raise ValueError("напишите хотя бы пару слов — что пошло не так")
        who = re.sub(r"[<>\"]", "", (who or "").strip())[:40]
        self.s.update({"report": {"who": who}})
        jpegs = [b["jpeg"] for b in _bug_list(self)] if shot else []
        r = self.report_send(note, shot=jpegs or None, who=who, summary=f"жалоба ({via})", talk=talk)
        self._bug, self._bugs = None, []
        self._complaints_add({"id": r["id"], "s": r.get("secret", ""), "note": note[:2000], "ts": int(time.time()), "status": "new",
                              "reply": "", "fixed": "", "shot": bool(jpegs), "shots": len(jpegs)})
        log.info("🐞 Жалоба №%s отправлена (%s)%s", r["id"], via,
                 "" if not jpegs else " со снимком" if len(jpegs) == 1 else f" со снимками ({len(jpegs)})")
        return {"id": r["id"], "shot": bool(jpegs), "shots": len(jpegs)}

    def _complaints(self):
        try:
            return json.loads((STATE_DIR / "complaints.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []

    def _complaints_add(self, c):
        lst = [x for x in self._complaints() if time.time() - x.get("ts", 0) < 180 * 86400][-49:] + [c]
        self._complaints_save(lst)

    @staticmethod
    def _complaints_save(lst):
        try:
            (STATE_DIR / "complaints.json").write_text(json.dumps(lst, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    def complaints_view(self, fresh=False):
        """Для студии: мои жалобы (новые сверху) и помощники проекта (с сервера, раз в час)."""
        th = getattr(self, "_thanks_list", None)          # не «_thanks»: так называется ответ на «спасибо» (engine_answer)
        if fresh or not th or time.time() - th[0] > 3600:
            try:
                import httpx
                r = httpx.get(self._cloud_base() + "?p=/thanks", timeout=10)
                self._thanks_list = th = (time.time(), (r.json() or {}).get("people") or [])
            except Exception:  # noqa: BLE001
                th = th or (0, [])
        mine = self._complaints()
        return {"mine": [{k: v for k, v in c.items() if k != "s"} for c in reversed(mine)], "thanks": th[1],
                "unread": sum(1 for c in mine if c.get("unread")),
                "who": self.s.get("report", "who") or "", "pulse": self.s.get("report", "pulse") is not False}

    def complaints_check(self):
        """Спросить, что с жалобами (ещё не закрытыми или за последний месяц); ответили — сказать спасибо уведомлением."""
        lst = self._complaints()
        ask = [c for c in lst if complaint_watch(c)]
        if not ask:
            return []
        import httpx
        r = httpx.post(self._cloud_base() + "?p=/report/status", json={"items": [{"id": c["id"], "s": c["s"]} for c in ask]}, timeout=15)
        got = {int(x["id"]): x for x in (r.json() or {}).get("items") or []}
        news = []
        for c in lst:
            x = got.get(int(c["id"]))
            if not x:
                continue
            changed = x["status"] != c.get("status") or x.get("reply", "") != c.get("reply", "")
            c.update(status=x["status"], reply=x.get("reply", ""), fixed=x.get("fixed", ""), reward=x.get("reward", 0))
            if changed and x["status"] in ("work", "fixed", "no") or (changed and x.get("reply")):
                c["unread"] = True                       # строка «Ответ разработчика» в виджете — пока не посмотрели
                news.append(c)
        self._complaints_save(lst)
        for c in news:
            title, text = self.complaint_message(c)
            # 29.10, владелец: «чтобы тот, кому пришёл ответ, получал пуш и чувствовал, что ему ответили»: уведомление
            # системы и Telegram, строка в виджете (держится, пока не посмотрели) и голосом — коротко
            self.push(title, text)
            self.emit("dev_reply", id=c["id"], title=title, text=text, unread=sum(1 for x in lst if x.get("unread")))
            # 24.10 (владелец: «присылал жалобы и ни разу не получил ответ»): всплывающее окно легко пропустить — ответ ещё и
            # в «Чат» студии, с пометкой «ответ разработчика»; там он останется
            try:
                if getattr(self, "chatlog", None) is not None:
                    item = self.chatlog.add("assistant", f"{title}. {text}", who=self.s.get("persona"), via="dev")
                    if item:
                        self.bridge.broadcast({"type": "chat", "item": item})
            except Exception as e:  # noqa: BLE001
                log.info("🐞 ответ на жалобу в чат: %s", e)
        if news:
            self.emit("complaints", **self.complaints_view())
            c = news[-1]
            try:
                self.announce(f"Вам ответил разработчик Dewiar — на жалобу номер {c['id']}." + (" " + c["reply"].strip()[:240] if c.get("reply") else "")
                              + (" Подробности — в студии, «О программе»." if len(news) == 1 else f" И ещё ответов: {len(news) - 1}. Всё — в студии, «О программе»."))
            except Exception as e:  # noqa: BLE001
                log.info("🐞 ответ вслух: %s", e)
        return news

    def complaints_seen(self):
        """Посмотрели ответы (студия «О программе» или нажали строку в виджете) — строка уходит."""
        lst = self._complaints()
        if any(c.get("unread") for c in lst):
            for c in lst:
                c.pop("unread", None)
            self._complaints_save(lst)
            self.emit("dev_reply", unread=0)
        return True

    def _complaints_loop(self):
        """Ответы на жалобы — раз в 10 минут, пока есть жалобы без ответа (раньше — только с пульсом, раз в 6 часов: ответ
        приходил, когда человек уже забыл). Нет открытых жалоб — проверять нечего, сервер не дёргаем."""
        base = float(os.environ.get("DEWIAR_COMPLAINTS_EVERY") or 600)
        last = 0.0
        while not self.stopping.wait(base):
            try:
                every = complaints_every(self._complaints(), base)
                if every and time.monotonic() - last >= every - 5:
                    last = time.monotonic()
                    self.complaints_check()
            except Exception as e:  # noqa: BLE001
                log.info("🐞 ответы на жалобы: %s", e)

    @staticmethod
    def complaint_message(c):
        """Заголовок и текст уведомления об ответе на жалобу."""
        what = f"«{c.get('note', '')[:60]}»"
        reply = (" " + c["reply"].strip()) if c.get("reply") else ""
        reward = f" В благодарность — {c['reward']:g} тал. на ваш ключ." if c.get("reward") else ""
        if c["status"] == "fixed":
            return (f"Ваша жалоба №{c['id']} исправлена",
                    f"{what} — исправлено{(' в версии ' + c['fixed']) if c.get('fixed') else ''}.{reply}{reward} "
                    "Спасибо, что помогаете делать Dewiar лучше!")
        if c["status"] == "work":
            return f"Жалоба №{c['id']} — в работе", f"{what}: разработчик подтвердил и чинит.{reply}{reward} Спасибо!"
        if c["status"] == "no":
            return f"Ответ на жалобу №{c['id']}", f"{what}.{reply or ' Разработчик не нашёл тут ошибки.'} Спасибо, что написали!"
        return f"Ответ на жалобу №{c['id']}", f"{what}.{reply}"
