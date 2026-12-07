"""«Фото» (1.1.48; владелец 06.12: «генерация изображений должна входить в Лиру как постоянный обязательный компонент…
чтобы можно было и просто в диалоге к Лире прикрепить фото и попросить что-то с ним сделать, и получить в ответ
переделанное»). Одно действие photo: нарисовать картинку (op make) или переделать приложенные фото (op edit: первое —
что правим, остальные — образцы: «надень на меня платье со второго фото»).

Рисует и правит облако Dewiar (генератор в «Мощностях», FLUX.2 [klein]). Умеет ли оно сейчас — знает программа
(cloud.img, свежо с каждым зарядом): не умеет — действия у модели нет вовсе (модуль «Фото», modules.py), и Лира не
обещает. Подсказку генератору — по-английски: модель пишет её сама, а если пришла русская — переводит программа тем же
мозгом (генератор понимает английский заметно лучше). Готовое — в «Рисунки» папки ассистента и сразу на экран."""
import base64
import io
import logging
import re
import time
from datetime import datetime
from pathlib import Path

from tools_base import ToolError

log = logging.getLogger("dewiar.photo")

# пропорции -> размер (стороны кратны 16, до 1536 — как у генератора)
ASPECTS = {"1:1": (1024, 1024), "16:9": (1344, 768), "9:16": (768, 1344), "4:3": (1152, 864), "3:4": (864, 1152),
           "3:2": (1216, 816), "2:3": (816, 1216)}
CYR = re.compile(r"[а-яё]", re.I)
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".heic")
SIDE = 1024                          # фото уходят в облако не больше 1024 по длинной стороне — быстрее и надёжнее по сети
FRESH = 30 * 60                      # «последняя картинка» для правки без вложения — нарисованная не раньше получаса назад
LAST = {}                            # {"ts", "path"} — последняя картинка, что нарисовала или переделала Лира (на процесс)

# Владелец 07.12, 00:4x: картинка уже на экране, «сделай в полный рост, а платье — зелёным» — фото не приложено, и Лира
# ничего не вызвала, а сказала «сделала». Владелец 07.12, 00:52: «Сгенерируй фото … девушки в зелёном платье» — «Готово, фото
# на экране» без единого действия. Просьба нарисовать (или поправить только что нарисованное) — гарантия программы, не модели
_MAKE = re.compile(r"(?<![а-яё])(?:нарисуй|нарисовать|сгенерируй|сгенерировать|сгенерь|создай|создать|сделай|сделать|"
                   r"изобрази|покажи\s+как\s+выглядит|draw|generate|create|make)(?![а-яё])", re.I)
_PIC = re.compile(r"(?<![а-яё])(?:фото\w*|фотк\w*|картинк\w*|изображени\w*|рисун\w*|портрет\w*|аватар\w*|обо(?:и|ев)|"
                  r"постер\w*|иллюстраци\w*|обложк\w*|баннер\w*|шапк\w*\s+(?:для\s+)?(?:ютуб|youtube|канал)\w*|превью|"
                  r"picture|image|photo|portrait|banner|thumbnail)(?![а-яё])", re.I)
_TUNE = re.compile(r"(?<![а-яё])(?:сделай|сделать|поменяй|поменять|перекрась|перекрасить|измени|изменить|замени|заменить|"
                   r"убери|убрать|добавь|добавить|надень|одень|переодень|перерисуй|переделай|переделать|поправь|исправь|"
                   r"пусть|а\s+теперь|теперь)(?![а-яё])", re.I)
_NOT_PIC = re.compile(r"(?<![а-яё])(?:напомин|будильник|таймер|заметк|музык|песн|письм|сообщени|задач|звонок|позвони)", re.I)


# с приложенным фото: что-то про вид картинки (логотип, фон, одежда…) — переделать её; таблица, текст, перевод — не картинка
_LOOK = re.compile(r"(?<![а-яё])(?:логотип\w*|фон\w*|стил\w*|цвет\w*|плать\w*|одежд\w*|причёск\w*|прическ\w*|улыбк\w*|"
                   r"качеств\w*|аватар\w*|обложк\w*|баннер\w*|мульт\w*|аниме|акварел\w*|рисунок|эмблем\w*|значок|иконк\w*)(?![а-яё])", re.I)
