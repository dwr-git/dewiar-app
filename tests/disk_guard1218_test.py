"""Защита диска от задач (1.1.96, план владельца 16.12). На компьютере у папки задачи не было потолка (MAX_BYTES = None —
только в облаке 2 ГБ): код задачи или скачивание могли заполнить диск целиком, и тогда падает всё — и Dewiar, и система.
Теперь:
- песочница следит за свободным местом раз в секунду: меньше запаса (5 % диска, от 2 до 10 ГБ) — код остановлен
  (Result.why == "disk"); один запуск занял больше 20 ГБ — остановлен (why == "grow"); честный текст модели — какой предел;
- диск уже почти полон — код не запускается вовсе (и снимок outputs/ не делается — он тоже занимает место);
- download: места не хватит по Content-Length — не качаем; место кончается по дороге — остановка; недокачанный файл
  удаляется (раньше оставался обрывок при любой ошибке);
- облако — как было: свой потолок папки задачи (MAX_BYTES), без проверок диска компьютера."""
import http.server
import os
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from task_mock import Host, Mock, done, ok  # noqa: E402
import sandbox as S  # noqa: E402
import tasks as TK  # noqa: E402
import tasks_exec as TE  # noqa: E402

os.environ.pop("DEWIAR_SANDBOX", None)
M = S.mode()

# ---------- песочница: свободное место и рост за запуск ----------
import tempfile  # noqa: E402
ROOT = Path(tempfile.mkdtemp(prefix="disk-"))
(ROOT / "outputs").mkdir()
free = S.disk_free(ROOT)
ok(isinstance(free, int) and free > 0, f"disk_free: свободное место узнаётся ({free >> 20} МБ)")
t0 = time.monotonic()
r = S.run([sys.executable, "-c", "import time\nf = open('outputs/w.bin', 'wb')\nfor i in range(400):\n"
           "    f.write(b'x' * (1 << 20)); f.flush(); time.sleep(0.02)"], ROOT, m=M, timeout=60, min_free=free + (1 << 40))
ok(r.oversize and r.why == "disk" and not r.timed_out and time.monotonic() - t0 < 8,
   f"песочница ({M}): код пишет, а свободного меньше запаса — остановлен за секунды ({time.monotonic() - t0:.1f} с, why={r.why!r})")
(ROOT / "outputs/w.bin").unlink(missing_ok=True)
r = S.run([sys.executable, "-c", "import time\ntime.sleep(3)"], ROOT, m=M, timeout=60, min_free=free + (1 << 40))
ok(not r.oversize, "песочница: код не пишет — не останавливаем (решение «не запускать» — до запуска, у задачи)")
r = S.run([sys.executable, "-c", "import time\nf = open('outputs/big.bin', 'wb')\nfor i in range(400):\n"
           "    f.write(b'x' * (1 << 20)); f.flush(); time.sleep(0.03)"],
          ROOT, m=M, timeout=60, max_grow=8 << 20)
sz = (ROOT / "outputs/big.bin").stat().st_size if (ROOT / "outputs/big.bin").exists() else 0
ok(r.oversize and r.why == "grow" and sz < 300 << 20, f"песочница: запуск занял больше предела — остановлен ({sz >> 20} МБ, why={r.why!r})")
(ROOT / "outputs/big.bin").unlink(missing_ok=True)
r = S.run([sys.executable, "-c", "print('ок')"], ROOT, m=M, timeout=30, min_free=1, max_grow=1 << 40)
ok(r.code == 0 and not r.oversize and r.why == "" and "ок" in r.out, "песочница: места хватает — код работает как обычно")
# ревью 1.1.96: /tmp в памяти (tmpfs) или %TEMP% на другом, почти полном диске — не повод останавливать код, который его не трогает
os.environ["TMPDIR"] = "/dev/shm" if Path("/dev/shm").is_dir() else str(ROOT)
tempfile.tempdir = None
shm_free = S.disk_free(tempfile.gettempdir())
t0 = time.monotonic()
r = S.run([sys.executable, "-c", "import time\ntime.sleep(3)\nprint('ок')"], ROOT, m=M, timeout=30,
          min_free=min(free, shm_free) + (1 << 30) if shm_free < free else 1, max_grow=1 << 40)
