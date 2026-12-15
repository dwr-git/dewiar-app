"""№1472 (13.12, Windows): студия прилеплена к левому краю на всю высоту; «открыть в Радаре» из Пульта — окно съезжало в
центр прежнего размера: уже открытой студии вызывали restore(), а Windows возвращает прилепленное окно к старому месту.
Слой: открытое видимое окно — только вперёд и на нужный раздел, размер и место не трогаем; развернуть или вернуть размер —
только если окно было свёрнуто. Проверка — тем же кодом open_settings (заглушка окна)."""
import os, sys, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "ui"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


sys.modules.setdefault("webview", types.ModuleType("webview"))
import app as A  # noqa: E402


class Win:
    def __init__(self):
        self.calls = []
        self.events = types.SimpleNamespace(loaded=types.SimpleNamespace(is_set=lambda: True))
    def __getattr__(self, n):
        if n in ("show", "maximize", "restore", "evaluate_js"):
            return lambda *a, **k: self.calls.append(n)
        raise AttributeError(n)


def run(minimized, win_os, studio_max=True):
    api = A.Api.__new__(A.Api)
    w = Win()
    api._studio, api._studio_born, api._studio_minimized = w, 0, minimized
    api._raise_studio = lambda: None
    api._gtk = lambda f: True
    fronts = []
    A.WIN = win_os
    A.winshell = types.SimpleNamespace(front=lambda h: fronts.append(h))
    w.native = types.SimpleNamespace(Handle=types.SimpleNamespace(ToInt64=lambda: 77))
    A.ui_settings = lambda: {"studio_max": studio_max}
    A.Api.open_settings(api, "radar")
    return w.calls, fronts


calls, fronts = run(False, True)
ok("restore" not in calls and "maximize" not in calls and "evaluate_js" in calls and fronts == [77],
   f"Windows, студия открыта и видна — только вперёд и на «Радар», размер не трогаем: {calls} {fronts}")
calls, _ = run(True, True)
ok("maximize" in calls, f"была свёрнута — разворачиваем, как оставили: {calls}")
calls, _ = run(True, True, studio_max=False)
ok("restore" in calls, f"была свёрнута, оставляли своим размером — возвращаем размер: {calls}")
calls, fronts = run(False, False)
ok("restore" not in calls and "maximize" not in calls and not fronts, f"Linux/Mac, видна — тоже без смены размера: {calls}")
print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
