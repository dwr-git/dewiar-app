"""Стенд 16.12: «Ещё запиши на завтра дела: настрой персонажа под базу знаний, на 15:00» через 15 минут после траты —
записалось расходом 15 руб. («и ещё 1250 на кафе» — продолжение траты). Время суток и дела на день — не деньги: класс фраз,
компьютер (money.parse_more) и телефон (moneyparse.js parseMore) одинаково."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


import money  # noqa: E402
LAST = {"kind": "expense", "currency": "BYN", "category": "Еда"}
NOT = ["а 5 минут", "и 2 раза", "И 3 за ночь", "а 300 на продукты хватит?", "А 50 на кафе это много?", "а 10 за проезд сколько всего?",
       "А 1000 на отпуск в месяц", "и 500 на ремонт машины нужно отложить", "а 150 на подарок маме купить", "Ещё запиши на завтра дела настрой своего персонажа под свою базу знаний, на 15:00.", "и ещё напомни в 15.30",
       "ещё дело на 18:00 забрать детей", "и ещё встреча в 12", "ещё задача на послезавтра 3 штуки", "и ещё будильник на 7:30"]
YES = [("и ещё 1250 на кафе", 1250), ("ещё 20 на такси", 20), ("И ещё 15 рублей за кофе", 15),
       # ревью 1.1.90: копейки через точку и «на встречу» — траты
       ("И 170 на такси", 170), ("а 250 за обед", 250),   # стенд 16.12: без «ещё» — вторая трата терялась
       ("и ещё 3.50 за проезд", 3.5), ("ещё 12.50 на кофе", 12.5), ("ещё 7.20", 7.2), ("и ещё 300 на встречу с друзьями", 300), ("ещё 20 на обед завтра", 20)]
py = {t: money.parse_more(t, LAST) for t, *_ in [(x,) for x in NOT] + YES}
for t in NOT:
    ok(py[t] is None, f"«{t}» — не трата: {py[t]}")
for t, a in YES:
    ok(py[t] and py[t]["amount"] == a, f"«{t}» — трата {a}: {py[t] and py[t]['amount']}")
js = r"""
const M = require(process.argv[2]); const L = JSON.parse(process.argv[3]); const ph = JSON.parse(process.argv[4]);
process.stdout.write(JSON.stringify(ph.map(t => { const r = M.parseMore(t, L, "BYN"); return r ? r.amount : null; })));
"""
f = Path(tempfile.mkdtemp()) / "m.js"
f.write_text(js, encoding="utf-8")
phr = NOT + [t for t, _ in YES]
try:
    out = json.loads(subprocess.run(["node", str(f), str(ROOT / "android/assets/www/moneyparse.js"), json.dumps(LAST), json.dumps(phr, ensure_ascii=False)],
                                    capture_output=True, text=True, timeout=30).stdout)
    want = [None] * len(NOT) + [a for _, a in YES]
    ok(out == want, f"телефон — так же: {out}")
except (OSError, ValueError) as e:
    ok(False, f"телефонный разбор не запустился: {e}")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
