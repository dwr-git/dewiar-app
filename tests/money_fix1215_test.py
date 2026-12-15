"""Поправка и удаление трат словами (владелец 15.12, пакет 1481: «если оставил расход, а потом попытался отменить или
откорректировать, Лира не понимала и не видела его»). Из жизни: «Запиши в расходы — потратил на Гугл 20 у.е.» легло в
рубли, повтор «…20 долларов» стал второй записью; «Вафлю сегодня покупал за 2 рубля, добавь в мои расходы» — ответ-отчёт
вместо записи; «удали трату гугл», «не 20 рублей, а 20 долларов» — модель не находила запись.

Слой, а не фраза (главное правило 07.12) — классы на обеих сторонах одним разбором (money.parse ↔ DewiarMoney.parse,
набор data/money_phrases.json):
1) просьба записать в КОНЦЕ фразы («…, добавь в мои расходы») — запись, а не вопрос о расходах;
2) поправка сразу после записи — op "fix" update: «не 20 рублей, а 20 долларов», «не 20, а 25», «нет, в долларах»,
   «это были доллары», «исправь последнюю трату на 25», «поправь расход на гугл: 20 долларов»;
3) удаление названной записи — op "fix" delete: «удали трату гугл», «убери вафлю из расходов», «удали из расходов такси»;
4) программа сама находит запись и меняет её (без новой): названное «было» обязано совпасть с записью, иначе — модели;
   несколько похожих — спросить какую; ничего — модели (она ищет шире);
5) тот же предмет и та же сумма в другой валюте через минуту — это поправка валюты, а не вторая трата; та же трата
   слово в слово — «уже записана», не дубль (как у модели, money_no_dup1401).
Не трата — не трогаем: «не купил хлеб, а молоко», «не сегодня, а вчера», «удали заметку про кофе», «удали все траты»."""
import json
import os
import subprocess
import sys
import tempfile
import time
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
FIX = [  # фраза -> (act, find, was, to) | None
    ("не 20 рублей, а 20 долларов", ("update", "", [20, "BYN"], [20, "USD"])),
    ("Не 20 рублей а 20 долларов", ("update", "", [20, "BYN"], [20, "USD"])),
    ("я ошибся, не 20 рублей, а 20 долларов", ("update", "", [20, "BYN"], [20, "USD"])),
    ("ой, не 20, а 25", ("update", "", [20, None], [25, None])),
    ("не 20 рублей а 25", ("update", "", [20, "BYN"], [25, None])),
    ("не рубли, а доллары", ("update", "", [None, "BYN"], [None, "USD"])),
    ("нет, не в рублях, а в долларах", ("update", "", [None, "BYN"], [None, "USD"])),
    ("в долларах, а не в рублях", ("update", "", [None, "BYN"], [None, "USD"])),
    ("это были доллары", ("update", "", None, [None, "USD"])),
    ("нет, это в долларах", ("update", "", None, [None, "USD"])),
    ("исправь последнюю трату на 20 долларов", ("update", "", None, [20, "USD"])),
    ("измени последнюю трату на двадцать пять", ("update", "", None, [25, None])),
    ("поправь последний расход: 25", ("update", "", None, [25, None])),
    ("поменяй валюту на доллары", ("update", "", None, [None, "USD"])),
    ("исправь трату на гугл на 20 долларов", ("update", "гугл", None, [20, "USD"])),
    ("исправь трату кофе на 6", ("update", "кофе", None, [6, None])),
    ("поправь расход на гугл: 20 долларов", ("update", "гугл", None, [20, "USD"])),
    ("удали трату гугл", ("delete", "гугл", None, None)),
    ("Удали, пожалуйста, трату гугл", ("delete", "гугл", None, None)),
    ("убери гугл из расходов", ("delete", "гугл", None, None)),
    ("удали из расходов такси", ("delete", "такси", None, None)),
    ("удали расход на гугл", ("delete", "гугл", None, None)),
    ("удали запись про вафлю", None), ("отмени запись к парикмахеру", None), ("удали запись к врачу", None),
    ("отмени запись на маникюр", None), ("удали запись в дневнике", None), ("удали запись о трате на кофе", ("delete", "кофе", None, None)),
    ("убери вафлю из моих расходов", ("delete", "вафлю", None, None)),
    ("удали трату 20 рублей", ("delete", "20 рублей", None, None)),
    ("не купил хлеб, а молоко", None), ("не сегодня, а вчера", None), ("не лира а патрик", None),
    ("доллары", None), ("удали заметку про кофе", None), ("удали все траты", None), ("удали трату за вчера", None),
    ("не 5 минут, а 10", None), ("исправь заметку на завтра", None), ("это была шутка", None), ("в долларах", None),
]
FIX_PY = []
for s, want in FIX:
    g = M.parse(s, "BYN")
    got = (g["act"], g["find"], g["was"], g["to"]) if g and g.get("op") == "fix" else None
    if got != (tuple(want) if want else None) and not (got and want and list(got) == list(want)):
        FIX_PY.append((s, got))
