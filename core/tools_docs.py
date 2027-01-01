"""Действия модели: документы и файлы — поиск по документам и Знаниям, чтение и распознавание (OCR), поиск и
замена в Word/Excel, архивы, Радар, лаборатория, навыки."""

import json
import os
import re

from pathlib import Path
from tools_base import log, ToolError
from tools_notes import _ws, _ws_call
from tools_pc import pictures_dir
import tools_base as base          # DRY, launch — через основу: проверки подменяют их там


def t_search_documents(a, ctx):
    kn = ctx.get("knowledge")
    if not kn:
        raise ToolError("папка «Знания» недоступна")
    q = str(a.get("query") or "").strip()
    mine = []
    try:                                           # Отзыв 17.11 «книги»: папки текущего персонажа — первыми (его книги, его база)
        mine = list((ctx.get("persona_folders") or (lambda: []))() or [])
    except Exception:  # noqa: BLE001
        mine = []
    if a.get("file"):                              # отзыв 19.11 (двойник автора, 12 книг): одна книга — искать в ней или читать подряд
        return _doc_read(kn, a, q, mine)
    if not q:                                      # вызов без слов поиска: ищем словами человека, а не отвечаем «пусто» (замер 26.12: выдумала героя книги)
        q = str((ctx.get("turn_text") or (lambda: ""))() or "").split("\n\nВложения:")[0].strip()[:200]
    if not q:
        raise ToolError("что искать? Назови ключевые слова (query) или файл (file), чтобы читать его подряд")
    try:                                           # мозг — облако Dewiar: кандидатов больше, лучшие выберет реранкер
        rr = (ctx.get("kb_rerank") or (lambda: None))()
    except Exception:  # noqa: BLE001
        rr = None
    n = 30 if rr else 5
    res = kn.search(q, limit=n, within=mine) if mine else []
    if len(res) < n:
        seen = {(r["path"], r["text"][:80]) for r in res}
        res += [r for r in kn.search(q, limit=n) if (r["path"], r["text"][:80]) not in seen][:n - len(res)]
    if rr:
        try:
            res = rr(q, res)[:6]
        except Exception:  # noqa: BLE001
            res = res[:5]
    if not res:
        return "В документах («Знания» и свои папки) ничего подходящего не нашлось."
    if ctx.get("sources"):                         # под ответом — кнопки «открыть» найденных файлов (Engine._turn_sources)
        try:
            ctx["sources"]([{"key": r["key"], "name": Path(r["path"]).name, "label": r["path"]} for r in res])
        except Exception:  # noqa: BLE001
            pass
    return "\n\n".join(f"[Файл «{Path(r['path']).name}» — {r['path']}{_pos(r)}]\n{r['text']}" for r in res) + \
        "\n\nОтвечай по этим отрывкам и назови файл, откуда взято (по имени, например «Регламент.pdf»). Если ответа в них нет — так и скажи." + \
        ("\nНужно больше контекста (вся глава, что было дальше) — читай подряд: search_documents с file и from." if any("of" in r for r in res) else "")


def _pos(r):
    return f" · отрывок {r['i'] + 1} из {r['of']}" if r.get("of") else ""


