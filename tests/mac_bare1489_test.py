"""№1489 (15.12, macOS 27, «десятая попытка»): полоса над студией. Восемь раз прятали слои строки заголовка — на новой
macOS появлялся следующий. Теперь у студии строки заголовка нет совсем (без NSWindowStyleMaskTitled): системные кнопки
окна — на прежнем месте, углы скруглены, Cmd+W закрывает; самопроверка: окно не взяло клавиатуру — строка возвращается.
Проверка — на поддельном AppKit (Cocoa в Linux нет)."""
import os
import sys
import types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core")); sys.path.insert(0, str(ROOT / "ui"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


calls = []


class View:
    def __init__(self, fr=((0, 0), (0, 0))):
        self.fr, self.subs, self.parent, self.flipped = fr, [], None, False

    @classmethod
    def alloc(cls):
        return cls.__new__(cls)

    def initWithFrame_(self, fr):
        View.__init__(self, fr)
        return self

    def frame(self):
        (x, y), (w, h) = self.fr
        return types.SimpleNamespace(origin=types.SimpleNamespace(x=x, y=y), size=types.SimpleNamespace(width=w, height=h))

    def subviews(self):
        return self.subs

    def superview(self):
        return self.parent

    def addSubview_(self, v):
        self.subs.append(v); v.parent = self

    def addSubview_positioned_relativeTo_(self, v, pos, rel):
        self.addSubview_(v)

    def removeFromSuperview(self):
        self.parent.subs.remove(self); self.parent = None

    def isFlipped(self):
        return self.flipped

    def setAutoresizingMask_(self, m):
        self.mask = m

    def addTrackingArea_(self, ta):
        pass

    def setFrameOrigin_(self, o):
        self.fr = (o, self.fr[1])

    def setWantsLayer_(self, v):
        self.layer_ = types.SimpleNamespace(setCornerRadius_=lambda r: calls.append(("radius", r)),
                                            setMasksToBounds_=lambda v: calls.append(("clip", v)))

    def layer(self):
        return self.layer_


class Btn(View):
    def setTarget_(self, t):
        self.target = t

    def setAction_(self, a):
        self.action = a


AK = types.ModuleType("AppKit")
AK.NSView = View
AK.NSColor = types.SimpleNamespace(clearColor=lambda: "clear")
AK.NSTrackingArea = types.SimpleNamespace(alloc=lambda: types.SimpleNamespace(initWithRect_options_owner_userInfo_=lambda *a: "ta"))
AK.NSWindow = types.SimpleNamespace(standardWindowButton_forStyleMask_=lambda i, m: Btn(((0, 0), (14, 16))))
AK.NSEvent = types.SimpleNamespace(addLocalMonitorForEventsMatchingMask_handler_=lambda m, h: calls.append(("keys", m)) or "mon")
ACTIVE = [True]
AK.NSApplication = types.SimpleNamespace(sharedApplication=lambda: types.SimpleNamespace(isActive=lambda: ACTIVE[0]))
OBJC = types.ModuleType("objc")
OBJC.super = super
sys.modules["AppKit"], sys.modules["objc"] = AK, OBJC
_pt = types.ModuleType("PyObjCTools"); _ah = types.ModuleType("PyObjCTools.AppHelper"); _ah.callAfter = lambda fn: fn()
_pt.AppHelper = _ah
sys.modules.setdefault("PyObjCTools", _pt); sys.modules.setdefault("PyObjCTools.AppHelper", _ah)
import macui  # noqa: E402
macui.threading.Timer = lambda t, fn: types.SimpleNamespace(start=lambda: calls.append(("check", t)))
macui.log = lambda t: calls.append(("log", t))


