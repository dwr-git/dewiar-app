"""№1255 (ПК 1.1.18, 02.12): «Dewiar не запускается (диагностика)». Процессы Лиры работают, библиотеки в порядке, включён
Dr.Web Security Space, а журнал окна забит «ConnectionAbortedError: [WinError 10053] Программа на вашем хост-компьютере
разорвала установленное подключение» — окно не получает свои файлы, ядро не достаёт до dewiar.pro (10060). ИТОГ говорил
«библиотеки в порядке». Теперь ИТОГ сам называет причину: сетевой фильтр антивируса, и где добавить исключение."""
import os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


sys.path.insert(0, str(ROOT / "ui")); sys.path.insert(0, str(ROOT / "core"))
import doctor  # noqa: E402
import winav  # noqa: E402
UI = ["  File \"H:\\Dewiar\\app\\ui\\app.py\", line 843, in end_headers",
      "ConnectionAbortedError: [WinError 10053] Программа на вашем хост-компьютере разорвала установленное подключение"] * 4 + [
      "ConnectionResetError: [WinError 10054] Удаленный хост принудительно разорвал существующее подключение"]
DRWEB = [{"name": "Dr.Web Security Space", "kind": winav.kind_of("Dr.Web Security Space"), "on": True},
         {"name": "Windows Defender", "kind": "defender", "on": False}]
t = doctor.blocked_note(UI, [], DRWEB)
ok("сетевой фильтр Dr.Web" in t and "исключения" in t and "SpIDer Gate" in t and "pythonw.exe" in t and "перезапустите" in t,
   f"Dr.Web режет соединения — ИТОГ называет его и куда добавить исключение: {t}")
t2 = doctor.blocked_note(UI, [], [{"name": "Windows Defender", "kind": "defender", "on": True}])
ok(t2.startswith(" Окно не получает свои файлы: антивирус или сетевой фильтр") and "SpIDer" not in t2, f"антивирус не опознан — общий совет: {t2}")
ok(doctor.blocked_note(UI[:2], [], DRWEB) == "", "одна случайная 10053 — не повод")
src = (ROOT / "ui/doctor.py").read_text(encoding="utf-8")
ok("(blk or net_note(core_log))" in src, "в ИТОГ — вместо общего «проверьте интернет»")
if fails:
    print(f"\nИТОГ: провалов {len(fails)}"); sys.exit(1)
print("\nИТОГ: всё прошло")
