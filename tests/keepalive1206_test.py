"""Голос (владелец 06.12: «с голосом да, нужно делать — наше сильное проседание»): ход — 2–3 круга к модели подряд, и
каждый открывал новое соединение с шифрованием (≈ 0,4 с по пакету). Теперь круги идут по одному живому соединению
(llm._pooled, KEEP_S): второй запрос — без нового соединения; сервер закрыл — следующий открывает новое; простояло дольше
KEEP_S — новое (тихо оборванное посредником не подвешивает вопрос); с cookies — отдельно, как раньше."""
import os, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path[:0] = [str(ROOT), str(ROOT / "core")]
import llm  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


ports, close_next, big_next = [], [False], [False]


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        ports.append(self.client_address[1])
        body = b"data: {}\n\n" * (3000 if big_next[0] else 1) + b"data: [DONE]\n\n"
        big_next[0] = False
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(body)))
        if close_next[0]:
            self.send_header("Connection", "close"); close_next[0] = False
        self.end_headers()
        self.wfile.write(body)


srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_address[1]}/v1/chat/completions"


def ask(**kw):
    st = {}
    with llm._stream_retry("POST", URL, json={"q": 1}, timeout=5, extensions={"trace": llm._road_trace(st)}, **kw) as r:
        r.read()
    return st


llm.KEEP_S = 1.0
llm._POOL.clear()
a, b = ask(), ask()
ok(len(ports) == 2 and ports[0] == ports[1], f"два круга хода — одно соединение: {ports}")
ok("t_conn" in a and "t_conn" not in b, "у второго круга нет нового соединения (в «Рентгене дороги» — без шага «соединение»)")
close_next[0] = True
ask(); ask()
ok(ports[2] == ports[1] and ports[3] != ports[2], f"сервер закрыл соединение — следующий круг открывает новое: {ports[2:]}")
time.sleep(1.4)
ask()
ok(ports[4] != ports[3], f"простояло дольше KEEP_S — новое соединение: {ports[3:]}")
ask(cookies={"a": "1"}); ask(cookies={"a": "1"})
ok(ports[5] != ports[6], "с cookies — отдельное соединение, как раньше")
ask(); big_next[0] = True; ask(); ask()
ok(ports[7] == ports[8] and ports[9] != ports[8], f"через соединение прошло больше {llm.BUDGET // 1024} КБ (ТСПУ «замирает» после ~16 КБ) — следующий круг новым: {ports[7:]}")
ok(llm.KEEP_S <= 60 and "KEEP_S = 20.0" in (ROOT / "core/llm.py").read_text(encoding="utf-8"), "держим недолго (20 с): ход и быстрый следующий вопрос")
srv.shutdown()
print("ИТОГ:", "провалов " + str(len(fails)) if fails else "всё прошло")
sys.exit(1 if fails else 0)
