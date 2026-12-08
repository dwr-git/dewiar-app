"""Плагин «Фото» — MCP-сервер (stdio) для своей страницы (ui.html). Владелец 06.12: «генерация изображений должна входить
в Лиру как постоянный обязательный компонент… плагин сделать красивым и удобным», образец — его NeuroTouch: холст,
пропорции и количество, подсказка, «Волшебные команды», кисть-маска, несколько образцов, плёнка результатов.

Рисует и правит облако Dewiar (?p=/images/generations, ?p=/images/edits — генератор из «Мощностей», FLUX.2 [klein]).
В разговоре то же умеет действие ядра photo (core/tools_photo.py); здесь — страница для работы руками. Все действия —
только для страницы (_meta dewiar/page): помощнице их не показываем, у неё есть своё.

Подсказку генератор понимает лучше по-английски: русскую переводим мозгом облака (тот же ключ) — коротким запросом.
Готовое — в «Рисунки/Фото» папки ассистента (видно в «Моих файлах»), рядом — .json с подсказкой и образцами (история).
Для проверок: DEWIAR_CLOUD_URL (…cloud.php?p=) и DEWIAR_CLOUD_KEY дает ядро, DEWIAR_WORKSPACE — папка ассистента."""
import base64
import io
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

ASPECTS = {"1:1": (1024, 1024), "4:3": (1152, 864), "3:4": (864, 1152), "16:9": (1344, 768), "9:16": (768, 1344),
           "3:2": (1216, 816), "2:3": (816, 1216)}
CYR = re.compile(r"[а-яё]", re.I)
SIDE = 1024
PAGE = {"dewiar/page": True}


def folder():
    base = os.environ.get("DEWIAR_WORKSPACE") or str(Path.home() / "Dewiar")
    d = Path(base) / "Рисунки" / "Фото"
    d.mkdir(parents=True, exist_ok=True)
    return d


def cloud():
    import sitecall                                     # ядро — в PYTHONPATH плагина (core/mcp.py)
    if not sitecall.ready():
        raise ValueError("рисует облако Dewiar, а оно не подключено — студия → «Мозг» → «Облако Dewiar»")


def call(path, body=None, timeout=300):
    """Запрос к облаку — общим путём ядра (core/sitecall.py: дома — напрямую, как ядро; №1377)."""
    cloud()
    import sitecall
    return sitecall.call(path, body, timeout)


def status():
    """Что умеет облако сейчас: рисовать, править, сколько осталось на сегодня."""
    try:
        im = (call("/balance", timeout=15).get("images") or {})
    except ValueError as e:
        return {"gen": False, "edit": False, "left": 0, "error": str(e)}
    return {"gen": bool(im.get("gen")), "edit": bool(im.get("edit")), "left": int(im.get("left", -1)), "error": ""}