def _doc_read(kn, a, q, mine):
    """search_documents с file: поиск внутри одной книги (есть query) или чтение подряд с отрывка from (нет query)."""
    key = (kn.find_file(a["file"], within=mine) if mine else None) or kn.find_file(a["file"])
    if not key:
        raise ToolError(f"файла «{a['file']}» среди прочитанных нет. Есть ли он в «Моих файлах» или в папке персонажа? "
                        "Имя можно назвать частью («Книга 3»)")
    if q:
        res = kn.search(q, limit=6, key=key)
        if not res:
            return f"В «{kn.label(key)}» по словам «{q}» ничего не нашлось — попробуй другие слова или читай подряд (from)."
        return "\n\n".join(f"[«{Path(r['path']).name}»{_pos(r)}]\n{r['text']}" for r in res) + \
            "\n\nЧитать подряд с нужного места — search_documents с file и from (номер отрывка)."
    if a.get("from") in (None, ""):                   # без from — оглавление (если есть главы): сразу открыть нужную
        ol = kn.outline(key)
        if len(ol) >= 2:
            r0 = kn.passages(key, 0, chars=1)
            return (f"[«{Path(kn.label(key)).name}» · оглавление · всего отрывков {r0['total'] if r0 else '?'}]\n"
                    + "\n".join(f"- {t} — from {i + 1}" for t, i in ol)
                    + "\n\nЧитай нужную главу: search_documents с file и from (номер отрывка из оглавления); "
                    "с начала книги — from 1.")
    try:
        start = max(0, int(a.get("from") or 1) - 1)
    except (TypeError, ValueError):
        start = 0
    r = kn.passages(key, start)
    if not r:
        raise ToolError(f"в «{kn.label(key)}» нет текста")
    more = (f"\n\n…дальше: search_documents с file «{a['file']}» и from {r['end'] + 1} (всего отрывков {r['total']})."
            if r["end"] < r["total"] else "\n\n(конец файла)")
    return f"[«{Path(r['path']).name}» · отрывки {r['start'] + 1}–{r['end']} из {r['total']}]\n{r['text']}{more}"


def t_ask_knowledge(a, ctx):
    """Вопрос к Знаниям на сайте Dewiar (account.py); base — база или раздел библиотеки по названию."""
    acc = ctx.get("account")
    if not acc:
        raise ToolError("аккаунт недоступен")
    from account import AccountError
    base = None
    want = str(a.get("base") or "").strip().lower().replace("ё", "е")
    if want:                                           # «в разделе „История РФ“» — база по названию: точное, потом часть
        try:
            bases = acc.scope()["bases"]
        except AccountError:
            bases = []
        base = next((b for b in bases if b["label"].lower().replace("ё", "е") == want), None) or \
            next((b for b in bases if want in b["label"].lower().replace("ё", "е")), None)
        if not base:
            names = ", ".join(f"«{b['label']}»" for b in bases[:15])
            raise ToolError(f"нет базы «{a.get('base')}». Есть: {names or 'ни одной'}")
    try:
        r = acc.ask(a.get("question", ""), base=base)
    except AccountError as e:
        raise ToolError(str(e)) from e
    src = ("\nИсточники: " + "; ".join(r["sources"])) if r["sources"] else ""
    return (r["answer"] or "В Знаниях ничего не нашлось.") + src


def t_create_skill(a, ctx):
    sk = ctx.get("skills")
    if sk is None:
        raise ToolError("навыки недоступны")
    name = sk.save(a.get("name", ""), a.get("description", ""), a.get("instructions", ""))
    return f"Навык «{name}» создан и уже работает. Его можно поправить в студии → «Плагины» → «Навыки»."


def _ocr_vision(ctx):
    """Модель со зрением для распознавания текста (Engine.ocr_vision) или None."""
    eng = ctx.get("engine")
    return getattr(eng, "ocr_vision", None) if eng is not None else None


def _ocr_say(p, ctx, pages=None, limit=12000):
    """Скан PDF или картинка -> текст для модели: «В скане распознан текст: …» (идея №68: на сканах модели падали или
    отвечали пусто). OCRError — ToolError со словами, что поставить."""
    import ocr
    vision = _ocr_vision(ctx)
    try:
        if p.suffix.lower() == ".pdf":
            r = ocr.ocr_pdf_ex(p, pages=pages, vision=vision)
            if r["error"] and not r["text"]:
                raise ocr.OCRError(r["error"])
            text, done = r["text"], r["ocr_pages"]
            head = (f"В скане распознан текст (страницы {', '.join(map(str, done[:12]))}{'…' if len(done) > 12 else ''} — "
                    "распознаны, возможны опечатки):" if done else "Текст PDF:")
            tail = (f"\n(ещё {r['skipped']} стр. без текста не распознаны — попроси номера страниц: pages)" if r["skipped"] else "")
        else:
            text, _ = ocr.recognize(p, vision=vision)
            head, tail = "На картинке распознан текст (возможны опечатки):", ""
    except ocr.OCRError as e:
        raise ToolError(str(e)) from e
    if not text.strip():
        return f"{p.name}: текста не нашлось — похоже, там только изображение без надписей." + tail
    cut = text[:limit]
    return f"{head}\n{cut}" + ("\n…(дальше обрезано)" if len(cut) < len(text) else "") + tail


