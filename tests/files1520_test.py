"""1.5.2, отчёты 31.12: №1635 («в поиск папок и файлов не умеет»: «видишь папку ИП?» — действия «Файлы» в ходе не было вовсе, зато 62 действия подключённых
программ; содержимое папки выдумано — Telegram.exe, Steam.exe), №1637 (бриф «Радара» оборван: «…переходят в ре»), №1638 («с руками» обновилась на обычную),
голос сервера молчал 58 секунд."""
import os, re, subprocess, sys, tempfile, time, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
TMP = Path(tempfile.mkdtemp()); os.environ["HOME"] = str(TMP / "home"); (TMP / "home").mkdir()
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import domains, mcp, tools  # noqa: E402


class S(dict):
    def get(self, k, *a):
        v = dict.get(self, k)
        if a and isinstance(a[0], str):
            return (v or {}).get(a[0], a[1] if len(a) > 1 else None)
        return v if v is not None else (a[0] if a else None)


def box(servers=None, st=None):
    s = S(st or {"tools": {}, "privacy": {}})
    m = None
    if servers:
        m = mcp.MCPManager.__new__(mcp.MCPManager)
        import threading
        m.lock, m.s = threading.RLock(), s
        m.servers = {n: types.SimpleNamespace(name=n, status="ok", cfg=c, tools=[{"name": t, "description": t, "inputSchema": {"type": "object", "properties": {}}} for t in ts])
                     for n, (c, ts) in servers.items()}
    b = tools.Toolbox(s, None)
    b.mcp = m
    return b


def names(b, q, **k):
    return [x["name"] for x in domains.big_swap(b.specs(q, **k), b.s.get)]


# --- «Файлы» — в каждом ходе о папках и файлах, и ещё 20 минут
TALK = ["Видишь подключённую папку «Договоры»?", "Там в папке есть подпапка 126, посмотри", "Я не помню путь, папка называется 12, чёрточка снизу, 2026", "Там два файла docx, поправь сумму",
        "Найди там приложения под папка 126", "документы где-то вот там", "что лежит на рабочем столе", "найди смету на диске Д", "открой эксель с платежами", "какие файлы изменились сегодня",
        "посмотри в каталоге проектов", "скинь пдф на флешку", "в директории отчёты что нового", "что лежит в загрузках", "посмотри, что у меня в D:\\Work\\ИП", "прочитай readme.md из проекта", "прочитай C:\\Users\\me\\notes.txt", "найди договор с Ивановым на компьютере", "open the folder Work", "распечатай акт", "какие у меня подпапки в ИП"]
bad = [q for q in TALK if "files" not in names(box(), q)]
ok(not bad, f"речь о папках и файлах — «Файлы» у модели есть ({len(TALK)} фраз) {bad}")
REST = ["какая погода завтра", "напомни в семь вынести мусор", "расскажи про папу римского", "поставь будильник", "как профайлер работает", "мой папа приедет завтра", "сделай погромче", "что такое документальное кино"]
bad = [q for q in REST if "files" in names(box(), q)]
ok(not bad, f"о другом — лишнего действия нет {bad}")
b = box(); names(b, "видишь папку ИП?")
ok("files" in names(b, "она на диске, там ещё одна внутри"), "следующая фраза без слова «папка» — «Файлы» остаются")
b._files_at = time.time() - 30 * 60
ok("files" not in names(b, "какая погода завтра"), "через полчаса — уходят")

# --- подключённые программы не заслоняют своё
FS = ["read_file", "read_text_file", "read_multiple_files", "read_media_file", "list_directory", "directory_tree", "search_files", "get_file_info", "list_allowed_directories", "write_file", "move_file", "create_directory", "edit_file"]
SRV = {"files": ({"args": ["-y", "@modelcontextprotocol/server-filesystem", "~/"]}, FS), "notion": ({}, [f"API-page-{i}" for i in range(24)]), "memory": ({}, [f"graph_{i}" for i in range(9)]),
       "Фото": ({"plugin": "photo"}, [f"photo_{i}" for i in range(10)]), "часы": ({}, ["now"])}
