"""№1309 (04.12, Дмитрий: «задачи как становились на паузу, так и становятся»). Шаг задачи «pip install …» висел час вместо
30 секунд: subprocess.run на тайм-ауте убивал только оболочку (PowerShell / bash), а запущенная ею программа держала трубу
вывода — чтение ждало вечно, шаг «молчал 60 мин», и задача вставала на паузу. Теперь вывод — в файлы, на тайм-ауте —
всё дерево процессов: через 30 с честное «не закончилась — остановил», и задача идёт дальше."""
import os
import subprocess
import sys
import time
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import tools_pc as T  # noqa: E402

# Linux/Mac: внук держит вывод — прежний subprocess.run ждал бы его 20 с
t0 = time.time()
try:
    T._bash("sleep 20 & sleep 20", 1.5, None)
    ok(False, "тайм-аут не сработал")
except subprocess.TimeoutExpired:
    ok(time.time() - t0 < 6, f"bash: тайм-аут обрывает и запущенное оболочкой ({time.time() - t0:.1f} с)")
r = T._bash("printf 'привет'; echo ошибка >&2; exit 3", 5, None)
ok(r.returncode == 3 and r.stdout == "привет" and r.stderr.strip() == "ошибка", "bash: вывод, ошибки и код выхода — как прежде")

# Windows: та же схема с PowerShell — проверяем на bash вместо powershell (Popen подменён), убийца дерева — killpg
import signal  # noqa: E402
import winsys  # noqa: E402


def fake_popen(args, **kw):
    return subprocess.Popen(["bash", "-c", "sleep 20 & sleep 20"], start_new_session=True, **kw)


killed = []


def killer(pid):
    killed.append(pid)
    os.killpg(pid, signal.SIGKILL)


t0 = time.time()
try:
    winsys.shell("pip install soundfile", timeout=1.5, popen=fake_popen, killer=killer)
    ok(False, "Windows: тайм-аут не сработал")
except subprocess.TimeoutExpired:
    ok(time.time() - t0 < 6 and killed, f"Windows: на тайм-ауте — всё дерево процессов (taskkill /T), {time.time() - t0:.1f} с")


def echo_popen(args, **kw):
    return subprocess.Popen(["bash", "-c", "printf 'код'; echo e >&2"], **kw)


r = winsys.shell("Get-Date", timeout=5, popen=echo_popen)
ok(r.returncode == 0 and r.stdout == "код" and r.stderr.strip() == "e", "Windows: вывод читается из файлов, по-русски")
src = (ROOT / "core/winsys.py").read_text(encoding="utf-8")
ok('"taskkill", "/PID", str(int(pid)), "/T", "/F"' in src, "убийца дерева — taskkill /T /F")

if fails:
    sys.exit(1)