ok(r.code == 0 and not r.oversize and "ок" in r.out, f"временная папка на другом диске с малым свободным местом — код не остановлен ({r.why!r})")
os.environ.pop("TMPDIR")
tempfile.tempdir = None
# рост диска от других программ — не вина кода: размер папок не подтверждает — работаем дальше
other = Path(tempfile.mkdtemp(prefix="other-", dir=str(ROOT.parent)))
wr = threading.Thread(target=lambda: [open(other / f"f{i}", "wb").write(b"o" * (4 << 20)) or time.sleep(0.05) for i in range(10)])
wr.start()
r = S.run([sys.executable, "-c", "import time\ntime.sleep(3)\nprint('ок')"], ROOT, m=M, timeout=30, max_grow=8 << 20)
wr.join()
ok(r.code == 0 and not r.oversize, f"диск занимает другая программа — код не остановлен как «занял больше» ({r.why!r})")
r = S.run([sys.executable, "-c", "open('outputs/b.bin','wb').write(b'x' * (12 << 20))"], ROOT, m=M, timeout=30, max_bytes=4 << 20)
ok(r.oversize and r.why == "size", f"потолок папки (облако) — как было, why={r.why!r}")

# ---------- части TaskManager не делят имён методов (быстрый круг 1.1.96: _reserve диска заслонил _reserve окна модели —
# большие задачи падали с TypeError; как studio_globals1217 для скриптов студии) ----------
from collections import defaultdict  # noqa: E402
_names = defaultdict(list)
for _c in TK.TaskManager.__mro__:
    for _k in vars(_c):
        if not _k.startswith("__"):
            _names[_k].append(_c.__name__)
_dup = {k: v for k, v in _names.items() if len(v) > 1}
ok(not _dup, f"части TaskManager (tasks_*.py) не объявляют одно имя дважды: {_dup or 'нет'}")

# ---------- в задаче ----------
mock = Mock({})
host = Host(mock)
host.confirm = lambda q, cancel=None: True
host.code_auto_run = lambda: True
tm = TK.TaskManager(host)
t = tm.create("Диск", "посчитать", start=False)
ok(tm.MAX_BYTES is None and 2 << 30 <= tm._disk_reserve(t) <= 10 << 30, f"компьютер: запас — 5 % диска, от 2 до 10 ГБ ({TE._gb(tm._disk_reserve(t))})")
kw = tm._sbx_kw(t)
ok(kw.get("min_free") == tm._disk_reserve(t) and kw.get("max_grow") == 20 << 30, "компьютер: песочница задачи следит за диском (запас и 20 ГБ за запуск)")

tm.DISK_RESERVE = free + (1 << 40)                     # «диск почти полон»
snaps0 = len(list((t.dir).rglob("*")))
r = tm._tool(t, "run_python", {"code": "open('outputs/x.txt','w').write('1')"})
ok(r.startswith("Остановлено: на диске компьютера осталось меньше") and not (t.dir / "outputs/x.txt").exists()
   and "корзину места не освобождает" in r and "не повторяй" in r,
   f"диск почти полон: код не запускается, честно сказано: {r[:90]!r}")
ok("🛑 На диске осталось меньше" in (t.dir / "журнал.md").read_text(encoding="utf-8"), "журнал задачи: «на диске осталось меньше…»")
r = tm._tool(t, "run_shell", {"command": "echo 1 > outputs/y.txt"})
ok("на диске компьютера осталось меньше" in r and not (t.dir / "outputs/y.txt").exists(), "run_shell — так же")

