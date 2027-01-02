"""№1380, №1382: задача писала страницу, ответ модели обрывался до текста, и write_file молча создавал файл на 0 байт — раз за разом.
Потом она сменила подход, доделала план целиком, а итог всё равно был «не выполнено».
Проверяем: без текста файл не пишется и прежний не стирается; выбралась из повтора и доделала план — «готово»; не выбралась или план не
доделан — «не выполнено», как раньше. И схема «Куда идут ваши данные»: «Близкие» — только у того, у кого они есть."""
import json, os, re, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
os.environ.update(DEWIAR_WORKSPACE=str(tmp / "ws"), DEWIAR_STATE_DIR=str(tmp / "st"), DEWIAR_CONFIG_DIR=str(tmp / "cfg"),
                  DEWIAR_REFLECT_EVERY="0")
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


def wait_for(cond, sec=40):
    end = time.time() + sec
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.1)
    return False


from workspace import Workspace  # noqa: E402
import tools as T  # noqa: E402
import tasks as TK  # noqa: E402

PAGE = "<!DOCTYPE html><html lang=\"ru\"><head><meta charset=\"UTF-8\"><title>Кино</title></head><body><h1>Восемь фильмов</h1><p>Оставленные, 2023</p></body></html>"
plan = lambda *st: ("todo_update", {"items": [{"id": i + 1, "text": x, "status": s, "evidence": "outputs/kino.html" if s == "done" else ""}  # noqa: E731
                                              for i, (x, s) in enumerate(zip(("Собрать список", "Сделать страницу"), st))]})
EMPTY = ("write_file", {"path": "outputs/kino.html"})
FULL = [("write_file", {"path": "outputs/kino.html", "content": PAGE}), ("show", {"path": "outputs/kino.html", "title": "Кино"})]
END = [("finish", {"summary": "Страница с фильмами — outputs/kino.html."})] * 3
SCRIPTS = {
    "Выбралась": [plan("in_progress", "pending")] + [EMPTY] * 5 + FULL + [plan("done", "done")] + END,
    "Недоделала": [plan("in_progress", "pending")] + [EMPTY] * 5 + FULL + [plan("done", "in_progress")] + END,
    "Кружит": [plan("in_progress", "pending")] + [EMPTY] * 9,
    "Не стёрла": [plan("in_progress", "pending")] + FULL + [EMPTY, plan("done", "done")] + END,
}
pos, reqs, crit = {}, [], []
lock = threading.Lock()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        sysm = body["messages"][0]["content"]
        tc, text = None, ""
        with lock:
            if sysm.startswith("Ты — строгий"):
                user = body["messages"][-1]["content"]
                crit.append(user)
                text = ('{"verdict": "revise", "problems": "Сайта нет: в папке только текст и JSON."}' if "Сайт готов" in user else '{"verdict": "ok"}')
            elif sysm.startswith("Ты — аналитик"):
                text = '{"lessons": []}'
            else:
                title = re.search(r"ЗАДАЧА: (.+)", sysm).group(1).strip()
                i = pos.get(title, 0); pos[title] = i + 1
                sc = SCRIPTS.get(title, [])
                name, args = sc[i] if i < len(sc) else ("text", "…")
                reqs.append({"title": title, "i": i, "messages": body["messages"][1:]})
                if name == "text":
                    text = args
                else:
                    text = f"Шаг {i + 1}. "
                    tc = {"index": 0, "id": f"c{len(reqs)}", "type": "function", "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)}}
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
        for c in [{"choices": [{"delta": {"content": text}}]}] + ([{"choices": [{"delta": {"tool_calls": [tc]}}]}] if tc else []):
            self.wfile.write(f"data: {json.dumps(c, ensure_ascii=False)}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")


srv = ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()


class FakeS:
    def get(self, *k): return {} if k[0] == "tools" else None


class Host:
    def __init__(self):
        self.workspace = Workspace(None); self.toolbox = T.Toolbox(FakeS(), None); self.toolbox.hooks["workspace"] = self.workspace
        self.said, self.pushes = [], []
    def persona_name(self): return "Лира"
    def memory(self): return ""
    def llm_profile(self): return {"name": "mock", "kind": "openai", "base_url": f"http://127.0.0.1:{srv.server_port}/v1", "model": "m"}
    def max_steps(self): return 30
    def code_auto_run(self): return True
    def confirm(self, q): return True
    def ask_user(self, t, q): pass
    def announce(self, text): self.said.append(text)
    def push(self, title, text="", critical=False, file=None): self.pushes.append((title, text))
    def emit(self, *a, **k): pass


host = Host()
tm = TK.TaskManager(host)
J = lambda t: (t.dir / "журнал.md").read_text(encoding="utf-8")
after = lambda title, i: next((m["content"] for m in reversed([r for r in reqs if r["title"] == title and r["i"] == i][0]["messages"])
                               if m["role"] in ("user", "tool") and not str(m["content"]).startswith("[Состояние задачи")), "")   # 0.83: состояние — последним

done = lambda t: wait_for(lambda: t.status in ("done", "failed"))  # noqa: E731
t = tm.create("Выбралась", "Сделай страницу с фильмами"); done(t)
ok("файл не записан" in after("Выбралась", 2) and "append=true" in after("Выбралась", 2), "write_file без текста — ошибка с подсказкой, а не файл на 0 байт")
ok("(0 байт)" not in J(t), "пустых файлов в журнале нет")
ok("Зациклился" in J(t) and t.status == "done", f"зациклилась, выбралась и доделала план — «готово»: {t.status} {t.data.get('error', '')}")
t = tm.create("Недоделала", "Сделай страницу с фильмами"); done(t)
ok(t.status == "failed", f"план не доделан — по-прежнему «не выполнено»: {t.status}")
t = tm.create("Кружит", "Сделай страницу с фильмами"); done(t)
ok(t.status == "failed" and "застрял" in t.data.get("error", ""), f"не выбралась — «не выполнено»: {t.status} {t.data.get('error', '')[:80]}")
t = tm.create("Не стёрла", "Сделай страницу с фильмами"); done(t)
ok((t.dir / "outputs/kino.html").read_text(encoding="utf-8") == PAGE, "write_file без текста не стирает готовый файл")

import security  # noqa: E402
from settings import Settings  # noqa: E402
def close_on(st, logged=True):  # noqa: E302
    return security.state(SimpleNamespace(s=Settings(), account=SimpleNamespace(logged_in=lambda: logged), close=SimpleNamespace(st=st)))["flows"]["close"]["on"]
ok(close_on({"people": [], "groups": []}) is False and close_on({}) is False, "вошли в аккаунт, близких нет — на схеме их нет (№1382)")
ok(close_on({"people": [{"pid": "a"}]}) and close_on({"people": [], "groups": [{"gid": "g"}]}), "есть близкий или группа — на схеме")
ok(close_on({"people": [{"pid": "a"}]}, logged=False) is False, "не вошли — ничего не уходит")
print("ИТОГ:", "все проверки пройдены" if not fails else f"не пройдено {len(fails)}")
sys.exit(1 if fails else 0)
