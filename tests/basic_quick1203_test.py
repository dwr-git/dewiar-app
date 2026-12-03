"""«Базовый разговор» (03.12): что нашли обычные диалоги голосом (tests/basic_talk_test.py) — и починено без модели:
«нет, другую» — другая станция; «хватит музыки» — выключить; «повтори» после ответа — тот же ответ; «отмени будильник» —
снят; «поставь будильник» — «на какое время?» — «на 7:30» без имени; «отмени» сразу после «поставь таймер» — снят (а не
«сплю до имени»); «какая погода?» — «а завтра?» без имени; быстрый ответ держит разговор, как ответ модели."""
import os, sys, time, types
from datetime import datetime, timedelta
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import acts_quick as AQ  # noqa: E402
import answer_rules as AR  # noqa: E402
import music  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


for t in ["нет, другую", "не, давай другую", "нет другую станцию"]:
    ok((music.parse(t, active=True) or {}).get("op") == "next", f"«{t}» при музыке — другая станция")
for t in ["хватит музыки", "выключи музыку", "хватит радио"]:
    ok((music.parse(t, active=True) or {}).get("op") == "stop", f"«{t}» — выключить")
for t in ["повтори", "Лира, повтори", "повтори пожалуйста", "что ты сказала?", "не расслышал", "скажи ещё раз"]:
    ok(AR.SAY_AGAIN_RX.match(t) is not None, f"«{t}» — сказать последний ответ ещё раз")
ok(AR.SAY_AGAIN_RX.match("повтори таблицу умножения") is None, "«повтори таблицу умножения» — это вопрос, а не «скажи ещё раз»")


class Rem:
    def __init__(self, items):
        self.items = items

    def remove(self, i):
        self.items[:] = [x for x in self.items if x["id"] != i]


def eng(items=()):
    e = types.SimpleNamespace(reminders=Rem(list(items)), said=[], made=[], alarm=None)
    e._say_quick = lambda msg, said, via=None, **k: e.said.append(msg)
    e._set_reminder_fast = lambda r, via=None: e.made.append(r)
    for n in ("_alarm_ask_cmd", "_alarm_off_cmd", "_undo_cmd", "_undo_due"):
        setattr(e, n, types.MethodType(getattr(AQ.QuickMixin, n), e))
    e.ALARM_ASK_RX, e.UNDO_RX = AQ.QuickMixin.ALARM_ASK_RX, AQ.QuickMixin.UNDO_RX
    return e


e = eng()
ok(e._alarm_ask_cmd("Лира, поставь будильник") and e.said[-1] == "На какое время поставить будильник?", "«поставь будильник» без времени — спрашивает время")
ok(e._alarm_ask_cmd("На 7:30") and e.made and e.made[-1]["kind"] == "alarm" and e.made[-1]["at"].strftime("%H:%M") == "07:30",
   "ответ «на 7:30» без имени — будильник на 7:30")
ok(not e._alarm_ask_cmd("На 8:00"), "спросили один раз — следующий «на 8» уже не будильник")
e = eng()
ok(not e._alarm_ask_cmd("на семь"), "не спрашивали — «на семь» не трогаем")

at = (datetime.now() + timedelta(days=1)).replace(hour=7, minute=0, second=0, microsecond=0).isoformat()
at2 = (datetime.now() + timedelta(days=1)).replace(hour=8, minute=30, second=0, microsecond=0).isoformat()
e = eng([{"id": "a1", "kind": "alarm", "at": at}])
ok(e._alarm_off_cmd("Лира, отмени будильник") and not e.reminders.items and "снят" in e.said[-1], f"«отмени будильник» — снят: {e.said[-1:]}")
e = eng([{"id": "a1", "kind": "alarm", "at": at}, {"id": "a2", "kind": "alarm", "at": at2}])
ok(e._alarm_off_cmd("выключи будильник на 8:30") and [x["id"] for x in e.reminders.items] == ["a1"], "два будильника — «на 8:30» снимает тот")
e = eng([{"id": "a1", "kind": "alarm", "at": at}, {"id": "a2", "kind": "alarm", "at": at2}])
ok(e._alarm_off_cmd("удали все будильники") and not e.reminders.items, "«удали все будильники» — все")
ok(not eng()._alarm_off_cmd("отмени будильник"), "будильников нет — решает модель")

e = eng([{"id": "t1", "kind": "timer", "at": at}])
e._last_made = ("t1", "timer", time.monotonic())
ok(e._undo_due("отмени") and e._undo_due("нет, не надо"), "«отмени» сразу после таймера — про таймер, а не «замолчи»")
ok(e._undo_cmd("Лира, отмени") and not e.reminders.items and e.said[-1] == "Таймер отменён.", "«отмени» — только что поставленный таймер снят")
e = eng([{"id": "t1", "kind": "timer", "at": at}])
e._last_made = ("t1", "timer", time.monotonic() - 300)
ok(not e._undo_due("отмени") and not e._undo_cmd("отмени"), "через 5 минут «отмени» — уже не про таймер")

src = (ROOT / "core/engine_audio.py").read_text(encoding="utf-8")
ok(src.count("not self._undo_due(") == 2, "слух: «Лира, отмени» и «отмени» в разговоре — сначала проверить «только что поставленное»")
em = (ROOT / "core/engine_music.py").read_text(encoding="utf-8")
ok("self._wx_at, self._wx_city" in em and "завтра|послезавтра|сегодня" in em, "погода: «а завтра?», «а в Москве?» сразу после ответа — та же погода")
ea = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok("SAY_AGAIN_RX.match(text)" in ea and "self._last_answer = (turn.full.strip(), time.monotonic())" in ea, "«повтори» — последний ответ модели без модели")
print("ALL OK" if not fails else f"FAILED: {len(fails)}")
sys.exit(1 if fails else 0)
