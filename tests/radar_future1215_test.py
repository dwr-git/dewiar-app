"""Пакет 15.12: «dewiar.bridge: Команда insight_pulse упала: list index out of range» (2 устройства). У материала ленты время
из будущего (часовой пояс ленты впереди) — индекс дня в «искре» темы выходил за конец, и «Радар» не открывался. Время из
будущего — это «сегодня»: тренды и «поле сигналов» считаются, точка поля не уходит за край."""
import os
import sys
import time
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import insight as I  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


now = time.time()
items = [{"id": f"i{k}", "a": {"tags": ["ИИ"], "entities": ["Dewiar"], "signal": 5}, "ts": now + dt, "title": f"м{k}", "src": "s"}
         for k, dt in enumerate((3 * 3600, 26 * 3600, -3600, -2 * 86400))]
try:
    tr = I.trends(items, now)
    ok(tr and len(tr[0]["spark"]) == I.TREND_DAYS and tr[0]["spark"][-1] == 3, f"тренды считаются, будущее — «сегодня»: {tr[:1]}")
except IndexError as e:
    ok(False, f"тренды упали: {e}")
fld = I.field(items, now)
ok(len(fld) == 4 and all(0 <= p["x"] <= 7 for p in fld), f"точки поля — в пределах недели: {[p['x'] for p in fld]}")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
