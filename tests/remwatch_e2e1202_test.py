"""№1202 (30.11, владелец: «в программе на Ubuntu напоминание есть, а на телефоне нет… а в назначенное время — пришло!»):
с шифрованием синхронизации фоновая проверка напоминаний телефона (RemWatch, раз в ~15 мин при закрытом приложении)
выключалась — ключ был только в приложении. Напоминание с компьютера появлялось на телефоне, лишь когда его открывали
(и потому одно сегодня прозвенело только на компьютере). Теперь интерфейс кладёт проверке ключ своих устройств, а она
открывает записи тем же форматом, что ядро и app.js (SyncSeal.java: HMAC-SHA256 поток + тег). Проверка: запись, запечатанная
ядром, открывается Java-кодом телефона; чужим ключом — нет."""
import base64, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


rw = (ROOT / "android/src/pro/dewiar/app/RemWatch.java").read_text(encoding="utf-8")
ok("SyncSeal.open(key" in rw and 'x.has("e2e") || x.has("c")' in rw and "if (key == null) continue;" in rw,
   "RemWatch: зашифрованное — открыть ключом своих устройств, ключа нет — оставить приложению")
ok('x.isNull("note")' in rw, "заметка null у напоминания — без «null» в уведомлении")
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
i = app.index("function remWatchSet()")
ok("sk ? { k: sk.k }" in app[i:i + 1200] and "(!S.sync.e2e || sk)" in app[i:i + 1200], "интерфейс: с шифрованием проверка не выключается, ей — ключ")
if shutil.which("javac") and shutil.which("java"):
    from synckey import seal_data
    key = os.urandom(32)
    data = {"text": "Опубликовать видео на YouTube", "at": 1796052900000, "kind": "reminder", "note": None}
    sealed = seal_data(key, data)
    T = Path(tempfile.mkdtemp())
    pkg = T / "pro/dewiar/app"; pkg.mkdir(parents=True)
    shutil.copy(ROOT / "android/src/pro/dewiar/app/SyncSeal.java", pkg / "SyncSeal.java")
    (pkg / "SealMain.java").write_text("""package pro.dewiar.app;
public class SealMain { public static void main(String[] a) throws Exception {
  byte[] k = SyncSeal.b64d(a[0]), b = SyncSeal.b64d(a[1]);
  try { System.out.print(new String(SyncSeal.open(k, b), java.nio.charset.StandardCharsets.UTF_8)); } catch (Exception e) { System.out.print("ERR"); } } }""", encoding="utf-8")
    r = subprocess.run(["javac", "-d", str(T / "out"), str(pkg / "SyncSeal.java"), str(pkg / "SealMain.java")], capture_output=True, text=True)
    ok(r.returncode == 0, f"SyncSeal.java собирается обычной Java {r.stderr[-300:]}")
    run = lambda k: subprocess.run(["java", "-cp", str(T / "out"), "pro.dewiar.app.SealMain", base64.urlsafe_b64encode(k).decode().rstrip("="), sealed["c"]],  # noqa: E731
                                   capture_output=True, text=True).stdout
    got = run(key)
    ok(got != "ERR" and json.loads(got) == data, f"запись, запечатанная ядром, открывается кодом телефона: {got[:80]}")
    ok(run(os.urandom(32)) == "ERR", "чужим ключом — не открывается")
    shutil.rmtree(T, ignore_errors=True)
else:
    print("нет javac — сборку SyncSeal пропускаю")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
