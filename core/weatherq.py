"""Погода без модели (№373, 28.10: маленькая своя модель qwen2.5:1.5b погоду не искала — «облачно с ветром», а на
«а температура?» — «утром, днём и вечером облачно»; человек полчаса просил найти в интернете). Простой вопрос о погоде —
сразу настоящие числа Open-Meteo, как будильник или калькулятор: «какая погода?», «погода в Минске», «что с погодой
завтра?», «сколько градусов на улице?», «погода в Железногорске Курской области».

parse(text) -> {"city": как сказали или "", "day": 0 — сейчас и днём | 1 — завтра | 2 — послезавтра} или None.
Город не назван — из «Утра с Лирой» (настройка morning.city), потом из памяти («живу в …», «мой город — …», «я из …»); нет и там —
спросим город. Названный город, если своего ещё нет, становится городом «Утра» — второй раз называть не нужно.
Город в падеже («в Минске», «в Нижнем Новгороде») ищем по основам — геокодер Open-Meteo ищет нечётко с 3 букв;
«… Курской области» — выбираем тот, что в этой области."""
import json
import re

import httpx

GEO = "https://geocoding-api.open-meteo.com/v1/search"
FC = "https://api.open-meteo.com/v1/forecast"
if __import__("os").environ.get("DEWIAR_WEATHER_API"):        # проверки («Базовый разговор»): свой open-meteo
    GEO = __import__("os").environ["DEWIAR_WEATHER_API"].rstrip("/") + "/v1/search"
    FC = __import__("os").environ["DEWIAR_WEATHER_API"].rstrip("/") + "/v1/forecast"
UA = {"User-Agent": "Mozilla/5.0 Dewiar"}
WMO = {0: "ясно", 1: "в основном ясно", 2: "переменная облачность", 3: "пасмурно", 45: "туман", 48: "изморозь", 51: "морось",
       53: "морось", 55: "сильная морось", 61: "небольшой дождь", 63: "дождь", 65: "сильный дождь", 66: "ледяной дождь",
       67: "ледяной дождь", 71: "небольшой снег", 73: "снег", 75: "сильный снег", 77: "снежная крупа", 80: "ливень", 81: "ливни",
       82: "сильные ливни", 85: "снегопад", 86: "сильный снегопад", 95: "гроза", 96: "гроза с градом", 99: "гроза с градом"}
WET_MIN = 20                 # %: ниже — осадков, скорее всего, не будет, что бы ни говорил значок дня


def day_sky(code, rain):
    """Небо дня словами. Значок Open-Meteo — самый «мокрый» час суток: «морось» стоит и при вероятности 8 % (экзамен 24.12: «завтра
    морось, осадки 8 %» — и Лира напоминала взять зонт вместо «полить рассаду»). Мала вероятность — так и говорим."""
    sky = WMO.get(code, "")
    if rain is not None and rain < WET_MIN and code is not None and 51 <= code <= 86:
        return "облачно, без осадков"
    return sky


ASK_RX = re.compile(r"(?:какая|какой|что|как|скажи|подскажи|узнай|глянь|посмотри|покажи)?\s*(?:там\s+|у\s+нас\s+|у\s+меня\s+)?"
                    r"(?:сейчас\s+|сегодня\s+|завтра\s+|послезавтра\s+)?(?:с\s+|про\s+)?погод[аеуыой]+", re.I)
# 1.1.30: и просто «сколько градусов», «какая температура завтра» — как у колонки (уходили модели)
TEMP_RX = re.compile(r"^(?:а\s+)?(?:сколько\s+(?:сейчас\s+)?градусов|какая\s+(?:сейчас\s+)?температура|температура)(?:\s+(?:сейчас|сегодня|завтра|послезавтра))?"
                     r"(?:\s+(?:на\s+улице|за\s+окном|снаружи))?(?:\s+(?:сейчас|сегодня|завтра|послезавтра))?$|^(?:а\s+)?(?:холодно|тепло|жарко)\s+(?:ли\s+)?(?:сейчас\s+)?(?:на\s+улице|за\s+окном)$", re.I)
