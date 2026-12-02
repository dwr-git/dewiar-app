"""Отчёт 1270 (02.12, журнал окна): «окно выбора файла: Файл «Генерация коротких роликов с помощью ИИ — запись эфира
_ AI Empire.m4a» (*.m4a) is not a valid file filter». «Расшифровка» и «Облако Лиры» для перетащенного файла просят выбрать
его в окне — с именем файла в описании; pywebview пускает в описание только буквы, цифры и пробелы — окно не открывалось
вовсе. Теперь ui/app.file_type чистит описание, а шаблон (*.m4a) оставляет."""
import os, re, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


src = (ROOT / "ui/app.py").read_text(encoding="utf-8")
ns = {"re": re}
exec(src[src.index("def file_type"):src.index("def relaunch_script")], ns)
ft = ns["file_type"]
try:
    from webview.util import parse_file_type
except Exception:  # noqa: BLE001
    parse_file_type = None
rx = re.compile(r"^([\w ]+)\((\*(?:\.(?:\w+|\*))*(?:;\*(?:\.(?:\w+|\*))*)*)\)$")
cases = ["Файл «Генерация коротких роликов с помощью ИИ — запись эфира _ AI Empire.m4a» (*.m4a)",
         "Файл «отчёт (финал).v2.docx» (*.docx)", "Слепок Dewiar (*.dwr;*.zip;*.dwbak)", "Архив Google Takeout (*.zip)",
         "Аудио и видео (*.mp3;*.m4a;*.wav;*.ogg;*.opus;*.flac;*.mp4;*.mov;*.mkv;*.webm;*.avi)"]
for c in cases:
    r = ft(c)
    good = bool(rx.match(r))
    if parse_file_type:
        try:
            parse_file_type(r); good = good and True
        except Exception:  # noqa: BLE001
            good = False
    ok(good and r.endswith(c[c.rindex("("):]), f"окно примет фильтр: {r!r}")
ok(ft("без шаблона") == "" and ft("") == "", "без шаблона — просто «Все файлы»")
pf = src.split("def pick_file")[1].split("def ")[0]
ok("kind = file_type(kind)" in pf, "pick_file чистит описание перед окном")
print("ИТОГ:", "всё прошло" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