PART = 12000          # read_file — кусками по столько знаков (part: 1, 2, …)


def t_read_file(a, ctx):
    try:
        part = max(1, int(a.get("part") or 1))
    except (TypeError, ValueError):
        part = 1
    try:
        # ревью 1.2.1: текст читается байтами, а режется знаками — русский текст в UTF-8 до 2–4 байт на знак: берём с запасом
        r = _ws_call(lambda: _ws(ctx).read(a.get("path", ""), limit=4 * PART * part + 4))
    except ToolError as e:
        out = _outside_doc(a.get("path"), ctx)              # №1579: «Выписка.pdf» на рабочем столе — файл есть, а читать его модель писала скрипты
        if out is not None:
            return _read_outside(out, part, a, ctx)
        # №1520: модель сочинила путь (`C:\\Users\\…\\HomeChats\\…`) — подскажем настоящие пути присланного
        eng = ctx.get("engine")
        import att_more
        hint = att_more.paths_hint(getattr(eng, "_att_read", None) or {}) if eng is not None and "нет" in str(e) else ""
        raise ToolError(f"{e}. Путь не угадывай: присланные файлы — {hint} (part — продолжение)" if hint else str(e)) from e
    if not r.get("binary"):
        t = r.get("text") or ""
        if part > 1 and len(t) <= PART * (part - 1):
            return f"{r.get('path')}: это уже конец файла — кусков всего {max(1, -(-len(t) // PART))}."
        if part > 1 or len(t) > PART:
            piece, more = t[PART * (part - 1):PART * part], len(t) > PART * part or bool(r.get("truncated"))
            return piece + (f"\n…(кусок {part}; дальше — part {part + 1})" if more else f"\n(кусок {part} — конец файла)")
    rel = str(r.get("path") or "")
    ext = Path(rel).suffix.lower()
    if ext == ".pdf" or (r.get("binary") and ext in OCR_EXTS):     # скан PDF, фото документа — распознать (№68)
        try:
            p = _ws(ctx)._vault_path(rel) if rel.startswith("obsidian:") else _ws(ctx).safe(rel)
        except Exception:  # noqa: BLE001
            p = None
        if p is not None and p.is_file():
            if ext != ".pdf":
                return _ocr_say(p, ctx)
            import ocr
            try:
                if ocr.pdf_needs_ocr(p):
                    return _ocr_say(p, ctx, pages=a.get("pages"))
            except ToolError as e:
                if not r.get("text", "").strip():
                    raise
                log.info("read_file: сканы в %s не распознались: %s", rel, e)
    if r.get("binary"):
        return f"{r['path']} — не текстовый файл ({r['size']} байт)."
    return r["text"] + ("\n…(дальше обрезано — продолжение: part 2)" if r.get("truncated") else "")


def _inside(x, bases):
    """Настоящий путь (ссылка ведёт куда угодно) — внутри дома или папок человека, не в скрытых; в доме — и не в служебных. -> Path | None."""
    x, home = Path(x).resolve(), Path.home().resolve()
    ok_ = None
    for base in bases:
        try:
            rel = x.relative_to(base)
        except ValueError:
            continue
        if any(q.startswith(".") or base == home and q.lower() in ("appdata", "library") for q in rel.parts):
            return None
        ok_ = x
    return ok_