# «нужен ли зонт», «будет ли завтра дождь», «пойдёт ли снег в Москве» — ответ «да / вряд ли» по прогнозу дня (1.1.30)
RAIN_RX = re.compile(r"^(?:а\s+)?(?:(?P<u>нуж(?:ен|но)\s+ли|брать\s+ли|взять\s+ли|понадобится\s+ли)\s+(?:мне\s+)?(?:сегодня\s+|завтра\s+|послезавтра\s+)?(?:брать\s+)?зонт(?:ик)?|"
                     r"(?:будет|пойдет|ожидается)\s+ли\s+(?:сегодня\s+|завтра\s+|послезавтра\s+)?(?P<w>дождь|снег|осадки))"
                     r"(?:\s+(?:сегодня|завтра|послезавтра))?(?:\s+(?:в|во)\s+(?P<city>[а-я][а-я -]{1,40}?))?(?:\s+(?:сегодня|завтра|послезавтра))?$")
NOT_RX = re.compile(r"включи|поставь|песн|музык|трек|напомн|кажд\w+\s+(?:утро|день|час)|по\s+утрам|пришли|телеграм|\bmax\b|недел|выходн|месяц|вчера|"
                    r"прошл|прогноз\s+на\s+\d|почему|зачем|влияет|климат|запиши|заметк|календар", re.I)
TIME_WORDS = {"сейчас", "сегодня", "завтра", "послезавтра", "на", "будет", "там", "у", "нас", "меня", "за", "окном", "улице", "днём", "днем",
              "утром", "вечером", "какая", "какой", "какие", "какая-то", "пожалуйста", "подскажи", "скажи"}
PLACE = r"([А-ЯЁA-Z][\w-]+(?:,?\s+[А-ЯЁа-яё-]+(?:ой|ей|ого)\s+(?:области|края)|[\s-][А-ЯЁA-Z][\w-]+)?)"
MEM_RX = re.compile(r"(?i:живу|живёт|живет|проживаю|проживает|нахожусь|находится)\s+(?i:в|во)\s+(?:(?i:городе)\s+)?" + PLACE + "|"
                    r"(?i:мой\s+город|город\s+проживания|родной\s+город|город)\s*(?:—|-|:|это)?\s*" + PLACE)
# идея №142 (05.11): «я из Минска», «родом из Балашова» — запасной вариант, когда «живу в …» в памяти нет
FROM_RX = re.compile(r"(?i:(?:^|[\s,.;])я\s+(?:сам\w*\s+)?(?:родом\s+)?из|родом\s+из|приехал\w*\s+из)\s+(?:(?i:города)\s+)?" + PLACE)


class WeatherError(Exception):
    pass


