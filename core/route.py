"""Маршрут на карте (отзыв 13.10: «Лира берёт геоточку, открывает карту и предлагает короткий пешеходный маршрут — дворами»).
Куда — адрес, место, координаты или ссылка на карту (Яндекс, Google, geo:, короткая ссылка — по переадресации). Адрес →
координаты через OpenStreetMap (Nominatim); не нашёлся — карта ищет сама (Google — по тексту). Маршрут строит
приложение карт от того места, где человек сейчас: пешком оно ведёт кратчайшим путём, в том числе дворами и тропинками.
То же в app.js (route*): меняешь здесь — меняй и там."""
import re
import time
import urllib.parse

MODES = {"walk": ("pd", "walking"), "transit": ("mt", "transit"), "car": ("auto", "driving"), "bike": ("bc", "bicycling")}
MODE_RU = {"walk": "пешком", "transit": "на транспорте", "car": "на машине", "bike": "на велосипеде"}
_NUM = r"(-?\d{1,3}\.\d{3,})"          # голые числа в тексте — только с 3+ знаками после точки (не «дом 5.2»)
_ANY = r"(-?\d{1,3}(?:\.\d+)?)"           # в ссылке после geo:, @, q= — любые


def _ok(lat, lon):
    return -90 <= lat <= 90 and -180 <= lon <= 180 and not (lat == 0 and lon == 0)


def parse_coords(text):
    """Координаты из текста или ссылки -> (lat, lon) или None. У Яндекса в ll/pt/whatshere — долгота первой."""
    t = urllib.parse.unquote(str(text or ""))
    yandex = "yandex" in t.lower()
    if yandex:                                         # сначала сама точка (pt, «что здесь»), потом маршрут, потом центр карты
        for pat in (r"(?:[?&]pt=|whatshere\[point\]=)", r"rtext=[^&]*~", r"[?&]ll="):
            m = re.search(pat + _ANY + r"\s*,\s*" + _ANY, t)
            if m:
                a, b = float(m.group(1)), float(m.group(2))
                if pat.startswith("rtext"):                # в rtext — широта первой
                    return (a, b) if _ok(a, b) else None
                return (b, a) if _ok(b, a) else None
    for pat in (r"geo:" + _ANY + r",\s*" + _ANY, r"@" + _ANY + r"," + _ANY,
                r"[?&](?:q|query|destination|daddr|ll)=" + _ANY + r"\s*,\s*" + _ANY,
                r"(?<![\d.])" + _NUM + r"\s*[,; ]\s*" + _NUM + r"(?![\d.])"):
        m = re.search(pat, t)
        if m:
            a, b = float(m.group(1)), float(m.group(2))
            if _ok(a, b):
                return a, b
    return None


def is_short_link(text):
    return bool(re.search(r"https?://(?:yandex\.\w+/maps/-/|maps\.app\.goo\.gl/|goo\.gl/maps/|go\.2gis\.com/)\S+", str(text or "")))


def geocode(q, get=None):
    """Адрес → (lat, lon, имя) через Nominatim или None. get(url, headers) -> json (для тестов и разных HTTP)."""
    q = str(q or "").strip()
    if not q:
        return None
    url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({"q": q, "format": "jsonv2", "limit": 1, "accept-language": "ru"})
    if get is None:
        import httpx
        get = lambda u, h: httpx.get(u, headers=h, timeout=10).json()  # noqa: E731
    try:
        d = get(url, {"User-Agent": "Dewiar/1 (https://dewiar.pro)"})
    except Exception:  # noqa: BLE001
        return None
    if not d:
        return None
    try:
        x = d[0]
        lat, lon = float(x["lat"]), float(x["lon"])
    except (KeyError, ValueError, TypeError, IndexError):
        return None
    return (lat, lon, str(x.get("display_name") or q)) if _ok(lat, lon) else None


