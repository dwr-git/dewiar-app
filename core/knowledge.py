"""Знания на этом компьютере: документы пользователя в папке «Знания» (внутри папки ассистента).

Без сервера и без интернета: текст достаётся из файлов (.md .txt .html .pdf .docx .odt .csv; extract() берёт и
workspace.read), режется на отрывки ~900 знаков с нахлёстом 150 и ищется по словам (BM25 со своим грубым русским
«стеммингом» — отрезаем окончания; он не тот же, что в recall.py). В индексе — отрывки текста, а не слова: основы
считаются при каждом поиске. Индекс хранится в STATE_DIR/knowledge.json (входит в резервную копию) и пересчитывается
только для изменившихся файлов (по времени и размеру).
"""

import html
import json
import logging
import math
import os
import re
import subprocess
import threading
import time
import zipfile
from pathlib import Path

log = logging.getLogger("dewiar.knowledge")
FOLDER = "Знания"
EXTS = {".md", ".txt", ".html", ".htm", ".pdf", ".docx", ".doc", ".odt", ".csv", ".xlsx", ".xlsm", ".ods", ".pptx"}   # таблицы и слайды — №892
CHUNK, OVERLAP = 900, 150
SCAN_WAIT = "скан без текстового слоя — распознается, когда поставлено распознавание текста"
MAX_FILE = 60 * 1024 * 1024
README = """# Знания

Положите сюда свои документы — инструкции, договоры, регламенты, книги, конспекты.
Ассистент найдёт в них ответ, когда вы спросите: «что в моих документах про отпуск?».

Подходят: PDF, Word (.docx и старый .doc), OpenOffice (.odt), текст (.txt, .md), веб-страницы (.html), таблицы .csv.
Всё остаётся на этом компьютере. Папки внутри — можно.
"""

_STEMS = {}


def stem(w):
    """Основа слова: русские — алгоритмом Snowball (rustem.py, замер 19.11 на 12 книгах), остальные — как есть."""
    w = w.lower().replace("ё", "е")
    r = _STEMS.get(w)
    if r is None:
        import rustem
        r = rustem.stem(w) if len(w) > 2 and re.match(r"[а-я]", w) else w
        if len(_STEMS) < 500_000:
            _STEMS[w] = r
    return r


# слова вопроса, которые ничего не ищут («как звали кучера Чичикова?» — искать «кучер», «Чичиков», а не «как», «звали»)
QSTOP = set("""как кто что чем чего кого кому где куда когда почему зачем какой какая какое какие каким какую каком каких
звали зовут называлась назывался называлось назывались называли был была было были это эта этот эти тот та то те
его ее их ему ей им из на по за под над при для про без до от у о об в во с со к ко и а но или ли же бы не ни да нет
вот там тут свой своей свою своего себя сам сама очень все вся всё мне меня мой моя мои ты тебя твой вы вас ваш
скажи расскажи подскажи напомни объясни можешь пожалуйста ли""".split())


_HEAD_RX = re.compile(r"^(?:#{1,3}\s+\S|(?:глава|часть|книга|раздел|chapter|part)\s+[\wIVXLCё-]+)", re.I)
_ROMAN_RX = re.compile(r"^[IVXLC]{1,7}\.?$")


def _qstop():
    global _QSTEMS
    if _QSTEMS is None:
        _QSTEMS = frozenset(QSTOP | {stem(w) for w in QSTOP})
    return _QSTEMS


_QSTEMS = None


def words(text):
    return [stem(w) for w in re.findall(r"[\wё]+", text.lower()) if len(w) > 1]


# ---------- извлечение текста ----------

def _xml_text(xml, para_tag):
    """Текст из XML документа Word/ODT: конец абзаца para_tag — перевод строки, прочие теги — прочь."""
    xml = re.sub(rf"</{para_tag}>", "\n", xml)
    return html.unescape(re.sub(r"<[^>]+>", "", xml))


TEXT_MAX = 32 << 20            # текст документа — не больше (огромный .txt или распакованный XML не съедает память)


