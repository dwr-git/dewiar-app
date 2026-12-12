"""№1451 (12.12, Windows, пробный разговор): «тупой» — ответ через 245 с. Сайт ответил 429 trial_limit («В пробном
разговоре — 12 ответов в час…»), а программа ждала и повторяла 15+30+60 с, потом ещё круг без действий — и каждый
повтор съедал пробные ответы. Лимит часа (trial_limit, trial_busy) — как лимит дня: не ждём, а сразу говорим, что сказал
сайт; без действий тоже не повторяем (облако объяснило само — _cloud_said)."""
import json, os, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
bad = 0


def ok(c, m):
    global bad
    bad += 0 if c else 1
    print(("✅ " if c else "❌ ") + m)


hits = []
MSG = "В пробном разговоре — 12 ответов в час. Подключите мозг Dewiar — на старте подарок: «Мозг» → «Подключить», без регистрации — и я смогу отвечать подробно и делать дела."


class H(BaseHTTPRequestHandler):
    code = "trial_limit"

    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length") or 0)); hits.append(self.path)
        b = json.dumps({"error": {"message": MSG, "code": H.code}}, ensure_ascii=False).encode()
        self.send_response(429); self.send_header("content-type", "application/json"); self.send_header("content-length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def log_message(self, *a):
        pass


srv = ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
import llm  # noqa: E402
from llm import LLMError  # noqa: E402
prof = {"kind": "openai", "base_url": f"http://127.0.0.1:{srv.server_port}/dwrapp/cloud.php?p=/trial", "model": "trial", "cloud": True}
for code in ("trial_limit", "trial_busy"):
    H.code = code; hits.clear(); t0 = time.monotonic(); err = ""
    try:
        list(llm.stream_events(prof, "sys", [{"role": "user", "content": "тупой"}], tools=None))
    except LLMError as e:
        err = str(e)
    dt = time.monotonic() - t0
    ok(len(hits) == 1 and dt < 5, f"{code}: один запрос, без ожидания ({len(hits)} запр., {dt:.1f} с)")
    ok("12 ответов в час" in err, f"{code}: человеку — слова сайта: {err[:80]}")
from answer_models import ModelsMixin as AnswerModels  # noqa: E402
ok(AnswerModels._cloud_said(prof, LLMError(MSG)), "облако объяснило само — без повтора «без действий»")
ok(AnswerModels._cloud_said(prof, LLMError("Пробовать Dewiar сейчас пришло очень много людей.")), "и когда пробовать пришло много людей")
src = (ROOT / "core/llm.py").read_text(encoding="utf-8")
ok("user_limit|day_limit|trial_limit|trial_busy" in src, "лимиты дня и часа — без ожидания и повторов")
srv.shutdown()
print("ИТОГ:", "всё в порядке" if not bad else f"ошибок {bad}")
sys.exit(1 if bad else 0)
