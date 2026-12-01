"""№1223 (01.12, Windows 11): «не открывает медиа файл» — «Близкие» → «Фото и файлы» → «Открыть» у видео молчал.
Путь к скачанному на Windows — с «\\» (C:\\…\\Близкие\\Миша\\видео.mp4), а студия искала «/Близкие/» — не находила и
ничего не делала (то же — нажатие на фото и файл в переписке). Теперь один помощник clOpenFile (close.js) для переписки
и альбома: путь приводится к «/», в ядро уходит «Близкие/…» и на Linux, и на Windows."""
import json, os, re, shutil, subprocess, sys
from pathlib import Path

SRC = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


close = (SRC / "ui/studio/close.js").read_text(encoding="utf-8")
groups = (SRC / "ui/studio/groups.js").read_text(encoding="utf-8")
m = re.search(r"function clOpenFile\(path\) \{.*?\n\}", close, re.S)
ok(bool(m), "close.js: есть clOpenFile")
ok(close.count("clOpenFile(") >= 2 and "clOpenFile(" in groups, "переписка и альбом «Фото и файлы» открывают через clOpenFile")
ok('indexOf("/Близкие/")' not in close and 'lastIndexOf("Близкие/")' not in groups, "старого поиска «/Близкие/» без учёта «\\» нет")

if m and shutil.which("node"):
    js = """const calls = []; const core = { call: (c, a) => { calls.push([c, a]); return Promise.resolve(); } }; const toast = () => {};
""" + m.group(0) + """
const paths = JSON.parse(process.argv[1]); paths.forEach(p => clOpenFile(p)); console.log(JSON.stringify(calls));"""
    paths = ["C:\\Users\\Аня\\Dewiar\\Близкие\\Миша\\document_3a5b.mp4", "/home/ann/Dewiar/Близкие/Миша/фото.jpg",
             "/Users/ann/Library/Dewiar/Близкие/Группа/отчёт.pdf", ""]
    r = subprocess.run(["node", "-e", js, json.dumps(paths)], capture_output=True, text=True, timeout=20)
    calls = json.loads(r.stdout or "[]")
    got = [a["path"] for c, a in calls if c == "ws_open"]
    ok(got == ["Близкие/Миша/document_3a5b.mp4", "Близкие/Миша/фото.jpg", "Близкие/Группа/отчёт.pdf"],
       f"Windows, Linux, Mac — в ядро «Близкие/…», пустой путь — ничего: {got}")

if fails:
    print(f"\n❌ провалов: {len(fails)}")
    sys.exit(1)
print("\n✅ «Открыть» в «Близких» работает и с путями Windows")
