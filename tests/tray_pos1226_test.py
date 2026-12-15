"""№1226 (01.12, Windows 10, 1.1.13): «не сохраняет расположение окна агента, приходится сдвигать каждый раз после
перезапуска». С автозапуском виджет начинает в трее (ui.hud_tray), а показ скрытой формы WinForms возвращает её на место
создания окна: _place двигал окно и после показа, а show() (вернуть из трея, показаться на имя) — нет. Теперь где виджет
спрятали (или поставили при запуске) — туда он и возвращается. И если место из настроек оказалось за краем экрана —
строка в ui.log. Окно WinForms здесь — заглушка, которая при показе прыгает на место создания, как настоящее."""
import os, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
os.environ["DEWIAR_STATE_DIR"] = str(tmp / "st"); os.environ["DEWIAR_CONFIG_DIR"] = str(tmp / "cfg")
os.environ.setdefault("DEWIAR_NO_GTK", "1")
sys.path.insert(0, str(ROOT / "core")); sys.path.insert(0, str(ROOT / "ui"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


try:
    import app as UI  # noqa: E402
except Exception as e:  # noqa: BLE001
    print(f"интерфейс не импортируется здесь ({e}) — пропуск"); sys.exit(0)

POS = {"x": 0, "y": 0, "vis": False}
CREATED = (640, 300)                                  # где WinForms создал окно (по центру)


class Shell:
    def visible(self, h): return POS["vis"]
    def get_pos(self, h): return [POS["x"], POS["y"]]
    def move(self, h, x, y): POS["x"], POS["y"] = int(x), int(y)
    def clamp(self, h, x, y, w, hh): return int(max(0, min(x, 1920 - w))), int(max(0, min(y, 1040 - hh)))
    def shape(self, *a): pass
    def __getattr__(self, k): return lambda *a, **kw: None


class Win:
    def show(self):                                   # показ скрытой формы — на место создания окна
        if not POS["vis"]:
            POS["x"], POS["y"] = CREATED
        POS["vis"] = True
    def hide(self): POS["vis"] = False


UI.WIN = True
UI.winshell = Shell()
logs = []
UI._ui_log = lambda m: logs.append(m)
api = UI.Api.__new__(UI.Api)
api.wins = {"card": Win()}
api.mode = "card"; api.in_tray = False; api.popped = False; api._tray = None; api.token = "t"
api._hwnd = lambda m: 1
api._offset = lambda m: (0, 0)
api._win_shape = lambda *a, **k: None
api._activate = lambda *a, **k: None
api._win_shape_keeper = lambda *a, **k: None
api._win_shape_events = lambda *a, **k: None
api._js = lambda *a, **k: None
api._remember_pos = lambda: None

api.start_hud("card", 1588, 449)
ok((POS["x"], POS["y"]) == (1588, 449) and POS["vis"], f"запуск: виджет на месте из настроек {POS}")
api.to_tray(quiet=True)
ok(not POS["vis"], "автозапуск: сразу в трей")
api.from_tray()
ok((POS["x"], POS["y"]) == (1588, 449), f"из трея — туда же, а не на место создания окна {CREATED}: {(POS['x'], POS['y'])}")
api.move_to("card", 300, 200)                         # человек перетащил (перетаскивание — через move_to)
api.to_tray(quiet=True); api.from_tray()
ok((POS["x"], POS["y"]) == (300, 200), f"перетащили, спрятали, вернули — где спрятали: {(POS['x'], POS['y'])}")
api._hide_now(); api.in_tray = True; api.show()       # показалась на имя из трея
ok((POS["x"], POS["y"]) == (300, 200), "показалась на имя — там же")
ok(not any("за краем" in x for x in logs) and any("на месте из настроек 1588,449" in x for x in logs), f"место в пределах экрана — в ui.log «на месте из настроек» (№1270), без «за краем»: {logs}")

POS.update(x=0, y=0, vis=False)
api.start_hud("card", 3200, 1500)                     # место со второго монитора, которого нет
ok(POS["x"] < 1920 and POS["y"] < 1040, f"место за краем экрана — на видимое {POS}")
ok(any("за краем экрана" in m for m in logs), f"и строка в ui.log, почему: {logs}")

if fails:
    print(f"\n❌ провалов: {len(fails)}")
    sys.exit(1)
print("\n✅ виджет возвращается из трея туда, где был")
