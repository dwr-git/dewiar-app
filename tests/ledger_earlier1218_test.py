"""Стенд 18.12 (live_list_tomorrow и ещё три сценария за прогон): «Напомни завтра в 16 забрать заказ» поставила программа без
модели, потом «Привет, как дела?» — «…только что записала тебе напоминание на завтра» и поправка «Поправлюсь: на самом деле не
сделано», хотя напоминание стоит. Модель-проверка не верила «Раньше в разговоре». Слой — «Каркас хода» (core/ledger.py,
телефон 24-ledger.js): просьбы сделать сейчас нет, а каждое «сделала» подкреплено удавшимся действием того же рода раньше в
разговоре (и быстрой командой) — правда видна программе. Класс: после напоминания, траты, заметки; с просьбой сделать — сверка
только с этим ходом; другого рода («отправила маме») — к модели, как раньше."""

import os, shutil, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
TESTS = Path(__file__).resolve().parent
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


def free():
    import socket
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


LLM = free()
tmp = Path(tempfile.mkdtemp())
www = tmp / "www"
shutil.copytree(ROOT / "android/assets/www", www)
shutil.copy(ROOT / "ui/assets/entities.js", www / "entities.js")
for f in ("i18n.data.js", "i18n.tx.js", "i18n.js"):
    shutil.copy(ROOT / "ui/assets" / f, www / f)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
mock = subprocess.Popen([sys.executable, str(TESTS / "mock_llm.py"), str(LLM)])
time.sleep(1)


def proxy(route):
    req = route.request
    if req.method == "OPTIONS":
        return route.fulfill(status=204, headers={"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*", "Access-Control-Allow-Methods": "*"})
    try:
        r = urllib.request.urlopen(urllib.request.Request(req.url, data=req.post_data_buffer, method=req.method,
                                                          headers={"Content-Type": "application/json"}), timeout=20)
        body, status, ctype = r.read(), r.status, r.headers.get("Content-Type", "application/json")
    except urllib.error.HTTPError as e:
        body, status, ctype = e.read(), e.code, "application/json"
    route.fulfill(status=status, body=body, headers={"Access-Control-Allow-Origin": "*", "Content-Type": ctype})



import json as _json
sys.path.insert(0, str(ROOT / "core"))
import ledger  # noqa: E402
asked = []


def call(s, u):
    asked.append(u)
    return '{"unbacked": ["записала"]}'


rem = [{"ts": 1, "q": "Напомни завтра в 16 забрать заказ", "acts": [{"name": "set_reminder", "ok": True, "title": "Напоминание"}]}]
money = [{"ts": 1, "q": "кофе 5 рублей", "acts": [{"name": "cmd:money_cmd", "ok": True, "quick": True, "title": "Деньги",
                                                   "result": "Записала расход 5 BYN — кофе."}]}]
CASES = [  # (просьба, ответ, раньше, к модели ли)
    ("Привет, как дела?", "Привет! Всё спокойно, только что записала тебе напоминание на завтра. А у тебя как?", rem, False),
    ("Лира, как ты?", "Хорошо! Напоминание про заказ я уже поставила на завтра.", rem, False),
    ("ну что там", "Трату за кофе записала, всё в порядке.", money, False),
    ("Спасибо!", "Пожалуйста! Записала, как просили.", money, False),
    ("Привет!", "Привет! Всё отлично, только что записала тебе напоминание.", rem, False),
    ("как ты?", "Хорошо, спасибо! Напоминание я тебе поставила, не волнуйся.", rem, False),
    ("кстати завтра в 10 стоматолог", "Поставила напоминание на завтра в 10 к стоматологу.", rem, True),   # новое дело — сверка с ходом
    ("у меня завтра собеседование", "Записала: завтра собеседование, напомню.", rem, True),
    ("и такси 10", "Записала расход 10 рублей.", money, True),
    ("хлеб тоже", "Записала хлеб в расходы.", money, True),                  # третий круг: короткое, но новое дело — к модели
    ("я люблю джаз", "Записала: ты любишь джаз.", rem, True),
    ("забыла про зонт", "Поставила напоминание про зонт.", rem, True),
    ("Напомни про шкаф в 9", "Записала напоминание про шкаф.", rem, True),          # просьба сделать — только этот ход
    ("Привет, как дела?", "Только что отправила маме сообщение.", rem, True),       # другого рода — к модели
    ("Привет, как дела?", "Записала напоминание.", [], True),                       # раньше ничего — к модели
]
for ask, ans, early, model in CASES:
    n0 = len(asked)
    r = ledger.check(ask, ans, [], call, early)
    ok((len(asked) > n0) == model and (bool(r) == model), f"компьютер: «{ask}» → «{ans[:44]}…»: {'к модели' if model else 'правда видна программе'}")
