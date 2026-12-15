"""Письмо 15.12: «ограничение 4000 файлов на папку, которую добавляешь для Лиры, — можно поменять? Приходится дробить
папки». Предел на папку ничего не берёг (раздробленная папка его обходила), настоящий предел — всего текста в своих папках
(EXTRA_CHUNKS). На папку теперь 20 000 (только чтобы не обходить весь диск), и студия пишет, сколько это, а не «дальше —
не берём»."""
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


tmp = Path(tempfile.mkdtemp())
os.environ.update(DEWIAR_CONFIG_DIR=str(tmp / "ucfg"), DEWIAR_STATE_DIR=str(tmp / "ust"))
sys.path.insert(0, str(ROOT / "core"))
import knowledge  # noqa: E402

ok(knowledge.FOLDER_FILES >= 20000, f"в одной папке — до {knowledge.FOLDER_FILES} файлов (было 4000)")
ok(knowledge.EXTRA_CHUNKS == 80000, "общий предел текста своих папок — как был")

docs = tmp / "Архив"
docs.mkdir()
for i in range(7):
    (docs / f"док{i}.md").write_text(f"Документ номер {i}: договор поставки.\n", encoding="utf-8")
knowledge.FOLDER_FILES = 5                       # предел сработал — состояние папки говорит, какой он
kn = knowledge.Knowledge(SimpleNamespace(root=tmp / "ws"), tmp / "kn.json", folders=lambda: [str(docs)])
kn.refresh_folders()
st = kn.fstate.get(str(docs.resolve()), {})
ok(st.get("files") == 5 and st.get("skipped") is True and st.get("limit") == 5, f"урезано — видно предел: {st}")

js = (ROOT / "ui/studio/links.js").read_text(encoding="utf-8")
ok("в одной папке — не больше ${" in js and "f.limit" in js, "студия: «в одной папке — не больше N, дальше не берём»")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
