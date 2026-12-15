"""1.1.85 «Память», шаг 4 — вложения в память. «Запомни это» с документом: было — файл ложился во «Входящие», а «запомнила»
говорила модель (и PDF поиск по памяти не находил: он читает только текст). Теперь программа сама кладёт файл в
«Память/Документы», рядом — его текст (.md: поиск по памяти находит документ по словам из него), в «Обо мне» — строка, что
такой документ есть; «записала» — правда (проверки «сказала без действия» молчат). «Не запоминай» и вложение без просьбы
запомнить — как раньше, только во «Входящие»."""
import base64, os, sys, tempfile, time
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
os.environ["DEWIAR_STATE_DIR"] = str(tmp / "st"); os.environ["DEWIAR_CONFIG_DIR"] = str(tmp / "cfg")
os.environ["DEWIAR_WORKSPACE"] = str(tmp / "ws")
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import answer_direct as AD  # noqa: E402
from workspace import Workspace  # noqa: E402
e = AD.DirectMixin.__new__(AD.DirectMixin)
e.workspace = Workspace(None)
e.workspace.ensure()
root = Path(os.environ["DEWIAR_WORKSPACE"])
DOC = "Полис ОСАГО № ХХХ 0123456789\nДействует до 14.03.2027\nСтраховая: Ромашка-Страх\n"
f = lambda name, body: {"name": name, "b64": base64.b64encode(body.encode()).decode()}  # noqa: E731

for s in ("запомни это", "Запомни, пожалуйста, этот полис", "сохрани в память", "положи это себе в память", "запиши себе",
          "добавь этот документ в память", "remember this"):
    ok(AD.MEM_ATT_RX.search(s) and not AD.MEM_ATT_NOT.search(s), f"просьба запомнить: «{s}»")
for s in ("прочитай", "что тут", "сохрани в Мои файлы", "переведи", "не запоминай это, просто прочитай"):
    ok(not (AD.MEM_ATT_RX.search(s) and not AD.MEM_ATT_NOT.search(s)), f"не просьба запомнить: «{s}»")

q = e._attach_files("Запомни, пожалуйста, мой полис", [f("полис.txt", DOC)], [])
docs = root / "Память" / "Документы"
ok((docs / "полис.txt").exists(), "файл — в «Память/Документы»")
ok("Программа уже сохранила это в память" in q and "Память/Документы/полис.txt" in q, "модели сказано: уже в памяти")
mem = e.workspace.memory_get("")
ok("В памяти документ «полис.txt» (Память/Документы)" in mem, f"в «Обо мне» — строка о документе: {mem.strip()[-90:]}")
ok(getattr(e, "_mem_att", ()) and time.monotonic() - e._mem_att[0] < 5, "ход знает: «записала» — правда")
import recall  # noqa: E402
R = recall.Recall(lambda: e.workspace.root)
if R is not None:
    hits = R.search("до какого числа действует ОСАГО") if hasattr(R, "search") else []
    ok(any("Ромашка" in str(h) or "полис" in str(h) for h in hits), f"поиск по памяти находит документ по словам из него: {str(hits)[:160]}")

# PDF — рядом его текст .md
try:
    from pypdf import PdfWriter  # noqa: F401
    have_pdf = True
except Exception:  # noqa: BLE001
    have_pdf = False
from PIL import Image, ImageDraw  # noqa: E402
im = Image.new("RGB", (200, 80), "white"); ImageDraw.Draw(im).text((10, 30), "x", fill="black")
import io  # noqa: E402
bb = io.BytesIO(); im.save(bb, "PNG")
e._attach_files("запомни это фото", [{"name": "кот.png", "b64": base64.b64encode(bb.getvalue()).decode()}], [])
ok((docs / "кот.png").exists() and "В памяти фото «кот.png»" in e.workspace.memory_get(""), "фото — тоже в память, строкой «фото»")
e.workspace.memory_attach(docs / "полис.txt", DOC, "полис.txt")
ok(len(list(docs.glob("полис*.txt"))) == 1 and e.workspace.memory_get("").count("«полис.txt»") == 1, "тот же файл второй раз — не копится")

# без просьбы запомнить — как раньше
before = sorted(p.name for p in docs.iterdir())
q = e._attach_files("прочитай", [f("письмо.txt", "Привет")], [])
ok(sorted(p.name for p in docs.iterdir()) == before and "сохранила это в память" not in q, "«прочитай» — только во «Входящие»")
q = e._attach_files("не запоминай это, просто прочитай", [f("черновик.txt", "текст")], [])
ok(not (docs / "черновик.txt").exists(), "«не запоминай» — не запоминаем")

src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok('_ma = getattr(self, "_mem_att", None)' in src and 'called.add("remember")' in src, "ядро: «записала» после сохранения программой — не ложь")
if fails:
    sys.exit(1)
print("ALL OK")