# ревью 1.2.0: быстрый ответ-вопрос («Какую сумму записать?») и снятие — не «поставила / записала»; другой предмет — к модели
ask_money = [{"ts": 1, "q": "Купил молоко", "acts": [{"name": "cmd:money_cmd", "quick": True, "ok": True, "result": "Какую сумму записать?"}]}]
tim = [{"ts": 1, "q": "отмени таймер", "acts": [{"name": "cmd:timer_cmd", "quick": True, "ok": True, "result": "Таймер отменён."}]}]
dup = [{"ts": 1, "q": "кофе 5", "acts": [{"name": "cmd:money_cmd", "quick": True, "ok": True, "result": "Эта трата уже записана — второй раз не пишу."}]}]
for ask, ans, early in [("кофе 5", "Записала расход 5 BYN.", ask_money), ("ну как", "Поставила таймер.", tim),
                        ("кстати в пятницу в 10 стоматолог", "Поставила напоминание на пятницу.", rem),
                        ("ну что", "Записала трату за кофе.", dup), ("а ещё хлеб 2", "Записала хлеб 2 рубля.", money)]:
    n0 = len(asked)
    ledger.check(ask, ans, [], call, early)
    ok(len(asked) > n0, f"компьютер: «{ask}» → «{ans}» после «{early[0]['acts'][0].get('result', '')[:30]}» — к модели")
ok(ledger._narrow({"name": "cmd:money_cmd"}) == "money_add" and ledger._narrow({"name": "cmd:timer_cmd"}) == "set_reminder",
   "быстрая команда в журнале — тем же родом, что действие модели")

try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 393, "height": 820}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route(f"http://127.0.0.1:{LLM}/**", proxy)
        pg.route("https://**", lambda r: r.abort())
        pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(900)
        ev = lambda js, *a: pg.evaluate(js, *a)
        for ask, ans, early, model in CASES[:-1]:
            ac = [{"name": {"cmd:money_cmd": "money_add"}.get(x["name"], x["name"]), "ok": True, "result": x.get("result", "")} for e in early for x in e["acts"]]
            q0 = early[0]["q"] if early else ""
            r = ev("""async ([ask, ans, ac, q0]) => { lgTurns = ac.length ? [{ ts: Date.now(), q: q0, acts: ac }] : []; let n = 0;
                const bad = await lgCheck(ask, ans, [], async () => { n++; return '{"unbacked": ["записала"]}'; }); return [n, bad.length]; }""", [ask, ans, ac, q0])
            ok((r[0] > 0) == model, f"телефон: «{ask}» → «{ans[:44]}…»: {'к модели' if model else 'правда видна программе'}")
        r = ev("""async () => { const out = [];
            for (const [ask, fast, ans] of [["Купил молоко", { say: "Какую сумму записать?" }, "Записала расход 5."],
                                             ["отмени таймер", { say: "Таймер отменён." }, "Поставила таймер."],
                                             ["Напомни завтра забрать заказ", { say: "Напомню завтра в 9:00: забрать заказ." }, "Поставила напоминание на пятницу про стоматолога."]]) {
              lgTurns = []; lgQuick(ask, fast); let n = 0;
              await lgCheck("ну как", ans, [], async () => { n++; return '{"unbacked": ["x"]}'; }); out.push(n); }
            return out; }""")
        ok(r == [1, 1, 1], f"телефон: ответ-вопрос, снятие и другой предмет — к модели: {r}")
        # весь ход: быстрая команда ставит напоминание, следующий ответ модели говорит о нём — без «Поправлюсь»
        ev(f"""() => {{ Object.assign(S.llm, {{ kind: "openai", base_url: "http://127.0.0.1:{LLM}/v1", model: "chat", name: "тест" }}); saveS(); }}""")
        ev("""() => { S.llm.cloud = true; lgTurns = []; window.__asked = [];
            window.llmStream = async (msgs, tools, onText) => {
              const sys = String((msgs[0] || {}).content || '');
              if (sys.startsWith('Проверка честности')) { __asked.push(msgs[1].content); return { text: '{"unbacked": ["записала напоминание"]}', calls: [] }; }
              const t = 'Привет! Всё спокойно, только что записала тебе напоминание на завтра.'; if (onText) onText(t); return { text: t, calls: [] }; };
            window.say = () => {}; }""")
        for t in ("Напомни завтра в 16 забрать заказ из пункта выдачи", "Привет, как дела?"):
            ev("(t) => ask(t)", t)
            for _ in range(40):
                pg.wait_for_timeout(250)
                if not ev("busy"):
                    break
            pg.wait_for_timeout(300)
        bot = ev("document.querySelector('#bot').textContent")
        ok(ev("lgTurns.some(e => e.acts.some(x => x.name === 'set_reminder'))"), "быстрая команда — в «Раньше в разговоре»")
        ok("Поправлюсь" not in bot and ev("__asked.length") == 0, f"правдивое «записала» после быстрой команды — без поправки: {bot[-120:]!r}")
        ok(not errs, f"без ошибок страницы: {errs[:2]}")
        b.close()
finally:
    mock.terminate()
    shutil.rmtree(tmp, ignore_errors=True)
print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