def _head(p, cap=None):
    """Начало файла — не больше cap байт (без чтения целиком)."""
    with open(p, "rb") as f:
        return f.read(cap or TEXT_MAX)


def extract(p: Path, ocr=None, info=None, partial=False) -> str:
    """Текст документа; незнакомый формат — "". PDF — через pypdf (если не установлен — RuntimeError), до 500 страниц.
    Страницы-сканы (без текстового слоя, идея №68): ocr=None — пусто, как раньше (info["scan"] = True — пометка для
    распознавания позже); ocr="local" — распознать локальным движком (ocr.py), если он есть; ocr=функция модели со
    зрением — локальным, а нет его — моделью."""
    ext = p.suffix.lower()
    if not p.is_file():                                   # FIFO, устройство: чтение повисло бы навсегда
        return ""
    if ext in (".md", ".txt", ".csv"):
        return _head(p).decode("utf-8", errors="replace")
    if ext in (".html", ".htm"):
        t = _head(p).decode("utf-8", errors="replace")
        t = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", t)
        t = re.sub(r"(?i)<br\s*/?>|</p>|</h\d>|</li>|</div>|</tr>", "\n", t)
        return html.unescape(re.sub(r"<[^>]+>", " ", t))
    if ext in (".docx", ".odt"):
        from quality import zip_bomb
        with zipfile.ZipFile(p) as z:
            why = zip_bomb(z)
            if why:                                       # третья рецензия выпуска 5: «Папка» и «Знания» — без бомб
                raise ValueError(f"архив документа подозрительный ({why}) — текст не извлекаю")
            with z.open("word/document.xml" if ext == ".docx" else "content.xml") as f:
                xml = f.read(TEXT_MAX)
        return _xml_text(xml.decode("utf-8", "replace"), "w:p" if ext == ".docx" else "text:p")
    if ext == ".doc":                                     # №1190: старый Word 97–2003 — свой разбор (msdoc.py)
        import msdoc
        try:
            return msdoc.text(p)
        except msdoc.DocError as e:
            raise ValueError(f"«{p.name}»: {e}") from None
    if ext in (".xlsx", ".xlsm", ".ods", ".pptx", ".xls"):   # №892 (.xls — понятная просьба пересохранить): таблицы Excel и слайды — текстом (sheets.py)
        import sheets
        return sheets.text(p)
    if ext == ".pdf":
        import pdftext                                    # pypdf — в отдельном процессе с пределами (PDF-бомба)
        pages = pdftext.pages(p, limit=500, cap=TEXT_MAX, partial=partial)
        import ocr as _ocr
        if _ocr.mostly_scan(pages):                       # скан, а не обычный PDF с пустой страницей
            if info is not None:
                info["scan"] = True
            if ocr:
                vision = ocr if callable(ocr) else None
                if _ocr.can(vision):
                    res = _ocr.ocr_pdf_ex(p, vision=vision)
                    if info is not None:
                        info.update(ocr_pages=res["ocr_pages"], ocr_error=res["error"], ocr_engine=res["engine"])
                    if res["ocr_pages"] or not res["error"]:
                        if info is not None:
                            info["scan"] = "done"
                        return res["text"]
        return "\n".join(pages)
    return ""


