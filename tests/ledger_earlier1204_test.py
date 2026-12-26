"""№1303 (04.12): «поставил будильник, в записи он есть, а она признала ошибку, сказала исправила». «Поставь будильник на 7:00»
поставила быстрая команда; через минуту «ты будильник не поставила?» — модель верно ответила «Поставила», а «Каркас хода»
сверял только с текущим ходом и заменил правду на «не смогла… нет такого действия»; потом поставила второй будильник.
Теперь ворота видят сделанное раньше в разговоре (последние 15 мин)."""
import os
import sys
import time
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import ledger  # noqa: E402
import xray  # noqa: E402

xray._on = True
xray._path = None
xray._mem.clear()
# прошлый ход: быстрая команда без модели
xr = xray.begin("поставь будильник на 7:00.")
xray.note_route("_reminder")
xray.event("answer", {"done": True, "text": "Будильник — утром в 7:00."})
xray.finish(xr)
# очень старый ход — не в счёт
xray._mem.append({"ts": time.time() - 3600, "q": "включи радио", "route": {"kind": "cmd"}, "answer": {"text": "Включаю радио"}, "acts": []})

e = xray.earlier()
ok(len(e) == 1 and "будильник" in e[0]["q"] and "7:00" in e[0]["answer"], f"сделанное раньше в разговоре — последний час не весь: {e}")

seen = {}


def call(system, user):
    seen["sys"], seen["user"] = system, user
    return '{"unbacked": []}' if "Раньше в разговоре" in user and "7:00" in user else '{"unbacked": ["Поставила будильник"]}'


bad = ledger.check("ты будильник не поставила?", "Поставила будильник на 7:00.", [], call, e)
ok(bad == [], f"«ты не поставила?» — «Поставила» про прошлый ход — правда, без «Поправлюсь» ({bad})")
ok("Раньше в разговоре" in seen.get("user", "") and "Будильник — утром в 7:00" in seen.get("user", ""), "проверке показано сделанное раньше")
ok("Раньше в разговоре" in seen.get("sys", ""), "и сказано, что оно тоже сделано")
bad = ledger.check("ты будильник не поставила?", "Поставила будильник на 7:00.", [], call, [])
ok(bad, "без прошлого хода — по-прежнему ловит неправду")
src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok("from xray import earlier as _earlier_" in src and __import__("re").search(r"before_ = \[e for e in _earlier_\(\)[^\n]+\n\s+bad_ = _ledger\.check\([^\n]+_ask_, before_\)", src), "ход передаёт воротам сделанное раньше")

if fails:
    sys.exit(1)
