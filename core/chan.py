"""«Канал Лиры» (1.1.26; владелец 02.12: «нам ничто не мешает перейти на сокеты… должно быть всё эффективно»).

Одно лёгкое соединение WebSocket компьютера со службой dewiar-relay сайта (wss://<сайт>/dwrapp/relay/chan). Сайт будит
по нему, когда для компьютера что-то появилось: сообщение общему боту Telegram (тема 'tg'), задача или дело с телефона
(тема 'sync'). Будильник без данных — «загляни»; забираем своё обычным запросом, как раньше, только сразу. Пока канал на
связи, частые опросы не нужны: бот спрашивает сайт раз в минуту (на всякий случай), а не раз в 2–10 с.

Темы выдаёт сайт (tg.php в ответе getUpdates, cloud.php в ответе /sync) — HMAC на его секрете; кто тему не получил, тот её
не знает. Нет службы (свой сайт без неё, старый сервер) или соединение рвётся — опросы как раньше, повтор через 30 с … 10 мин.

    ch = chan.get("https://dewiar.pro/dwrapp/cloud.php?p=")    # один канал на сайт
    ch.want("tg", topic, on_wake)                               # on_wake(from) — в потоке канала, быстро
    ch.live()                                                   # на связи — можно спрашивать реже
"""
import logging
import os
import threading
import time
from urllib.parse import urlsplit

log = logging.getLogger("dewiar.chan")

_CH = {}
_LOCK = threading.Lock()
BACKOFF = (30, 60, 120, 300, 600)


def relay_url(site_url):
    """Адрес канала на том же сайте: https://host/dwrapp/… -> wss://host/dwrapp/relay/chan ("" — не http(s)).
    DEWIAR_CHAN_URL — другой адрес (проверки: ретранслятор на своём порту)."""
    if os.environ.get("DEWIAR_CHAN_URL"):
        return os.environ["DEWIAR_CHAN_URL"]
    try:
        import net                                    # сайт переехал (where.txt) — канал на новом адресе
        u = urlsplit(net.moved_url(site_url or ""))
    except ValueError:
        return ""
    if u.scheme not in ("http", "https") or not u.hostname:
        return ""
    path = u.path or "/"
    i = path.find("/dwrapp/")
    base = path[:i] + "/dwrapp" if i >= 0 else ""
    return ("wss" if u.scheme == "https" else "ws") + "://" + u.netloc + base + "/relay/chan"


def get(site_url):
    """Канал сайта (один на адрес). None — адрес не годится или канал выключен (DEWIAR_NO_CHAN — проверки)."""
    url = relay_url(site_url)
    if not url or os.environ.get("DEWIAR_NO_CHAN"):
        return None
    with _LOCK:
        ch = _CH.get(url)
        if ch is None:
            ch = _CH[url] = Channel(url)
        return ch


def any_live():
    """Хоть один канал на связи (для пульса и пакета)."""
    return any(c.live() for c in list(_CH.values()))


class Channel:
    def __init__(self, url):
        self.url = url
        self.subs = {}                  # имя -> (тема, обработчик)
        self.ws = None
        self.ok_at = 0.0                # когда соединение поздоровалось (0 — не на связи)
        self.fails = 0
        self.why = ""
        self.woke = 0
        self.changed = threading.Event()
        self.stop_ev = threading.Event()
        self.thread = None

    # --- подписки
    def want(self, name, topic, cb):
        """Подписаться (или обновить тему). Тема та же — ничего не делаем; новая — переподключиться."""
        topic = str(topic or "").strip().lower()
        if len(topic) != 40 or not all(ch in "0123456789abcdef" for ch in topic):
            return
        old = self.subs.get(name)
        self.subs[name] = (topic, cb)
        if old is None or old[0] != topic:
            self.changed.set()
            self._kick()
        self._start()

    def drop(self, name):
        if self.subs.pop(name, None) is not None:
            self.changed.set()
            self._kick()

    def live(self):
        return self.ws is not None and self.ok_at > 0

    def status(self):
        return {"live": self.live(), "since": int(time.time() - (time.monotonic() - self.ok_at)) if self.live() else 0,
                "why": self.why, "woke": self.woke, "topics": len(self.subs)}

    # --- поток
    def _start(self):
        if self.thread is None or not self.thread.is_alive():
            self.thread = threading.Thread(target=self._run, name="chan", daemon=True)
            self.thread.start()

    def _kick(self):
        ws = self.ws
        if ws is not None:
            try:
                ws.close()                                   # recv в потоке канала проснётся с ошибкой — переподключение
            except Exception:  # noqa: BLE001
                pass

    def _ctx(self):
        import ssl
        try:
            import certifi
            return ssl.create_default_context(cafile=certifi.where())
        except Exception:  # noqa: BLE001
            return None

    def _run(self):
        import wsmini
        while not self.stop_ev.is_set():
            try:
                import egress
                if egress.local_only():                      # стоп-кран «Ничего не уходит в интернет»
                    self.why = "на паузе"
                    self.stop_ev.wait(30)
                    continue
            except Exception:  # noqa: BLE001
                pass
            if not self.subs:
                self.changed.wait(60)
                self.changed.clear()
                continue
            self.changed.clear()
            topics = sorted({t for t, _ in self.subs.values()})
            try:
                from version import VERSION
            except Exception:  # noqa: BLE001
                VERSION = "?"
            try:
                ws = wsmini.Client(self.url, {"X-Chan": ",".join(topics), "User-Agent": "Dewiar-PC/" + VERSION + " chan"},
                                   timeout=10, ctx=self._ctx())
                hello = (ws.recv(15) or {}).get("hello") or {}
                if not hello.get("ok"):
                    ws.close()
                    raise wsmini.WSError(hello.get("error") or "ретранслятор не принял канал")
            except wsmini.WSError as e:
                self._fail(str(e))
                continue
            self.ws, self.ok_at, self.fails, self.why = ws, time.monotonic(), 0, ""
            log.info("📡 Канал Лиры на связи (%s, тем: %d) — сайт будит сам, частые опросы не нужны", urlsplit(self.url).hostname, len(topics))
            try:
                while not self.stop_ev.is_set() and not self.changed.is_set():
                    m = ws.recv(30)
                    if not m:
                        continue
                    if m.get("bye"):
                        raise wsmini.WSError(str(m["bye"]))
                    if "wake" in m:
                        self._wake(str(m.get("wake") or ""), str(m.get("from") or ""))
            except wsmini.WSError as e:
                if not self.changed.is_set() and not self.stop_ev.is_set():
                    log.info("📡 Канал Лиры: связь прервалась (%s) — пока опросами", e)
                    self.why = str(e)[:100]
            finally:
                self.ws, self.ok_at = None, 0.0
                try:
                    ws.close()
                except Exception:  # noqa: BLE001
                    pass
            if not self.changed.is_set():
                self.stop_ev.wait(3)                         # обрыв — переподключиться не сразу, но быстро

    def _fail(self, why):
        self.why = str(why)[:100]
        wait = BACKOFF[min(self.fails, len(BACKOFF) - 1)]
        self.fails += 1
        (log.info if self.fails <= 2 else log.debug)("📡 Канал Лиры недоступен (%s) — опросами, снова через %d с", why, wait)
        self.changed.wait(wait)                              # новая тема — пробуем сразу

    def _wake(self, topic, frm):
        for name, (t, cb) in list(self.subs.items()):
            if t != topic:
                continue
            self.woke += 1
            try:
                cb(frm)
            except Exception:  # noqa: BLE001
                log.debug("канал: будильник %s", name, exc_info=True)

    def stop(self):
        self.stop_ev.set()
        self._kick()
