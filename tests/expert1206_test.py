"""План 06.12, этап 1, шаг 2 (docs/CORE2.md): «куда вопрос» → эксперт (llm.expert). Слова вопроса дали одно направление —
модель видит только его действия (и more_tools — выход ко всему), а не 25–80; попросила ещё — следующий шаг со всеми.
Без переключателя — как раньше. Настоящее ядро (core/main.py) и подставной сервер модели: смотрим, какие действия ушли."""
import asyncio, json, os, socket, subprocess, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import websockets
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
TESTS = Path(__file__).resolve().parent
PY = os.environ.get("DEWIAR_PY") or sys.executable
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import domains as DM  # noqa: E402
ok(DM.expert_of("Напомни завтра в 9 позвонить маме") == "reminders", "«напомни завтра в 9…» — эксперт «дела и напоминания»")
ok(DM.expert_of("Какая погода и поставь будильник на 7") is None, "два направления — без эксперта, как раньше")
ok(DM.expert_of("как дела?") is None, "разговор — без эксперта")
ok(DM.expert_of("Напиши Андрею, что опоздаю") == "close" and DM.expert_of("Напиши письмо начальнику, что я на больничном") == "mail"
   and DM.expert_of("Напиши статью для сайта") is None, "«напиши Андрею» — Близкие, «напиши письмо» — почта, статья — нет")


class _M:
    def configured(self): return False


class _C:
    def state(self): return {"people": [{"name": "Мама"}, {"name": "Игорь"}], "groups": []}


class _R:
    items = [{"text": "позвонить маме", "at": "2026-12-07T09:00:00"}, {"text": "отчёт", "at": "2026-12-06T18:00:00", "repeat": {"days": [1]}}]


_E = type("E", (), {"mail": _M(), "close": _C(), "reminders": _R()})()
ok("НЕ подключена" in DM.state_line(_E, "mail"), "эксперт почты знает: почта не подключена")
ok("Мама, Игорь" in DM.state_line(_E, "close") and "не говори «передала»" in DM.state_line(_E, "close"), "эксперт «Близких» знает, кто есть")
st = DM.state_line(_E, "reminders")
ok(st.index("отчёт") < st.index("позвонить маме") and "(повтор)" in st, f"эксперт дел видит ближайшие дела: {st}")


def free():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


