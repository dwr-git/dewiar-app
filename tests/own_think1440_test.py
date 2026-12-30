"""Пакет 30.12, один человек, своя модель в LM Studio. №1620: «в LM Studio отвечает за несколько секунд, а тут 10–30» — наш выключатель размышлений
(chat_template_kwargs) LM Studio молча пропускает, модель думала перед каждым ответом. №1621: «как пройти от … до …» — модель искала в
интернете, сказала «открываю карту» и «вот ссылка: [вставлено в текст]»; карты и ссылки не было. Настоящее ядро, подставная LM Studio на 1234."""
import asyncio, json, os, re, shutil, socket, subprocess, sys, tempfile, threading, time, wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
PY = os.environ.get("DEWIAR_PY") or sys.executable
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import llm as L  # noqa: E402
import route as R  # noqa: E402
from quality import link_fix, links_in  # noqa: E402

# 1) кому какой выключатель
for u, w in (("http://localhost:1234/v1", True), ("http://192.168.1.5:1234/v1", True), ("http://127.0.0.1:1235/v1", True), ("http://127.0.0.1:11434/v1", True),
             ("http://127.0.0.1:8000/v1", False), ("https://dewiar.pro/dwrapp/cloud.php?p=", False), ("https://x.ru:12345/v1", False)):
    ok(L.effort_off(u) is w, f"reasoning_effort: {u} → {w}")

REQ, MODE = [], {"bad": 0}


class LM(BaseHTTPRequestHandler):
    """Как LM Studio: chat_template_kwargs пропускает; без reasoning_effort: none — сначала размышляет"""
    def log_message(self, *a):
        pass

    def _j(self, code, d):
        b = json.dumps(d).encode(); self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        self._j(200, {"data": [{"id": "google/gemma-4-e2b"}]} if self.path.endswith("/models") else [])

    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        if not self.path.endswith("/chat/completions"):
            return self._j(404, {})
        REQ.append(d)
        if MODE["bad"] and "reasoning_effort" in d:
            return self._j(MODE["bad"], {"error": MODE.get("err") or "Conflicting thinking settings"})
        q = [m for m in d["messages"] if m["role"] == "user"][-1]["content"]
        q = q if isinstance(q, str) else json.dumps(q, ensure_ascii=False)
        said = "Вот ссылка, которую я нашла: [вставлено в текст]. Приятной прогулки." if "ссылка" in q[-60:] else "Хорошо, рада поболтать."
        out = [{"reasoning_content": "думаю"}] * 3 if d.get("reasoning_effort") != "none" else []
        out += [{"content": said}]
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
        for x in out:
            self.wfile.write(f"data: {json.dumps({'choices': [{'index': 0, 'delta': x}]}, ensure_ascii=False)}\n\n".encode())
        self.wfile.write(b'data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n')


try:
    srv = ThreadingHTTPServer(("127.0.0.1", 1234), LM)
except OSError:
    print("✅ пропуск: порт 1234 занят"); sys.exit(0)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:1234/v1"


def talk(p):
    REQ.clear()
    t = "".join(e[1] for e in L.stream_events(dict({"kind": "openai", "base_url": BASE, "model": "google/gemma-4-e2b"}, **p), "s", [{"role": "user", "content": "привет"}], threading.Event(), None)
                if isinstance(e, tuple) and e[0] == "text")
    return t, list(REQ)


t, r = talk({})
ok("поболтать" in t and len(r) == 1 and r[0].get("reasoning_effort") == "none" and "chat_template_kwargs" not in r[0], f"LM Studio: без размышлений, выключатель один: {[k for k in r[0] if 'think' in k or 'reason' in k or 'kwargs' in k]}")
t, r = talk({"think": "on"})
ok(t and "reasoning_effort" not in r[0], "человек сам включил размышления — не трогаем")
for code in (400, 500):
    L._no_eff.clear(); MODE["bad"] = code
    t, r = talk({}); t2, r2 = talk({})
    ok("поболтать" in t and len(r) <= 3 and "reasoning_effort" not in r[-1] and "chat_template_kwargs" in r[-1], f"модель без выключателя ({code}) — ответ всё равно есть: {len(r)} {[sorted(set(x) - {chr(109)}) for x in r]}")
    ok(t2 and len(r2) == 1 and "reasoning_effort" not in r2[0], f"и второй раз её не просим ({code})")