_DATA = re.compile(r"(?<![а-яё])(?:таблиц\w*|распозна\w*|прочита\w*|прочти|переведи|перевод\w*|опиши|описани\w*|excel|эксел\w*|"
                   r"документ\w*|список|текст\s+с|расшифру\w*|посчитай)(?![а-яё])", re.I)


def caps(s):
    """{gen, edit} — что умеет облако с картинками сейчас (core/cloud.py: с каждым зарядом)."""
    if s is None or not s.get("cloud", "key"):
        return {"gen": False, "edit": False}
    im = s.get("cloud", "img") or {}
    return {"gen": bool(im.get("gen")), "edit": bool(im.get("edit"))}


def to_english(text, s, ask=None):
    """Русская подсказка -> английская (тем же мозгом, коротко). Не вышло — как есть: генератор поймёт и так, хуже."""
    text = str(text or "").strip()
    if not CYR.search(text):
        return text
    try:
        if ask is None:
            from llm import stream_events
            prof = s.active_llm() if s is not None else None
            if not prof:
                return text
            prof = dict(prof, temperature=0.2, max_tokens=400)
            ask = lambda sys_, u: "".join(v for k, v in stream_events(prof, sys_, [{"role": "user", "content": u}], tools=None)  # noqa: E731
                                          if k == "text")
        out = ask("Translate the image description into fluent English for an image generator. Keep every detail, names "
                  "and quoted text as is. Reply with the English text only.", text)
        out = re.sub(r"^\s*(?:english|translation)\s*:\s*", "", str(out or "").strip(), flags=re.I).strip().strip('"')
        return out if out and not CYR.search(out[:60]) else text
    except Exception as e:  # noqa: BLE001
        log.info("Фото: перевод подсказки не вышел (%s) — как есть", e)
        return text


def _find(ws, name):
    """Путь из вызова (относительно папки ассистента, «Входящие/…», или полный в домашней папке) -> Path картинки."""
    raw = str(name or "").strip().strip("«»\"'")
    if not raw:
        return None
    root = Path(ws.root) if ws is not None else Path.home()
    p = Path(raw).expanduser()
    cands = [p] if p.is_absolute() else [root / raw, root / "Входящие" / raw, root / "Рисунки" / raw]
    for c in cands:
        try:
            c = c.resolve()
        except OSError:
            continue
        if c.is_file() and c.suffix.lower() in IMG_EXT and (c.is_relative_to(root.resolve()) or c.is_relative_to(Path.home().resolve())):
            return c
    return None


def _jpeg_b64(path_or_im, side=SIDE, q=88):
    from PIL import Image, ImageOps
    im = path_or_im if not isinstance(path_or_im, (str, Path)) else Image.open(path_or_im)
    im = ImageOps.exif_transpose(im).convert("RGB")
    if max(im.size) > side:
        k = side / max(im.size)
        im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=q)
    return base64.b64encode(b.getvalue()).decode()


def _mask_b64(path):
    from PIL import Image
    im = Image.open(path).convert("L")
    if max(im.size) > SIDE:
        k = SIDE / max(im.size)
        im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))))
    b = io.BytesIO()
    im.save(b, "PNG")
    return base64.b64encode(b.getvalue()).decode()


def last_picture(ws, now=None):
    """Последняя картинка Лиры за полчаса (её только что нарисовали — «сделай платье зелёным» про неё) -> Path или None."""
    now = time.time() if now is None else now
    p = LAST.get("path")
    if p and now - LAST.get("ts", 0) <= FRESH and Path(p).is_file():
        return Path(p)
    root = Path(ws.root) if ws is not None else None
    if root is None or not (root / "Рисунки" / "Фото").is_dir():
        return None
    pics = [(f.stat().st_mtime, f) for f in (root / "Рисунки" / "Фото").glob("*.png")]
    pics = [x for x in pics if now - x[0] <= FRESH]
    return max(pics)[1] if pics else None


def attached_images(said):
    """Картинки из «Вложения:» вопроса («[Картинка «IMG.jpg» — приложена ниже, сохранена: Входящие/IMG.jpg]») -> пути."""
    tail = str(said or "").split("\n\nВложения:", 1)
    if len(tail) < 2:
        return []
    out = [m.strip() for m in re.findall(r"сохранен[аоы]?:\s*([^\]\n]+?)\s*\]", tail[1])]
    return [x for x in out if x.lower().endswith(IMG_EXT)][:4]


