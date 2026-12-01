"""№1215 (30.11, «Мозг»: «не получается подключить произвольного провайдера… взаимодействия с моделью не происходит»).
Сервис (api.kie.ai) на неподдерживаемую модель отвечает кодом 200 и своим конвертом {"code": 422, "msg": "The model is not
supported"}. Раньше это был «пустой ответ»: шесть повторов и «сервер вернул ответ без текста». Теперь — сразу его слова и
что делать; обычный ответ не задет."""
import http.server, json, os, socket, sys, threading
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import tempfile  # noqa: E402
os.environ.setdefault("DEWIAR_STATE_DIR", tempfile.mkdtemp()); os.environ.setdefault("DEWIAR_CONFIG_DIR", tempfile.mkdtemp())
import llm  # noqa: E402
fails, HITS = [], []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
        HITS.append(body.get("model"))
        if body.get("model") == "bad":
            b = b'{"code":422,"msg":"The model is not supported","data":null}\n'
            ct = "application/json"
        elif body.get("stream"):
            b = ('data: ' + json.dumps({"choices": [{"delta": {"content": "Привет"}, "index": 0}]}) + '\n\ndata: '
                 + json.dumps({"choices": [{"delta": {}, "finish_reason": "stop", "index": 0}]}) + '\n\ndata: [DONE]\n\n').encode()
            ct = "text/event-stream"
        else:
            b = json.dumps({"choices": [{"message": {"role": "assistant", "content": "Привет"}, "finish_reason": "stop"}]}).encode()
            ct = "application/json"
        self.send_response(200); self.send_header("Content-Type", ct); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)


s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever, daemon=True).start()
P = lambda m: {"kind": "openai", "base_url": f"http://127.0.0.1:{port}/v1/", "model": m, "api_key": "k", "name": "test"}
msgs = [{"role": "user", "content": "привет"}]
ok(llm.envelope_error('{"code":422,"msg":"The model is not supported","data":null}') == "The model is not supported (код 422)"
   and llm.envelope_error('{"error":{"message":"Invalid key"}}') == "Invalid key" and not llm.envelope_error('{"choices":[]}')
   and not llm.envelope_error('{"code":200,"msg":"ok"}'), "конверт ошибки узнаётся; обычный ответ — нет")
err = ""
try:
    list(llm.stream_events(P("bad"), "sys", msgs))
except llm.LLMError as e:
    err = str(e)
ok("The model is not supported" in err and "другую" in err and len(HITS) <= 2, f"неподдерживаемая модель — слова сервиса, без череды повторов ({len(HITS)} запр.): {err}")
HITS.clear()
out = "".join(v for k, v in llm.stream_events(P("good"), "sys", msgs) if k == "text")
ok(out == "Привет" and len(HITS) == 1, f"обычный ответ — как был: {out!r}")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
