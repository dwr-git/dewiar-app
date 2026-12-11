"""Владелец 11.12: «20 уе», «20 у.е.» (доллары) записывались в рублях. Класс: «у.е.», «уе», «у. е.», «УЕ», «условных единиц» —
USD, на компьютере и телефоне одинаково; в описании траты валюты нет; «у ежа», «у Елены» — не валюта. Модели в описании
money_add сказано: «у.е.» — USD."""
import json, os, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import money  # noqa: E402

C = [  # фраза, сумма, валюта, описание
    ("запиши расход 20 уе на такси", 20, "USD", "такси"),
    ("потратил 20 у.е.", 20, "USD", ""),
    ("потратил 20 у. е. на кофе", 20, "USD", "кофе"),
    ("Потратила 5 У.Е. на метро", 5, "USD", "метро"),
    ("запиши расход 20 уе", 20, "USD", ""),
    ("потратил 15 условных единиц на обед", 15, "USD", "обед"),
    ("потратил 20 долларов на такси", 20, "USD", "такси"),
    # не валюта: «у» — предлог, «е…» — начало слова
    ("потратил 20 рублей у ежа", 20, "BYN", "ежа"),
    ("купила хлеб за 3 рубля у Елены", 3, "BYN", "хлеб елены"),
    ("потратил 12 на кофе у Евы", 12, "BYN", "кофе евы"),
    # ревью 1.1.73: без пробела после числа (телефон делал из «20уе» — 2), и «у Е.» не после числа — не доллары
    ("потратил 20уе на такси", 20, "USD", "такси"),
    ("купил хлеб за 5 рублей у Е. Петровой", 5, "BYN", "хлеб е петровой"),
    ("потратил 50 рублей у е-маркета", 50, "BYN", "е-маркета"),
    ("потратил 20 рублей у е", 20, "BYN", "е"),
]
NONE = ["получил 5 сообщений у Е"]       # не доход: «у Е» — не валюта
for t, amt, cur, note in C:
    r = money.parse(t, "BYN") or {}
    ok(r.get("amount") == amt and r.get("currency") == cur and r.get("note", "") == note,
       f"компьютер: «{t}» → {r.get('amount')} {r.get('currency')} «{r.get('note')}»")

for t in NONE:
    ok(money.parse(t, "BYN") is None, f"компьютер: «{t}» — не деньги")
node = shutil.which("node")
if node:
    js = ("const M=require(process.argv[1]);console.log(JSON.stringify(JSON.parse(process.argv[2]).map(c=>{const r=M.parse(c,'BYN');"
          "return r?[r.amount,r.currency,r.note]:null})))")
    out = subprocess.run([node, "-e", js, str(ROOT / "android/assets/www/moneyparse.js"), json.dumps([c[0] for c in C], ensure_ascii=False)],
                         capture_output=True, text=True, timeout=60)
    for (t, amt, cur, note), j in zip(C, json.loads(out.stdout or "null") or [None] * len(C)):
        ok(j == [amt, cur, note], f"телефон: «{t}» → {j}")
    out = subprocess.run([node, "-e", js, str(ROOT / "android/assets/www/moneyparse.js"), json.dumps(NONE, ensure_ascii=False)],
                         capture_output=True, text=True, timeout=60)
    ok(json.loads(out.stdout or "[1]") == [None] * len(NONE), f"телефон: {NONE} — не деньги")
else:
    print("⚠️ node нет — телефонная часть не проверена")

sk = json.loads((ROOT / "data/skills.json").read_text(encoding="utf-8"))
ok("«у.е.», «баксы» — USD" in sk["money_add"]["text"], "модели сказано: «у.е.» — доллары")
print("ИТОГ:", "OK" if not fails else f"{len(fails)} ошибок")
sys.exit(1 if fails else 0)
