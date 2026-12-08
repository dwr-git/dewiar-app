"""Обложки и баннеры (1.1.50; владелец 07.12: «люди уже просят — баннеры для соцсетей и YouTube… чтобы я действительно
мог создать обложку для ютуб-канала легко и просто»).

Генератор рисует фон без надписей (буквы он пишет плохо), а надпись — название канала и подпись — кладёт программа:
шрифтами студии, ровно в безопасную зону формата (у шапки YouTube это середина 1546×423 — её видно и на телефоне),
с мягкой тенью и затемнением, чтобы читалась на любом фоне. Размер — точно тот, что ждёт площадка (2560×1440 и т. п.).
Надпись меняется без нового фона: фон хранится рядом, переложить текст — доля секунды.

Здесь только картинка (PIL); рисует фон облако — плагин «Фото» (data/plugins/photo/server.py) и действие photo ядра."""
import re
from pathlib import Path

# id -> подпись, итоговый размер, размер для генератора (стороны кратны 16, до 1536), безопасная зона (доли кадра:
# x0, y0, x1, y1 — где надпись видна везде), подсказка и сколько строк у заголовка
FORMATS = {
    # владелец 08.12: «шапку для канала делаешь один раз, а обложки для роликов нужны часто» — обложка видео первой,
    # шапка — рядом с аватаром (то, что делают однажды)
    "yt_thumb": {"name": "Обложка видео, пост VK и Telegram", "size": (1280, 720), "gen": (1536, 864),
                 "safe": (.06, .1, .94, .9), "lines": 3, "hint": "крупно и коротко: 3–5 слов читаются даже в маленьком превью"},
    # Instagram (владелец 07.12: «для инстаграм ещё нужно обязательно»): квадрат, вертикальный 4:5, сторис и Reels
    "ig_square": {"name": "Пост Instagram, квадрат", "size": (1080, 1080), "gen": (1024, 1024),
                  "safe": (.08, .08, .92, .92), "lines": 3, "hint": "квадрат 1:1 — так пост выглядит и в ленте, и в сетке профиля"},
    "ig_post": {"name": "Пост Instagram, вертикальный", "size": (1080, 1350), "gen": (1024, 1280),
                "safe": (.08, .08, .92, .92), "lines": 3, "hint": "вертикальный пост 4:5 — занимает больше места в ленте; в сетке профиля края обрежутся"},
    "story": {"name": "Сторис, Reels, TikTok, Shorts", "size": (1080, 1920), "gen": (864, 1536),
              "safe": (.08, .15, .92, .78), "lines": 3, "hint": "сверху и снизу — кнопки приложения, надпись между ними"},
    "yt_banner": {"name": "Шапка YouTube", "size": (2560, 1440), "gen": (1536, 864),
                  "safe": (507 / 2560, 508 / 1440, 2053 / 2560, 932 / 1440), "lines": 2,
                  "hint": "на телефоне видна только середина — надпись там, рамка показывает где"},
    "avatar": {"name": "Аватар канала", "size": (800, 800), "gen": (1024, 1024),
               "safe": (.2, .2, .8, .8), "lines": 2, "hint": "площадки обрезают аватар в круг — главное в середине"},
    "vk_cover": {"name": "Обложка сообщества VK", "size": (1920, 768), "gen": (1520, 608),
                 "safe": (.11, .2, .89, .88), "lines": 2, "hint": "в приложении края обрезаются — надпись ближе к середине"},
    # Facebook: 820×312 на компьютере, на телефоне видна середина ~640 — делаем вдвое крупнее для чёткости
    "fb_cover": {"name": "Обложка Facebook", "size": (1640, 624), "gen": (1520, 576),
                 "safe": (.12, .14, .88, .86), "lines": 2, "hint": "на телефоне края обрезаются — надпись в середине"},
}
# шрифт надписи -> (семейство в ui/assets/fonts, толщина)
FONTS = {"bright": ("unbounded", 700), "strict": ("manrope", 800), "narrow": ("oswald", 700), "elegant": ("lora", 700)}
FONT_NAMES = {"bright": "Яркий", "strict": "Строгий", "narrow": "Узкий", "elegant": "Изящный"}
PLACES = ("left", "center", "right")
FONT_DIR = Path(__file__).resolve().parent.parent / "ui" / "assets" / "fonts"
SYSTEM = ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
          "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf"]
CYRILLIC = re.compile(r"[\u0400-\u052f\u2116]")
_CACHE = {}


def bg_prompt(prompt, fmt):
    """Подсказка генератору фона: без букв и логотипов, со спокойным местом под надпись."""
    p = str(prompt or "").strip().rstrip(".")
    if fmt == "avatar":
        return p + ", centered subject, simple clean background, no text, no letters, no logo"
    return p + (", wide cinematic composition, no text, no letters, no logo, no watermark, "
                "calm uncluttered area in the middle for a title")


