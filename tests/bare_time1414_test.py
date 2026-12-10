"""№1414 (10.12, компьютер): «14:40 напомни - идем к замдиректору на переговоры» — ушло модели, та переспросила «Это верно?»,
и следом «⚠ На самом деле напоминание не поставлено — модель не вызвала инструмент». Время «ЧЧ:ММ» без «в» слой «Дел» не
узнавал нигде: ни впереди, ни после «напомни», ни в конце («напомни 14:40 позвонить» — None, «завтра 9:30 врач» — 9:00).
Класс фраз, компьютер (core/when.py) и телефон (whenparse.js) одним разбором. «Заплатить 14.40» — сумма, не время."""
import json, os, shutil, subprocess, sys
from datetime import datetime
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import when as W  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


NOW = datetime(2026, 12, 10, 14, 28)
C = [
    ("14:40 напомни - идем к замдиректору на переговоры", (2026, 12, 10, 14, 40), "Идем к замдиректору на переговоры"),
    ("14:40 — напомни зайти к Ире", (2026, 12, 10, 14, 40), "Зайти к Ире"),
    ("14.40 напомни позвонить", (2026, 12, 10, 14, 40), "Позвонить"),
    ("напомни 14:40 позвонить маме", (2026, 12, 10, 14, 40), "Позвонить маме"),
    ("напомни позвонить маме 14:40", (2026, 12, 10, 14, 40), "Позвонить маме"),
    ("напомни завтра 9:30 врач", (2026, 12, 11, 9, 30), "Врач"),
    ("Напомни, пожалуйста, 16:05 выключить духовку", (2026, 12, 10, 16, 5), "Выключить духовку"),
    ("завтра 8:15 напомни отвезти документы", (2026, 12, 11, 8, 15), "Отвезти документы"),
    ("напомни 9:00 утра зарядка", (2026, 12, 11, 9, 0), "Зарядка"),
    ("напомни в 14:40 позвонить", (2026, 12, 10, 14, 40), "Позвонить"),
]


def py(t):
    r = W.parse(t, now=NOW)
    return r and [r["at"].year, r["at"].month, r["at"].day, r["at"].hour, r["at"].minute, r.get("text")]


for t, want, text in C:
    ok(py(t) == [*want, text], f"компьютер: «{t}» -> {py(t)}")
ok(W.parse("напомни заплатить 14.40 за свет", now=NOW) is None, "«заплатить 14.40» — сумма, не время (решает модель, как раньше)")
node = shutil.which("node")
if node:
    js = ("global.window=global;require(process.argv[1]);const C=JSON.parse(process.argv[2]);const n=new Date(2026,11,10,14,28);"
          "console.log(JSON.stringify(C.map(t=>{const r=DewiarWhen.parse(t,n);"
          "return r&&[r.at.getFullYear(),r.at.getMonth()+1,r.at.getDate(),r.at.getHours(),r.at.getMinutes(),r.text];})))")
    p = subprocess.run([node, "-e", js, str(ROOT / "android/assets/www/whenparse.js"), json.dumps([t for t, _, _ in C], ensure_ascii=False)],
                       capture_output=True, text=True, timeout=60)
    if p.returncode:
        print(p.stderr[-600:])
    for (t, want, text), j in zip(C, json.loads(p.stdout or "null") or [None] * len(C)):
        ok(j == [*want, text], f"телефон: «{t}» -> {j}")
src = (ROOT / "core/engine_brain.py").read_text(encoding="utf-8")
ok('return "⚠ Напоминание пока не поставлено — скажите ещё раз' in src and 'full_.endswith("?")' in src, "предупреждение — словами человека и не на вопрос модели")
if fails:
    print(f"\nИТОГ: провалов {len(fails)}"); sys.exit(1)
print("\nИТОГ: всё прошло")
