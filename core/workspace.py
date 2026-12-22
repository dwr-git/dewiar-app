"""Рабочая папка ассистента (~/Dewiar, в Windows — «Документы\\Dewiar»): всё, что он делает, лежит обычными файлами.

    Заметки/        — заметки и списки в Markdown (синхронизируются с телефоном — sync.py, и с Obsidian — obsidian.py)
    Знания/, Навыки/ — документы для поиска (knowledge.py) и навыки; Задачи/ — папки задач (tasks.py)
    Лаборатория/    — скрипты, которые он пишет для задач, и их вывод (.log); запуск — lab_run под guard
    Дневник/        — дневник, файл на день ГГГГ-ММ-ДД.md (diary.py); Финансы/ — money.py
    Память/Обо мне.md — что он о вас знает; строки «- факт _(дд.мм.гггг)_» — этот формат разбирает sync.py
    Напоминания.md  — список активных напоминаний (пересобирается сам)
Все пути снаружи проходят через safe(): выйти из папки нельзя. Удаление — только в корзину (guard.trash)."""

import datetime as dt
import json
import logging
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

log = logging.getLogger("dewiar.workspace")

if os.name == "nt":          # Windows: «Документы\Dewiar» (с учётом переноса «Документов» в OneDrive)
    try:
        import winsys
        DEFAULT_DIR = winsys.known_folder("Documents") / "Dewiar"
    except Exception:  # noqa: BLE001
        DEFAULT_DIR = Path.home() / "Documents" / "Dewiar"
else:
    DEFAULT_DIR = Path.home() / "Dewiar"
if os.environ.get("DEWIAR_WORKSPACE_DIR"):     # проверки и переносные установки — своя папка по умолчанию
    DEFAULT_DIR = Path(os.environ["DEWIAR_WORKSPACE_DIR"])
FALLBACK_DIR = Path(os.environ.get("DEWIAR_WORKSPACE_FALLBACK") or (Path.home() / "Dewiar"))
FOLDERS = ("Заметки", "Знания", "Навыки", "Лаборатория", "Дневник", "Память")
MEMORY = Path("Память") / "Обо мне.md"
PERSONA_MEM = Path("Память") / "Персонажи"   # своя память персонажа (0.56, по желанию): «Память/Персонажи/Патрик.md»


def persona_mem_rel(who):
    """Файл своей памяти персонажа по имени (имя — как в «Персонажах»; лишние знаки — прочь). -> Path"""
    name = re.sub(r"[\\/:*?\"<>|\x00-\x1f]+", "", str(who or "")).strip(" .")[:40] or "Персонаж"
    return PERSONA_MEM / f"{name}.md"


def persona_mem_head(who):
    return (f"# Обо мне — память {who}\n\nЧто {who} знает о вас — только для этого персонажа (своя память, студия → «Персонажи»). "
            "Другие персонажи этого не видят. Можно править и стирать — это ваш файл.\n\n")


TEXT_EXT = {".md", ".txt", ".py", ".sh", ".log", ".json", ".csv", ".yaml", ".yml", ".html", ".js", ".toml", ".ini", ".htm", ".svg",
            ".tsv", ".css", ".xml", ".srt", ".vtt", ".ts", ".bat", ".ps1"}
MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября",
          "декабря"]

README = """# Папка Dewiar

Здесь ассистент хранит то, что делает для вас. Это обычные файлы — открывайте, правьте, удаляйте.

- **Заметки** — заметки и списки. Скажите: «Агент, запиши…», «составь список покупок».
- **Лаборатория** — скрипты, которые ассистент пишет для задач, и их вывод. Видно, чем он был занят.
- **Дневник** — его дневник: жизнь рядом с вами. Днём — короткие мысли после разговоров, ночью — запись о прожитом дне и выводы на завтра. Читать удобно в студии: раздел «Душа».
- **Память / Обо мне.md** — что он о вас знает. Читает перед каждым ответом. Лишнее можно просто стереть.
- **Напоминания.md** — активные напоминания, обновляется сам.

Смотреть всё это удобно в студии: раздел «Папка».
"""

MEMORY_HEAD = """# Обо мне

Что ассистент знает о вас. Он читает это перед каждым ответом и дописывает сам, когда узнаёт что-то
важное надолго. Можно править и стирать — это ваш файл.

"""


def fact_parts(fact):
    """Факт → (о чём, что): «Бюджет на мебель для гостиной — 65 тысяч» → («бюджет на мебель для гостиной», «65 тысяч»).
    О чём — до тире, двоеточия или первого числа; не меньше трёх слов (иначе слишком общо, чтобы заменять). Иначе ("", "")."""
    f = re.sub(r"^со слов пользователя:\s*", "", (fact or "").strip(), flags=re.I)
    m = re.match(r"^(.+?)(?:\s+[—–-]\s+|:\s+)(.+)$", f)
    if not m:
        return "", ""
    subj = re.sub(r"[^\w\s]", "", m.group(1).lower().replace("ё", "е")).strip()
    subj = " ".join(subj.split())
    if len(subj.split()) < 3 or re.match(r"(?:в|во|на|к|с|по|до|после|завтра|сегодня|послезавтра|когда|если)\b", subj) \
            or re.search(r"\d|понедельник|вторник|сред|четверг|пятниц|суббот|воскресен", subj):
        return "", ""                              # «в среду в 15:00 — встреча»: планы на разные дни не заменяют друг друга
    return subj, m.group(2).strip()


_DEFAULT_OK = []


_LOOKS_LAT = str.maketrans("СсАаВЕеКкМНОоРрТХхDd", "CcAaBEeKkMHOoPpTXxDd")
_SHELL = {"Desktop": ("desktop", "рабочий стол"), "Documents": ("documents", "документы", "мои документы"),
          "Music": ("music", "музыка"), "Downloads": ("downloads", "загрузки")}


def user_dir(raw):
    """Папка, которую человек вписал или вставил сам (№821, 17.11: «C:\\Users\\777\\Desktop\\Муза» — «такой папки нет»,
    хотя папка есть). Прощаем то, на чём спотыкаются руками: кавычки от «Копировать как путь», %USERPROFILE% и ~, русскую
    «С» в букве диска (раскладка не переключена), рабочий стол и документы, перенесённые в OneDrive или на другой диск.
    -> Path существующей папки или None."""
    s = str(raw or "").strip().strip("\"'«»“”„").strip()
    if not s:
        return None
    s = os.path.expandvars(os.path.expanduser(s))
    if re.match(r"^[^\W\d_]:[\\/]", s):
        s = s[0].translate(_LOOKS_LAT) + s[1:]
    p = Path(s)
    if p.is_dir():
        return p
    try:                                    # …\Desktop\Муза, а рабочий стол на самом деле в OneDrive
        rel = p.relative_to(Path.home())
    except ValueError:
        return None
    head = rel.parts[0].lower() if rel.parts else ""
    for name, alts in _SHELL.items():
        if head == name.lower() or head in alts:
            if os.name == "nt":
                try:
                    import winsys
                    real = winsys.known_folder(name)
                except Exception:  # noqa: BLE001
                    real = None
            else:
                real = None
            for base in [x for x in (real, Path.home() / "OneDrive" / name) if x]:
                q = base.joinpath(*rel.parts[1:])
                if q.is_dir():
                    return q
    return None


def default_dir():
    """Папка по умолчанию, в которую правда можно писать. «Документы» бывают сломаны: перенесены на отключённый диск,
    удалены чистильщиком, ссылка в никуда — тогда FileNotFoundError на каждом шаге (19.10: 342 сбоя синхронизации
    за сутки у одного человека, дневник не пишется). Тогда — ~/Dewiar; один раз сказать в журнале."""
    if _DEFAULT_OK:
        return _DEFAULT_OK[0]
    for i, cand in enumerate((DEFAULT_DIR, FALLBACK_DIR)):
        try:
            cand.mkdir(parents=True, exist_ok=True)
            if cand.is_dir():
                if i:
                    log.warning("Папка «%s» недоступна — рабочая папка Dewiar: %s (сменить — студия → «Папка»)", DEFAULT_DIR, cand)
                _DEFAULT_OK.append(cand)
                return cand
        except OSError as e:
            log.debug("Рабочая папка %s: %s", cand, e)
    return DEFAULT_DIR                                  # ничего не вышло — как раньше (ошибка покажется там, где пишут)


def _note_body(p):
    """Текст заметки без заголовка «# …» и строки с датой — как его записал save_note (для «уже есть»)."""
    try:
        t = p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    t = re.sub(r"^#[^\n]*\n+", "", t.lstrip(), count=1)
    t = re.sub(r"^\*[^*\n]{3,40}\*\n+", "", t, count=1)
    return t.strip()


class WorkspaceError(Exception):
    pass


NOTE_ATT_MAX = 20 * 1048576
NOTE_IMG = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")
NOTE_LINK_RX = re.compile(r"(?:📎\s*)?(!?)\[[^\]\n]*\]\((Вложения/[^)\s]+)\)")    # ссылки на вложения в тексте заметки
# Шапка заметки (Obsidian, перенос из Google Keep и других программ): в начале файла строки «ключ: значение» между
# «---» (или «--»). 28.10, пользователь: «source: Google Keep, id: … — это не то» — шапка показывалась текстом, а в
# списке — «-- source: Google Keep id: …». Теперь она не показывается и не попадает в отрывок; из неё берутся метки
# (tags), цвет (color / «цвет: BROWN») и «закреплено» (pinned) — и при правке в студии сохраняется как была.
FRONT_RX = re.compile(r"\A\ufeff?(-{2,3})[ \t]*\n((?:[ \t]*(?:[\w\-а-яёА-ЯЁ]+[ \t]*:.*|-[ \t].*|)\n)*?)\1[ \t]*(?:\n|\Z)")


