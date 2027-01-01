"""«Мои файлы»: понимание просьбы без модели (1.2.14, план владельца 16.12, п. 4 — наборы фраз). Только на компьютере.
Открыть («открой папку Загрузки», «открой договор.docx», «открой файл смета»), показать, что лежит («что в загрузках»,
«последние файлы»), найти («найди файл договор», «где у меня смета в экселе») и прочитать («прочитай файл отчёт», «перескажи
договор.pdf») — нужный файл находит программа, а не модель: та угадывала путь, открывала похожее или говорила «не вижу файлов».

parse(text) -> {"op": "open"|"list"|"find"|"read", "dir", "name", "kind"} | None
  dir — downloads, documents, desktop, pictures, music, video, files («Мои файлы»), inbox («Входящие») или "";
  name — о чём файл, словами человека; kind — pdf, word, excel, slides, image, archive, text или "".
None — не про файлы на диске или нужна голова (создать, изменить, отправить, удалить, сравнить) — решает модель.
rank(name, items) — какие из файлов подходят: каждое слово названия — в имени файла, в любом падеже, кириллицей или латиницей."""
import os
import re
import time
import unicodedata
from functools import lru_cache
from pathlib import Path

DIRS = {"downloads": r"загрузк[а-я]*|загрузок|скачанн(?:ое|ом|ые|ых)|downloads?", "documents": r"документ(?:ы|ах|ов|ами)|documents?", "desktop": r"рабоч(?:ий|ем|его) стол[а-я]*|desktop",
        "pictures": r"изображени[а-я]*|картинк(?:и|ах|ами)|фотографи(?:и|ях|ями)|фото|pictures?", "music": r"музык(?:а|е|у|и|ой)|music", "video": r"видео|videos?",
        "inbox": r"входящие|входящих", "files": r"(?:мо(?:и|их|ими)|наш(?:и|их)|тво(?:и|их)|сво(?:и|их)) файл(?:ы|ах|ов)|свою|(?:dewiar|девиар|дивиар|деви?ар)|лир[аы]|ассистента"}
DIR = "|".join(f"(?:{v})" for v in DIRS.values())
KINDS = {"pdf": r"pdf|пдф|пи ?ди ?эф", "word": r"docx?|ворд(?:а|е|овск[а-я]+)?|word", "excel": r"xlsx?|эксел[а-я]*|ексел[а-я]*|excel|таблиц[а-я]*", "slides": r"pptx?|презентаци[а-я]*|powerpoint|пауэрпоинт[а-я]*",
         "image": r"картинк[а-я]*|фотк[а-я]*|фото|фотографи[а-я]*|изображени[а-я]*|jpe?g|png", "archive": r"архив[а-я]*|zip|rar|зип", "audio": r"песн[а-я]*|музык[а-я]*|аудио[а-я]*|mp3", "movie": r"видео[а-я]*|фильм[а-я]*|mp4", "text": r"txt|текстов[а-я]+|md"}
WEAK = {"pictures", "music", "video"}                    # «на фото», «в музыке» — не папка: только со словом «папка»
EXTS = {"pdf": {".pdf"}, "word": {".doc", ".docx", ".odt", ".rtf"}, "excel": {".xls", ".xlsx", ".ods", ".csv"}, "slides": {".ppt", ".pptx", ".odp"},
        "image": {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".heic", ".tif", ".tiff"}, "audio": {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".opus", ".aac", ".wma"}, "movie": {".mp4", ".mkv", ".avi", ".mov", ".webm", ".m4v", ".wmv"},
        "archive": {".zip", ".rar", ".7z", ".tar", ".gz"}, "text": {".txt", ".md"}}
KIND = "|".join(f"(?:{v})" for v in KINDS.values())
EXT = (r"(?:docx?|xlsx?|pptx?|pdf|txt|md|csv|odt|ods|odp|rtf|png|jpe?g|webp|zip|rar|7z|html?|json|fb2|epub|gif|heic|svg|psd|dwg|cdr|djvu|mobi|mp3|mp4|wav|flac|ogg|m4a|avi|mkv|mov|webm|"
       r"log|ini|sql|xml|ya?ml|srt|ics|apk|exe|msi|iso|torrent)")
FILL = re.compile(r"(?<![а-яе])(?:пожалуйста|просто|мне|нам|быстро|быстренько|сейчас|прямо|еще раз|снова|опять|теперь|тогда|давай|давайте|ну|ка|же|кстати|слушай|хочу|у меня|у нас|хотел бы|хотела бы|можешь|можете|будь добра?)(?![а-яе])")
OPEN = r"(?:открой|откройте|открыть|запусти|раскрой|разверни)"
SHOW = r"(?:покажи|покажите|показать|посмотри|посмотреть|глянь|проверь|перечисли|назови|скажи|загляни в|зайди в)"
FIND = r"(?:найди|найдите|найти|поищи|поискать|разыщи|отыщи)"
READ = r"(?:прочитай|прочитайте|прочитать|прочти|зачитай|изучи|изучить|перескажи|пересказать|проанализируй|просмотри|озвучь)"
FILE = r"(?:файл(?:ик)?|документ(?:ик)?|вложение)"
WH = r"(?:(?:в|на|из|с|во|среди)\s+(?:моей\s+|моем\s+|моих\s+|моего\s+)?(?:папк[еиу]\s+(?:с\s+)?)?)"
# создать, менять, слать, удалять, сравнивать, по расписанию, про программу и про «как» — решает модель
NOT = re.compile(r"(?<![а-яе])(?:созда|сдела|сохран|запиши|записать|добав|измени|исправ|замени|перевед|переименуй|перенес|перемест|перелож|скопируй|удал|сотри|очист|почист|отправ|пришли|скинь|"
                 r"вышли|распечат|напечат|сравни|объедин|склей|сожми|распак|конверт|переделай|скачай|скачать|загрузи |напомни|кажд|если|когда|почему|зачем|как |умеешь|сколько|резервн|шифр|"
                 r"настройк|сайт|ссылк|в интернете|онлайн|облак|google|гугл|диск[ае]? google|телефон|приложени[ея]|программ|плагин|игр[ауы]|флешк|письм|почт[аеуы]|телеграм|ватсап|вацап|в чате|из чата|который|которая|которое|которую|которые|ютуб|youtube|страниц|ноутбук|расширени|на (?:диске|другом|втором|сервере|маке|планшете)|в (?:блокноте|браузере|хроме|яндексе|фотошопе)|по-?\s?(?:английски|русски|немецки|французски))|(?<![а-яе])не\s")
