"""Пакет 03.12 (09:33), №1286 «Два раза утренняя сводка»: 1) в данных сводки было напоминание «…для домена dvr.com» —
проверка «в вопросе ссылка, а страницу ты не прочитал(а)» приняла его за просьбу и заставила переделать ответ; служебное
поручение (сводка, дело по расписанию) теперь проверяется только по словам человека (think_ask). 2) после действия модель
сказала новое («По домену…») и следом — конец уже сказанной сводки слово в слово: повторы ловились только в начале шага;
теперь целые дословные повторы не звучат и дальше. Проверка — на настоящем ядре с поддельной моделью."""
import asyncio, http.server, json, os, socket, subprocess, sys, tempfile, threading, time
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
PY = os.environ.get("DEWIAR_PY") or sys.executable
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m, flush=True)
    if not c:
        fails.append(m)


# ---------- 1. проверка ссылки — по словам человека ----------
from answer_rules import think_ask  # noqa: E402
from quality import url_unread  # noqa: E402
BRIEF = ("Сегодня 03.12.2026, четверг. Дела и напоминания на сегодня: 22:00 включить подсчет для домена dvr.com.\n\n"
         "[Утро с Лирой] Составь по этим данным сводку и расскажи коротко.")
ok(url_unread(BRIEF, "Доброе утро! Сегодня в 22:00 — подсчёт для dvr.com.") != "",
   "по всему тексту сводки проверка срабатывала (так было)")
ok(url_unread(think_ask(BRIEF, True), "Доброе утро! Сегодня в 22:00 — подсчёт для dvr.com.") == "",
   "по словам человека (служебное поручение — их нет) — не срабатывает")
JOB = "[Дело по расписанию] Поручение пользователя: «Посмотри сайт example.com и коротко скажи, что нового». Выполни его сам"
ok(url_unread(think_ask(JOB, True), "На сайте всё по-старому.") != "", "дело по расписанию «посмотри сайт …» — проверка остаётся")
src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok("ask_u = think_ask(ask0, True)" in src and "url_unread(ask_u" in src, "ядро зовёт проверку ссылки по словам человека")

# ---------- 2. после действия — дословный повтор конца не звучит ----------
S1 = ("Доброе утро, Миша. За окном минус 3, пасмурно. В письмах от людей ничего срочного, только рекламные рассылки. "
      "Пусть день будет спокойным и продуктивным.")
S2 = ("По времени в Токио: там сейчас вечер. В письмах от людей ничего срочного, только рекламные рассылки. "
      "Пусть день будет спокойным и продуктивным.")
N = [0]


class LLM(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        b = b'{"data":[{"id":"chat"}]}'
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        msgs = body.get("messages") or []
        sysm = str((msgs[0] or {}).get("content") or "") if msgs else ""
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
        if sysm.startswith("Проверка честности") or not body.get("stream"):
            d = {"content": '{"unbacked": []}'}
            self.wfile.write(("data: " + json.dumps({"choices": [{"delta": d, "finish_reason": "stop"}]}, ensure_ascii=False) + "\n\n").encode())
            self.wfile.write(b"data: [DONE]\n\n")
            return
        has_tool = any(m.get("role") == "tool" for m in msgs)
        if not has_tool:
            N[0] += 1
            ev = [{"choices": [{"delta": {"content": S1}}]},
                  {"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "c1", "type": "function",
                                                          "function": {"name": "world_time", "arguments": "{\"city\": \"Токио\"}"}}]},
                                "finish_reason": "tool_calls"}]}]
        else:
            ev = [{"choices": [{"delta": {"content": S2[:40]}}]}, {"choices": [{"delta": {"content": S2[40:]}, "finish_reason": "stop"}]}]
        for e in ev:
            self.wfile.write(("data: " + json.dumps(e, ensure_ascii=False) + "\n\n").encode())
        self.wfile.write(b"data: [DONE]\n\n")


def port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


srv = http.server.ThreadingHTTPServer(("127.0.0.1", port()), LLM)
threading.Thread(target=srv.serve_forever, daemon=True).start()
tmp = Path(tempfile.mkdtemp()); (tmp / "cfg").mkdir()
PORT = port()
(tmp / "cfg/settings.json").write_text(json.dumps({
    "persona": "lira", "tts": {"engine": "off"}, "audio": {"sounds": False}, "ui": {"welcome": "done"}, "welcome": {"on": False},
    "llm": {"active": "m", "ledger": False, "profiles": {"m": {"name": "mock", "kind": "openai", "base_url": f"http://127.0.0.1:{srv.server_address[1]}/v1",
                                                                "model": "chat", "tools_mode": "native"}}}}, ensure_ascii=False))
env = dict(os.environ, DEWIAR_CONFIG_DIR=str(tmp / "cfg"), DEWIAR_STATE_DIR=str(tmp / "st"), DEWIAR_PORT=str(PORT),
           DEWIAR_WORKSPACE_DIR=str(tmp / "ws"), DEWIAR_VOSK_OFF="1", DEWIAR_DRY_TOOLS=str(tmp / "dry.jsonl"), DEWIAR_NO_CHAN="1",
           NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")
core = subprocess.Popen([PY, str(ROOT / "core/main.py"), "--null-audio"], env=env, stdout=open(tmp / "core.log", "w"), stderr=subprocess.STDOUT)
import websockets  # noqa: E402


async def main():
    ws = None
    for _ in range(300):
        await asyncio.sleep(0.2)
        if (tmp / "cfg/token").exists():
            try:
                ws = await websockets.connect(f"ws://127.0.0.1:{PORT}", max_size=None); break
            except OSError:
                continue
    await ws.send(json.dumps({"cmd": "hello", "token": (tmp / "cfg/token").read_text().strip()}))
    ev = []

    async def rd():
        try:
            async for m in ws:
                try:
                    ev.append(json.loads(m))
                except ValueError:
                    pass
        except Exception:  # noqa: BLE001
            pass
    asyncio.create_task(rd())
    await asyncio.sleep(3)
    await ws.send(json.dumps({"id": 1, "cmd": "say", "args": {"text": "Расскажи утреннюю сводку и узнай заодно время в Токио"}}))
    fin = None
    for _ in range(300):
        await asyncio.sleep(0.1)
        a = [e for e in ev if e.get("type") == "answer" and e.get("done")]
        if a:
            fin = a[-1].get("text") or ""; break
    await ws.close()
    return fin

try:
    fin = asyncio.run(main())
finally:
    core.terminate()
log = (tmp / "core.log").read_text(encoding="utf-8", errors="replace")
ok(fin is not None, "ответ пришёл")
fin = fin or ""
ok(fin.count("В письмах от людей ничего срочного") == 1 and fin.count("Пусть день будет спокойным") == 1,
   f"конец сводки — один раз: {fin!r}")
ok("По времени в Токио" in fin, "новое после действия — сказано")
ok("Повтор сказанного после действия (в конце)" in log, "в журнале — что срезано")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