SEEN = []


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(self):
        b = json.dumps({"data": [{"id": "m"}]}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SEEN.append(sorted((t.get("function") or {}).get("name") or t.get("name") for t in body.get("tools") or []))
        msgs = body["messages"]
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()

        def send(delta, fin=None):
            self.wfile.write(f"data: {json.dumps({'choices': [{'delta': delta, 'finish_reason': fin}]}, ensure_ascii=False)}\n\n".encode())
        n_tools = sum(1 for m in msgs if m.get("role") == "tool")
        if MODE[0] == "more" and n_tools == 0:
            send({"tool_calls": [{"index": 0, "id": "c1", "type": "function", "function": {"name": "more_tools", "arguments": json.dumps({"packs": ["core"]})}}]})
            send({}, "tool_calls")
        else:
            send({"content": "Хорошо."}); send({}, "stop")
        self.wfile.write(b"data: [DONE]\n\n")


MODE = ["plain"]
UP = free()
srv = ThreadingHTTPServer(("127.0.0.1", UP), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{UP}/v1"


def run(expert, ask):
    tmp = Path(tempfile.mkdtemp()); (tmp / "cfg").mkdir()
    PORT = free()
    llm = {"active": "m", "tools_probe_v": 2, "tools_modes": {f"{base}|m": "native"}, "talk_lean": False,
           "profiles": {"m": {"name": "mock", "kind": "openai", "base_url": base, "model": "m"}}}
    llm["expert"], llm["expert_v"] = bool(expert), 1          # с 1.1.47 эксперт по умолчанию — «без» задаём явно
    (tmp / "cfg/settings.json").write_text(json.dumps({
        "persona": "lira", "stt": {"engine": "vosk"}, "tts": {"engine": "off"}, "audio": {"sounds": False}, "ui": {"intro": "done"},
        "report": {"pulse": False}, "team": {"route": False}, "llm": llm}))
    env = dict(os.environ, DEWIAR_CONFIG_DIR=str(tmp / "cfg"), DEWIAR_STATE_DIR=str(tmp / "st"), DEWIAR_PORT=str(PORT), DEWIAR_ASSUME_AEC="1",
               DEWIAR_WORKSPACE_DIR=str(tmp / "ws"), DEWIAR_FAKE_RAM_GB="16", DEWIAR_FAKE_CORES="8")

    async def session():
        core = subprocess.Popen([PY, str(ROOT / "core/main.py"), "--wav", str(TESTS / "silence90.wav"), "--null-audio"], env=env,
                                stdout=open(tmp / "core.log", "w"), stderr=subprocess.STDOUT)
        try:
            ws_ = None
            for _ in range(300):
                await asyncio.sleep(0.2)
                if (tmp / "cfg/token").exists():
                    try:
                        ws_ = await websockets.connect(f"ws://127.0.0.1:{PORT}", max_size=None); break
                    except OSError:
                        continue
            await ws_.send(json.dumps({"cmd": "hello", "token": (tmp / "cfg/token").read_text().strip()}))
            await ws_.recv()
            await ws_.send(json.dumps({"id": 1, "cmd": "say", "args": {"text": ask}}))
            t0 = time.time()
            while time.time() - t0 < 60:
                e = json.loads(await asyncio.wait_for(ws_.recv(), 60))
                if e.get("type") == "answer" and e.get("done"):
                    break
            await ws_.close()
        finally:
            core.terminate()
            try:
                core.wait(10)
            except subprocess.TimeoutExpired:
                core.kill()
    del SEEN[:]
    asyncio.run(session())
    return list(SEEN), (tmp / "core.log").read_text(encoding="utf-8", errors="replace")


ASK = "Посмотри мои дела на неделю и скажи, где окно для встречи"
full, _ = run(False, ASK)
exp, log = run(True, ASK)
ok(full and exp and len(exp[0]) < len(full[0]) and ("set_reminder" in exp[0] or "dela" in exp[0]) and "more_tools" in exp[0] and "weather" not in exp[0],
   f"с экспертом — только дела ({len(exp[0]) if exp else 0} действий: {exp[0] if exp else []}) вместо {len(full[0]) if full else 0}")
ok("🎯 Эксперт «reminders»" in log, "в журнале — какой эксперт")
MODE[0] = "more"
exp2, log2 = run(True, ASK)
ok(len(exp2) >= 2 and len(exp2[1]) > len(exp2[0]) and "weather" in exp2[1], f"эксперт попросил ещё — следующий шаг со всеми ({[len(x) for x in exp2]})")
# стенд 06.12: «Почисти Загрузки от дубликатов» — 0/6 (просила «да» вместо задачи): эксперт задач — пачка задач явно, без чужих действий
ok(DM.expert_of("Почисти Загрузки от дубликатов") == "tasks" and DM.expert_of("Собери дайджест по ИИ") is None,
   "«почисти Загрузки» — эксперт задач; «собери дайджест» (плагин) — нет")
MODE[0] = "plain"
tk, logk = run(True, "Почисти Загрузки от дубликатов")
ok(tk and ("start_task" in tk[0] or "tasks" in tk[0]) and "run_command" not in tk[0] and "set_reminder" not in tk[0],
   f"эксперт задач видит запуск задачи (с 1.1.76 — крупные «Задачи»), а не терминал и всё подряд: {tk[0] if tk else []}")
# 1.1.47 (стенд 06.12 ×5 — не хуже): эксперт всем. До 1.1.47 файл настроек хранил «expert: false» из умолчаний —
# переключаем один раз (expert_v); после этого выбор (стенд, настройки) не трогаем
os.environ.setdefault("DEWIAR_CONFIG_DIR", tempfile.mkdtemp())
import settings as ST  # noqa: E402


def loaded(llm):
    d = Path(tempfile.mkdtemp()); (d / "settings.json").write_text(json.dumps({"llm": llm}))
    s_ = ST.Settings.__new__(ST.Settings); s_._lock = threading.RLock(); s_.path = d / "settings.json"; s_.data = {}
    s_.load(); return s_.data["llm"].get("expert")


ok(ST.DEFAULTS["llm"]["expert"] is True, "новым — эксперт включён")
ok(loaded({"expert": False}) is True and loaded({}) is True, "у кого «false» из умолчаний — включаем один раз")
ok(loaded({"expert": False, "expert_v": 1}) is False, "выбор после этого (стенд «без эксперта») — сохраняется")
print("ИТОГ:", "провалов " + str(len(fails)) if fails else "всё прошло")
sys.exit(1 if fails else 0)
