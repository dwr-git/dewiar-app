"""№1312 (04.12, Миша): «через 35 минут уточнение по поводу мероприятий в субботу, я уже уточнил, отмени» — модель
отменила «пора выключать комп и бежать на автобус» (16:38), а «Уточнить по поводу мероприятия на субботу» осталось;
сказала «отменила», потому что инструмент отвечал просто «Отменил.». Теперь: (1) выбранное напоминание не делит с просьбой
ни одного слова, а другое делит — не отменяем, подсказываем модели подходящее; (2) результат называет, что именно отменено,
и быстрое подтверждение говорит это вслух."""
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
os.environ.setdefault("DEWIAR_NO_WHERE", "1")
os.environ["DEWIAR_HOME"] = tempfile.mkdtemp()
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import tools_remind as TR  # noqa: E402
import engine_tools as ET  # noqa: E402
import fast_confirm as F  # noqa: E402


class Rem:
    """Хранилище напоминаний в памяти: те же find/cancel, что у настоящего."""
    def __init__(self, items):
        self.items = items
        import threading
        self._lock = threading.Lock()

    find = TR.Reminders.find
    cancel = TR.Reminders.cancel

    def _save(self):
        pass


now = datetime.now().replace(second=0, microsecond=0)


def fresh():
    return Rem([{"id": "r1", "text": "Уточнить по поводу мероприятия на субботу", "at": (now + timedelta(minutes=35)).isoformat()},
                {"id": "r2", "text": "А - пора выключать комп и бежать на автобус.", "at": (now + timedelta(minutes=73)).isoformat()}])


ask = "через 35 минут уточнение по поводу мероприятий в субботу, я уже уточнил, отмени"
rem = fresh()
why = ET.cancel_mismatch(rem, ask, {"id": "16:38 А - пора выключать комп и бежать на автобус."})
ok(why.startswith("Не отменено") and "r1" in why and "субботу" in why, "не то напоминание — не отменяем и называем подходящее: " + why[:90])
ok(len(rem.items) == 2, "ничего не удалено")
ok(ET.cancel_mismatch(rem, ask, {"id": "r1"}) == "", "выбрано то, о чём просят, — отменяем как прежде")
ok(ET.cancel_mismatch(rem, "отмени напоминание", {"id": "r2"}) == "", "просьба без подробностей — модели виднее, не мешаем")
ok(ET.cancel_mismatch(rem, "отмени автобус", {"id": "r2"}) == "", "одно общее слово — отменяем")
ok(ET.cancel_mismatch(None, ask, {"id": "r2"}) == "", "нет хранилища — не мешаем")

# через сам вызов инструмента: проверка стоит до выполнения
class Turn:
    asked, via_job = ask, False


class Box:
    class fuse:
        @staticmethod
        def tripped(_m):
            return False

    def policy(self, _n):
        return True, False

    def title(self, n):
        return n


class Eng:
    reminders = fresh()
    toolbox = Box()

    def emit(self, *a, **k):
        pass


r = str(ET.ToolsMixin._use_tool(Eng(), Turn(), {"name": "cancel_reminder", "args": {"id": "r2"}}, []))
ok(r.startswith("Не отменено") and len(Eng.reminders.items) == 2, "в ходе: неверная отмена остановлена до выполнения")

# результат инструмента называет, что отменено
rem = fresh()
out = TR.t_cancel_reminder({"id": "r1"}, {"reminders": rem})
ok(out.startswith("Отменено: «Уточнить по поводу мероприятия на субботу»") and len(rem.items) == 1, "результат: что именно отменено — " + out[:70])
ok(TR.t_cancel_reminder({"id": "нет такого"}, {"reminders": rem}) == "Не нашёл такого напоминания.", "не нашли — так и говорим")
say = F.confirm("отмени уточнение про субботу", [{"name": "cancel_reminder"}], [out])
ok(say == "Отменил: «Уточнить по поводу мероприятия на субботу».", "вслух — что отменено: " + say)
ok(F.confirm("отмени", [{"name": "cancel_reminder"}], ["Не отменено: «А»"]) == "", "«Не отменено» — решает модель")

import json  # noqa: E402
sc = {x["id"]: x for x in json.loads((ROOT / "data/exam/scenarios.json").read_text(encoding="utf-8"))["scenarios"]}
c = sc.get("cancel_right1312") or {}
ok(c.get("group") == "Напоминания" and len(c.get("steps") or []) == 3 and c.get("state", {}).get("reminder", {}).get("gone"),
   "сценарий экзамена: два напоминания, отменить одно — и проверка, что ушло именно оно")
src = (ROOT / "core/exam.py").read_text(encoding="utf-8")
ok('want.get("gone")' in src, "экзамен проверяет «gone»: такого напоминания больше нет")

if fails:
    sys.exit(1)
print("ALL OK")
