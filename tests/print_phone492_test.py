"""Идея №492, шаг 2 (владелец 02.12: «прикрепил Лире PDF на телефоне, написал „распечатай“ — она синхронизировалась с моим
компьютером и отдала документ на печать… высший пилотаж»). Телефон: print_file — файл шифром в «Облако Лиры» (drvPut) и
задача компьютеру с print {id, name, copies}. Компьютер (_start_task → _print_job): скачать из облака, во «Входящие»,
напечатать (printer.py), убрать из облака, итог телефону — записью задачи «Печать: …» (готово / не вышло) трое суток.
Проверяем компьютерную часть с поддельными облаком и принтером и телефонную — по коду; плюс архивы в «Облаке Лиры»
(владелец 02.12: «очень не хватает класть архивы — пусть даже просто для скачивания»)."""
import os, sys, tempfile, time
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import sync_tasks as ST  # noqa: E402
import printer as PR  # noqa: E402
import drive as DR  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


d = Path(tempfile.mkdtemp())


class WS:
    def ensure(self):
        return d


class Drive:
    def __init__(self, files):
        self.files, self.deleted = files, []

    def ready(self):
        return ""

    def remote(self):
        return {k: {"name": v[0], "parts": 1, "sha": ""} for k, v in self.files.items()}, {}

    def download(self, fid, info):
        return self.files[fid][1]

    def _req(self, method, path, params=None, json_body=None, **k):
        self.deleted.append(json_body["id"])


class Host:
    def __init__(self, drv):
        self.drive, self.workspace, self.pushed = drv, WS(), []

    def push(self, *a, **k):
        self.pushed.append(a)


class Ev:
    def __init__(self):
        self.n = 0

    def set(self):
        self.n += 1


import threading  # noqa: E402


class S(ST.TasksMixin):
    def __init__(self, host):
        self.host, self.state, self._lock, self.soon = host, {"kinds": ["task"]}, threading.Lock(), Ev()


printed = []
PR.print_file = lambda p, c=1: printed.append((Path(p).name, c)) or {"ok": True, "printer": "HP LaserJet", "pages": 2, "how": "lp"}
drv = Drive({"f1": ("квитанция.pdf", b"%PDF-1.4")})
s = S(Host(drv))
s._print_job({"print": {"id": "f1", "name": "квитанция.pdf", "copies": 2}}, "q1")
rec = s.state["printed"]["q1"]
ok(printed == [("квитанция.pdf", 2)] and (d / "Входящие" / "квитанция.pdf").read_bytes() == b"%PDF-1.4", f"компьютер: файл из облака — во «Входящие» и на принтер, 2 копии: {printed}")
ok(rec["status"] == "done" and "HP LaserJet" in rec["result"] and "страниц: 2" in rec["result"], f"итог для телефона: {rec}")
ok(drv.deleted == ["f1"], "файл печати убран из облака")
out = {}
s._snap_printed(out)
ok(out.get("task:q1", {}).get("status") == "done" and out["task:q1"]["title"] == "Печать: квитанция.pdf", "итог уходит телефону записью задачи")
s2 = S(Host(Drive({})))
s2._print_job({"print": {"id": "nope", "name": "x.pdf"}}, "q2")
ok(s2.state["printed"]["q2"]["status"] == "failed" and "не дошёл" in s2.state["printed"]["q2"]["error"], "файла нет в облаке — честно «не вышло»")
s2.state["printed"]["q2"]["at"] = int(time.time()) - 4 * 86400
o2 = {}
s2._snap_printed(o2)
ok(not o2 and "q2" not in s2.state["printed"], "через трое суток итог убирается")
called = []
s3 = S(Host(drv))
s3._print_job = lambda dd, iid: called.append(iid)
ok(s3._start_task({"title": "Печать: a.pdf", "goal": "…", "print": {"id": "f9", "name": "a.pdf"}}, "q3") is None, "задача с print — не задача для модели")
time.sleep(0.3)
ok(called == ["q3"], "…а печать в своём потоке")

js = (ROOT / "android/www-src/app/12-tools.js").read_text(encoding="utf-8")
fn = js[js.find("async function printOnPc"):js.find("async function webSearch")]
ok("drvPut(f.file, k)" in fn and "print: { id, name, copies }" in fn and "e2eKey()" in fn, "телефон: файл шифром в облако, задача с print — нужному компьютеру")
ok("не говори «распечатала»" in fn, "телефон: «распечатала» не говорит — напечатанного ещё нет")
sy = (ROOT / "android/www-src/app/16-sync.js").read_text(encoding="utf-8")
ok("x.print ? { print: x.print }" in sy, "телефон: print уходит в записи задачи")
att = (ROOT / "android/www-src/app/18-messengers-start.js").read_text(encoding="utf-8")
ok(att.count("file: f }") >= 3, "вложение хранит исходный файл (печатается оригинал)")

ok(DR.kind_of("ФИНАЛЬНЫЙ.zip") == "archive" and ".7z" in DR.EXTS and ".rar" in DR.EXTS, "архивы — в «Облаке Лиры» (вид archive)")
for f in ("ui/padcloud.js", "ui/studio/drive.js", "android/www-src/app/14-sheets.js"):
    t = (ROOT / f).read_text(encoding="utf-8")
    ok("zip|7z|rar|tar|gz|tgz" in t and 'archive: "ZIP"' in t, f"{f}: архивы принимаются и подписаны ZIP")
sys.exit(1 if fails else 0)
