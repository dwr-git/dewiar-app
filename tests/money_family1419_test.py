"""№1419 (10.12, телефон): «Суммы разные за один и тот же интервал» — «Общий бюджет» семьи 663,90 BYN за декабрь, а «Мой день»
→ «Деньги» — 824,25 BYN. Свои траты семья брала из своей копии (лента семьи): траты до семьи, правки, удаления и записи с
компьютера туда не попадали. Теперь свои — прямо из «Денег», как на компьютере (family.entries); правка и удаление — и у
близких. И в той же записи: «устройство xiaomi запиши расходы устройство xiaomi» — просьба записать и повтор в описании;
теперь «устройство xiaomi», категория — «Техника». Компьютер и телефон."""
import json, os, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import money as M  # noqa: E402
C = [("Купил устройство xiaomi запиши расходы купил устройство xiaomi 338", "устройство xiaomi", "Техника"),
     ("купил устройство xiaomi за 338 запиши в расходы", "устройство xiaomi", "Техника"),
     ("запиши расходы купил наушники 120", "наушники", "Техника"),
     ("купил кофе за 5 добавь в траты", "кофе", None)]
for t, note, cat in C:
    r = M.parse(t) or {}
    ok(r.get("note") == note and (cat is None or r.get("category") == cat), f"компьютер: «{t}» -> {r.get('note')!r}, {r.get('category')}")
node = shutil.which("node")
if node:
    js = ("const M=require(process.argv[1]);console.log(JSON.stringify(JSON.parse(process.argv[2]).map(t=>{const r=M.parse(t)||{};"
          "return [r.note,r.category];})))")
    out = subprocess.run([node, "-e", js, str(ROOT / "android/assets/www/moneyparse.js"), json.dumps([t for t, _, _ in C], ensure_ascii=False)],
                         capture_output=True, text=True, timeout=60)
    for (t, note, cat), j in zip(C, json.loads(out.stdout or "null") or [None] * len(C)):
        ok(j and j[0] == note and (cat is None or j[1] == cat), f"телефон: «{t}» -> {j}")
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok("const mine = money().filter(x => x && x.kind === \"expense\"" in app and "mine.concat(F.ledger.filter(x => x.who" in app,
   "телефон: «Общий бюджет» — свои траты из «Денег», как «Мой день» (и как компьютер)")
# ревью 1.1.71: правка — одно сообщение «spend» (у близких заменяет ту же запись), удаление — «del»; было «del» + «spend»
# двумя сообщениями, и при обратном порядке поправленная трата пропадала
ok("if (del) famDelSpend(String(x.id)); else famUpdSpend(x)" in app and "await famSend(famJoined(), { op: \"del\", id: x.id })" in app
   and "F.ledger = F.ledger.filter(x => !(x.id === e.id && (x.who || \"\") === who)).concat(" in app,
   "телефон: правка траты — заменяет запись у близких, удаление — удаляет")
import tempfile, time  # noqa: E401,E402
import family  # noqa: E402
F = family.Family(type("H", (), {"s": None, "emit": lambda *a, **k: None})(), Path(tempfile.mkdtemp()) / "f.json")
F._changed = lambda: None
F.st["members"]["p1"] = {"name": "Аня", "st": "joined"}
e = {"id": "s1", "name": "Аня", "amount": 10.0, "cur": "BYN", "cat": "Продукты", "note": "хлеб", "date": time.strftime("%Y-%m-%d")}
F.incoming("p1", "Аня", {"fam": {"op": "spend", "e": e}})
F.incoming("p1", "Аня", {"fam": {"op": "spend", "e": dict(e, amount=12.5)}})
rows = [x for x in F.st["ledger"] if x["id"] == "s1"]
ok(len(rows) == 1 and rows[0]["amount"] == 12.5, f"компьютер: та же трата пришла снова — это правка, запись одна с новой суммой: {rows}")
F.incoming("p1", "Аня", {"fam": {"op": "del", "id": "s1"}})
ok(not [x for x in F.st["ledger"] if x["id"] == "s1"], "компьютер: удаление — удаляет")
# правка на компьютере (money_fix → Money.update → on_update) — у близких: «удалить», потом та же трата заново
sent = []
F._send = lambda pids, op: sent.append(op["op"])
F.joined = lambda: ["p1"]
F._me = lambda: "Я"
F.st["ledger"].append({"id": "m1", "who": "", "name": "Я", "amount": 5.0, "date": time.strftime("%Y-%m-%d")})
F.update_spend({"id": "m1", "kind": "expense", "amount": 7.0, "currency": "BYN", "category": "Кафе", "note": "кофе", "date": time.strftime("%Y-%m-%d")})
time.sleep(0.3)
mine = [x for x in F.st["ledger"] if x["id"] == "m1" and not x.get("who")]
ok(sent == ["del", "spend"] and len(mine) == 1 and mine[0]["amount"] == 7.0, f"компьютер: правка траты — у близких по порядку «del», «spend»: {sent}, {mine}")
sent.clear()
F.update_spend({"id": "m1", "kind": "income", "amount": 7.0, "date": time.strftime("%Y-%m-%d")})
time.sleep(0.3)
ok(sent == ["del"] and not [x for x in F.st["ledger"] if x["id"] == "m1"], f"стала доходом — у близких только убрать: {sent}")
src = (ROOT / "core/engine.py").read_text(encoding="utf-8")
ok("self.money.on_update = self.family.update_spend" in src, "компьютер: правка в «Деньгах» подключена к семье")
fam = (ROOT / "core/family.py").read_text(encoding="utf-8")
ok("for x in M.list_view(start, end):" in fam, "компьютер: свои — из «Денег» (как было)")
if fails:
    sys.exit(1)
print("ALL OK")