# 30.10, №425: «заметки из Google Keep — пропали метки и цвета». До 0.69 заметка, вернувшаяся с телефона, получала
# заголовок «# Название» ПЕРЕД шапкой «---» (sync.py ставил его в начало) — шапка переставала быть шапкой: метки и цвет
# пропадали, а сама шапка показывалась текстом. Такие файлы так и остались на дисках — читаем их и чиним порядок.
HEAD_FRONT_RX = re.compile(r"\A\ufeff?(#[^\n]*)\n(?:[ \t]*\n)*(?=-{2,3}[ \t]*\n)")


def front_first(text):
    """«# Название\n\n---\nшапка\n---\n…» → «---\nшапка\n---\n\n# Название…» (если после шапки свой заголовок уже есть —
    наружный не повторяется). Остальное — как было. -> текст."""
    t = str(text or "")
    h = HEAD_FRONT_RX.match(t)
    if not h:
        return t
    m = FRONT_RX.match(t[h.end():])
    if not m or not m.group(2).strip():
        return t
    front, rest = t[h.end():h.end() + m.end()], t[h.end() + m.end():]
    head = h.group(1).strip()
    if rest.lstrip("\n").startswith("#"):              # после шапки свой заголовок уже есть — наружный был лишним
        return front + rest
    return front + "\n" + head + "\n\n" + rest.lstrip("\n")


def note_front(text):
    """-> (шапка как словарь, текст без шапки). Без шапки — ({}, text). Значения — строки; список меток — tags."""
    text = front_first(text)
    m = FRONT_RX.match(str(text or ""))
    if not m or not m.group(2).strip():
        return {}, str(text or "")
    meta, key = {}, ""
    for line in m.group(2).splitlines():
        li = re.match(r"\s*-\s+(.*)", line)
        if li and key:                                       # список под ключом: tags:\n  - a\n  - b
            meta.setdefault(key + "[]", []).append(li.group(1).strip().strip("\"'"))
            continue
        kv = re.match(r"\s*([\w\-а-яёА-ЯЁ]+)\s*:\s*(.*)", line)
        if kv:
            key = kv.group(1).lower()
            meta[key] = kv.group(2).strip()
    tags = []
    for k in ("tags", "tag", "labels", "метки"):
        raw = meta.get(k + "[]") or [x for x in re.split(r"[,;]", (meta.get(k) or "").strip("[] ")) if x.strip()]
        tags += [str(x).strip().strip("\"'").lstrip("#") for x in raw if str(x).strip()]
    meta = {k: v for k, v in meta.items() if not k.endswith("[]")}
    if tags:
        meta["tags"] = list(dict.fromkeys(tags))
    else:
        meta.pop("tags", None)
    own = str(meta.get("color") or "").strip()            # своя метка цвета (из студии) — важнее «status: цвет: BROWN» из Keep
    col = re.match(r"([A-Za-z_]+)$", own) or re.search(r"(?:^|\b)(?:colou?r|цвет)\s*:?\s*([A-Za-zА-Яа-яЁё_]+)",
                                                        " ".join(f"{k}: {v}" for k, v in meta.items() if isinstance(v, str)))
    if col and col.group(1).upper() not in ("DEFAULT", "NONE", "WHITE"):
        meta["color"] = col.group(1).upper()
    else:
        meta.pop("color", None)
    for k in ("pinned", "archived", "locked"):
        meta[k] = str(meta.get(k) or "").strip().lower() in ("true", "yes", "1", "да")
    return meta, str(text)[m.end():]


# Владелец, 05.11: «в заметках и блокноте иногда информация настолько важная, что переживаю — не сотру ли случайно».
# Замок (locked: true в шапке заметки — поле, которое уходит синхронизацией вместе с текстом): запертую заметку и вкладку
# блокнота нельзя ни изменить, ни удалить — ни руками, ни Лирой (save_note, update_note, списки, удаление, папкой целиком,
# правка с другого устройства). Снять замок — только руками: значок 🔒 в студии, блокноте или на телефоне.
LOCKED_MSG = "заметка заперта — сначала откройте замок"


def _put_text(p, text):
    """Записать заметку: через временный файл (оборванная запись её не испортит), переводы строк — какими были (Windows, Obsidian)."""
    out = str(text or "").replace("\r\n", "\n")
    if p.is_file():
        with open(p, "rb") as f:
            if b"\r\n" in f.read(65536):
                out = out.replace("\n", "\r\n")
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_bytes(out.encode("utf-8"))
    os.replace(tmp, p)


def _locked(p):
    """Заметка с замком (locked: true в шапке) — не меняется и не удаляется ни из студии, ни голосом, пока замок не сняли."""
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            head = f.read(4096)
    except OSError:
        return False
    return bool(note_front(head)[0].get("locked"))


INLINE_TAG_RX = re.compile(r"(?<![\w/#&=\-])#([A-Za-zА-Яа-яЁё][\wА-Яа-яЁё\-/]{1,40})")


def note_tags(meta, body):
    """Метки заметки: из шапки (tags) и #хэштеги в тексте (как в Obsidian); без повторов, в порядке появления."""
    inline = [t for t in INLINE_TAG_RX.findall(re.sub(r"```[\s\S]*?```|`[^`\n]*`|\]\([^)]*\)|https?://\S+", " ", body or ""))]
    return list(dict.fromkeys(list(meta.get("tags") or []) + inline))


_FRONT_KEYS = {"tags": ("tags", "tag", "labels", "метки"), "color": ("color", "цвет"), "pinned": ("pinned",), "archived": ("archived",),
               "locked": ("locked",), "inbox_ok": ("inbox_ok",)}


def note_front_set(text, patch):
    """Поменять в шапке заметки метки, цвет, «закреплено», «в архиве» (patch: tags [..], color «TEAL»|«», pinned, archived) —
    остальное в шапке (source, id, свои поля Obsidian) остаётся как было. Пустая шапка — убирается."""
    text = front_first(str(text or ""))
    m = FRONT_RX.match(text)
    delim, lines, rest = (m.group(1), m.group(2).splitlines(), text[m.end():]) if m and m.group(2).strip() else ("---", [], text)
    drop = {k for name, keys in _FRONT_KEYS.items() if name in patch for k in keys}
    out, skip = [], False
    for line in lines:
        kv = re.match(r"\s*([\w\-а-яёА-ЯЁ]+)\s*:", line)
        if kv:
            skip = kv.group(1).lower() in drop
        elif not re.match(r"\s*-\s", line):
            skip = False
        if not skip and "color" in patch:
            line = re.sub(r"(?:colou?r|цвет)\s*:\s*[A-Za-zА-Яа-яЁё_]+", "", line).rstrip()   # «status: цвет: BROWN» (Keep) — цвет теперь свой
            if re.match(r"\s*[\w\-а-яёА-ЯЁ]+\s*:\s*$", line):
                line = ""
        if not skip and line.strip():
            out.append(line)
    if "tags" in patch and patch["tags"]:
        tags = [str(t).strip().lstrip("#") for t in patch["tags"] if str(t).strip().lstrip("#")]
        if tags:
            out.append("tags: [" + ", ".join(tags) + "]")
    if patch.get("color"):
        out.append("color: " + re.sub(r"[^A-Za-z_]", "", str(patch["color"])).upper())
    for k in ("pinned", "archived", "locked", "inbox_ok"):
        if patch.get(k):
            out.append(f"{k}: true")
    if not out:
        return rest.lstrip("\n")
    return f"{delim}\n" + "\n".join(out) + f"\n{delim}\n" + (rest if rest.startswith("\n") else "\n" + rest)



def _clean_name(name, default="заметка"):
    """Имя файла или папки: без знаков, запрещённых в Windows, без точек и пробелов по краям, до 80 знаков.
    Им же sync.py чистит имена, пришедшие из облака."""
    name = re.sub(r"[\\/:*?\"<>|\x00-\x1f]", " ", (name or "").strip())
    name = re.sub(r"\s+", " ", name).strip(" .")
    return (name or default)[:80]


def _human_date(d=None):
    d = d or dt.datetime.now()
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}, {d:%H:%M}"


def _known(fact, text):
    """Факт уже записан? №1148 (28.11): раньше — «есть ли подстрокой во всём файле», и «Любит кофе» считался известным
    при записи «Не любит кофе». Теперь — по записям (строкам): та же запись, или факт целыми словами внутри записи, и перед
    ним нет «не»/«ни»/«нет»."""
    norm = lambda x: re.sub(r"\s+", " ", re.sub(r"[.!«»\"']", "", x.lower().replace("ё", "е"))).strip()   # noqa: E731
    f = norm(fact)
    if not f:
        return False
    for ln in text.split("\n"):
        m = re.match(r"^\s*(?:[-*] )?([^#\s].*?)(?: _\(\d\d\.\d\d\.\d{4}\)_)?\s*$", ln)   # запись «- …» или строка текста
        if not m:
            continue
        t = norm(m.group(1))
        if t == f:
            return True
        for hit in re.finditer(r"(?<![\w-])" + re.escape(f) + r"(?![\w-])", t):
            before = t[:hit.start()].split()
            if not before or before[-1] not in ("не", "ни", "нет", "никогда"):
                return True
    return False


