"""Команда «Мои файлы» без модели (1.2.14; понимание — core/file_ask.py): открыть, показать, что лежит, найти, прочитать.
Какой файл — находит программа по настоящим папкам: модель угадывала путь, открывала похожее или говорила «не вижу файлов».
Уверены — открываем или читаем; похожее или несколько — называем и ждём «да» или «второй»; ни одного — честно говорим, где
искали, а просмотрено не всё — решает модель. Программы и сценарии по имени не запускаются. Замки прежние: «Файлы: только
папка Dewiar», детский режим, действие выключено или «спрашивать»; «Память» и «Дневник» не видны, где бы папка ни лежала."""
from engine_base import *  # noqa: F401,F403 — общие импорты и помощники движка
import file_ask as FA
from acts_quick import _MONTHS_GEN

IT = re.compile(r"^(?:да[\s,]+|ага[\s,]+|давай[\s,]+)?(?:открой|открывай|открыть|покажи|прочитай|читай)(?:\s+(?:его|её|ее|этот|файл|этот файл|документ|этот документ))?[\s.!]*$", re.I)
KEEP = 600                                                 # сколько помним найденное, с


FILE_WORDS = set("открой открывай открыть прочитай прочти читай прочитать покажи давай этот эту это тот файл документ пожалуйста да вот из в во на с со "
                 "лира вслух нужен мне".split())


