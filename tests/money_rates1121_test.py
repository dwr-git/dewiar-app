"""Владелец 02.12: «Суммы в рублях и долларах будут нормально считаться? Добавил — пока не вижу учёта долларов. Или мне
самому указывать эквивалент в рублях?» Было: «39,65 руб. и 20 $» — валюты не складывались. Теперь (core/rates.py,
money.summary/list_view): траты в другой валюте входят в итоги, категории и «по дням» валюты человека по курсу на день
траты; запись хранит исходную сумму; нет связи — последний известный курс с пометкой «примерно»; курса нет вовсе —
валюта отдельно, как раньше; за подсчёт — не больше NET_MAX запросов, нет связи — больше не ждём."""
import os, sys, tempfile
from datetime import date
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
from money import Money  # noqa: E402
import rates as R  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


d = Path(tempfile.mkdtemp())
calls = []


def fetch(cur, base, day):
    calls.append((cur, base, str(day)))
    return {"USD": 3.2, "EUR": 3.5}.get(cur)


m = Money(d / "money.json", None, lambda: "BYN")
m.rates = R.Rates(d / "rates.json", fetch=fetch)
m.add("expense", 1.9, "BYN", "Продукты", "трубочка с кремом", date="2026-12-02")
m.add("expense", 20, "USD", "Связь и сервисы", "Пополнение Google Gemini", date="2026-12-02")
m.add("expense", 5, "XYZ", "Другое", "непонятная валюта", date="2026-12-02")
sm = m.summary("2026-12-01", "2026-12-31")
b = sm["by_currency"][0]
ok(b["currency"] == "BYN" and abs(b["expense"] - 65.9) < 0.001, f"итог — в валюте человека: 1,90 + 20 $ × 3,2 = 65,90: {b['expense']}")
ok(any(c["name"] == "Дом и связь" and abs(c["sum"] - 64) < 0.001 for c in b["expense_cats"]), "категория — тоже пересчитана (своя «Связь и сервисы» — в общей «Дом и связь», 08.12)")
ok(b.get("converted") == [{"currency": "USD", "kind": "expense", "sum": 20.0, "in_base": 64.0}] and b.get("approx") is False, f"что пересчитано: {b.get('converted')}")
ok(abs(sm["days"]["2026-12-02"]["expense"] - 65.9) < 0.001, "по дням — с пересчётом")
ok([c["currency"] for c in sm["by_currency"]] == ["BYN", "XYZ"], "курса нет — валюта отдельно, как раньше")
ok(sum(1 for c in calls if c[0] == "XYZ") == 1, f"неизвестную валюту в одном подсчёте спрашиваем один раз: {calls}")
lv = {x["note"]: x for x in m.list_view("2026-12-01", "2026-12-31")}
ok(lv["Пополнение Google Gemini"].get("in_base") == 64.0 and lv["Пополнение Google Gemini"]["amount"] == 20 and "in_base" not in lv["трубочка с кремом"],
   "список: исходная сумма и «≈» в валюте человека")
ok(m.items[1]["amount"] == 20 and m.items[1]["currency"] == "USD" and "in_base" not in m.items[1], "запись хранит исходную сумму, пересчёт — только при подсчёте")
a = m.answer({"period": (date(2026, 12, 1), date(2026, 12, 31)), "kind": "expense"})
ok("65,90 руб." in a and "с пересчётом 20 $ по курсу" in a, f"голосом: {a}")
n = len(calls)
m.summary("2026-12-01", "2026-12-31")
ok(sum(1 for c in calls[n:] if c[0] == "USD") == 0, "курс на прошедший день — из кэша, без сети")


def down(cur, base, day):
    raise OSError("нет связи")


r2 = R.Rates(d / "rates.json", fetch=down)
v, exact = r2.rate("USD", "BYN", "2026-11-25")
ok(v == 3.2 and exact is False, f"нет связи — последний известный курс, «примерно»: {v}, {exact}")
ok(r2.budget == 0, "нет связи — в этом подсчёте сеть больше не ждём")
m2 = Money(d / "m2.json", None, lambda: "BYN")
m2.rates = r2
m2.add("expense", 10, "USD", "Связь и сервисы", "x", date="2026-11-25")
s2 = m2.summary()["by_currency"][0]
ok(s2["currency"] == "BYN" and s2["approx"] is True and "примерно, с пересчётом" in m2.answer({"period": (date(2026, 11, 1), date(2026, 11, 30)), "kind": "expense"}),
   "итог с примерным курсом помечен")
ok(R.Rates(d / "r3.json", fetch=fetch).rate("BYN", "BYN", "2026-12-02") == (1.0, True), "своя валюта — без курса")
ok(R.NET_MAX <= 10 and R.TIMEOUT <= 5, "сеть: не больше 10 запросов на подсчёт и не дольше 5 с на запрос")
pay = (ROOT / "ui/studio/pay.js").read_text(encoding="utf-8")
day = (ROOT / "ui/studio/day.js").read_text(encoding="utf-8")
ok("pyIn(x, main.currency || cur)" in pay and "pyAmt(x)" in pay and "по курсу" in pay, "«Платежи» → «Траты»: записи других валют — в итогах и по дням, «≈» у записи")
ok("in_base: x.in_base" in day and "main.converted" in day, "«Календарь» → «Деньги»: «≈» у записи и «с 20 $ по курсу» под итогом")
sys.exit(1 if fails else 0)