class Workspace:
    def __init__(self, settings):
        self.s = settings

    @property
    def root(self) -> Path:
        # DEWIAR_WORKSPACE важнее настройки: так проверки не трогают настоящую папку
        p = os.environ.get("DEWIAR_WORKSPACE") or ((self.s.get("workspace", "path") or "").strip() if self.s else "")
        r = Path(os.path.expanduser(p)) if p else default_dir()
        # №309 (пакет 27.10): папка на сетевом диске Z: — safe() отдаёт путь после resolve() (\\сервер\…), а relative_to
        # сравнивал его с «Z:\» — «is not in the subpath», дневник и заметки падали часами. Корень — тоже раскрытый
        try:
            return r.resolve()
        except (OSError, RuntimeError):
            return r

    def ensure(self):
        """Создаёт главные папки, README и «Обо мне», если их нет. -> корень."""
        r = self.root
        for f in FOLDERS:
            (r / f).mkdir(parents=True, exist_ok=True)
        # пакет 02.12 («Синхронизация — PermissionError: … Documents\\Dewiar\\README.md»): «Контролируемый доступ к
        # папкам» Защитника не даёт писать в «Документы» — синхронизация падала целиком из-за подсказки README. Подсказка
        # не обязательна: не записалась — работаем дальше (сами заметки и память при этом сообщат об ошибке как раньше)
        for name, text in (("README.md", README), (MEMORY, MEMORY_HEAD)):
            if not (r / name).exists():
                try:
                    (r / name).write_text(text, encoding="utf-8")
                except OSError as e:
                    if not getattr(self, "_ensure_warned", False):
                        self._ensure_warned = True
                        log.warning("Папка ассистента: не записать %s (%s) — проверьте «Контролируемый доступ к папкам» "
                                    "в Защитнике Windows или выберите другую папку в студии", name, e)
        return r

    @staticmethod
    def _is_dewiar(p: Path) -> bool:
        return (p / "Заметки").is_dir() and (p / "Память").is_dir()

    def move_to(self, target, on_progress=None):
        """Перенести папку ассистента в target с копированием (№538, 04.11: «поставил на диск F, а база — в „Документах“
        на диске C»). Выбрали непустую чужую папку (например, корень диска F) — внутри неё «Dewiar». Там уже папка Dewiar — просто
        переключаемся на неё. Копия — во временную папку рядом, сверка числа файлов и размеров, затем переименование;
        места не хватает или копия не сошлась — ничего не меняется. Старая папка остаётся: удалить её — решает человек.
        -> {"path", "old", "files", "bytes", "switched"} (переключить настройку — дело вызывающего: ws_set_path)."""
        src = self.root
        dst = Path(os.path.expanduser(str(target or "").strip().strip('"')))
        if not str(target or "").strip():
            raise WorkspaceError("укажите папку, куда перенести")
        if not dst.is_absolute():
            raise WorkspaceError("нужен полный путь к папке")
        try:
            dst = dst.resolve()
        except OSError:
            pass
        if dst.exists() and any(dst.iterdir()) and not self._is_dewiar(dst):
            dst = dst / "Dewiar"                        # корень диска или «Мои документы» — внутри неё своя папка
        if dst == src:
            raise WorkspaceError("папка ассистента уже здесь")
        if src in dst.parents or dst in src.parents:
            raise WorkspaceError("новая папка не может быть внутри старой (и наоборот)")
        if dst.exists() and self._is_dewiar(dst):
            return {"path": str(dst), "old": str(src), "files": 0, "bytes": 0, "switched": True}
        if dst.exists() and any(dst.iterdir()):
            raise WorkspaceError(f"в «{dst}» уже что-то есть — выберите пустую папку")
        files = [f for f in src.rglob("*") if f.is_file()] if src.exists() else []
        size = sum(f.stat().st_size for f in files)
        base = dst.parent
        try:
            base.mkdir(parents=True, exist_ok=True)
            free = shutil.disk_usage(str(base)).free
        except OSError as e:
            raise WorkspaceError(f"нет доступа к «{base}»: {e.strerror or e}") from e
        if free < size + 50 * 2 ** 20:
            raise WorkspaceError(f"на диске мало места: нужно {size / 2 ** 20:.0f} МБ, свободно {free / 2 ** 20:.0f} МБ")
        tmp = dst.with_name(dst.name + ".перенос")
        shutil.rmtree(tmp, ignore_errors=True)
        try:
            if src.exists():
                done = [0]

                def cp(a, b):
                    shutil.copy2(a, b)
                    done[0] += 1
                    if on_progress and done[0] % 200 == 0:
                        on_progress(done[0], len(files))
                shutil.copytree(src, tmp, copy_function=cp)
            else:
                tmp.mkdir(parents=True)
            got = [f for f in tmp.rglob("*") if f.is_file()]
            if len(got) < len(files) or sum(f.stat().st_size for f in got) < size:
                raise WorkspaceError(f"копия не сошлась ({len(got)} из {len(files)} файлов) — ничего не меняю")
            if dst.exists():
                dst.rmdir()                                 # пустая — на её место копия
            tmp.rename(dst)
        except OSError as e:
            shutil.rmtree(tmp, ignore_errors=True)
            raise WorkspaceError(f"не получилось скопировать: {e.strerror or e}") from e
        except WorkspaceError:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
        log.info("📁 Папка ассистента перенесена: %s → %s (%d файлов, %.1f МБ)", src, dst, len(files), size / 2 ** 20)
        return {"path": str(dst), "old": str(src), "files": len(files), "bytes": size, "switched": False}

    def safe(self, rel) -> Path:
        """Путь внутри папки ассистента — и никуда больше. resolve() раскрывает «..» и ссылки до проверки,
        поэтому выйти наружу не помогает и символическая ссылка внутри папки."""
        root = self.ensure().resolve()
        raw = str(rel or "").strip()
        if raw.startswith("file://"):                    # модель отдала адрес файла: file:///home/…/Dewiar/Память/…
            from urllib.parse import unquote, urlparse
            raw = unquote(urlparse(raw).path)
        # владелец 01.12: модель прочла заметку по полному пути (/home/…/Dewiar/Память/Разговоры/…md) — путь шёл
        # «внутрь» папки ассистента ещё раз (root/home/…/Dewiar/…) и «файла нет». Полный путь внутри папки — как есть;
        # полный путь, где встречается имя папки ассистента (другой компьютер, другой дом) — его хвост внутри нашей
        if raw.startswith("/") or re.match(r"^[A-Za-z]:[\\/]", raw):
            try:
                ap = Path(raw).resolve()
            except (OSError, ValueError):
                ap = None
            if ap is not None and (ap == root or root in ap.parents):
                return ap
            parts = Path(raw.replace("\\", "/")).parts
            for i in range(len(parts) - 1, -1, -1):
                if parts[i] == root.name and i + 1 < len(parts):
                    cand = (root / Path(*parts[i + 1:])).resolve()
                    if root in cand.parents and cand.exists():
                        return cand
        p = (root / raw.lstrip("/")).resolve()
        if p != root and root not in p.parents:
            raise WorkspaceError("этот путь вне папки ассистента")
        return p

    # ---------- для студии ----------

    def prune_empty(self):
        """Убирает пустые подпапки (заметку перенесли или удалили, модель создала папку и ничего не положила):
        иначе в «Папке» студии копится мусор. Главные папки остаются. -> сколько убрано."""
        root, n = self.ensure(), 0
        for top in FOLDERS:
            base = root / top
            if not base.is_dir():
                continue
            for d in sorted((x for x in base.rglob("*") if x.is_dir()), key=lambda x: -len(x.parts)):
                try:
                    if not any(d.iterdir()):
                        d.rmdir()
                        n += 1
                except OSError:
                    pass
        return n

    def remove_dir(self, rel):
        """Подпапку (не главную и не папку задачи) — в корзину целиком."""
        p = self.safe(rel)
        parts = Path(str(rel)).parts
        if not p.is_dir() or len(parts) < 2:
            raise WorkspaceError("главные папки удалять нельзя — только то, что внутри")
        if parts[0] == "Задачи":
            raise WorkspaceError("папку задачи удаляйте в разделе «Задачи» — там же её план и журнал")
        files = [x for x in p.rglob("*") if x.is_file()]
        held = [x for x in files if x.suffix.lower() == ".md" and _locked(x)]
        if held:
            raise WorkspaceError(f"в папке есть запертые заметки ({len(held)}: «{held[0].stem}»"
                                 f"{'…' if len(held) > 1 else ''}) — сначала откройте замок")
        import guard
        guard.trash([{"path": str(p), "dir": True, "files": len(files), "size": sum(x.stat().st_size for x in files)}])
        return True

    def tree(self, max_items=800):
        """Дерево папки для студии: до max_items элементов и 6 уровней, без скрытых. Попутно убирает пустые подпапки."""
        self.prune_empty()
        root = self.ensure()
        count = [0]

        def walk(d, depth):
            items = []
            try:
                entries = sorted(d.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
            except OSError:
                return items
            for p in entries:
                if p.name.startswith(".") or p.name == "__pycache__" or count[0] >= max_items:
                    continue
                count[0] += 1
                st = p.stat()
                node = {"name": p.name, "path": p.relative_to(root).as_posix(), "mtime": st.st_mtime}
                if p.is_dir():
                    node["type"] = "dir"
                    node["children"] = walk(p, depth + 1) if depth < 6 else []
                else:
                    node["type"] = "file"
                    node["size"] = st.st_size
                items.append(node)
            return items
        return {"root": str(root), "items": walk(root, 0)}

    def _vault_path(self, rel):
        """«obsidian:Путь/Заметка.md» — файл из подключённого хранилища Obsidian (только чтение), не выходя за него.
        vault_fn подставляет ядро."""
        v = self.vault_fn() if getattr(self, "vault_fn", None) else None
        if not v:
            raise WorkspaceError("Obsidian не подключён")
        v = Path(v).resolve()
        p = (v / str(rel)[len("obsidian:"):].lstrip("/")).resolve()
        if v not in p.parents:
            raise WorkspaceError("путь вне хранилища")
        return p

    def read(self, rel, limit=300_000):
        """-> {path, text, size, mtime, truncated} или {…, binary: True} для нетекстовых файлов; PDF и Word — текстом."""
        p = self._vault_path(rel) if str(rel).startswith("obsidian:") else self.safe(rel)
        if not p.is_file():
            raise WorkspaceError("файла нет")
        if p.suffix.lower() in (".pdf", ".docx", ".doc", ".odt", ".xlsx", ".xlsm", ".ods", ".pptx"):   # документы и таблицы (№892) — текстом
            try:
                from knowledge import extract
                text = extract(p)
                return {"path": rel, "text": text[:limit], "size": p.stat().st_size, "mtime": p.stat().st_mtime,
                        "truncated": len(text) > limit, "extracted": True}
            except Exception:  # noqa: BLE001 — текст не извлёкся: покажем как обычный файл
                pass
        if p.suffix.lower() not in TEXT_EXT and p.stat().st_size > 0:
            return {"path": rel, "binary": True, "size": p.stat().st_size, "mtime": p.stat().st_mtime}
        with open(p, "rb") as f:                                   # только начало: файл на гигабайты не читаем целиком
            data = f.read(limit)
        text, cut = data.decode("utf-8", errors="replace"), p.stat().st_size > limit
        return {"path": rel, "text": text, "size": p.stat().st_size, "mtime": p.stat().st_mtime, "truncated": cut,
                "lossy": not cut and text.encode("utf-8") != data}      # не UTF-8 (старая кодировка): показать можно, записывать обратно — нельзя

    # ---------- студия: «Память» — заметки слева, редактор справа ----------

    def write(self, rel, text):
        """Сохранить текст заметки из редактора студии (только текстовые файлы внутри папки ассистента)."""
        p = self.safe(rel)
        if p.suffix.lower() not in (".md", ".txt"):
            raise WorkspaceError("править здесь можно только заметки (.md, .txt)")
        if p.is_dir():
            raise WorkspaceError("это папка")
        if p.is_file() and _locked(p):
            raise WorkspaceError(LOCKED_MSG)
        p.parent.mkdir(parents=True, exist_ok=True)
        _put_text(p, text)
        st = p.stat()
        return {"path": rel, "size": st.st_size, "mtime": st.st_mtime}

    def notes(self, q="", limit=400, rich=False, currency="BYN", only=""):
        """Все заметки (Заметки/**/*.md, и с телефона тоже) — новые сверху; q — слова через пробел, все должны найтись в
        названии или тексте (без учёта регистра и «ё»). -> [{path, title, folder, mtime, size, snippet}] для студии."""
        base = self.safe("Заметки")
        if not base.is_dir():
            return []
        norm = lambda t: str(t or "").lower().replace("ё", "е")
        words = [w for w in norm(q).split() if w]
        out = []
        import notekind
        # rich — для списка студии: вид и «Разобрать» (разбор трат и дат — не на каждый ответ модели); only — одна заметка
        lira = self.lira_notes() if rich else set()
        files = [self.safe(only)] if only else base.rglob("*.md")
        for f in files:
            if not f.is_file():
                continue
            try:
                st = f.stat()
                text = f.read_text(encoding="utf-8", errors="replace")[:200_000]
            except OSError:
                continue
            if HEAD_FRONT_RX.match(text) and st.st_size <= 200_000:      # №425: шапка после заголовка — вернуть наверх
                fixed = front_first(text)
                if fixed != text:
                    try:
                        tmp = f.with_name(f.name + ".tmp")
                        tmp.write_text(fixed, encoding="utf-8")
                        os.replace(tmp, f)
                        os.utime(f, (st.st_atime, st.st_mtime))      # место в списке — прежнее
                        text = fixed
                    except OSError:
                        pass
            meta, text = note_front(text)                  # шапка «---» (Obsidian, Google Keep) — не в отрывок
            body = re.sub(r"^\s*#[^\n]*\n+(\*[^\n]*\*\n+)?", "", text.lstrip()).strip()     # без заголовка и даты
            folder = "/".join(f.relative_to(base).parts[:-1])
            hay = norm(f.stem + "\n" + body + "\n" + folder)
            if words and not all(w in hay for w in words):
                continue
            clean = NOTE_LINK_RX.sub("", body).strip()     # строки-ссылки на вложения — не в отрывок (обрезанная выглядела «![Картинка 16.10…»)
            at = norm(clean).find(words[0]) if words else -1
            snip = clean[max(0, at - 50): max(0, at - 50) + 180] if at > 50 else clean[:180]
            atts = NOTE_LINK_RX.findall(body)              # вложения: первая картинка — миниатюрой в списке
            img = next((u for bang, u in atts if bang), "")
            if img:
                import urllib.parse
                img = (f.parent / urllib.parse.unquote(img)).relative_to(self.root).as_posix()
            out.append({"path": f.relative_to(self.root).as_posix(), "title": f.stem, "mtime": st.st_mtime, "size": st.st_size,
                        "folder": folder, "snippet": re.sub(r"\s+", " ", snip).strip(), "att": len(atts), "img": img,
                        "tags": note_tags(meta, body), "color": meta.get("color", ""), "source": meta.get("source", ""),
                        "pinned": bool(meta.get("pinned")), "archived": bool(meta.get("archived")),
                        "locked": bool(meta.get("locked")),
                        # 1.1.89: вид — значок в списке; «Разобрать» — что Лира записала, но не поняла (core/notekind.py)
                        **({"kind": notekind.kind_of(body, img), "inbox": notekind.inbox_of(f.stem, body, meta, folder, currency, st.st_mtime),
                            "lira": f.relative_to(self.root).as_posix() in lira} if rich else {})})
        out.sort(key=lambda x: (not x["pinned"], -x["mtime"]))          # закреплённые — сверху
        return out[:limit]

    def note_meta(self, rel, patch):
        """Метки, цвет, «закрепить», «в архив» — в шапку заметки (note_front_set). -> заметка для списка."""
        if not str(rel).startswith("Заметки/") or not str(rel).endswith(".md"):
            raise WorkspaceError("это не заметка")
        p = self.safe(rel)
        if not p.is_file():
            raise WorkspaceError("заметки нет")
        try:
            old = p.read_bytes().decode("utf-8").replace("\r\n", "\n")
        except UnicodeDecodeError:                       # cp1251 и т. п.: запись «�» вместо букв испортила бы заметку
            raise WorkspaceError("заметка в старой кодировке — сохраните её в UTF-8 в своей программе, и метки, цвет и замок заработают") from None
        meta, _ = note_front(old)
        full = {"tags": meta.get("tags") or [], "color": meta.get("color", ""), "pinned": meta.get("pinned"), "archived": meta.get("archived"),
                "locked": meta.get("locked"), "inbox_ok": meta.get("inbox_ok")}   # inbox_ok — «Оставить заметкой» (1.1.89)
        full.update({k: v for k, v in (patch or {}).items() if k in full})
        text = note_front_set(old, full)
        st = p.stat()
        _put_text(p, text)
        if not {"tags", "locked"} & set(patch or {}):  # закрепить, цвет — не «правка текста»: место в списке по времени не меняем
            os.utime(p, (st.st_atime, st.st_mtime))      # (замок — новее всего: при встрече правок на двух устройствах он и победит)
        return next((n for n in self.notes(limit=100000) if n["path"] == rel), None)

    # ---------- вложения заметок: фото и файлы рядом с заметкой ----------
    # <папка заметки>/Вложения/<имя заметки>/<файл>; в тексте — строка-ссылка в конце: «![имя](Вложения/…)» для фото,
    # «📎 [имя](Вложения/…)» для файла (пути с %20 — так их понимают и Obsidian, и любой просмотрщик Markdown)

    def note_attach(self, rel, name, data):
        """Положить файл к заметке (только «Заметки/…»). -> {line, path, kind, name}; строку ссылки студия ставит в текст сама."""
        p = self.safe(rel)
        if p.suffix.lower() != ".md" or not p.is_file() or Path(str(rel)).parts[:1] != ("Заметки",):
            raise WorkspaceError("прикреплять можно только к заметке из «Заметок»")
        if _locked(p):
            raise WorkspaceError(LOCKED_MSG)
        if len(data) > NOTE_ATT_MAX:
            raise WorkspaceError(f"файл больше {NOTE_ATT_MAX // 1048576} МБ")
        ext = re.sub(r"[^a-z0-9]", "", Path(str(name or "")).suffix.lower())[:8]
        stem = _clean_name(Path(str(name or "")).stem, "файл")[:60]
        d = p.parent / "Вложения" / _clean_name(p.stem)
        d.mkdir(parents=True, exist_ok=True)
        out, n = d / (stem + ("." + ext if ext else "")), 2
        while out.exists():
            out, n = d / (f"{stem} ({n})" + ("." + ext if ext else "")), n + 1
        out.write_bytes(data)
        link = out.relative_to(p.parent).as_posix().replace("%", "%25").replace(" ", "%20").replace("(", "%28").replace(")", "%29")
        kind = "image" if "." + ext in NOTE_IMG else "file"
        label = out.name.replace("]", ")").replace("[", "(")
        return {"line": (f"![{label}]({link})" if kind == "image" else f"📎 [{label}]({link})"),
                "path": out.relative_to(self.ensure().resolve()).as_posix(), "kind": kind, "name": out.name}

    def note_with_files(self, title, text, files, folder="Напоминания"):
        """Заметка с вложениями одним вызовом (напоминание с картинками: «напомни завтра в 10» + два снимка) —
        «Заметки/<folder>/<title>.md», файлы рядом (note_attach), строки-ссылки в конце текста.
        files — [(имя, байты)]. -> {path, att: [{kind, name, path}]}."""
        rel = self.save_note(title, text, folder, same_ok=False)   # с файлами — своя заметка (ревью 1.1.69)
        lines, att = [], []
        for name, data in list(files)[:12]:
            try:
                r = self.note_attach(rel, name, data)
            except WorkspaceError as e:
                log.info("Вложение «%s» к заметке не легло: %s", name, e)
                continue
            lines.append(r["line"])
            att.append({"kind": r["kind"], "name": r["name"], "path": r["path"]})
        if lines:
            p = self.safe(rel)
            body = p.read_text(encoding="utf-8").rstrip("\n")
            self.write(rel, body + "\n\n" + "\n".join(lines) + "\n")
        return {"path": rel, "att": att}

    def note_atts(self, rel):
        """Вложения заметки по строкам-ссылкам её текста -> [{kind, name, path}] (пути — от корня папки ассистента)."""
        import urllib.parse
        try:
            p = self.safe(rel)
            text = p.read_text(encoding="utf-8", errors="replace")
        except (OSError, WorkspaceError):
            return []
        out = []
        for bang, link in NOTE_LINK_RX.findall(text):
            f = p.parent / urllib.parse.unquote(link)
            if f.is_file():
                out.append({"kind": "image" if bang and f.suffix.lower() in NOTE_IMG else "file", "name": f.name,
                            "path": f.relative_to(self.ensure().resolve()).as_posix()})
        return out

    def note_file(self, rel):
        """Картинка заметки для показа в студии: -> {url: data:…} (до NOTE_ATT_MAX)."""
        import base64
        import mimetypes
        p = self.safe(rel)
        if not p.is_file() or p.suffix.lower() not in NOTE_IMG:
            raise WorkspaceError("это не картинка заметки")
        if p.stat().st_size > NOTE_ATT_MAX:
            raise WorkspaceError("картинка слишком большая для просмотра")
        mt = mimetypes.guess_type(p.name)[0] or "image/png"
        return {"url": f"data:{mt};base64," + base64.b64encode(p.read_bytes()).decode()}

    def new_note(self, title, folder="Заметки", text=""):
        """Новая заметка из студии: в главной папке или внутри «Заметок», со свободным именем. -> путь."""
        folder = folder if folder in FOLDERS or str(folder).startswith("Заметки") else "Заметки"
        base = self.safe(folder)
        base.mkdir(parents=True, exist_ok=True)
        title = _clean_name(title, "Новая заметка")
        p, n = base / f"{title}.md", 2
        while p.exists():
            p, n = base / f"{title} ({n}).md", n + 1
        p.write_text(f"# {p.stem}\n\n*{_human_date()}*\n\n{text}".rstrip() + "\n", encoding="utf-8")
        return p.relative_to(self.ensure()).as_posix()

    def rename(self, rel, title):
        p = self.safe(rel)
        if not p.is_file():
            raise WorkspaceError("файла нет")
        if _locked(p):
            raise WorkspaceError(LOCKED_MSG)
        if rel in (MEMORY.as_posix(), "README.md"):
            raise WorkspaceError("этот файл переименовывать нельзя")
        q = p.with_name(_clean_name(title) + p.suffix)
        if q == p:
            return rel
        if q.exists():
            raise WorkspaceError("заметка с таким названием уже есть")
        p.rename(q)
        return q.relative_to(self.ensure()).as_posix()

    def remove(self, rel):
        """Заметку — в корзину (как всё удаление в Dewiar). «Обо мне» и README не удаляются: без них ломается память."""
        p = self.safe(rel)
        if not p.is_file():
            raise WorkspaceError("файла нет")
        if rel in (MEMORY.as_posix(), "README.md"):
            raise WorkspaceError("этот файл удалять нельзя — его можно только очистить")
        if _locked(p):
            raise WorkspaceError(LOCKED_MSG)
        import guard
        items = [{"path": str(p), "dir": False, "files": 1, "size": p.stat().st_size}]
        att = p.parent / "Вложения" / _clean_name(p.stem)        # вложения заметки — в корзину вместе с ней
        if p.suffix.lower() == ".md" and att.is_dir():
            files = [x for x in att.rglob("*") if x.is_file()]
            items.append({"path": str(att), "dir": True, "files": len(files), "size": sum(x.stat().st_size for x in files)})
        guard.trash(items)
        return True

    # ---------- для ассистента ----------

    # Ревью 1.1.89: «Разобрать» прячет из общего списка только то, что записала Лира (save_note), — свои заметки человека
    # (студия, Obsidian, телефон руками) остаются на месте. Шапку в файл не пишем (Obsidian, синхронизация, старые проверки):
    # список путей — в состоянии программы, последние 1000; переименовали — уже своя
    def _lira_file(self):
        from settings import STATE_DIR
        return Path(STATE_DIR) / "lira_notes.json"

    def lira_notes(self):
        try:
            import json
            return set(json.loads(self._lira_file().read_text(encoding="utf-8")))
        except Exception:  # noqa: BLE001 — нет файла или испорчен: никого не прячем
            return set()

    def _lira_mark(self, rel):
        try:
            import json
            f = self._lira_file()
            old = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else []
            new = [x for x in old if x != rel][-999:] + [rel]
            f.parent.mkdir(parents=True, exist_ok=True)
            tmp = f.with_name(f.name + ".tmp")
            tmp.write_text(json.dumps(new, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, f)
        except Exception:  # noqa: BLE001 — отметка не должна мешать записи заметки
            log.debug("lira_notes: не записал", exc_info=True)

    def save_note(self, title, text, folder="", append=False, same_ok=True):
        """Заметка от ассистента — всегда в «Заметках» (подпапка — по последней части folder). Существующую
        не затирает: append дописывает, иначе создаётся «… (2)». -> путь от корня."""
        base = self.safe("Заметки")
        parts = [x for x in re.split(r"[\\/]+", str(folder or "").strip()) if x.strip()]
        if parts and parts[0] == "Заметки":
            parts = parts[1:]
        # модель в задаче просит положить заметку «в папку задачи» или в другую главную папку — из этого в «Заметках»
        # рождались бы подпапки-двойники «Задачи …»; файлы задачи пишутся в её папку, а заметка — просто в «Заметки»
        # 22.12 (№1543): «Дневник» — папка заметок человека (свой дневник ассистент пишет write_diary), а не «главная»:
        # заметка молча падала в корень «Заметок», человек три раза просил и не находил. И любая папка, что в «Заметках» уже есть
        own = bool(parts) and (parts[-1] == "Дневник" or (base / _clean_name(parts[-1], "разное")).is_dir())
        folder = "" if not parts or (not own and (parts[0] in FOLDERS or parts[0] in ("Задачи", "Финансы"))) else parts[-1]
        if folder:
            base = self.safe(str(Path("Заметки") / _clean_name(folder, "разное")))
        base.mkdir(parents=True, exist_ok=True)
        title = _clean_name(title)
        p = base / f"{title}.md"
        text = (text or "").strip()
        if p.exists() and append and _locked(p):
            raise WorkspaceError(f"«{p.stem}» — {LOCKED_MSG}")
        if p.exists() and append:
            with open(p, "a", encoding="utf-8") as f:
                f.write(f"\n\n*{_human_date()}*\n\n{text}\n")
        else:
            self.note_same = False
            if same_ok and p.exists() and text and _note_body(p) == text:
                # шаг 3 плана: та же заметка второй раз (повтор просьбы, модель вызвала дважды) — уже есть, не «… (2)»
                self.note_same = True                    # для итога действия: «такая уже есть», а не «записал» (ревью 1.1.69)
                return p.relative_to(self.root).as_posix()
            if p.exists():                                   # не затираем: новая заметка с номером
                n = 2
                while (base / f"{title} ({n}).md").exists():
                    n += 1
                p = base / f"{title} ({n}).md"
            p.write_text(f"# {title}\n\n*{_human_date()}*\n\n{text}\n", encoding="utf-8")
            self._lira_mark(p.relative_to(self.root).as_posix())
        return p.relative_to(self.root).as_posix()

    # №516/№517 (пакет 04.11): «сделай краткое описание статьи из заметки и сохрани в мою же заметку» — save_note с
    # append находил заметку только по точному имени в «Заметках» (иначе молча создавал новую), а итог задачи с
    # «Don't.md» проверка читала как «t.md» и считала несуществующим. Теперь заметку находят по названию или пути
    # (find_note) и дописывают в неё (update_note), ответ — однозначный: куда и сколько записано.

    @staticmethod
    def _note_key(name):
        """Название для сравнения: без регистра, «ё», кавычек, вида апострофа и .md на конце."""
        n = str(name or "").strip().replace("ё", "е").replace("Ё", "Е")
        n = re.sub(r"[’‘ʼ`´]", "'", n)
        n = re.sub(r"\.md$", "", n, flags=re.I)
        n = re.sub(r"[«»\"“”„]", "", n)
        return re.sub(r"\s+", " ", n).strip(" .").lower()

    def find_note(self, name):
        """Существующая заметка (.md) по пути («Заметки/…md», как отдаёт find_notes) или по названию — точно, иначе по
        части названия. -> путь от корня. Не нашлась или подходит несколько — WorkspaceError с подсказкой."""
        raw = str(name or "").strip().strip("«»\"")
        if not raw:
            raise WorkspaceError("не сказано, в какую заметку")
        if raw.startswith("obsidian:"):
            raise WorkspaceError("заметки Obsidian Dewiar только читает — сохранить можно в новую заметку (save_note)")
        root = self.ensure().resolve()
        if "/" in raw or "\\" in raw or raw.lower().endswith(".md"):
            for rel in (raw, "Заметки/" + raw.lstrip("/\\")):
                for cand in (rel, rel if rel.lower().endswith(".md") else rel + ".md"):
                    try:
                        p = self.safe(cand)
                    except WorkspaceError:
                        continue
                    if p.is_file() and p.suffix.lower() == ".md":
                        return p.relative_to(root).as_posix()
        key = self._note_key(Path(raw.replace("\\", "/")).name)
        if not key:
            raise WorkspaceError("не сказано, в какую заметку")
        exact, part = [], []
        for p in root.rglob("*.md"):
            rel = p.relative_to(root)
            if any(x.startswith(".") for x in rel.parts) or not p.is_file():
                continue
            k = self._note_key(p.stem)
            if k == key:
                exact.append(p)
            elif len(key) >= 4 and rel.parts[0] == "Заметки" and (key in k or (len(k) >= 6 and k in key)):
                part.append(p)             # рецензия 0.82: по части названия — только «Заметки», не «Память», дневник, «Лаборатория»
        if exact:
            notes = [p for p in exact if p.relative_to(root).parts[0] == "Заметки"] or exact
            best = max(notes, key=lambda p: p.stat().st_mtime)
            return best.relative_to(root).as_posix()
        if len(part) == 1:
            return part[0].relative_to(root).as_posix()
        if part:                           # несколько похожих — не выбираем наугад: путь нужной или новая заметка
            raise WorkspaceError("подходит несколько заметок: " + "; ".join(p.relative_to(root).as_posix() for p in part[:5])
                                 + " — передай путь нужной")
        raise WorkspaceError(f"заметку «{raw}» не нашла — найди её find_notes и передай путь")

    def update_note(self, name, text, mode="append", old_part=""):
        """Дописать в существующую заметку: mode=append — в конец (с датой), top — сразу под заголовком (например,
        «Краткое содержание» над статьёй). Прежний текст не теряется. -> (путь от корня, сколько добавлено знаков, размер)."""
        rel = self.find_note(name)
        p = self.safe(rel)
        if _locked(p):
            raise WorkspaceError(f"«{p.stem}» — {LOCKED_MSG}. Снять замок может только человек (значок 🔒 у заметки); "
                                 "можно сохранить текст в новую заметку (save_note), если он попросит")
        text = (text or "").strip()
        if not text and mode != "edit":
            raise WorkspaceError("нечего дописывать — текст пустой")
        try:                               # рецензия 0.82: не UTF-8 (cp1251) — errors="replace" испортил бы заметку при записи
            old = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            raise WorkspaceError(f"заметка «{p.stem}» не в кодировке UTF-8 (похоже, cp1251) — дописывать не стану, чтобы не "
                                 "испортить её; сохрани текст в новую заметку (save_note) и скажи об этом") from None
        if mode == "edit":                 # №1562: «поправь в заметке…» — заменить названный кусок, остальное как было
            part = (old_part or "").strip()
            if not part:
                raise WorkspaceError("для правки нужен old — прежний кусок текста слово в слово")
            cut = 0                                       # шапка заметки (метки, замок) — не её текст
            if old.startswith("---") and old.find("\n---", 3) > 0:
                cut = old.find("\n---", 3) + 4
            hit = [m.start() for m in re.finditer(re.escape(part), old[cut:])] or [
                m.start() for m in re.finditer(re.sub("[её]", "[её]", re.escape(part).lower()), old[cut:], re.I)]
            if len(hit) != 1:
                raise WorkspaceError(f"не изменено: «{part[:60]}» в заметке «{p.stem}» " + ("встречается несколько раз — возьми подлиннее" if hit
                                                                                            else "нет — прочитай её (find) и возьми слово в слово"))
            new = old[:cut + hit[0]] + text + old[cut + hit[0] + len(part):]
        elif mode == "top":
            body, head = old, ""
            if body.startswith("---"):                           # метки Obsidian (front matter) — остаются сверху
                end = body.find("\n---", 3)
                if end > 0:
                    nl = body.find("\n", end + 4)
                    cut = len(body) if nl < 0 else nl + 1
                    head, body = body[:cut], body[cut:]
            m = re.match(r"\s*# [^\n]*\n", body)
            if m:
                head, body = head + body[:m.end()], body[m.end():]
            new = head + ("\n" if head and not head.endswith("\n\n") else "") + text + "\n\n" + body.lstrip("\n")
        else:
            new = old.rstrip("\n") + f"\n\n*{_human_date()}*\n\n{text}\n"
        p.write_text(new, encoding="utf-8")
        return rel, len(text), len(new)

    def list_add(self, name, items):
        """«Добавь молоко в список покупок» — пункт «- молоко» в заметку-список (создаётся, если нет).
        Уже имеющиеся пункты (без учёта регистра) не дублируются. -> (путь, добавленные пункты)."""
        base = self.safe("Заметки")
        base.mkdir(parents=True, exist_ok=True)
        title = _clean_name(name, "Список")
        p = base / f"{title}.md"
        if p.exists() and _locked(p):
            raise WorkspaceError(f"«{title}» — {LOCKED_MSG}")
        old = p.read_text(encoding="utf-8") if p.exists() else f"# {title}\n\n"
        have = {ln[2:].strip().lower() for ln in old.splitlines() if ln.startswith("- ")}
        new = [i for i in items if i.strip().lower() not in have]
        if new:
            with open(p, "w", encoding="utf-8") as f:
                f.write(old.rstrip("\n") + "\n" + "".join(f"- {i}\n" for i in new))
        return p.relative_to(self.root).as_posix(), new

    def list_items(self, name):
        """Открытые пункты списка («- молоко», «- [ ] хлеб»; отмеченные «[x]» — нет) или None — списка нет (1.1.64: итог
        «добавил» говорит, сколько теперь в списке, — по файлу, а не по памяти модели)."""
        p = self.safe("Заметки") / f"{_clean_name(name, 'Список')}.md"
        try:
            body = p.read_text(encoding="utf-8") if p.is_file() else None
        except (OSError, UnicodeDecodeError):
            body = None
        if body is None:
            return None
        out = []
        for ln in body.splitlines():
            m = re.match(r"\s*[-*•]\s+(?:\[( |x|X)\]\s+)?(.+)", ln)
            if m and not (m.group(1) or " ").strip() and m.group(2).strip():
                out.append(m.group(2).strip())
        return out

    def list_remove(self, name, items):
        """«Вычеркни молоко из списка покупок» — убрать пункты «- молоко» (и «- [ ] молоко») из заметки-списка. Совпадение —
        без учёта регистра, по началу слова («молоко» снимает «молоко 2 л»). -> (путь, вычеркнутые) или None — списка нет."""
        title = _clean_name(name, "Список")
        p = self.safe("Заметки") / f"{title}.md"
        if not p.is_file():
            return None
        if _locked(p):
            raise WorkspaceError(f"«{title}» — {LOCKED_MSG}")
        lines, gone = p.read_text(encoding="utf-8").splitlines(), []
        want = [re.sub(r"\s+", " ", i.strip().lower().replace("ё", "е")) for i in items if i.strip()]
        keep = []
        for ln in lines:
            m = re.match(r"\s*[-*•]\s+(?:\[[ xX]\]\s+)?(.+)", ln)
            it = re.sub(r"\s+", " ", m.group(1).strip().lower().replace("ё", "е")) if m else ""
            hit = next((w for w in want if it == w or it.startswith(w + " ")), None) if m else None
            if hit:
                gone.append(m.group(1).strip())
            else:
                keep.append(ln)
        if gone:
            p.write_text("\n".join(keep).rstrip("\n") + "\n", encoding="utf-8")
        return p.relative_to(self.root).as_posix(), gone

    def find(self, query, limit=8):
        """Простой поиск по .md/.txt папки: слово ищется по основе (без двух последних букв — грубо снимает
        окончания). -> [{path, snippet}] по убыванию числа совпадений."""
        root = self.ensure()
        words = [w for w in re.findall(r"\w+", (query or "").lower()) if len(w) > 2]
        found = []
        for p in root.rglob("*"):
            if not p.is_file() or p.suffix.lower() not in {".md", ".txt"} or any(x.startswith(".") for x in p.parts):
                continue
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            low = (p.stem + " " + text).lower()
            score = sum(low.count(w[:max(3, len(w) - 2)]) for w in words) if words else 1
            if score:
                i = min((low.find(w[:max(3, len(w) - 2)]) for w in words if w[:max(3, len(w) - 2)] in low), default=0)
                snippet = text[max(0, i - 80): i + 220].replace("\n", " ").strip()
                found.append((score, p.relative_to(root).as_posix(), snippet))
        found.sort(key=lambda x: -x[0])
        return [{"path": f, "snippet": s} for _, f, s in found[:limit]]

    # Своя память персонажа (0.56, «Персонажи» → «Своя память»): mem_owner() — имя персонажа, у которого своя память и
    # который сейчас отвечает (ядро ставит), иначе "" — общая «Обо мне». who=None — по mem_owner(), "" — общая, имя — его.
    mem_owner = None

    def _mem(self, who=None):
        if who is None:
            try:
                who = self.mem_owner() if callable(self.mem_owner) else ""
            except Exception:  # noqa: BLE001
                who = ""
        if not who:
            return MEMORY, MEMORY_HEAD
        return persona_mem_rel(who), persona_mem_head(who)

    def remember(self, fact, who=None, replace=None, dates=True, mark_ok=False, src=None):
        """Записать факт (_remember) и его источник: src или, если факт из разговора, — фраза человека (fact_from)."""
        r = self._remember(fact, who, replace, dates, mark_ok)
        if r != "Это я уже знаю.":
            try:
                if src is None and not mark_ok and callable(self.fact_from):
                    src = self.fact_from()
                if src:
                    self._src_save(self._last_fact, src)
            except Exception:  # noqa: BLE001 — источник не записался — факт важнее
                pass
        return r

    def _remember(self, fact, who=None, replace=None, dates=True, mark_ok=False):
        """Дописывает строку в «Обо мне» (или в свою память персонажа) в формате «- факт _(дд.мм.гггг)_» (его разбирает
        _FACT в sync.py). Уже известное (текст есть в файле) не повторяет. dates (1.1.85): «завтра», «в пятницу», «через
        неделю» — датой (memdates.absolute), чтобы и через неделю было понятно; факты из синхронизации — как пришли.
        mark_ok — запись программы (правило человека, синхронизация): метка «Правило:» остаётся; у остальных (модель) — прочь,
        чтобы факт со страницы или из письма не стал командой (ревью 1.1.85).
        replace — часть неверной старой записи
        (№919: «не Харламент, а Харламенко» — старый факт оставался рядом с новым): такие строки заменяются новым фактом.
        -> фраза для ответа."""
        fact = re.sub(r"\s+", " ", (fact or "").strip())
        if not fact:
            raise WorkspaceError("пустой факт")
        if not mark_ok:
            from memrules import unmark
            fact = unmark(fact).strip() or fact
        if dates:
            try:
                from memdates import absolute
                from memtidy import plain
                fact = plain(absolute(fact)) or fact          # и простыми словами: «Пользователь любит кофе» → «Любит кофе»
            except Exception:  # noqa: BLE001 — дата не встала — факт всё равно записываем
                pass
        self._last_fact = fact
        rel, head = self._mem(who)
        p = self.safe(str(rel))
        p.parent.mkdir(parents=True, exist_ok=True)
        old = p.read_text(encoding="utf-8") if p.exists() else head
        rep = re.sub(r"\s+", " ", str(replace or "")).strip().strip(".«»\"'").lower().replace("ё", "е")
        if len(rep) >= 3:
            lines, hit = old.split("\n"), []
            for i, ln in enumerate(lines):
                if ln.strip().startswith("- ") and rep in ln.lower().replace("ё", "е"):
                    hit.append(i)
            if hit:
                import difflib
                fw = set(re.findall(r"[\wё]{3,}", fact.lower()))
                main = max(hit, key=lambda i: len(fw & set(re.findall(r"[\wё]{3,}", lines[i].lower()))))
                lines[main] = f"- {fact} _({dt.date.today():%d.%m.%Y})_"      # самая похожая строка — целиком новым фактом
                # в других записях то же неверное слово («Аня учится в 5 классе») — меняем только слово, факт не теряем
                cand = [w for w in re.findall(r"[\wё-]{3,}", fact) if w.lower() != rep]
                new_w = max(cand, key=lambda w: difflib.SequenceMatcher(None, w.lower(), rep).ratio(), default="")
                fixed = 0
                if new_w and difflib.SequenceMatcher(None, new_w.lower(), rep).ratio() >= 0.5:
                    for i in hit:
                        if i != main:
                            lines[i] = re.sub(re.escape(str(replace).strip().strip(".«»\"'")), new_w, lines[i], flags=re.I)
                            fixed += 1
                p.write_text("\n".join(lines), encoding="utf-8")
                self.mem_changed()
                return "Исправил: старая запись заменена." + (f" Поправил и в других записях ({fixed})." if fixed else "")
        if _known(fact, old):
            return "Это я уже знаю."
        subj, val = fact_parts(fact)
        if subj:                                   # «Бюджет на мебель — 70 тысяч» после «— 50 тысяч»: обновить, а не копить
            lines = old.split("\n")
            for i, ln in enumerate(lines):
                m = re.match(r"^- (.+?)(?: _\(\d\d\.\d\d\.\d{4}\)_)?\s*$", ln.strip())
                if not m:
                    continue
                o_subj, o_val = fact_parts(m.group(1))
                if o_subj != subj or not o_val:
                    continue
                hist = re.search(r"\(раньше: (.+?)(?:; менял\w* \d+ раз\w*)?\)\s*\.?$", o_val)
                was = re.sub(r"\s*\(.*\)\s*\.?$", "", o_val).rstrip(" .")        # значение без пояснений в скобках
                chain = (hist.group(1).split(" → ") if hist else []) + [was]
                body = re.sub(r"\s*\(.*\)\s*\.?$", "", fact).rstrip(" .")       # пояснения модели в скобках — история их заменяет
                if re.sub(r"\s*\(.*\)\s*$", "", fact_parts(body)[1]).rstrip(" .") == was:
                    return "Это я уже знаю."
                prev = " → ".join(chain)
                n = len(chain)
                word = "раза" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "раз"
                lines[i] = f"- {body} (раньше: {prev}; менялось {n} {word}). _({dt.date.today():%d.%m.%Y})_"
                p.write_text("\n".join(lines), encoding="utf-8")
                self.mem_changed()
                return f"Обновил (раньше: {prev})."
        if not p.exists():
            p.write_text(head, encoding="utf-8")
        with open(p, "a", encoding="utf-8") as f:
            f.write(f"- {fact} _({dt.date.today():%d.%m.%Y})_\n")
        return "Запомнил." + (f" Старой записи с «{replace}» не нашёл — добавил новую." if len(rep) >= 3 else "")

    def memory_get(self, who=None):
        rel, head = self._mem(who)
        p = self.safe(str(rel))
        text = p.read_text(encoding="utf-8") if p.exists() else head
        return text[len(head):] if text.startswith(head) else text

    mem_rev = 0                                    # растёт, когда «Обо мне» переписали (забыть, правка) — снимки справки прочь

    # ---------- источник факта (1.2.13): «откуда ты это знаешь?» — словами человека и датой ----------
    fact_from = None                                   # движок: () -> {"said": просьба, "via": где} или None

    def _src_path(self):
        return self.safe(str(Path("Память") / ".источники.json"))

    @staticmethod
    def _src_key(fact):
        t = re.sub(r"\s*_\(\d\d\.\d\d\.\d{4}\)_\s*$", "", re.sub(r"^- ", "", str(fact or "").strip()))
        return re.sub(r"\s*\(раньше: .*\)\s*\.?$", "", t).strip(" .").lower().replace("ё", "е")

    def fact_sources(self):
        try:
            d = json.loads(self._src_path().read_text(encoding="utf-8"))
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def sources_restore(self, old):
        """Вернули забытое («верни») — и фразы-источники вернувшихся фактов."""
        self._src_save(back=old)

    def _src_save(self, fact=None, src=None, back=None):
        """Записать источник факта и убрать источники забытых: «забудь» стирает и фразу, из которой он взят."""
        d = self.fact_sources()
        d = dict(back or {}, **d)
        if fact is None and not d:
            return
        if fact and src and (src.get("said") or src.get("via")):
            d[self._src_key(fact)] = {"at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "said": re.sub(r"\s+", " ", str(src.get("said") or ""))[:200], "via": str(src.get("via") or "")[:20]}
        alive = set()
        for p in list(self.safe("Память").glob("*.md")) + list(self.safe(str(PERSONA_MEM)).glob("*.md")):
            try:
                alive |= {self._src_key(ln) for ln in p.read_text(encoding="utf-8").splitlines() if ln.startswith("- ")}
            except OSError:
                pass
        d = {k: v for k, v in d.items() if k in alive}
        p = self._src_path()
        try:
            if d:
                p.parent.mkdir(parents=True, exist_ok=True)
                tmp = p.with_name(p.name + ".tmp")
                tmp.write_text(json.dumps(d, ensure_ascii=False, indent=0), encoding="utf-8")
                os.replace(tmp, p)
            elif p.exists():
                p.unlink()
        except OSError:
            pass

    def mem_changed(self):
        """«Обо мне» переписали не дописыванием (забыть факт, правка в студии, удаление с телефона): снимки личной
        справки в разговоре (Engine._profile_snap) пересобираются — забытое больше не уходит модели (рецензия 0.87)."""
        self.mem_rev = int(getattr(self, "mem_rev", 0) or 0) + 1
        self._src_save()

    DOCS = Path("Память") / "Документы"

    def memory_attach(self, src, text="", name=None):
        """«Запомни это» с вложением (1.1.85 «Память», шаг 4): файл — в «Память/Документы» (рядом — его текст .md, чтобы
        поиск по памяти находил документ по словам из него), в «Обо мне» — строка, что такой документ есть. -> путь
        документа относительно папки ассистента."""
        src = Path(src)
        name = Path(str(name or src.name)).name or "документ"
        d = self.safe(str(self.DOCS))
        d.mkdir(parents=True, exist_ok=True)
        dst, n = d / name, 2
        while dst.exists():
            if dst.read_bytes() == src.read_bytes():
                break                                   # тот же файл второй раз — не копим
            dst, n = d / f"{Path(name).stem} ({n}){Path(name).suffix}", n + 1
        if not dst.exists():
            shutil.copyfile(src, dst)
        body = (text or "").strip()
        if body and dst.suffix.lower() not in (".md", ".txt"):
            (d / f"{dst.name}.md").write_text(f"# {dst.name}\n\nДокумент из разговора, сохранён в память {dt.date.today():%d.%m.%Y}.\n\n"
                                              + body[:200_000] + "\n", encoding="utf-8")
        kind = "фото" if dst.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".heic") else "документ"
        self.remember(f"В памяти {kind} «{dst.name}» (Память/Документы)", who="", dates=False)
        return dst.relative_to(self.root).as_posix()

    PAST = Path("Память") / "Было.md"
    PAST_HEAD = ("# Было\n\nПрошедшие события из «Обо мне»: ночная уборка переносит их сюда, когда день прошёл. Лира находит их "
                 "поиском по памяти («когда у мамы была операция?»), но в каждый разговор они больше не идут.\n\n")

    def memory_tidy(self, today=None):
        """Ночная уборка «Обо мне» (1.1.85, memtidy.tidy): прошедшее — в «Было», повторы и противоречия — одним фактом с
        историей, простые слова. Перед уборкой — копия файла (STATE_DIR/memory_backup, 7 последних). -> изменения
        {past, dupes, merged, plain} (+ refused — уборка не сделана: убрала бы слишком много)."""
        import memtidy
        rel, head = self._mem("")
        p = self.safe(str(rel))
        if not p.exists():
            return {}
        full = p.read_text(encoding="utf-8")
        body = full[len(head):] if full.startswith(head) else full
        r = memtidy.tidy(body, today)
        ch = r.get("changes") or {}
        if r.get("refused"):
            log.info("🧹 память: уборка не сделана — убрала бы %s фактов, так не бывает", r["refused"])
            return dict(ch, refused=r["refused"])
        if not any(ch.values()):
            return ch
        try:
            from settings import STATE_DIR
            bdir = Path(STATE_DIR) / "memory_backup"
            bdir.mkdir(parents=True, exist_ok=True)
            (bdir / f"Обо мне {dt.date.today():%Y-%m-%d}.md").write_text(full, encoding="utf-8")
            for old in sorted(bdir.glob("Обо мне *.md"))[:-7]:
                old.unlink()
        except Exception as e:  # noqa: BLE001 — без копии не убираем
            log.info("🧹 память: копия не сделана (%s) — уборку пропускаю", e)
            return {}
        if r["past"]:
            pp = self.safe(str(self.PAST))
            pp.parent.mkdir(parents=True, exist_ok=True)
            was = pp.read_text(encoding="utf-8") if pp.exists() else self.PAST_HEAD
            pp.write_text(was.rstrip("\n") + "\n" + "\n".join(r["past"]) + "\n", encoding="utf-8")
        p.write_text((head if full.startswith(head) else "") + r["body"].strip("\n") + "\n", encoding="utf-8")
        self.mem_changed()
        log.info("🧹 память: %s", ch)
        return ch

    def memory_set(self, body, who=None):
        body = (body or "").strip()
        rel, head = self._mem(who)
        p = self.safe(str(rel))
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(head + (body + "\n" if body else ""), encoding="utf-8")
        self.mem_changed()
        return True

    def memory_text(self, limit=2500, who=None):
        """«Обо мне» без шапки — для подсказки модели; при переполнении остаются последние limit знаков (новое важнее)."""
        rel, _ = self._mem(who)
        try:
            text = (self.root / rel).read_text(encoding="utf-8")
        except OSError:
            return ""
        body = text.split("\n\n", 2)[-1] if text.startswith("# Обо мне") else text
        body = body.strip()
        return body[-limit:] if len(body) > limit else body

    def diary(self, entry, who=""):
        """Дневная запись «### ЧЧ:ММ · кто» в файл сегодняшнего дня. -> путь."""
        entry = (entry or "").strip()
        if not entry:
            raise WorkspaceError("пустая запись")
        now = dt.datetime.now()
        p = self.safe(str(Path("Дневник") / f"{now:%Y-%m-%d}.md"))
        new = not p.exists()
        with open(p, "a", encoding="utf-8") as f:
            if new:
                f.write(f"# Дневник — {now.day} {MONTHS[now.month - 1]} {now.year}\n")
            f.write(f"\n### {now:%H:%M}{' · ' + who if who else ''}\n\n{entry}\n")
        return p.relative_to(self.root).as_posix()

    def diary_night(self, day, got, head):
        """Ночная запись о дне — раздел «## head» в файле того дня; повторная («записать сейчас», потом ночью)
        заменяет прежнюю. head начинается с «🌙» (NIGHT_HEAD в diary.py) — по нему diary_days находит её."""
        p = self.safe(str(Path("Дневник") / f"{day:%Y-%m-%d}.md"))
        text = p.read_text(encoding="utf-8") if p.exists() else f"# Дневник — {day.day} {MONTHS[day.month - 1]} {day.year}\n"
        text = re.sub(r"\n## " + re.escape(head) + r".*?(?=\n### \d|\n## |\Z)", "", text, flags=re.S).rstrip() + "\n"
        title = (f" · «{got['title']}»" if got.get("title") else "") + (f" {got['mood']}" if got.get("mood") else "")
        sec = f"\n## {head}{title}\n\n{got['text'].strip()}\n"
        if got.get("tomorrow"):
            sec += "\n**На завтра:**\n" + "".join(f"- {x}\n" for x in got["tomorrow"])
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text + sec, encoding="utf-8")
        return p.relative_to(self.root).as_posix()

    def diary_days(self, titles=None):
        """Дни дневника для студии: дата, заголовок и настроение ночной записи, сколько записей, начало текста."""
        titles, out = titles or {}, []
        d = self.ensure() / "Дневник"
        for p in sorted(d.glob("*.md"), reverse=True):
            try:
                day = dt.date.fromisoformat(p.stem)
                text = p.read_text(encoding="utf-8")
            except (ValueError, OSError):
                continue
            body = re.sub(r"^# .*\n", "", text).strip()
            night = re.search(r"^## 🌙[^\n]*\n+(.+?)(?:\n\n|\Z)", body, re.M | re.S)
            first = night.group(1) if night else re.sub(r"^#+ .*$", "", body, flags=re.M).strip().split("\n\n")[0]
            t = titles.get(day.isoformat()) or {}
            out.append({"day": day.isoformat(), "path": p.relative_to(self.root).as_posix(), "title": t.get("title", ""),
                        "mood": t.get("mood", ""), "who": t.get("who", ""), "night": bool(night), "count": len(re.findall(r"^(?:### |## 🌙)", body, re.M)),
                        "preview": re.sub(r"\s+", " ", first)[:220], "text": text})
        return out[:120]

    def lab_write(self, name, content):
        """Файл в «Лаборатории» (скрипты — сразу исполняемые). -> путь."""
        name = str(name or "").strip().lstrip("/")
        if not name or ".." in Path(name).parts:
            raise WorkspaceError("нужно имя файла")
        p = self.safe(str(Path("Лаборатория") / name))
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content or "", encoding="utf-8")
        if p.suffix in (".sh", ".py"):
            p.chmod(0o755)
        return p.relative_to(self.root).as_posix()

    def _lab_env(self, lab):
        """Окружение скриптов лаборатории: guard подкладывает sitecustomize через PYTHONPATH, и Python-скрипт может
        удалять файлы только в лаборатории и во временной папке (DEWIAR_ALLOW_DEL). Вывод — в UTF-8."""
        import tempfile
        import guard
        lab_root = self.root / "Лаборатория"
        try:
            from settings import STATE_DIR
            pp = guard.site_dir(STATE_DIR)
        except Exception:  # noqa: BLE001
            pp = guard.site_dir(Path(tempfile.gettempdir()) / "dewiar-guard")
        old = os.environ.get("PYTHONPATH", "")
        return dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PYTHONPATH=pp + (os.pathsep + old if old else ""),
                    DEWIAR_ALLOW_DEL=os.pathsep.join([str(lab_root.resolve()), os.path.realpath(tempfile.gettempdir())]))

    def lab_run(self, name, args="", timeout=120):
        """Запускает скрипт лаборатории (папка скрипта — рабочая), вывод пишет рядом в «имя.log».
        -> {code, output (последние 4000 знаков), log}; code -1 — остановлен по timeout."""
        p = self.safe(str(Path("Лаборатория") / str(name or "").lstrip("/")))
        if not p.is_file():
            raise WorkspaceError(f"в лаборатории нет файла {name}")
        win = os.name == "nt"
        py = sys.executable
        if win and py.lower().endswith("pythonw.exe"):          # у pythonw нет консоли и вывода — берём python.exe рядом
            py = py[:-len("pythonw.exe")] + "python.exe"
        if p.suffix == ".py":
            cmd = [py, str(p)]
        elif p.suffix == ".sh" and (not win or shutil.which("bash")):
            cmd = ["bash", str(p)]
        elif win and p.suffix == ".ps1":
            cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(p)]
        elif win and p.suffix in (".bat", ".cmd"):
            cmd = ["cmd", "/c", str(p)]
        else:
            raise WorkspaceError("запускать можно .py, .ps1 и .bat" if win else "запускать можно .py и .sh")
        import shlex
        cmd += shlex.split(args or "")
        try:
            r = subprocess.run(cmd, cwd=str(p.parent), capture_output=True, text=True, timeout=timeout,
                               encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL,
                               env=self._lab_env(p.parent), creationflags=0x08000000 if win else 0)   # CREATE_NO_WINDOW: без мелькающей консоли
            out, code = (r.stdout + ("\n" + r.stderr if r.stderr else "")).strip(), r.returncode
        except subprocess.TimeoutExpired as e:
            out, code = f"{(e.stdout or '')}\nОстановлено: дольше {timeout} с".strip(), -1
        log_path = p.with_suffix(p.suffix + ".log")
        log_path.write_text(f"$ {' '.join(cmd[1:])}\n# {_human_date()}, код {code}\n\n{out}\n", encoding="utf-8")
        return {"code": code, "output": out[-4000:], "log": log_path.relative_to(self.root).as_posix()}

    def sync_reminders(self, items):
        """Пересобирает «Напоминания.md» — только для чтения (в Obsidian он идёт в одну сторону, ONE_WAY)."""
        try:
            lines = ["# Напоминания", "", "Обновляется само. Отменить: «Агент, отмени напоминание …».", ""]
            for x in sorted(items, key=lambda i: i.get("at", "")):
                try:
                    when = _human_date(dt.datetime.fromisoformat(x["at"]))
                except (KeyError, ValueError):
                    when = x.get("at", "")
                try:
                    from when import describe_repeat
                    rep = describe_repeat(x.get("repeat"))
                except Exception:  # noqa: BLE001
                    rep = ""
                lines.append(f"- **{when}** — {x.get('text', '')}" + (f" _({rep})_" if rep else "") +
                             (" _(на паузе)_" if x.get("paused") else ""))
            if not items:
                lines.append("_Сейчас напоминаний нет._")
            (self.ensure() / "Напоминания.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        except OSError as e:
            log.warning("Напоминания.md не обновлён: %s", e)