def build_url(app, dest, origin=None, mode="walk"):
    """dest/origin — (lat, lon) или текст; origin None — от того места, где человек сейчас."""
    yrt, gm = MODES.get(mode, MODES["walk"])
    pt = lambda p: f"{p[0]:.6f},{p[1]:.6f}" if isinstance(p, tuple) else str(p)  # noqa: E731
    if app == "yandex" and isinstance(dest, tuple) and (origin is None or isinstance(origin, tuple)):
        return f"https://yandex.ru/maps/?rtext={pt(origin) if origin else ''}~{pt(dest)}&rtt={yrt}"
    if app == "yandex":                                    # координат нет — Яндекс найдёт место сам, маршрут — кнопкой
        return "https://yandex.ru/maps/?" + urllib.parse.urlencode({"text": pt(dest)})
    q = {"api": 1, "destination": pt(dest), "travelmode": gm}
    if origin:
        q["origin"] = pt(origin)
    return "https://www.google.com/maps/dir/?" + urllib.parse.urlencode(q)


def plan(to, frm="", mode="walk", app="yandex", get=None, resolve=None):
    """-> {url, dest_name, coords, app, mode, found}. resolve(url) -> конечный адрес короткой ссылки (или "")."""
    mode = mode if mode in MODES else "walk"
    to = str(to or "").strip()
    src = to
    if is_short_link(to) and resolve is not None:
        try:
            src = resolve(re.search(r"https?://\S+", to).group(0)) or to
        except Exception:  # noqa: BLE001
            src = to
    c = parse_coords(src)
    name = "" if c else to
    if c is None and not re.match(r"https?://", to):
        g = geocode(to, get)
        if g:
            c, name = (g[0], g[1]), g[2]
    o = None
    if frm:
        o = parse_coords(frm)
        if o is None:
            g = geocode(frm, get)
            o = (g[0], g[1]) if g else frm
    dest = c if c else to
    return {"url": build_url(app, dest, o, mode), "dest_name": name, "coords": c, "frm": str(frm or ""), "app": app, "mode": mode, "found": c is not None}


# ---------- «как пройти от … до …» — без модели (№1621, 30.12: маленькая своя модель дважды искала маршрут в интернете, сказала «открываю
# карту» и «вот ссылка: [вставлено в текст]», а карты не было). То же — routeAsk в app.js; фразы — tests/route_ask.json, общие.
# Строго (рецензия 1.4.4): карту открываем, только когда названо место на карте, — «как попасть в поликлинику без полиса», «до Питера дешевле
# всего», «до Мордора» — вопросы, на них отвечает модель (route у неё есть).
_GO = r"(?:пройти|дойти|доехать|добраться|проехать)"
_MAKE = r"(?:построй|построить|проложи|проложить|покажи|показать|открой|открыть|сделай|нарисуй|найди)(?:те)?"
_MODE = (("walk", r"пешком|пеш[аеийоых]+|пешеходн\w*|своим\s+ходом"), ("transit", r"на\s+(?:общественном\s+)?транспорт\w*|на\s+(?:автобусе|метро|трамвае|"
          r"троллейбусе|маршрутке|электричке)|общественн\w+\s+транспорт\w*"), ("car", r"на\s+(?:машине|авто|автомобиле|такси)|автомобильн\w*"),
         ("bike", r"на\s+(?:велосипеде|велике|самокате)|велосипедн\w*"))
_KIND = r"(?:кратчайш\w+\s+|коротк\w+\s+|быстр\w+\s+|удобн\w+\s+)?(?:пеш\w+\s+|автомобильн\w+\s+|велосипедн\w+\s+)?"
_START = re.compile(r"^(?:(?:а|ну|и|слушай|скажи|скажите|подскажи|подскажите|пожалуйста|мне|нам|можешь|можете|хочу|надо|нужно|лучше|быстрее|проще)[\s,]+)*"
                    r"(?:как\s+(?:мне\s+|нам\s+|лучше\s+|быстрее\s+|проще\s+|можно\s+|удобнее\s+)*" + _GO
                    + r"|" + _MAKE + r"\s+(?:мне\s+|нам\s+)?" + _KIND + r"(?:маршрут|дорогу|путь)|" + _KIND + r"маршрут)(?![а-яё])\s*", re.I)