def _outside_doc(raw, ctx):
    """Документ вне папки ассистента: полный путь внутри домашней папки или имя файла из «Моих файлов», «Загрузок», «Документов», «Рабочего
    стола» (самый новый) -> Path | None. Замок «Файлы: только папка ассистента» — None; скрытые и служебные папки — None."""
    raw = str(raw or "").strip().strip("«»\"'")
    eng = ctx.get("engine")
    st = getattr(eng, "s", None)
    if not raw or st is None or (st.get("privacy") or {}).get("files") == "folder":
        return None
    from knowledge import EXTS as KX
    ok = KX | OCR_EXTS
    p = Path(raw).expanduser()
    if Path(raw).suffix.lower() not in ok:
        return None

    def mine(x, bases):
        q = _inside(x, bases)
        return q if q is not None and q.is_file() else None
    try:
        import file_ask as FA
        root = Path(_ws(ctx).ensure())
        own = FA.own_folders(st)
        spots = FA.places(root, own=own)
        bases = [Path.home().resolve()] + [Path(x[1]).resolve() for x in spots]
        if p.is_absolute():
            return mine(p, bases)
        if re.search(r"[\\/]", raw):                       # «ИП/Акты/акт.docx» — от подключённой папки или вместе с её именем
            tries = [q for f in own for q in (Path(f) / raw, Path(f).parent / raw)] if ".." not in raw else []
            return next((q for q in (mine(x, bases) for x in tries) if q), None)
        pool, _full = FA.collect(spots, private=(root / "Память", root / "Дневник"))
        same = sorted((x for x in pool if x[1].lower() == raw.lower()), key=lambda x: -x[2])
        return next((q for q in (mine(x[0], bases) for x in same) if q), None)
    except (OSError, ValueError, TypeError, IndexError):
        return None


def t_files_list(a, ctx):
    """«Файлы», op list (№1629): что в папке — или где файл / папка с таким именем. Места — папка ассистента, «Загрузки», «Документы», рабочий стол…
    и подключённые папки. Пути — полные: с ними работают read, find, replace."""
    import file_ask as FA
    eng = ctx.get("engine")
    st = getattr(eng, "s", None) or {}
    lock = (st.get("privacy") or {}).get("files") == "folder"
    root = Path(_ws(ctx).ensure())
    own = FA.own_folders(st)
    private, inside = (root / "Память", root / "Дневник"), str(root) if lock else ""
    raw = str(a.get("path") or "").strip().strip("«»\"'")
    want = str(a.get("text") or "").strip()
    spots = FA.places(root, lock, own)
    p = Path(raw).expanduser() if raw else None
    outside = ("Места: " + ", ".join(dict.fromkeys(x[2] for x in spots if Path(x[1]).is_dir())) + ". Папка на другом диске или в другом месте — пусть человек "
               "подключит её: «Мои файлы» → «Подключить папку» — или скажет полный путь.")
    if p is not None and not p.is_absolute() and re.search(r"[\\/]", raw) and ".." not in raw:
        p = next((q for f in [str(root)] + own for q in (Path(f) / raw, Path(f).parent / raw) if q.is_dir()), p)
    if p is not None and not p.is_dir() and re.search(r"[\\/]", raw) and ".." not in raw:
        return _near_path(raw, want, spots, lock, root, private, inside, outside)
    if p is not None and p.is_absolute():
        real = p.resolve()
        if lock and real != root.resolve() and root.resolve() not in real.parents:
            raise ToolError("в «Безопасности» стоит замок «Файлы: только папка Dewiar» — другие папки не смотрю")
        if any(real == y.resolve() or y.resolve() in real.parents for y in private):
            raise ToolError("это служебная папка — её не показываю")
        if not lock and _inside(real, [Path.home().resolve(), root.resolve()] + [Path(x[1]).resolve() for x in spots]) is None:
            raise ToolError(f"папка «{raw}» не подключена — без этого в неё не смотрю. Скажи человеку: «Мои файлы» → «Подключить папку» → выбрать её, и повтори просьбу")
        return _folder_say(real, want, FA, private, inside)
    name = " ".join(x for x in (raw, want) if x)
    if not name:                                           # без имени — где вообще искать
        return outside + ("" if not own else " Подключены: " + "; ".join(own) + ".")
    dirs, _f = FA.collect(spots, folder=True, private=private, inside=inside)
    dirs = [(str(x[1]), Path(x[1]).name, 0, x[2]) for x in spots if x[0] == "own"] + dirs
    files, full = FA.collect(spots, private=private, inside=inside)
    hits = FA.choose(raw or want, "", dirs) if raw or want else []
    if not lock:                                           # папка-ссылка на неподключённое или скрытое — не открываем и по имени
        bases = [Path.home().resolve(), root.resolve()] + [Path(x[1]).resolve() for x in spots]
        hits = [x for x in hits if _inside(x[0], bases) is not None]
    if len(hits) == 1:
        return _folder_say(Path(hits[0][0]), want if raw else "", FA, private, inside)
    fh = FA.choose(name, "", files)
    if not hits and not fh:
        hits, fh = FA.choose(name, "", dirs, near=True), FA.choose(name, "", files, near=True)
        if hits or fh:
            name += "» — точного нет, похожее: «" + name
    if not hits and not fh:
        return f"«{name}» не нашлось{'' if full else ' (просмотрено не всё)'}. {outside}"
    return f"«{name}»:\n" + "\n".join([f"- папка {x[0]}" for x in hits[:12]] + [f"- {x[0]}" for x in fh[:20]])