# признак файлов, а не название: «найди дубликаты в загрузках», «большие файлы», «есть ли в документах ошибки» — решает модель (или задача)
PROP = re.compile(r"(?:дубл[а-я]*|копи[ия]|повтор[а-я]*|одинаков[а-я]+|больш[а-я]+|маленьк[а-я]+|тяжел[а-я]+|пуст[а-я]{2,3}|стар(?:ые|ый|ое|ых|ую)|нов(?:ые|ый|ое|ых|ую)|давн[а-я]+|лишн[а-я]+|ненужн[а-я]+|"
                  r"мусор[а-я]*|вирус[а-я]*|битые|поврежденн[а-я]+|скрыт[а-я]+|ошибк[а-я]+|опечатк[а-я]+|противоречи[а-я]+|разниц[а-я]+|важн[а-я]+|интересн[а-я]+|похож[а-я]+|быстрее|медленнее|громче|тише)")
# «который называется отпуск» — название, прочие «который…» — рассказ, о каком файле речь: решает модель
CALLED = re.compile(r"(?<![а-яе])(?:который|которая|которое)\s+называется(?![а-яе])")
# хвост просьбы — не название: «прочитай файл договор вслух», «перескажи… в двух словах», «открой… в новом окне»
TAILW = re.compile(r"(?:\s+|^)(?:вслух|дальше|до конца|сначала|с начала|с самого начала|по частям|частями|подробно|подробнее|внимательно|коротко|кратко|вкратце|покороче|в двух словах|полностью|целиком|в новом окне|на весь экран|для меня|своими словами|и все|и запомни)$")
LEADP = re.compile(r"^(?:в|во|на|из|от|за|с|со|к|ко|о|об|про|для|по|без|у|до|при|где|что|чтобы|больше|меньше|такое|такой|говорится|написано|рассказывается|лежит|лежащий|там|вчера|сегодня)(?![а-яе])")
THEN = re.compile(r"^(?P<a>.+?)\s+(?:и|а потом|потом|а затем|затем|и потом)\s+(?P<v>открой|покажи|прочитай|прочти)(?:\s+(?:его|ее|этот файл|файл|мне))*$")
# слова-пустышки в названии: «какой-нибудь файл», «этот документ», «мой файл» — о каком, решает модель (вложения, разговор)
VAGUE = {"этот", "эту", "это", "тот", "ту", "мой", "мою", "мои", "мое", "его", "ее", "их", "последний", "последнюю", "последнее", "новый", "нужный", "какой", "какой-нибудь", "любой", "другой", "все", "всё", "все-все",
         "файл", "файла", "файлы", "файлов", "документ", "документы", "папку", "папка", "папки", "папке", "вложение", "вложения", "прикрепленный", "присланный", "весь", "целиком", "полностью", "то", "сам", "самый", "самые", "самую", "самое", "самых", "там", "тут", "здесь", "есть", "нибудь", "оба"}


def _norm(text):
    from lead import strip
    t = strip(re.sub(r"\s+", " ", str(text or "")).strip()).lower().replace("ё", "е")
    t = re.sub(r"[?!,;:«»\"„“”()…]+|\.(?=\s|$)|\s[-—–]\s", " ", t)
    t = re.sub(r"\s+", " ", FILL.sub(" ", t)).strip()
    t = re.sub(r"\s+(?:точка|тчк)\s+(?=" + EXT + r"\b)", ".", t)                       # распознавание: «договор точка pdf»
    t = re.sub(r"\s+(?:точка|тчк)\s+(пдф|пи ?ди ?эф|докс?|док икс|иксэль|эксель|тэ ?икс ?тэ|текст)(?![а-я])", lambda m: {"п": ".pdf", "д": ".docx", "т": ".txt"}.get(m.group(1)[0], ".xlsx"), t)
    return re.sub(r"^(?:(?:а|и|да|так|ты|вы)\s+)+", "", t)


def _dir(s):
    return next((k for k, v in DIRS.items() if s and re.fullmatch(v, s)), "")


def _kind(s):
    return next((k for k, v in KINDS.items() if s and re.fullmatch(v, s)), "")


