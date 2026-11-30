"""30.11 (владелец): знакомый поставил Ollama, несколько дней видел «Думаю… Модель отвечает долго — 90 с» и решил, что Лира
сырая. Причина была у него (модель считал процессор), но Лира об этом молчала: строка «чего ждём» пряталась под карточкой
вопроса (#cap.show ~ #note), а сама Ollama не спрашивалась. Теперь: через 20 с молчания ядро спрашивает Ollama
(/api/ps) — модель на процессоре / не влезла в видеокарту / ещё грузится, — и виджет показывает эту причину в видимой
строке с кнопкой «Стоп»."""
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
sys.path.insert(0, str(ROOT / "tests"))
import srctext  # noqa: E402

fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


PS = {"models": []}


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/ps":
            b = json.dumps(PS).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b)
        else:
            self.send_response(404); self.end_headers()

    def log_message(self, *a):
        pass


srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}/v1"

import llm  # noqa: E402

G = 1073741824


def diag(model="qwen3:14b"):
    llm._diag_cache.clear()
    return llm.ollama_diag(BASE, model)


PS["models"] = [{"name": "qwen3:14b", "model": "qwen3:14b", "size": 9.3 * G, "size_vram": 0}]
d = diag()
ok("считает процессор" in d and "9,3 ГБ" in d and "облако Dewiar" in d, f"модель целиком на процессоре: {d}")
PS["models"] = [{"name": "qwen3:14b", "model": "qwen3:14b", "size": 9 * G, "size_vram": 3 * G}]
d = diag()
ok("не помещается в видеокарту" in d and "3 из 9 ГБ" in d, f"модель частью на процессоре: {d}")
PS["models"] = [{"name": "qwen3:14b", "model": "qwen3:14b", "size": 9 * G, "size_vram": 9 * G}]
ok(diag() == "", "модель целиком в видеокарте — причины нет, общая подсказка")
PS["models"] = []
d = diag()
ok("загружает модель «qwen3:14b»" in d, f"модели ещё нет в памяти: {d}")
PS["models"] = [{"name": "gemma3:latest", "model": "gemma3:latest", "size": 3 * G, "size_vram": 0}]
ok("считает процессор" in diag("gemma3"), "имя без метки — как в Ollama, «:latest»")
llm._diag_cache.clear()
ok(llm.ollama_diag("http://127.0.0.1:9/v1", "x") == "", "не Ollama / не отвечает — молчим, без ошибок")

info = {"phase": "stream", "local": True, "text": False, "reasoning": 0, "calls": False}
h = llm.wait_hint(35, info, False, "Модель «qwen3:14b» (9,3 ГБ) считает процессор — видеокарта не используется.")
ok(h.startswith("Модель «qwen3:14b»") and "Жду — 35 с" in h and h.endswith("«Стоп» — прервать."), f"строка ожидания — с причиной: {h}")
for i in ({"phase": "connect", "local": True}, {"phase": "connect"}, {"calls": True}, {"reasoning": 5}, {"local": True}, {}, None):
    ok(llm.wait_hint(30, i).endswith("«Стоп» — прервать."), f"любая строка ожидания кончается «Стоп» — прервать. ({i})")

am = srctext.text(ROOT, "core/answer_models.py")
ok("ollama_diag(base, model)" in am and 'not str(info.get("base")).startswith("https://")' in am and "wait_hint(sec, info, getattr(turn, \"think_auto\", False), diag[0])" in am,
   "ядро спрашивает Ollama один раз за ход, в фоне, только свою модель (не облако)")
hud = (ROOT / "ui/hud.html").read_text(encoding="utf-8")
ok("health(waitNote || `Модель отвечает долго — ${think} с.`" in hud and "waitNote = /«Стоп» — прервать" in hud,
   "виджет: причина — в видимой строке у «Стоп», а не под карточкой вопроса")
# «Ответить через Dewiar»: система сама делает проверку «модель или Лира» (владелец 30.11: «чтобы система сама подсказывала»)
from answer_rules import cloud_cmp_note  # noqa: E402
n = cloud_cmp_note({"own": "qwen3:14b", "waited": 64, "diag": "Модель «qwen3:14b» (9,3 ГБ) считает процессор."}, 2.4)
ok(n.startswith("Облако Dewiar ответило за 2 с, а «qwen3:14b» молчала 64 с") and "считает процессор" in n and "«Мозг»" in n,
   f"после ответа облака — сравнение и что делать: {n}")
ok("молчала 5 с" in cloud_cmp_note({"own": "x", "waited": 5}, None) and "ответило сразу" in cloud_cmp_note({"own": "x", "waited": 5}, None),
   "без замера первого слова — «сразу», без причины — без пустых слов")
cb = srctext.text(ROOT, "core/commands_brain.py")
ok('if cmd == "ask_cloud":' in cb and "self._next_cloud = {" in cb and 'args=(q,)' in cb, "команда ask_cloud: тот же вопрос — облаку, один раз")
ea = srctext.text(ROOT, "core/engine_answer.py")
ok('nc["text"] == text' in ea and "prof, turn.cloud_cmp = dict(fb), nc" in ea and 'self.emit("cloud_cmp", text=cmp_)' in ea,
   "ход берёт облако только для этого вопроса и после ответа говорит, кто был медленным")
ok("CLOUD_OFFER_SEC = 40" in am and 'self.emit("own_slow", on=True)' in am and 'self.emit("own_slow", on=False)' in am,
   "своя модель молчит 40 с — предложение; ход кончился — убрано")
ok('core.call("ask_cloud")' in hud and "if (ownSlow) cloudBtn();" in hud and 'core.on("cloud_cmp"' in hud,
   "виджет: кнопка «Ответить через Dewiar» и сравнение видимой строкой")
srv.shutdown()
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
