"""№1488 (15.12, Windows 10, 1.1.83, четвёртый раз после №1226/№1270/№1313: «положение после обновления/перезапуска так и
не сохраняется»). В ui.log: «на месте из настроек 1535,446», через 17 с — «место запомнено 156,156», и после обновления
виджет встал в угол. Окно WinForms сдвигала сама система (пересоздание окна, показ — на место создания), а мы
запоминали, где окно стоит сейчас. Слой: место виджета — то, куда его поставили МЫ (запуск, перетаскивание, «вернуть
на экран»); система сдвинула — возвращаем и пишем в ui.log; запоминаем наше место, а не случайное; окно создаём сразу на
своём месте. Окно и Windows здесь — заглушки, которые умеют «прыгать», как настоящие."""
import os, re, sys, tempfile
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
CUR = {"x": 0, "y": 0}
SAVED = []


class Shell:
    def visible(self, h): return POS["vis"]
    def iconic(self, h): return POS.get("min", False)
    def get_pos(self, h): return [POS["x"], POS["y"]]
    def move(self, h, x, y): POS["x"], POS["y"] = int(x), int(y)
    def clamp(self, h, x, y, w, hh): return int(max(0, min(x, 1920 - w))), int(max(0, min(y, 1040 - hh)))
    def cursor(self, h=None): return [CUR["x"], CUR["y"]]
    def core_call(self, port, token, cmd, args, timeout=None):
        SAVED.append(args["patch"]["ui"])
        return {}
    def __getattr__(self, k): return lambda *a, **kw: None


class Win:
    def show(self): POS["vis"] = True
    def hide(self): POS["vis"] = False


UI.WIN = True
UI.winshell = Shell()
logs = []
UI._ui_log = lambda m: logs.append(m)
api = UI.Api.__new__(UI.Api)
api.wins = {"card": Win()}
api.mode = "card"; api.in_tray = False; api.popped = False; api._tray = None; api.token = "t"
api._hwnd = lambda m: 1
api._win_shape = lambda *a, **k: None
api._activate = lambda *a, **k: None
api._win_shape_keeper = lambda *a, **k: None
api._win_shape_events = lambda *a, **k: None
api._js = lambda *a, **k: None

api.start_hud("card", 1535, 446)
ok((POS["x"], POS["y"]) == (1535, 446), f"запуск: на месте из настроек {POS}")

# 1) система сдвинула видимый виджет в угол — сторож возвращает и пишет в ui.log (один раз)
POS["x"], POS["y"] = 156, 156
ok(api._keep_place() is True and (POS["x"], POS["y"]) == (1535, 446), f"сдвинула система — виджет вернулся на место: {POS}")
ok(any("сдвинула система (156,156)" in m and "(1535,446)" in m for m in logs), f"и в ui.log — откуда и куда: {logs[-1:]}")
ok(api._keep_place() is False, "на месте — сторож не трогает")
POS["x"], POS["y"] = 300, 300
api._keep_place()
ok(sum("сдвинула система" in m for m in logs) == 1, "строка в ui.log — раз за запуск, не каждые 3 с")

POS["min"] = True; POS["x"], POS["y"] = -32000, -32000      # «Свернуть все» (Win+D) — не трогаем
ok(api._keep_place() is False and POS["x"] == -32000, "свёрнутый виджет сторож не двигает")
POS["min"] = False; POS["x"], POS["y"] = 1535, 446

# 2) сдвинула — и тут же в трей (сторож не успел): запоминаем наше место, а не угол
POS["x"], POS["y"] = 156, 156
SAVED.clear()
api.to_tray(quiet=True)
ok(SAVED and SAVED[-1] == {"hud_x": 1535, "hud_y": 446}, f"в трей сразу после «прыжка» — запомнено наше место, а не 156,156: {SAVED}")
POS["x"], POS["y"] = 156, 156                     # показ скрытой формы — на место создания
api.from_tray()
ok((POS["x"], POS["y"]) == (1535, 446), f"из трея — на наше место: {POS}")

# 3) человек перетащил — новое место и запоминается, и держится
api.drag_begin("card")
CUR["x"], CUR["y"] = 1535 + 400, 446 + 50
api._drag = ("card", 0, 0)
CUR["x"], CUR["y"] = 900, 500
api.drag_step("card")
ok((POS["x"], POS["y"]) == (900, 500), f"перетаскивание ведёт окно: {POS}")
ok(api._keep_place() is False, "перетащенное место сторож не «исправляет»")
SAVED.clear()
api.remember_pos()
ok(SAVED and SAVED[-1] == {"hud_x": 900, "hud_y": 500}, f"после перетаскивания запомнено новое место: {SAVED}")
SAVED.clear()
api._remember_pos("перед обновлением")
ok(SAVED and SAVED[-1] == {"hud_x": 900, "hud_y": 500}, f"перед обновлением — то же место: {SAVED}")

# 4) «вернуть на экран» (повторный запуск ярлыка) — новое место тоже наше
POS["x"], POS["y"] = 1900, 500
api._hid_at = (1900, 500)
UI.fit_visible = lambda x, y, w, hh, cl: cl()
api.bring_back()
ok(api._hid_at == (POS["x"], POS["y"]) and POS["x"] < 1920 - 200, f"«вернуть на экран» — и место запомнено это: {api._hid_at} {POS}")

# 4б) система сдвинула в угол, сторож ещё не успел, а человек запустил ярлык ещё раз — «вернуть на экран» от НАШЕГО места
api._drag_t = 0
api._hid_at = (1535, 446); POS["x"], POS["y"] = 156, 156
api.bring_back()
ok((POS["x"], POS["y"]) == (1535, 446) and api._hid_at == (1535, 446), f"повторный запуск после «прыжка» — на наше место, угол не узаконен: {POS} {api._hid_at}")

# 4в) масштаб и смена вида — тоже от нашего места
src0 = (ROOT / "ui/app.py").read_text(encoding="utf-8")
zoom = src0[src0.index("    def set_zoom(self"):src0.index("    def card_size(self")]
ok("self._meant_pos()" in zoom and "self.save_pos(self.mode)" not in zoom, "масштаб: правый нижний угол — от нашего места (_meant_pos)")

# 4г) перетаскивание только началось — сторож не вмешивается (иначе последний шаг «отскакивал» назад)
POS["x"], POS["y"] = 1535, 446
api.drag_begin("card"); POS["x"], POS["y"] = 1400, 300
ok(api._keep_place() is False and (POS["x"], POS["y"]) == (1400, 300), "сторож молчит, пока тащат")

# 5) окно Windows создаётся сразу на своём месте (не по центру/в углу)
src = (ROOT / "ui/app.py").read_text(encoding="utf-8")
ok(re.search(r"create_window\(TITLES\[m\], url, width=w, height=h, x=int\(x\), y=int\(y\)", src) is not None,
   "Windows: create_window с x, y из настроек")

if fails:
    sys.exit(1)
print("ALL OK")
