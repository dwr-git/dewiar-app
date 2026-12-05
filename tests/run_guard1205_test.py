"""Владелец 05.12: «стоит убедиться, что решено» — 04.12 код правили в папке, где шли проверки, и итог прогона мог
быть не про тот код. Теперь прогон сам сверяет отпечаток кода в начале и в конце (другой — ❌ «итог недействителен»)
и держит метку .tests-running, пока идёт. Проверка — в настоящем маленьком репозитории: правка посреди прогона ловится,
без правки — зелёно, метка снимается."""
import os, shutil, subprocess, sys, tempfile, time
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


src = (ROOT / "tests/run_quick.sh").read_text(encoding="utf-8")
head = src[:src.index('echo "== Синтаксис"')]
tail = src[src.index('[ -n "$ONLY" ] && echo "Только задетые'):]
d = Path(tempfile.mkdtemp()); (d / "tests").mkdir()
# тот же пролог и та же концовка, а вместо проверок — пауза (во время неё «правим» код)
(d / "tests/run_quick.sh").write_text(head + 'sleep "${PAUSE:-0}"\nfinish\n' + tail, encoding="utf-8")
(d / "core.py").write_text("x = 1\n"); (d / ".gitignore").write_text(".tests-running\n")
g = lambda *a: subprocess.run(["git", "-C", str(d), *a], capture_output=True, text=True)
g("init", "-q"); g("add", "-A"); g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "0")

r = subprocess.run(["bash", str(d / "tests/run_quick.sh")], capture_output=True, text=True, timeout=60)
ok(r.returncode == 0 and "❌" not in r.stdout, "код не трогали — прогон зелёный")
ok(not (d / ".tests-running").exists(), "метка .tests-running снята после прогона")

p = subprocess.Popen(["bash", str(d / "tests/run_quick.sh")], stdout=subprocess.PIPE, text=True, env=dict(os.environ, PAUSE="2"))
time.sleep(0.8)
ok((d / ".tests-running").exists(), "пока идёт — метка .tests-running на месте (видно: папку не трогать)")
(d / "core.py").write_text("x = 2\n")
out, _ = p.communicate(timeout=60)
ok(p.returncode != 0 and "рабочая папка менялась во время прогона" in out and "core.py" in out, "правка посреди прогона — итог недействителен (провал), назван файл")
(d / "core.py").write_text("x = 1\n")
p = subprocess.Popen(["bash", str(d / "tests/run_quick.sh")], stdout=subprocess.PIPE, text=True, env=dict(os.environ, PAUSE="2"))
time.sleep(0.8); (d / "new_test.py").write_text("print(1)\n")
out, _ = p.communicate(timeout=60)
ok(p.returncode != 0 and "new_test.py" in out, "новый файл посреди прогона — тоже ловится")
shutil.rmtree(d, ignore_errors=True)
if fails:
    sys.exit(1)
print("ALL OK")