b = box(SRV); n = names(b, "видишь папку ИП?")
ok("files" in n and not [x for x in n if x.startswith("mcp_files") and re.search("read_file|multiple|media|list_|search|tree|info", x)] and [x for x in n if "read_text_file" in x], "список и поиск сервера файлов не дублируют «Файлы»")
ok([x for x in n if "move_file" in x] and [x for x in n if "write_file" in x], "перенос и запись сервера файлов остались")
ok(not [x for x in n if "notion" in x or "memory" in x] and [x for x in n if "photo" in x] and [x for x in n if x.endswith("_now")], f"действий {len(n)} вместо {len(names(box(), 'видишь папку ИП?')) + 57}: большие серверы ждут, плагины и мелкие — на виду (№507)")
ok(len([x for x in names(box(SRV), "какая погода завтра") if x.startswith("mcp_files")]) == len(FS), "«Файлов» в ходе нет — сервер файлов весь на виду: читать и искать есть чем")
more = next(x for x in b.specs("видишь папку ИП?") if x["name"] == "more_tools")
ok("mcp_notion" in str(more) and "«notion»" in str(more), "о спрятанном сервере модель знает и может попросить")
ok(all([x for x in names(box(SRV), q) if "notion" in x] for q in ("создай страницу в Notion", "запиши в ноушен", "что у меня в ноушене")), "назвали сервер — его действия сразу есть")
ok([x for x in names(box(SRV), "привет", keep=["mcp_notion"]) if "notion" in x], "попросила группу — получила")
b._used["mcp_memory"] = time.time()
ok([x for x in names(b, "а ещё?") if "memory" in x], "пользовались — остаётся на 20 минут")
b = box({"notion": SRV["notion"][:1] + (["a_page", "b_page", "c", "d", "e", "f"],)})
ok(len([x for x in names(b, "какая погода") if "notion" in x]) == 6, "подключено мало — всё на виду, как было")
ok(len([x for x in box(SRV).specs(None) if x["name"].startswith("mcp_")]) >= 40, "большая задача получает всё")

# --- папка по словам и по неверному пути
import tools_docs as TD  # noqa: E402
ip, ws = TMP / "Документы" / "Фирма", TMP / "ws"; ws.mkdir()
for d in ("Work/Акты_и_приложения/12_2026", "Work/Акты_и_приложения/11_2026", "Платежки"):
    (ip / d).mkdir(parents=True)
for f in ("12_2026/Акт_приема_12_26.docx", "12_2026/Приложение_12_26.docx", "11_2026/Акт_приема_11_26.docx"):
    (ip / "Work/Акты_и_приложения" / f).write_text("x")
secret = TMP / "Чужое" / "12_2026"; secret.mkdir(parents=True); (secret / "тайна.docx").write_text("x")


def ls(st=None, **a):
    eng = types.SimpleNamespace(s=S(st or {"knowledge": {"folders": [str(ip)]}, "privacy": {}}))
    try:
        return TD.t_files_list(a, {"engine": eng, "workspace": types.SimpleNamespace(ensure=lambda: str(ws), root=ws, safe=lambda p: ws / p)})
    except tools.ToolError as e:
        return "НЕТ " + str(e)


for a in ("12_2026", "12 чёрточка снизу 2026", "12 2026", str(ip / "Акт и Приложение" / "12_2026"), "Фирма/Акт и приложения/12_2026", "D:\\Документы\\Фирма\\Акт и Приложение\\12_2026"):
    r = ls(path=a)
    ok("Приложение_12_26.docx" in r and "11_26" not in r and "тайна" not in r, f"папка «{a.replace(str(TMP), '')}» найдена: {r.replace(str(TMP), '')[:90]!r}")
ok(ls(path="D:\\Нет\\Такой").startswith("НЕТ"), "чего нет — того нет")
srv = {"mcp": {"servers": {"files": {"args": ["-y", "@modelcontextprotocol/server-filesystem", "~/", str(ip)]}}}, "privacy": {}}
ok("Приложение_12_26.docx" in ls(srv, path="12_2026"), "папка, разрешённая серверу файлов, видна и «Файлам»")
ok("Приложение" not in ls(dict(srv, privacy={"files": "folder"}), path="12_2026"), "замок «только папка Dewiar» — закрыта")

# --- содержимое папки не выдумываем
from quality import folder_claim, looked_claim  # noqa: E402
LIE = ["В папке «D:\\Документы\\126» я нашла следующие приложения:\n- Telegram.exe\n- Steam.exe", "Вижу в папке два файла: Акт.docx и Приложение.docx.", "Да, вижу папку «ИП», там лежат договоры.",
       "Нашла: отчёт.xlsx и смета.pdf", "В каталоге лежат фотографии: IMG_1.jpg, IMG_2.jpg", "Папка пустая."]
FINE = ["Чтобы подключить папку, откройте «Мои файлы».", "Какую папку посмотреть?", "Если в папке есть файл setup.exe, запустите его.", "Вы хотите, чтобы я нашла папку с договорами?", "Создай файл main.py и положи рядом data.json.",
        "Обычно в папке «Загрузки» лежат скачанные файлы.", "Хорошо, сохраню в папку «Заметки».", "Python-проект обычно содержит main.py и utils.py"]
