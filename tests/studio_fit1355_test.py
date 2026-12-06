"""№1355 (06.12, Windows: «главное окно всегда открывается в этой позиции, с нижней частью за экраном»): размер студии
считался по основному экрану (webview.screens[0]), а окно вставало на другом мониторе или с другим масштабом. Теперь после
показа студия вписывается в рабочую область СВОЕГО монитора (winshell.fit_work): больше — уменьшить, торчит — сдвинуть;
развёрнутую не трогаем. Логика проверяется здесь же на числах (на Linux winshell не импортируется — ctypes.windll)."""
import ast, os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


src = (ROOT / "ui/winshell.py").read_text(encoding="utf-8")
fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "fit_work")
code = ast.get_source_segment(src, fn)
ok("MonitorFromWindow(h" in code and "rcWork" in code and "SetWindowPos" in code, "свой монитор окна, рабочая область без панели задач")


class R:  # прямоугольник Windows
    def __init__(self, l, t, r, b): self.left, self.top, self.right, self.bottom = l, t, r, b


def run(win, work):
    calls = []
    g = {"user32": type("U", (), {"MonitorFromWindow": staticmethod(lambda h, f: 1),
                                   "GetMonitorInfoW": staticmethod(lambda m, p: (setattr(p._obj, "rcWork", R(*work)) or True)),
                                   "SetWindowPos": staticmethod(lambda *a: calls.append(a[2:6]))})(),
         "MONITORINFO": type("MI", (), {"cbSize": 0}), "MONITOR_DEFAULTTONEAREST": 2, "SWP_NOZORDER": 4, "SWP_NOACTIVATE": 16,
         "rect": lambda h: win, "ctypes": type("C", (), {"sizeof": staticmethod(lambda x: 40),
                                                          "byref": staticmethod(lambda o: type("P", (), {"_obj": o})())})}
    exec(code, g)
    return g["fit_work"](123), calls


r, c = run((100, 300, 1600, 1200), (0, 0, 2560, 1400))
ok(r and c == [(100, 200, 1600, 1200)], f"низ за панелью задач — окно сдвинуто вверх, размер тот же: {c}")
r, c = run((50, 50, 1680, 1140), (0, 0, 1536, 824))
ok(r and c[0][2] <= 1536 and c[0][3] <= 824 and c[0][0] >= 0 and c[0][1] >= 0, f"окно больше экрана — уменьшено и вписано: {c}")
r, c = run((200, 100, 1200, 700), (0, 0, 1920, 1040))
ok(not r and not c, "помещается — не трогаем")
r, c = run((2700, 100, 1200, 1300), (2560, 0, 4480, 1040))
ok(r and c[0][0] >= 2560 and c[0][1] + c[0][3] <= 1040, f"второй монитор — вписано в его область: {c}")
app = (ROOT / "ui/app.py").read_text(encoding="utf-8")
ok("winshell.fit_work(int(win.native.Handle.ToInt64()))" in app and '"Maximized" not in str(win.native.WindowState)' in app,
   "студия после показа вписывается в свой монитор; развёрнутую не трогаем")
print("ИТОГ:", "провалов " + str(len(fails)) if fails else "всё прошло")
sys.exit(1 if fails else 0)