class Win:
    def __init__(self, key_ok=True, is_key=True):
        self.m, self.key_ok, self.is_key, self.opaque = 1 | 2 | 4 | 8 | (1 << 15), key_ok, is_key, True
        self.cv = View(((0, 0), (1200, 800)))
        self.frame_view = View(((0, 0), (1200, 800)))
        self.frame_view.addSubview_(self.cv)

    def styleMask(self): return self.m
    def setStyleMask_(self, v): self.m = v
    def canBecomeKeyWindow(self): return self.key_ok
    def setOpaque_(self, v): self.opaque = v
    def setBackgroundColor_(self, c): calls.append(("bg", c))
    def setHasShadow_(self, v): pass
    def contentView(self): return self.cv
    def invalidateShadow(self): pass
    def isVisible(self): return True
    def isKeyWindow(self): return self.is_key
    def makeKeyWindow(self): pass


w = Win()
r = macui._no_titlebar(w)
ok(not w.m & 1 and w.m & 8 and w.m & 4 and w.m & 2, f"строки заголовка нет; размер, свернуть, закрыть — остались: {r}")
grp = [v for v in w.frame_view.subs if isinstance(v, macui._BTN["cls"])]
ok(len(grp) == 1 and len(grp[0].subs) == 3 and [b.action for b in grp[0].subs] == ["closeWin:", "miniWin:", "zoomWin:"]
   and all(b.target is grp[0] for b in grp[0].subs), "три системные кнопки окна — свои действия (у окна без строки performClose пищит)")
ok([b.fr[0][0] for b in grp[0].subs] == [14, 34, 54] and grp[0].fr[0][1] == 800 - 46, "кнопки — слева сверху, по центру отступа 46 px")
ok(("radius", 10.0) in calls and not w.opaque and ("bg", "clear") in calls, "углы скруглены, окно прозрачное за ними")
ok(("keys", 1 << 10) in calls and any(c[0] == "check" for c in calls), "Cmd+W — свой; самопроверка клавиатуры запланирована")
ok(macui._no_titlebar(w) == "без строки (уже)" and len([v for v in w.frame_view.subs if isinstance(v, macui._BTN["cls"])]) == 1,
   "второй показ — без повторов")
macui._bare_check(w, 1 | 2 | 4 | 8)
ok(not w.m & 1 and any("клавиатура — у студии" in str(c) for c in calls), "самопроверка: клавиатура у студии — остаётся без строки")

# самопроверка не прошла: строка возвращается, кнопки убраны, полоса перетаскивания — заново
w2 = Win(is_key=False)
macui._BARE["fail"] = ""
macui._no_titlebar(w2)
macui._drag_strip = lambda nw: calls.append(("drag-again",)) or True
macui._bare_check(w2, w2.m | 1)
ok(w2.m & 1 and w2.opaque and not [v for v in w2.frame_view.subs if isinstance(v, macui._BTN["cls"])] and ("drag-again",) in calls,
   "клавиатура не у студии — системная строка вернулась, свои кнопки убраны, перетаскивание поставлено заново")
ok(macui._BARE["fail"] and not macui._bare_wanted(), "до конца запуска — системная строка (не мигать туда-обратно)")

# окно pywebview не принимает клавиатуру без строки — сразу оставить системную
macui._BARE["fail"] = ""
w3 = Win(key_ok=False)
r = macui._no_titlebar(w3)
ok(w3.m & 1 and "оставили системную" in r, "окно без строки не принимает клавиатуру — строка не убирается")

# настройка: ui.mac_titlebar = "system" — прежняя строка
macui._BARE["fail"] = ""
macui.A = types.SimpleNamespace(ui_settings=lambda: {"mac_titlebar": "system"})
ok(not macui._bare_wanted(), "ui.mac_titlebar = system — прежняя прозрачная строка")
macui.A = types.SimpleNamespace(ui_settings=lambda: {})
ok(macui._bare_wanted(), "по умолчанию — без строки")

src = (ROOT / "ui/macui.py").read_text(encoding="utf-8")
seam = src.split("def seamless")[1].split("\ndef ")[0]
ok("_no_titlebar(nw) if _bare_wanted()" in seam and seam.index("_no_titlebar(nw)") < seam.index("drag = _drag_strip(nw)"),
   "в seamless: сначала убрать строку, потом полоса перетаскивания (рамка окна меняется)")
ok("int(nw.styleMask()) & 1:\n                nw.setBackgroundColor_(col)" in src, "перекраска подложки не красит прозрачное окно без строки (углы)")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
