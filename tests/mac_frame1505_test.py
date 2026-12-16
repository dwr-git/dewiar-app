"""№1505, №1506, №1504 (16.12, Mac, 1.1.88; владелец: «смотрится как кусок квадрата, который невозможно свернуть,
переместить или закрыть — просто ужасающе»).
1) Окно студии без строки заголовка (№1489, 1.1.88) убрано целиком: студия — в системной рамке macOS с прозрачной строкой
   (seamless): «светофор», перетаскивание, свернуть, полный экран и скругление — системные. Строку заголовка у окна не
   снимаем (NSWindowStyleMaskTitled), своих кнопок окна не рисуем, настройки ui.mac_titlebar нет.
2) Окно напоминания, заменённое новым, пока ещё создавалось (три напоминания за 9 секунд), не остаётся без хозяина:
   при показе оно закрывается само, крестик закрывает его по id, «закрыть» повторяется, пока окно не сообщит «закрыто»."""
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "ui")); sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


# ---------- 1. студия на Mac — в системной рамке ----------
mac = (ROOT / "ui/macui.py").read_text(encoding="utf-8")
code = "\n".join(l for l in mac.splitlines() if not l.lstrip().startswith("#"))
ok(not re.search(r"setStyleMask_\([^)]*&\s*~\s*1\b", code), "у окна студии строку заголовка не снимаем (NSWindowStyleMaskTitled остаётся)")
ok("standardWindowButton_forStyleMask_" not in code and "DewiarWinButtons" not in code, "своих кнопок окна не рисуем — системный «светофор»")
ok("mac_titlebar" not in code and "_no_titlebar" not in code and "_bare_" not in code, "режима «без строки» и его настройки нет")
seam = mac[mac.index("def seamless(win):"):mac.index("\n\n\n", mac.index("def seamless(win):"))]
ok("setTitlebarAppearsTransparent_(True)" in seam and "_drag_strip(nw)" in seam and "setOpaque_(False)" not in seam,
   "строка заголовка — прозрачная, окно тянется за верх, не прозрачное само (углы и тень — системные)")
op = mac[mac.index("    def open_settings(self"):mac.index("    def _raise_studio(self)")]
ok("frameless" not in op and "transparent" not in op, "студия создаётся обычным окном — не frameless и не прозрачным")
ok(not (ROOT / "tests/mac_bare1489_test.py").exists(), "проверка прежнего режима убрана вместе с ним")

# ---------- 2. окно напоминания без хозяина ----------
import app  # noqa: E402


class FW:
    """Окно pywebview: «закрыть», пока окно ещё создаётся (Cocoa), ничего не делает — закроется только со второго раза."""
    def __init__(self, late=0):
        self.late, self.calls, self.gone, self.hidden = late, 0, False, False
        self.events = type("E", (), {})()

    def destroy(self):
        self.calls += 1
        if self.calls > self.late:
            self.gone = True

    def hide(self):
        self.hidden = True


a = app.Api.__new__(app.Api)
L = lambda *ws: {id(w): (r, w) for r, w in ws}                    # реестр живых окон: id(окна) -> (rid, окно)
old, new = FW(late=1), FW()
a._alarms, a._alarms_live, a._alarm, a._alarm_id = {"r1": old}, L(("r1", old)), old, "r1"
app.Api._alarm_drop(a, "r1")                         # пришло новое напоминание — прежнее закрываем, а оно ещё создаётся
a._alarms["r2"], a._alarm, a._alarm_id = new, new, "r2"; a._alarms_live[id(new)] = ("r2", new)
ok(old.calls == 1 and not old.gone, "первое «закрыть» ушло в пустоту (окно ещё создавалось)")
time.sleep(1.8)
ok(old.gone and old.calls == 2, "через 1,5 с — ещё раз, и окно закрыто")
ok(not new.gone, "новое окно не трогаем")

# то же напоминание пришло снова (тот же rid): прежнее окно не теряется из реестра
same1, same2 = FW(late=1), FW()
a._alarms, a._alarms_live, a._alarm, a._alarm_id = {"r5": same1}, L(("r5", same1)), same1, "r5"
app.Api._alarm_drop(a, "r5")
a._alarms["r5"], a._alarm = same2, same2; a._alarms_live[id(same2)] = ("r5", same2)
time.sleep(1.8)
ok(same1.gone and not same2.gone, "тот же rid пришёл снова — старое окно всё равно закрыто со второго раза, новое на месте")

w3, cur = FW(late=5), FW()
a._alarms, a._alarms_live, a._alarm, a._alarm_id = {"r3": cur}, L(("r3", w3), ("r3", cur)), cur, "r3"
app.Api.close_alarm(a, "r3")
ok(w3.calls >= 1 and cur.gone, "крестик закрывает и текущее окно, и заменённое с тем же id")
w4 = FW()
a._alarms, a._alarms_live, a._alarm = {"r2": new}, L(("r4", w4), ("r2", new)), new
app.Api.close_alarm(a, "r4")
ok(w4.calls == 1 and not new.gone, "крестик заменённого окна закрывает его по id, текущее — не трогает")
app.Api.close_alarm(a, "")
ok(new.gone, "без id — закрыть все, и текущее тоже")

src = (ROOT / "ui/app.py").read_text(encoding="utf-8")
sa = src[src.index("    def show_alarm("):src.index("    def _alarm_keep_top(")]
ok("if self._alarm_wins().get(rid) is not win:" in sa and "self._alarm_kill(rid, win)" in sa,
   "окно, которое заменили, пока оно грузилось, при показе закрывается, а не появляется без хозяина")
ok("self._alarm_live()[id(win)] = (rid, win)" in sa and "self._alarm_live().pop(k, None)" in sa, "живые окна — по самому окну, до события «закрыто»")
ok('setattr(self, "_alarm", None) if getattr(self, "_alarm", None) is win else None' in sa and "+= self._alarm_closed" not in sa,
   "закрылось старое окно — текущее (новое) не обнуляется и держится наверху")

print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
