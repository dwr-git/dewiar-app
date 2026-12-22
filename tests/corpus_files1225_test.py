"""Большой набор «Моих файлов» — уровень 1 «понимание без модели» (план владельца 16.12, п. 4; ворота — цифра не падает).
Открыть папку и файл, что лежит, найти, прочитать — data/files_phrases.json × tools/corpus_files.py. До 1.2.14 всё это решала
модель: угадывала путь, открывала похожее или говорила «не вижу файлов». Дальше — не ниже data/corpus/files.base.json, и
сама команда — на настоящих папках: один подходящий, несколько, ни одного, программа, замок, чтение с содержимым."""
import json, os, re, subprocess, sys, tempfile, time, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


tmp = Path(tempfile.mkdtemp())
subprocess.run([sys.executable, str(ROOT / "tools/corpus_files.py"), "--out", str(tmp / "p.json")], check=True, capture_output=True)
ok((tmp / "p.json").read_text(encoding="utf-8") == (ROOT / "data/corpus/files.json").read_text(encoding="utf-8"),
   "data/corpus/files.json — ровно то, что собирает tools/corpus_files.py из data/files_phrases.json")
r = subprocess.run([sys.executable, str(ROOT / "tools/corpus_files.py"), "--measure", "--json", str(tmp / "m.json")], capture_output=True, text=True, timeout=600)
print(r.stdout[-900:], r.stderr[-500:])
m = json.loads((tmp / "m.json").read_text(encoding="utf-8")) if (tmp / "m.json").exists() else {}
base = json.loads((ROOT / "data/corpus/files.base.json").read_text(encoding="utf-8"))
ok(m.get("n") == base["n"] and m.get("pc", 0) >= base["pc"], f"набор: {m.get('pc')} из {m.get('n')} (ворота — {base['pc']}): {[x['say'] for x in m.get('bad', [])][:3]}")
import file_ask as FA  # noqa: E402
t0 = time.time()
for q in ("открой файл " + "а б " * 40, "что в " * 30, "найди файл " + "в папке " * 20, "прочитай " + "отчёт и " * 20, "где у меня " * 15):
    FA.parse(q)
ok(time.time() - t0 < 1, f"длинное и странное разбирается быстро: {time.time() - t0:.2f} с")

Q = [("Открой файл «Не забыть»", "не забыть"), ("Найди файл «Как создать сайт»", "как создать сайт"), ("Прочитай документ \"Мой план\"", "мой план")]
ok(all((FA.parse(q) or {}).get("name") == w for q, w in Q) and FA.parse("Открой папку «Загрузки»") == {"op": "open", "dir": "downloads", "name": "", "kind": ""}, f"название в кавычках — дословно: {[FA.parse(q) for q, _ in Q]}")
# какой файл: падеж, латиница, слитно, номер — целиком; похожее — не то
F = ["Договор аренды.pdf", "dogovor_postavki.docx", "Смета кухня 2026.xlsx", "счёт 12.pdf", "счёт 125.pdf", "ОтчётДекабрь.docx", "договор.docx", "Кухонный гарнитур.jpg", "IMG_2041.jpg", "аренда.txt"]
N = lambda q: sorted(F[i] for i in FA.rank(q, list(enumerate(F))))     # noqa: E731
RANK = [("договор аренды", ["Договор аренды.pdf"]), ("договора аренды", ["Договор аренды.pdf"]), ("договор поставки", ["dogovor_postavki.docx"]), ("смету кухни", ["Смета кухня 2026.xlsx"]),
        ("счет 12", ["счёт 12.pdf"]), ("счет номер 12", ["счёт 12.pdf"]), ("счет двенадцать", ["счёт 12.pdf"]), ("отчет декабрь", ["ОтчётДекабрь.docx"]), ("отчет за декабрь", ["ОтчётДекабрь.docx"]), ("договор.docx", ["договор.docx"]), ("договор", ["договор.docx"]), ("img 2041", ["IMG_2041.jpg"]),
        ("договор.xlsx", []), ("паспорт", []), ("счет 1", []), ("смета 2025", []), ("ivanov", []), ("аренду", ["Договор аренды.pdf", "аренда.txt"])]
