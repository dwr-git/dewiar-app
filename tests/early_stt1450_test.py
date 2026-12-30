"""1.4.5 «Голос без пауз». От последнего слова до распознавания проходило 0,65–1,25 с тишины. Теперь сказанное распознаётся заранее (четверть секунды
тишины), готовый текст берётся, только если звук тот же самый; законченный по словам вопрос — конец через 0,4 с тишины, просьбы с предметом ждём
как раньше. Выключатель — audio.early. Живой замер — tools/talkbench (стенд разговора)."""
import os, sys, tempfile, threading, time, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
tmp = Path(tempfile.mkdtemp())
for k in ("CONFIG", "STATE", "DATA", "CACHE"):
    os.environ[f"XDG_{k}_HOME"] = str(tmp / k)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import ears_turns as T  # noqa: E402
YES = ["Сколько времени?", "Какая сегодня погода", "А чем ты сегодня занималась?",  "Кто такой Пушкин?", "Спасибо", "Как тебя зовут", "который час", "Подскажи, какой сегодня день?",
       "Кто написал Войну и мир?"]
NO = """Напомни мне завтра|Напомни завтра в шесть|Запиши расходы|Найди мне в интернете|Поставь будильник на семь утра|Привет|Лира, привет|Купи молоко|Как|Что это за|Где у меня|Расскажи сказку|Добавь в список хлеб
Я сегодня ходил в магазин|Сколько стоит|Когда я поеду в|Напиши маме, что я||Какие у меня дела на|Я думаю, что|открой|открой калькулятор|включи свет|выключи музыку|включи радио|сделай громче|да|нет|дальше|хватит|следующую
когда мама позвонит|как освобожусь через час|можешь записать в список|ты можешь поставить будильник?|сколько будет пять плюс|сколько будет пять плюс?|двадцать пять умножить|где находится ближайшая|где находится ближайшая?
а как насчёт|а как насчёт пиццы?|кто такой Александр|почему сегодня так|что ты думаешь про|какая у нас|знаешь что?|когда приедет мама?|как называется""".replace("\n", "|").split("|")
ok(all(T.closed(x) for x in YES) and not any(T.closed(x) for x in NO), f"законченные фразы: {[x for x in YES if not T.closed(x)]} / {[x for x in NO if T.closed(x)]}")


class E(T.__dict__[next(n for n, c in T.__dict__.items() if isinstance(c, type) and hasattr(c, "_early_start"))]):
    def __init__(self, **au):
        self.a = {"turns": True, "early": True, "end_silence_auto": True, "end_silence_extra": 0, **au}
        self.s = types.SimpleNamespace(get=lambda *k: self.a.get(k[1]) if k[0] == "audio" else None)
        self.pending_confirm, self.tasks = None, types.SimpleNamespace(waiting=lambda: None)
        self.utt_id, self.state, self.calib, self.vosk_wake_check, self.vosk_stt = 5, "listening", None, -1, None
        self.wake_time, self.follow_up_until, self.aliases, self.n = -1e9, 1e12, {}, 0
        self.stt = types.SimpleNamespace(name="t", transcribe=self.tr)
    def current_stt(self): return self.stt
    def tr(self, pcm): self.n += 1; time.sleep(self.lag); return self.said
    lag, said = 0.0, "Какая сегодня погода?"


U = [bytes([i]) * 4 for i in range(40)]
CUT = b"".join(U[:38])                                      # 8 кадров тишины, хвост — 6
now = time.monotonic()
e = E(); e._early_start(U, 8, 20, now - 1, now); e._early["done"].wait(2)
ok(e.n == 1 and e._end_soon(20, 13, 20) == 13 and e._end_soon(20, 12, 20) == 20, "вопрос понятен — конец через 0,42 с, раньше — нет")
ok(e._early_take(e.stt, CUT) == "Какая сегодня погода?" and e.n == 1 and e._early_take(e.stt, CUT) is None, "готовый текст — тот же звук, второй раз не распознаём")
e = E(); e._early_start(U, 8, 20, now - 1, now)
ok(e._early_take(e.stt, CUT + b"x") is None, "звук другой (договорил, склеили) — распознаём как обычно")
e = E(); e._early_start(U, 8, 20, now - 1, now); e._early["done"].wait(2)
ok(e._end_soon(27, 13, 20) == 20, "после паузы заговорил снова — заготовка не в счёт")
e._early_start(U, 8, 27, now - 1, now); e._early["done"].wait(2); e._early_start(U, 8, 33, now - 1, now); e._early["done"].wait(2); e._early_start(U, 8, 39, now - 1, now)
ok(e.n == 3, f"не больше трёх заготовок на фразу: {e.n}")
e = E(); e.said = "Напомни мне завтра"; e._early_start(U, 8, 20, now - 1, now); e._early["done"].wait(2)
ok(e._end_soon(20, 13, 20) == 20, "просьбу могут договорить — ждём как раньше")
for au, w in (({"end_silence_extra": 300}, "человек говорит с паузами"), ({"end_silence_auto": False}, "пауза задана вручную")):
    e = E(**au); e._early_start(U, 8, 20, now - 1, now); e._early["done"].wait(2)
    ok(e._end_soon(20, 13, 20) == 20 and e._early_take(e.stt, CUT), f"{w} — конец не торопим, но текст готов заранее")
