"""№1347 (06.12, GigaChat, «Собери дайджест»): «задание вроде выполнено, данные собраны, но не представлены для чтения, а
при попытке прослушать результат — тишина». Навык прочитан, шесть поисков и шесть страниц; модель замолчала, на просьбу
ответить по найденному её поставщик отказал (content_filter — темы «СВО, оружие»), и вышло «Готово.»: прочитать навык
считалось «действием». Теперь прочитать навык — не дело (META_TOOLS), а отказ фильтра — честной фразой: нашла, но эта
модель о таком не говорит, спросите другой мозг."""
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


import answer_rules as AR  # noqa: E402
ok(AR.told(["use_skill"]) == {"use_skill"} and not (({"use_skill", "web_search"}) - AR.told(["use_skill", "web_search"])),
   "прочитать навык — не «действие», после которого хватит «Готово.»")
ok(AR.told(["set_reminder"]) == set(), "настоящее действие — по-прежнему действие")


def free():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


PAGE = "<html><head><title>Новости</title></head><body><main><h1>Новости дня</h1><p>" + "Новость про ИИ и компьютеры. " * 20 + "</p></main></body></html>"
SEEN = []


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(self):
        if self.path.startswith("/v1/models"):
            b = json.dumps({"data": [{"id": "m"}]}).encode(); ct = "application/json"
        else:
            b = PAGE.encode(); ct = "text/html; charset=utf-8"
        self.send_response(200); self.send_header("Content-Type", ct); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        msgs = body["messages"]
        SEEN.append(body)
        last = msgs[-1]
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()

        def send(delta, fin=None):
            self.wfile.write(f"data: {json.dumps({'choices': [{'delta': delta, 'finish_reason': fin}]}, ensure_ascii=False)}\n\n".encode())
        n_tools = sum(1 for m in msgs if m.get("role") == "tool")
        if last["role"] == "user" and "Ответь мне сейчас словами" in str(last["content"]):
            send({}, "content_filter")                                   # поставщик отказал пересказывать
        elif n_tools == 0:
            send({"tool_calls": [{"index": 0, "id": "c1", "type": "function", "function": {"name": "use_skill", "arguments": json.dumps({"name": "interest-digest"})}}]})
            send({}, "tool_calls")
        elif n_tools < 3:
            send({"tool_calls": [{"index": 0, "id": f"c{n_tools + 1}", "type": "function", "function": {"name": "read_webpage",
                  "arguments": json.dumps({"url": URL})}}]}); send({}, "tool_calls")
        else:
            send({"content": ""}); send({}, "stop")                       # замолчала после чтения
        self.wfile.write(b"data: [DONE]\n\n")


UP, PORT = free(), free()
URL = f"http://127.0.0.1:{UP}/news"
srv = ThreadingHTTPServer(("127.0.0.1", UP), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
tmp = Path(tempfile.mkdtemp()); (tmp / "cfg").mkdir()
base = f"http://127.0.0.1:{UP}/v1"
(tmp / "cfg/settings.json").write_text(json.dumps({
    "persona": "lira", "stt": {"engine": "vosk"}, "tts": {"engine": "off"}, "audio": {"sounds": False}, "ui": {"intro": "done"},
    "report": {"pulse": False}, "team": {"route": False},
    "llm": {"active": "m", "tools_probe_v": 2, "tools_modes": {f"{base}|m": "native"},
            "profiles": {"m": {"name": "mock", "kind": "openai", "base_url": base, "model": "m"}}}}))
env = dict(os.environ, DEWIAR_CONFIG_DIR=str(tmp / "cfg"), DEWIAR_STATE_DIR=str(tmp / "st"), DEWIAR_PORT=str(PORT), DEWIAR_ASSUME_AEC="1",
           DEWIAR_WORKSPACE_DIR=str(tmp / "ws"), DEWIAR_FAKE_RAM_GB="16", DEWIAR_FAKE_CORES="8")
OUT = {}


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
        await ws_.send(json.dumps({"id": 1, "cmd": "say", "args": {"text": "Собери дайджест"}}))
        t0 = time.time()
        while time.time() - t0 < 60:
            e = json.loads(await asyncio.wait_for(ws_.recv(), 60))
            if e.get("type") == "answer" and e.get("done"):
                OUT["text"] = e.get("text", "")
                break
        await ws_.close()
    finally:
        core.terminate()
        try:
            core.wait(10)
        except subprocess.TimeoutExpired:
            core.kill()

asyncio.run(session())
log = (tmp / "core.log").read_text(encoding="utf-8", errors="replace")
t = OUT.get("text", "")
ok(t.strip() != "Готово." and "фильтр тем" in t and "Нашла" in t, f"отказ поставщика — честно, а не «Готово.»: {t[:160]!r}")
ok("Модель замолчала после поиска и чтения" in log, "сначала попросили ответить по найденному")
print("ИТОГ:", "провалов " + str(len(fails)) if fails else "всё прошло")
sys.exit(1 if fails else 0)