class Face:
    """Шрифт надписи: кириллица и латиница — разные файлы студии (как в браузере); не открылись — системный."""

    def __init__(self, font, size):
        from PIL import ImageFont
        fam, wght = FONTS.get(font, FONTS["bright"])
        self.cyr = self.lat = None
        try:
            self.cyr, self.lat = (ImageFont.truetype(str(FONT_DIR / f"{fam}-{s}-wght-normal.woff2"), size) for s in ("cyrillic", "latin"))
            for f in (self.cyr, self.lat):
                try:
                    ax = f.get_variation_axes()
                    f.set_variation_by_axes([max(ax[0]["minimum"], min(ax[0]["maximum"], wght))])
                except (OSError, AttributeError, IndexError, KeyError):
                    pass
        except OSError:                              # FreeType без WOFF2 или нет файлов — системный жирный
            for p in SYSTEM:
                try:
                    self.cyr = self.lat = ImageFont.truetype(p, size)
                    break
                except OSError:
                    continue
            else:
                self.cyr = self.lat = ImageFont.load_default(size)
        self.size = size

    def runs(self, text):
        out = []
        for ch in text:
            f = self.cyr if CYRILLIC.match(ch) else self.lat
            if out and out[-1][0] is f:
                out[-1][1] += ch
            else:
                out.append([f, ch])
        return out

    def width(self, text):
        return sum(f.getlength(t) for f, t in self.runs(text))

    def metrics(self):
        a, d = self.cyr.getmetrics()
        return a, d

    def draw(self, d, x, base, text, fill):
        for f, t in self.runs(text):
            d.text((x, base), t, font=f, fill=fill, anchor="ls")
            x += f.getlength(t)


def face(font, size):
    k = (font, int(size))
    if k not in _CACHE:
        if len(_CACHE) > 64:
            _CACHE.clear()
        _CACHE[k] = Face(font, int(size))
    return _CACHE[k]


def _greedy(words, fc, width):
    out, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if fc.width(t) <= width or not cur:
            cur = t
        else:
            out.append(cur)
            cur = w
    return out + ([cur] if cur else [])


def wrap(text, fc, width, lines):
    """Слова по строкам не шире width, строки ровные по длине («Розыгрыш до / пятницы», а не одинокое «до»);
    не уместилось в lines строк -> None."""
    words = str(text).split()
    out = _greedy(words, fc, width)
    if len(out) > lines or any(fc.width(x) > width for x in out):
        return None
    if len(out) > 1:                                 # самая узкая ширина с тем же числом строк
        lo, hi = max(fc.width(w) for w in words), width
        for _ in range(14):
            mid = (lo + hi) / 2
            if len(_greedy(words, fc, mid)) <= len(out):
                hi = mid
            else:
                lo = mid
        out = _greedy(words, fc, hi)
    return out


def fit(im, size):
    """Фон -> ровно size: растянуть по меньшей стороне и обрезать по центру (не сплющить)."""
    from PIL import Image, ImageOps
    return ImageOps.fit(im.convert("RGB"), size, Image.LANCZOS, centering=(0.5, 0.5))


def safe_box(fmt, size):
    f = FORMATS.get(fmt) or FORMATS["yt_thumb"]
    x0, y0, x1, y1 = f["safe"]
    w, h = size
    return round(x0 * w), round(y0 * h), round(x1 * w), round(y1 * h)