def chunks(text):
    """Отрывки до CHUNK знаков, конец — по абзацу или предложению во второй половине; соседние перекрываются
    на OVERLAP, чтобы ответ на стыке не потерялся."""
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    out, i = [], 0
    while i < len(text):
        end = min(len(text), i + CHUNK)
        if end < len(text):                                   # режем по абзацу или предложению
            cut = max(text.rfind("\n\n", i + CHUNK // 2, end), text.rfind(". ", i + CHUNK // 2, end))
            if cut > 0:
                end = cut + 1
        piece = text[i:end].strip()
        if piece:
            out.append(piece)
        if end >= len(text):
            break
        i = max(end - OVERLAP, i + 1)                         # i + 1 — чтобы не зациклиться на коротком отрывке
    return out


# Свои папки (идея 16.10: «поиск по любым папкам»): кроме «Знаний» — папки, которые человек выбрал в студии (Документы,
# рабочая папка…). В индексе их файлы — под ключом «@<полный путь>»; индексируются в фоне (watch), с пределами, чтобы
# не перемалывать весь диск: не больше FOLDER_FILES файлов на папку, файл до EXTRA_MAX, всего до EXTRA_CHUNKS отрывков;
# служебные и скрытые папки пропускаются. Поиск — тот же, по всем сразу; у результата есть key, им открывают файл.
SKIP_DIRS = {"node_modules", "__pycache__", "venv", "site-packages", "AppData", "Library", "$RECYCLE.BIN",
             "System Volume Information", "Windows", "Program Files", "Program Files (x86)", "snap", "go", "target"}
# 15.12 (письмо человека: «ограничение 4000 файлов на папку — приходится дробить папки»): предел на папку ничего не берёг —
# раздробленная папка обходила его, а настоящий предел — всего текста (EXTRA_CHUNKS). На папку — 20 000 (от обхода всего диска)
FOLDER_FILES, EXTRA_MAX, EXTRA_CHUNKS = 20000, 30 * 1024 * 1024, 80000


class Knowledge:
    def __init__(self, workspace, index_path, folders=None, extra=None):
        self.ws, self.index_path = workspace, Path(index_path)
        self.folders = folders or (lambda: [])   # -> [полный путь своей папки, …] (настройка knowledge.folders)
        self.extra = extra or (lambda: [])       # -> папки знаний персонажей (27.10): индексируются, но в общий поиск не идут
        self._lock = threading.Lock()
        self.index = self._load()          # rel | «@полный путь» -> {"mtime", "size", "chunks": [..], "error"}
        self._tok = {}                     # ключ -> [основы слов каждого отрывка]: не считать их заново на каждый поиск
        self.fstate = {}                   # своя папка -> {files, indexed, skipped, busy, error}
        self.kick = threading.Event()
        self.folders_t = 0.0                   # когда свои папки последний раз сверялись (time.time)
        self.folders_done = threading.Event()  # сверка закончилась — поиск, который её ждал, идёт дальше

    @property
    def root(self):
        """Папка «Знания»; при первом обращении кладёт в неё «О папке.md» с объяснением (в индекс он не входит)."""
        d = self.ws.root / FOLDER
        if not (d / "О папке.md").exists():
            d.mkdir(parents=True, exist_ok=True)
            (d / "О папке.md").write_text(README, encoding="utf-8")
        return d

    def _load(self):
        try:
            return json.loads(self.index_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save(self):
        try:
            self.index_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.index_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.index, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.index_path)
        except OSError as e:
            log.warning("Индекс знаний не сохранён: %s", e)

    def files(self):
        root = self.root
        out = []
        for p in sorted(root.rglob("*")):
            if p.is_file() and p.suffix.lower() in EXTS and not any(x.startswith(".") for x in p.relative_to(root).parts) \
                    and p.name != "О папке.md":
                out.append(p)
        return out

    def has_files(self):
        """Есть ли где искать: файлы в «Знаниях» или уже прочитанные файлы своих папок."""
        try:
            return bool(self.files()) or any(k.startswith("@") for k in self.index)
        except OSError:
            return False

    def refresh(self):
        """Пересчитать отрывки для новых и изменившихся файлов, забыть удалённые. -> сколько файлов обработано.
        Ошибка чтения файла не прерывает остальные — она остаётся в записи индекса (её видно в списке студии)."""
        with self._lock:
            root, seen, changed = self.root, set(), 0
            for p in self.files():
                rel = p.relative_to(root).as_posix()
                seen.add(rel)
                st = p.stat()
                old = self.index.get(rel)
                if old and old.get("mtime") == st.st_mtime and old.get("size") == st.st_size:
                    continue
                entry = {"mtime": st.st_mtime, "size": st.st_size, "chunks": []}
                try:
                    if st.st_size > MAX_FILE:
                        raise RuntimeError("файл больше 60 МБ")
                    info = {}
                    entry["chunks"] = chunks(extract(p, info=info))
                    if info.get("scan"):
                        entry["scan"] = True              # сканы распознает фоновый поток (ocr_scans), если есть чем
                    if not entry["chunks"]:
                        entry["error"] = SCAN_WAIT if info.get("scan") else "в файле нет текста"
                except Exception as e:  # noqa: BLE001
                    entry["error"] = str(e)[:200]
                    log.info("Знания: %s — %s", rel, entry["error"])
                self.index[rel] = entry
                self._forget(rel)
                changed += 1
            for rel in list(self.index):
                if rel not in seen and not rel.startswith("@"):
                    del self.index[rel]
                    self._forget(rel)
                    changed += 1
            if changed:
                self._save()
            return changed

    def _forget(self, key):
        self._tok.pop(key, None)

    def list(self):
        self.refresh()
        return [{"path": rel, "size": e["size"], "chunks": len(e["chunks"]), "error": e.get("error", "")}
                for rel, e in sorted(self.index.items()) if not rel.startswith("@")]

    # ---------- свои папки ----------

    def _walk(self, folder):
        """Файлы своей папки, подходящие для поиска, — по порядку, без скрытых и служебных папок. -> (список, урезано ли)."""
        out, cut = [], False
        for dirpath, dirnames, filenames in os.walk(folder):
            dirnames[:] = sorted(d for d in dirnames if not d.startswith((".", "$")) and d not in SKIP_DIRS)
            for f in sorted(filenames):
                if f.startswith((".", "~$")) or Path(f).suffix.lower() not in EXTS:
                    continue
                if len(out) >= FOLDER_FILES:
                    return out, True
                out.append(Path(dirpath) / f)
        return out, cut

    def refresh_folders(self):
        """Своя папка: новые и изменившиеся файлы — в индекс, пропавшие и убранные папки — из индекса. Долго (PDF,
        тысячи файлов) — поэтому из фонового потока (watch); поиск в это время работает по тому, что уже есть."""
        folders = []
        for f in list(self.folders() or []) + list(self.extra() or []):
            p = Path(os.path.expanduser(str(f))).resolve()
            if p.is_dir() and p not in folders:
                folders.append(p)
        seen, changed = set(), 0
        total = sum(len(e["chunks"]) for k, e in self.index.items() if k.startswith("@"))
        for folder in folders:
            st = self.fstate.setdefault(str(folder), {})
            st.update(busy=True, error="")
            try:
                files, cut = self._walk(folder)
            except OSError as e:
                st.update(busy=False, error=str(e)[:200])
                continue
            st.update(files=len(files), skipped=cut, limit=FOLDER_FILES)
            done = 0
            for p in files:
                key = "@" + p.as_posix()
                seen.add(key)
                try:
                    stt = p.stat()
                except OSError:
                    continue
                old = self.index.get(key)
                if old and old.get("mtime") == stt.st_mtime and old.get("size") == stt.st_size:
                    done += 1
                    continue
                entry = {"mtime": stt.st_mtime, "size": stt.st_size, "chunks": []}
                try:
                    if stt.st_size > EXTRA_MAX:
                        raise RuntimeError("файл больше 30 МБ")
                    if total > EXTRA_CHUNKS:
                        raise RuntimeError("в своих папках уже слишком много текста — остальное не ищется")
                    info = {}
                    entry["chunks"] = chunks(extract(p, info=info))
                    if info.get("scan"):
                        entry["scan"] = True
                    if not entry["chunks"]:
                        entry["error"] = SCAN_WAIT if info.get("scan") else "в файле нет текста"
                except Exception as e:  # noqa: BLE001
                    entry["error"] = str(e)[:200]
                total += len(entry["chunks"]) - len((old or {}).get("chunks") or [])
                with self._lock:
                    self.index[key] = entry
                    self._forget(key)
                changed += 1
                done += 1
                st["indexed"] = done
                if changed % 100 == 0:
                    with self._lock:
                        self._save()
            st.update(indexed=done, busy=False)
        with self._lock:
            for key in [k for k in self.index if k.startswith("@") and k not in seen]:
                del self.index[key]
                self._forget(key)
                changed += 1
            for k in [k for k in self.fstate if Path(k) not in folders]:
                del self.fstate[k]
            if changed:
                self._save()
        if changed:
            log.info("Знания: свои папки — обновлено файлов %d", changed)
        self.folders_t = time.time()
        self.folders_done.set()
        return changed

    def watch(self, every=120):
        """Фоновый поток: свои папки — при запуске, раз в every секунд и сразу по kick (добавили папку в студии, спросили
        Лиру). 30.10, №428: «файлы в Документы добавляются через раз или вообще не добавляются» — файл, положенный в свою
        папку проводником, ждал сверки до 20 минут; теперь — раз в 2 минуты (сверяются только размер и время файлов,
        читаются лишь новые) и сразу перед поиском."""
        self._watching = True
        while True:
            self.folders_done.clear()
            try:
                self.refresh_folders()
            except Exception:  # noqa: BLE001
                log.exception("Знания: свои папки")
                self.folders_done.set()
            try:
                if self.ocr_scans():
                    continue                       # распознали часть сканов — следующие сразу, не через 2 минуты
            except Exception:  # noqa: BLE001
                log.exception("Знания: распознавание сканов")
            self.kick.wait(every)
            self.kick.clear()

    def ocr_scans(self, files=3):
        """PDF со страницами-сканами (пометка scan в индексе) — распознать локальным движком (ocr.py) и дописать текст
        в индекс. Вне замка индекса: страница — это секунды, поиск в это время работает по прежнему. Движка нет — ничего
        не делаем (поставят — распознаются при следующей сверке). -> сколько файлов распознано."""
        import ocr
        if not ocr.local_engines():
            return 0
        with self._lock:
            todo = [(k, e["mtime"]) for k, e in self.index.items() if e.get("scan") is True][:files]
        done = 0
        for key, mtime in todo:
            p = Path(key[1:]) if key.startswith("@") else self.root / key
            res = {}
            try:
                res = ocr.ocr_pdf_ex(p, local=True)
                text, err = res["text"], res["error"]
            except Exception as e:  # noqa: BLE001
                text, err = "", str(e)[:200]
            with self._lock:
                e = self.index.get(key)
                if not e or e.get("mtime") != mtime:
                    continue                       # файл за это время поменяли — его перечитает сверка
                e["scan"] = "done"
                if text.strip():
                    e["chunks"] = chunks(text)
                    e.pop("error", None)
                elif err:
                    e["error"] = ("скан не распознался: " + err)[:200]
                self._forget(key)
                self._save()
            done += 1
            log.info("Знания: распознан скан %s (%d стр.)", p.name, len(res.get("ocr_pages") or []) if text else 0)
        return done

    def fresh_folders(self, wait=4.0):
        """Перед поиском: свои папки давно не сверялись — сверить сейчас (подождать до wait секунд; большие новые
        файлы дочитаются в фоне)."""
        if not getattr(self, "_watching", False) or not (self.folders() or self.extra()) or time.time() - self.folders_t < 20:
            return
        self.folders_done.clear()
        self.kick.set()
        self.folders_done.wait(wait)

    def folders_state(self):
        """Для студии: [{path, name, files, indexed, chunks, busy, skipped, error}]."""
        out = []
        for f in self.folders() or []:
            p = Path(os.path.expanduser(str(f))).resolve()
            st = self.fstate.get(str(p), {})
            pre = "@" + p.as_posix() + "/"
            n = sum(len(e["chunks"]) for k, e in list(self.index.items()) if k.startswith(pre))
            out.append({"path": str(p), "name": p.name or str(p), "exists": p.is_dir(), "files": st.get("files"), "indexed": st.get("indexed"),
                        "chunks": n, "busy": bool(st.get("busy")), "skipped": bool(st.get("skipped")), "error": st.get("error", "")})
        return out

    def label(self, key):
        """Как показывать файл: «Знания/…» или «<своя папка>/…»."""
        if not key.startswith("@"):
            return key
        p = Path(key[1:])
        for f in list(self.folders() or []) + list(self.extra() or []):
            base = Path(os.path.expanduser(str(f))).resolve()
            try:
                return (Path(base.name) / p.relative_to(base)).as_posix()
            except ValueError:
                continue
        return p.name

    def file_path(self, key):
        """Ключ из результата поиска -> настоящий путь к файлу (только то, что есть в индексе) или None."""
        key = str(key or "")
        if key not in self.index:
            return None
        p = Path(key[1:]) if key.startswith("@") else self.root / key
        return p if p.is_file() else None

    def find_file(self, name, within=None):
        """Файл индекса по имени или его части («Книга 3», «Регламент.pdf») -> ключ или None. within — только в этих
        папках (книги персонажа). Точное имя важнее части, короткое имя — важнее длинного."""
        want = " ".join(str(name or "").lower().replace("ё", "е").split())
        if not want:
            return None
        with self._lock:
            keys = [k for k, e in self.index.items() if e.get("chunks")]
        if within is not None:
            pre = tuple("@" + Path(os.path.expanduser(str(f))).resolve().as_posix().rstrip("/") + "/" for f in within)
            rt = self.root.resolve()
            cloud = any(Path(os.path.expanduser(str(f))).resolve() == rt for f in within)
            keys = [k for k in keys if k.startswith(pre) or (cloud and not k.startswith("@"))]
        def nm(k):
            return " ".join(Path(k[1:] if k.startswith("@") else k).name.lower().replace("ё", "е").split())
        exact = [k for k in keys if nm(k) == want or Path(nm(k)).stem == want]
        part = sorted((k for k in keys if want in nm(k)), key=lambda k: len(nm(k)))
        return (exact or part or [None])[0]

    def passages(self, key, start=0, chars=6000):
        """Отрывки файла подряд с номера start (с нуля) — «прочитать главу целиком», а не два отрывка поиском (отзыв
        19.11: цифровой двойник автора по 12 книгам «говорит „надо прочитать весь текст“, а потом читает не всё").
        -> {path, key, start, end, total, text}; соседние отрывки перекрываются (OVERLAP) — стык убираем."""
        with self._lock:
            e = self.index.get(key) or {}
            ch = list(e.get("chunks") or [])
        if not ch:
            return None
        start = max(0, min(int(start or 0), len(ch) - 1))
        out, i, used = [], start, 0
        while i < len(ch) and (not out or used + len(ch[i]) <= chars):
            c = ch[i]
            if out:                                       # перекрытие с прошлым отрывком — не повторяем
                tail = out[-1][-OVERLAP:]
                j = c.find(tail[-60:]) if len(tail) >= 60 else -1
                if 0 <= j < OVERLAP + 60:
                    c = c[j + 60:].lstrip()
            out.append(c)
            used += len(c)
            i += 1
        return {"path": self.label(key), "key": key, "start": start, "end": i, "total": len(ch), "text": "\n".join(out)}

    def outline(self, key, cap=80):
        """Оглавление книги по заголовкам («Глава I», «Часть первая», «# Раздел», римские номера отдельной строкой)
        -> [(заголовок, номер отрывка с нуля)]. Чтобы «что в седьмой главе?» открывалось сразу (search_documents с from),
        а не перебором. Глав больше cap — только крупные (части, книги, главы)."""
        with self._lock:
            ch = list((self.index.get(key) or {}).get("chunks") or [])
        big, small, seen = [], [], set()
        for i, c in enumerate(ch):
            lines = [x.strip() for x in c.split("\n")]
            for j, ln in enumerate(lines):
                if not ln or len(ln) > 90:
                    continue
                ln = re.sub(r"\[\d+\]", "", ln).strip()          # сноски «Сержант гвардии[1]»
                m = _HEAD_RX.match(ln) if len(ln.split()) <= 8 else None
                roman = not m and _ROMAN_RX.match(ln)
                if not (m or roman):
                    continue
                nxt = re.sub(r"\[\d+\]", "", next((x for x in lines[j + 1:j + 4] if x), "")).strip()
                title = ln.rstrip(".") + (f". {nxt}" if nxt and len(nxt) < 70 and not _HEAD_RX.match(nxt) and not _ROMAN_RX.match(nxt)
                                          and (roman or len(ln.split()) <= 3) and not nxt.endswith((",", ":", ".", "!", "?", "…", ";"))
                                          else "")
                k = (ln.lower(), i // 3)                  # отрывки перекрываются — один заголовок не дважды
                if k in seen or (ln.lower(), i // 3 - 1) in seen:
                    continue
                seen.add(k)
                (small if roman else big).append((title.rstrip("."), i))
        out = sorted(big + small, key=lambda x: x[1]) if len(big) + len(small) <= cap else big[:cap]
        return out

    def search(self, query, limit=5, within=None, key=None):
        """-> [{path, score, text}] — лучшие отрывки, не больше двух из файла. Путь файла тоже участвует в поиске.
        within — только в этих своих папках (знания персонажа из папки на компьютере). В журнал — что нашлось и с какой
        оценкой (27.10: «ассистент не знает» — по отчёту видно, пустая выдача или нашлось не то; текст отрывков — нет)."""
        out = self._search(query, limit, within, key)
        log.info("📚 Знания: «%s» → %s (файлов в поиске: %d)", " ".join(str(query or "").split())[:60],
                 ", ".join(f"{r['path']} {r['score']}" for r in out[:5]) or "ничего не нашлось", len(self.index))
        return out

    def _search(self, query, limit=5, within=None, key=None):
        self.refresh()
        self.fresh_folders()
        stop = _qstop()
        q = [w for w in words(query) if len(w) > 2 and w not in stop] or \
            [w for w in words(query) if w not in stop] or words(query)   # служебные и короткие — только если других нет
        if not q:
            return []
        with self._lock:
            items = list(self.index.items())
        def pre(fs):
            return tuple("@" + Path(os.path.expanduser(str(f))).resolve().as_posix().rstrip("/") + "/" for f in fs)
        if key is not None:                      # поиск внутри одного файла (search_documents с file)
            items = [x for x in items if x[0] == key]
        elif within is not None:
            # «Облако Лиры» у персонажа (1.0.23): папка «Знания» — её файлы в индексе без «@» (по пути внутри папки)
            rt = self.root.resolve()
            cloud = any(Path(os.path.expanduser(str(f))).resolve() == rt for f in within)
            rest = [f for f in within if Path(os.path.expanduser(str(f))).resolve() != rt]
            items = [x for x in items if (rest and x[0].startswith(pre(rest))) or (cloud and not x[0].startswith("@"))]
        else:                                    # общий поиск: «Знания» и свои папки, а папки персонажей — только их
            mine, only = pre(self.folders() or []), pre(self.extra() or [])
            items = [x for x in items if not (x[0].startswith(only) and not x[0].startswith(mine))] if only else items
        docs = []
        for rel, e in items:
            tok = self._tok.get(rel)
            if tok is None or len(tok) != len(e["chunks"]):
                name = self.label(rel)
                tok = []
                for c in e["chunks"]:
                    ws_ = words(name + " " + c)
                    cnt = {}
                    for w in ws_:
                        cnt[w] = cnt.get(w, 0) + 1
                    tok.append((cnt, len(ws_)))       # счётчик основ и длина — поиск по тысячам файлов за доли секунды
                self._tok[rel] = tok
            docs.extend((rel, i, c, tok[i]) for i, c in enumerate(e["chunks"]))
        if not docs:
            return []
        n = len(docs)
        avg = sum(d[3][1] for d in docs) / n or 1
        qs = set(q)
        df = {w: sum(1 for d in docs if w in d[3][0]) for w in qs}
        scored = []
        for rel, i, c, (cnt, ln) in docs:
            tf = {w: cnt[w] for w in qs if w in cnt}
            if not tf:
                continue
            s = 0.0
            for w, f in tf.items():
                idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
                # BM25: k1=1.2, b=0.75 (как в recall.py)
                s += idf * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * ln / avg))
            s *= 1 + 0.3 * (len(tf) - 1)                        # совпало больше разных слов — выше
            scored.append((s, rel, i, c))
        scored.sort(key=lambda x: -x[0])
        out, per_file = [], {}
        for s, rel, i, c in scored:
            # не больше двух отрывков из файла; в одном файле и в книгах персонажа — сколько просили (замер 19.11:
            # 12 книг персонажа, вопрос про одну — ей доставалось 2 места из 6)
            if per_file.get(rel, 0) >= (limit if key or within is not None else 2):
                continue
            per_file[rel] = per_file.get(rel, 0) + 1
            out.append({"path": self.label(rel), "key": rel, "score": round(s, 2), "text": c, "i": i, "of": len(self._tok.get(rel) or ())})
            if len(out) >= limit:
                break
        return out

    def shared(self, total):
        """«Мои файлы» на всех устройствах (0.98, владелец 14.11: «папка пользователя будет синхронизироваться при
        выключенном компьютере… изящное дешёвое решение»): текст своих файлов — «Знания» и свои папки, без папок,
        которые только у персонажей, — свежие первыми, пока весь текст не больше total знаков.
        -> [{key, name, path, mtime, size, chunks}]. Сам файл не уходит — только уже прочитанный текст."""
        def pre(fs):
            return tuple("@" + Path(os.path.expanduser(str(f))).resolve().as_posix().rstrip("/") + "/" for f in fs)
        mine, only = pre(self.folders() or []), pre(self.extra() or [])
        with self._lock:
            items = [(k, e) for k, e in self.index.items() if e.get("chunks") and not e.get("error")
                     and not (only and k.startswith(only) and not k.startswith(mine))
                     and (not k.startswith("@") or (mine and k.startswith(mine)))]
        items.sort(key=lambda x: -float(x[1].get("mtime") or 0))
        out, used = [], 0
        for k, e in items:
            n = sum(len(c) for c in e["chunks"])
            if used + n > total:
                continue                           # большой не влез — следующий поменьше ещё может
            used += n
            lab = self.label(k)
            out.append({"key": k, "name": Path(lab).name, "path": lab if k.startswith("@") else FOLDER + "/" + lab,
                        "mtime": int(float(e.get("mtime") or 0)), "size": int(e.get("size") or 0), "chunks": list(e["chunks"])})
        return out

    def add(self, name, data: bytes):
        """Документ из студии — в корень «Знаний» под свободным именем. Из name берётся только имя файла: путь
        от браузера не должен увести запись за пределы папки. -> путь внутри «Знаний»."""
        name = Path(str(name or "")).name.strip()
        from drive import EXTS as DX               # «Облако Лиры» (1.0.23): и Excel, PowerPoint, картинки — их Лира хранит,
        if not name or Path(name).suffix.lower() not in EXTS | DX:   # а ищет по тексту PDF, Word, ODT, текста
            raise ValueError("такие файлы не подходят: нужны PDF, Word, Excel, PowerPoint, текст или картинки")
        dst = self.root / name
        n = 2
        while dst.exists():
            dst = self.root / f"{Path(name).stem} ({n}){Path(name).suffix}"
            n += 1
        dst.write_bytes(data)
        self.refresh()
        return dst.relative_to(self.root).as_posix()

    def remove(self, rel):
        """Документ — в корзину (как всё удаление в Dewiar, см. workspace.remove); путь проверяется — только внутри
        «Знаний». Не удалось отправить в корзину — ValueError, файл остаётся на месте."""
        p = (self.root / str(rel)).resolve()
        if self.root.resolve() not in p.parents or not p.is_file():
            raise ValueError("нет такого файла в «Знаниях»")
        import guard
        try:
            guard.trash([{"path": str(p), "dir": False, "files": 1, "size": p.stat().st_size}])
        except (guard.Blocked, OSError, subprocess.SubprocessError) as e:
            raise ValueError(f"не удалось убрать «{p.name}» в корзину: {e}") from e
        self.refresh()
        return True
