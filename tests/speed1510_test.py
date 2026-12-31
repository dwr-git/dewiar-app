"""«Меньше тишины» (31.12, владелец: скорость). Живые отчёты: поиск спрашивал сайты по очереди — шесть секунд (№1632); «Ищу в интернете…» звучало на
шестой секунде, потому что считалось от начала действия, а не хода; погода без модели была готова через секунду, а звучала через три — голос
готовил весь ответ одним куском (№1621)."""
import os, queue, sys, threading, time, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


# --- поиск внахлёст
import httpx  # noqa: E402
import tools_web as W  # noqa: E402
PARSE = lambda text: [{"title": text, "url": "u", "snippet": ""}] if text and text != "капча" else []   # noqa: E731
ASKED = []


def eng(name, sec, text="", code=200):
    def f():
        ASKED.append(name)
        time.sleep(sec)
        return types.SimpleNamespace(status_code=code, text=text), PARSE
    return name, f


def find(*engines, fresh=True):
    if fresh:
        W._ENGINE_REST.clear(), W._ENGINE_GOOD.clear()
    ASKED.clear()
    W._engines = lambda q: list(engines)
    t = time.monotonic()
    try:
        r = W.search_engines("q")
    except httpx.HTTPError as e:
        r = e
    return r, time.monotonic() - t


W.HEDGE_S = 0.3
r, s = find(eng("А", 3, "поздно"), eng("Б", 0.1, "нашёл"))
ok(r[1] == "Б" and s < 0.8, f"первый молчит — через {W.HEDGE_S} с спрошен второй, ждали {s:.2f} с, а не три")
r, s = find(eng("А", 0.05, "", 202), eng("Б", 0.05, ""), eng("В", 0.05, "нашёл"))
ok(r[1] == "В" and s < 0.28, f"отказ и пустая страница — следующий сразу: {s:.2f} с")
r, s = find(eng("А", 0.01, "а"), eng("Б", 0.01, "б"))
ok(r[1] == "А" and ASKED == ["А"], "первый нашёл сразу — остальных не трогаем")
r, s = find(eng("А", 0.45, "первый"), eng("Б", 5, "б"))
ok(r[1] == "А" and s < 0.7, "первый ответил, пока второй думает, — берём первого")
r, s = find(eng("Б", 0.01, "", 202), eng("В", 0.01, "нашёл"))
r, s = find(eng("Д", 0.01, "д"), eng("В", 0.01, "нашёл"), fresh=False)
ok(r[1] == "В" and ASKED == ["В"], "следующий поиск — с того, кто нашёл в прошлый раз")
W._ENGINE_GOOD["t"] -= 1900
r, s = find(eng("Д", 0.01, "д"), eng("В", 0.01, "нашёл"), fresh=False)
ok(r[1] == "Д", "через полчаса — снова с начала списка: первый мог исправиться")
r, s = find(eng("А", 1.2, "а"), eng("Б", 1.2, "б"), eng("В", 0.01, "в"))
ok(ASKED == ["А", "Б"], f"разом не больше двух: {ASKED}")
r, s = find(eng("А", 0.01, "", 202), eng("Б", 0.01, ""))
ok(r == ([], "Б"), "у всех пусто — честное пусто")
r, s = find(eng("А", 0.05, "", 403), eng("Б", 0.01, "", 500))
ok(isinstance(r, httpx.HTTPError) and "А" in str(r), f"все отказали — причина первого: {r}")

# --- «Ищу…» — на третьей секунде хода, а не действия
import act_cue  # noqa: E402
from engine_answer import AnswerMixin  # noqa: E402
from engine_base import Turn  # noqa: E402
import latency  # noqa: E402
act_cue.ACT_CUE_S = 1.0


class E(AnswerMixin):
    def __init__(self):
        self.s = types.SimpleNamespace(get=lambda *a: None)
        self.lat = latency.Latency()


act_cue.ACT_LATE_S = 4.0


def cue(thought, *names, acting=True):
    e, t, q = E(), Turn(1), queue.Queue()
    e.turn = t
    e.lat.start()
    t.t0 -= thought
    t1 = time.monotonic()
    for n in names:
        e._act_cue_arm(t, n, q)
    t._acting = acting
    try:
        return q.get(timeout=1.6), time.monotonic() - t1, e.lat.done()
    except queue.Empty:
        return None, 9, None


