"""№1257 (02.12): «Добавил запись о расходе: купил трубочку с кремом» — Лира записала в категорию «Красота».
Теперь категорию по словам человека ставит программа (core/money.py и телефон 12-tools.js), если названная моделью
словами человека не подтверждается; своя категория человека («Хобби») и подтверждённая («шоколад в подарок» — «Подарки»)
остаются."""
import json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import tools_money as T  # noqa: E402
from money import Money  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


CASES = [("Купил трубочку с кремом за рубль девяносто", "Красота", "Продукты"),
         ("купил шоколад в подарок маме за 10", "Подарки", "Подарки"),
         ("купил куртку в магазине за 100", "Одежда", "Одежда"),
         ("эклер и кефир на 5 рублей", "", "Продукты")]
d = tempfile.mkdtemp()
m = Money(Path(d) / "money.json")
for said, cat, want in CASES:
    r = T.t_money_add({"kind": "expense", "amount": 1.9, "category": cat, "note": ""}, {"money": m, "turn_text": lambda s=said: s})
    ok(f", {want}, " in r, f"компьютер: «{said}» (модель: «{cat}») → {want}: {r[:70]}")
shutil.rmtree(d, ignore_errors=True)

node = shutil.which("node")
if node:
    js = r"""
const s = require("fs").readFileSync(process.argv[1] + "/android/www-src/app/12-tools.js", "utf8");
const a = s.indexOf("const EXPENSE_CATS"), b = s.indexOf("function isPlanMoney");
eval(s.slice(a, b).replace("const EXPENSE_CATS", "var EXPENSE_CATS"));
const out = JSON.parse(process.argv[2]).map(([said, cat]) => moneyCat({ kind: "expense", category: cat }, said));
out.push(moneyCat({ kind: "expense", category: "Хобби" }, "краски для рисования 300"));
console.log(JSON.stringify(out));"""
    res = json.loads(subprocess.run([node, "-e", js, str(ROOT), json.dumps([[s, c] for s, c, _ in CASES])],
                                    capture_output=True, text=True, timeout=30).stdout)
    for (said, cat, want), got in zip(CASES, res):
        ok(got == want, f"телефон: «{said}» (модель: «{cat}») → {want}: {got}")
    ok(res[-1] == "Хобби", f"телефон: своя категория человека остаётся: {res[-1]}")
    ok("moneyCat(a, " in (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8"), "app.js собран из частей")
else:
    print("— node нет, телефонную часть пропускаю")
sys.exit(1 if fails else 0)