def photo_asked(ask, ws=None, now=None):
    """Просьба нарисовать ("make") или поправить только что нарисованное ("edit") -> op или "".
    Вопрос («можешь нарисовать?») — не просьба; дела, заметки, музыка — не про картинку.
    Приложено фото и просят сделать из него («логотип на основе прикреплённого») — "edit" этого фото (№1365)."""
    a = re.sub(r"\s+", " ", str(ask or "").split("\n\nВложения:")[0]).strip()
    if not a or a.endswith("?") or len(a) < 6 or _NOT_PIC.search(a) or _DATA.search(a):
        return ""
    if attached_images(ask) and (_MAKE.search(a) or _TUNE.search(a)) and (_PIC.search(a) or _LOOK.search(a)):
        return "edit"
    if _MAKE.search(a) and _PIC.search(a) or re.search(r"(?<![а-яё])(?:нарисуй|нарисуйте|изобрази|сгенерируй)(?![а-яё])", a, re.I):
        return "edit" if re.search(r"(?<![а-яё])(?:это|эту|этой|на\s+нём|на\s+ней|её|ее)\s+(?:фото|картинк)", a, re.I) \
            and last_picture(ws, now) else "make"
    if _TUNE.search(a) and last_picture(ws, now) is not None:
        return "edit"
    return ""


def _safe(title):
    t = re.sub(r"[\\/:*?\"<>|\n\r\t]+", " ", str(title or "")).strip()[:60]
    return t or "Фото " + datetime.now().strftime("%d.%m %H-%M")