p, s, rec = cue(3, "web_search")
ok(p == "Ищу в интернете…" and 0.5 < s < 0.8, f"модель думала три секунды — «Ищу…» через {s:.2f} с после начала поиска, а не через целый порог")
p, s, _ = cue(0, "web_search")
ok(p and s > 0.95, f"действие началось сразу — ждём как раньше ({s:.2f} с)")
p, s, _ = cue(3, "calendar_list", acting=False)
ok(p and 0.9 < s < 1.3, f"действие уже кончилось — не торопимся перебивать ответ: через {s:.2f} с, на поздней отметке")
ok(cue(3, "more_tools", "weather")[0] == "Смотрю погоду…", "первым было служебное действие — о следующем всё равно скажет")
ok(rec.get("cue") == 1 and latency.Latency.summary([rec])["cue_n"] == 1, "в замере видно, что первым звучало «Ищу…», а не ответ")

# --- готовый ответ — частями
from llm_speech import say_parts  # noqa: E402
T = "Псков, сейчас плюс 2°, пасмурно, ощущается как минус 1, ветер 13 км/ч. Днём от плюс 1 до плюс 3°, морось, осадки 82%."
P = say_parts(T)
ok(len(P) == 2 and P[0].endswith("км/ч.") and " ".join(P) == T, f"по предложениям, ничего не потеряно: {P}")
for x in ("Да.", "Готово: в 7:30 разбужу", "Адрес: г. Минск, ул. Немига, д. 12, корп. 3, позвонить И. П. Сидорову", "1. Хлеб 2. Молоко 3. Сыр", "Хорошо. Напомню завтра."):
    ok(say_parts(x) == [x], f"целиком: {x}")
from acts_quick import QuickMixin  # noqa: E402
said = []


class Q(QuickMixin):
    def __init__(self):
        self.history, self.turn_n, self.turn, self._turn_lock = [], 0, None, threading.Lock()
        self.s = types.SimpleNamespace(get=lambda *a: 0)
        self._g, self.emit, self._cancel_locked, self._conv_after, self.set_state = (lambda m: m), (lambda *a, **k: None), (lambda: None), (lambda **k: None), (lambda s: None)
        self.radio = None

    def _speak_worker(self, turn, q):
        while (x := q.get()) is not None:
            said.append(x)


Q()._say_quick(T, "какая погода", keep=False)
time.sleep(0.3)
ok(said == P, f"готовый ответ уходит голосу по предложениям: {said}")

# --- размер окна модели: ответ его не ждёт
import http.server  # noqa: E402
import llm  # noqa: E402
GOT, WIN = [], [8000]


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        GOT.append(self.path)
        time.sleep(0.3)
        ok_ = self.path == "/v1/models"
        b = ('{"data": [{"id": "m", "max_model_len": %d}]}' % WIN[0]).encode() if ok_ else b"{}"
        self.send_response(200 if ok_ else 404), self.send_header("Content-Length", str(len(b))), self.end_headers(), self.wfile.write(b)


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ["no_proxy"] = os.environ["NO_PROXY"] = "*"
prof = {"kind": "openai", "base_url": f"http://127.0.0.1:{srv.server_port}/v1", "model": "m"}


def ask(**k):
    t_ = time.monotonic()
    return llm.context_window(prof, **k), time.monotonic() - t_


w, s = ask(wait=False)
ok(w is None and s < 0.1, f"«Рентген» размер окна не ждёт: {s:.2f} с (было три запроса подряд — отчёты 1620, 1621, 1632)")
ask(wait=False)
time.sleep(1.3)
ok(ask(wait=False)[0] == 8000 and len(GOT) == 3, f"узнали в фоне, один раз: {GOT}")
key = next(iter(llm._ctx_cache))
llm._ctx_cache[key], WIN[0] = (8000, time.monotonic() - 700), 16000
w, s = ask()
ok(w == 8000 and s < 0.6, f"прошло 10 минут, сервер медленный — прежнее число, новое в фоне ({s:.2f} с)")
time.sleep(1.3)
ok(ask()[0] == 16000, "и в следующий раз — новое")
good, prof["base_url"] = prof["base_url"], prof["base_url"].replace(str(srv.server_port), "9")
llm._ctx_cache[(prof["base_url"], "m")] = (4096, time.monotonic() - 700)
ask(), time.sleep(0.3)
ok(ask()[0] == 4096, "сервер не ответил — известное окно не забываем")
prof["base_url"] = good
llm._ctx_cache.clear()
ok(ask()[0] == 16000, "первый раз для своей модели — ждём: от окна зависит, что влезет")
src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok("ctx_window=context_window(prof, wait=False)" in src, "перед запросом к модели — без ожидания")
print("—" * 40)
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