def parse(text):
    t = re.sub(r"\s+", " ", str(text or "")).strip().strip(" .!?…")
    # №1344: «Какая сегодня погода? Какая сегодня погода?» — распознавание сдвоило фразу: одна и та же — один вопрос
    parts = [x.strip() for x in re.split(r"[.!?…]+", t) if x.strip()]
    if len(parts) > 1 and len({x.lower() for x in parts}) == 1:
        t = parts[0]
    low = t.lower().replace("ё", "е")
    # приветствие в начале — не мешает (№412, 30.10: «Привет. Какая погода за окном?» уходило модели, та звала погоду
    # не по тому городу — Минск вместо Хабаровска из «Обо мне»)
    low = re.sub(r"^(?:(?:привет|приветик|здравствуй(?:те)?|доброе утро|добрый (?:день|вечер)|хай)[,.! ]+)+", "", low)
    low = re.sub(r"^(?:(?:а|и|ну|так|слушай|лира|скажи|подскажи)[, ]+)+", "", low)
    # №1344: «Лилит, какая погода сегодня?» — обращение по имени (любой персонаж, и свой) с запятой в начале
    mv = re.match(r"^[а-яa-z][а-яa-z-]{1,20},\s*(?=(?:а\s+|и\s+|ну\s+)?(?:какая|какой|что|как|скажи|подскажи|узнай|глянь|посмотри|покажи|сколько|будет|нужен|нужно|погод|температур))", low)
    if mv:
        low = low[mv.end():]
    low = re.sub(r"^(?:найди|поищи|посмотри|узнай)(?:\s+(?:в\s+интернете|в\s+сети))?\s+(?:информацию\s+|данные\s+)?(?:о|про|по)\s+погод\w*", "погода", low)
    low = re.sub(r"\s*(?:у\s+(?:меня|нас)\s+)?(?:в\s+(?:моем|нашем|своем)\s+городе|в\s+городе|у\s+(?:меня|нас))(?=\s|$)", "", low).strip()
    if len(low) > 80 or NOT_RX.search(low):
        return None
    day = 2 if "послезавтра" in low else 1 if "завтра" in low else 0
    if TEMP_RX.match(low):
        return {"city": "", "day": day}
    mr = RAIN_RX.match(low)
    if mr:
        city = mr.group("city") or ""
        if city:
            orig = re.search(r"(" + re.escape(city.split()[0]) + r".*)$", t, re.I)
            city = " ".join((orig.group(1) if orig else city).split()[:len(city.split())]).strip(" ,?")
            city = " ".join(w if re.fullmatch(r"(?i:области|края|района|республики)", w) else w[:1].upper() + w[1:] for w in city.split())
        return {"city": city, "day": day, "pre": bool(city), "ask": "umbrella" if mr.group("u") else "snow" if mr.group("w") == "снег" else "rain"}
    m = ASK_RX.match(low)
    if not m or not re.search(r"погод", low):
        return None
    rest = low[m.end():].strip(" ,")
    rest = re.sub(r"^(?:сейчас|сегодня|завтра|послезавтра|на\s+завтра|на\s+сегодня|будет|там|за\s+окном|на\s+улице)\b\s*", "", rest).strip(" ,")
    city = ""
    mc = re.match(r"^(?:в|во)\s+(.+)$", rest)
    if mc:
        words = [w for w in re.split(r"\s+", mc.group(1)) if w]
        while words and words[-1].strip(",") in TIME_WORDS:
            words.pop()
        city = " ".join(words).strip(" ,")
        if not city or len(city) > 60:
            return None
    elif rest and not all(w in TIME_WORDS for w in rest.replace(",", " ").split()):
        # «погода Железногорск Курской области» — город без «в»; «погода влияет на настроение» — геокодер не найдёт,
        # и вопрос уйдёт модели (engine_music._weather_cmd)
        if len(rest.split()) > 4 or re.search(r"[^а-яa-z\s,-]", rest):
            return None
        words = [w for w in rest.split() if w]
        while words and words[-1].strip(",") in TIME_WORDS:
            words.pop()
        city = " ".join(words).strip(" ,")
    if city:                                             # как сказали — с заглавной: «в минске» → «Минске»
        orig = re.search(r"(" + re.escape(city.split()[0]) + r".*)$", t, re.I)
        if orig:
            city = " ".join(orig.group(1).split()[:len(city.split())]).strip(" ,")
        city = " ".join(w[:1].upper() + w[1:] if w.lower() not in ("области", "края", "района", "республики") else w for w in city.split())
    return {"city": city, "day": day, "pre": bool(mc) and bool(city)}


def memory_city(text):
    return memory_place(text)[0]


def memory_place(text):
    """-> (город, сказан ли с «в»: «живу в Минске» — True, «мой город — Гродно» — False)."""
    m = MEM_RX.search(str(text or ""))
    if not m:
        f = FROM_RX.search(str(text or ""))
        return ((f.group(1) or "").strip(), False) if f else ("", False)
    return (m.group(1) or m.group(2) or "").strip(), bool(m.group(1))


def stored(place):
    """Как хранить город «Утра»: с областью, если она есть (Железногорск есть и под Курском, и под Красноярском)."""
    return place["name"] + (f", {place['admin1']}" if place.get("admin1") and place["admin1"] != place["name"] else "")


def _stems(word):
    """«Минске» → Минске, Минск; «Москве» → Москве, Москва, Москв; «Казани» → Казань; «Нижнем» → Нижний."""
    w = word.strip()
    out = [w]
    low = w.lower()
    for end, rep in (("ском", "ск"), ("ске", "ск"), ("ем", "ий"), ("ом", ""), ("е", "а"), ("е", ""), ("и", "ь"), ("и", "а"), ("ы", "а"), ("у", "а"), ("ой", "ая"), ("ей", "ь")):
        if low.endswith(end) and len(low) - len(end) >= 3:
            out.append(w[:len(w) - len(end)] + rep)
    if len(w) > 4:
        out.append(w[:-1])
    seen, res = set(), []
    for x in out:
        if x.lower() not in seen:
            seen.add(x.lower()); res.append(x)
    return res


def _region(phrase):
    """«Железногорске Курской области» → («Железногорске», «курск»); «Москве» → («Москве», "")."""
    m = re.match(r"^(.*?)[\s,]+([А-ЯЁа-яё-]+?)(?:ой|ей|ая|ий|ый|ом|ем)?\s+(?:област[ьи]|кра[йя]|республик[аи]|район[ае]?)$", phrase.strip(), re.I)
    return (m.group(1).strip(" ,"), m.group(2).lower()[:5]) if m else (phrase.strip(" ,"), "")