bad = [(q, N(q), w) for q, w in RANK if N(q) != sorted(w)]
ok(not bad, f"файл — по каждому слову названия: {bad}")
# проверяющий 22.12: падежи находят своё; похожее слово и число из даты — не то же самое (не открываем, спрашиваем)
one = lambda q, f: 2 if FA.rank(q, [(0, f)]) else 1 if FA.rank(q, [(0, f)], near=True) else 0     # noqa: E731
CASES = [("с заявлением", "Заявление.docx", 2), ("расписанием", "Расписание.xlsx", 2), ("диплома", "Диплом.pdf", 2), ("списка гостей", "Список гостей.txt", 2), ("рисунком", "Рисунок.png", 2), ("альбома", "Альбом.pdf", 2),
         ("билеты на поезд", "билеты поезд.pdf", 2), ("договор с ивановым", "Договор Иванов.docx", 2), ("презентация по биологии", "Презентация биология.pptx", 2), ("заявления", "заявление отпуск.docx", 2),
         ("план", "planet.jpg", 0), ("тест", "Тесто рецепт.txt", 1), ("форма", "format.txt", 0), ("счет 5", "Счёт 2026-05-12.pdf", 1), ("порт", "portret.jpg", 0), ("порт", "portal.html", 0), ("карта", "karting.jpg", 0), ("банк", "Банка.jpg", 1),
         ("права", "pravila.pdf", 0), ("отчет 1", "Отчёт 2021-10-01.pdf", 1), ("отчет 2026-12-01", "Отчёт 2026-12-01.pdf", 2), ("договор аренды гаража", "Договор аренды.pdf", 1), ("паспорт", "Паспорт скан.txt", 2), ("мой день", "диета.txt", 0), ("отчет", "Отче\u0308т.docx", 2),
         ("договор без ндс", "Договор с НДС.pdf", 1), ("договор без ндс", "Договор без НДС.pdf", 2), ("список а", "Список Б.xlsx", 1), ("список а", "Список А.xlsx", 2), ("глава 1", "Глава 2 часть 1.docx", 1), ("глава 2", "Глава 2 часть 1.docx", 2), ("версия 1", "Версия 1.2.txt", 1),
         ("счет 7", "Счёт 12 от 7 мая.pdf", 1), ("счет 12", "Счёт 12 от 7 мая.pdf", 2), ("справка 2 ндфл", "Справка 3-НДФЛ за 2 года.pdf", 1), ("счет 12 2026", "Счёт 2026-05-12.pdf", 0), ("график", "Графика.png", 1), ("марка", "Марк.jpg", 1), ("рома", "Ром.jpg", 1), ("договор петров", "Договор Петрова.docx", 1),
         ("паспорт", "passport.jpg", 2), ("резюме", "resume.pdf", 2), ("резюме", "rezume.pdf", 2), ("лекция двадцать пять", "Лекция 25.pdf", 2), ("лекция двадцать пять", "Лекция 5 (20).pdf", 1)]
bad = [(q, f, one(q, f), w) for q, f, w in CASES if one(q, f) != w]
ok(not bad, f"падеж — то же слово, похожее — только переспрос: {bad}")

# команда — на настоящих папках
home = tmp / "home"
for d in ("Загрузки", "Документы/Отчёты", "Рабочий стол"):
    (home / d).mkdir(parents=True)
os.environ["HOME"], os.environ["DEWIAR_WORKSPACE_DIR"] = str(home), str(tmp / "ws")
os.environ.pop("DEWIAR_DOWNLOADS", None); os.environ["XDG_CONFIG_HOME"] = str(tmp / "xdg")
import engine_tools as ET  # noqa: E402
import tools_base  # noqa: E402
import tools_pc  # noqa: E402
from answer_direct import DirectMixin  # noqa: E402
from workspace import Workspace  # noqa: E402


class S(dict):
    def get(self, *k, **kw):
        d = self
        for x in k:
            d = dict.get(d, x) if isinstance(d, dict) else None
        return d


ws = Workspace(S()); root = Path(ws.ensure())


def put(p, body="x", age=0):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(body, encoding="utf-8")
    os.utime(p, (time.time() - age, time.time() - age)); return p


