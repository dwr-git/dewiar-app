"""№1313 (04.12, Windows 10, 1.1.40; третий раз после №1237 и №1270): «положение после обновления/перезапуска так и не
сохраняется». В ui.log: «виджет: на месте из настроек 1597,392» — то есть место взято из настроек, но настройки были
старые: запомнить место перед обновлением (и после перетаскивания) — вызов ядра с 2 с ожидания, а ядро в это время занято;
ошибка уходила в никуда. Теперь: 6 с; ядро не ответило — место пишем в файл настроек сами; что запомнили (или почему нет) —
строкой в ui.log; перетаскивание запоминает тем же путём (а не тихим вызовом из страницы)."""
import json, os, sys, tempfile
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
from settings import SETTINGS_PATH  # noqa: E402

SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
SETTINGS_PATH.write_text(json.dumps({"ui": {"hud_x": 1597, "hud_y": 392, "zoom": 1.1}, "persona": "lira"}), encoding="utf-8")
CALLS = []


class Shell:
    def core_call(self, port, token, cmd, args, timeout=None):
        CALLS.append((cmd, args, timeout))
        if MODE["busy"]:
            raise TimeoutError("timed out")
        return {}

    def __getattr__(self, k): return lambda *a, **kw: None


MODE = {"busy": False}
UI.WIN = True
UI.winshell = Shell()
logs = []
UI._ui_log = lambda m: logs.append(m)
api = UI.Api.__new__(UI.Api)
api.mode = "card"; api.in_tray = False; api.token = "t"
api.save_pos = lambda m="card": [1609, 439]

api._remember_pos("перед обновлением")
ok(CALLS and CALLS[-1][0] == "settings_save" and CALLS[-1][1] == {"patch": {"ui": {"hud_x": 1609, "hud_y": 439}}} and CALLS[-1][2] >= 5,
   f"место — в ядро, ожидание не 2 с, а дольше: {CALLS[-1:]}")
ok(logs and "место запомнено 1609,439 (перед обновлением)" in logs[-1], "в ui.log — что запомнили и когда: " + (logs[-1] if logs else ""))

MODE["busy"] = True; logs.clear()
api.save_pos = lambda m="card": [1700, 500]
api._remember_pos("перед обновлением")
d = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
ok(d["ui"]["hud_x"] == 1700 and d["ui"]["hud_y"] == 500 and d["ui"]["zoom"] == 1.1 and d["persona"] == "lira",
   "ядро не ответило — место записано в файл настроек сами, остальное не тронуто")
ok(logs and "в файл — ядро не ответило" in logs[-1], "и в ui.log — почему в файл: " + (logs[-1] if logs else ""))

api.in_tray = True; CALLS.clear(); logs.clear()
api._remember_pos("перед обновлением")
ok(not CALLS and not logs, "в трее — место уже запомнено при уходе в трей, не трогаем")

api.in_tray = False; MODE["busy"] = False; CALLS.clear()
ok(api.remember_pos() is True and CALLS and "(перетащили)" in logs[-1], "после перетаскивания — тот же путь (с ожиданием, файлом и строкой в журнале)")
hud = (ROOT / "ui/hud.html").read_text(encoding="utf-8")
ok("a.remember_pos().catch" in hud, "виджет после перетаскивания зовёт remember_pos")

if fails:
    sys.exit(1)
print("ALL OK")