def _get(url, params, via=None):
    try:
        r = httpx.get(url, params=params, headers=UA, timeout=10)
        r.raise_for_status()
        return r.json()
    except httpx.HTTPError:
        if not via:
            raise
        return json.loads(via("fetch", str(httpx.URL(url, params=params))))


# №1344: «погода в Петербурге» — геокодер на «Петербург» первым отдавал Петербург в Вирджинии (точное совпадение имени),
# а Санкт-Петербург зовётся полностью. Как говорят люди — полное имя города.
ALIAS = {"петербург": "Санкт-Петербург", "питер": "Санкт-Петербург", "спб": "Санкт-Петербург", "санкт петербург": "Санкт-Петербург",
         "мск": "Москва", "екб": "Екатеринбург", "нижний": "Нижний Новгород", "нск": "Новосибирск", "ростов": "Ростов-на-Дону"}


def _prefer_big(res, ql, r):
    """Тёзка-городок против большого города с тем же словом в имени («Петербург» — Вирджиния, 32 тыс., и Санкт-Петербург,
    5 млн): берём большой, если он больше в 20 раз и больше 100 тыс."""
    pop = r.get("population") or 0
    for x in res:
        n = str(x.get("name") or "").lower().replace("ё", "е")
        xp = x.get("population") or 0
        if x is not r and ql in re.split(r"[\s-]+", n) + [n] and xp >= 100000 and xp >= 20 * max(pop, 1):
            return x
    return r


def geocode(phrase, via=None, cc=""):
    """-> {name, lat, lon, admin1, country, cc, many} или None (не нашли). Сеть упала — WeatherError. cc — страна человека:
    тёзки в ней — первыми (15.12: «как будто совсем не тот регион»); many — с таким именем мест несколько (назвать область)."""
    name, region = _region(phrase)
    words = name.split()
    tries = []
    if len(words) == 1:
        tries = _stems(words[0])
    else:
        firsts = _stems(words[0])[:3]
        lasts = _stems(words[-1])[:3]
        mid = words[1:-1]
        tries = [" ".join([f] + mid + [l]) for f in firsts for l in lasts][:6] + [name]
    full = [ALIAS[q.lower().replace("ё", "е").replace("-", " ")] for q in tries if q.lower().replace("ё", "е").replace("-", " ") in ALIAS]
    if full:
        tries = [full[0]] + tries
    try:
        for q in tries:
            g = _get(GEO, {"name": q, "count": 10, "language": "ru"}, via)
            res = g.get("results") or []
            if region:
                res = [r for r in res if region in str(r.get("admin1") or "").lower().replace("ё", "е")] or []
            if not res:
                continue
            ql = q.lower().replace("ё", "е")
            res.sort(key=lambda r: (str(r.get("name") or "").lower().replace("ё", "е") != ql,
                                    bool(cc) and str(r.get("country_code") or "").upper() != cc,
                                    not str(r.get("name") or "").lower().replace("ё", "е").startswith(ql[:4]), -(r.get("population") or 0)))
            r = _prefer_big(res, ql, res[0])
            if not str(r.get("name") or "").lower().replace("ё", "е").startswith(ql[:3]) and r is res[0]:
                continue
            same = [x for x in res if _norm(x.get("name")) == _norm(r.get("name"))]
            return dict(_place(r), many=len(same) > 1)
    except (httpx.HTTPError, ValueError, Exception) as e:  # noqa: BLE001 — и запасной путь не вышел
        raise WeatherError(str(e)) from e
    return None


