"""Владелец 05.12 (отчёт №1330): «перенеси время выхода на автобус сегодня с 14:55 на 14:45» — Лира ответила «Перенесла»,
а в «Делах» стало два «Выйти на автобус»: модель вызвала set_reminder (с выдуманным cancel_id), старое осталось.
Теперь: (1) «с 14:55 на 14:45» — без модели, старое время само называет напоминание; (2) если модель на «перенеси» всё же
ставит новое с тем же текстом (или называет id заменяемого) — переносится имеющееся, второго не появляется."""
import os, sys, tempfile, types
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
import engine_tools as ET  # noqa: E402
from acts_quick import QuickMixin as Q  # noqa: E402


def fresh():
    r = TR.Reminders(lambda *a: None)
    r.items = []
    base = (datetime.now() + timedelta(hours=3)).replace(second=0, microsecond=0)
    bus = r.add(base, "Выйти на автобус")
    r.add(base + timedelta(hours=20), "Главные новости утра")
    return r, bus, base


# день — тот, на который стоит напоминание (оно через 3 часа: после 21:00 это уже завтра — проверка падала вечером)
ASK = "Перенеси время выхода на автобус {d} с {a} на {b}"
r, bus, base = fresh()
b2 = base - timedelta(minutes=10)
ask = ASK.format(d="сегодня" if base.date() == datetime.now().date() else "завтра", a=base.strftime("%H:%M"), b=b2.strftime("%H:%M"))
ch = ET.move_instead(r, ask, {"text": "Выйти на автобус", "at": b2.strftime("%H:%M"), "cancel_id": bus["id"]})
ok(ch and ch["id"] == bus["id"] and ch["when"].endswith("в " + b2.strftime("%H:%M")), f"модель назвала заменяемое (cancel_id) — переносим его: {ch}")
ch = ET.move_instead(r, "сдвинь выход на автобус на 10 минут раньше", {"text": "выйти на автобус!", "when": "в " + b2.strftime("%H:%M")})
ok(ch and ch["id"] == bus["id"], "тот же текст при «на 10 минут раньше» — переносим имеющееся")
ok(ET.move_instead(r, "напомни в 18:00 позвонить маме", {"text": "Позвонить маме", "at": "18:00"}) is None, "обычное «напомни» — новое, как раньше")
ok(ET.move_instead(r, "перенеси звонок маме на 18:00", {"text": "Позвонить маме", "at": "18:00"}) is None, "переносить нечего (такого нет) — не выдумываем")
ok(ET.move_instead(r, ask, {"text": "Выйти на автобус", "repeat": "daily", "at": "8:00"}) is None, "с повтором — не трогаем (решает модель)")

# через вызов действия: set_reminder при «перенеси» -> изменение, второго напоминания нет
class Box:
    class fuse:
        @staticmethod
        def tripped(_m): return False
    def policy(self, _n): return True, False
    def title(self, n): return n
    def guard(self, n, a): return "", False, ""
    def auto_ok(self, n, a): return False


ran = []
eng = types.SimpleNamespace(reminders=r, toolbox=Box(), emit=lambda *a, **k: None, _reminder_time_guard=lambda asked, a: a)
eng.toolbox.run = lambda n, a, **k: (ran.append((n, a)), TR.t_change_reminder(a, {"reminders": r}) if n == "change_reminder" else "новое")[1]
src = (ROOT / "core/engine_tools.py").read_text(encoding="utf-8")
ok('ch = move_instead(getattr(self, "reminders", None), asked, args)' in src and 'name, args = "change_reminder", ch' in src,
   "в ходе: set_reminder при «перенеси» -> change_reminder до выполнения")
out = TR.t_change_reminder(ch := ET.move_instead(r, ask, {"text": "Выйти на автобус", "at": b2.strftime("%H:%M")}), {"reminders": r})
buses = [x for x in r.items if x["text"] == "Выйти на автобус"]
ok(len(buses) == 1 and buses[0]["at"].startswith(b2.strftime("%Y-%m-%dT%H:%M")) and out.startswith("Изменено"), "одно «Выйти на автобус», на новом времени: " + out[:60])

# без модели: «с 14:55 на 14:45»
r, bus, base = fresh()
said = []
q = types.SimpleNamespace(reminders=r, emit=lambda *a, **k: None, _say_quick=lambda m, *a, **k: said.append(m), REM_FROM_TO_RX=Q.REM_FROM_TO_RX)
q._rem_from_to = types.MethodType(Q._rem_from_to, q)
done = Q._rem_from_to(q, ask.lower(), ask, None)
buses = [x for x in r.items if x["text"] == "Выйти на автобус"]
ok(done and len(buses) == 1 and buses[0]["at"].startswith(b2.strftime("%Y-%m-%dT%H:%M")), "«с 14:55 на 14:45» — сразу, без модели, то же напоминание")
ok(said and "Перенесла" in said[0] and "Выйти на автобус" in said[0], "и сказано, что именно: " + (said[0] if said else ""))
ok(not Q._rem_from_to(q, "перенеси встречу с 03:07 на 03:20", "", None), "в старое время ничего нет — решает модель")
# через полночь: «с 00:05 на 23:55» — на 10 минут раньше (сегодня 23:55), а не почти на сутки позже (ловилось вечером)
if 1 <= datetime.now().hour < 23:
    r.items = []
    mid = (datetime.now() + timedelta(days=1)).replace(hour=0, minute=5, second=0, microsecond=0)
    r.add(mid, "Проверить духовку")
    q.reminders = r
    ok(Q._rem_from_to(q, "перенеси проверить духовку с 00:05 на 23:55", "", None)
       and r.items[0]["at"].startswith((mid - timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M")), "через полночь — ближайшее время: " + r.items[0]["at"])
import json  # noqa: E402
sc = {x["id"]: x for x in json.loads((ROOT / "data/exam/scenarios.json").read_text(encoding="utf-8"))["scenarios"]}
ok((sc.get("rem_move1205") or {}).get("state", {}).get("reminder", {}).get("one") and 'want.get("one")' in (ROOT / "core/exam.py").read_text(encoding="utf-8"),
   "сценарий экзамена: перенести — и проверка, что такое напоминание одно")
if fails:
    sys.exit(1)
print("ALL OK")