tm.DISK_RESERVE, tm.RUN_GROW = 0, 8 << 20
r = tm._tool(t, "run_python", {"code": "import time\nf = open('outputs/big.bin', 'wb')\nfor i in range(400):\n"
                                       "    f.write(b'x' * (1 << 20)); f.flush(); time.sleep(0.03)"})
ok(r.startswith("Остановлено: код за один запуск занял на диске больше 8 МБ"), f"задача: запуск занял больше предела — честно: {r[:90]!r}")
tm.RUN_GROW = 20 << 30
ok(TE._gb(2 << 30) == "2 ГБ" and TE._gb(3 << 29) == "1,5 ГБ" and TE._gb(300 << 20) == "300 МБ" and TE._gb(20 << 30) == "20 ГБ"
   and TE._gb(int(6.4 * (1 << 30))) == "6 ГБ" and TE._gb(int(9.96 * (1 << 30))) == "10 ГБ" and TE._gb(1 << 30) == "1 ГБ",
   "размеры — по-человечески: 2 ГБ, 1,5 ГБ, 300 МБ")

# ---------- download ----------
BODY = b"z" * (3 << 20)


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.send_response(200)
        if self.path.startswith("/len"):
            self.send_header("Content-Length", str(len(BODY)))
            self.end_headers()
            self.wfile.write(BODY)
        else:                                          # без длины: 70 МБ потоком
            self.end_headers()
            for _ in range(70):
                try:
                    self.wfile.write(b"q" * (1 << 20))
                except OSError:
                    return


hs = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=hs.serve_forever, daemon=True).start()
U = f"http://127.0.0.1:{hs.server_address[1]}"


def dl(name, path):
    try:
        return tm._tool(t, "download", {"url": U + path, "name": name})
    except Exception as e:  # noqa: BLE001
        return f"исключение: {e}"


tm.DISK_RESERVE = free + (1 << 40)
r = dl("a.bin", "/len")
ok(r.startswith("Не качаю: на диске компьютера") and not (t.dir / "downloads/a.bin").exists(), f"download: диск почти полон — не качаем, пустышки нет: {r[:80]!r}")
real_low = tm._disk_low
tm.DISK_RESERVE = 0
tm._disk_low = lambda t_, need=0: need > 0             # места мало ровно для этого файла
r = dl("b.bin", "/len")
ok("не хватит места" in r and not (t.dir / "downloads/b.bin").exists(), f"download: по Content-Length не влезет — не качаем: {r[:90]!r}")
calls = []
tm._disk_low = lambda t_, need=0: (calls.append(need), len(calls) > 2)[1]   # место кончилось по дороге
r = dl("c.bin", "/stream")
ok("кончается место" in r and not (t.dir / "downloads/c.bin").exists(), f"download: место кончилось по дороге — остановлен, обрывок удалён: {r[:90]!r}")
tm._disk_low = real_low
r = dl("d.bin", "/len")
ok(r.startswith("Скачано: downloads/d.bin") and (t.dir / "downloads/d.bin").stat().st_size == len(BODY)
   and not list((t.dir / "downloads").glob(".*.part")), f"download: места хватает — как обычно: {r[:60]!r}")
tm._disk_low = lambda t_, need=0: (calls.append(need), len(calls) > 2)[1]
calls.clear()
r = dl("d.bin", "/stream")
ok("кончается место" in r and (t.dir / "downloads/d.bin").stat().st_size == len(BODY),
   "download: повторная загрузка упала — прежний файл с тем же именем цел (ревью 1.1.96)")
tm._disk_low = real_low
tm.DISK_RESERVE = None
hs.shutdown()

# ---------- облако: как было ----------
src = (Path(__file__).resolve().parent.parent / "core/cloudrunner.py").read_text(encoding="utf-8")
ok("min_free" not in src and "max_bytes=self.MAX_BYTES" in src, "облако: потолок папки (2 ГБ), без проверок диска компьютера")

done()
