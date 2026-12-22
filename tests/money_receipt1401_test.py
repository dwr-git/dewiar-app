"""№1401, №1402 (09.12, телефон, владелец: «с простейшими вещами не справляется… опыт ужасающе плохой»). Цепочка из жизни:
фото чека + «Запиши в расходы» — модель вызвала запись без суммы, второй круг упал «HTTP 400»; голосом «Запиши в расходы» —
заметка «В расходы»; «а почему в заметки, это же чек» — модель записала 13,71 за столовую из разговора семичасовой давности
(дубль); «2 руб 70 коп на минералку, 37 руб до магазина, не 37 а 27» — одна трата из двух и пометка «минералку до магазина не а».

Слой «Деньги» классами (разбор фраз — data/money_phrases.json и tests/money_layer1207_test.py):
1) сумма — только из слов человека (эта просьба, прошлый обмен за 10 минут) или с чека: money.grounded / DewiarMoney.grounded —
   одинаково на компьютере и телефоне; model money_add без такой суммы не записывается (tools_money, 09-brain-ask);
2) «запиши в расходы» без суммы — op "ask": спросить сумму (и следующий ответ — трата) или прочитать недавнее фото чека;
   заметкой не становится (capture / noteparse);
3) чек читает программа одним вопросом к модели со зрением (RECEIPT_ASK — один текст на обеих сторонах, receipt_of /
   receiptOf — один разбор ответа); телефон держит модель со зрением весь ход, пока в нём фото (было: 400 на втором круге)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import money as M  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


MP = str(ROOT / "android/assets/www/moneyparse.js")


def node(js, *args):
    r = subprocess.run(["node", "-e", js, *args], capture_output=True, text=True, timeout=60)
    if r.returncode:
        print(r.stderr[:500])
    return json.loads(r.stdout or "null")


# ---------- 1) сумма названа человеком — класс ----------
G = [  # (сумма, тексты, названа ли)
    (13.71, ["а почему в заметки это же расходы это чек"], False),
    (13.71, ["я прикреплял чек потратил на магазин ты записала два раза"], False),
    (26, ["Добавь в расходе 26 руб потратил на магазин"], True),
    (13.71, ["13 71 потратил на столовую"], True),
    (13.71, ["потратил на столовую 13 руб 71 коп"], True),
    (8.5, ["купил кофе за восемь пятьдесят"], True),
    (1500, ["потратил полторы тысячи на подарок"], True),
    (2000, ["заплатил 2.000 руб за интернет"], True),
    (3000, ["перевёл 3к за квартиру"], True),
    (27, ["37 руб до магазина не 37 а 27"], True),
    (2.7, ["2 руб 70 коп на минералку"], True),
    (13.71, ["да", "Записать 13,71 руб. за столовую?"], True),      # подтверждение на вопрос модели — прошлый обмен
    (45, ["да"], False),
    (15, ["3 кофе по 5 рублей"], True),                            # честно посчитано из названного
    (2140, ["890 на кафе и ещё 1250"], True),
    (1200, ["тысяча двести за свет запиши"], True),
    (21, ["вот выписка", "Записано… Файл: Евроопт 21,00 BYN"], True),    # сумма из итога действия этого хода (файл, почта)
]
py = [M.grounded(a, *t) for a, t, _ in G]
js = node(f"const M=require({MP!r});const G=JSON.parse(process.argv[1]);console.log(JSON.stringify(G.map(g=>M.grounded(g[0],...g[1]))))",
          json.dumps([[a, t] for a, t, _ in G], ensure_ascii=False))
for (a, t, want), p, j in zip(G, py, js or [None] * len(G)):
    ok(p == want and j == want, f"сумма {a} {'названа' if want else 'НЕ названа'} в «{' / '.join(t)}» — компьютер {p}, телефон {j}")

# money_add модели на компьютере: суммы нет в словах — не записано; есть — записано; картинка в ходе — не проверяем
import tools_money as TM  # noqa: E402


class Money:
    def __init__(self):
        self.rows = []

    def currency(self):
        return "BYN"

    def summary(self, s, e):
        return {"count": 0}

    def twin(self, *a, **k):
        return None

    def add(self, kind, amount, cur, cat, note, day, said=None):
        it = {"id": len(self.rows) + 1, "kind": kind, "amount": float(amount), "currency": cur or "BYN", "category": cat or "Другое",
              "note": note, "date": day or date.today().isoformat()}
        self.rows.append(it)
        return it


mo = Money()
try:
    r = TM.t_money_add({"kind": "expense", "amount": 13.71, "category": "Кафе и рестораны", "note": "столовая"},
                       {"money": mo, "money_ground": lambda: ["а почему в заметки это же расходы это чек"]})
except TM.ToolError as e_:
    r = "Ошибка: " + str(e_)
ok(not mo.rows and str(r).startswith("Ошибка: не записано — суммы"),
   f"компьютер: модель пишет трату, которой человек не называл, — не записано, и это ошибка для журнала хода: {str(r)[:60]}")
r = TM.t_money_add({"kind": "expense", "amount": 26, "category": "Продукты", "note": "магазин"},
                   {"money": mo, "money_ground": lambda: ["Добавь в расходы 26 руб на магазин"]})
ok(len(mo.rows) == 1 and str(r).startswith("Записано"), "компьютер: сумма названа — записано")
r = TM.t_money_add({"kind": "expense", "amount": 27.1, "category": "Продукты", "note": "Евроопт"}, {"money": mo, "money_ground": lambda: None})
ok(len(mo.rows) == 2, "компьютер: в ходе картинка (или вопрос не от человека) — сумму не проверяем")
# _money_ground: итоги действий хода — да, отказ money_add и денежные отчёты — нет; задача — не проверяем
import engine as EN  # noqa: E402
import tools_base as TB  # noqa: E402
g = EN.Engine.__new__(EN.Engine)
g._turn_text, g._turn_images, g.history, g.last_turn_time = "занеси трату", False, [], 0
g.turn = type("T", (), {"done_calls": [{"name": "read_file", "result": "Евроопт 21,00"},
                                       {"name": "money_add", "result": "Ошибка: не записано — суммы 42 нет в словах человека"},
                                       {"name": "money_report", "result": "столовая 13,71"}]})()
gr = g._money_ground()
ok(M.grounded(21, *gr) and not M.grounded(42, *gr) and not M.grounded(13.71, *gr), f"компьютер: сумма из файла хода — да; из отказа и отчёта — нет: {gr}")
TB.CALL.task = True
ok(g._money_ground() is None, "компьютер: действие «Задачи» — сумму не проверяем (материалы задачи)")
TB.CALL.task = False

# ---------- 3) чек: один вопрос, один разбор ответа ----------
src = (ROOT / "android/assets/www/moneyparse.js").read_text(encoding="utf-8")
js_ask = node(f"const M=require({MP!r});console.log(JSON.stringify(M.RECEIPT_ASK))")
ok(js_ask == M.RECEIPT_ASK, "вопрос о чеке — один текст на компьютере и телефоне")
today = date.today()
OUT = [
    ('Вот: {"receipt": true, "total": "27,10", "currency": "BYN", "shop": "Евроопт", "date": "%s", "items": ["молоко", "хлеб"]}' % today.isoformat(),
     {"amount": 27.1, "category": "Продукты", "note": "Евроопт", "date": today.isoformat()}),
    ('```json\n{"receipt": true, "total": 115.3, "currency": "", "shop": "", "date": "", "items": ["кофе латте"]}\n```',
     {"amount": 115.3, "category": "Кафе и рестораны", "currency": "BYN", "date": today.isoformat()}),
    ('{"receipt": true, "total": 12, "currency": "USD", "shop": "Аптека", "date": "%s", "items": []}' % (today + timedelta(days=3)).isoformat(),
     {"amount": 12, "currency": "USD", "category": "Здоровье", "date": today.isoformat()}),       # дата из будущего — сегодня
    ('{"receipt": true, "total": 9.5, "shop": "Санта", "date": "%s"}' % (today - timedelta(days=1)).isoformat(),
     {"amount": 9.5, "category": "Продукты", "date": (today - timedelta(days=1)).isoformat()}),  # вчерашний чек — вчерашним днём
    ('{"receipt": true, "total": 5, "date": "2019-01-01"}', {"amount": 5, "date": today.isoformat()}),          # старая дата — сегодня
    ('{"receipt": false}', None),
    ('{"receipt": true, "total": 0}', None),
    ('Это фотография кота.', None),
]
py_r = [M.receipt_of(o, "BYN") for o, _ in OUT]
js_r = node(f"const M=require({MP!r});const O=JSON.parse(process.argv[1]);console.log(JSON.stringify(O.map(o=>M.receiptOf(o,'BYN'))))",
            json.dumps([o for o, _ in OUT], ensure_ascii=False))
for (o, want), p, j in zip(OUT, py_r, js_r or [None] * len(OUT)):
    good = (p is None and j is None) if want is None else (p and j and all(
        (abs(float(p[k]) - v) < 0.001 and abs(float(j[k]) - v) < 0.001) if k == "amount" else (p[k] == v and j[k] == v) for k, v in want.items()))
    ok(bool(good), f"ответ о чеке «{o[:50]}…» — {want}: компьютер {p and {k: p[k] for k in ('amount', 'category', 'date')}}, телефон {j and {k: j[k] for k in ('amount', 'category', 'date')}}")

# ---------- 2) компьютер: «запиши в расходы» — спросить; ответ — трата; фото чека — прочитать программой ----------
import acts_day as AD  # noqa: E402

said = []


class E(AD.DayActsMixin if hasattr(AD, "DayActsMixin") else object):
    pass


cls = next(c for c in vars(AD).values() if isinstance(c, type) and hasattr(c, "_money_cmd"))
e = cls.__new__(cls)
e.money = mo
e._default_currency = lambda: "BYN"
e._say_quick = lambda msg, text, via=None, **k: said.append(msg)
e.emit = lambda *a, **k: None
n0 = len(mo.rows)
ok(e._money_cmd("Запиши в расходы") and said[-1].startswith("Какую сумму записать") and len(mo.rows) == n0,
   f"компьютер: «Запиши в расходы» — спросить сумму, ничего не записывая: {said[-1:]}")
ok(e._money_cmd("26 рублей магазин") and len(mo.rows) == n0 + 1 and mo.rows[-1]["amount"] == 26,
   f"компьютер: ответ «26 рублей магазин» — трата: {said[-1:]}")
ok(not e._money_cmd("26 рублей магазин"), "компьютер: ожидание суммы — одно: второй раз та же фраза не трата")
# ревью 1.1.65: в окне ожидания суммы другие просьбы — не трата и не новый вопрос о сумме
for q in ("как дела?", "напомни через 5 минут позвонить маме", "поставь будильник на 7 30", "сколько я потратил сегодня",
          "запиши в заметки купить 2 батона", "через 5 минут перезвоню", "в 8 вечера", "купи 2 батона"):
    e._money_cmd("Запиши в расходы")
    n2, s2 = len(mo.rows), len(said)
    got = e._money_cmd(q)
    ok(len(mo.rows) == n2 and not (got and said[-1].startswith("Какую сумму")), f"компьютер: ждём сумму, а сказали «{q}» — не трата и не вопрос о сумме")
e._money_wait = 0
# №1374 (ревью 1.1.66): «отлично, добавь в мои расходы» сразу после «чек из Евроопта, итого 21 руб.» — решает модель
e.history = [{"role": "user", "content": "что на чеке?"}, {"role": "assistant", "content": "Чек из Евроопта, итого 21 руб."}]
e.last_turn_time = time.monotonic()
ok(e._money_cmd("отлично, добавь в мои расходы") is False, "компьютер: сумма только что прозвучала — «добавь в расходы» решает модель, без вопроса о сумме")
e.history, e.last_turn_time = [], 0
e.vision_ask = lambda b64, prompt, system: '{"receipt": true, "total": 27.10, "currency": "BYN", "shop": "Евроопт", "date": "", "items": ["молоко"]}'
ok(e._receipt_cmd("Запиши в расходы", ["AAAA"]) and abs(mo.rows[-1]["amount"] - 27.1) < 0.001 and "по чеку" in said[-1],
   f"компьютер: фото чека + «Запиши в расходы» — итог чека записан программой: {said[-1:]}")
e.vision_ask = lambda b64, prompt, system: '{"receipt": false}'
n1 = len(mo.rows)
ok(e._receipt_cmd("запиши чек", ["AAAA"]) and len(mo.rows) == n1 and "назовите сумму" in said[-1], "компьютер: итога на фото не видно — честно, спросить сумму")
ok(not e._receipt_cmd("что на этой картинке?", ["AAAA"]), "компьютер: картинка без просьбы о трате — не чек (ответит модель)")

# ---------- телефон: то же живьём ----------
from playwright.sync_api import sync_playwright  # noqa: E402

www = Path(tempfile.mkdtemp()) / "www"
shutil.copytree(ROOT / "android/assets/www", www)
shutil.copy(ROOT / "ui/assets/entities.js", www / "entities.js")
for f in ("i18n.data.js", "i18n.tx.js", "i18n.js"):
    shutil.copy(ROOT / "ui/assets" / f, www / f)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page()
    errs = []
    pg.on("pageerror", lambda x: errs.append(str(x)))
    pg.goto((www / "index.html").as_uri())
    pg.wait_for_timeout(800)
    run = "async (q) => { const r = await quick(q); return { r, m: money(), notes: notes().map(n => n.title) }; }"
    pg.evaluate("() => { saveMoney([]); mqWait = 0; lastPics = null; }")
    r = pg.evaluate(run, "Запиши в расходы")
    ok(r["r"] and r["r"]["say"].startswith("Какую сумму записать") and not r["m"] and "В расходы" not in r["notes"],
       f"телефон: «Запиши в расходы» — спросить сумму, не заметка: {r['r']}")
    r = pg.evaluate(run, "26 рублей магазин")
    ok(len(r["m"]) == 1 and r["m"][0]["amount"] == 26, f"телефон: ответ «26 рублей магазин» — трата: {r['r']}")
    for q in ("как дела?", "напомни через 5 минут позвонить маме", "поставь будильник на 7 30"):
        pg.evaluate(run, "Запиши в расходы")
        r = pg.evaluate(run, q)
        ok(len(r["m"]) == 1 and not ((r["r"] or {}).get("say") or "").startswith("Какую сумму"),
           f"телефон: ждём сумму, а сказали «{q}» — не трата и не вопрос о сумме: {r['r']}")
    pg.evaluate("() => { mqWait = 0; }")
    r = pg.evaluate("""async () => { history.push({ role: "user", content: "что на чеке?" }, { role: "assistant", content: "Чек из Евроопта, итого 21 руб.", t: Date.now() });
      const x = await quick("отлично, добавь в мои расходы"); history.splice(0); return x; }""")
    ok(r is None, f"телефон: сумма только что прозвучала — «добавь в расходы» решает модель (№1374): {r}")
    r = pg.evaluate(run, "Запиши в расход 2 руб 70 коп на минералку 37 руб до магазина не 37 а 27")
    ok(len(r["m"]) == 3 and abs(r["m"][1]["amount"] - 2.7) < 0.001 and r["m"][2]["amount"] == 27 and "не а" not in (r["r"] or {}).get("say", ""),
       f"телефон: две траты с поправкой — 2,70 и 27: {(r['r'] or {}).get('say')}")
    # фото чека: llmStream подменён — ответ модели о чеке; модель со зрением после чтения возвращается
    pg.evaluate("""() => { window.__asked = null; visionModel = async () => "vis-model";
      llmStream = async (msgs) => { window.__asked = { model: modelOnce, text: msgs[1].content[0].text, img: msgs[1].content[1].image_url.url };
        return { text: '{"receipt": true, "total": 27.10, "currency": "BYN", "shop": "Евроопт", "date": "", "items": ["молоко"]}' }; }; }""")
    pg.evaluate("() => { S.llm.cloud = true; }")
    r = pg.evaluate("async () => { saveMoney([]); modelOnce = ''; const x = await receiptQuick('Запиши в расходы', ['data:image/jpeg;base64,AAAA']); return { x, m: money(), asked: window.__asked, after: modelOnce }; }")
    ok(r["x"] and r["x"]["say"].startswith("По чеку:") and len(r["m"]) == 1 and abs(r["m"][0]["amount"] - 27.1) < 0.001
       and r["asked"]["model"] == "vis-model" and r["asked"]["text"].startswith("На фото — кассовый чек?") and r["after"] == "",
       f"телефон: чек читает программа моделью со зрением и записывает итог: {r['x']}")
    pg.evaluate("() => { lastPics = { urls: ['data:image/jpeg;base64,AAAA'], at: Date.now() }; saveMoney([]); }")
    r = pg.evaluate(run, "Запиши в расходы")
    ok(len(r["m"]) == 1 and (r["r"] or {}).get("say", "").startswith("По чеку:"), f"телефон: голосом «Запиши в расходы» после фото чека — читает тот чек: {r['r']}")
    # модель пишет трату, которой человек не называл
    r = pg.evaluate("""() => { history.push({ role: "user", content: "13 71 потратил на столовую" }, { role: "assistant", content: "Записала.", t: Date.now() - 7 * 3600e3 });
      return [moneyGrounded(13.71, "а почему в заметки это же расходы это чек", [{ role: "user", content: "а почему…" }]),
              moneyGrounded(13.71, "да", []),
              moneyGrounded(27.1, "запиши", [{ role: "user", content: [{ type: "text", text: "x" }, { type: "image_url", image_url: { url: "u" } }] }])]; }""")
    ok(r == [False, False, True], f"телефон: сумма из старого разговора — нет; фото в ходе — да: {r}")
    r = pg.evaluate("""() => [moneyGrounded(21, "вот выписка, занеси траты", [], [{ name: "выписка.csv", text: "Евроопт;21,00" }]),
                            moneyGrounded(21, "занеси", [{ role: "tool", name: "read_mail", content: "Письмо: Евроопт, сумма 21,00 BYN" }])]""")
    ok(r == [True, True], f"телефон: сумма из приложенного файла и из итога действия этого хода — названа: {r}")
    # ревью 1.1.65: не подтверждают сумму справка к вопросу («что было недавно» — старые траты, дата и время), отказ с той же
    # суммой и отчёт о прошлых тратах
    r = pg.evaluate("""() => [
      moneyGrounded(13.71, "а почему в заметки, это же чек", [{ role: "user", content: "а почему в заметки, это же чек\\n\\n[Справка]\\nЧТО БЫЛО НЕДАВНО: 09.12: 13 71 потратил на столовую. Сейчас среда, 9 декабря 2026, 20:22" }]),
      moneyGrounded(180, "запиши", [{ role: "user", content: "запиши\\n\\nСейчас среда, 9 декабря 2026, 20:22" }]),
      moneyGrounded(42, "запиши трату", [{ role: "tool", name: "money_add", content: "Ошибка: не записано — суммы 42 нет в словах человека" }]),
      moneyGrounded(13.71, "запиши", [{ role: "tool", name: "money_report", content: "За месяц: столовая 13,71" }])]""")
    ok(r == [False, False, False, False], f"телефон: справка, отказ и отчёт о тратах сумму не подтверждают: {r}")
    r = pg.evaluate("async () => { S.llm.cloud = false; return await receiptQuick('запиши в расходы', ['u']); }")
    ok(r is None, "телефон: своя модель или ключ — чек читает модель разговора, как раньше (не знаем, видит ли она картинки)")
    ok(not errs, f"без ошибок страницы: {errs[:2]}")
    b.close()

app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok('c.name === "money_add" && !moneyGrounded(' in app, "телефон: money_add модели проверяется по словам человека")
ok("if (!msgs.some(m => Array.isArray(m.content) && m.content.some(x => x && x.type === \"image_url\"))) modelOnce = \"\";" in app,
   "телефон: модель со зрением — весь ход, пока в нём фото (было: 400 на втором круге)")
ok("receiptAsk ? ((await receiptQuick(" in app, "телефон: фото + «запиши в расходы» — к чтению чека программой")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
