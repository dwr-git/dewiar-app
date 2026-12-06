"""№1361 (06.12, Mac): «студия не тягается — хотел взять за верхнюю плашку, не получается». Строка заголовка студии
прозрачная, страница под ней, и WKWebView забирал нажатия — окно не двигалось. Теперь поверх страницы — прозрачная полоса
(правее светофора): нажатие — перетаскивание окна, двойное — развернуть. Проверка по исходнику (macOS здесь нет) и на
поддельном AppKit: полоса ставится один раз, прижата к верху с учётом оси y."""
import os, sys, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


src = (ROOT / "ui/macui.py").read_text(encoding="utf-8")
body = src.split("def _drag_strip")[1].split("\ndef ")[0]
ok("mouseDownCanMoveWindow" in body and "performWindowDragWithEvent_" in body and "performZoom_" in body,
   "полоса: тянет окно, двойное нажатие — развернуть")
ok("drag = _drag_strip(nw)" in src.split("def seamless")[1].split("\ndef ")[0], "ставится вместе с прозрачной строкой заголовка")


class View:
    def __init__(self, w=1120, h=732, flipped=False):
        self.subs, self.w, self.h, self.fl, self.sup = [], w, h, flipped, None

    @classmethod
    def alloc(cls):
        return cls.__new__(cls)

    def initWithFrame_(self, fr):
        self.fr, self.subs, self.mask = fr, [], 0
        return self

    def frame(self):
        return types.SimpleNamespace(size=types.SimpleNamespace(width=self.w, height=self.h))

    def isFlipped(self):
        return self.fl

    def subviews(self):
        return self.subs

    def superview(self):
        return self.sup

    def setAutoresizingMask_(self, m):
        self.mask = m

    def addSubview_positioned_relativeTo_(self, v, pos, rel):
        self.subs.append(v)


sys.modules["objc"] = types.ModuleType("objc")
sys.modules["AppKit"] = types.SimpleNamespace(NSView=View)
sys.path.insert(0, str(ROOT / "ui"))
import macui as M  # noqa: E402
M.log = lambda *a: None
frame, content = View(), View()
content.sup = frame
nw = types.SimpleNamespace(contentView=lambda: content)
ok(M._drag_strip(nw) is True and len(frame.subs) == 1, "полоса стоит поверх страницы — на рамке окна")
st = frame.subs[0]
ok(st.fr == ((78, 732 - 30), (1120 - 78, 30)) and st.mask == 2 | 8, f"правее светофора, у верхнего края, растягивается по ширине: {st.fr}")
M._drag_strip(nw)
ok(len(frame.subs) == 1, "второй показ окна — вторую не ставит")
flip = View(flipped=True)
ok(M._drag_strip(types.SimpleNamespace(contentView=lambda: flip)) and flip.subs[0].fr[0][1] == 0 and flip.subs[0].mask == 2 | 32,
   "у «перевёрнутого» вида — тоже у верха")
sys.exit(1 if fails else 0)
