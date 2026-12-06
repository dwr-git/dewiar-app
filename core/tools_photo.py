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


def _safe(title):
    t = re.sub(r"[\\/:*?\"<>|\n\r\t]+", " ", str(title or "")).strip()[:60]
    return t or "Фото " + datetime.now().strftime("%d.%m %H-%M")


def t_photo(a, ctx):
    s = ctx.get("settings")
    op = str(a.get("op") or ("edit" if a.get("files") else "make")).strip().lower()
    if op not in ("make", "edit"):
        raise ToolError("op: make — нарисовать новое, edit — переделать приложенные фото (files)")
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
        miss = [str(n) for n, f in zip(names, found) if f is None]
        if miss or not found:
            raise ToolError(f"не нашла фото: {', '.join(miss) or 'files пуст'} — возьми путь из «Вложения»")
        body["images"] = [_jpeg_b64(f) for f in found]
        if a.get("mask"):
            m = _find(ws, a["mask"])
            if m is None:
                raise ToolError("не нашла маску")
            body["mask"] = _mask_b64(m)
        path = "/images/edits"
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
    out_dir = root / "Рисунки"
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = _safe(a.get("title"))
    saved, items = [], []
    from PIL import Image
    for i, b in enumerate(pics):
        png = base64.b64decode(b)
        dst, n = out_dir / f"{stem}{'' if len(pics) == 1 else f' {i + 1}'}.png", 2
        while dst.exists():
            dst, n = out_dir / f"{stem}{'' if len(pics) == 1 else f' {i + 1}'} ({n}).png", n + 1
        dst.write_bytes(png)
        saved.append(dst)
        im = Image.open(io.BytesIO(png))
        items.append({"src": "data:image/jpeg;base64," + _jpeg_b64(im, 512, 82), "full": "data:image/jpeg;base64," + _jpeg_b64(im, 1280, 90),
                      "title": dst.stem, "path": dst.relative_to(root).as_posix()})
    eng = ctx.get("engine")
    if eng is not None and hasattr(eng, "show_media"):
        eng.show_media(items, stem)
    secs = time.monotonic() - t0
    rel = ", ".join(f"«{p.relative_to(root).as_posix()}»" for p in saved)
    what = "Переделала фото" if op == "edit" else ("Нарисовала картинку" if len(saved) == 1 else f"Нарисовала картинок: {len(saved)}")
    return (f"{what} за {secs:.0f} с — уже на экране, сохранено: {rel} (папка ассистента → «Рисунки»). Скажи это одной короткой "
            "фразой; что нарисовано — не описывай подробно, человек видит сам.")
