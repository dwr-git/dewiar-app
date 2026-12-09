"""Один слой «Заметок» (1.1.62; план 08.12 «один слой умений ПК ↔ телефон» — после «Денег» 1.1.53 и «Дел» 1.1.54). Было:
телефон знал «запиши в заметки …», списки и папки своими выражениями, компьютер — «запиши …», «запомни …» и не знал папок;
одна фраза на них давала разное («запиши в папку Работа: …» — на компьютере заметка «В папку Работа: …»; «запиши, что код
домофона 45К» — заметка «Что код домофона…»; «Лира, запиши в заметки…» — на компьютере мимо). Теперь разбор один:
core/capture.py parse() и android/assets/www/noteparse.js (DewiarNotes.parse); общий набор — data/notes_phrases.json.
Обе стороны дают ровно ожидаемое; телефон подключает noteparse.js, а быстрые записи и списки идут через него."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import capture as C  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


data = json.loads((ROOT / "data/notes_phrases.json").read_text(encoding="utf-8"))


def norm(r):
    if not r:
        return None
    return {k: v for k, v in r.items() if k != "day"}


js = r"""
const N = require(process.argv[2]); const d = JSON.parse(require("fs").readFileSync(process.argv[3], "utf8"));
process.stdout.write(JSON.stringify(d.phrases.map(p => N.parse(p.say))));
"""
f = Path(tempfile.mkdtemp()) / "run.js"
f.write_text(js, encoding="utf-8")
res = subprocess.run(["node", str(f), str(ROOT / "android/assets/www/noteparse.js"), str(ROOT / "data/notes_phrases.json")],
                     capture_output=True, text=True, timeout=60)
ok(res.returncode == 0, f"телефонный разбор запускается: {res.stderr[:200]}")
jout = json.loads(res.stdout or "[]") or [None] * len(data["phrases"])
bad_py, bad_js = [], []
for i, p in enumerate(data["phrases"]):
    g_py, g_js = norm(C.parse(p["say"])), norm(jout[i])
    if g_py != p["want"]:
        bad_py.append((p["say"], g_py))
    if g_js != p["want"]:
        bad_js.append((p["say"], g_js))
n = len(data["phrases"])
ok(not bad_py, f"компьютер: все {n} фраз набора разобраны как надо: {bad_py[:3]}")
ok(not bad_js, f"телефон: все {n} фраз набора разобраны как надо: {bad_js[:3]}")
idx = (ROOT / "android/assets/www/index.html").read_text(encoding="utf-8")
ok('<script src="noteparse.js"></script>' in idx and idx.index("noteparse.js") < idx.index('<script src="app.js">'), "телефон подключает общий разбор до app.js")
src = (ROOT / "android/www-src/app/13-notes.js").read_text(encoding="utf-8")
ok("DewiarNotes.parse(" in src and "const NOTE_RX" not in src and "LIST_DEL" not in src,
   "быстрые заметки и списки на телефоне — через общий разбор (своих выражений нет)")
# ревью 1.1.62: папка — та же, что уже есть («в папку работу» → «Работа»), как на телефоне (folderName)
import types  # noqa: E402
import tempfile as _tf  # noqa: E402
import acts_quick as AQ  # noqa: E402
root = Path(_tf.mkdtemp())
(root / "Заметки" / "Работа").mkdir(parents=True)
cls = [c for c in vars(AQ).values() if isinstance(c, type) and hasattr(c, "_note_folder")][0]
e = cls.__new__(cls)
e.workspace = types.SimpleNamespace(safe=lambda rel: root / rel)
ok(e._note_folder("работу") == "Работа" and e._note_folder("работе") == "Работа" and e._note_folder("дача") == "Дача" and "/" not in e._note_folder("../.."),
   f"папка: «работу» → «Работа», новая — с заглавной: {e._note_folder('работу')}, {e._note_folder('дача')}")
cmd = (ROOT / "android/www-src/app/11-commands.js").read_text(encoding="utf-8")
ok("if (!taskAsRemind(t)) {" in cmd and cmd.index("if (!taskAsRemind(t)) {") < cmd.index("{ const n = noteQuick(text); if (n) return { say: n }; }")
   and "1.1.29: «запиши купить молоко»" not in cmd, "телефон: «запиши на 12:00 …» — дело, а не заметка; второго места разбора «запиши» нет")
ok("(att || []).length && !/заметк|папк/i.test" in src, "с вложением — заметка только явно («в заметки», «в папку»)")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