put(home / "Загрузки/договор аренды.txt", "Срок аренды — до 5 мая.", 50); put(home / "Загрузки/смета.xlsx", age=90); put(home / "Рабочий стол/смета кухня.xlsx", age=9)
put(home / "Документы/Отчёты/план.docx", age=500); put(home / "Загрузки/setup.exe", age=5); put(home / "Загрузки/.тайна.txt"); put(root / "Память/Обо мне.md", "личное"); put(root / "справка.txt", "Справка 77.")
said, opened, asked = [], [], []
off = set()
tools_base.launch = tools_pc.base.launch = lambda cmd, *a, **k: opened.append(cmd[-1])


class E(ET.ToolsMixin, DirectMixin):
    def __init__(self):
        self.workspace, self.s, self.history = ws, S(privacy={}), []
        self.toolbox = types.SimpleNamespace(policy=lambda n: (n not in off, "ask:" + n in off))

    def emit(self, *a, **k): pass
    def _g(self, t): return t
    def _kids_on(self): return "kids" in off
    def _say_quick(self, t, *a, **k): said.append(t); self.history.append({"role": "assistant", "content": t})
    def ask(self, q, images=None, via=None, **k): asked.append(q)


e = E(); do = e._file_cmd
ok(do("Открой папку Загрузки") and opened[-1] == str(home / "Загрузки") and said[-1] == "Открываю папку «Загрузки».", f"папка открыта: {opened[-1:]} {said[-1:]}")
ok(do("Открой мои файлы") and opened[-1] == str(root) and "Мои файлы" in said[-1], f"«мои файлы» — папка ассистента: {said[-1:]}")
ok(do("Открой папку отчёты") and opened[-1].endswith("Документы/Отчёты"), f"своя папка — по имени: {opened[-1:]}")
ok(do("Открой файл договор аренды") and opened[-1].endswith("договор аренды.txt") and "Загрузках" in said[-1], f"файл открыт и сказано, откуда: {said[-1:]}")
ok(do("Открой файл смета") and opened[-1].endswith("Загрузки/смета.xlsx"), f"точное имя сильнее похожего: {opened[-1:]}")
ok(do("Открой файл кухня в экселе") and opened[-1].endswith("смета кухня.xlsx"), "по одному слову и виду")
put(home / "Документы/отчёт май.txt", age=30); put(home / "Документы/отчёт июнь.txt", age=20); n = len(opened)
ok(do("Открой файл отчёт") and len(opened) == n and "1) «отчёт июнь.txt»" in said[-1] and said[-1].endswith("Какой открыть?"), f"подходят два — называет, не открывает: {said[-1:]}")
ok(do("Второй") and opened[-1].endswith("отчёт май.txt"), f"«второй» — открыт он: {opened[-1:]}")
ok(not do("Второй") and not do("Да, открой"), "второй раз — вопрос уже закрыт")
n = len(opened)
ok(not do("Открой файл setup") and not do("Открой setup.exe") and len(opened) == n, "программу по имени не запускает — решает модель")
bad = [x for x in ("a.msc", "a.cpl", "a.pif", "a.chm", "a.xll", "a.jnlp", "a.settingcontent-ms", "a.iso", "a.inf") if Path(x).suffix not in FA.RUN]
ok(not bad, f"и прочие опасные виды — тоже: {bad}")
ok(do("Открой паспорт.pdf") and "не нашёл" in said[-1] and "Загрузках" in said[-1] and len(opened) == n, f"нет такого — честно, где искала: {said[-1:]}")
put(home / "Загрузки/Тесто рецепт.txt", "мука", 60)
ok(do("Открой файл тест") and len(opened) == n and said[-1] == "Точно такого — «тест» — нет. Похоже: «Тесто рецепт.txt» в «Загрузках». Открыть?", f"похожее не открывает — спрашивает: {said[-1:]}")
ok(do("да") and opened[-1].endswith("Тесто рецепт.txt"), "«да» — открыла")
ok(do("Открой файл договор аренды в ворде") and said[-1].startswith("Точно такого") and "договор аренды.txt" in said[-1], f"вид не совпал — называет, что есть: {said[-1:]}")
ok(not [x for x in ("Прочитай документ громче", "Прочитай документ пункт 5", "Перескажи документ простыми словами", "Прочитай файл заново", "Открой файл через час", "Где документ оформляют?", "Покажи документ маме", "Перескажи документ тезисно") if do(x)], "разговор о документе — решает модель, а не «файла нет»")
do("Найди файл договор аренды"); n = len(opened)
ok(not do("удали его") and len(opened) == n, "«удали его» не открывает"); do("Открой файл отчёт")
ok(not do("удали второй") and len(opened) == n, "и «удали второй» — тоже")
put(home / "Загрузки/новое.txt", age=1)
ok(do("Открой последний скачанный файл") and opened[-1].endswith("новое.txt"), f"последний скачанный — файл, а не папка: {opened[-1:]}"); (home / "Загрузки/новое.txt").unlink()
ok(not do("Открой таблицу умножения") and not do("Открой архив новостей в загрузках"), "может, и не про файл — решает модель")
ok(do("Что в загрузках?") and "4 файла" in said[-1] and "setup.exe" in said[-1] and "тайна" not in said[-1], f"что лежит — без скрытых: {said[-1:]}")
ok(do("Какие папки в документах?") and said[-1] == "В «Документах» 1 папка: «Отчёты».", f"папки — папками: {said[-1:]}")
put(home / "Загрузки/старое.txt", age=9 * 86400)
ok(do("Что я сегодня скачал?") and said[-1].startswith("Сегодня в «Загрузках»: ") and "старое" not in said[-1], f"сегодняшнее: {said[-1:]}")
ok(do("Что в моих файлах?") and "справка" in said[-1] and "Обо мне" not in said[-1] and "README" not in said[-1], f"личное и служебное — не в списке: {said[-1:]}")
ok(do("Найди файл «Обо мне»") and "не нашёл" in said[-1], f"и не находится поиском: {said[-1:]}")
ok(do("Покажи последние файлы") and said[-1].startswith("Последние файлы: "), f"последние — из всех папок: {said[-1:]}")
ok(do("Где лежит файл план?") and "«план.docx» — в «Документах»" in said[-1], f"нашла: {said[-1:]}")
ok(do("Открой его") and opened[-1].endswith("план.docx"), f"«открой его» — то, что нашла: {opened[-1:]}")
do("Где лежит файл план?"); e.history.append({"role": "assistant", "content": "Нашла рецепт борща. Открыть?"}); n = len(opened)
ok(not do("Да, открой") and len(opened) == n, "между ними был другой разговор — старый файл не открывает")
ok(do("Найди файл справка и открой его") and opened[-1].endswith("справка.txt"), "«найди… и открой» — одно дело")
ok(do("Прочитай файл договор аренды и скажи, какой срок") and "до 5 мая" in asked[-1] and asked[-1].startswith("Прочитай файл договор аренды и скажи, какой срок\n\nВложения:"), f"прочитано — с содержимым, вопрос цел: {asked[-1:]}")
inbox = root / "Входящие"
ok(not list(inbox.glob("договор*")) and do("Открой файл договор аренды") and opened[-1] == str(home / "Загрузки/договор аренды.txt"), "читает на месте: копии нет, открывается оригинал")
n = len(opened)
ok(do("Открой документ справку") and len(opened) == n and said[-1].startswith("Нашёл: «справка.txt»") and said[-1].endswith("Открыть?") and do("да") and opened[-1].endswith("справка.txt"),
   f"«документ справку / Кате» — какой или кому, неясно: назвать и спросить: {said[-2:]}")