e = E(early=False); e._early_start(U, 8, 20, now - 1, now)
ok(e.n == 0 and e._early_take(e.stt, CUT) is None, "выключатель")
e = E(); e.follow_up_until = 0; e._early_start(U, 8, 20, now - 1, now)
ok(e.n == 0, "не по имени и не продолжение — чужую речь заранее не распознаём")
e = E(); e.state = "speaking"; e._early_start(U, 8, 20, now - 1, now)
ok(e.n == 0, "пока сама говорит — нет")
e = E()
C = lambda u, **k: types.SimpleNamespace(cfg={"base_url": u, **k})     # noqa: E731
ok([e._early_ok(C(*x[:1], **x[1])) for x in (("https://dewiar.pro/dwrapp/cloud.php?p=", {"cloud": True}), ("https://dewiar.pro/dwrapp/cloud.php?p=", {}), ("http://192.168.1.4:8000/v1", {}), ("http://localhost:9000/v1", {}),
    ("https://api.openai.com/v1", {}), ("https://api.groq.com/openai/v1", {}), ("http://10.evil.com/v1", {}))] == [True, True, True, True, False, False, False], "чужой платный ключ на лишние запросы не тратим")


def boom(pcm): raise RuntimeError("нет сети")


e = E(); e.stt.transcribe = boom; e._early_start(U, 8, 20, now - 1, now); e._early["done"].wait(2)
try:
    e._early_take(e.stt, CUT); r = "нет ошибки"
except RuntimeError as x:
    r = str(x)
ok(r == "нет сети", "заготовка упала — та же ошибка сразу, второй раз молчащий сервер не ждём")
e = E(); e.lag = 5; e._early_start(U, 8, 20, now - 1, now)
ok(e._early_take(e.stt, CUT) and e.n == 1, "медленный сервер — дождались того же запроса, второго нет")
e = E(); e._stt_took = 1.5; e._early_start(U, 8, 20, now - 1, now)
ok(e.n == 0, "медленный компьютер — без лишнего распознавания")
e = E(); e.stt.cfg = {"base_url": "https://dewiar.pro/x", "cloud": True}; e._early_start(U, 8, 20, now - 1, now); a = e.n
e._early_start(U, 12, 20, now - 1, now); e._early["done"].wait(2); e._early_start(U, 12, 27, now - 1, now)
ok(a == 0 and e.n == 1, f"облако — позже и один раз на фразу: {a}, {e.n}")
e = E(); e._early_start(U, 8, 20, now - 1, now); e._early["done"].wait(2); e.pending_confirm = {"x": 1}
ok(e._end_soon(20, 13, 20) == 20, "ждём подтверждения — «да… но не сейчас» не обрываем")

# ---- соединение с распознаванием
import http.server  # noqa: E402
import stt as S  # noqa: E402
conns, served = set(), []


class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"])); conns.add(self.client_address); served.append(1)
        b = b'{"text": "ok"}'
        self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        if len(served) == 3:
            self.close_connection = True                   # сервер молча закрыл — следующая фраза не должна пропасть


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
    os.environ.pop(k, None)
r = S.RemoteSTT({"base_url": f"http://127.0.0.1:{srv.server_port}/v1"})
out = [r.transcribe(b"\0\0" * 800) for _ in range(3)]
time.sleep(0.2)
out += [r.transcribe(b"\0\0" * 800) for _ in range(2)]
ok(out == ["ok"] * 5 and len(conns) == 2, f"фразы идут по одному соединению, закрытое — новым: {len(conns)} на {len(out)}")
th = [threading.Thread(target=lambda: out.append(r.transcribe(b"\0\0" * 800))) for _ in range(4)]
[t.start() for t in th]; [t.join() for t in th]
ok(out == ["ok"] * 9, "четыре фразы разом — все распознаны")
print("ИТОГ:", "всё прошло" if not fails else f"{len(fails)} ошибок")
sys.exit(1 if fails else 0)