def english(text):
    """Русская подсказка -> английская мозгом облака; не вышло — как есть."""
    text = str(text or "").strip()
    if not CYR.search(text):
        return text
    try:
        models = call("/models", timeout=15).get("data") or []
        d = call("/chat/completions", {"model": models[0]["id"] if models else "chat", "max_tokens": 400, "temperature": 0.2,
                                        "messages": [{"role": "system", "content": "Translate the image description into fluent English "
                                                      "for an image generator. Keep every detail. Reply with the English text only."},
                                                     {"role": "user", "content": text}]}, timeout=40)
        out = str(((d.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip().strip('"')
        out = re.sub(r"(?s)<think>.*?</think>", "", out).strip()
        return out if out and not CYR.search(out[:60]) else text
    except (ValueError, KeyError, IndexError, TypeError):
        return text


def img_of(x):
    """data:image/…;base64,… или путь в папке ассистента -> картинка PIL (RGB)."""
    from PIL import Image, ImageOps
    s = str(x or "")
    if s.startswith("data:image/"):
        raw = base64.b64decode(s.split(",", 1)[1])
    else:
        root = Path(os.environ.get("DEWIAR_WORKSPACE") or Path.home() / "Dewiar").resolve()
        p = (root / s).resolve() if not Path(s).is_absolute() else Path(s).resolve()
        if not p.is_relative_to(root) or not p.is_file():
            raise ValueError("фото — только из папки ассистента или загруженное сюда")
        raw = p.read_bytes()
    if len(raw) > 30 * 2**20:
        raise ValueError("фото больше 30 МБ")
    return ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")


def b64(im, fmt="JPEG", side=SIDE, q=88):
    from PIL import Image
    if max(im.size) > side:
        k = side / max(im.size)
        im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
    b = io.BytesIO()
    im.save(b, fmt, **({"quality": q} if fmt == "JPEG" else {}))
    return base64.b64encode(b.getvalue()).decode()


def mask_b64(x):
    from PIL import Image
    s = str(x or "")
    raw = base64.b64decode(s.split(",", 1)[1] if s.startswith("data:") else s)
    m = Image.open(io.BytesIO(raw))
    if m.mode in ("RGBA", "LA"):
        m = m.getchannel("A")                         # кисть страницы рисует на прозрачном — маска в прозрачности
    m = m.convert("L")
    if m.getbbox() is None:
        return ""                                     # пустая маска — правка по всему кадру
    return b64(m, "PNG")


def stem(title):
    t = re.sub(r"[\\/:*?\"<>|\n\r\t]+", " ", str(title or "")).strip()[:50]
    return t or "Фото " + datetime.now().strftime("%d.%m %H-%M-%S")


def save(pics, title, meta):
    from PIL import Image
    d, out = folder(), []
    base = stem(title)
    for i, p in enumerate(pics):
        name = base + ("" if len(pics) == 1 else f" {i + 1}")
        f, n = d / f"{name}.png", 2
        while f.exists():
            f, n = d / f"{name} ({n}).png", n + 1
        raw = base64.b64decode(p)
        f.write_bytes(raw)
        f.with_suffix(".json").write_text(json.dumps(dict(meta, at=datetime.now().isoformat(timespec="seconds")), ensure_ascii=False),
                                          encoding="utf-8")
        im = Image.open(io.BytesIO(raw))
        out.append(item(f, im, meta))
    return out


def item(f, im, meta=None, full=True):
    root = Path(os.environ.get("DEWIAR_WORKSPACE") or Path.home() / "Dewiar")
    try:
        rel = f.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        rel = str(f)
    out = {"path": rel, "name": f.stem, "w": im.width, "h": im.height, "thumb": "data:image/jpeg;base64," + b64(im, side=320, q=80),
           **({"src": "data:image/jpeg;base64," + b64(im, side=1600, q=90)} if full else {}),
           **({"prompt": meta.get("prompt", "")} if meta else {})}
    if meta and meta.get("op") == "upload":           # своё фото (с компьютера) — в ленте с пометкой «фото»
        out["uploaded"] = True
    if meta and meta.get("op") == "banner":           # обложка: из плёнки — снова в редактор, с той же надписью и фоном
        out["banner"] = {k: meta.get(k, "") for k in ("fmt", "title", "sub", "font", "place", "bg", "prompt")}
    return out


def make(prompt, aspect="1:1", count=1, title=""):
    if len(str(prompt or "").strip()) < 3:
        raise ValueError("опишите, что нарисовать")
    w, h = ASPECTS.get(str(aspect or "1:1"), ASPECTS["1:1"])
    en = english(prompt)
    t0 = time.time()
    d = call("/images/generations", {"prompt": en[:1500], "size": f"{w}x{h}", "n": max(1, min(4, int(count or 1)))})
    pics = [x["b64_json"] for x in d.get("data") or [] if x.get("b64_json")]
    if not pics:
        raise ValueError("облако ответило без картинки — попробуйте ещё раз")
    items = save(pics, title, {"op": "make", "prompt": str(prompt), "prompt_en": en, "aspect": aspect})
    return {"items": items, "prompt_en": en, "seconds": round(time.time() - t0, 1)}


def edit(prompt, images, mask="", count=1, title=""):
    if len(str(prompt or "").strip()) < 3:
        raise ValueError("скажите, что изменить")
    imgs = [img_of(x) for x in list(images or [])[:4]]
    if not imgs:
        raise ValueError("сначала добавьте фото")
    en = english(prompt)
    body = {"prompt": en[:1500], "images": [b64(im) for im in imgs], "n": max(1, min(4, int(count or 1)))}
    if mask:
        m = mask_b64(mask)
        if m:
            body["mask"] = m
    t0 = time.time()
    d = call("/images/edits", body)
    pics = [x["b64_json"] for x in d.get("data") or [] if x.get("b64_json")]
    if not pics:
        raise ValueError("облако ответило без картинки — попробуйте ещё раз")
    items = save(pics, title or "Правка", {"op": "edit", "prompt": str(prompt), "prompt_en": en, "refs": len(imgs),
                                            "mask": bool(body.get("mask"))})
    return {"items": items, "prompt_en": en, "seconds": round(time.time() - t0, 1)}


def banner_mod():
    """core/banner.py программы (форматы и надпись); плагин встроенный — лежит в data/plugins/photo программы."""
    core = Path(__file__).resolve().parents[3] / "core"
    if str(core) not in sys.path:
        sys.path.insert(0, str(core))
    try:
        import banner
    except ImportError as e:
        raise ValueError("обложки появятся после обновления Dewiar") from e
    return banner


def banner(fmt, prompt="", title="", sub="", font="bright", place="center", bg="", replace=""):
    """Обложка или баннер: фон — генератором без букв (или прежний фон, когда меняют только надпись), надпись —
    программой, в безопасной зоне, ровно нужного размера. -> {items, bg, seconds}"""
    from PIL import Image
    B = banner_mod()
    if fmt not in B.FORMATS:
        raise ValueError("нет такого формата")
    spec, root, t0, en = B.FORMATS[fmt], Path(os.environ.get("DEWIAR_WORKSPACE") or Path.home() / "Dewiar").resolve(), time.time(), ""
    d = folder()
    if bg:
        p = (root / str(bg)).resolve()
        if not p.is_relative_to(d.resolve()) or not p.is_file():
            raise ValueError("фон не нашёлся — нарисуйте новый")
        base = Image.open(p).convert("RGB")
        bg_rel = p.relative_to(root).as_posix()
    else:
        if len(str(prompt or "").strip()) < 3:
            raise ValueError("опишите, что на фоне")
        en = english(prompt)
        w, h = spec["gen"]
        r = call("/images/generations", {"prompt": B.bg_prompt(en, fmt)[:1500], "size": f"{w}x{h}", "n": 1})
        pics = [x["b64_json"] for x in r.get("data") or [] if x.get("b64_json")]
        if not pics:
            raise ValueError("облако ответило без картинки — попробуйте ещё раз")
        fd = d / "Фоны"
        fd.mkdir(exist_ok=True)
        p, n = fd / f"{stem(title or spec['name'])}.png", 2
        while p.exists():
            p, n = fd / f"{stem(title or spec['name'])} ({n}).png", n + 1
        p.write_bytes(base64.b64decode(pics[0]))
        base = Image.open(p).convert("RGB")
        bg_rel = p.resolve().relative_to(root).as_posix()
    im = B.compose(base, fmt, title, sub, font, place)
    meta = {"op": "banner", "fmt": fmt, "title": str(title or ""), "sub": str(sub or ""), "font": font, "place": place,
            "bg": bg_rel, "prompt": str(prompt or ""), **({"prompt_en": en} if en else {})}
    f = None
    if replace:                                       # «Обновить надпись» — та же обложка, не новый файл
        q = (root / str(replace)).resolve()
        if q.is_relative_to(d.resolve()) and q.suffix.lower() == ".png" and q.is_file():
            f = q
    if f is None:
        name, n = stem(title or spec["name"]), 2
        f = d / f"{name}.png"
        while f.exists():
            f, n = d / f"{name} ({n}).png", n + 1
    im.save(f, "PNG", optimize=True)
    f.with_suffix(".json").write_text(json.dumps(dict(meta, at=datetime.now().isoformat(timespec="seconds")), ensure_ascii=False),
                                      encoding="utf-8")
    return {"items": [item(f, im, meta)], "bg": bg_rel, "prompt_en": en, "seconds": round(time.time() - t0, 1)}


def keep(image, name=""):
    """Своё фото — в ленту «Рисунков» (08.12, владелец: «загрузил фото с компьютера… хотел бы вернуться к загруженной картинке
    и повторить эксперимент — и никак»): загруженное, перетащенное, вставленное — сохраняем рядом с работами, с пометкой
    «загружено»; дальше оно в ленте, как любая картинка, и его можно править снова."""
    im = img_of(image)
    nm = re.sub(r"\.[a-z0-9]{2,5}$", "", str(name or "").strip(), flags=re.I) or "Фото"
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return {"items": save([base64.b64encode(buf.getvalue()).decode()], nm, {"op": "upload", "prompt": nm})}


def formats():
    B = banner_mod()
    return {"formats": B.formats_public(), "fonts": [{"id": k, "name": v} for k, v in B.FONT_NAMES.items()]}


def history(limit=24):
    from PIL import Image
    fs = sorted(folder().glob("*.png"), key=lambda f: -f.stat().st_mtime)[:max(1, min(60, int(limit or 24)))]
    out = []
    for f in fs:
        try:
            meta = json.loads(f.with_suffix(".json").read_text(encoding="utf-8")) if f.with_suffix(".json").exists() else {}
            with Image.open(f) as im:
                # владелец 07.12: «вышел, снова зашёл — внизу пусто»: 30 картинок целиком (по 300–500 КБ) не пролезали в ответ
                # странице; в ленте — только миниатюры, большую — по нажатию (photo_get)
                out.append(item(f, im.convert("RGB"), meta, full=False))
        except (OSError, ValueError):
            continue
    return {"items": out}


def get(path):
    """Одна картинка целиком (для просмотра и правки) — по нажатию в ленте."""
    from PIL import Image
    root = folder().resolve()
    f = (Path(os.environ.get("DEWIAR_WORKSPACE") or Path.home() / "Dewiar") / str(path or "")).resolve()
    if not f.is_relative_to(root) or f.suffix.lower() != ".png" or not f.is_file():
        raise ValueError("такой картинки в «Рисунки/Фото» нет")
    try:
        meta = json.loads(f.with_suffix(".json").read_text(encoding="utf-8")) if f.with_suffix(".json").exists() else {}
    except (OSError, ValueError):
        meta = {}
    with Image.open(f) as im:
        return item(f, im.convert("RGB"), meta)


def original(path):
    """Файл целиком, как лежит на диске (1.1.52, владелец 07.12: «не хватает иконки „Скачать“»): обложка — ровно своего
    размера (2560×1440 и т. п.), а не уменьшенная для показа копия."""
    root = folder().resolve()
    f = (Path(os.environ.get("DEWIAR_WORKSPACE") or Path.home() / "Dewiar") / str(path or "")).resolve()
    if not f.is_relative_to(root) or f.suffix.lower() != ".png" or not f.is_file():
        raise ValueError("такой картинки в «Рисунки/Фото» нет")
    return {"data": "data:image/png;base64," + base64.b64encode(f.read_bytes()).decode("ascii"), "name": f.name}


def remove(path):
    """Убрать картинку из ленты (и с диска): любую из «Рисунки/Фото» — нарисованную, правку, загруженное фото, обложку."""
    f = (Path(os.environ.get("DEWIAR_WORKSPACE") or Path.home() / "Dewiar") / str(path or "")).resolve()
    if not f.is_relative_to(folder().resolve()) or f.suffix.lower() != ".png" or not f.is_file():
        raise ValueError("убрать можно только свои картинки из «Рисунков»")
    f.unlink()
    f.with_suffix(".json").unlink(missing_ok=True)
    return {"ok": True}


RO = {"readOnlyHint": True}
TOOLS = [
    {"name": "photo_status", "description": "Что умеет облако с картинками сейчас.", "annotations": dict(RO, title="Состояние"),
     "_meta": PAGE, "inputSchema": {"type": "object", "properties": {}}},
    {"name": "photo_make", "description": "Нарисовать картинку.", "annotations": dict(RO, title="Нарисовать"), "_meta": PAGE,
     "inputSchema": {"type": "object", "properties": {"prompt": {"type": "string"}, "aspect": {"type": "string"},
                                                      "count": {"type": "integer"}, "title": {"type": "string"}}, "required": ["prompt"]}},
    {"name": "photo_edit", "description": "Переделать фото: первое — что правим, остальные — образцы; mask — где менять.",
     "annotations": dict(RO, title="Переделать"), "_meta": PAGE,
     "inputSchema": {"type": "object", "properties": {"prompt": {"type": "string"}, "images": {"type": "array", "items": {"type": "string"}},
                                                      "mask": {"type": "string"}, "count": {"type": "integer"}, "title": {"type": "string"}},
                     "required": ["prompt", "images"]}},
    {"name": "photo_banner", "description": "Обложка или баннер: формат площадки, фон генератором, надпись программой.",
     "annotations": dict(RO, title="Обложка"), "_meta": PAGE,
     "inputSchema": {"type": "object", "properties": {"fmt": {"type": "string"}, "prompt": {"type": "string"}, "title": {"type": "string"},
                                                      "sub": {"type": "string"}, "font": {"type": "string"}, "place": {"type": "string"},
                                                      "bg": {"type": "string"}, "replace": {"type": "string"}}, "required": ["fmt"]}},
    {"name": "photo_formats", "description": "Форматы обложек и шрифты надписи.", "annotations": dict(RO, title="Форматы"), "_meta": PAGE,
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "photo_history", "description": "Последние картинки «Фото».", "annotations": dict(RO, title="История"), "_meta": PAGE,
     "inputSchema": {"type": "object", "properties": {"limit": {"type": "integer"}}}},
    {"name": "photo_get", "description": "Одна картинка «Рисунков» целиком.", "annotations": dict(RO, title="Картинка"), "_meta": PAGE,
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
    {"name": "photo_file", "description": "Файл картинки «Рисунков» целиком — для «Скачать».", "annotations": dict(RO, title="Файл"), "_meta": PAGE,
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
    {"name": "photo_remove", "description": "Убрать картинку из «Рисунки/Фото».", "annotations": {"title": "Убрать"}, "_meta": PAGE,
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
    {"name": "photo_keep", "description": "Своё фото — в ленту «Рисунков».", "annotations": {"title": "Добавить фото"}, "_meta": PAGE,
     "inputSchema": {"type": "object", "properties": {"image": {"type": "string"}, "name": {"type": "string"}}, "required": ["image"]}},
]


def run(name, a):
    if name == "photo_status":
        return status()
    if name == "photo_make":
        return make(a.get("prompt"), a.get("aspect") or "1:1", a.get("count") or 1, a.get("title") or "")
    if name == "photo_edit":
        return edit(a.get("prompt"), a.get("images") or [], a.get("mask") or "", a.get("count") or 1, a.get("title") or "")
    if name == "photo_banner":
        return banner(a.get("fmt"), a.get("prompt") or "", a.get("title") or "", a.get("sub") or "", a.get("font") or "bright",
                      a.get("place") or "center", a.get("bg") or "", a.get("replace") or "")
    if name == "photo_formats":
        return formats()
    if name == "photo_history":
        return history(a.get("limit") or 24)
    if name == "photo_get":
        return get(a.get("path"))
    if name == "photo_file":
        return original(a.get("path"))
    if name == "photo_remove":
        return remove(a.get("path"))
    if name == "photo_keep":
        return keep(a.get("image"), a.get("name") or "")
    raise ValueError("нет такого действия")


def handle(msg):
    m, i = msg.get("method"), msg.get("id")
    if i is None:
        return None
    if m == "initialize":
        return {"jsonrpc": "2.0", "id": i, "result": {"protocolVersion": (msg.get("params") or {}).get("protocolVersion", "2024-11-05"),
                                                       "capabilities": {"tools": {}}, "serverInfo": {"name": "dewiar-photo", "version": "1.0"}}}
    if m == "tools/list":
        return {"jsonrpc": "2.0", "id": i, "result": {"tools": TOOLS}}
    if m == "tools/call":
        p = msg.get("params") or {}
        try:
            res = run(p.get("name"), p.get("arguments") or {})
            return {"jsonrpc": "2.0", "id": i, "result": {"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False)}]}}
        except Exception as e:  # noqa: BLE001
            return {"jsonrpc": "2.0", "id": i, "result": {"isError": True, "content": [{"type": "text", "text": str(e)}]}}
    if m == "ping":
        return {"jsonrpc": "2.0", "id": i, "result": {}}
    return {"jsonrpc": "2.0", "id": i, "error": {"code": -32601, "message": "нет такого метода"}}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            r = handle(json.loads(line))
        except ValueError:
            continue
        if r is not None:
            sys.stdout.write(json.dumps(r, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
