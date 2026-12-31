"""Локальный WebSocket 127.0.0.1:8765 между ядром и интерфейсом.

Протокол — JSON:
  клиент → {"cmd": "hello", "token": "..."}      (первым сообщением, иначе разрыв)
  клиент → {"id": 7, "cmd": "persona_set", "args": {...}}
  ядро   → {"type": "hello", "data": ...}                 (ответ на верный токен — затем обычный обмен)
  ядро   → {"type": "reply", "id": 7, "ok": true, "data": ...}   или  {"ok": false, "error": "…"}
  ядро   → {"type": "state"|"level"|"heard"|"answer"|...}   (рассылка всем)

Токен обязателен: к 127.0.0.1 может подключиться любая программа или страница в браузере на этом компьютере,
а команды ядра управляют компьютером. Страница звонка «Близким» в браузере (ui/call.html) получает свой временный токен
(allow): ей доступны только команды и события звонка. Команды выполняются в пуле потоков (handler), рассылка — broadcast()
из любого потока. Ответ на «ping» — без пула, чтобы показать, чем ядро занято, даже когда пул забит.
"""

import asyncio
import hmac
import json
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

log = logging.getLogger("dewiar.bridge")


def _probe_noise(rec):
    """Окно проверяет, живо ли ядро, простым подключением к порту (ui/app.py core_alive) и сразу закрывает его —
    websockets пишет на это ERROR «opening handshake failed» (19.10: 22 «сбоя» за ночь в отчётах). Это не сбой:
    такие записи не пропускаем; и обычный HTTP-запрос на порт (InvalidUpgrade — открыли адрес в браузере). Остальные
    ошибки рукопожатия остаются."""
    if rec.getMessage() != "opening handshake failed" or not rec.exc_info:
        return True
    e = rec.exc_info[1]
    chain = [e, getattr(e, "__cause__", None), getattr(e, "__context__", None)]
    return not any(type(x).__name__ in ("InvalidMessage", "InvalidUpgrade", "EOFError", "ConnectionResetError", "IncompleteReadError") for x in chain if x)


logging.getLogger("websockets.server").addFilter(_probe_noise)

# Размер одного сообщения из интерфейса (файлы и картинки — base64 внутри JSON). №473/№474 (01.11): «нет связи с
# ядром — вопрос вернул в поле»: человек приложил к вопросу выгрузку переписки — несколько файлов, вместе больше
# прежнего предела 16 МБ; websockets на такое молча рвёт связь (код 1009), окно видит «нет связи», ядро — ничего.
# Теперь связь рвётся только на совсем огромном (MSG_HARD), а всё, что больше MSG_MAX, получает ответ-отказ словами —
# связь остаётся, вопрос возвращается в поле с понятной причиной.
MSG_MAX = 96 * 1024 * 1024
MSG_HARD = 256 * 1024 * 1024
_ID_RX = re.compile(r'"id"\s*:\s*(\d+)')


def too_big(raw):
    """Сообщение больше MSG_MAX -> ответ-отказ (с id вызова, если он в начале — так шлёт ui/assets/dewiar.js) или None."""
    n = len(raw)
    if n <= MSG_MAX:
        return None
    head = raw[:200].decode("utf-8", "replace") if isinstance(raw, (bytes, bytearray)) else raw[:200]
    m = _ID_RX.search(head)
    return {"type": "reply", "id": int(m.group(1)) if m else None, "ok": False,
            "error": f"вложения слишком большие для одного сообщения ({n // 1048576} МБ, можно до {MSG_MAX // 1048576} МБ) — "
                     "приложите меньше файлов за раз или положите их в папку ассистента и попросите прочитать оттуда"}



