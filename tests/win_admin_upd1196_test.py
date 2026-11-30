"""№1196 (пакет 30.11): Dewiar стоит в «D:\\Program Files\\Dewiar» (первый раз поставили с правами администратора), а
тихое обновление идёт без них — «Невозможно открыть файл для записи … LICENSE.txt», «Обновление до 1.1.5 не установилось»,
и так каждый раз. Теперь: папка закрыта для записи — тот же установщик с правами администратора (Windows спросит), новую
версию запускает сторож без этих прав (/NOLAUNCH), отказ — понятная строка; «Открыть установщик» — так же."""
import os
import re
import sys
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


app = (ROOT / "ui/app.py").read_text(encoding="utf-8")
body = app[app.find("    def _install_update_win"):app.find("    def restart_core")]
i_admin = body.find("admin = bool(here and")
i_quit = body.find('winshell.core_call(WS_PORT, self.token, "quit")')
ok(0 < i_admin < i_quit and "not winshell.can_write(here)" in body, "сначала — можно ли писать в папку программы (до остановки ядра)")
ok("winshell.run_elevated(p, f'/S /UPDATE /NOLAUNCH /D={here}')" in body, "закрыта — тот же установщик с правами администратора, без запуска новой версии им")
ok("CORE_EXPECTED[0] = 0" in body and "ответьте «Да»" in body, "Windows не дала прав — ядро не тронуто, человеку — что сделать")
ok(re.search(r"if not admin:\s+try:\s+inst_pid = subprocess\.Popen\(_update_cmd\(p\)", body) and "relaunch_after(inst_pid or" in body,
   "обычная папка — как раньше; сторож запускает новую версию в обоих случаях")
ok("winshell.run_elevated(p)" in body.split("def run_installer")[1], "«Открыть установщик» — тоже с правами, если папка закрыта")
ws = (ROOT / "ui/winshell.py").read_text(encoding="utf-8")
ok("def can_write(folder):" in ws and 'se(None, "runas", str(exe)' in ws, "winshell: проба записи и запуск «runas»")
nsi = (ROOT / "packaging/windows/dewiar.nsi").read_text(encoding="utf-8")
ok('${GetOptions} $R0 "/NOLAUNCH" $R1' in nsi and '${AndIf} $NoLaunch != "1"' in nsi, "установщик: /NOLAUNCH — не запускать Dewiar с правами администратора")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
