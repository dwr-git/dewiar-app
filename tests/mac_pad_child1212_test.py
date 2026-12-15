"""Владелец 12.12 (Mac): «если открыт Пульт — он некрасиво налегает на виджет Лиры; тяну за виджет — он открепляется от
редактора и сам по себе; это очень важная функция». На Mac виджет таскает система — программа о перемещении не узнаёт,
и лист оставался на месте. Теперь лист — дочернее окно виджета (AppKit addChildWindow:ordered: NSWindowBelow): ездит с
ним сам и плавно, лежит под виджетом; скрыть и «на весь экран» — отцепить. Проверка — на заглушках AppKit."""
import os, sys, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "ui")); sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


class NSWin:
    def __init__(self, name, level=3):
        self.name, self.parent, self.kids, self.lvl, self.movable = name, None, [], level, True

    def setMovable_(self, v):
        self.movable = v

    def parentWindow(self):
        return self.parent

    def addChildWindow_ordered_(self, w, order):
        self.kids.append((w, order)); w.parent = self

    def removeChildWindow_(self, w):
        self.kids = [k for k in self.kids if k[0] is not w]; w.parent = None

    def level(self):
        return self.lvl

    def setLevel_(self, v):
        self.lvl = v

    def collectionBehavior(self):
        return 321

    def setCollectionBehavior_(self, v):
        self.cb = v


src = (ROOT / "ui/macui.py").read_text(encoding="utf-8")
ns = {}
code = src[src.index("    def _pad_child(self, on):"):]
code = code[:code.index("\n    def ", 10)]
exec("class M:\n" + code, {"_main": lambda fn: fn(), "log": print}, ns)
M = ns["M"]
card, pad = NSWin("card", 3), NSWin("pad", 0)
m = M(); m._pad = types.SimpleNamespace(native=pad); m.wins = {"card": types.SimpleNamespace(native=card)}
m._pad_child(True)
ok(pad.parent is card and card.kids == [(pad, -1)] and pad.lvl == 3 and m._pad_attached, "открыли — лист дочернее окно виджета, под ним (NSWindowBelow), того же уровня")
ok(pad.movable is False, "№1454: сам лист не утащить отдельно — тянут виджет или верх листа, едут оба")
m._pad_child(True)
ok(len(card.kids) == 1, "второй раз — не цепляем дважды")
m._pad_child(False)
ok(pad.parent is None and not card.kids and pad.movable and not m._pad_attached, "скрыли — отцепили")
ok("self._pad_child(False)" in src[src.index("def pad_hide"):src.index("def pad_full")] and
   "self._pad_child(False)" in src[src.index("def pad_full"):src.index("def snip_show")], "скрыть и «на весь экран» — отцепляют")
ok("self._pad_child(True)" in src[src.index("def _pad_apply"):src.index("def _pad_child")], "лист на месте у виджета — прицеплен")
mv = src[src.index("    def move_to(self, mode, x, y):"):src.index("    def _place(")]
ok('not getattr(self, "_pad_attached", False)' in mv and 'not getattr(self, "_pad_full", False)' in mv,
   "прицепленный лист move_to не двигает второй раз; не прицепился — ведёт сам (№1454), на весь экран — не трогает")
# №1454: native — обёртка pywebview (окно — в .window); и окна Cocoa нет вовсе — лист ведём сами, в журнале — почему
class Wrap:
    def __init__(self, w): self.window = w
card2, pad2 = NSWin("card", 3), NSWin("pad", 0)
said = []
exec("class M2:\n" + code, {"_main": lambda fn: fn(), "log": said.append}, ns)
m2 = ns["M2"](); m2._pad = types.SimpleNamespace(native=Wrap(pad2)); m2.wins = {"card": types.SimpleNamespace(native=Wrap(card2))}
m2._pad_child(True)
ok(pad2.parent is card2 and m2._pad_attached and said[-1].endswith("прицеплен"), f"native — обёртка: окно берём у неё, лист прицеплен: {said}")
m3 = ns["M2"](); m3._pad = types.SimpleNamespace(native=object()); m3.wins = {"card": types.SimpleNamespace(native=object())}
m3._pad_child(True)
ok(m3._pad_attached is False and "веду лист сам" in said[-1], f"окна Cocoa нет — не прицеплен, лист ведёт программа (move_to): {said[-1]}")
sm = src[src.index("    def set_mode(self, mode, auto=False):"):]
ok("self.pad_hide()" in sm[:sm.index("self.wins[src].hide()")], "ревью 1.1.80: виджет свернулся — лист прячется, а не висит у спрятанной карточки")
ok("setCollectionBehavior_(cn.collectionBehavior())" in src, "лист — на всех рабочих столах, как виджет")
app = (ROOT / "ui/app.py").read_text(encoding="utf-8")
ok("self._pad_child(False)" in app[app.index("def _pad_reset"):app.index("def _pad_reset") + 400], "окно листа закрывается — сначала отцепить")
ok('if MAC and hasattr(self, "_pad_child"):' in app, "и при первом показе листа")
# владелец 12.12 (Mac): «защёлки закругляются, под закруглением видна прозрачность» — окно листа заходит под виджет на
# PAD_OVER_MAC, защёлки уходят под карточку; за виджетом лист едет с тем же заходом
app_src = (ROOT / "ui/app.py").read_text(encoding="utf-8")
geo = app_src[app_src.index("    def _pad_geom(self):"):app_src.index("    def _pad_pref_side(self):")]
ok("if MAC:" in geo and "gap += over" in geo and 'x -= over' in geo and '"over": over' in geo, "Mac: окно листа заходит под виджет (защёлки — под карточку)")
fol = app_src[app_src.index("    def _pad_follow_at(self, x, y):"):app_src.index("    def _pad_js(self, code):")]
ok('x - (g["gap"] - ov) - g["w"]' in fol and 'x + SIZES["card"][0] - ov' in fol, "за виджетом — с тем же заходом под него, а не в сторону на его ширину")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
