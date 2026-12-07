"""Одна правда о тратах семьи (владелец 07.12, 15:40: «будет ли это работать, если добавится супруга… органично, продуманно
и чётко?»; на снимке «Семья» — 200,35, а «Траты» за тот же месяц — 487,66, и 20 $ сложены как 20 рублей):
— свои траты семья считает из «Денег» — и записанные до «делиться тратами»;
— траты в другой валюте — в валюте человека по курсу на день траты (как в «Тратах»);
— кто вошёл в семью, сразу получает траты другого за последние ~2 месяца — месяц у него не с нуля;
— итог семьи по человеку = сумма «Трат» этого человека за тот же месяц."""
import importlib.util, sys, tempfile, time, types
from datetime import date
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


sp = importlib.util.spec_from_file_location("fam1027", ROOT / "tests/family1027_test.py")
src = (ROOT / "tests/family1027_test.py").read_text(encoding="utf-8").split("M, A = host(")[0]
ns = {"__file__": str(ROOT / "tests/family1027_test.py")}
exec(compile(src, "family1027_head", "exec"), ns)
host, settle, moneymod = ns["host"], ns["settle"], ns["moneymod"]
TODAY = date.today().isoformat()


class Rates:                                              # 1 USD = 3 BYN на любой день
    def fresh(self): pass
    def rate(self, c, base, day): return (3.0, True) if (c, base) == ("USD", "BYN") else (None, False)


tmp = Path(tempfile.mkdtemp())
M, L = host("Миша", "pM", tmp / "m"), host("Людмила", "pL", tmp / "l")
M.close.peer, L.close.peer = L.close, M.close
M.close.peer.host, L.close.peer.host = L, M
for h in (M, L):
    h.money.currency_fn = lambda: "BYN"; h.money.rates = Rates()
# до семьи и до «делиться»: у Миши уже есть траты месяца — в рублях и в долларах
M.family.set_share(False)
M.money.add("expense", 100, "BYN", "Работа", "сервер", TODAY)
M.money.add("expense", 20, "USD", "", "пополнил гугл аккаунт", TODAY)
M.family.set_share(True)
M.money.add("expense", 7.8, "BYN", "Еда", "Столовая", TODAY)
pub = M.family.public()
me = next(x for x in pub["by"] if x["pid"] == "")
ok(abs(me["sum"] - (100 + 60 + 7.8)) < 0.01, f"свои траты месяца — из «Денег», и до «делиться», доллары по курсу: {me['sum']} (ждём 167,8)")
ent = M.family.entries(TODAY[:8] + "01", TODAY)
ok(any(e["cat"] == "Кафе и рестораны" and e["note"] == "Столовая" for e in ent), "категории — как в «Тратах» («Еда» со столовой — «Кафе и рестораны»)")
# Людмила вступает — получает траты Миши сразу, и её — Мише
L.money.add("expense", 45.74, "BYN", "Продукты", "Евроопт", TODAY)
M.family.invite("pL"); settle()
L.family.accept("pM"); settle(); time.sleep(0.4)
pl = L.family.public()
miša = next((x for x in pl["by"] if x["pid"] == "pM"), None)
ok(miša and abs(miša["sum"] - 167.8) < 0.01, f"у Людмилы — месяц Миши целиком, а не с нуля: {miša}")
pm = M.family.public()
lud = next((x for x in pm["by"] if x["pid"] == "pL"), None)
ok(lud and abs(lud["sum"] - 45.74) < 0.01 and abs(pm["total"] - (167.8 + 45.74)) < 0.01, f"у Миши — траты Людмилы и общий итог: {pm['total']}")
# повторная отправка не удваивает
M.family._merge_spends("pL", "Людмила", [{"id": L.money.items[-1]["id"], "amount": 45.74, "cur": "BYN", "date": TODAY}])
ok(abs(M.family.public()["total"] - (167.8 + 45.74)) < 0.01, "повтор той же траты — не удваивается")
# 1.1.52: лента семьи — в «Тратах» («Я · Семья»): у каждой траты — своя валюта и пересчёт («20 $ ≈ 60 руб.»)
pj = (ROOT / "ui/studio/pay.js").read_text(encoding="utf-8")
ok("currency: e.cur" in pj and "pyCash(x.amount, x.currency)" in pj and "≈ ${pyCash(x.in_base" in pj,
   "в тратах семьи — трата в своей валюте и по курсу (20 $ ≈ …, а не просто 20)")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