def forecast(place, via=None, days=3, check=True):
    """Прогноз Open-Meteo; check — сверить «сейчас» с MET Norway: расходятся на SPREAD° и больше — alt (второе число).
    Второй сервис спрашиваем одновременно с основным (ревью 1.1.84: последовательно было до +6 с к ответу)."""
    import concurrent.futures as _cf
    pool = _cf.ThreadPoolExecutor(max_workers=1) if check else None
    second = pool.submit(metno_now, place["lat"], place["lon"], via) if pool else None
    try:
        w = _get(FC, {"latitude": place["lat"], "longitude": place["lon"], "timezone": "auto", "forecast_days": max(1, min(7, int(days))),
                      "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m",
                      "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max"}, via)
    except (httpx.HTTPError, ValueError, Exception) as e:  # noqa: BLE001
        if pool:
            pool.shutdown(wait=False)
        raise WeatherError(str(e)) from e
    c, d = w.get("current") or {}, w.get("daily") or {}
    days_ = []
    for i, _ in enumerate(d.get("time") or []):
        pr = (d.get("precipitation_probability_max") or [None] * 9)[i]
        days_.append({"min": round(d["temperature_2m_min"][i]), "max": round(d["temperature_2m_max"][i]), "sky": day_sky(d["weather_code"][i], pr), "rain": pr})
    f = {"now": round(c.get("temperature_2m", 0)), "feels": round(c.get("apparent_temperature", 0)), "sky": WMO.get(c.get("weather_code"), ""),
         "wind": round(c.get("wind_speed_10m", 0)), "days": days_, "dates": list(d.get("time") or [])}
    if second is not None:
        try:
            m = second.result(timeout=3)
        except Exception:  # noqa: BLE001 — не успел или упал — как раньше, одно число
            m = None
        pool.shutdown(wait=False)
        if m is not None and abs(round(m) - f["now"]) >= SPREAD:
            f["alt"] = round(m)
    return f


def deg(t):
    t = int(t)
    return f"минус {abs(t)}" if t < 0 else f"плюс {t}" if t > 0 else "ноль"


def say(where, f, day=0, ask=None):
    """Одна-две фразы с настоящими числами. where — «в Минске» (как сказали) или «Минск» (город из настроек).
    ask — «нужен ли зонт» (umbrella), «будет ли дождь» (rain), «будет ли снег» (snow): сначала ответ, потом прогноз дня."""
    pre = where.lower().startswith(("в ", "во "))
    if ask and len(f["days"]) > day:
        x = f["days"][day]
        p, sky = x.get("rain"), x["sky"]
        if ask == "snow":
            yes = bool(re.search(r"снег", sky)) or (p is not None and p >= 50 and x["max"] <= 1)
        else:
            yes = (p is not None and p >= 50) or "без осадков" not in sky and bool(re.search(r"дожд|ливн|морос|гроз|снег", sky))
        when = ("сегодня", "завтра", "послезавтра")[day]
        head = f"{when} {where}" if pre else f"{where}, {when} —"
        lead = ("Зонт пригодится" if yes else "Зонт не понадобится") if ask == "umbrella" else ("Да" if yes else "Вряд ли")
        return f"{lead}: {head} {sky}" + (f", вероятность осадков {p}%" if p is not None else "") + f", от {deg(x['min'])} до {deg(x['max'])}°."
    if day and len(f["days"]) > day:
        x = f["days"][day]
        word = "Завтра" if day == 1 else "Послезавтра"
        head = f"{word} {where}" if pre else f"{where}, {word.lower()}:"
        return (f"{head} от {deg(x['min'])} до {deg(x['max'])}°, {x['sky']}" + (f", вероятность осадков {x['rain']}%" if x.get("rain") is not None else "") + ".")
    head = f"Сейчас {where}" if pre else f"{where}, сейчас"
    if f.get("alt") is not None:                       # два сервиса сильно расходятся — честно оба, без «точного» одного
        lo_, hi_ = sorted((f["now"], f["alt"]))
        out = (f"{head} от {deg(lo_)} до {deg(hi_)}° — два сервиса погоды сильно расходятся; {f['sky']}, ветер {f['wind']} км/ч.")
    else:
        out = f"{head} {deg(f['now'])}°, {f['sky']}" + (f", ощущается как {deg(f['feels'])}" if abs(f["feels"] - f["now"]) >= 3 else "") + f", ветер {f['wind']} км/ч."
    if f["days"]:
        x = f["days"][0]
        out += f" Днём от {deg(x['min'])} до {deg(x['max'])}°, {x['sky']}" + (f", осадки {x['rain']}%" if x.get("rain") is not None and x["rain"] >= 20 else "") + "."
    return out


# ---- 15.12 (человек из Сибири: «говорит −41, а на улице −26… порой как будто совсем не тот регион»): город — с областью и
# страной, выбор — в своей стране; свой город человек выбирает из списка (студия → «Утро», телефон → «Город для погоды»), и
# дальше прогноз — по его координатам, без поиска; текущая температура сверяется со вторым сервисом (MET Norway) — сильно
# расходятся — так и говорим, а не одно число как точное. Слой — tests/weather_place1215_test.py.
METNO = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
if __import__("os").environ.get("DEWIAR_WEATHER_API"):        # проверки: второй сервис — тот же подставной (или его нет)
    METNO = __import__("os").environ.get("DEWIAR_METNO_API") or ""
