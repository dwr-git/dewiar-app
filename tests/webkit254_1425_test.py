"""№1425 (пакет 11.12, Manjaro, KDE X11, WebKitGTK 2.54.2): виджет «наполовину пустой» — прозрачное окно рисует только
изменённые места. Причина — наши переменные по умолчанию (без DMABUF и без композитинга), с которыми 2.54 так рисует
прозрачные окна. С 2.54 не ставим их; до 2.54 и при ui.webkit_legacy=true — как было (белые окна на NVIDIA)."""
import ast, os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


src = (ROOT / "ui/app.py").read_text(encoding="utf-8")
tree = ast.parse(src)
ns = {}
for node in tree.body:                     # только две функции — без запуска окна
    if isinstance(node, ast.FunctionDef) and node.name in ("webkit_env", "webkit_version"):
        exec(compile(ast.Module([node], []), "app.py", "exec"), ns)
E = ns["webkit_env"]
OLD = {"WEBKIT_DISABLE_DMABUF_RENDERER": "1", "WEBKIT_DISABLE_COMPOSITING_MODE": "1"}
ok(E((2, 48)) == OLD and E((2, 52)) == OLD, "до 2.54 — как было: без DMABUF и программная отрисовка")
ok(E((2, 52), gpu=True) == {"WEBKIT_DISABLE_DMABUF_RENDERER": "1"}, "до 2.54 с ui.gpu — ускорение, но без DMABUF")
ok(E(None) == OLD, "версию узнать не вышло — как было (безопасно для NVIDIA)")
ok(E((2, 54)) == {} and E((2, 56)) == {} and E((3, 0)) == {}, "с 2.54 — переменных нет: прозрачное окно рисуется целиком")
ok(E((2, 54), legacy=True) == OLD and E((2, 48), legacy=False) == {}, "ui.webkit_legacy — выбор человека важнее версии")
# №1495 (16.12, Manjaro, Wayland): на 2.54 чёрные окна — на NVIDIA без DMABUF (ускорение не трогаем); ревью 1.1.90 — не всем на
# Wayland: на Intel/AMD DMABUF работает
DM = {"WEBKIT_DISABLE_DMABUF_RENDERER": "1"}
ok(E((2, 54), nvidia=True) == DM and E((2, 56), nvidia=True, wayland=True) == DM, "№1495: 2.54 на NVIDIA — без DMABUF")
ok(E((2, 54), wayland=True) == {} and E((2, 54)) == {}, "2.54 на Wayland с Intel/AMD и на X11 (№1425) — переменных нет")
ok(E((2, 54), legacy=False, nvidia=True) == {}, "ui.webkit_legacy=false — человек сказал «ничего не ставить»")
ok("for k_, v_ in webkit_env(wk, uis.get(\"gpu\", False), uis.get(\"webkit_legacy\"), wayland=" in src
   and "os.environ.setdefault(k_, v_)" in src, "при запуске — по webkit_env, и переменные человека (setdefault) главнее")
ok(src.count('os.environ.setdefault("WEBKIT_DISABLE_') == 0, "других мест, где ставятся эти переменные, нет")
v = ns["webkit_version"]()
ok(v is None or (isinstance(v, tuple) and len(v) == 2), f"версия WebKitGTK читается без запуска окна: {v}")
print("ИТОГ:", "OK" if not fails else f"{len(fails)} ошибок")
sys.exit(1 if fails else 0)