def _near_path(raw, want, spots, lock, root, private, inside, outside):
    """Такого пути нет (модель собрала его на слух: «…\\Акт и Приложение\\12_2026») — ищем по частям среди подключённого; нашлась одна папка — её содержимое."""
    import file_ask as FA
    dirs, _f = FA.collect(spots, folder=True, private=private, inside=inside)
    dirs = [(str(x[1]), Path(x[1]).name, 0, x[2]) for x in spots if x[0] == "own"] + dirs
    files, _f = FA.collect(spots, private=private, inside=inside)
    hits = FA.by_parts(raw, dirs, files)
    if not lock:
        bases = [Path.home().resolve(), root.resolve()] + [Path(x[1]).resolve() for x in spots]
        hits = [x for x in hits if _inside(x[0], bases) is not None]
    if not hits:
        raise ToolError(f"папки «{raw}» нет. {outside}")
    if os.path.normcase(hits[0][0]) == os.path.normcase(raw):      # это и есть путь — к файлу, а не к папке
        return f"Это файл: {hits[0][0]}"
    if len(hits) == 1 and Path(hits[0][0]).is_dir():
        return f"Точно такого пути — «{raw}» — нет, нашла похожую папку. " + _folder_say(Path(hits[0][0]), want, FA, private, inside)
    return f"Точно такого пути — «{raw}» — нет, похожее:\n" + "\n".join(f"- {'папка ' if Path(x[0]).is_dir() else ''}{x[0]}" for x in hits[:20])


def _folder_say(d, want, FA, private, inside):
    got, full = FA.scan(d, depth=0 if not want else 6, private=private, inside=inside)
    if want:
        names = [(i, x[1]) for i, x in enumerate(got)]
        keep = set(FA.rank(want, names) or FA.rank(want, names, near=True))
        got = [x for i, x in enumerate(got) if i in keep]
    dirs, files = sorted((x for x in got if x[2]), key=lambda x: x[1].lower()), sorted((x for x in got if not x[2]), key=lambda x: -x[3])
    if not dirs and not files:
        return f"В папке {d} " + (f"ничего похожего на «{want}» нет." if want else "пусто.")
    rows = [f"- папка {x[0]}" for x in dirs[:40]] + [f"- {x[0]}" for x in files[:60]]
    more = len(dirs) + len(files) - len(rows)
    return f"Папка {d}: файлов {len(files)}, папок {len(dirs)}{'' if full else ' (просмотрено не всё)'}.\n" + "\n".join(rows) + (f"\n…и ещё {more}" if more > 0 else "")