ASK = "Найди там приложения, под папка 126"
ok(all(map(folder_claim, LIE)) and all(looked_claim(x, set(), "", ASK) for x in LIE), f"выдуманное содержимое замечаем {[x[:30] for x in LIE if not folder_claim(x)]}")
ok(not any(map(folder_claim, FINE)), f"советы и вопросы не трогаем {[x for x in FINE if folder_claim(x)]}")
ok(not folder_claim("Нашла: Акт.docx и Б.docx", "там Акт.docx и Б.docx"), "имена, которые назвал сам человек, — не выдумка")
from quality import asks_folder  # noqa: E402
MINE = ["видишь подключённую папку ИП?", "Найди там приложения под папка 126.", "Там подпапка 12, чёрточка снизу, 2026. И там 2 файла doc. Погляди, ты их видишь?", "что лежит в папке проекты", "какие файлы изменились сегодня",
        "есть ли в папке отчёты что-то новое", "там есть 2 файла docx, поправь сумму", "покажи, что в загрузках", "сколько файлов в папке отпуск", "где файл со сметой", "что у меня в загрузках", "что в D:\\Work\\ИП", "зайди в папку ИП и скажи, что там", "а в подпапке 2026 что?", "что нового в папке отчёты",
        "посмотри, что в папке Код", "какие программы лежат в папке Soft", "открой папку скрипты", "что нового в папке с фото", "найди договор с Ивановым", "покажи мои проекты на диске", "там внутри ещё два экселя, глянь",
        "what is in my Downloads folder"]
OTHER = ["придумай структуру проекта на питоне с папками", "напиши скрипт, который найдёт все pdf в папке", "расскажи сказку про папку с договором", "переведи: в папке лежат два файла, report.pdf и photo.jpg", "как найти скрытую папку в Windows",
         "какой файл скачать, чтобы поставить питон", "что такое gitignore и какие файлы туда класть", "объясни, что лежит в папке node_modules", "какие документы нужны для визы — составь список файлов", "какая погода", "посмотри на скрин — какие там файлы",
         "напиши рассказ: в папке лежал старый договор", "почему файл не открывается", "какие файлы нужны для загрузочной флешки", "где лежит файл hosts", "какие документы нужны для визы", "как подключить папку"]
ok(all(map(asks_folder, MINE)) and not any(map(asks_folder, OTHER)), f"судим, только когда спросили о своих папках {[x for x in MINE if not asks_folder(x)]} {[x for x in OTHER if asks_folder(x)]}")
ok(not any(looked_claim(x, set(), "", q) for x in LIE for q in OTHER), "сказка, код, перевод и совет остаются как есть (ревью: под замену попадал 31 честный ответ из 40)")
ok(asks_folder("а что там?", "видишь папку ИП?") and asks_folder("ну и какие?", "сколько файлов в папке отпуск") and not asks_folder("а что там в мире?", "какая погода") and not asks_folder("спасибо", "видишь папку ИП?"),
   "«видишь папку ИП?» → «а что там?» — о том же")
ok(not folder_claim("Вот пример:\n```\nв папке лежат a.py и b.py\n```"), "код в ответе — не рассказ о папке")
t0 = time.monotonic()
import file_ask as FA  # noqa: E402
TREE = [(f"/д/Работа/Папка {i}/Раздел {i % 7}", f"Раздел {i % 7}", 0, "") for i in range(300)]
MANY = [(f"/д/Работа/Папка {i % 300}/Раздел {i % 7}/Акт {i}.docx", f"Акт {i}.docx", 0, "") for i in range(30000)]
FA.by_parts("D:\\а\\б\\в\\г\\Акт", TREE, MANY)
ok(time.monotonic() - t0 < 4, f"30 тысяч похожих файлов — {time.monotonic() - t0:.1f} с (было 23)")
src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok('turn.full.rstrip() + "\\n\\n" + fix_' in src, "ответ не стираем — добавляем правду")
ok("я на самом деле не заглянула" in src and "folder_claim(turn.full" in src, "и после просьбы посмотреть выдумала — вместо списка правда")

# --- №1637: бриф не обрывается на полуслове
from insight import parse_brief, whole  # noqa: E402
LONG = "Разработчики массово переходят на локальные модели, потому что облачные сервисы подняли цены. Второе предложение рассказывает подробности о том, как именно компании переходят в режим экономии и что из этого выйдет к весне"
for n in (60, 100, 150, 200, 320):
    w = whole(LONG, n)
    ok(len(w) <= n and (w == LONG or w.endswith(".") or w.endswith("…") and LONG.startswith(w[:-1].rstrip()) and LONG[len(w) - 1] in " ,."), f"{n}: …{w[-30:]!r}")
