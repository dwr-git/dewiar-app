"""№1240 (01.12): «Проверь почту» → «Проверка почты не выполнена, так как инструмент read_emails выключен или неизвестен».
Почта не подключена — человеку (и модели) говорим это и куда нажать: «Сначала подключите почту — «Подключение» → «Почта»»;
модуль выключен в «Возможностях» — что включить; вовсе неизвестное — как было."""
import os, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
os.environ["DEWIAR_STATE_DIR"] = str(tmp / "st"); os.environ["DEWIAR_CONFIG_DIR"] = str(tmp / "cfg")
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import tools as T  # noqa: E402
import modules  # noqa: E402

box = T.Toolbox.__new__(T.Toolbox)
box.hooks, box.mcp, box.skills = {}, None, None


class S:
    def __init__(self, feats): self.f = feats
    def get(self, sec, key=None):
        v = {"features": self.f, "tools": {}, "privacy": {}}.get(sec)
        return v if key is None else (v or {}).get(key)


box.__dict__["_fuse"] = type("F", (), {"tripped": lambda self, k: False})()
box.s = S({})
for name, want in (("read_emails", "подключите почту"), ("no_such_tool_xyz", "выключен или неизвестен")):
    try:
        box.run(name, {}); got = "выполнилось"
    except T.ToolError as e:
        got = str(e)
    ok(want in got, f"{name}: {got}")
mail = modules.by_id("mail")
if mail.get("feature"):
    box.s = S({mail["feature"][0]: False})
    try:
        box.run("read_emails", {}); got = ""
    except T.ToolError as e:
        got = str(e)
    ok("Возможности" in got, f"почта выключена в «Возможностях» — так и сказано: {got}")
# №1243, №1236: файловый плагин «path outside allowed directories» — по-русски, с путём решения
h = T.mcp_outside_hint("Ошибка: Access denied - path outside allowed directories: C:\\База знаний агентов\\Основа not in C:\\Users\\may3ep", "files")
ok("разрешены только папки: C:\\Users\\may3ep" in h and "«Мои файлы» → «Подключённые папки»" in h, "MCP files: вне разрешённых — сказано, какие разрешены и где добавить папку")
ok(T.mcp_outside_hint("обычный ответ", "files") == "обычный ответ", "обычный ответ плагина — как есть")
if fails:
    print(f"\n❌ провалов: {len(fails)}")
    sys.exit(1)
print("\n✅ выключенное действие — понятная причина")