NM = r"(?P<name>[а-яa-z0-9][а-яa-z0-9 ._+№-]{0,70}?)"
TAIL = rf"(?:\s+{WH}(?P<dir>{DIR}))?"
AS = rf"(?:\s+в\s+(?:формате\s+)?(?P<kind>{KIND}))?"
DS = rf"{DIRS['downloads']}|{DIRS['desktop']}|{DIRS['files']}"
_RX = [(op, re.compile(rf"^{x}$")) for op, x in (
    ("open", rf"(?:{OPEN}|покажи|показать)\s+(?:мою\s+|мне\s+)?(?:папку|папочку|каталог|директорию)\s+(?:с\s+|для\s+)?(?P<dir>{DIR})"),
    ("open", rf"{OPEN}\s+(?P<dir>свою) папку"),
    ("latest", rf"(?P<act>{OPEN}|{READ}|покажи)\s+(?:(?:самый\s+)?последн[а-я]+\s+)?(?:скачанн[а-я]+|загруженн[а-я]+)(?:\s+последн[а-я]+)?\s+(?:файл|документ)"),
    ("latest", rf"(?P<act>{OPEN}|{READ}|покажи)\s+(?:файл|документ)?\s*(?:что\s+)?(?:я\s+)?(?:последн[а-я]+|только что)\s+скачал[аи]?"),
    ("list", rf"(?:проверь|посмотри|глянь|загляни в|зайди в)\s+(?:папку\s+)?(?P<dir>{DS})(?:\s+и\s+скажи.{{0,40}})?"),
    ("finddir", rf"(?:{FIND}|где(?:\s+(?:лежит|находится))?|есть(?:\s+ли)?)\s+(?:мою\s+|моя\s+)?(?:папк[ау])\s+(?:под названием\s+|с названием\s+)?{NM}{TAIL}"),
    ("find", rf"{FIND}\s+(?:мой\s+|мою\s+|мое\s+)?(?:{FILE}\s+)?{NM}\s+(?:в|на)\s+(?:этом\s+)?компьютере"),
    ("open", rf"{OPEN}\s+(?:(?:мой|мои)\s+)?(?P<dir>{DIRS['downloads']}|{DIRS['desktop']}|{DIRS['files']}|документы)"),
    ("opendir", rf"{OPEN}\s+(?:мою\s+)?(?:папку|папочку|каталог)\s+(?:под названием\s+|с названием\s+)?{NM}(?:\s+{WH}(?P<dir>{DIR}))?"),
    ("list", rf"(?:{SHOW}\s+)?(?:что|какие(?:\s+у меня)?(?:\s+есть)?\s+файлы|какие документы|файлы|документы|список файлов|содержимое|все файлы)\s*(?:файлы\s+|у меня\s+|там\s+|есть\s+|лежит\s+|лежат\s+|нового\s+|находится\s+|хранится\s+)*(?:{WH}|папки\s+)(?:с\s+)?(?P<dir>{DIR})(?:\s+(?:лежит|лежат|есть|находится|хранится|появилось|нового|у меня))*"),
    ("listdir", rf"(?:{SHOW}\s+)?(?:что|какие(?:\s+у меня)?(?:\s+есть)?\s+файлы|какие документы|файлы|содержимое)\s+(?:у меня\s+|есть\s+|лежит\s+|лежат\s+|находится\s+)*"
                rf"(?:в|из)\s+(?:моей\s+)?папк[еи]\s+(?:под названием\s+|с названием\s+)?{NM}(?:\s+(?:есть|лежит|лежат))?"),
    ("dirs", rf"(?:{SHOW}\s+)?(?:какие|что за|все)\s+папки\s+(?:у меня\s+|есть\s+|лежат\s+)*{WH}(?P<dir>{DIR})(?:\s+(?:есть|лежат|у меня))*"),
    ("list", rf"(?:{SHOW}|какие|что за|список)\s+(?:у меня\s+)?(?P<dir>мои файлы|моих файлов)(?:\s+(?:есть|у меня))?"),
    ("list", rf"(?:{SHOW}\s+)?(?:какие\s+)?(?P<last>последние|новые|свежие|недавние)\s+(?:файлы|документы|загрузки)(?:\s+(?:у меня|есть))*{TAIL}"),
    ("list", rf"(?:что|какие файлы)\s+(?:я\s+)?(?P<dir>скачал[аи]?|скачивал[аи]?)(?:\s+(?:последним|последнее|недавно|сегодня))?"),
    ("list", rf"(?:{SHOW}\s+)?что\s+(?:я\s+)?(?:последним|последнее|недавно|сегодня)\s+(?P<dir>скачал[аи]?|скачивал[аи]?)"),
    ("find", rf"(?:{FIND}|где(?:\s+(?:у меня|лежит|находится|мой|моя|хранится|сохранен[аы]?))*|куда\s+(?:делся|пропал|подевался|сохранился))\s+(?:у меня\s+)?(?:{WH}(?P<dir2>{DIR})\s+)?(?:мой\s+)?{FILE}\s+(?:под названием\s+|с названием\s+|с именем\s+|который называется\s+|про\s+|о\s+|об\s+|с\s+)?{NM}{AS}{TAIL}"),
    ("find", rf"(?:{FIND}|где(?:\s+(?:у меня|лежит|находится|хранится))*)\s+(?P<name>[а-яa-z0-9][а-яa-z0-9 _+№.-]{{0,60}}?\.{EXT}){TAIL}"),
    ("find", rf"{FIND}\s+(?:мой\s+)?{FILE}\s+{WH}(?P<dir>{DIR})\s+(?:под названием\s+|с названием\s+)?{NM}{AS}"),
    ("find", rf"{FIND}\s+(?:мой\s+|мою\s+|мое\s+)?{NM}{AS}\s+{WH}(?P<dir>{DIR})"),
    ("find", rf"{FIND}\s+{WH}(?P<dir>{DIR})\s+(?:{FILE}\s+)?{NM}{AS}"),
    ("find", rf"где\s+(?:у меня\s+)?(?:лежит|лежат|находится|хранится)\s+(?:мой\s+|моя\s+|мое\s+)?(?:{FILE}\s+)?{NM}\s+(?:в|на)\s+компьютере"),
    ("find", rf"(?:есть(?:\s+ли)?|нет\s+ли)\s+(?:у меня\s+)?{WH}(?P<dir>{DIR})\s+(?:{FILE}\s+)?{NM}"),
    ("find", rf"(?:есть(?:\s+ли)?|нет\s+ли)\s+(?:у меня\s+)?(?:{FILE}\s+)?{NM}\s+{WH}(?P<dir>{DIR})"),
    ("find", rf"{WH}(?P<dir>{DIR})\s+есть(?:\s+ли)?\s+(?:{FILE}\s+)?{NM}"),
    ("open", rf"(?:{OPEN}|покажи|показать)\s+(?:мой\s+)?{FILE}\s+(?:под названием\s+|с названием\s+|с именем\s+|который называется\s+)?{NM}{AS}{TAIL}"),
    ("open", rf"{OPEN}\s+{WH}(?P<dir>{DIR})\s+(?:{FILE}\s+)?{NM}"),
    ("open", rf"(?:{OPEN}|покажи|показать)\s+(?P<name>[а-яa-z0-9][а-яa-z0-9 _+№.-]{{0,60}}?\.{EXT}){TAIL}"),
    ("open", rf"{OPEN}\s+(?:мой\s+|мою\s+)?{NM}{AS}\s+{WH}(?P<dir>{DIR})"),
    ("open", rf"{OPEN}\s+(?:мой\s+|мою\s+)?(?P<kind>{KIND})\s+{NM}{TAIL}"),
    ("read", rf"{READ}\s+(?:мой\s+)?{FILE}\s+(?:под названием\s+|с названием\s+|с именем\s+|который называется\s+)?{NM}{AS}{TAIL}(?:\s+и\s+(?P<rest>[а-я]+(?:й|и|ь|йте|ите|ьте)\s.{{2,90}}))?"),
    ("read", rf"{READ}\s+(?P<name>[а-яa-z0-9][а-яa-z0-9 _+№.-]{{0,60}}?\.{EXT}){TAIL}(?:\s+и\s+(?P<rest>[а-я]+(?:й|и|ь|йте|ите|ьте)\s.{{2,90}}))?"),
    ("read", rf"{READ}\s+(?:мой\s+|мою\s+)?{NM}{AS}\s+{WH}(?P<dir>{DIR})(?:\s+и\s+(?P<rest>[а-я]+(?:й|и|ь|йте|ите|ьте)\s.{{2,90}}))?"),
    ("read", rf"(?:что|о чем|про что)\s+(?:написано\s+|говорится\s+|там\s+|есть\s+)?(?:в|во)\s+(?:файле|документе)\s+{NM}{AS}{TAIL}"),
    ("read", rf"(?:что|о чем|про что)\s+(?:написано\s+|говорится\s+|там\s+)?(?:в|во)?\s*(?P<name>[а-яa-z0-9][а-яa-z0-9 _+№.-]{{0,60}}?\.{EXT}){TAIL}"))]