MODE.update(bad=400, err="tokens to keep is greater than the context length")
L._no_eff.clear(); talk({})
ok(not L._no_eff, "отказ по другой причине (окно контекста) отметку «без выключателя» не ставит")
hist = [{"role": "user", "content": "погода"}, {"role": "assistant", "content": "", "tool_calls": [{"id": "1", "type": "function", "function": {"name": "weather", "arguments": "{}"}}]},
        {"role": "tool", "tool_call_id": "1", "content": "+3"}, {"role": "user", "content": "спасибо"}]
MODE.update(bad=400, err="reasoning_effort: none is not supported")
list(L.stream_events({"kind": "openai", "base_url": BASE, "model": "google/gemma-4-e2b"}, "s", hist, threading.Event(), [{"name": "weather", "description": "x", "parameters": {"type": "object", "properties": {}}}]))
ok(L._no_eff and BASE not in L._flat, "модель без выключателя — история действий из-за этого текстом не пишется")
import quality as QQ  # noqa: E402
ok(QQ.links_in("site_publish", "Сайт опубликован: https://dewiar.pro/s/abc") == [("Сайт опубликован", "https://dewiar.pro/s/abc")] and "act_nolink" in
   (ROOT / "core/engine_answer.py").read_text(encoding="utf-8"), f"адрес берётся из результата любого действия: {QQ.links_in('site_publish', 'Сайт опубликован: https://dewiar.pro/s/abc')}")
MODE.update(bad=0, err="")
L._no_eff.clear()

# 2) разбор просьбы о маршруте — общие фразы, компьютер и телефон
PH = json.loads((ROOT / "tests/route_ask.json").read_text(encoding="utf-8"))
cut = lambda g: g and {k: g[k] for k in ("to", "frm", "mode", "city")}
bad = [x["t"] for x in PH if cut(R.parse_ask(x["t"])) != ({k: x[k] for k in ("to", "frm", "mode", "city")} if "to" in x else None)]
ok(not bad, f"маршрут: {len(PH)} фраз, компьютер {bad}")
if shutil.which("node"):
    s = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
    js = "global.window=globalThis;" + (ROOT / "android/assets/www/routeparse.js").read_text(encoding="utf-8") + s[s.index("const LB_ONE"):s.index("const MIC =")] + "\nconst routeAsk = DewiarRoute(LBRX).ask;"
    idx = (ROOT / "android/assets/www/index.html").read_text(encoding="utf-8")
    ok(0 < idx.find('src="routeparse.js') < idx.find('src="app.js'), "routeparse.js подключён раньше app.js")
    js += "\nconst T=JSON.parse(require('fs').readFileSync(process.argv[1]));console.log(JSON.stringify(T.filter(x=>(g=>JSON.stringify(g&&{to:g.to,frm:g.frm,mode:g.mode,city:g.city}))(routeAsk(x.t))!==JSON.stringify(x.to?{to:x.to,frm:x.frm,mode:x.mode,city:x.city}:null)).map(x=>x.t)));"
    o = subprocess.run(["node", "-e", js, str(ROOT / "tests/route_ask.json")], capture_output=True, text=True)
    m_ = re.search(r"const EFFORT_OFF = (/.+?/);", s)
    ok(m_ and all(bool(re.search(m_.group(1)[1:-1].replace("\\/", "/"), u)) is L.effort_off(u) for u in ("http://10.0.0.2:1234/v1", "http://10.0.0.2:11434/v1", "http://10.0.0.2:8000/v1"))
       and s.count('NO_EFFORT = llmBase()') == 2 and '[400, 422, 500].includes(r.status) && /reasoning|think|effort/i' in s and s.count('noEffort: true') == 2, "телефон: тот же выключатель и отказ от него")
    ok(o.stdout.strip() == "[]", f"маршрут: те же фразы, телефон {o.stdout.strip()} {o.stderr[:200]}")
GEO = {"западная": (57.8100, 28.3300, "11, Западная улица, Псков"), "рокоссовского": (57.8200, 28.3000, "3, улица Рокоссовского, Псков")}


