"""№1629 (30.12). Человек подключил в «Моих файлах» папку с диска D, а Лира «не может открыть из подпапок документы»: файл по имени она искала только в
«Документах», «Загрузках» и на рабочем столе, сервер файлов (MCP) пускал только в домашнюю папку, а «12.26» распознавание писало как «126».
Теперь подключённая папка — такое же место: команда без модели, действие «Файлы» (list, read, find, replace) и сервер файлов."""
import json, os, sys, tempfile, time, types, zipfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


tmp = Path(tempfile.mkdtemp()).resolve()
home, disk = tmp / "home", tmp / "disk_d"
for k in ("CONFIG", "STATE", "DATA", "CACHE"):
    os.environ[f"XDG_{k}_HOME"] = str(tmp / k)
os.environ["HOME"], os.environ["DEWIAR_WORKSPACE_DIR"] = str(home), str(tmp / "ws")
IP = disk / "Документы" / "ИП"
A = IP / "Work" / "Документы для ИП Ушаков" / "Акт и приложение"
for d in ("Загрузки", "Документы", "Рабочий стол"):
    (home / d).mkdir(parents=True)
for d in ("11_2026", "12_2026"):
    (A / d).mkdir(parents=True)


def docx(p, text):
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr("_rels/.rels", '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr("word/document.xml", f'<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>')


docx(A / "12_2026" / "Акт приёма-передачи.docx", "Акт от 30.11.2026, исполнитель Ушаков")
docx(A / "12_2026" / "Приложение.docx", "Приложение за ноябрь")
docx(A / "11_2026" / "Акт приёма-передачи.docx", "Акт от 31.10.2026")
import file_ask as FA  # noqa: E402

# ---- имя: месяц и год, склеенное распознаванием число, название по пути
one = lambda q, f: 2 if FA.rank(q, [(0, f)]) else 1 if FA.rank(q, [(0, f)], near=True) else 0     # noqa: E731
CASES = [("12.26", "12_2026", 2), ("12 26", "12_2026", 2), ("12_2026", "12.26", 2), ("акт 12.26", "Акты 12-2026.docx", 1), ("12 чёрточка снизу 26", "12_2026", 2),
         ("126", "12_2026", 1), ("126", "11_2026", 0), ("1226", "12_2026", 1), ("12.26", "11_2026", 0), ("12.26", "12.05.2026.pdf", 0), ("12.26", "2026-12-26.pdf", 0),
         ("счет 126", "Счёт 126.pdf", 2), ("договор 12.26", "12.26", 0), ("отчет 5.26", "Отчёт 05_2026.xlsx", 2)]
bad = [(q, f, one(q, f), w) for q, f, w in CASES if one(q, f) != w]
ok(not bad, f"месяц и год в названии: {bad}")
pool = [(str(A / d), d, 0, "") for d in ("11_2026", "12_2026")]
ok([x[1] for x in FA.choose("акты приложения 12.26", "", pool, near=True)] == ["12_2026"] and [x[1] for x in FA.choose("акты приложения 126", "", pool, near=True)] == ["12_2026"],
   "«Акты приложения 12.26» — папка «12_2026» внутри «Акт и приложение»")
ok([FA.drive(t)[0] for t in ("найди папку акты на диске Д", "Найди на диске D файл смета", "это на диске Ц", "найди на диске сметы", "запиши на диск", "посмотри на диске С:", "найди файл смета на диске с договорами", "на диске и в облаке", "найди на диске «Е» фото")] == ["D", "D", "C", "", "", "C", "", "", "E"],
   "«на диске Д» — буква диска")

# ---- команда без модели
WS = types.SimpleNamespace(ensure=lambda: tmp / "ws", root=tmp / "ws")
(tmp / "ws" / "Память").mkdir(parents=True)
import acts_files  # noqa: E402


class E(acts_files.FilesQuickMixin):
    def __init__(self, own, lock=False):
        self.s = {"knowledge": {"folders": own}, "privacy": {"files": "folder" if lock else "all"}}
        self.s = type("S", (dict,), {"get": lambda s, *k: (dict.get(s, k[0]) or {}).get(k[1]) if len(k) == 2 and isinstance(k[1], str) else dict.get(s, *k)})(self.s)
        self.workspace, self.said, self.opened, self.history = WS, [], [], []
        self.toolbox = types.SimpleNamespace(policy=lambda n: (True, False))
    _kids_on = lambda self: False                          # noqa: E731
    _g = lambda self, t: t                                 # noqa: E731
    def emit(self, *a, **k): pass
    def _say_quick(self, msg, *a, **k): self.said.append(msg)
    def _file_open(self, path, *a, **k): self.opened.append(Path(path)); return True


e = E([str(IP)])
ok(e._file_cmd("Найди папку 12.26") and "12_2026" in e.said[-1] and "«ИП»" in e.said[-1], f"найди папку: {e.said}")
ok(e._file_cmd("Открой папку 12.26") and e.opened == [A / "12_2026"], f"открой папку: {e.opened}")
ok(e._file_cmd("Найди папку акты приложения 126") and "12_2026" in e.said[-1], f"склеенное число — переспросили: {e.said[-1:]}")
ok(e._file_cmd("Что в папке 12.26?") and "Приложение.docx" in e.said[-1] and "2 файла" in e.said[-1], f"что в папке: {e.said[-1:]}")
ok(e._file_cmd("Что лежит в папке ИП?") and "«ИП»" in e.said[-1], f"сама подключённая папка: {e.said[-1:]}")
ok(e._file_cmd("Найди папку ИП") and "«ИП»" in e.said[-1], f"подключённая папка — по своему имени: {e.said[-1:]}")
ok(not E([str(IP)], lock=True)._file_cmd("Открой папку 12.26") and not E([])._file_cmd("Что в папке 12.26?"), "замок «только папка Dewiar» и неподключённая папка — туда не смотрим")
e._drive_root = lambda d: disk if d == "D" else None
ok(e._file_cmd("Найди папку 11.26 на диске Д") and "11_2026" in e.said[-1], f"названный диск: {e.said[-1:]}")
ok(not e._file_cmd("Найди папку 11.26 на диске Е"), "такого диска нет — отвечает модель")

# ---- действие модели
import domains as D, tools, tools_docs as T  # noqa: E401,E402
import workspace  # noqa: E402
from tools import ToolError  # noqa: E402
ws = workspace.Workspace(types.SimpleNamespace(get=lambda *a, **k: None)) if False else None
ctx = {"engine": types.SimpleNamespace(s={"knowledge": {"folders": [str(IP)]}, "privacy": {}})}
T._ws = lambda c: types.SimpleNamespace(ensure=lambda: tmp / "ws", root=tmp / "ws", safe=lambda r: tmp / "ws" / r, read=lambda *a, **k: (_ for _ in ()).throw(ToolError("нет такого файла")))
ok(D.lower_call({"name": "files", "args": {"op": "list", "path": "12.26"}})["name"] == "files_list" if hasattr(D, "lower_call") else "list" in D.LOWER["files"], "files op list → files_list")
o = T.t_files_list({"path": "12.26"}, ctx)
ok(str(A / "12_2026" / "Приложение.docx") in o and "файлов 2" in o, f"папка по имени — полные пути: {o[:200]}")
ok(str(A / "12_2026") in T.t_files_list({"text": "акты приложения 126"}, ctx), "неточное имя — похожее, с пометкой")
ok("файлов 2" in T.t_files_list({"path": str(A / "12_2026")}, ctx) and "Подключить папку" in T.t_files_list({"path": "Бюджет"}, ctx), "полный путь; не нашла — говорит, как подключить")
for bad_ in (str(tmp / "ws" / "Память"), str(home / ".ssh")):
    Path(bad_).mkdir(parents=True, exist_ok=True)
    try:
        T.t_files_list({"path": bad_}, ctx); ok(False, f"служебная папка показана: {bad_}")
    except ToolError:
        ok(True, f"служебную не показываем: {Path(bad_).name}")
r = T.t_read_file({"path": str(A / "12_2026" / "Приложение.docx")}, ctx)
ok("Приложение за ноябрь" in r, f"читает по пути из подпапки: {r[:60]}")
ok("Приложение за ноябрь" in T.t_read_file({"path": "Приложение.docx"}, ctx) and "Приложение за ноябрь" in T.t_read_file({"path": "ИП/Work/Документы для ИП Ушаков/Акт и приложение/12_2026/Приложение.docx"}, ctx),
   "и по имени, и по пути от подключённой папки")
ok("Ушаков" in T.t_doc_find({"path": "Акт приёма-передачи.docx", "text": "Ушаков"}, {**ctx}) if (os.utime(A / "12_2026" / "Акт приёма-передачи.docx"), True)[1] else False, "ищет в документе из подпапки")
r = T.t_doc_replace({"path": str(A / "12_2026" / "Приложение.docx"), "replacements": [{"find": "ноябрь", "replace": "декабрь"}]}, ctx)
ok("декабрь" in r and any("исправлено" in x.name for x in (A / "12_2026").iterdir()), f"правит документ в подпапке, оригинал цел: {r[:120]}")
for d_ in ("Library/Книги", "Windows", "Чужое"):
    (IP / d_ if d_ != "Чужое" else disk / d_).mkdir(parents=True)
ok(all("пусто" in T.t_files_list({"path": str(IP / d_)}, ctx) for d_ in ("Library/Книги", "Windows")), "«Library» и «Windows» внутри своей папки — не служебные")
for d_ in ("/etc", str(disk / "Чужое")):
    try:
        T.t_files_list({"path": d_}, ctx); ok(False, f"показала чужую папку {d_}")
    except ToolError as x:
        ok("Подключить папку" in str(x), f"неподключённая папка — как подключить: {Path(d_).name}")
docx(home / ".ssh" / "id.docx", "x"); (IP / "ключи").symlink_to(home / ".ssh"); (IP / "снаружи").symlink_to(disk / "Чужое"); (disk / "Чужое" / "секрет.txt").touch()
ok(all("id.docx" not in T.t_files_list({"path": q}, ctx) and "секрет" not in T.t_files_list({"path": q}, ctx) for q in ("ключи", "снаружи")) and not e._file_cmd("Что в папке снаружи?"),
   "папка-ссылка наружу — и по имени не открывается")
big = IP / "Большая"; big.mkdir()
for i in range(5000):
    (big / f"Акт {i} 12_2026.txt").touch()
t0 = time.time(); o = T.t_files_list({"path": str(big), "text": "акт 4711"}, ctx)
ok("Акт 4711" in o and time.time() - t0 < 5, f"5000 файлов — быстро: {time.time() - t0:.1f} с")
import shutil; shutil.rmtree(big)  # noqa: E401,E702
lk = {"engine": types.SimpleNamespace(s={"knowledge": {"folders": [str(IP)]}, "privacy": {"files": "folder"}})}
try:
    T.t_files_list({"path": str(A)}, lk); ok(False, "замок не сработал")
except ToolError as x:
    ok("замок" in str(x), "замок «только папка Dewiar» — папку не показывает")

# ---- сервер файлов (MCP)
import mcp  # noqa: E402
got = {}
mcp.MCPManager._connect = lambda self, srv: got.update({srv.name: srv.cfg})
S = {"mcp": {"servers": {"files": {"command": "npx", "args": ["-y", "@modelcontextprotocol/server-filesystem", "~"]}, "memory": {"command": "npx", "args": ["-y", "server-memory"]}}}, "knowledge": {"folders": [str(IP), "/нет/такой"]}}
m = mcp.MCPManager(types.SimpleNamespace(get=lambda *k: (S.get(k[0]) or {}).get(k[1]) if len(k) == 2 else S.get(k[0])))
m.reconcile(); time.sleep(0.3)
ok(got["files"]["args"][-2:] == ["~", str(IP)] and got["memory"]["args"] == ["-y", "server-memory"] and S["mcp"]["servers"]["files"]["args"][-1] == "~", f"сервер файлов видит подключённую папку, настройки те же: {got['files']['args']}")
S["privacy"] = {"files": "folder"}; m.reconcile(); time.sleep(0.3)
ok(str(IP) not in got["files"]["args"] and "~" not in got["files"]["args"] and len(got["files"]["args"]) == 3, f"под замком — только папка Dewiar: {got['files']['args']}")

# ---- страница настроек: Infinity
import bridge  # noqa: E402
ok(json.loads(bridge.page_json({"cross": [float("inf"), 0.2, float("nan")]})) == {"cross": [None, 0.2, None]}, "числа Infinity и NaN страницу не роняют")
print("ИТОГ:", "всё прошло" if not fails else f"{len(fails)} ошибок")
sys.exit(1 if fails else 0)