ok(not FIX_PY, f"компьютер: поправки и удаления разобраны классом ({len(FIX)} фраз): {FIX_PY[:3]}")
JS = ("const M=require(process.argv[1]);const ph=JSON.parse(process.argv[2]);"
      "process.stdout.write(JSON.stringify(ph.map(s=>{const g=M.parse(s,'BYN');return g&&g.op==='fix'?[g.act,g.find,g.was,g.to]:null;})))")
r = subprocess.run(["node", "-e", JS, MP, json.dumps([s for s, _ in FIX], ensure_ascii=False)], capture_output=True, text=True, timeout=60)
jg = json.loads(r.stdout or "[]")
FIX_JS = [(s, jg[i] if i < len(jg) else "—") for i, (s, want) in enumerate(FIX) if (jg[i] if i < len(jg) else "—") != (list(want) if want else None)]
ok(r.returncode == 0 and not FIX_JS, f"телефон: те же {len(FIX)} фраз — так же: {FIX_JS[:3]} {r.stderr[:200]}")

# 1) просьба записать в конце фразы
TAIL = [("Вафлю сегодня покупал за 2 рубля, добавь в мои расходы", 2, "Продукты"),
        ("кофе за 5, запиши в расходы", 5, "Кафе и рестораны"),
        ("такси 12 рублей запиши в мои траты", 12, "Транспорт")]
for s, amt, cat in TAIL:
    g = M.parse(s, "BYN") or {}
    ok(g.get("op") == "add" and abs(g.get("amount", 0) - amt) < 0.01 and g.get("category") == cat, f"компьютер: «{s}» — запись {amt}, {cat}: {g}")
ok((M.parse("сколько я потратил, добавь в расходы", "BYN") or {}).get("op") != "add", "компьютер: вопрос с «добавь в расходы» без суммы — не запись")

# 2–5) программа находит запись и меняет её
import acts_day as AD  # noqa: E402
cls = next(c for c in vars(AD).values() if isinstance(c, type) and hasattr(c, "_money_cmd"))
tmp = Path(tempfile.mkdtemp())
said = []


def engine():
    e = cls.__new__(cls)
    e.money = M.Money(tmp / f"m{time.time_ns()}.json", None, lambda: "BYN")
    e._default_currency = lambda: "BYN"
    e._say_quick = lambda msg, text, via=None, **k: said.append(msg)
    e.emit = lambda *a, **k: None
    e.history, e.last_turn_time = [], 0
    return e


e = engine()
ok(e._money_cmd("Запиши в расходы - потратил на Гугл 20 у.е.") and e.money.items[-1]["currency"] == "USD", "компьютер: «20 у.е.» — доллары")
e = engine()
e._money_cmd("Запиши в расходы - потратил на Гугл 20 рублей")
ok(e._money_cmd("не 20 рублей, а 20 долларов") and len(e.money.items) == 1 and e.money.items[0]["currency"] == "USD"
   and e.money.items[0]["amount"] == 20 and "было" in said[-1], f"компьютер: «не 20 рублей, а 20 долларов» — та же запись в долларах: {said[-1:]}")
ok(e._money_cmd("ой, не 20, а 25") and e.money.items[0]["amount"] == 25 and e.money.items[0]["currency"] == "USD",
   f"компьютер: «не 20, а 25» — сумма та же записи, валюта прежняя: {said[-1:]}")
