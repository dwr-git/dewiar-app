"""№1190 (пакет 30.11): «Мои файлы» не видели файлы Word — у людей договоры и заявки годами лежат в старом .doc (Word
97–2003), а читали мы только .docx. Теперь .doc читается своим разбором (core/msdoc.py, без сторонних библиотек):
«Мои файлы», «Знания», file_read задач, папка ассистента, «Облако Лиры». Образец — tests/data/dogovor1190.doc
(сохранён LibreOffice как «MS Word 97»); если есть LibreOffice — ещё большой русский и английский .doc."""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import msdoc  # noqa: E402
import knowledge  # noqa: E402

t = msdoc.text(ROOT / "tests/data/dogovor1190.doc")
ok(t.startswith("Договор поставки № 125") and "ООО «Галатея», ИНН 7701234567" in t and "четырнадцать календарных дней" in t,
   f"русский текст .doc — целиком: {t[:90]!r}")
ok("Терпуг\t20 016 кг\n" in t and "delivery terms FOB" in t, "таблица — строками, ячейки через табуляцию; английский — тоже")
ok(".doc" in knowledge.EXTS and knowledge.extract(ROOT / "tests/data/dogovor1190.doc") == t, "«Мои файлы» и «Знания» берут .doc")
T = Path(tempfile.mkdtemp())
(T / "x.doc").write_bytes(b"not a word file at all" * 50)
try:
    knowledge.extract(T / "x.doc")
    ok(False, "не Word — должна быть понятная ошибка")
except ValueError as e:
    ok("x.doc" in str(e) and "Word" in str(e), f"не Word — понятная ошибка, без падения: {e}")
(T / "cut.doc").write_bytes((ROOT / "tests/data/dogovor1190.doc").read_bytes()[:3000])
try:
    msdoc.text(T / "cut.doc")
    ok(False, "обрезанный файл — ошибка")
except msdoc.DocError as e:
    ok(True, f"обрезанный .doc — понятная ошибка: {e}")
except Exception as e:  # noqa: BLE001
    ok(False, f"обрезанный .doc — непонятная ошибка {type(e).__name__}: {e}")
import tasks_files  # noqa: E402
import workspace  # noqa: E402
import drive  # noqa: E402
ok(".doc" in tasks_files.DOC_EXT and ".doc" in drive.EXTS and drive.kind_of("a.doc") == "doc", "задачи и «Облако Лиры» — тоже")
html = (ROOT / "ui/settings.html").read_text(encoding="utf-8")
ok('id="kn-file" multiple accept=".pdf,.docx,.doc,' in html, "«Добавить файлы…» предлагает и .doc")
so = shutil.which("soffice")
if so:
    big = "".join(f"<p>Строка {i}: русский текст о поставке номер {i}.</p>" for i in range(700))
    eng = "".join(f"<p>Line {i}: plain English about invoices {i}.</p>" for i in range(500))
    (T / "big.html").write_text(f"<html><head><meta charset=utf-8></head><body>{big}</body></html>", encoding="utf-8")
    (T / "eng.html").write_text(f"<html><body>{eng}</body></html>", encoding="utf-8")
    subprocess.run([so, "--headless", "--convert-to", "doc:MS Word 97", "big.html", "eng.html"], cwd=T, capture_output=True, timeout=180)
    if (T / "big.doc").is_file() and (T / "eng.doc").is_file():
        b, e = msdoc.text(T / "big.doc"), msdoc.text(T / "eng.doc")
        ok(b.count("\n") == 699 and b.endswith("номер 699."), f"большой русский .doc (не в мини-потоке): {len(b)} знаков")
        ok(e.startswith("Line 0: plain English") and e.endswith("invoices 499."), "английский .doc (восьмибитные куски)")
shutil.rmtree(T, ignore_errors=True)
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