_LEGS = re.compile(r"^(?:(?:от|из|с|со)\s+(?P<a>.{2,90}?)\s+)?(?:до|в|во|на|к|ко)\s+(?P<b>.{2,90})$", re.I | re.S)
_STREET = re.compile(r"(?<![а-яё])(?:ул(?:\.|иц[аыуе])?|просп(?:\.|ект\w*)|пр-т|переул\w*|пер\.|площад[иью]\w*|пл\.|шоссе|бульвар\w*|набережн\w*|микрорайон\w*)(?![а-яё])", re.I)
_HUB = re.compile(r"(?<![а-яё])(?:\w*вокзал[ауе]?|аэропорт[ауе]?|метро|станци[ияюе]\w*|остановк[аиуе]|больниц[аыуе]|поликлиник[аиуе]|аптек[аиуе]|рынк[ауе]|рынок|"
                  r"парк[ауе]?|стадион[ауе]?|торгов\w+\s+центр[ауе]?|тц|трц)(?![а-яё])", re.I)
_NAME = re.compile(r"(?<![А-ЯЁа-яё-])[А-ЯЁ][а-яё]{2,}")
# слова вопроса, а не адреса; и предлог внутри («станцию Полис в Метро», «три дня в Казань»)
_NOT_ADDR = re.compile(r"(?<![а-яё\d-])(?:без|бесплатн\w*|сколько|дешевл\w*|дешёв\w*|быстрее|проще|лучше|если|или|и|а|но|кто|что|где|когда|почему|чтобы|через|за|по|в|во|на|"
                       r"с|со|к|ко|из|от|до|не|нет|можно|стоит|стоить|при[её]м\w*|работ[аыу]|игр[аыуе]|дома|домой|день|дня|дней|час(?:а|ов)?|минут[ыу]?|поезд\w*|самол[её]т\w*|"
                       r"настройк\w*|раздел\w*|меню|файл\w*|папк\w*|программ\w*|приложени\w*|кабинет\w*|чат\w*|сайт\w*|босс\w*|глав[аыуе]|мисси\w*|эпизод\w*|сери[яию]|част[ьи]|труда|сбыта|бумаг|сердца|проводник\w*|телеграм\w*|марса?|мордор\w*|"
                       r"вечером|утром|ночью|уровн\w*|конц[ау]|финал\w*|лир[аыуе]|девиар\w*)(?![а-яё-])"
                       r"|[?!:;]|[a-z]{3,}", re.I)


def _spot(x):
    """Место: 2 — улица, дом или вокзал (адрес наверняка), 1 — имя собственное («Борисова»), 0 — не место."""
    x = x.strip(" ,")
    if len(x.split()) > 7 or _NOT_ADDR.search(x):
        return 0
    if _STREET.search(x) and len(x.split()) > 1 or re.search(r"(?<![а-яё])[А-ЯЁ][а-яё-]{2,}[\s,]+(?:д(?:ом)?\.?\s*)?\d{1,3}[а-я]?(?:/\d+)?$", x) \
            or _HUB.search(x) and len(x.split()) <= 3 and (len(x.split()) == 1 or re.search(r"ближайш|[А-ЯЁ]|центр|железнодорожн|автобусн", x)):
        return 2
    return 1 if _NAME.search(x) and len(x.split()) <= 3 else 0


_NOM = ((r"улиц[ыеу]", "улица"), (r"ул\.?", "улица"), (r"проспект[ауе]", "проспект"), (r"площад[ии]", "площадь"), (r"переулк[ауе]", "переулок"),
        (r"бульвар[ауе]", "бульвар"), (r"набережн(?:ой|ую)", "набережная"), (r"(железнодорожн|автобусн)ого\s+вокзала", r"\1ый вокзал"), (r"вокзал[ауе]", "вокзал"), (r"аэропорт[ауе]", "аэропорт"),
        (r"г\.?|город[ауе]?", ""), (r"д\.?|дом[ауе]?", ""))