class FilesQuickMixin:
    def _file_cmd(self, text, via=None):
        """«Открой папку Загрузки», «что в загрузках», «найди файл договор», «прочитай файл отчёт» — сразу. -> True, если это оно."""
        ws = getattr(self, "workspace", None)
        found, self._found_file = getattr(self, "_found_file", None), None
        if ws is None or self._kids_on() or not (self.toolbox.policy("read_file")[0] or self.toolbox.policy("open_path")[0]):
            return False                                   # умения с файлами выключены — и имён не называем
        root = Path(ws.ensure())
        lock = (self.s.get("privacy") or {}).get("files") == "folder"
        i = self._file_chosen(found, text)
        if i is not None:                                  # «открой», «да», «второй» — о том, что только что назвали
            path = found["paths"][i]
            inside = root.resolve() in Path(path).resolve().parents
            if not Path(path).exists() or lock and not inside:
                return False
            read = found["op"] == "read" and not re.search(r"откр", text, re.I) or bool(re.search(r"чита", text, re.I))
            more = self.__dict__.pop("_file_more", False)   # в ответе есть и вопрос — отвечать на него, а не на прежнюю просьбу
            return self._file_read(path, found["ask"] if read and found["op"] == "read" and not more else text, via) if read else self._file_open(path, text, via)
        disk, said = FA.drive(text)                        # «…на диске Д»: где искать — сказано
        r = FA.parse(said)
        if not r:
            return False
        if r["dir"] == "documents" and "папк" not in text.lower() and time.monotonic() - getattr(self, "_att_at", -1e9) < 1800:
            return False                                   # «что в документах?» — о присланных в разговор
        where = FA.places(root, lock, self._own_folders())
        if disk and not lock:
            top = self._drive_root(disk)
            if not top or not r["name"]:
                return False                               # такого диска нет — ответит модель
            # подключённые папки с этого диска, затем сам диск; ищем дольше: диск большой, а человек назвал его сам
            own = [x for x in where if x[0] == "own" and str(x[1]).lower().startswith(str(top).lower())]
            return self._file_pick(r, own + [("disk", top, f"на диске {disk}")], text, via, secs=5.0)
        here = [x for x in where if x[0] == r["dir"]] if r["dir"] else where
        if not here or not any(Path(x[1]).is_dir() for x in here):
            return False                                   # папки нет или замок — объяснит модель
        op = r["op"]
        self._file_in = str(root) if lock else ""
        if r.get("latest"):                                # «открой последний скачанный файл»
            new = max((x for x in FA.scan(here[0][1], depth=0, private=self._file_private())[0] if not x[2]), key=lambda x: x[3], default=None)
            return bool(new) and (self._file_read(new[0], text, via) if op == "read" else self._file_open(new[0], text, via, place=here[0][2]))
        if op == "open" and not r["name"]:
            return self._file_open(here[0][1], text, via, folder=True)
        if op == "list" and r.get("name"):                 # «что в папке отчёты?» — папка по имени
            pool, _full = FA.collect(here, folder=True, private=self._file_private(), inside=self._file_in)
            own = [(str(x[1]), Path(x[1]).name, 0, x[2]) for x in here if x[0] == "own"]
            from tools_docs import _inside
            bases = [Path.home().resolve()] + [Path(x[1]).resolve() for x in here]
            hits = [x for x in FA.choose(r["name"], "", own) or FA.choose(r["name"], "", pool) if _inside(x[0], bases) is not None]
            if not hits:
                return False                               # нет такой (или ссылка наружу) — ответит модель
            if len({h[0] for h in hits}) == 1:
                return self._file_list({"op": "list", "dir": "own", "name": "", "kind": ""}, [("own", Path(hits[0][0]), f"в папке «{hits[0][1]}»")], text, via)
            return self._file_pick(dict(r, op="find"), here, text, via)
        if op == "list":
            return self._file_list(r, here, text, via)
        return self._file_pick(r, here, text, via)

    def _own_folders(self):
        """Подключённые папки: «Мои файлы» → «Подключить папку»."""
        return __import__("file_ask").own_folders({"knowledge": {"folders": self.s.get("knowledge", "folders") or []}, "mcp": {"servers": self.s.get("mcp", "servers") or {}}})

    @staticmethod
    def _drive_root(letter):
        p = Path(f"{letter}:\\")
        return p if os.name == "nt" and p.is_dir() else None

    def _file_private(self):
        root = Path(self.workspace.ensure())
        return (root / "Память", root / "Дневник")

    def _file_named(self, text, found=None):
        """Ответ на «Какой прочитать?» — именем файла из списка (вставили или продиктовали) -> номер или None. Одно имя в нескольких папках —
        по месту («в „Моих файлах“», «на рабочем столе»), место не названо — самый новый (список уже по дате)."""
        self._file_more = False
        found = found or getattr(self, "_found_file", None)
        if not found or time.monotonic() - found["at"] > KEEP or len(str(text or "")) > 400:
            return None
        flat = lambda s: re.sub(r"[^\w]+", " ", str(s or "").lower().replace("ё", "е")).strip()  # noqa: E731
        t = f" {flat(text)} "
        hits = [i for i, p in enumerate(found["paths"]) if len(flat(Path(p).name)) > 5 and f" {flat(Path(p).name)} " in t]
        if not hits or len({Path(found["paths"][i]).name.lower() for i in hits}) > 1:
            return None
        said = found.get("places") or []
        by = [i for i in hits if i < len(said) and flat(said[i]) and flat(said[i]) in t]
        i = (by or hits)[0]
        # выбор — когда, кроме имени, места и «открой / прочитай», ничего не сказано; «…и скажи, какая сумма» — прочитать с этим вопросом;
        # «удали …», «отправь … маме», «не надо …» — другая просьба: решит модель (рецензия 1.2.24)
        rest = t.replace(f" {flat(Path(found['paths'][i]).name)} ", " ")
        for x in {flat(x) for x in said if x}:
            rest = f" {rest} ".replace(f" {x} ", " ")
        left = [w for w in rest.split() if w not in FILE_WORDS and not w.isdigit()]
        self._file_more = bool(left)
        if left and not (found.get("op") == "read" and re.match(r"\s*(?:лира,?\s+)?(?:прочитай|прочти|читай|посмотри|этот|да,?)", str(text), re.I)
                         and re.search(r"[,.]|\sи\s", str(text)) and not re.search(r"(?<![а-яё])(?:не|удал\w*|отправ\w*|переимен\w*|распечат\w*|перемест\w*)(?![а-яё])", str(text), re.I)):
            return None
        return i

    def _file_chosen(self, found, text):
        """Ответ на «Какой открыть?» — если этот вопрос был последним, что сказано. -> номер или None."""
        if not found or time.monotonic() - found["at"] > KEEP:
            return None
        said = next((m.get("content") for m in reversed(list(getattr(self, "history", []) or []))
                     if m.get("role") == "assistant" and isinstance(m.get("content"), str)), "")
        if said != found["say"]:
            return None
        named = self._file_named(text, found)
        if named is not None:
            return named
        from mem_ask import choice
        t = re.sub(r"^\s*(?:открой|прочитай|покажи)\s+(?=\S)", "", str(text or ""), flags=re.I)
        if len(found["paths"]) == 1 and IT.match(str(text or "").strip()):
            return 0
        pick = choice(t, len(found["paths"]), ("открой", "открывай", "покажи", "прочитай", "читай"))
        return pick[0] if len(pick) == 1 else None

    def _file_pick(self, r, here, text, via, secs=2.5):
        """Найти названное: одно — сделать, несколько или только похожее — назвать и спросить, ничего — сказать, где искали."""
        op, folder, private = r["op"], bool(r.get("folder")), self._file_private()
        pool, full = FA.collect(here, folder=folder, private=private, inside=self._file_in, secs=secs)
        if folder:                                         # и сами подключённые папки: «найди папку бухгалтерия»
            pool = [(str(x[1]), Path(x[1]).name, 0, "среди подключённых") for x in here if x[0] == "own"] + pool
        hits = FA.choose(r["name"], r["kind"], pool)
        near = False
        if not hits and r["name"]:                         # вид не совпал или слово похоже — покажем, но не откроем сами
            hits = (FA.choose(r["name"], "", pool) if r["kind"] else []) or FA.choose(r["name"], "", pool, near=True)
            near = bool(hits)
        if op in ("open", "read") and not near and len({h[1].lower() for h in hits}) == 1:
            hits = hits[:1]                                # одно имя в нескольких папках — самый новый
        att = time.monotonic() - getattr(self, "_att_at", -1e9) < 1800
        if att and op == "read" and re.match(r"(?:раздел|пункт|глав[ау]|част[ьи]|лист|абзац|приложение)(?:\s|$)", r["name"]):
            return False                                   # прислали файл и просят его часть, а не «Раздел 3.txt» с диска
        if not r.get("sure") and (not hits or near and (not (r.get("file") or folder and op == "find") or att)):
            return False                                   # «открой таблицу умножения», «прочитай документ громче» — может, и не про файл
        what = f"«{r['name']}»" if r["name"] else "такого"
        kindword = "Папки" if folder else "Файла"
        if not hits:
            if not full or folder:
                return False                               # просмотрено не всё — поищет модель
            looked = ", ".join(x[2] for x in here if x[0] != "inbox" and Path(x[1]).is_dir()) or here[0][2]
            return self._file_say(f"{kindword} {what} не нашёл. Смотрел {looked}." if r["name"] else f"Ничего похожего {here[0][2]} нет.", "find_file", text, via)
        path, nm, at, place = hits[0]
        # «покажи документ Кате» — кому или какой? В имени файла этого слова буква в букву нет — называем и спрашиваем
        if len(hits) == 1 and not near and r.get("to") and op == "open" and r["name"] not in FA._words(nm):
            return self._file_say(f"Нашёл: «{nm}» — {place}. Открыть?", "find_file", text, via, hits, "open")
        if len(hits) == 1 and not near:
            if op == "open":
                return self._file_open(path, text, via, folder=folder, place=place)
            if op == "read":
                return self._file_read(path, text, via)
            if folder:
                return self._file_say(f"Нашёл папку «{nm}» — {place}." + ("" if via else " Открыть?"), "find_file", text, via, hits, "open")
            d = datetime.fromtimestamp(at)
            day = f"{d.day} {_MONTHS_GEN[d.month - 1]}" + (f" {d.year}" if d.year != datetime.now().year else "")
            return self._file_say(f"Нашёл: «{nm}» — {place}, изменён {day}." + ("" if via else " Открыть?"), "find_file", text, via, hits, "open")
        n = len(hits)
        names = "; ".join((f"{k + 1}) " if n > 1 else "") + f"«{h[1]}» {h[3]}" for k, h in enumerate(hits[:5]))
        do = "прочитать" if op == "read" else "открыть"
        head = f"Точно такого — {what} — нет. Похоже: " if near else f"Нашёл {n} {self._file_n(n)}{', последние' if n > 5 else ''}: "
        ask = "" if via and op != "read" else f" {do.capitalize()}?" if n == 1 else f" Какой {do}?"
        return self._file_say(f"{head}{names}.{ask}", "find_file", text, via, hits[:5], "read" if op == "read" else "open")

    @staticmethod
    def _file_n(n):
        from when import _pl
        return _pl(n, "файл", "файла", "файлов")

    def _file_say(self, msg, act, text, via, hits=(), op=""):
        """Сказать и, если назвали файлы, запомнить их для «открой», «да», «второй»."""
        self.emit("tool", name=act, title="Мои файлы", status="done", args={}, result=msg)
        self._say_quick(msg, text, via, acts=[act])
        if hits:
            self._found_file = {"paths": [h[0] for h in hits], "op": op, "at": time.monotonic(), "say": self._g(msg), "ask": text,
                                "places": [h[3] if len(h) > 3 else "" for h in hits]}
        return True

    def _file_list(self, r, here, text, via):
        """Что лежит: сколько файлов и папок, пять последних — по дате изменения."""
        from when import _pl
        rows, dirs, full, t0, up = [], [], True, time.monotonic(), {}
        root = Path(self.workspace.ensure())
        for k, d, say in here:
            got, ok = FA.scan(d, depth=8 if r.get("last") or k == "files" and not r.get("dirs") else 0, private=self._file_private(), inside=self._file_in,
                              secs=max(0.1, 2.5 - (time.monotonic() - t0)))      # предел — на всю просьбу, а не на каждую папку
            full = full and ok
            rows += [(p, n, at, say) for p, n, isdir, at in got if not isdir and not (n.lower() in FA.SERVICE and root in Path(p).parents)]
            dirs += [n for p, n, isdir, _a in got if isdir and Path(p).parent == Path(d)]
        if r.get("docs"):
            from knowledge import EXTS as KX
            rows = [x for x in rows if Path(x[1]).suffix.lower() in KX | {".rtf", ".xls", ".ppt"}]
        if r.get("today"):
            rows = [x for x in rows if datetime.fromtimestamp(x[2]).date() == datetime.now().date()]
        seen, uniq = set(), []
        for x in rows:                                     # папка внутри другой — файл один раз; настоящий путь — по папке, это быстро
            d = os.path.dirname(x[0])
            if d not in up:
                up[d] = os.path.realpath(d)
            if (up[d], x[1]) not in seen:
                seen.add((up[d], x[1]))
                uniq.append(x)
        rows = sorted(uniq, key=lambda x: -x[2])
        place = here[0][2] if r["dir"] else ""
        cap = place[:1].upper() + place[1:]
        n = len(rows)
        if r.get("dirs"):
            names = "; ".join(f"«{x}»" for x in sorted(dirs)[:7])
            msg = f"{cap} {len(dirs)} {_pl(len(dirs), 'папка', 'папки', 'папок')}: {names}{' и другие' if len(dirs) > 7 else ''}." if dirs else f"{cap} папок нет."
            return self._file_say(msg, "list_files", text, via)
        names = "; ".join(f"«{x[1]}»" + ("" if place else f" {x[3]}") for x in rows[:5])
        if r.get("today"):
            msg = f"Сегодня {place}: {names}{' и ещё ' + str(n - 5) if n > 5 else ''}." if rows else f"Сегодня {place} новых файлов нет."
        elif not rows and not dirs:
            if not full:
                return False                               # не пустили в папку — «пусто» было бы неправдой
            msg = f"{cap or 'В папках'} пусто."
        elif r.get("last") or not place:
            msg = f"Последние {'документы' if r.get('docs') else 'файлы'}{' ' + place if place else ''}: {names}." if rows else f"{'Документов' if r.get('docs') else 'Файлов'} {place or 'в папках'} нет."
        else:
            msg = f"{cap} " + (f"{'больше ' if not full else ''}{n} {self._file_n(n)}" if n else "файлов нет") \
                + (f"{' и' if n else ', только'} {len(dirs)} {_pl(len(dirs), 'папка', 'папки', 'папок')}" if dirs else "") \
                + (f". {'Последние' if n > 5 else 'Это'}: {names}." if n else ".")
        return self._file_say(msg, "list_files", text, via)

    def _file_open(self, path, text, via, folder=False, place=""):
        """Открыть в программе компьютера — тем же действием, что и модель (open_path), со всеми его замками."""
        import tools_pc
        p = Path(path)
        folder = folder or p.is_dir()
        on, ask = self.toolbox.policy("open_path")
        if via or not folder and (p.suffix.lower() in FA.RUN or not p.suffix) or not on or ask:
            return False                                   # из мессенджера, программа, действие выключено или «спрашивать» — решает модель
        try:
            tools_pc.t_open_path({"path": str(p)}, {"workspace": self.workspace})
        except Exception as e:  # noqa: BLE001
            return self._file_say(f"Открыть «{p.name}» не получилось: {tools_pc.human_error(e)}.", "open_path", text, via)
        log.info("📂 Открыто по просьбе (без модели)")
        if folder:
            k = next((x[0] for x in FA.places(self.workspace.ensure()) if Path(x[1]) == p), "")
            name = {"files": "Мои файлы", "inbox": "Входящие"}.get(k) or (FA.KNOWN[k][0] if k else p.name)
            return self._file_say("Открываю рабочий стол." if k == "desktop" else f"Открываю папку «{name}».", "open_path", text, via)
        return self._file_say(f"Открываю «{p.name}»" + (f" — {place}." if place else "."), "open_path", text, via)

    def _file_read(self, path, text, via):
        """Прочитать найденный файл: его текст уходит с вопросом, как вложение, — модель пути не угадывает."""
        from knowledge import EXTS as KX
        p, ext = Path(path), Path(path).suffix.lower()
        on, ask = self.toolbox.policy("read_file")
        try:
            if not on or ask or p.stat().st_size > 60_000_000 or ext not in KX | FA.EXTS["image"] | {".xls", ".log", ".json", ".xml", ".ini", ".srt", ".yaml", ".yml"}:
                return False                               # видео, программа, архив — не чтение: решает модель
            images = []
            q = self._attach_files(text, [], images, local=[p])
        except Exception as e:  # noqa: BLE001
            log.info("файл не прочитан: %s", type(e).__name__)
            return False
        if self._att_blind_say(q, images, via):
            return True
        self.emit("tool", name="read_file", title="Мои файлы: прочитать", status="done", args={"path": p.name}, detail=p.name, result=p.name)
        self.ask(q, images or None, via=via)
        return True