def _read_outside(p, part, a, ctx):
    if p.stat().st_size > 60_000_000:
        raise ToolError(f"«{p.name}» слишком большой, чтобы прочитать его в разговоре")
    if p.suffix.lower() in OCR_EXTS:
        return _ocr_say(p, ctx)
    if p.suffix.lower() == ".pdf":
        import ocr
        if ocr.pdf_needs_ocr(p):
            return _ocr_say(p, ctx, pages=a.get("pages"))
    from knowledge import extract
    try:
        t = extract(p) or ""
    except Exception as e:  # noqa: BLE001
        raise ToolError(f"«{p.name}» не прочитался: {e}") from e
    if not t.strip():
        raise ToolError(f"в «{p.name}» текста не нашлось")
    n = max(1, -(-len(t) // PART))
    if part > n:
        return f"{p.name}: это уже конец файла — кусков всего {n}."
    return t[PART * (part - 1):PART * part] + (f"\n…(кусок {part} из {n}; дальше — part {part + 1})" if part < n else f"\n(кусок {part} из {n} — конец файла)" if n > 1 else "")


OCR_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff"}


def _doc_path(a, ctx, exts=None):
    """Документ для doc_find / doc_replace: полный путь, путь в папке ассистента или имя файла из «Входящих» (то, что
    человек прислал) — самый свежий с таким именем."""
    import docedit as DE
    raw = str(a.get("path") or "").strip().strip("«»\"'")
    if not raw:
        raise ToolError("какой документ? Назови файл (путь или имя из «Входящих»)")
    p = Path(raw).expanduser()
    if not p.is_absolute():
        try:
            p = _ws(ctx).safe(raw)
        except Exception:  # noqa: BLE001
            p = Path(raw)
    # №1152 (28.11): назвали путь (с папками) — ищем ровно его: нет — так и говорим, а не правим похожий файл из «Входящих»
    if not p.is_file() and not re.search(r"[\\/]", raw):
        try:
            inbox = _ws(ctx).ensure() / "Входящие"
            cands = sorted((x for x in inbox.rglob("*") if x.is_file() and x.suffix.lower() in (exts or DE.EXTS)
                            and (x.name == Path(raw).name or Path(raw).stem.lower() in x.stem.lower())),
                           key=lambda x: x.stat().st_mtime, reverse=True)
            p = cands[0] if cands else p
        except Exception:  # noqa: BLE001
            pass
    if not p.is_file():                                    # №1629: документ в подключённой папке, на рабочем столе, в «Загрузках»
        p = _outside_doc(raw, ctx) or p
    if not p.is_file():
        raise ToolError(f"документа «{raw}» не нашла — пришли его ещё раз или назови полный путь")
    if exts is not None:
        return p
    if p.suffix.lower() not in DE.EXTS:
        raise ToolError(f"«{p.name}»: точечно правлю Word, Excel, PowerPoint и OpenOffice (docx, xlsx, pptx, odt). PDF — "
                        "сначала сохранить в Word.")
    return p


def _ws_rel(p, ctx):
    try:
        return Path(p).resolve().relative_to(_ws(ctx).root.resolve()).as_posix()
    except (ValueError, OSError, AttributeError):
        return str(p)


def t_doc_find(a, ctx):
    """Где в документе встречается текст — как grep, до правки: чтобы заменить ровно то, что нужно."""
    import docedit as DE
    p = _doc_path(a, ctx)
    if not str(a.get("text") or "").strip():          # №892: пустой поиск давал «найдено 40: Дата, Дата…» вместо содержимого
        raise ToolError(f"что найти в «{p.name}»? Чтобы прочитать документ или таблицу целиком — read_file "
                        f"с путём {_ws_rel(p, ctx)}")
    try:
        hits = DE.find(p, str(a.get("text") or ""), whole=bool(a.get("whole_word")))
    except DE.DocEditError as e:
        raise ToolError(str(e)) from e
    if not hits:
        return f"В «{p.name}» «{a.get('text')}» не встречается."
    return (f"«{p.name}»: найдено {len(hits)}" + (" (показаны первые 40)" if len(hits) >= 40 else "") + ":\n"
            + "\n".join(f"- {h['part']}, абзац {h['para']}: {h['text']}" for h in hits))


def t_archive_open(a, ctx):
    """Архив .zip, который прислал человек: безопасно распаковать рядом и сказать, что внутри (владелец 12.11)."""
    import docedit as DE
    p = _doc_path(a, ctx, exts={".zip", ".rar", ".7z"})
    try:
        r = DE.unpack(p)
    except DE.DocEditError as e:
        raise ToolError(str(e)) from e
    fs = r["files"]
    size = lambda n: f"{n / 1048576:.1f} МБ" if n >= 1048576 else f"{max(1, n // 1024)} КБ"   # noqa: E731
    lines = [f"- {f} ({size(n)})" for f, n in fs[:60]]
    return (f"Распаковала «{p.name}» в папку «{Path(r['dir']).name}» рядом: {len(fs)} файлов"
            + (f", пропущено небезопасных {len(r['skipped'])}" if r["skipped"] else "") + ":\n" + "\n".join(lines)
            + (f"\n… и ещё {len(fs) - 60}" if len(fs) > 60 else "")
            + f"\nПапка: {r['dir']}. Читать файл — read_file с полным путём; документы Office править — doc_find / doc_replace; "
            "обработать много файлов и собрать результат — start_task (навык archive). Скажи коротко, что в архиве.")


def t_insight_ask(a, ctx):
    """«Радар» (docs/RADAR.md): бриф, тренды и разобранные материалы ниши человека — по запросу или самое важное."""
    eng = ctx.get("engine")
    if eng is None:
        raise ToolError("Радар работает в программе на компьютере")
    import engine_insight
    return fit_json(engine_insight.ask_tool(eng, str(a.get("query") or "")), 9000)


def fit_json(obj, limit):
    """JSON не длиннее limit — без обрыва посреди строки (№1147, 28.11: [:9000] резал объект и модель получала битый JSON).
    Длинно — убираем последние элементы самых длинных списков и отмечаем «_cut»; потом — укорачиваем длинные строки."""
    import copy
    d = copy.deepcopy(obj)
    s = json.dumps(d, ensure_ascii=False)
    for _ in range(400):
        if len(s) <= limit:
            return s
        lists = [v for v in (d.values() if isinstance(d, dict) else []) if isinstance(v, list) and v]
        lists += [w for v in (d.values() if isinstance(d, dict) else []) if isinstance(v, dict) for w in v.values() if isinstance(w, list) and w]
        if not lists:
            break
        max(lists, key=lambda x: len(json.dumps(x, ensure_ascii=False))).pop()
        if isinstance(d, dict):
            d["_cut"] = "не всё вошло — уточни вопрос, если нужно больше"
        s = json.dumps(d, ensure_ascii=False)

    def short(v, n):
        if isinstance(v, str):
            return v if len(v) <= n else v[:n] + "…"
        if isinstance(v, list):
            return [short(x, n) for x in v]
        if isinstance(v, dict):
            return {k: short(x, n) for k, x in v.items()}
        return v
    for n in (600, 300, 120, 60):
        s = json.dumps(short(d, n), ensure_ascii=False)
        if len(s) <= limit:
            return s
    return json.dumps({"_cut": "ответ слишком большой — уточни вопрос"}, ensure_ascii=False)


def t_doc_replace(a, ctx):
    """Точечная замена в документе Office (владелец 12.11): оформление, таблицы, колонтитулы не трогаются; оригинал цел —
    результат рядом «(исправлено)»."""
    import docedit as DE
    p = _doc_path(a, ctx)
    reps = a.get("replacements") or []
    if isinstance(reps, dict):
        reps = [{"find": k, "replace": v} for k, v in reps.items()]
    pairs = [(str(x.get("find") or ""), str(x.get("replace") or "")) for x in reps if isinstance(x, dict)]
    if not pairs and a.get("find"):
        pairs = [(str(a["find"]), str(a.get("replace") or ""))]
    out = None
    if str(a.get("save_as") or "").strip():                 # «такой же план на этот год» — новое имя рядом с образцом
        nm = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", str(a["save_as"])).strip()[:120]
        out = p.with_name(nm if nm.lower().endswith(p.suffix.lower()) else nm + p.suffix)
        if out.resolve() == p.resolve():
            raise ToolError("save_as — другое имя: образец не перезаписываю")
    try:
        r = DE.replace(p, pairs, out=out, whole=bool(a.get("whole_word")))
    except DE.DocEditError as e:
        raise ToolError(str(e)) from e
    done = [f"«{f}» → «{t}»: {n}" for (f, t), n in zip(pairs, r["counts"]) if n]
    if not r["out"]:
        return (f"В «{p.name}» ничего из этого не нашлось: " + ", ".join(f"«{x}»" for x in r["missing"]) +
                ". Проверь написание (doc_find) — файл не менялся.")
    opener = ctx.get("show_file")
    if callable(opener):
        try:
            opener(r["out"])
        except Exception:  # noqa: BLE001
            pass
    return (f"Готово: «{Path(r['out']).name}» рядом с оригиналом (оригинал не тронут). Заменено: " + "; ".join(done)
            + (". Не нашлось: " + ", ".join(f"«{x}»" for x in r["missing"]) if r["missing"] else "")
            + ". Оформление, таблицы и колонтитулы — как были. Скажи коротко, сколько и что заменено, и где файл.")


# куда смотреть, если назвали только имя файла («распознай скан.pdf»): папки, куда файлы обычно попадают
OCR_DIRS = ("Загрузки", "Downloads", "Рабочий стол", "Desktop", "Документы", "Documents", "Изображения", "Pictures")


def _ocr_path(a, ctx):
    """Путь из просьбы -> файл: полный путь или ~/…, затем папка ассистента, потом «Загрузки», «Рабочий стол»,
    «Документы», «Изображения» по имени. Только картинки и PDF — инструмент не читает другие файлы."""
    raw = str(a.get("path") or "").strip().strip("«»\"'")
    if not raw:
        raise ToolError("назови файл: путь к картинке или PDF")
    cands = [Path(os.path.expanduser(raw))]
    try:
        cands.append(_ws(ctx).safe(raw))
    except Exception:  # noqa: BLE001
        pass
    if not Path(raw).is_absolute():
        homes = [Path.home()] + ([pictures_dir().parent] if pictures_dir().parent != Path.home() else [])
        cands += [h / d / raw for h in homes for d in OCR_DIRS]
        if "/" not in raw and "\\" not in raw:              # только имя — ещё по всей папке ассистента («Входящие», заметки)
            try:
                cands += [next(iter(_ws(ctx).ensure().rglob(raw)), None)]
            except Exception:  # noqa: BLE001
                pass
    cands = [c for c in cands if c is not None]
    for c in cands:
        try:
            if c.is_file():
                if c.suffix.lower() not in OCR_EXTS | {".pdf"}:
                    raise ToolError(f"{c.name} — не картинка и не PDF; текст обычных файлов читает read_file")
                return c
        except OSError:
            continue
    raise ToolError(f"файла «{raw}» не нашлось — уточни полный путь")


def t_ocr(a, ctx):
    """Распознать текст на картинке или в скане PDF; install — поставить распознавание (ocr.install, в фоне)."""
    if a.get("install"):
        eng = ctx.get("engine")
        if eng is None or not hasattr(eng, "ocr_install_start"):
            raise ToolError("поставить отсюда нельзя")
        return eng.ocr_install_start()
    return _ocr_say(_ocr_path(a, ctx), ctx, pages=a.get("pages"))


def t_lab_write(a, ctx):
    rel = _ws_call(lambda: _ws(ctx).lab_write(a.get("name", ""), a.get("content", "")))
    return f"Файл сохранён: {rel}"


def t_lab_run(a, ctx):
    if base.DRY:                                              # тесты: записываем и всё равно запускаем (скрипт — в лаборатории)
        base.launch(["lab_run", a.get("name", "")])
    r = _ws_call(lambda: _ws(ctx).lab_run(a.get("name", ""), a.get("args", "")))
    return f"Код завершения {r['code']}. Вывод (полностью — {r['log']}):\n{r['output'] or '(пусто)'}"


def _transcripts(ctx):
    T = ctx.get("transcripts")
    if T is None or not T.on():
        raise ToolError("Расшифровка — в «Диктофоне»: включите его в «Плагинах» → «Диктофон» (студия на компьютере)")
    return T


def t_transcribe(a, ctx):
    """Плагин «Расшифровка» (1.0.33): аудио или видео -> текст с метками времени и .srt; идёт в фоне, готово — Лира скажет."""
    try:
        return _transcripts(ctx).tool_start(a.get("path") or "", a.get("name") or "")
    except ValueError as e:
        raise ToolError(str(e)) from e


def t_transcripts(a, ctx):
    """Расшифровки: список, поиск фразы по всем записям (с метками времени) или текст одной записи — для выжимки и вопросов."""
    try:
        return _transcripts(ctx).tool_find(a.get("query") or "", a.get("id") or "", a.get("name") or "")
    except ValueError as e:
        raise ToolError(str(e)) from e
