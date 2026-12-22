"""№1405 (10.12, компьютер 1.1.63): «посылаю документ, говорю „прочитай“ — она пишет, что прочитала, и выдумку». Заявление —
PDF без текстового слоя (текст нарисован кривыми); рисовать страницы было нечем (на Windows не было pypdfium2), и запасной путь
взял «самую большую картинку на странице» — герб/печать, а не лист. Модель увидела её и пересказала документ по названию
файла и старым записям.

Классом:
1) запасной путь (pypdf) берёт картинку, только если это лист: пропорции страницы и не меньше 700 px; герб — None;
2) вложение не прочитано — модели прямо: «содержание тебе НЕ известно, не угадывай по названию»; всё приложенное нечитаемо —
   отвечает программа честно, без модели (commands_talk: _att_blind);
3) рисовальщик страниц ставится вместе с программой (pypdfium2 в requirements на Windows, macOS, Linux)."""
import io
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
os.environ["DEWIAR_STATE_DIR"] = str(tmp / "st")
os.environ["DEWIAR_CONFIG_DIR"] = str(tmp / "cfg")
os.environ["DEWIAR_WORKSPACE"] = str(tmp / "ws")
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


from PIL import Image  # noqa: E402
from pypdf import PdfReader, PdfWriter  # noqa: E402
import ocr  # noqa: E402


def pdf_of(im, page=None):
    """PDF из картинки; page=(w, h) в пунктах — лист больше картинки (картинка — герб в углу листа)."""
    b = io.BytesIO()
    im.save(b, "PDF", resolution=72)
    if not page:
        return b.getvalue()
    r = PdfReader(io.BytesIO(b.getvalue()))
    w = PdfWriter()
    pg = r.pages[0]
    pg.mediabox.upper_right = page
    w.add_page(pg)
    out = io.BytesIO()
    w.write(out)
    return out.getvalue()


logo = tmp / "Заявление в администрацию.pdf"
logo.write_bytes(pdf_of(Image.new("RGB", (180, 180), "navy"), page=(595, 842)))
scan = tmp / "скан.pdf"
scan.write_bytes(pdf_of(Image.new("RGB", (1240, 1754), "white")))

spec0, which0 = ocr._spec, ocr.shutil.which
ocr._spec = lambda m: False                               # как на Windows без рисовальщика
ocr.shutil.which = lambda x: None
try:
    ok(ocr.page_image(logo, 0) is None, "запасной путь: герб на листе A4 — не страница (модели не показываем)")
    im = ocr.page_image(scan, 0)
    ok(im is not None and im.size[0] >= 1200, f"запасной путь: скан во весь лист — страница: {im and im.size}")

    import answer_direct as AD  # noqa: E402
    from workspace import Workspace  # noqa: E402
    e = AD.DirectMixin.__new__(AD.DirectMixin)
    e.workspace = Workspace(None)
    e.workspace.ensure()
    ocr.ENGINES = []
    import base64  # noqa: E402
    q = e._attach_files("Вот смотри, я прислала заявление, прочитай", [{"name": logo.name, "b64": base64.b64encode(logo.read_bytes()).decode()}], [])
    ok("прочитать не удалось" in q and "НЕ известно" in q and "не угадывай по названию" in q,
       f"модели — прямо: содержание неизвестно, не угадывай: {q[-260:]}")
    ok(e._att_blind and e._att_blind[0][0] == logo.name, f"всё приложенное нечитаемо — программа знает и ответит сама: {e._att_blind}")
    imgs = []
    q = e._attach_files("прочитай", [{"name": scan.name, "b64": base64.b64encode(scan.read_bytes()).decode()}], imgs)
    ok(imgs and not e._att_blind and "приложены картинками" in q, "скан во весь лист — страницы картинками модели со зрением, не «нечитаемо»")
    # ревью 1.1.67: архив, звук — не документ: модели, а не «не смог прочитать» (распаковать, расшифровать, отправить)
    q = e._attach_files("распакуй", [{"name": "archive.zip", "b64": base64.b64encode(b"PK\x03\x04\xff\xfe\x00\x80zip").decode()}], [])
    ok(not e._att_blind and "это не текст — с ним можно работать действиями" in q, f"архив — не «нечитаемый документ», а файл для действий: {q[-120:]}")
    q = e._attach_files("что тут", [{"name": "пусто.docx", "b64": base64.b64encode(b"not a docx").decode()}], [])
    ok(e._att_blind, "документ без текста (.docx) — честно «не смог прочитать»")
finally:
    ocr._spec, ocr.shutil.which = spec0, which0
# повёрнутый лист и «скан для почты» (A4, 75 dpi) — страницы; полстраницы — нет
ocr._spec = lambda m: False
ocr.shutil.which = lambda x: None
try:
    p75 = tmp / "a4_75.pdf"
    p75.write_bytes(pdf_of(Image.new("RGB", (620, 877), "white"), page=(595, 842)))
    ok(ocr.page_image(p75, 0) is not None, "скан A4 при 75 dpi — страница")
    rot = tmp / "rot.pdf"
    rot.write_bytes(pdf_of(Image.new("RGB", (1754, 1240), "white"), page=(595, 842)))
    ok(ocr.page_image(rot, 0) is not None, "лист, повёрнутый на 90°, — страница")
finally:
    ocr._spec, ocr.shutil.which = spec0, which0

talk = (ROOT / "core/commands_talk.py").read_text(encoding="utf-8")
ok("if self._att_blind_say(text, images):" in talk and "Содержание не придумываю" in (ROOT / "core/answer_direct.py").read_text(encoding="utf-8"),
   "чат: ни одно вложение не прочитано — честный ответ программы, без модели")
for f in ("requirements-win.txt", "requirements-mac.txt", "requirements.txt", "requirements-win.lock", "requirements-mac.lock"):
    ok("pypdfium2" in (ROOT / f).read_text(encoding="utf-8"), f"{f}: рисовальщик страниц PDF ставится с программой")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