METNO_UA = {"User-Agent": "Dewiar/1.1 https://dewiar.pro"}       # MET Norway просит назвать приложение (их условия)
SPREAD = 5                                                         # на столько градусов и больше — «сервисы расходятся»


def _norm(x):
    return re.sub(r"\s+", " ", str(x or "").lower().replace("ё", "е")).strip(" ,")


def home_cc(eng=None):
    """Страна человека: выбранного города, иначе системы (регион Windows, язык, часовой пояс — money.region_country)."""
    try:
        p = ((eng.s.get("morning") or {}).get("place") or {}) if eng is not None else {}
        if p.get("cc"):
            return str(p["cc"]).upper()[:2]
    except Exception:  # noqa: BLE001
        pass
    try:
        import money
        return money.region_country()
    except Exception:  # noqa: BLE001
        return ""


def search(phrase, via=None, cc="", limit=8):
    """Список городов для выбора: [{name, admin1, country, cc, lat, lon, population, label}] — своя страна и крупные сверху."""
    name, region = _region(phrase)
    words = name.split()
    tries = [ALIAS.get(_norm(name).replace("-", " "))] if _norm(name).replace("-", " ") in ALIAS else []
    tries += [name] + (_stems(words[0])[1:3] if len(words) == 1 else [])
    out, seen = [], set()
    try:
        for q in [x for x in tries if x]:
            g = _get(GEO, {"name": q, "count": 20, "language": "ru"}, via)
            for r in g.get("results") or []:
                if region and region not in _norm(r.get("admin1")):
                    continue
                key = (round(float(r["latitude"]), 2), round(float(r["longitude"]), 2))
                if key in seen:
                    continue
                seen.add(key)
                out.append(_place(r))
            if len(out) >= limit:
                break
    except (httpx.HTTPError, ValueError, Exception) as e:  # noqa: BLE001
        raise WeatherError(str(e)) from e
    ql = _norm(name)
    out.sort(key=lambda p: (_norm(p["name"]) != ql and not _norm(p["name"]).startswith(ql), bool(cc) and p["cc"] != cc,
                            -(p.get("population") or 0)))
    return out[:limit]


def _place(r):
    p = {"name": r.get("name") or "", "lat": r["latitude"], "lon": r["longitude"], "admin1": r.get("admin1") or "",
         "country": r.get("country") or "", "cc": str(r.get("country_code") or "").upper(), "population": r.get("population") or 0}
    p["label"] = ", ".join(x for x in (p["name"], p["admin1"] if p["admin1"] != p["name"] else "", p["country"]) if x)
    return p


def place_for(city, eng=None, via=None):
    """Город для прогноза: выбранный человеком (morning.place — координаты, без поиска), если о нём и речь; иначе — поиск
    с предпочтением своей страны. -> место или None."""
    try:
        mine = ((eng.s.get("morning") or {}).get("place") or {}) if eng is not None else {}
    except Exception:  # noqa: BLE001
        mine = {}
    if mine.get("lat") is not None and mine.get("lon") is not None:
        c = _norm(city)
        names = {_norm(mine.get("name")), _norm(stored(mine)), _norm(mine.get("label"))}
        if not c or c in names or any(c.startswith(_norm(s)[:max(4, len(_norm(s)) - 2)]) for s in [mine.get("name") or ""] if s):
            return dict(mine, chosen=True)
    return geocode(city, via, cc=home_cc(eng))


def metno_now(lat, lon, via=None):
    """Температура сейчас по MET Norway (норвежский метеоинститут; бесплатно, весь мир) -> число или None."""
    if not METNO:
        return None
    try:
        params = {"lat": round(float(lat), 4), "lon": round(float(lon), 4)}
        try:
            r = httpx.get(METNO, params=params, headers=METNO_UA, timeout=6)
            r.raise_for_status()
            d = r.json()
        except httpx.HTTPError:
            if not via:
                return None
            d = json.loads(via("fetch", str(httpx.URL(METNO, params=params))))
        ts = ((d.get("properties") or {}).get("timeseries") or [])
        return float(ts[0]["data"]["instant"]["details"]["air_temperature"]) if ts else None
    except Exception:  # noqa: BLE001 — второй сервис не обязателен
        return None