def page_json(obj):
    """JSON для окна. Python пишет Infinity и NaN, а страница на них падает целиком («Unexpected token 'I'», №1629) — такие числа уходят пустыми."""
    try:
        return json.dumps(obj, ensure_ascii=False, allow_nan=False)
    except ValueError:
        def clean(x):
            if isinstance(x, float):
                return x if x == x and abs(x) != float("inf") else None
            if isinstance(x, dict):
                return {k: clean(v) for k, v in x.items()}
            return [clean(v) for v in x] if isinstance(x, (list, tuple)) else x
        return json.dumps(clean(obj), ensure_ascii=False)


MEND_AGAIN = 5                         # связь внутри компьютера не восстановилась — ещё раз через столько секунд


class Bridge:
    def __init__(self, token, host="127.0.0.1", port=8765):
        self.token, self.host, self.port = token, host, port
        self.clients = set()
        self.seen = False          # окно хоть раз подключалось: значит, интерфейс есть (см. Engine._ui_wake)
        self.loop = None
        self.handler = None           # fn(cmd, args) -> data (вызывается в пуле потоков)
        self.ready = threading.Event()
        self._mended = -99.0          # когда чинили связь цикла (_loop_error)
        # Свой большой пул: в стандартном (ядер + 4) медленные команды (сеть, проверки) занимают все потоки,
        # и остальные кнопки интерфейса ждут.
        self.pool = ThreadPoolExecutor(max_workers=48, thread_name_prefix="cmd")
        self.inflight = {}            # id вызова → (команда, когда начата) — для «ping»: чем ядро занято
        self.limited = {}             # временный токен → (разрешённые команды, до когда) — страница звонка в браузере
        self.limited_ws = {}          # подключение с временным токеном → разрешённые команды

    LIMITED_EVENTS = ("close_sig", "call_end")

    def allow(self, token, cmds, seconds=3600):
        """Временный токен для страницы звонка: только эти команды и события звонка, час."""
        self.limited[token] = (set(cmds), time.time() + seconds)

    def start(self):
        """Запустить сервер в своём потоке со своим циклом asyncio; ждём готовности не дольше 5 секунд."""
        threading.Thread(target=self._run, name="bridge", daemon=True).start()
        self.ready.wait(5)

    def _run(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        self.loop.set_exception_handler(self._loop_error)
        self.loop.run_until_complete(self._serve())

    def _loop_error(self, loop, ctx):
        """Windows после сна или смены сети рвёт и местные соединения (WinError 64, №1632). asyncio от этого не оправляется: перестаёт
        слышать другие потоки (ответы и события не доходят до окна) или закрывает вход для окон — чиним сами."""
        msg = str(ctx.get("message") or "")
        broken = "self pipe" in msg and hasattr(loop, "_loop_self_reading")
        if not broken and "Accept failed" not in msg:
            loop.default_exception_handler(ctx)
            return
        now = time.monotonic()
        pause, self._mended = (2.0 if now - self._mended < 5 else 0.0), now        # сеть ещё рвётся — не крутимся
        log.warning("Связь внутри компьютера оборвалась (%s) — восстанавливаю", ctx.get("exception"))
        loop.call_later(pause, self._mend_pipe if broken else self._mend_serve)

    def _mend_pipe(self):
        """Новая пара «разбудить цикл» вместо оборванной — и сразу снова слушаем."""
        loop = self.loop
        try:
            if loop._ssock is not None:                      # noqa: SLF001 — прошлая попытка могла закрыть старую и не создать новую
                loop._close_self_pipe()                      # noqa: SLF001 — другого способа asyncio не даёт
            loop._make_self_pipe()                           # noqa: SLF001
            loop._loop_self_reading()                        # noqa: SLF001
        except Exception as e:  # noqa: BLE001
            log.warning("Не восстановилось: %s — повторю", e)
            loop.call_later(MEND_AGAIN, self._mend_pipe)

    def _mend_serve(self):
        redo = getattr(self, "_redo", None)
        if redo is not None and not redo.done():
            redo.set_result(None)

    async def _serve(self):
        try:
            from websockets.asyncio.server import serve
        except ImportError:                                  # websockets < 13: нового модуля asyncio.server ещё нет
            from websockets import serve
        self._halt = asyncio.get_running_loop().create_future()
        wait = 0
        while not self._halt.done():
            self._redo = asyncio.get_running_loop().create_future()
            try:
                async with serve(self._client, self.host, self.port, max_size=MSG_HARD, close_timeout=1):   # окно, мёртвое после сна, вход не держит
                    log.info("Интерфейс может подключаться: ws://%s:%d", self.host, self.port)
                    self.ready.set()
                    wait = 0
                    await asyncio.wait({self._halt, self._redo}, return_when=asyncio.FIRST_COMPLETED)
            except OSError as e:
                if not self.ready.is_set():
                    raise                                     # порт занят при запуске — как раньше
                if not wait:
                    log.warning("Вход для окон пока не открылся: %s — повторяю", e)
                wait = min(10, wait + 1)
                await asyncio.wait({self._halt}, timeout=wait)
        # команды, что ещё выполнялись, — отменить и дождаться (проверяющий 1.1.57: иначе на выходе «Task was destroyed but it
        # is pending!» уровнем ERROR — шум в пульсе и отчётах); окно их ответы и так отклонит как потерянные
        rest = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
        for t in rest:
            t.cancel()
        await asyncio.gather(*rest, return_exceptions=True)
        log.info("Окна отключены: ядро останавливается")

    def stop(self):
        """Ядро останавливается (обновление, выход): сразу закрыть сервер и подключения окон. Иначе до 5 с, пока ядро
        выходит, окна получали на каждую команду «cannot schedule new futures after shutdown», считали ядро живым и не
        переподключались к новому — Пульт оставался пустым с «Нет связи с Dewiar» (владелец 08.12, обновление 1.1.56)."""
        halt, loop = getattr(self, "_halt", None), self.loop
        if halt is None or loop is None or loop.is_closed():
            return
        try:
            loop.call_soon_threadsafe(lambda: halt.done() or halt.set_result(None))
        except RuntimeError:
            pass

    async def _client(self, ws, *_):
        """Одно подключение: первым сообщением (за 5 секунд) — токен, сравнение за постоянное время (hmac).
        Неверный — закрываем с кодом 4001. Каждая команда обрабатывается отдельно, не задерживая следующие."""
        try:
            first = json.loads(await asyncio.wait_for(ws.recv(), 5))
            tok = str(first.get("token", ""))
            lim = next((v for k, v in list(self.limited.items()) if hmac.compare_digest(tok, k) and v[1] > time.time()), None)
            if lim is None and not hmac.compare_digest(tok, self.token):
                await ws.close(code=4001, reason="bad token")
                return
        except Exception:  # noqa: BLE001
            return
        if lim is not None:                           # страница звонка: без снимка состояния, только своё
            try:
                await ws.send(json.dumps({"type": "hello", "data": {"limited": True}}))
                self.limited_ws[ws] = lim[0]
                async for raw in ws:
                    try:
                        msg = json.loads(raw)
                    except ValueError:
                        continue
                    if msg.get("cmd") not in lim[0]:
                        await ws.send(json.dumps({"type": "reply", "id": msg.get("id"), "ok": False, "error": "недоступно"}))
                        continue
                    asyncio.ensure_future(self._reply(ws, msg))
            except Exception:  # noqa: BLE001
                pass
            finally:
                self.limited_ws.pop(ws, None)
            return
        try:
            data = await self._call("hello", {})
            msg = page_json({"type": "hello", "data": data})
            if len(msg) > 1_000_000 and isinstance(data, dict):     # 20.11: у людей бывало ~5 МБ — в журнал, из чего
                big = sorted(((len(json.dumps(v, ensure_ascii=False)), k) for k, v in data.items()), reverse=True)[:4]
                log.info("Ответ окну тяжёлый: %d КБ (%s)", len(msg) // 1024, ", ".join(f"{k} {n // 1024} КБ" for n, k in big))
            await ws.send(msg)
            self.clients.add(ws)
            self.seen = True
            async for raw in ws:
                big = too_big(raw)
                if big is not None:
                    log.warning("Сообщение из интерфейса %d МБ — больше предела, отказ", len(raw) // 1048576)
                    await ws.send(json.dumps(big, ensure_ascii=False))
                    continue
                try:
                    msg = json.loads(raw)
                except ValueError:
                    continue
                asyncio.ensure_future(self._reply(ws, msg))
        except Exception as e:  # noqa: BLE001
            # связь оборвалась не по нашей воле (например, сообщение больше MSG_HARD) — в журнал: иначе «нет связи с
            # ядром» в окне и ни строчки у ядра (№473)
            if type(e).__name__ not in ("ConnectionClosedOK",):
                log.info("Связь с окном оборвалась: %s", e)
        finally:
            self.clients.discard(ws)

    async def _call(self, cmd, args):
        """Выполнить команду в пуле потоков, отмечая её в inflight на время выполнения."""
        key = object()
        self.inflight[key] = (cmd, time.monotonic())
        try:
            return await self.loop.run_in_executor(self.pool, self.handler, cmd, args)
        finally:
            self.inflight.pop(key, None)

    # фоновые чтения студии, которые никого не держат (пул большой): долгие — не повод виджету писать «Занят» (20.11,
    # владелец: «Занят: mail_inbox — 37 с» — «Почта» на «Главной» студии тянула письма с медленного сервера)
    QUIET = {"mail_inbox"}

    def busy(self):
        """Ответ на «ping» прямо из цикла связи (без пула): жив ли и что выполняется дольше всех."""
        now = time.monotonic()
        slow = sorted(((now - t, c) for c, t in list(self.inflight.values()) if c not in self.QUIET), reverse=True)
        return {"ok": True, "inflight": len(slow), "oldest": round(slow[0][0], 1) if slow else 0,
                "cmd": slow[0][1] if slow else ""}

    async def _reply(self, ws, msg):
        mid = msg.get("id")
        try:
            data = self.busy() if msg.get("cmd") == "ping" else await self._call(msg.get("cmd"), msg.get("args") or {})
            out = {"type": "reply", "id": mid, "ok": True, "data": data}
        except Exception as e:  # noqa: BLE001
            if isinstance(e, (AttributeError, TypeError, KeyError, IndexError, NameError, ZeroDivisionError, AssertionError)):
                log.error("Команда %s упала: %s", msg.get("cmd"), e, exc_info=True)    # ошибка в программе — в отчёт разработчику
            else:
                log.warning("Команда %s: %s", msg.get("cmd"), e)
            err = str(e)
            try:                              # №844: «[Errno 28] No space left on device» — человеку понятнее, что делать
                from engine_base import disk_full, disk_full_note, folder_blocked, folder_blocked_note
                if disk_full(e):
                    err = disk_full_note()
                elif folder_blocked(e):                # №1321: Защитник не даёт писать в «Документы» — сказать это и что делать
                    err = folder_blocked_note(folder_blocked(e))
            except Exception:  # noqa: BLE001
                pass
            out = {"type": "reply", "id": mid, "ok": False, "error": err}
        try:
            await ws.send(page_json(out))
        except Exception:  # noqa: BLE001
            pass

    def broadcast(self, event: dict):
        """Разослать событие всем интерфейсам. Можно звать из любого потока: отправка уходит в цикл связи.
        Клиент, которому не отправилось, убирается из списка."""
        if not self.loop or not (self.clients or self.limited_ws):
            return
        text = page_json(event)
        extra = list(self.limited_ws) if event.get("type") in self.LIMITED_EVENTS else []

        async def send_all():
            for ws in list(self.clients) + extra:
                try:
                    await ws.send(text)
                except Exception:  # noqa: BLE001
                    self.clients.discard(ws)
        asyncio.run_coroutine_threadsafe(send_all(), self.loop)