n = len(opened)
ok(not do("Найди в документах слово аренда") and not do("Найди в документах сроки") and len(opened) == n, "«найди в документах слово…» — внутри документов ищет модель, а не «файла нет»")
ok(do("Прочитай справка.txt") and "Справка 77" in asked[-1] and not list(inbox.glob("справка*")), "свой файл — на месте, без копии")
put(home / "Загрузки/отпуск.mp4"); k = len(asked)
ok(not do("Прочитай файл отпуск") and not do("Прочитай файл setup") and len(asked) == k and not list(inbox.glob("отпуск*")), "видео и программу не читает и не копирует")
put(home / "Загрузки/скан.pdf", "%PDF-1.4 пусто"); k = len(asked)
ok(do("Прочитай скан.pdf") and len(asked) == k and "Не смог прочитать" in said[-1] and "Error" not in said[-1], f"не читается — так и сказано, без выдумки: {said[-1:]}")
d = home / "Документы"
for x in range(10):
    d = d / f"у{x}"
put(d / "глубокий клад.txt")
ok(not do("Открой файл глубокий клад"), "глубже, чем искали, — не говорит «нет», решает модель")
import shutil  # noqa: E402
shutil.rmtree(home / "Документы/у0")
# второй круг проверки (22.12): любое расширение, признак — не название, почта, другой диск, «не пустили», установщики
for f in ("песня.mp3", "лекция.mp4", "backup.sql", "чертёж дома.dwg", "журнал.log", "схема.xyz"):
    put(home / "Документы/разное" / f, age=700)
