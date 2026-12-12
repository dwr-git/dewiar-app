"""№933 (20.11, macOS 27, 1.0.51: «мимо 😉, последняя версия тоже не решила»): полоса под светофором студии осталась, хотя
отступ снят и подложка в цвет страницы. С macOS 26 WebKit рисует под строкой заголовка «карман» края прокрутки. Теперь его
прячем тем, что есть у этой версии WebKit, и пишем в журнал, что нашлось."""
import os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "ui"))
bad = 0


def ok(c, m):
    global bad
    bad += 0 if c else 1
    print(("✅ " if c else "❌ ") + m)


import macui  # noqa: E402
logged = []
macui.log = logged.append


class WV:
    def __init__(self): self.calls = []
    def _setTopScrollPocketHidden_(self, v): self.calls.append(("hidden", v))
    def setTopEdgeEffectEnabled_(self, v): self.calls.append(("enabled", v))
    def _topScrollPocket(self): return None
    def setFrame_(self, r): pass


w = WV()
macui._no_pocket(w)
ok(("hidden", True) in w.calls and ("enabled", False) in w.calls, f"карман и край спрятаны: {w.calls}")
ok(logged and "карман WebView" in logged[0] and "_topScrollPocket" in logged[0], f"в журнале — что нашлось: {logged}")
macui._no_pocket(WV())
ok(len(logged) == 1, "в журнал — один раз за запуск")
class WV27:                                          # №1450: macOS 27.2 — что было в журнале пользователя
    def __init__(self): self.calls = []
    def _addReasonToHideTopScrollPocket_(self, r): self.calls.append(("hide", r))
    def _removeReasonToHideTopScrollPocket_(self, r): self.calls.append(("show", r))
    def _addReasonToPreferSolidColorHardPocket_(self, r): self.calls.append(("solid", r))
    def _overrideTopScrollEdgeEffectColor(self): return None


macui._POCKET_LOG.clear(); logged.clear()
w = WV27(); macui._no_pocket(w)
ok(w.calls == [("hide", 1)], f"№1450 (macOS 27): своя причина спрятать карман — и только она: {w.calls}")
ok(logged and "_addReasonToHideTopScrollPocket_(1)" in logged[0], f"в журнале — что сработало: {logged}")
msrc = (ROOT / "ui/macui.py").read_text(encoding="utf-8")
ok("_setOverrideTopScrollEdgeEffectColor_(col)" in msrc.split("def _paint_under", 1)[1].split("\ndef ", 1)[0],
   "край под светофором (если WebKit даёт) — цвета страницы, вместе с подложкой")
macui._no_pocket(object())
ok(True, "у старого WebKit кармана нет — не падает")
src = (ROOT / "ui/macui.py").read_text(encoding="utf-8")
ok("_no_pocket(wv)" in src.split("def _no_insets", 1)[1], "вызывается вместе со снятием отступа")
print("ИТОГ:", "всё в порядке" if not bad else f"ошибок {bad}")
sys.exit(1 if bad else 0)