def geo(tbl):
    import urllib.parse
    def g(u, h):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(u).query)["q"][0].lower()
        return next(([{"lat": v[0], "lon": v[1], "display_name": v[2]}] for k, v in tbl.items() if k in q), [])
    return g


c = R.parse_ask("Как пройти от г. Псков, ул. Рокоссовского, 3 до улицы Западная, 11")
r = R.plan_ask(c, get=geo(GEO))
ok(r["app"] == "yandex" and "rtext=57.820000,28.300000~57.810000,28.330000&rtt=pd" in r["url"], f"оба адреса нашлись — Яндекс Карты по точкам: {r['url']}")
r = R.plan_ask(c, get=geo({"западная": (43.1, 131.9, "Западная улица, Владивосток"), "рокоссовского": GEO["рокоссовского"]}))
ok(r["app"] == "google" and "destination=" in r["url"] and "travelmode=walking" in r["url"], "нашлась улица в другом городе — не ведём пешком через страну")
r = R.plan_ask(c, get=geo({"западная": (57.8, 28.3, "Мировая улица, Псков")}))
ok(r["app"] == "google", "нашлось не то, что просили, — точке не верим")
r = R.plan_ask(R.parse_ask("как доехать от г.Псков ул Ленина 3 до г.Остров ул Ленина 5"), get=geo({}))
ok(r["a"].startswith("Псков") and "Остров" not in r["a"] and r["b"].startswith("Остров"), f"у каждого адреса свой город: {r['a']} → {r['b']}")
r = R.plan_ask(R.parse_ask("как дойти от Ленина 5 до Пушкина 10"), "Минск", get=geo({}))
ok(r["a"] == "Минск, Ленина 5" and r["b"] == "Минск, Пушкина 10", f"город не назван — из «Утра» обоим: {r['a']} → {r['b']}")
t0 = time.monotonic()
r = R.plan_ask(c, get=lambda u, h: time.sleep(8) or [])
ok(time.monotonic() - t0 < 4 and r["app"] == "google", f"геокодер молчит — ждём не дольше 3 с: {time.monotonic() - t0:.1f}")
r = R.plan_ask(R.parse_ask("построй маршрут до вокзала"), "Минск", get=geo({}))
ok(r["b"] == "Минск, вокзал" and r["mode"] == "car", f"город — из «Утра»: {r['b']}")

# 3) «вот ссылка» без ссылки
LK = links_in("web_search", "1. Яндекс Карты — Построение маршрута (https://yandex.ru/maps/route)\n2. Другое — x (https://b.ru/)")
ok(LK[0] == ("Яндекс Карты", "https://yandex.ru/maps/route"), f"адреса из поиска: {LK}")
for a in ("Вот ссылка, которую я нашла: [вставлено в текст] Я открыла тебе карту.", "Держите ссылку: [ссылка на маршрут]", "Вот ссылка."):
    x = link_fix(a, LK); y = link_fix(a, ())
    ok(x and "](https://yandex.ru/maps/route)" in x[0] and "вставлено" not in x[0] and not x[1], f"настоящая ссылка вставлена: {x and x[0]}")
    ok(y and "самой ссылки у меня нет" in y[0] and "[" not in y[0] and y[1], f"ссылки нет — так и сказано: {y and y[0]}")
for a in ("Вот ссылка: https://a.ru/x", "Вот ссылка: [карта](https://a.ru)", "Вот ссылка: ya.ru", "Ссылку пришлю позже.", "Вот список покупок [молоко]", "Вот ссылка: t.me/dewiar — нажмите «Подключить».", "Вот шаблон: Приглашаем вас по адресу [вставьте адрес] в 18:00.",
          "Отправляю ссылку Маше в Telegram.", "Даю ссылку на закон: статья 5 ФЗ-152.", "Вот ссылка на закон: статья 5 ФЗ-152.", "Вот ссылка на ваш файл: /home/anna/Отчёт.pdf", "Вот ссылка: 192.168.1.5:8080",
          "Вот ссылка: tg://resolve?domain=x", "Вот ссылка на бота: @dewiar_bot", "Вот ссылка: mysite.store/page", "Вот ссылка: example.online", "Вот ссылки на источники: Конституция, статья 41.",
          "Вот письмо: «Вот ссылка: [ссылка]»", "В Markdown ссылка пишется так: ```[ссылка](адрес)```"):
    ok(link_fix(a, LK) is None, f"не трогаем: {a[:50]}")