def parse(text):
    raw = str(text or "")
    if len(raw) > 200 or "\n" in raw.strip():
        return None
    quoted = ""
    m = re.search(r"[«\"„“]([^«»\"„“”]{2,70})[»\"“”]", raw)       # название в кавычках — дословно («Обо мне», «Не забыть»)
    if m and not _dir(m.group(1).strip().lower()) and not _kind(m.group(1).strip().lower()):
        quoted = m.group(1).strip()
        raw = raw[:m.start()] + " qqq " + raw[m.end():]
    t = CALLED.sub("под названием", _norm(raw))
    m = THEN.match(t)
    then = ""
    if m:                                                  # «найди файл смета и открой его» — одно дело: открыть
        then, t = "read" if m.group("v").startswith("проч") else "open", m.group("a")
    # «папка „Акты и приложения“» — приложение к документу, а не программа
    if not t or NOT.search(re.sub(r"(?<![а-яе])приложени[а-я]+", " ", t) if re.search(r"(?<![а-яе])(?:папк|папоч|акт[аыу]?(?![а-я])|договор)", t) else t):
        return None
    for op, rx in _RX:
        m = rx.match(t)
        if m:
            r = _made(op, m.groupdict(), t, quoted)
            if r and then:
                if r["op"] not in ("find", then) or not r["name"]:
                    return None
                r["op"] = then
            if r or op not in ("find", "read", "open"):
                return r
    return None


