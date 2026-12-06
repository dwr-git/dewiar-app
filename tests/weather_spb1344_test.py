"""№1344, №1345 (06.12): «погода в Петербурге» — +13° вместо +2°: геокодер на «Петербург» первым отдавал Петербург в
Вирджинии (точное совпадение имени), а Санкт-Петербург зовётся полностью; город запомнился в «Утро» как «Петербург,
Вирджиния», и дальше каждый вопрос о погоде шёл по США. Теперь: «Петербург / Питер / СПб» — Санкт-Петербург (и на
телефоне), большой город с тем же словом в имени важнее тёзки-городка, запомненная Вирджиния исправляется сама.
И «Лилит, какая погода сегодня?» (обращение по имени своего персонажа), «Какая погода? Какая погода?» (сдвоенная фраза) —
сразу настоящие числа, а не модель."""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import weatherq as W  # noqa: E402

P = W.parse
ok(P("Лилит, какая погода сегодня?") == {"city": "", "day": 0, "pre": False}, "«Лилит, какая погода сегодня?» — сразу погода, без модели")
ok(P("Патрик, какая погода в Минске завтра?") == {"city": "Минске", "day": 1, "pre": True}, "обращение по имени и город с днём")
ok(P("Какая сегодня погода? Какая сегодня погода?") == {"city": "", "day": 0, "pre": False}, "сдвоенная распознаванием фраза — один вопрос")
ok(P("Доброе утро, Лилит, какая погода в Петербурге?")["city"] == "Петербурге", "приветствие, имя и город")
ok(P("Лилит, включи песню погода в доме") is None, "песня — не погода и с обращением")

VA = {"name": "Петербург", "latitude": 37.22, "longitude": -77.4, "admin1": "Вирджиния", "country": "США", "population": 32000}
SPB = {"name": "Санкт-Петербург", "latitude": 59.94, "longitude": 30.31, "admin1": "Санкт-Петербург", "country": "Россия", "population": 5300000}
GEO = {"петербург": [VA, SPB], "санкт-петербург": [SPB], "питер": [], "минск": [{"name": "Минск", "latitude": 53.9, "longitude": 27.5, "population": 2000000}],
       "ростов-на-дону": [{"name": "Ростов-на-Дону", "latitude": 47.2, "longitude": 39.7, "population": 1100000}]}
asked = []


def fake_get(url, params, via=None):
    asked.append(params["name"])
    return {"results": GEO.get(params["name"].lower(), [])}


W._get = fake_get
for q in ("Петербурге", "Петербург", "Питере", "СПб", "Санкт-Петербурге"):
    g = W.geocode(q)
    ok(g and g["name"] == "Санкт-Петербург" and W.stored(g) == "Санкт-Петербург", f"«{q}» — Санкт-Петербург, а не Вирджиния: {g and W.stored(g)}")
ok(W.geocode("Минске")["name"] == "Минск", "обычный город — как раньше")
# без псевдонима: большой город с тем же словом важнее тёзки (выдача, где точное имя — у городка)
r = W._prefer_big([VA, SPB], "петербург", VA)
ok(r is SPB, "большой город с тем же словом в имени — важнее тёзки-городка")
SMALL = {"name": "Новгород", "population": 200000}
ok(W._prefer_big([SMALL, {"name": "Нижний Новгород", "population": 1200000}], "новгород", SMALL) is SMALL, "не в 20 раз больше — оставляем точное имя")

# запомненная Вирджиния исправляется сама
import settings as ST  # noqa: E402
with tempfile.TemporaryDirectory() as d:
    p = Path(d) / "settings.json"
    p.write_text(json.dumps({"version": 1, "morning": {"city": "Петербург, Вирджиния"}}, ensure_ascii=False), encoding="utf-8")
    s = ST.Settings(p)
    ok(s.get("morning", "city") == "Санкт-Петербург", f"в «Утре» был «Петербург, Вирджиния» — стал Санкт-Петербург: {s.get('morning', 'city')}")
src = (ROOT / "core/settings.py").read_text(encoding="utf-8")
ok("Петербург, Вирджиния" in src, "перевод запомненного города — в настройках")

# телефон: тот же псевдоним (12-tools.js)
js = (ROOT / "android/www-src/app/12-tools.js").read_text(encoding="utf-8")
m = re.search(r"const WQ_SPB = .*?;\s*(?://[^\n]*)?\nfunction wqAlias\(c\) \{.*?\n", js, re.S)
ok(bool(m), "на телефоне есть wqAlias")
if m:
    code = m.group(0) + "console.log(JSON.stringify(['Петербурге','Петербург','питер','СПб','Санкт-Петербурге','Минск'].map(wqAlias)));"
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30).stdout.strip()
    v = json.loads(out or "[]")
    ok(v[:5] == ["Санкт-Петербург"] * 5 and v[5] == "Минск", f"телефон: «Петербург / Питер / СПб» — Санкт-Петербург: {v}")
ok("city = wqAlias(city);" in js and "wqAlias(name) !== name" in js, "телефон: псевдоним и в прогнозе, и в геокодере по основам")

print("ИТОГ:", "провалов " + str(len(fails)) if fails else "всё прошло")
sys.exit(1 if fails else 0)