def _addr(t):
    """«г.Псков ул Рокосовского д.3» → «Псков улица Рокосовского 3», «улицы западная д. 11» → «улица западная 11»"""
    t = re.sub(r"(?<![а-яё])(г|ул|д|пр|пл|пер)\.(?=\S)", r"\1. ", str(t or ""), flags=re.I)
    for a, b in _NOM:
        t = re.sub(r"(?<![а-яё])(?:" + a + r")(?![а-яё.])\s*", b + " " if b else "", t, flags=re.I)
    return re.sub(r"\s+", " ", t).strip(" ,.?!«»\"")


def _city(t):
    """Город, названный явно («г. Псков, …», «Псков, улица …») — чтобы второй адрес искать там же."""
    m = re.search(r"(?<![а-яё])(?:г\.?|город)\s*([А-ЯЁ][а-яё-]+(?:\s[А-ЯЁ][а-яё-]+)?)", str(t or ""))
    if not m:
        m = re.match(r"\s*([А-ЯЁ][а-яё-]+(?:\s[А-ЯЁ][а-яё-]+)?)\s*,\s*\S", str(t or ""))
    return m.group(1) if m else ""


def parse_ask(text):
    """«Как пройти от г. Псков ул. Рокоссовского 3 до улицы Западная 11», «построй маршрут на машине до вокзала» ->
    {to, frm, mode, city} или None. Сомнение — None: ответит модель, действие route у неё есть."""
    t = re.sub(r"\s+", " ", str(text or "")).strip(" .!?,")
    if not 8 <= len(t) <= 240 or "http" in t:
        return None
    t = re.sub(r"^[А-ЯЁ][а-яё]{2,14},\s*(?=\S)", "", t)      # «Лира, как пройти…»
    m = _START.match(t)
    if not m:
        return None
    mode, rest = "", " " + t[m.end():] + " "
    head = m.group(0)
    for k, rx in _MODE:
        w = re.compile(r"(?<![а-яё])(?:" + rx + r")(?![а-яё])[,\s]*", re.I)
        if w.search(rest) or w.search(head):
            mode, rest = k, w.sub(" ", rest)
            break
    rest = re.sub(r"(?<![а-яё])(?:пожалуйста|самым\s+коротким\s+путём|дворами|на\s+карте|сейчас|отсюда|от\s+меня|от\s+дома)(?![а-яё])[,\s]*", " ", rest, flags=re.I)
    g = _LEGS.match(re.sub(r"\s+", " ", rest).strip(" ,.?!"))
    if not g:
        return None
    a, b = (g.group("a") or "").strip(" ,"), g.group("b").strip(" ,")
    sa, sb = _spot(a), _spot(b)
    # без точного адреса — только «от города до города» или прямая просьба построить маршрут; «как добраться до Борисова» — вопрос
    # «дойти до Героя 3» — не адрес: без улицы, вокзала и второго адреса слово с числом не открывает карту
    num = sb == 2 and not a and not _STREET.search(b) and not _HUB.search(b)
    if not sb or a and not sa or num and not _city(b) and not re.search(r"маршрут|доехать|проехать", head, re.I):
        return None
    if a and sa == sb == 1 and not re.search(r"ехать|маршрут|добраться", head, re.I):      # «пройти от Лены до Маши»
        return None
    if sb == 1 and not a and not re.search(r"маршрут", head, re.I):
        return None
    if not mode:                                           # «пройти» — пешком, «доехать» — на машине, «маршрут» — решит расстояние
        mode = "walk" if re.search(r"пройти|дойти", head, re.I) else "car" if re.search(r"ехать", head, re.I) else ""
    return {"to": _addr(b), "frm": _addr(a), "mode": mode, "city": _city(b) or _city(a), "city_a": _city(a)}


