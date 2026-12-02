"""Идея №492 (02.12, «поставить Лиру стареньким родителям — им часто надо распечатать документ, а они не умеют»; владелец:
«полезно всем: прикрепил PDF, написал „распечатай“ — отдала на печать»). Действие print_file: принтер по умолчанию, без
настроек. Проверяем без принтера (подменой запуска): Linux — `lp -n копий файл`; Windows — действие «Печать» программы
файла, нет его — Paint для картинок, Блокнот для текста, PDF — открыть файл и честно сказать «нажмите Ctrl+P»; принтера
нет — понятная причина; пустой path — последнее вложение «Входящих»; «распечатала» без действия — не подкреплено."""
import os, sys, tempfile, time
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import printer as PR  # noqa: E402
import tools_pc as TP  # noqa: E402
import tools_base as base  # noqa: E402
from tools_base import ToolError  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


d = Path(tempfile.mkdtemp())
pdf, img, txt = d / "счёт.pdf", d / "фото.jpg", d / "список.txt"
for f in (pdf, img, txt):
    f.write_bytes(b"x")
calls = []
PR.default_printer = lambda: "HP LaserJet"
PR.WIN = False
r = PR.print_file(pdf, 2, run=calls.append)
ok(calls == [["lp", "-n", "2", str(pdf)]] and r["ok"] and r["printer"] == "HP LaserJet", f"Linux и Mac — lp с копиями: {calls}")

PR.WIN = True


def no_verb(cmd):
    calls.append(cmd)
    if isinstance(cmd, tuple) and cmd[2] == "print":
        raise OSError("No application is associated")


calls.clear(); r = PR.print_file(pdf, 1, run=calls.append)
ok(calls == [("startfile", str(pdf), "print")] and r["how"] == "print", "Windows — действие «Печать» программы файла")
calls.clear(); r = PR.print_file(img, 1, run=no_verb)
ok(calls[-1] == ["mspaint", "/pt", str(img)] and r["ok"], "Windows без программы печати: картинка — Paint")
calls.clear(); r = PR.print_file(txt, 1, run=no_verb)
ok(calls[-1] == ["notepad", "/p", str(txt)] and r["ok"], "текст — Блокнот")
calls.clear(); r = PR.print_file(pdf, 1, run=no_verb)
ok(calls[-1] == ("startfile", str(pdf), "open") and r["ok"] is False and r["how"] == "opened", "PDF без программы печати — открыт, печатает человек")
PR.default_printer = lambda: ""
try:
    PR.print_file(pdf, 1, run=calls.append); ok(False, "без принтера — ошибка")
except ValueError as e:
    ok("принтер по умолчанию" in str(e), f"нет принтера — понятная причина: {e}")


class WS:
    def ensure(self):
        return d


(d / "Входящие").mkdir()
att = d / "Входящие" / "справка.pdf"; att.write_bytes(b"%PDF")
ok(TP._print_target({}, {"workspace": WS()}) == att, "пусто — последнее вложение «Входящих»")
ok(TP._print_target({"path": "Входящие/справка.pdf"}, {"workspace": WS()}) == att, "путь из «Вложения» — в папке ассистента")
old = time.time() - 4000
os.utime(att, (old, old))
try:
    TP._print_target({}, {"workspace": WS()}); ok(False, "старое вложение не печатаем")
except ToolError as e:
    ok("что распечатать" in str(e), "вложение старше получаса — спросить, что печатать")
PR.default_printer = lambda: "Canon"; PR.WIN = False
got = []
real = PR.print_file
PR.print_file = lambda p, c=1: real(p, c, run=got.append)
base.DRY = False
res = TP.t_print_file({"path": str(pdf)}, {"workspace": WS()})
ok("на принтер «Canon»" in res and got, f"итог для модели — по настоящему результату: {res[:70]}")
PR.WIN = True
PR.print_file = lambda p, c=1: real(p, c, run=no_verb)
res = TP.t_print_file({"path": str(pdf)}, {"workspace": WS()})
ok("Ctrl+P" in res and "не говори «распечатала»" in res, "не вышло само — честно: «нажмите Ctrl+P»")
import ledger  # noqa: E402
fam = [names for rx, names in ledger._FAMILY if __import__("re").search(rx, "распечатала")]
ok(fam and all("print_file" in n for n in fam), "«распечатала» подкрепляется только печатью")
import tools  # noqa: E402
ok("print_file" in tools.TOOLS and "print_file" in tools.SERVER_OFF, "действие есть, на сервере без принтера — выключено")
sys.exit(1 if fails else 0)