ok(e._money_cmd("не 40, а 30") is False and e.money.items[0]["amount"] == 25, "компьютер: «было 40» не совпало с записью — не трогаем, решает модель")
# повтор той же траты в другой валюте — поправка, а не вторая запись
e = engine()
e._money_cmd("Запиши в расходы - потратил на Гугл 20 рублей")
ok(e._money_cmd("запиши в расходы, потратил на гугл 20 долларов") and len(e.money.items) == 1 and e.money.items[0]["currency"] == "USD",
   f"компьютер: тот же предмет и сумма в другой валюте через минуту — поправка, не дубль: {said[-1:]}")
ok(e._money_cmd("запиши в расходы, потратил на гугл 20 долларов") and len(e.money.items) == 1 and "уже записан" in said[-1],
   f"компьютер: та же трата слово в слово — «уже записана», не дубль: {said[-1:]}")
ok(e._money_cmd("и ещё гугл 20 долларов") and len(e.money.items) == 2, f"компьютер: «и ещё …» — новая трата, а не «уже записана»: {said[-1:]}")
e = engine()
e._money_cmd("купил кофе за 5")
e._money_cmd("купил чай за 5 долларов")
ok(len(e.money.items) == 2, "компьютер: другой предмет той же цены в другой валюте — вторая запись")
# ревью 1.1.84: валюта без суммы — только сразу после разговора о деньгах; валюта не названа — не поправка; рубли с рублями — тоже
e = engine()
e._money_cmd("купил кофе за 5")
e._money_last["ts"] -= 10 * 60
e.money.items[0]["created"] -= 10 * 60
ok(e._money_cmd("нет, в долларах") is False and e.money.items[0]["currency"] == "BYN", "«нет, в долларах» через 10 минут (спросили про курс) — трату не трогаем")
e = engine()
e._money_cmd("купил кофе за 5")
ok(e._money_cmd("нет, в долларах") and e.money.items[0]["currency"] == "USD", "«нет, в долларах» сразу после записи — поправка")
e = engine()
e._money_cmd("купил кофе за 5 евро")
e._money_cmd("купил кофе за 5")
ok(len(e.money.items) == 2 and e.money.items[0]["currency"] == "EUR", "вторая чашка без названной валюты — новая трата, первая не переписана")
e = engine()
e._money_cmd("купил кофе за 5 рублей")
e._money_cmd("купил кофе за 5 российских рублей")
ok(len(e.money.items) == 2 or e.money.items[0]["currency"] == "BYN", "рубли и российские рубли — не поправка валюты")
# удаление названной записи
e = engine()
e._money_cmd("потратил на гугл 20 долларов")
e._money_cmd("купил вафлю за 2 рубля")
ok(e._money_cmd("удали трату гугл") and len(e.money.items) == 1 and "вафл" in e.money.items[0]["note"], f"компьютер: «удали трату гугл» — удалена она: {said[-1:]}")
ok(e._money_cmd("убери вафлю из расходов") and not e.money.items, f"компьютер: «убери вафлю из расходов»: {said[-1:]}")
ok(e._money_cmd("удали трату такси") is False, "компьютер: такой записи нет — решает модель (ищет шире)")
e = engine()
e._money_cmd("купил кофе за 5")
e._money_cmd("купил кофе за 6")
ok(e._money_cmd("удали трату кофе") and len(e.money.items) == 2 and "какую" in said[-1].lower(), f"компьютер: две похожие — спросить какую: {said[-1:]}")
ok(e._money_cmd("удали трату кофе 6") and len(e.money.items) == 1 and e.money.items[0]["amount"] == 5, f"компьютер: уточнили суммой — удалена та: {said[-1:]}")
# поправка без недавней записи — не трогаем
e = engine()
e._money_cmd("купил кофе за 5")
e.money.items[0]["created"] -= 3 * 3600
ok(e._money_cmd("не 5, а 6") is False and e.money.items[0]["amount"] == 5, "компьютер: запись давняя — «не 5, а 6» решает модель")
ok(e._money_cmd("исправь трату кофе на 6") and e.money.items[0]["amount"] == 6, "компьютер: названная запись правится и не только что сделанная")

# телефон: тот же путь в moneyQuick
cmd = (ROOT / "android/www-src/app/11-commands.js").read_text(encoding="utf-8")
ok('r.op === "fix"' in cmd and "moneyFixQuick" in cmd, "телефон: поправки и удаления — тот же путь программы (moneyFixQuick)")
ok("M.sameSpend" in cmd or "sameSpend" in cmd, "телефон: повтор той же траты в другой валюте — поправка")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