def _made(op, g, t, quoted):
    """Правило подошло -> что сделать, или None: это не название файла."""
    d = g.get("dir") or g.get("dir2") or ""
    d = "downloads" if d.startswith("скач") else _dir(d)
    if d in WEAK and not re.search(r"(?<![а-яе])(?:папк|папоч|каталог|файлы в )", t):
        return None                                        # «что на фото?», «есть ли люди на картинке» — о снимке в разговоре
    if "папк" not in t and "папоч" not in t and (d == "inbox" or d == "files" and op == "open" and not g.get("name") and not re.search(r"(?<![а-яе])файл", t)):
        return None                                        # «что во входящих?» — почта; «открой Dewiar» — программа, а не папка
    kind = _kind(g.get("kind"))
    if op == "latest":
        return {"op": "read" if re.match(READ, g["act"]) else "open", "dir": "downloads", "name": "", "kind": "", "latest": True, "sure": True}
    if op == "dirs":
        return {"op": "list", "dir": d, "name": "", "kind": "", "dirs": True}
    r = {"op": op, "dir": d, "name": "", "kind": kind}
    if op == "list":
        if g.get("last"):
            r["last"] = True
        if re.search(r"(?<![а-яе])документы(?![а-яе])", t) and d != "documents":
            r["docs"] = True
        if "сегодня" in t:
            r["today"] = True
        return r
    if op == "open" and not g.get("name"):
        return r
    name = (g.get("name") or "").strip(" .-")
    if "qqq" in name:
        op, isdir = {"opendir": ("open", True), "finddir": ("find", True), "listdir": ("list", True)}.get(op, (op, False))
        return {"op": op, "dir": d, "name": quoted.lower().replace("ё", "е"), "kind": kind, "sure": True} | ({"folder": True} if isdir else {})
    while TAILW.search(name):
        name = TAILW.sub("", name).strip()
    name = re.sub(r"^(?:(?:файл|документ|папку|мой|мою|мое|мои|мне)(?:\s+|$))+", "", name)
    if re.match(r"(?:что|о чем|про что)\s", t):             # «что в файле договор про сроки» — о чём спросили, а не название
        name = re.split(r"\s+(?:про|насчет|по поводу|о|об)\s+", name)[0]
    # «файл с отчётом», «презентацию для школы» — предлог не часть названия; «с рабочего стола» — место
    name = re.sub(r"^(?:с|со)\s+(?!рабоч|диск|комп|ноут|сайт|серв|друг|прошл)", "", name)
    if kind and op == "open":
        name = re.sub(r"^(?:для|по|о|об|про|за)\s+", "", name)
    ws = [w for w in name.split() if w not in VAGUE]
    if ws and all(w in NUM or w in ("номер", "точка") or w.isdigit() and len(w) == 1 for w in ws):
        return None                                        # «открой файл номер два» — из названных только что
    if not kind:                                           # «найди пдф в загрузках» — вид, а не название
        kw = next((w for w in ws if _kind(w)), "")
        if kw:
            kind = r["kind"] = _kind(kw)
            ws.remove(kw)
    name = " ".join(ws)
    # место, время, вторая просьба, «где взять» — не название: решает модель
    if LEADP.match(name) or len(re.findall(rf"\.{EXT}(?![a-z])", name)) > 1 \
            or re.search(r"(?<![а-яе])(?:и|а|потом|затем|а затем)\s+[а-я]{3,}(?:й|и|ь|йте|ите|ьте)(?![а-яе])", name) or re.search(r"(?<![а-яе])(?:получить|взять|скачать|купить|найти|оформить|сделать|посмотреть|заказать|подать|хранить|сохранить|лежать)(?![а-яе])", name):
        return None
    if op == "find" and re.search(r"(?<![а-яе])[а-я]{3,}(?:ают|яют|уют|ют|ят)$", name):
        return None                                        # «где документ оформляют» — о порядке, а не о файле
    # «открой файл важное», «прочитай текст песни.docx» — названо прямо; иначе признак: «большие файлы», «вчерашние фото», «два одинаковых файла»
    plain = bool(re.search(rf"(?<![а-яе]){FILE}\s+{re.escape(name)}", t) or re.search(rf"\.{EXT}(?![a-z])", name))
    many = re.search(r"(?<![а-яе])(?:файлы|файлов|файла|фото|фотографии|фотографий|картинки|видео|документы|снимки|скриншоты)(?![а-яе])", t)
    prop = [w for w in ws if not (w in NUM or w.isdigit())]
    if not plain and prop and (all(PROP.fullmatch(w) or many and re.fullmatch(r"[а-я]{3,}(?:ые|ие|ых|их|ое|ее)", w) for w in prop)
                               or re.match(r"(?:слов[оа]|фраз[уы]|упоминани[ея]|текст|клон[а-я]*)(?:\s|$)", name)) or re.fullmatch(EXT, name.strip(" .")):
        return None
    if op in ("opendir", "finddir", "listdir"):
        return {"op": {"opendir": "open", "finddir": "find"}.get(op, "list"), "dir": d, "name": name, "kind": "", "folder": True} if ws else None
    if not ws and not (kind and d and op == "find"):
        return None
    r["name"] = name
    if re.fullmatch(r"(?:маме|папе|жене|мужу|сыну|дочери|дочке|брату|сестре|бабушке|дедушке|другу|подруге|нам|им|ему|ей|всем|[а-я]+(?:ому|ему))", name):
        return None                                        # «покажи документ маме» — кому, а не какой
    # точно назван файл: расширение, кавычки, «под названием», «найди файл …». Иначе («прочитай документ громче», «открой таблицу
    # умножения») не нашёлся — может, и не название: решает модель, а не «файла нет»
    if re.search(rf"\.{EXT}(?![a-z])", name) or re.search(r"(?:под|с)\s+(?:названием|именем)", t) \
            or op == "find" and re.search(r"(?<![а-яе])файл(?:ик)?(?![а-яе])", t) and len(ws) <= 4 or op == "find" and d and d != "documents" and not re.search(r"(?<![а-яе])(?:есть|нет ли)(?![а-яе])", t):
        r["sure"] = True
    elif re.search(rf"(?<![а-яе]){FILE}(?![а-яе])", t):
        r["file"] = True                                   # сказали «файл» — о похожем можно спросить
        if op == "open" and len(ws) == 1 and re.fullmatch(r"[а-я]{3,}[уею]", ws[0]):
            r["to"] = True                                 # «покажи документ Кате», «открой файл отчёту» — кому или какой? сразу не открываем
    return r


_TR = dict(zip("абвгдезийклмнопрстуфхцыэ", "a b v g d e z i y k l m n o p r s t u f h c y e".split()), ж="zh", ч="ch", ш="sh", щ="sch", ю="yu", я="ya", ь="", ъ="")
_ENDS = ("иями", "ями", "ами", "иям", "иях", "ием", "ией", "ого", "его", "ому", "ему", "ыми", "ими", "ов", "ев", "ей", "ой", "ый", "ий", "ая", "яя", "ое", "ее", "ую", "юю", "ым", "им", "ом", "ем", "ам", "ям", "ах", "ях", "ые", "ие", "ии", "ия", "ию", "ых", "их",
         "а", "я", "ы", "и", "у", "ю", "е", "о", "ь", "й")
_LEND = ("iyami", "yami", "ami", "iya", "iyu", "ogo", "omu", "ymi", "ov", "ev", "ey", "oy", "yy", "om", "em", "am", "yam", "ah", "yah", "ye", "a", "y", "i", "u", "e", "o")
SMALL = set("за на с со по для от о об про к ко и в во из до у при номер № n no вариант файл документ".split())
NUM = {"один": 1, "первый": 1, "два": 2, "второй": 2, "три": 3, "третий": 3, "четыре": 4, "пять": 5, "шесть": 6, "семь": 7, "восемь": 8, "девять": 9, "десять": 10, "одиннадцать": 11, "двенадцать": 12,
       "тринадцать": 13, "четырнадцать": 14, "пятнадцать": 15, "шестнадцать": 16, "семнадцать": 17, "восемнадцать": 18, "девятнадцать": 19, "двадцать": 20, "тридцать": 30, "сорок": 40, "пятьдесят": 50, "сто": 100}
_DATE = re.compile(r"(?<!\d)(?:(?:19|20)\d\d[-_. ]\d\d?[-_. ]\d\d?|\d\d?[-_.]\d\d?[-_.](?:19|20)?\d\d)(?!\d)")


def _lat(w):
    """Латиницей и без разницы написаний: «паспорт» = passport, pasport; «резюме» = resume, rezume; «Иванов» = Ivanov."""
    w = "".join(_TR.get(c, c) for c in w)
    for a, b in (("shch", "sch"), ("kh", "h"), ("ts", "c"), ("ph", "f"), ("yo", "e"), ("yu", "u"), ("ya", "a"), ("iy", "y"), ("j", "y"), ("i", "y"), ("w", "v"), ("x", "ks"), ("z", "s"), ("c", "k"), ("q", "k")):
        w = w.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", w)