def compose(bg, fmt, title="", sub="", font="bright", place="center"):
    """Фон (PIL) + надпись -> готовая картинка формата fmt (RGB, ровно его размер)."""
    from PIL import Image, ImageDraw, ImageFilter, ImageStat
    spec = FORMATS.get(fmt) or FORMATS["yt_thumb"]
    W, H = spec["size"]
    im = fit(bg, (W, H)) if bg.size != (W, H) else bg.convert("RGB")
    title, sub = " ".join(str(title or "").split())[:80], " ".join(str(sub or "").split())[:140]
    if not title and not sub:
        return im
    place = place if place in PLACES else "center"
    bx0, by0, bx1, by1 = safe_box(fmt, (W, H))
    bw, bh = bx1 - bx0, by1 - by0
    pad = round(bw * .03)
    tw = bw - 2 * pad
    # размер заголовка: крупно, пока строки помещаются по ширине и вместе с подписью — по высоте зоны
    size = round(min(bh * (.42 if sub else .55), bw * .16, H * .2))
    lines_t, lines_s, fs = [], [], None
    while size >= 12:
        ft = face(font, size)
        lines_t = wrap(title, ft, tw, spec["lines"]) if title else []
        ss = max(12, round(size * .4))
        fs = face("strict" if font == "bright" else font, ss)
        lines_s = wrap(sub, fs, tw, 2) if sub else []
        # строка из одного короткого слова («до») — некрасиво: лучше чуть мельче, но в меньше строк
        lonely = lines_t and len(lines_t) > 1 and any(len(x) <= 3 for x in lines_t) and size > 40
        if lines_t is not None and lines_s is not None and not lonely:
            a, d = ft.metrics()
            sa, sd = fs.metrics()
            total = len(lines_t) * (a + d) * .98 + (len(lines_s) * (sa + sd) * 1.1 + (size * .35 if lines_t else 0) if lines_s else 0)
            if total <= bh * .92:
                break
        size = round(size * .94)
    if lines_t is None or lines_s is None:              # не уместилось даже мелко — обрежем, но не сломаемся
        ft, lines_t, lines_s = face(font, 12), [title[:40]] if title else [], [sub[:60]] if sub else []
        fs = face("strict", 12)
    a, d = ft.metrics()
    sa, sd = fs.metrics()
    lh, slh = (a + d) * .98, (sa + sd) * 1.1
    gap = ft.size * .35 if lines_t and lines_s else 0
    total = len(lines_t) * lh + gap + len(lines_s) * slh
    y = by0 + (bh - total) / 2
    rows = []
    for t in lines_t:
        rows.append((t, ft, y + a, ft.width(t)))
        y += lh
    y += gap
    for t in lines_s:
        rows.append((t, fs, y + sa, fs.width(t)))
        y += slh

    def x_of(w):
        return bx0 + pad if place == "left" else (bx1 - pad - w if place == "right" else bx0 + (bw - w) / 2)

    # где будет текст — насколько там светло: чем светлее фон, тем сильнее затемнение под надписью
    left = min(x_of(w) for _, _, _, w in rows)
    right = max(x_of(w) + w for _, _, _, w in rows)
    top, bottom = rows[0][2] - a, rows[-1][2] + sd
    region = im.crop((max(0, int(left)), max(0, int(top)), min(W, int(right)), min(H, int(bottom))))
    lum = sum(ImageStat.Stat(region.convert("L")).mean) / 255 if region.size[0] > 0 and region.size[1] > 0 else .5
    alpha = int(255 * min(.62, .18 + .5 * lum))
    scrim = Image.new("L", (W, H), 0)
    sd_ = ImageDraw.Draw(scrim)
    mx, my = (right - left) * .18 + ft.size * .6, (bottom - top) * .35 + ft.size * .5
    sd_.rounded_rectangle((left - mx, top - my, right + mx, bottom + my), radius=int(ft.size), fill=alpha)
    scrim = scrim.filter(ImageFilter.GaussianBlur(max(8, ft.size * .9)))
    im = Image.composite(Image.new("RGB", (W, H), (8, 10, 20)), im, scrim)
    # тень букв, потом сами буквы
    shadow = Image.new("L", (W, H), 0)
    sdd = ImageDraw.Draw(shadow)
    for t, fc, base, w in rows:
        fc.draw(sdd, x_of(w), base + fc.size * .04, t, 200)
    shadow = shadow.filter(ImageFilter.GaussianBlur(max(2, ft.size * .07)))
    im = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), im, shadow)
    dr = ImageDraw.Draw(im)
    for i, (t, fc, base, w) in enumerate(rows):
        fc.draw(dr, x_of(w), base, t, (255, 255, 255) if i < len(lines_t) else (236, 238, 248))
    return im


_GUESS = [("fb_cover", r"(?:обложк|шапк)\w*\s+(?:для\s+)?(?:фейсбук|facebook|fb)\w*"),
          ("yt_banner", r"шапк\w*|баннер\w*\s+(?:для\s+)?(?:ютуб|youtube)\w*|обложк\w*\s+(?:для\s+)?(?:ютуб|youtube)?[- ]?канал\w*"),
          ("yt_thumb", r"превью|обложк\w*\s+(?:для\s+|к\s+)?(?:видео|ролик)\w*|thumbnail"),
          ("story", r"сторис|stories|рилс|reels|шортс|shorts|тикток|tiktok"),
          ("vk_cover", r"обложк\w*\s+(?:для\s+)?(?:сообществ|групп|паблик)\w*|обложк\w*\s+(?:для\s+)?(?:вк|vk)"),
          ("ig_square", r"(?:квадратн\w*\s+пост\w*|пост\w*\s+квадрат\w*)"),
          ("ig_post", r"пост\w*\s+(?:для\s+|в\s+)?(?:инст|instagram)\w*"),
          ("avatar", r"аватар\w*|аватарк\w*")]


def guess(text):
    """«Сделай шапку для ютуб-канала «Готовим с Аней»» -> ("yt_banner", "Готовим с Аней"); не обложка -> ("", "")."""
    a = str(text or "")
    fmt = next((k for k, rx in _GUESS if re.search(rx, a, re.I)), "")
    if not fmt:
        return "", ""
    q = re.search(r"«([^»]{1,80})»|\"([^\"]{1,80})\"|“([^”]{1,80})”", a)
    return fmt, (next(x for x in q.groups() if x) if q else "")


def formats_public():
    """Для страницы: [{id, name, w, h, safe, hint}] — в том порядке, в каком показывать."""
    return [{"id": k, "name": v["name"], "w": v["size"][0], "h": v["size"][1], "safe": list(v["safe"]), "hint": v["hint"]}
            for k, v in FORMATS.items()]
