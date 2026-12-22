"""№1563–1565 (22.12, владелец: «Ты обещал, что Лира будет сама понимать чеки и добавлять в расходы!!! И где?»). Три сбоя подряд:
1) ответ о чеке оборвался («{"receipt": true, "total": 34.59, "») — итог в нём был, а программа сказала «не чек»;
2) следующая фраза «и что наверное может добавить это в расход как думаешь» ушла модели, а та спросила сумму;
3) обрыв раньше итога — теперь читаем ещё раз. (Сам обрыв — на сайте: tail1222_test.) Компьютер и телефон — одинаково."""
import json, os, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import money as M  # noqa: E402
import acts_day  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


CUT = [('{"receipt": true, "total": 34.59, "', 34.59, "чек"), ('{"receipt": true, "total": 34.59, "currency": "BYN", "shop": "Евро', 34.59, "чек"),
       ('```json\n{"receipt": true, "total": "1 234,50", "shop": "Евроторг", "items": ["молоко", "хл', 1234.5, "Евроторг"),
       ('{"receipt": true, "total": 34.5', None, ""), ('{"receipt": true, "to', None, ""), ('{"receipt": false, "total": 5, "', None, ""),
       ('{"receipt": true, "total": 1,234.50, "shop": "А', None, ""), ('{"receipt": true, "total": null, "shop": "А"', None, ""), ('{"receipt": true, "total": 7.2, "shop": "Аптека №1"}', 7.2, "Аптека №1"), ("Это кот.", None, "")]
YES = ["и что наверное может добавить это в расход как думаешь", "добавь это в расходы", "может в расходы это?", "а давай внесём в траты", "запиши его в мои расходы",
       "Лира, занеси этот чек", "внеси сумму", "внеси эту сумму", "ну и добавь в деньги", "в расходы добавишь?", "как думаешь, в расходы записать?", "учти этот чек",
       "это в бюджет надо", "закинь в расходы", "кинь этот чек в траты", "запиши чек пожалуйста", "в расходы его"]
NO = ["не надо в расходы", "сколько ушло в траты за месяц", "запиши в расходы 5 рублей такси", "как думаешь, это дорого?", "что за магазин", "напомни внести в расходы завтра",
      "ты записала это в расходы", "почему в расходы не попало", "это не в расходы", "в расходы это не пиши", "перейди в траты", "мы не влезли в бюджет на ремонт", "запиши покупку билетов в календарь",
      "в расходы запиши такси 12 рублей", "мы заложили это в бюджет проекта ещё весной", "запиши в заметки", "добавь в список покупок хлеб", "какая сегодня погода", "добавь в доходы зарплату", "включи музыку"]
# ответ на «Записать в расходы?»: «да» — короткое и о чеке; начало «запиши / добавь» у другой просьбы — не «да» (второй круг проверки)
SAY_YES = ["да", "Да, запиши", "давай", "ага", "запиши", "добавь его в траты", "конечно", "можно", "хорошо, внеси", "да, пожалуйста", "ок", "да, всё верно", "сохрани"]
SAY_NO = ["запиши в заметки купить хлеб", "добавь молоко в список покупок", "запиши покупку билетов в календарь", "добавь напоминание позвонить маме", "хорошо, а какая погода",
          "да, но это было вчера", "давай включим музыку", "ладно, расскажи анекдот", "да, 20 рублей"]
node = shutil.which("node")
js = json.loads(subprocess.run([node, "-e", "global.window=globalThis;require(process.argv[3]);const M=require(process.argv[1]),d=JSON.parse(process.argv[2]);"
                                "console.log(JSON.stringify({cut:d.cut.map(t=>{const r=M.receiptOf(t,'BYN');return r?[r.amount,r.note]:null}),"
                                "y:d.y.map(t=>M.receiptYes(t)),f:d.f.map(t=>[M.receiptFollow(t,'BYN'),M.receiptIntent(t,'BYN')])}))",
                                str(ROOT / "android/assets/www/moneyparse.js"), json.dumps({"cut": [c[0] for c in CUT], "f": YES + NO, "y": SAY_YES + SAY_NO}, ensure_ascii=False),
                                str(ROOT / "android/assets/www/leadparse.js")], capture_output=True, text=True).stdout)
for (t, a, n), j in zip(CUT, js["cut"]):
    r = M.receipt_of(t)
    ok((r and r["amount"]) == a and (not r or r["note"] == n) and (j and j[0]) == a and (not j or j[1] == n), f"{t!r} → {a}")
for i, t in enumerate(YES + NO):
    want, p, j = i < len(YES), M.receipt_follow(t), js["f"][i]
    ok(p == want and j[0] == want and (not want or (M.receipt_intent(t) and j[1])), f"после фото чека «{t}» — {'о чеке' if want else 'не о нём'} (компьютер {p}, телефон {j[0]})")
r = [(t, M.receipt_yes(t), y) for t, y in zip(SAY_YES + SAY_NO, js["y"])]
ok(all((p, y) == (t in SAY_YES,) * 2 for t, p, y in r), f"«Записать в расходы?» — «да» только о чеке: {[x for x in r if (x[1], x[2]) != (x[0] in SAY_YES,) * 2]}")


class E(acts_day.DayMixin):
    def __init__(self, outs):
        self.outs, self.n = outs, 0

    def vision_ask(self, *a):
        self.n += 1
        return self.outs[min(self.n, len(self.outs)) - 1]


for outs, n, tot in ((['{"receipt": true, "to', '{"receipt": true, "total": 5.5}'], 2, 5.5), (['{"receipt": true, "total": 34.59, "'], 1, 34.59),
                     (['{"receipt": false}'], 1, None), (["Не вижу."], 1, None), (['{"receipt": true, "to'], 2, None)):
    e = E(outs)
    r = M.receipt_of(e._receipt_read("", ""))
    ok(e.n == n and (r and r["amount"]) == tot, f"обрыв до итога — ещё одна попытка, иначе одна: {outs[0]!r} — вопросов {e.n}, итог {r and r['amount']}")
# тот же чек второй раз — не пишем (компьютер); «в расходы это не пиши» на вопрос «Записать?» — не пишем
import tempfile, time  # noqa: E402,E401
m = M.Money(Path(tempfile.mkdtemp()) / "m.json")


class R(E):
    def __init__(self):
        super().__init__(['{"receipt": true, "total": 34.59, "currency": "BYN", "shop": "Евроторг"}'])
        self.money, self.said, self._receipt_wait = m, [], None

    def _default_currency(self): return "BYN"
    def emit(self, *a, **k): pass
    def _say_quick(self, t, *a, **k): self.said.append(t)


r = R()
r._receipt_cmd("добавь это в расходы", ["x"]); r._receipt_cmd("добавь этот чек в расходы", ["x"])
ok(len(m.items) == 1 and r.said[0].startswith("Записал") and r.said[1].startswith("Этот чек уже записан"), f"второй раз тот же чек не пишется: {r.said}")
for t, n in (("в расходы это не пиши", 1), ("почему в расходы не попало", 1)):
    r._receipt_wait = ({"amount": 7.0, "currency": "BYN", "category": "Кафе", "note": "кафе", "date": time.strftime("%Y-%m-%d")}, time.time())
    r._receipt_answer(t)
    ok(len(m.items) == n, f"на «Записать в расходы?» — «{t}»: не записано")
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok("ответ о чеке оборвался — читаю ещё раз" in app and "receiptFollow(text, CUR)" in app, "телефон: вторая попытка и следующая фраза — в ходе")
print("ИТОГ: " + ("все проверки пройдены" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