def _far(p, q):
    import math
    dy, dx = (p[0] - q[0]) * 111.2, (p[1] - q[1]) * 111.2 * math.cos(math.radians((p[0] + q[0]) / 2))
    return math.hypot(dx, dy)


def _like(q, name):
    """Нашлось то, что просили? По основам слов адреса: геокодер на незнакомую улицу отдаёт что-нибудь похожее."""
    w = [x for x in re.findall(r"[а-яёa-z-]{4,}", str(q).lower()) if x not in ("улица", "проспект", "площадь", "переулок", "бульвар", "набережная", "шоссе")]
    n = str(name).lower()
    return not w or any(x[:max(4, len(x) - 3)] in n for x in w)


GEO_WAIT = 3                   # с: дольше молчать нельзя — Google построит маршрут и по словам адреса


def plan_ask(c, home="", get=None):
    """Разобранная просьба -> {url, app, mode, a, b}. Город — из второго адреса, из первого или из «Утра» (home), если назвали улицу или вокзал.
    Обе точки нашлись и рядом — Яндекс Карты по координатам; иначе Google Карты: они строят маршрут прямо по словам адреса."""
    import threading
    city = c["city"] or (home if _spot(c["to"]) == 2 else "")
    full = lambda x, own="": x if not x or own or not city or city.lower()[:5] in x.lower() else f"{city}, {x}"  # noqa: E731
    a, b = full(c["frm"], c.get("city_a")), full(c["to"])
    got = {}

    def find(k, raw, q):
        g = parse_coords(raw) or geocode(q, get)
        if g:
            got[k] = (g[0], g[1]) if len(g) == 2 or _like(raw, g[2]) else None
    th = [threading.Thread(target=find, args=x, daemon=True) for x in (("b", c["to"], b), ("a", c["frm"], a)) if x[2]]
    for x in th:
        x.start()
    end = time.monotonic() + GEO_WAIT
    for x in th:
        x.join(max(0.0, end - time.monotonic()))
    pa, pb = got.get("a"), got.get("b")
    ok = bool(pb) and (not a or bool(pa) and (c["mode"] != "walk" or _far(pa, pb) < 60))
    app = "yandex" if ok else "google"
    mode = c["mode"] or ("walk" if ok and pa and _far(pa, pb) < 3 else "car")
    return {"url": build_url(app, pb if ok else b, (pa if ok else a) or None, mode), "app": app, "mode": mode, "a": a, "b": b}


def say_ask(r, opened=True):
    app = "Яндекс Картах" if r["app"] == "yandex" else "Google Картах"
    link = f"[{(r['a'] or 'Отсюда')} → {r['b']}]({r['url']})".replace("[[", "[")
    if opened:
        return f"Открыла маршрут {MODE_RU[r['mode']]} в {app}: путь и время — на карте. {link}"
    return f"Вот маршрут {MODE_RU[r['mode']]} в {app}: {link}"


def say(r, opened=True):
    where = r["dest_name"] or (f"{r['coords'][0]:.5f}, {r['coords'][1]:.5f}" if r["coords"] else "")
    app = "Яндекс Картах" if r["app"] == "yandex" else "Google Картах"
    if not opened:
        return "Ошибка: карта не открылась — скажи об этом и предложи открыть ссылку: " + r["url"]
    if not r["found"] and r["app"] == "yandex":
        return (f"Открыла поиск «{where}» в {app}: точное место не нашлось — пусть выберет его на карте и нажмёт «Маршрут». "
                "Скажи это одной-двумя фразами.")
    frm = f"от «{r['frm']}» " if r.get("frm") else ""
    return (f"Открыла маршрут {MODE_RU[r['mode']]} {frm}до «{where}» в {app}{'' if frm else ', от того места, где пользователь сейчас'}. Ссылка: {r['url']}"
            + (" Пешком карта ведёт кратчайшим путём — и дворами, и тропинками; время в пути видно на карте." if r["mode"] == "walk" else "")
            + " Скажи коротко, одной-двумя фразами, что маршрут открыт; не выдумывай улицы и время.")
