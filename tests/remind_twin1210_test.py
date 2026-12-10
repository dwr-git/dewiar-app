"""План «Качество», шаг 3 — повтор действия не удваивает мир (как трата в 1.1.68): «напомни в 14:40 зайти к Ире», потом «ты же
не поставила! напомни в 14:40 зайти к Ире» или модель вызвала дважды — в «Делах» одно напоминание, а не два одинаковых
уведомления. Тот же вид, минута, текст (без регистра и знаков) и повтор — уже стоит. Другое время, другой текст, другой повтор —
новое; таймеры — всегда новые («ещё один таймер на 5 минут»). Компьютер (Reminders.add) и телефон (addAlarm)."""
import json, os, shutil, subprocess, sys, tempfile
from datetime import datetime, timedelta
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
os.environ["DEWIAR_STATE_DIR"] = tempfile.mkdtemp()
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import tools_remind as TR  # noqa: E402

r = TR.Reminders(lambda *a: None)
r.items = []
at = (datetime.now() + timedelta(hours=2)).replace(second=0, microsecond=0)
a = r.add(at, "Зайти к Ире")
b = r.add(at + timedelta(seconds=20), "зайти к Ире!")
ok(len(r.items) == 1 and b["id"] == a["id"] and b.get("exists"), "то же время и текст — одно напоминание, второе не заводим")
r.add(at + timedelta(minutes=5), "Зайти к Ире")
ok(len(r.items) == 2, "другое время — новое")
r.add(at, "Позвонить маме")
ok(len(r.items) == 3, "другой текст — новое")
r.add(at, "Зайти к Ире", repeat={"kind": "daily", "time": at.strftime("%H:%M")})
ok(len(r.items) == 4, "с повтором — другое дело")
r.add(at, "Таймер", kind="timer")
r.add(at, "Таймер", kind="timer")
ok(len([x for x in r.items if x["kind"] == "timer"]) == 2, "таймеры — всегда новые («ещё один таймер»)")
w1 = r.add(at.replace(hour=7, minute=0) + timedelta(days=1), "Будильник", kind="alarm")
w2 = r.add(at.replace(hour=7, minute=0) + timedelta(days=1), "Будильник", kind="alarm")
ok(w1["id"] == w2["id"], "будильник на ту же минуту — один")

node = shutil.which("node")
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok("Math.floor(+x.at / 60000) === min" in app and "exists: true" in app, "телефон: addAlarm — то же правило")
# заметка — так же: та же заметка второй раз — уже есть, а не «Покупки (2)»
os.environ["DEWIAR_WORKSPACE"] = tempfile.mkdtemp()
import workspace as WS  # noqa: E402
ws = WS.Workspace(None)
n1, n2, n3 = ws.save_note("Покупки", "хлеб, молоко"), ws.save_note("Покупки", "хлеб, молоко"), ws.save_note("Покупки", "сыр")
ok(n1 == n2 == "Заметки/Покупки.md" and n3 == "Заметки/Покупки (2).md", f"заметка второй раз — та же; другой текст — новая: {n1}, {n2}, {n3}")
ok("Такая заметка уже есть: «${a.title}»" in app and "Такое напоминание уже стоит" in app, "телефон: save_note и set_reminder — то же правило и честный итог")
# ревью 1.1.69: повтор несёт то, чего нет у прежнего (картинки, лекарство) — дописываем, не теряем; итог — «уже стоит»
r2 = TR.Reminders(lambda *a: None)
r2.items = []
base = r2.add(at, "Обсудить скрины с Сашей")
tw = r2.add(at, "Обсудить скрины с Сашей", extra={"note": "Заметки/Напоминания/скрины.md"})
ok(tw.get("exists") and r2.items[0].get("note") == "Заметки/Напоминания/скрины.md", "повтор с картинками — картинки дописаны к прежнему")
tw = r2.add(at, "Обсудить скрины с Сашей", extra={"care": True})
ok(r2.items[0].get("care") is True and len(r2.items) == 1, "повтор лекарством — у прежнего появляется «выпили?»")
import tools_remind as _TR  # noqa: E402
out = _TR.t_reminder({"text": "Обсудить скрины с Сашей", "at": at.strftime("%Y-%m-%d %H:%M")}, {"reminders": r2}) \
    if hasattr(_TR, "t_reminder") else None
ok(out is None or getattr(out, "out", {}).get("op") == "exists", f"итог действия при повторе — «уже стоит» (op exists): {str(out)[:70]}")
if fails:
    sys.exit(1)
print("ALL OK")