bad = []
for q, w in (("Найди файл песня.mp3", "песня.mp3"), ("Открой файл лекция.mp4", "лекция.mp4"), ("Найди файл backup.sql", "backup.sql"), ("Найди файл чертёж дома.dwg", "чертёж дома.dwg"),
             ("Найди файл журнал.log", "журнал.log"), ("Найди файл схема.xyz", "схема.xyz")):
    if not (do(q) and w in said[-1] and "Точно такого" not in said[-1]):
        bad.append((q, said[-1:]))
ok(not bad, f"точное имя — с любым расширением: {bad}")
put(home / "Документы/Большие расходы.xlsx", age=800); put(home / "Документы/Ошибки ЕГЭ.docx", age=800); n, k = len(opened), len(said)
bad = [q for q in ("Найди дубликаты в загрузках", "Найди большие файлы на компьютере", "Найди пустые файлы в загрузках", "Найди старые файлы на рабочем столе", "Найди самый большой файл в загрузках",
                   "Найди лишнее в загрузках", "Найди мусор в загрузках", "Есть ли в документах ошибки", "Что во входящих?", "Что нового во входящих?", "Найди счёт во входящих",
                   "Открой Dewiar", "Открой Девиар", "Найди файл план на диске D", "Найди файл план на другом компьютере", "Открой файл план в блокноте", "Открой файл план в браузере",
                   "Прочитай файл план по-английски", "Найди слово договор в загрузках", "Где файл то",
                   # третий круг: признак — любое прилагательное о файлах во множественном числе, «самое большое», «два одинаковых», расширение
                   "Найди огромные файлы в загрузках", "Найди мелкие файлы в загрузках", "Найди вчерашние файлы в загрузках", "Найди подозрительные файлы в загрузках", "Найди размытые фотографии в загрузках",
                   "Найди длинные видео в загрузках", "Найди клоны фотографий в загрузках", "Найди самое большое видео в загрузках", "Найди два одинаковых файла в загрузках", "Найди файл с расширением dwg",
                   "Найди файлы .dwg в документах") if do(q)]
ok(not bad and len(opened) == n and len(said) == k, f"признак, почта, другое место, слово внутри, сама программа — решает модель: {bad}")
put(home / "Загрузки/важное.txt"); put(home / "Загрузки/копия.txt"); put(home / "Загрузки/текст песни.txt"); n = len(opened)
ok(do("Открой файл важное") and do("Открой файл копия") and len(opened) == n + 2 and do("Прочитай текст песни.txt"), f"названо прямо — открывает и читает сразу: {said[-2:]}")
for f in ("важное.txt", "копия.txt", "текст песни.txt"):
    (home / "Загрузки" / f).unlink()
ok(do("Найди файл большие расходы") and "Большие расходы.xlsx" in said[-1] and do("Что в папке входящие?") and do("Открой папку Dewiar"), "а названный файл и папка — по-прежнему сразу")
put(home / "Загрузки/установка.msix", age=5); put(home / "Загрузки/install", age=5); n = len(opened)
ok(not do("Открой файл установка") and not do("Открой файл install") and len(opened) == n, "установщик и файл без расширения (может быть сценарием) сами не открываются")
(home / "Загрузки/установка.msix").unlink(); (home / "Загрузки/install").unlink()
other = tmp / "другой диск"; other.mkdir(); (home / "Документы/Проекты").symlink_to(other)
ok(not do("Найди файл диплом"), "внутрь ссылки на другой диск не ходили — не говорит «не нашёл»"); (home / "Документы/Проекты").unlink()
real_scan = os.scandir
def shut(d):
    if str(d) == str(home / "Загрузки"): raise PermissionError(13, "нет доступа")
    return real_scan(d)
