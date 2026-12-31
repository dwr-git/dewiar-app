"""№1632 (Windows, сон или смена сети): «Error on reading from the event loop self pipe — WinError 64». После неё asyncio не слышит другие потоки:
ответы и события ядра не доходят до окна, хотя программа жива. То же с «Accept failed on a socket»: вход для окон закрыт насовсем.
Здесь связь рвём по-настоящему (снимаем чтение с пары «разбудить цикл», закрываем слушающий сокет) и ждём, что программа починит её сама."""
import json, logging, os, socket, sys, threading, time
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import bridge  # noqa: E402
from websockets.sync.client import connect  # noqa: E402
seen = []


class H(logging.Handler):
    def emit(self, r):
        seen.append((r.levelno, r.getMessage()))


logging.getLogger().addHandler(H()); logging.getLogger("dewiar.bridge").setLevel(logging.INFO)
s = socket.socket(); s.bind(("127.0.0.1", 0)); PORT = s.getsockname()[1]; s.close()
B = bridge.Bridge("tok", port=PORT); B.handler = lambda cmd, args: {"hello": True}; B.start()
L = B.loop


def wakes(sec=1.5):
    e = threading.Event(); L.call_soon_threadsafe(e.set); return e.wait(sec)


def inside(fn):                                            # выполнить в потоке цикла (пока он слышит)
    e = threading.Event(); L.call_soon_threadsafe(lambda: (fn(), e.set())); e.wait(3)


ok(wakes(), "до сбоя цикл слышит другие потоки")
L._loop_self_reading = lambda f=None: None                 # как у Windows: чтение само себя возобновляет; здесь его вешает _make_self_pipe
err = ConnectionResetError(64, "The specified network name is no longer available")
mk, tries = L._make_self_pipe, []


def flaky():                                               # после сна и новая пара может не создаться с первого раза
    tries.append(1)
    if len(tries) == 1:
        raise OSError(10049, "no address")
    mk()


L._make_self_pipe = flaky; bridge.MEND_AGAIN = 0.5
inside(lambda: (L._remove_reader(L._ssock.fileno()), L.call_later(4, L.call_exception_handler,
                {"message": "Error on reading from the event loop self pipe", "exception": err, "loop": L})))
time.sleep(0.2)
ok(not wakes(1), "связь оборвана: цикл не слышит (так и оставалось)")
time.sleep(4.5)
ok(wakes() and len(tries) == 2, f"после сбоя цикл снова слышит — и если пара создалась не с первого раза: {len(tries)}")
if not wakes():                                            # дальше без связи всё только висит
    print("ИТОГ: цикл не слышит"); os._exit(1)
with connect(f"ws://127.0.0.1:{PORT}") as ws:
    ws.send(json.dumps({"cmd": "hello", "token": "tok"})); ok(json.loads(ws.recv(timeout=5))["type"] == "hello", "окно подключается")


def shut():                                                # как proactor: сообщить и закрыть слушающий сокет
    L.call_exception_handler({"message": "Accept failed on a socket", "exception": err})


inside(shut)
up = False
for _ in range(40):
    time.sleep(0.2)
    try:
        with connect(f"ws://127.0.0.1:{PORT}", open_timeout=2) as ws:
            ws.send(json.dumps({"cmd": "hello", "token": "tok"})); up = json.loads(ws.recv(timeout=2))["type"] == "hello"
    except Exception:  # noqa: BLE001
        pass
    if up and B._mended > 0 and sum("Интерфейс может" in m for _, m in seen) >= 2:
        break
ok(up and sum("Интерфейс может" in m for _, m in seen) == 2, "вход для окон открыт снова — на том же порту")
ok(not any(lv >= logging.ERROR for lv, _ in seen), f"в отчёт об ошибке не уходит: {[m for lv, m in seen if lv >= logging.ERROR][:2]}")
inside(lambda: L.call_exception_handler({"message": "что-то другое", "exception": ValueError("x")}))
ok(any(lv >= logging.ERROR and "что-то другое" in m for lv, m in seen), "прочие ошибки цикла — в журнал, как раньше")
B.stop(); time.sleep(0.6)
try:
    connect(f"ws://127.0.0.1:{PORT}", open_timeout=1).close(); shutdown = False
except Exception:  # noqa: BLE001
    shutdown = True
ok(shutdown, "остановка — как прежде")
print("ИТОГ:", "всё прошло" if not fails else f"{len(fails)} ошибок")
sys.exit(1 if fails else 0)