@lru_cache(maxsize=200000)
def _cut(w):
    """Возможные основы слова: «смету» -> смету, смет; «списка» -> списк; латиницей — «postavki» -> postavk."""
    out = {w}
    for e in _ENDS if re.search(r"[а-я]", w) else _LEND:
        if w.endswith(e) and len(w) - len(e) >= 3:
            out.add(w[:-len(e)])
    # беглая гласная: «список» — «списка», «рисунок» — «рисунком»
    return out | {re.sub(r"(?<=[бвгджзклмнпрстфхцчшщ])[оеё](?=[кц]$)", "", x) for x in out if len(x) > 4}


@lru_cache(maxsize=100000)
def _words(s, dates=True):
    s = unicodedata.normalize("NFC", str(s))
    if not dates:
        s = _DATE.sub(" ", s)
    s = re.sub(r"(?<=[а-яa-z])(?=\d)|(?<=\d)(?=[а-яa-z])", " ", re.sub(r"(?<=[а-яёa-z])(?=[А-ЯЁA-Z])", " ", s).lower().replace("ё", "е"))
    return tuple(re.findall(r"[а-я]+|[a-z]+|\d+(?:\.\d+)+|\d+", s))


@lru_cache(maxsize=200000)
def _same(q, x):
    """Слово просьбы и слово имени файла: 2 — то же слово, 1 — похоже («тест» — «тесто»), 0 — нет."""
    if q == x:
        return 2
    if q[0].isdigit() or x[0].isdigit():
        return 2 if q.isdigit() and x.isdigit() and q.lstrip("0") == x.lstrip("0") else 0
    rq, rx = bool(re.search(r"[а-я]", q)), bool(re.search(r"[а-я]", x))
    if rq != rx:
        a, b = _cut(q if rq else x), _cut(x if rq else q)
        both = {_lat(w) for w in a} & {_lat(w) for w in b}
        return 0 if not both or max(map(len, both)) < 3 else 2 if max(map(len, both)) >= 5 else 1
    both = _cut(q) & _cut(x)
    if not both or min(len(q), len(x)) < 3:
        return 0
    # просьба без окончания, а в имени оно есть («банк» — «Банка», «график» — «Графика»), или само слово в имени короткое («рома» —
    # «Ром», «марка» — «Марк») — это может быть другое слово
    return 1 if q in both or x in both and len(x) <= 4 else 2


_MY = re.compile(r"(?<!\d)(1[0-2]|0?[1-9])(?:[\s._/\\-]+|\s*(?:точка|тире|дефис|ч[её]рточка(?:\s+снизу)?|подч[её]ркивание)\s*)(?:20)?([2-4]\d)(?!\d)(?![\s._-]*\d)")


def _months(s):
    """Месяц с годом в названии: «12_2026», «12.26», «12 26» -> {(12, 26)}. Полная дата (12.05.2026) — не сюда."""
    return {(int(m), int(y)) for m, y in _MY.findall(_DATE.sub(" ", str(s)))}