# 4) настоящее ядро
import websockets  # noqa: E402
tmp = Path(tempfile.mkdtemp()); (tmp / "cfg").mkdir(); (tmp / "bin").mkdir()
(tmp / "bin/xdg-open").write_text(f"#!/bin/sh\necho \"$1\" >> {tmp}/opened\n"); (tmp / "bin/xdg-open").chmod(0o755)
s0 = socket.socket(); s0.bind(("127.0.0.1", 0)); PORT = s0.getsockname()[1]; s0.close()
(tmp / "cfg/settings.json").write_text(json.dumps({"persona": "lira", "stt": {"engine": "vosk"}, "tts": {"engine": "off"}, "ui": {"welcome": "done"}, "audio": {"sounds": False, "follow_up_seconds": 0},
    "llm": {"active": "lm", "profiles": {"lm": {"name": "LM Studio", "kind": "openai", "base_url": BASE, "model": "google/gemma-4-e2b"}}}}))
with wave.open(str(tmp / "s.wav"), "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b"\0\0" * 16000 * 90)
env = dict(os.environ, DEWIAR_CONFIG_DIR=str(tmp / "cfg"), DEWIAR_STATE_DIR=str(tmp / "st"), DEWIAR_PORT=str(PORT), DEWIAR_ASSUME_AEC="1", DEWIAR_WORKSPACE_DIR=str(tmp / "ws"),
           PATH=f"{tmp}/bin:" + os.environ["PATH"])
core = subprocess.Popen([PY, str(ROOT / "core/main.py"), "--wav", str(tmp / "s.wav"), "--null-audio"], env=env, stdout=open(tmp / "log", "w"), stderr=subprocess.STDOUT)


async def live():
    ws = None
    for _ in range(300):
        await asyncio.sleep(0.2)
        if (tmp / "cfg/token").exists():
            try:
                ws = await websockets.connect(f"ws://127.0.0.1:{PORT}", max_size=None); break
            except OSError:
                pass
    await ws.send(json.dumps({"cmd": "hello", "token": (tmp / "cfg/token").read_text().strip()}))
    await asyncio.sleep(4)
    out = []
    for q in ("Как пройти от г.Псков ул Рокосовского д.3 до улицы западная д. 11", "где эта ссылка?", "как попасть в поликлинику без полиса", "расскажи что-нибудь приятное"):
        n = len(REQ); last = ""
        await ws.send(json.dumps({"id": n + 1, "cmd": "say", "args": {"text": q}}))
        t0 = time.monotonic()
        while time.monotonic() - t0 < 45:
            try:
                e = json.loads(await asyncio.wait_for(ws.recv(), 3))
            except asyncio.TimeoutError:
                if last:
                    break
                continue
            if e.get("type") == "answer" and e.get("done") and e.get("text"):
                last = e["text"]
        out.append((last, REQ[n:]))
    return out


try:
    A = asyncio.run(live())
    a, rq = A[0]
    asked = [x for x in rq if "Рокосовского" in json.dumps(x["messages"][-1], ensure_ascii=False)]
    ok("Открыла маршрут пешком" in a and "](https://" in a and not asked, f"маршрут — без модели, со ссылкой: {a[:200]}")
    op = (tmp / "opened").read_text() if (tmp / "opened").exists() else ""
    ok(op.startswith("https://") and "maps" in op, f"карта открыта: {op[:80]}")
    a, rq = A[1]
    ok("](https://" in a and "вставлено" not in a, f"«вот ссылка» — с настоящей ссылкой: {a[:200]}")
    ok(all(x.get("reasoning_effort") == "none" for x in A[3][1] if x.get("stream")) and A[3][1], f"обычный вопрос своей модели — без размышлений ({len(A[3][1])} запросов)")
    ok("аршрут" not in A[2][0] and A[2][1], f"«как попасть в поликлинику без полиса» — отвечает модель: {A[2][0][:80]}")
finally:
    core.kill(); srv.shutdown()
if fails:
    print((tmp / "log").read_text(errors="replace")[-2500:])
print("ИТОГ:", "всё прошло" if not fails else f"{len(fails)} ошибок")
sys.exit(1 if fails else 0)