os.scandir = shut
ok(not do("Что в загрузках?") and not do("Найди файл диплом"), "в папку не пустили — ни «пусто», ни «не нашёл»"); os.scandir = real_scan
big = home / "Документы/много"; big.mkdir()
for x in range(8000):
    (big / f"скан {x} от поставщика № {x * 7}.jpg").touch()
t0 = time.process_time(); do("Найди файл квитанция"); t1 = time.process_time() - t0
t0 = time.process_time(); do("Покажи последние файлы"); t2 = time.process_time() - t0
ok(t2 < 2.5, f"и «последние файлы» — тоже: {t2:.1f} с")
ok(t1 < 2.5, f"восемь тысяч файлов — без долгого молчания: {t1:.1f} с"); shutil.rmtree(big); shutil.rmtree(home / "Документы/разное")
off.update({"read_file", "open_path"}); ok(not do("Что в загрузках?") and not do("Найди файл справка"), "умения с файлами выключены — и имён не называет"); off.clear()
put(home / "Загрузки/Раздел 3.txt"); e._att_at = time.monotonic(); k = len(asked)
ok(not do("Прочитай документ раздел 3") and len(asked) == k, "прислали файл — «раздел 3» его часть, а не файл с диска"); e._att_at = -1e9; (home / "Загрузки/Раздел 3.txt").unlink()
for f in ("Большие расходы.xlsx", "Ошибки ЕГЭ.docx"):
    (home / "Документы" / f).unlink()
e._att_at = time.monotonic()
ok(not do("Что в документах?") and do("Что в папке Документы?"), "прислали файлы — «что в документах?» о них, а папка — по слову «папка»")
e._att_at = -1e9
# папка ассистента внутри «Документов» (так на Windows): личное не видно и оттуда
os.environ["DEWIAR_WORKSPACE_DIR"] = str(home / "Документы/Dewiar")
ws2 = Workspace(S()); r2 = Path(ws2.ensure()); put(r2 / "Память/Документы/паспорт скан.txt", "4510"); put(r2 / "Дневник/2026-12-21.md", "секрет"); put(r2 / "Память/Обо мне.md", "личное"); e.workspace = ws2
do("Покажи последние файлы"); a = said[-1]; k = len(asked)
ok("2026-12-21" not in a and "Обо мне" not in a and "паспорт" not in a and do("Найди файл «Обо мне»") and "не нашёл" in said[-1] and do("Прочитай файл паспорт скан") and len(asked) == k and "паспорт скан.txt" not in said[-1],
   f"«Память» и «Дневник» не видны, где бы папка ни лежала: {a} {said[-1:]}")
e.workspace = ws
do("Найди файл договор аренды"); e.s = S(privacy={"files": "folder"}); n = len(opened)
ok(not do("открой") and len(opened) == n, "замок включили после поиска — «открой» его не обходит")
ok(not do("Открой папку Загрузки") and do("Найди файл договор поставки") and "Загрузках" not in said[-1] and len(opened) == n, f"замок «только папка Dewiar» — в другие папки не ходит: {said[-1:]}")
e.s = S(privacy={})
off.add("open_path"); ok(not do("Открой папку Загрузки") and len(opened) == n, "действие «Открыть» выключено — не открывает"); off.clear()
off.add("ask:open_path"); ok(not do("Открой папку Загрузки") and len(opened) == n, "стоит «спрашивать» — без вопроса не открывает"); off.clear()
off.add("ask:read_file"); k = len(asked); ok(not do("Прочитай справка.txt") and len(asked) == k, "и не читает"); off.clear()
off.add("kids"); ok(not do("Открой папку Загрузки"), "детский режим — не открывает"); off.clear()
ok(not do("Открой файл договор аренды", via={"done": None}), "из мессенджера на компьютере ничего не открывает")
ea = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok('[+ вложения: ' in ea and 'log.info("❓ %s", redact(text))' not in ea, "содержимое файлов в журнал не пишется — только вопрос и имена")
src = (ROOT / "core/commands_talk.py").read_text(encoding="utf-8")
ok("local=" not in src and "local=" not in (ROOT / "core/engine_remote.py").read_text(encoding="utf-8"), "путь к файлу — только из самой программы, не из окон и не с других устройств")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
