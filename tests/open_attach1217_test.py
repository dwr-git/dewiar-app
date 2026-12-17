"""Вопрос человека (17.12, через владельца): «Лира умеет открывать документы во внешних программах? У меня никак не
получается, она упорно мне их просто пересказывает, как бы я ни формулировал». open_path знал только пути на диске:
прикреплённый в чат документ лежит во «Входящих» папки ассистента, и «открой этот документ» / «открой договор.pdf» давали
«нет такого пути» — модель вместо этого пересказывала. Теперь «какой файл» — один слой для «открой» и «распечатай»
(tools_pc._file_target): имя из «Входящих», «этот документ», «его», «последний файл» — последнее вложение за полчаса."""
import os, sys, tempfile, time
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import tools_pc as TP  # noqa: E402
import tools_base as base  # noqa: E402
import tools as T  # noqa: E402
from tools_base import ToolError  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


d = Path(tempfile.mkdtemp())


class WS:
    def ensure(self):
        return d


(d / "Входящие").mkdir()
att = d / "Входящие" / "договор аренды.pdf"; att.write_bytes(b"%PDF")
launched = []
base.launch = lambda cmd: launched.append(cmd)
TP.base.launch = base.launch
ctx = {"workspace": WS()}
for say in ("этот документ", "его", "этот файл", "прикреплённый документ", "договор аренды.pdf", "Входящие/договор аренды.pdf", "«договор аренды.pdf»"):
    launched.clear()
    r = TP.t_open_path({"path": say}, ctx)
    ok(launched and launched[-1][-1] == str(att) and "Открыл" in r, f"«открой {say}» — открыт прикреплённый файл: {launched[-1:] or r}")
old = time.time() - 3600
os.utime(att, (old, old))
try:
    TP.t_open_path({"path": "этот документ"}, ctx); ok(False, "старое вложение (час назад) открылось как «этот документ»")
except ToolError as e:
    ok("Прикрепите" in str(e), f"«этот документ», а вложений за полчаса нет — понятная причина, не чужой файл: {e}")
launched.clear()
TP.t_open_path({"path": "договор аренды.pdf"}, ctx)
ok(launched and launched[-1][-1] == str(att), "по имени — и старое вложение из «Входящих»")
home = Path(tempfile.mkdtemp())
launched.clear()
TP.t_open_path({"path": str(home)}, ctx)
ok(launched and launched[-1][-1] == str(home), "обычный путь — как раньше")
try:
    TP.t_open_path({"path": "/нет/такого/файла.docx"}, ctx); ok(False, "несуществующий путь открылся")
except ToolError as e:
    ok("нет такого пути" in str(e) or "не нашла" in str(e), f"несуществующий — честная причина: {e}")
desc = T.TOOLS["open_path"][0] if hasattr(T, "TOOLS") else ""
ok("прикреп" in desc.lower(), f"в описании действия — и прикреплённый в чат файл: {desc[:120]}")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