def t_photo(a, ctx):
    s = ctx.get("settings")
    op = str(a.get("op") or ("edit" if a.get("files") else "make")).strip().lower()
    if op not in ("make", "edit"):
        raise ToolError("op: make — нарисовать новое, edit — переделать приложенные фото (files)")
    if op == "make" and a.get("files") and not a.get("format"):
        # №1371 (07.12): «создай на основе прикреплённого изображения логотип» — модель звала make с files, и генератор
        # рисовал новое, не глядя на фото. Есть фото — это правка по нему (облако видит его и держит его размер)
        op = "edit"
    can = caps(s)
    if not can["gen"] or (op == "edit" and not can["edit"]):
        raise ToolError(("Править фото облако Dewiar сейчас не умеет" if op == "edit" and can["gen"] else
                         "Рисовать картинки облако Dewiar сейчас не умеет (генератор не подключён)")
                        + " — скажи это одной фразой, не обещай и не делай вид, что сделала.")
    prompt = str(a.get("prompt") or "").strip()
    if len(prompt) < 3:
        raise ToolError("prompt — что нарисовать или что изменить, подробно и по-английски")
    ws = ctx.get("workspace")
    body = {"prompt": to_english(prompt, s, ctx.get("_ask"))[:1500], "n": max(1, min(4, int(a.get("count") or 1)))}
    path = "/images/generations"
    if op == "edit":
        names = a.get("files") or []
        names = [names] if isinstance(names, str) else list(names)
        found = [_find(ws, n) for n in names[:4]]
        if not names:                                   # «а платье — зелёным»: правим то, что только что нарисовали
            last = last_picture(ws)
            found = [last] if last is not None else []
        miss = [str(n) for n, f in zip(names, found) if f is None]
        if miss or not found:
            raise ToolError(f"не нашла фото: {', '.join(miss) or 'не приложено и недавних картинок нет'} — возьми путь из «Вложения» "
                            "или попроси человека приложить фото")
        body["images"] = [_jpeg_b64(f) for f in found]
        if a.get("mask"):
            m = _find(ws, a["mask"])
            if m is None:
                raise ToolError("не нашла маску")
            body["mask"] = _mask_b64(m)
        path = "/images/edits"
    else:
        fmt = str(a.get("format") or "").strip()
        if fmt:                                       # обложка: фон без букв нужной пропорции, надпись — программа
            import banner
            if fmt not in banner.FORMATS:
                raise ToolError("format: " + ", ".join(banner.FORMATS))
            w, h = banner.FORMATS[fmt]["gen"]
            body["prompt"], body["n"] = banner.bg_prompt(body["prompt"], fmt)[:1500], 1
        else:
            w, h = ASPECTS.get(str(a.get("aspect") or "1:1"), ASPECTS["1:1"])
        body["size"] = f"{w}x{h}"
    from cloud import CloudError, fetch
    t0 = time.monotonic()
    try:
        d = fetch(s.get("cloud", "url"), s.get("cloud", "key"), path, timeout=300, body=body)
    except CloudError as e:
        raise ToolError(f"облако не нарисовало: {e} — скажи это одной фразой") from e
    pics = [x.get("b64_json") for x in (d.get("data") or []) if x.get("b64_json")]
    if not pics:
        raise ToolError("облако ответило без картинки — скажи, что не вышло, и предложи попробовать ещё раз")
    root = Path(ws.ensure() if ws is not None and hasattr(ws, "ensure") else (ws.root if ws is not None else Path.home()))
    out_dir = root / "Рисунки" / "Фото"                 # то же место, что у страницы «Фото» (плёнка там их видит)
    out_dir.mkdir(parents=True, exist_ok=True)
    fmt = str(a.get("format") or "").strip() if op == "make" else ""
    text, sub = str(a.get("text") or "").strip(), str(a.get("sub") or "").strip()
    stem = _safe(a.get("title") or text)
    saved, items = [], []
    from PIL import Image
    meta_x = {}
    for i, b in enumerate(pics):
        png = base64.b64decode(b)
        if fmt:                                       # фон — в «Фоны» (надпись потом можно поменять на странице «Рисунков»)
            import banner
            (out_dir / "Фоны").mkdir(exist_ok=True)
            bgf, n = out_dir / "Фоны" / f"{stem}.png", 2
            while bgf.exists():
                bgf, n = out_dir / "Фоны" / f"{stem} ({n}).png", n + 1
            bgf.write_bytes(png)
            out = io.BytesIO()
            banner.compose(Image.open(bgf), fmt, text, sub, str(a.get("font") or "bright"), "center").save(out, "PNG", optimize=True)
            png = out.getvalue()
            meta_x = {"op": "banner", "fmt": fmt, "title": text, "sub": sub, "font": str(a.get("font") or "bright"), "place": "center",
                      "bg": bgf.relative_to(root).as_posix()}
        dst, n = out_dir / f"{stem}{'' if len(pics) == 1 else f' {i + 1}'}.png", 2
        while dst.exists():
            dst, n = out_dir / f"{stem}{'' if len(pics) == 1 else f' {i + 1}'} ({n}).png", n + 1
        dst.write_bytes(png)
        dst.with_suffix(".json").write_text(__import__("json").dumps(
            {"op": op, "prompt": prompt, "prompt_en": body["prompt"], "at": datetime.now().isoformat(timespec="seconds"), **meta_x},
            ensure_ascii=False), encoding="utf-8")
        saved.append(dst)
        LAST.update(ts=time.time(), path=str(dst))
        im = Image.open(io.BytesIO(png))
        items.append({"src": "data:image/jpeg;base64," + _jpeg_b64(im, 512, 82), "full": "data:image/jpeg;base64," + _jpeg_b64(im, 1280, 90),
                      "title": dst.stem, "path": dst.relative_to(root).as_posix()})
    eng = ctx.get("engine")
    if eng is not None and hasattr(eng, "show_media"):
        eng.show_media(items, stem)
    secs = time.monotonic() - t0
    rel = ", ".join(f"«{p.relative_to(root).as_posix()}»" for p in saved)
    what = "Переделала фото" if op == "edit" else ("Нарисовала картинку" if len(saved) == 1 else f"Нарисовала картинок: {len(saved)}")
    if fmt:
        import banner
        W, H = banner.FORMATS[fmt]["size"]
        what = f"Сделала «{banner.FORMATS[fmt]['name']}» {W}×{H}" + (f" с надписью «{text}»" if text else "")
        rel += " — надпись, шрифт и место можно поменять в «Рисунках» без нового фона"
    return (f"{what} за {secs:.0f} с — уже на экране, сохранено: {rel} (папка ассистента → «Рисунки» → «Фото»). Скажи это одной короткой "
            "фразой; что нарисовано — не описывай подробно, человек видит сам.")
