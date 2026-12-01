"""Владелец 01.12, 22:03 (Ubuntu): «попросил напомнить по времени перейти по ссылке — напомнила, но ссылку не дала; попросил
найти её — стала открывать какие-то файлы, ошибки „нужен полный адрес страницы“». Три поломки:
  • напоминание «Открыть ссылку на Instagram Reel» — без самой ссылки: теперь адрес из просьбы едет с напоминанием (программой);
  • свои заметки модель открывала «веб-страницей» (file:///…/Память/Разговоры/…md) — теперь это чтение файла;
  • полный путь к заметке (/home/…/Dewiar/Память/…) шёл внутрь папки ещё раз — «файла нет»; теперь находится."""
import os, sys, tempfile, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
os.environ["DEWIAR_STATE_DIR"] = str(tmp / "st"); os.environ["DEWIAR_CONFIG_DIR"] = str(tmp / "cfg")
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import tools_remind as TR  # noqa: E402
URL = "https://www.instagram.com/reel/DQx1AbC9z/?igsh=abc"
eng = types.SimpleNamespace(_turn_text=f"напомни в 22:00 открыть ссылку {URL}", history=[])
ok(TR._with_link("Открыть ссылку на Instagram Reel", {"engine": eng}) == f"Открыть ссылку на Instagram Reel — {URL}",
   "адрес из просьбы — в само напоминание")
eng2 = types.SimpleNamespace(_turn_text="напомни в 22 открыть эту ссылку", history=[{"role": "user", "content": f"смотри {URL}"},
                                                                                     {"role": "assistant", "content": "Интересно!"}])
ok(URL in TR._with_link("Открыть ссылку", {"engine": eng2}), "«эту ссылку» — из недавних реплик")
ok(TR._with_link("Позвонить маме", {"engine": types.SimpleNamespace(_turn_text="напомни позвонить маме", history=[{"role": "user", "content": URL}])}) == "Позвонить маме",
   "напоминание не про ссылку — без чужих адресов")
ok(TR._with_link(f"Открыть {URL}", {"engine": eng}) == f"Открыть {URL}", "адрес уже в тексте — не дублируем")

import workspace as W  # noqa: E402
ws = W.Workspace.__new__(W.Workspace) if hasattr(W, "Workspace") else None
root = tmp / "Dewiar"
(root / "Память" / "Разговоры").mkdir(parents=True)
f = root / "Память" / "Разговоры" / "2026-11-29 0556.md"
f.write_text(f"…и ссылка {URL}", encoding="utf-8")
pass
ws.ensure = lambda: root
ok(ws.safe(str(f)) == f.resolve(), "полный путь внутри папки ассистента — как есть")
ok(ws.safe("/home/dewiar/Dewiar/Память/Разговоры/2026-11-29 0556.md") == f.resolve(), "полный путь с другим домом — хвост внутри нашей папки")
ok(ws.safe("file://" + str(f).replace(" ", "%20")) == f.resolve(), "file:// — тоже")
try:
    p = ws.safe("/etc/passwd"); ok(root in p.parents and not p.exists(), "чужой полный путь — не наружу")
except W.WorkspaceError:
    ok(True, "чужой полный путь — не наружу")
src = (ROOT / "core/tools_web.py").read_text(encoding="utf-8")
ok('url.startswith("file://")' in src and "t_read_file({\"path\": url}, ctx)" in src, "read_webpage с file:// — читает файл, а не «нужен полный адрес»")
if fails:
    print(f"\n❌ провалов: {len(fails)}")
    sys.exit(1)
print("\n✅ ссылка едет с напоминанием, свои заметки находятся по любому пути")