def _glued(d):
    """«126» — так распознавание пишет «двенадцать двадцать шесть» (12.26 → 126, №1629) -> {(12, 26), (1, 26)}: только переспросить.
    Пропадает цифра на стыке: конец месяца и начало года одинаковые."""
    if not re.fullmatch(r"\d{3,4}", d):
        return set()
    return {(m, y) for m in range(1, 13) for y in range(20, 45) if d in (f"{m}{y}", f"{m:02d}{y}") or m > 9 and m % 10 == y // 10 and d == f"{m}{y % 10}"}


def rank(name, items, near=False, whole=False):
    """name — слова человека, items — [(ключ, имя файла)] -> ключи подходящих. Точное имя (с расширением или без) сильнее; иначе —
    где есть каждое слово (предлоги не в счёт). Число — целиком и не из даты: «счёт 12» — не «счёт 125» и не «2026-05-12».
    near — только похожие, когда уверенных нет: слово может быть другим или совпала часть названия. Похожее не открываем — спросим."""
    want = unicodedata.normalize("NFC", str(name or "")).strip().lower().replace("ё", "е")
    m = re.search(r"\.(?=\d*[a-z])[a-z0-9]{1,8}$", want)                 # расширение — известное или настоящее у кого-то из файлов («песня.mp3», «чертёж.dwg»)
    ext = m.group(0) if m and (re.fullmatch(EXT, m.group(0)[1:]) or any(f.lower().endswith(m.group(0)) for _, f in items)) else ""
    base = want[:-len(ext)] if ext else want
    flat = lambda s: " ".join(_words(s))                                                 # noqa: E731
    cut = lambda f: f[:-len(ext)] if ext else re.sub(r"\.(?=\d*[A-Za-z])[A-Za-z0-9]{1,5}$", "", f)                                 # noqa: E731
    pool = [(k, f) for k, f in items if not ext or f.lower().endswith(ext)]
    if not near:
        exact = [k for k, f in pool if flat(cut(f)) == flat(base)]
        if exact:
            return exact
    my = _months(base)
    if my:                                                 # «акты 12.26» — месяц и год: в имени «12_2026», «12.26», «12-26»
        base = _MY.sub(" ", base)
        if not base.strip(" ._-"):
            return [k for k, f in pool if my & _months(cut(f))]
        pool = [(k, f) for k, f in pool if my & _months(cut(f))]
    q, num = [], [NUM.get(w) for w in _words(base)]
    for i, w in enumerate(_words(base)):                   # «двадцать пять» — 25
        if num[i] and i and num[i - 1] in (20, 30, 40, 50) and num[i] < 10:
            q[-1] = str(num[i - 1] + num[i])
        else:
            q.append(str(num[i]) if num[i] else w)
    # предлоги не в счёт, кроме «без»; одна буква в конце — часть названия («список А»)
    q = [w for i, w in enumerate(q) if w[0].isdigit() or w not in SMALL and (len(w) > 1 or i == len(q) - 1)] or [w for w in q if len(w) > 1]
    if not q:
        return []
    dates = bool(_DATE.search(base))

    def score(f):
        ws = [w for w in _words(cut(f), dates) if w not in ("номер", "n", "no")]
        digits = [x for x in ws if x[0].isdigit()]
        out = []
        for i, w in enumerate(q):
            v = max((_same(w, x) for x in ws), default=0)
            if not v and near and w.isdigit() and _glued(w) & _months(cut(f)):
                v = 1                                      # «126» — может быть, 12.26
            if v and w[0].isdigit() and len(digits) > 1 and i:     # чисел несколько — наше стоит у своего слова: «глава 1» — не «Глава 2 часть 1»
                near_ok = any(_same(w, x) and j and (_same(q[i - 1], ws[j - 1]) or j > 1 and ws[j - 1] in SMALL and _same(q[i - 1], ws[j - 2])) for j, x in enumerate(ws))
                v = v if near_ok else 1
            elif v and w[0].isdigit() and len(digits) > 1:
                v = 1
            out.append(v)
        if ("без" in ws) != ("без" in q):
            out.append(1)                                  # «договор без НДС» — не «Договор с НДС»
        return out
    sc = [(k, score(f)) for k, f in pool]
    if not near:
        return [k for k, v in sc if min(v) == 2]
    full = [k for k, v in sc if min(v) >= 1]
    if full or whole:
        return full
    part = [(sum(x > 0 and len(w) > 2 for x, w in zip(v, q)), k) for k, v in sc]
    top = max((n for n, _ in part), default=0)
    return [k for n, k in part if n == top] if top and top * 2 >= len(q) else []


# ---------- на диске ----------
KNOWN = {"downloads": ("Загрузки", "в «Загрузках»"), "documents": ("Документы", "в «Документах»"), "desktop": ("Рабочий стол", "на рабочем столе"),
         "pictures": ("Изображения", "в «Изображениях»"), "music": ("Музыка", "в «Музыке»"), "video": ("Видео", "в «Видео»")}
SKIP = {"node_modules", "__pycache__", "venv", "site-packages", "$recycle.bin", "appdata"}
# программы и сценарии по одному имени не запускаем: «открой файл setup» — решает модель (с «Выполнить?»)
RUN = {".exe", ".msi", ".bat", ".cmd", ".com", ".scr", ".ps1", ".vbs", ".js", ".jse", ".wsf", ".hta", ".lnk", ".url", ".reg", ".jar", ".sh", ".run", ".appimage", ".desktop", ".deb", ".rpm", ".dmg", ".pkg", ".app", ".command", ".py", ".pyw", ".msc", ".cpl", ".pif", ".vbe", ".wsh", ".msp", ".mst", ".chm", ".application", ".appref-ms", ".xll", ".xlam", ".scf",
       ".inf", ".jnlp", ".iso", ".img", ".vhd", ".vhdx", ".psm1", ".psd1", ".website", ".settingcontent-ms", ".library-ms", ".search-ms", ".diagcab", ".gadget", ".hlp", ".sct", ".ws", ".rb", ".pl", ".bash", ".zsh", ".flatpakref", ".msix", ".msixbundle", ".appx", ".appxbundle", ".appinstaller", ".vb", ".snap", ".workflow", ".scpt", ".terminal", ".xbap", ".ade", ".adp", ".mde", ".rdp", ".cab", ".msu", ".theme", ".diagpkg", ".ps1xml", ".ahk", ".lua"}
SERVICE = {"о папке.md", "readme.md", "напоминания.md"}      # служебное в папке ассистента — не в списках


def own_folders(st):
    """Папки, которые человек подключил сам: «Мои файлы» и папки сервера файлов из каталога (№1635: «D:\\Документы\\ИП» была разрешена там, а
    «Файлы» её не видели бы). st — настройки (словарь). -> [путь]"""
    out = [str(x) for x in ((st.get("knowledge") or {}).get("folders") or [])]
    for c in ((st.get("mcp") or {}).get("servers") or {}).values():
        args = [str(x) for x in (c or {}).get("args") or []]
        at = next((i for i, x in enumerate(args) if "server-filesystem" in x), None)
        if at is not None and (c or {}).get("enabled", True):
            out += [x for x in args[at + 1:] if not x.startswith("-") and x not in ("~", "~/", "~\\") and Path(x).expanduser() != Path.home()]
    return list(dict.fromkeys(out))


def by_parts(raw, dirs, files):
    """Путь не сошёлся («D:\\Документы\\ИП\\Акт и Приложение\\12_2026» — модель собрала его на слух) -> [подходящие папки и файлы] по последней части
    пути, ближе — те, у кого и родители похожи на остальные части."""
    parts = [x for x in re.split(r"[\\/]+", str(raw)) if x and not re.fullmatch(r"[A-Za-z]:|~|\.", x)]
    if not parts:
        return []
    last, up = parts[-1], parts[:-1]
    hits = choose(last, "", dirs) or choose(last, "", files) or choose(last, "", dirs, near=True) or choose(last, "", files, near=True)

    like, near = {}, {}

    def kin(x):                                            # файлов тысячи, папок — сотни: родителей одной папки сверяем один раз (ревью: было до 23 с)
        d = os.path.dirname(x[0])
        if d not in near:
            n = 0
            for u in up:
                for w in re.split(r"[\\/]+", d):
                    if w and (u, w) not in like:
                        like[u, w] = bool(rank(u, [(0, w)]) or rank(u, [(0, w)], near=True))
                n += any(like.get((u, w)) for w in re.split(r"[\\/]+", d))
            near[d] = n
        return near[d]
    best = max((kin(x) for x in hits), default=0)
    return [x for x in hits if kin(x) == best]


def places(root, only_root=False, own=()):
    """Где искать: [(вид, папка, «в …»)]. only_root — замок «Файлы: только папка Dewiar». own — подключённые папки («Мои файлы» →
    «Подключить папку»): №1629, 30.12 — Лира читала их для ответов, а файл по имени в них не искала: папка на диске D для неё не существовала."""
    import known_dirs
    out = [("files", Path(root), "в «Моих файлах»"), ("inbox", Path(root) / "Входящие", "во «Входящих»")]
    for k, (ru, where) in KNOWN.items():
        d = None if only_root else known_dirs.resolve(ru, create=False)
        if d is not None:
            out.append((k, Path(d), where))
    for f in () if only_root else own or ():
        p = Path(os.path.expanduser(str(f)))
        if p.is_dir():                                     # «D:\\» целиком — имени у него нет
            out.append(("own", p, f"в папке «{p.name}»" if p.name else f"на диске {p}"))
    return out


# «на диске Д»: буква диска Windows, как её пишет распознавание («С», «Ц», «си» — это C)
_DRIVE = re.compile(r"(?<![а-яёa-z])(?:на|с|из|по)\s+диск[еауи]?\s+[«\"]?(?P<d>[a-zа-яё]|це|си|ди|дэ|де|эф|джи|аш)[»\"]?(?![а-яёa-z])[,\s]*", re.I)
_LETTER = {"с": "C", "ц": "C", "це": "C", "си": "C", "д": "D", "ди": "D", "дэ": "D", "де": "D", "е": "E", "и": "E", "ф": "F", "эф": "F", "г": "G", "джи": "G", "ж": "G",
           "х": "H", "аш": "H", "к": "K", "з": "Z"}


def drive(text):
    """«Найди папку отчёты на диске Д» -> («D», «Найди папку отчёты ») или ("", text)."""
    m = _DRIVE.search(str(text or ""))
    if not m:
        return "", text
    d = m.group("d").lower()
    if d in ("с", "и", "к", "е", "з", "г", "ж") and not re.search(r"[«\"]", m.group(0)) and text[m.end():].strip(" .!?,:\\/"):
        return "", text                                    # «на диске с договорами», «на диске и в облаке» — предлог, а не буква
    d = d.upper() if re.fullmatch(r"[a-z]", d) else _LETTER.get(d, "")
    return (d, (text[:m.start()] + " " + text[m.end():]).strip()) if d else ("", text)


def scan(folder, depth=8, limit=40000, secs=2.0, private=(), inside=""):
    """Файлы и папки внутри (без скрытых и служебных). private — папки, которые не показываем и не открываем нигде: личное
    ассистента, даже когда его папка лежит в «Документах». -> ([(путь, имя, это_папка, время)], всё_ли_просмотрено)."""
    hide = {os.path.normcase(os.path.realpath(x)) for x in private}
    out, q, t0, full = [], [(str(folder), 0)], time.monotonic(), True
    while q:
        d, lvl = q.pop(0)
        try:
            with os.scandir(d) as it:
                for e in it:
                    if e.name.startswith((".", "~$")) or e.name.lower() in SKIP or e.name.lower() in ("desktop.ini", "thumbs.db"):
                        continue
                    if len(out) >= limit or time.monotonic() - t0 > secs:
                        return out, False
                    try:
                        isdir = e.is_dir()
                        if not isdir and not e.is_file():
                            continue                       # канал, сокет, битая ссылка
                        link = e.is_symlink()
                        if hide and (isdir or link):
                            real = os.path.normcase(os.path.realpath(e.path))
                            if any(real == h or real.startswith(h + os.sep) for h in hide):
                                continue
                        if link and inside and not os.path.realpath(e.path).startswith(os.path.realpath(inside) + os.sep):
                            continue                       # замок «только папка Dewiar»: ссылка наружу — тоже наружу
                        out.append((e.path, e.name, isdir, e.stat().st_mtime))
                        if isdir and not link:
                            if lvl < depth:
                                q.append((e.path, lvl + 1))
                            elif depth:
                                full = False               # глубже не ходили — «нет такого» не скажем
                        elif isdir and depth:
                            full = False                   # ссылка на другую папку (часто — другой диск): внутрь не ходили
                    except OSError:
                        full = False
        except FileNotFoundError:
            continue                                       # такой папки нет — и файлов в ней нет
        except OSError:
            full = False                                   # не пустили — «пусто» и «нет такого» не скажем
    return out, full


def collect(where, folder=False, private=(), inside="", secs=2.5):
    """Все файлы (или папки) в местах where — один обход на просьбу, предел времени общий. -> ([(путь, имя, время, «в …»)], всё_ли_просмотрено)."""
    seen, items, full, t0, real = set(), [], True, time.monotonic(), {}
    inbox = next((str(x[1]) + os.sep for x in where if x[0] == "inbox"), "")
    for _k, d, say in where:
        got, ok = scan(d, private=private, inside=inside, secs=max(0.1, secs - (time.monotonic() - t0)))
        full = full and ok
        for path, nm, isdir, at in got:
            if isdir != folder:
                continue
            up = os.path.dirname(path)                     # настоящий путь — по папке: у каждого файла отдельно это секунды
            if up not in real:
                real[up] = os.path.normcase(os.path.realpath(up))
            key = (real[up], nm)
            if key in seen:
                continue
            seen.add(key)
            items.append((path, nm, at, "во «Входящих»" if inbox and path.startswith(inbox) else say))
    return items, full


def choose(name, kind, items, near=False):
    """Подходящие из собранного, новые сверху."""
    if kind:
        items = [x for x in items if os.path.splitext(x[1])[1].lower() in EXTS[kind]]
    if name:
        keep = set(rank(name, [(i, x[1]) for i, x in enumerate(items)], near))
        if near:                                           # «акты приложения 12.26» — папка «Акт и приложение», а в ней «12_2026»: название по пути
            up = lambda x: os.path.basename(os.path.dirname(x[0]))  # noqa: E731
            whole = set(rank(name, [(i, f"{up(x)} {x[1]}") for i, x in enumerate(items)], True, whole=True)) if len(name.split()) > 1 else set()
            bits = re.findall(r"\d+(?:[ ._-]\d+)?|[а-яёa-z]{3,}", name.lower())
            whole = {i for i in whole if any(rank(w, [(0, items[i][1])], True) for w in bits)}      # хоть одно слово — в самом имени, а не только в пути
            keep = whole or keep
        items = [x for i, x in enumerate(items) if i in keep]
    return sorted(items, key=lambda x: -x[2])