ok(whole("а" * 500, 100).endswith("…") and whole("", 9) == "", "сплошная строка и пустота — без ошибок")
import json  # noqa: E402
ok(parse_brief(json.dumps({"headline": LONG, "points": []}, ensure_ascii=False), [])["headline"] == LONG, "заголовок в 230 знаков — целиком")

# --- голос сервера молчит — говорит запасной
import tts  # noqa: E402
import httpx  # noqa: E402
import socket, threading  # noqa: E401,E402
so = socket.socket(); so.bind(("127.0.0.1", 0)); so.listen(5)
threading.Thread(target=lambda: [so.accept() for _ in range(3)], daemon=True).start()
r_ = tts.RemoteTTS({"base_url": "http://x", "cloud": True})
ok(r_._wait({"input": "Готово"}) < 16 and r_._wait({"input": "а" * 1500}) == 60, "голосовое в Telegram одним куском ждём дольше")
r_.alone = True
ok(r_._wait({"input": "Готово"}) == 60, "запасного голоса нет — фразу не теряем, ждём")
from engine_remote import RemoteMixin  # noqa: E402
pip = types.SimpleNamespace(usable=lambda v: True, keep=False)
e_ = types.SimpleNamespace(s=S({"tts": {"engine": "remote"}}), tts_remote=r_, piper=pip, vosk_tts=types.SimpleNamespace(ready=False, error=""), espeak=types.SimpleNamespace(available=lambda: False), _voice_cfg=lambda: {"piper": "x"})
ok(RemoteMixin._engines_for_speech(e_)[0] is r_ and not r_.alone, "обычно — голос сервера первым")
e_._remote_quiet = time.monotonic() + 60
ok(RemoteMixin._engines_for_speech(e_)[0] is pip, "только что молчал — минуту говорит запасной, не ждём в каждом ответе")
tts.CLOUD_WAIT_S = 1
t0 = time.monotonic()
try:
    list(tts.RemoteTTS({"base_url": f"http://127.0.0.1:{so.getsockname()[1]}", "cloud": True}).synth("Готово", {"_gender": "female"}))
    got = "сказала"
except tts.VoiceDown:
    got = "запасной"
ok(got == "запасной" and time.monotonic() - t0 < 6, f"голос сервера молчит — фразу говорит следующий ({time.monotonic() - t0:.1f} с)")
ok(re.search(r"^CLOUD_WAIT_S = 15\b", (ROOT / "core/tts.py").read_text(encoding="utf-8"), re.M), "ждём 15 с: самая долгая настоящая фраза — 11,6 с")

# --- №1638: про «руки» телефон сам не забывает
app = (ROOT / "android/www-src/app/12-tools.js").read_text(encoding="utf-8")
i, j = app.index("let handsLogged"), app.index("const HANDS_TOOLS")
js = """let S = {}, busy = false, cards = [], V = "1.0.91", H = "none"; const saveS = () => {}, plog = () => {}, toast = () => {}, openSettings = () => {}, esc = String;
const el = {}; const $ = (q) => q === "#card" ? { innerHTML: "" } : q === ".sheet.on" ? null : (el[q] = el[q] || {}); const showCard = (h) => { if (h) cards.push(h); };
const D = { handsState: () => H, updateGet: () => {}, info: () => JSON.stringify({ version: V }), openSettings: () => true };
""" + app[i:j] + """
const boot = () => { handsLogged = false; handsCardShown = false; handsWatch(true); };
const out = {}; boot(); out.plain = [handsWanted(), cards.length];
H = ""; boot(); out.hands = handsWanted(); H = "none"; for (let n = 0; n < 6; n++) boot(); out.keep = [handsWanted(), cards.length];
V = "1.0.95"; boot(); out.next = cards.length; el["#hands-no"].onclick(); out.no = handsWanted(); V = "1.0.96"; boot(); out.after = cards.length; console.log(JSON.stringify(out));"""
p = subprocess.run(["node", "-e", js], capture_output=True, text=True)
o = json.loads(p.stdout or "{}")
ok(o.get("plain") == [False, 0], f"обычная сборка — ничего не предлагаем {p.stderr[-300:]}")
ok(o.get("hands") and o.get("keep") == [True, 1], f"«с руками» пропали — помним и через шесть запусков, предлагаем раз {o}")
ok(o.get("next") == 2 and o.get("no") is False and o.get("after") == 2, "новая версия — предлагаем ещё раз; «Не нужно» — больше никогда")
print("—" * 40)
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
