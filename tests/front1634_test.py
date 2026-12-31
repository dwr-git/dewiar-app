"""№1634 (31.12, Windows 11): «интерфейс Лиры и студия открываются на фоне всего остального». «Поверх всех окон» по умолчанию выключено, а звать виджет
настройка обещает «по имени или из значка в трее» — но видимый виджет show() не трогал вовсе, а новая студия вперёд не просилась. Поднимаем
порядок окон без фокуса; «поверх всех» не включаем. user32 — запись вызовов: настоящей Windows здесь нет."""
import ctypes, os, sys, types
from ctypes import wintypes
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "ui")); sys.path.insert(0, str(ROOT / "core"))
fails, CALLS, FG = [], [], [0]


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


class Fn:
    def __init__(self, name):
        self.name = name

    def __call__(self, *a):
        CALLS.append((self.name, *[getattr(x, "value", x) for x in a]))
        return FG[0] if self.name == "GetForegroundWindow" else 1


class Dll:
    def __init__(self, *a, **k):
        pass

    def __getattr__(self, n):
        f = Fn(n)
        setattr(self, n, f)
        return f


ctypes.WinDLL = Dll
ctypes.WINFUNCTYPE = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)
import winshell as WS  # noqa: E402
pos = lambda: [(c[2] if c[2] is not None and c[2] < 2 ** 40 else c[2] - 2 ** 64, c[7]) for c in CALLS if c[0] == "SetWindowPos"]   # noqa: E731
WS.lift(77)
ok([p[0] for p in pos()] == [-1, -2], f"поднять: на миг наверх и сразу обычным окном {pos()}")
ok(all(f & 0x10 and f & 0x4000 and f & 3 == 3 for _, f in pos()), "без фокуса, места и размера, не ждём чужой поток")
CALLS.clear(); FG[0] = 77
WS.front(77)
ok(not pos(), "Windows пустила вперёд — порядок не трогаем")
CALLS.clear(); FG[0] = 5
WS.front(77)
ok([p[0] for p in pos()] == [-1, -2], "не пустила (позвали голосом) — студия хотя бы на виду")

import app  # noqa: E402
app.WIN, app.winshell = True, WS
a = app.Api.__new__(app.Api)
shown = []
a.mode, a.in_tray, a.popped = "card", False, False
a.wins = {"card": types.SimpleNamespace(show=lambda: shown.append(1))}
a._hwnd, a._win_shape = (lambda m: 77), (lambda m: None)
WS.visible = lambda h: True
for top, want in ((False, [-1, -2]), (True, [])):
    app.ON_TOP[0] = top
    CALLS.clear()
    a.show()
    ok([p[0] for p in pos()] == want and not shown, f"виджет виден, «поверх всех» {'включено — не трогаем' if top else 'выключено — позвали, поднялся'}")
WS.visible, app.ON_TOP[0] = (lambda h: False), False
CALLS.clear()
a.show()
ok(shown and [p[0] for p in pos()][-2:] == [-1, -2], "был в трее — показан и поднят")
WS.visible = lambda h: True
app.Api.busy_screen = lambda self: True
CALLS.clear()
a.show()
ok(not pos(), "игра или фильм на весь экран — не лезем")
app.Api.busy_screen = lambda self: False
a._pad, a._pad_on = types.SimpleNamespace(native=types.SimpleNamespace(Handle=types.SimpleNamespace(ToInt64=lambda: 88))), True
CALLS.clear()
a.show()
ok([c[1] for c in CALLS if c[0] == "SetWindowPos"] == [88, 88, 77, 77], "блокнот рядом с виджетом поднимается вместе с ним")
src = (ROOT / "ui/app.py").read_text(encoding="utf-8")
ok("winshell.front(int(win.native.Handle.ToInt64()))" in src and "(winshell.raise_top if ON_TOP[0] else winshell.lift)(h)" in src,
   "новая студия — вперёд; повторный запуск ярлыка не делает виджет «поверх всех» навсегда")
print("—" * 40)
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
