"""15.12 (человек из Сибири: «говорит −41, а на улице −26… европейские сервисы сильно врут по нашим регионам… порой как будто
совсем не тот регион показывают»). Слой, а не фраза — одинаково на компьютере (core/weatherq) и телефоне (12-tools):
1) город с одинаковым именем — сначала в своей стране (страна выбранного города, иначе системы), а если тёзок несколько —
   в ответе названа область; ответ модели (weather) идёт тем же поиском, что быстрая погода (было: «первый результат»);
2) свой город выбирают из списка с областью и страной (студия → «Утро с Лирой», телефон → «Город для погоды») — дальше прогноз
   по его координатам, без поиска;
3) «сейчас» сверяется со вторым сервисом (MET Norway): расходятся на 5° и больше — честно «от … до …, сервисы расходятся»,
   а не одно число как точное; второй сервис не ответил — как раньше."""
import json
import os
import re
import subprocess
import sys
import types
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
os.environ.pop("DEWIAR_WEATHER_API", None)
import weatherq as W  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


GEO_RES = {"Березовский": [
    {"name": "Березовский", "latitude": 43.0, "longitude": 77.0, "admin1": "Алматинская область", "country": "Казахстан", "country_code": "KZ", "population": 90000},
    {"name": "Березовский", "latitude": 56.9, "longitude": 60.8, "admin1": "Свердловская область", "country": "Россия", "country_code": "RU", "population": 58000},
    {"name": "Березовский", "latitude": 55.6, "longitude": 86.2, "admin1": "Кемеровская область", "country": "Россия", "country_code": "RU", "population": 47000}],
    "Сургут": [{"name": "Сургут", "latitude": 61.25, "longitude": 73.4, "admin1": "Ханты-Мансийский автономный округ", "country": "Россия", "country_code": "RU", "population": 380000}]}
FC = {"current": {"temperature_2m": -41.2, "apparent_temperature": -50, "weather_code": 0, "wind_speed_10m": 3},
      "daily": {"time": ["2026-12-15", "2026-12-16"], "temperature_2m_min": [-43, -38], "temperature_2m_max": [-35, -30], "weather_code": [0, 3],
                "precipitation_probability_max": [0, 10]}}


def fake_get(url, params, via=None):
    if "search" in url:
        return {"results": GEO_RES.get(params["name"], [])}
    return FC


W._get = fake_get
p = W.geocode("Березовский", cc="RU")
ok(p and p["cc"] == "RU" and p["admin1"] == "Свердловская область" and p["many"], f"тёзки — в своей стране, крупный первым, отмечено, что их несколько: {p}")
p = W.geocode("Березовский", cc="KZ")
ok(p and p["cc"] == "KZ", "в Казахстане — казахстанский")
lst = W.search("Березовский", cc="RU")
ok([x["cc"] for x in lst] == ["RU", "RU", "KZ"] and lst[0]["label"] == "Березовский, Свердловская область, Россия",
   f"список для выбора: своя страна сверху, с областью и страной: {[x['label'] for x in lst]}")

# выбранный город — по координатам, без поиска
calls = []
W._get = lambda url, params, via=None: (calls.append(url), fake_get(url, params, via))[1]
eng = types.SimpleNamespace(s=types.SimpleNamespace(get=lambda k: {"place": {"name": "Березовский", "admin1": "Кемеровская область", "cc": "RU",
                                                                          "label": "Березовский, Кемеровская область, Россия", "lat": 55.6, "lon": 86.2}}
                                                     if k == "morning" else {}))
q = W.place_for("", eng)
ok(q and q["lat"] == 55.6 and q.get("chosen") and not [c for c in calls if "search" in c], "город не назван — выбранный, по координатам, без поиска")
q = W.place_for("Березовский, Кемеровская область", eng)
ok(q and q["lat"] == 55.6, "назван выбранный (как сохранён) — он же")
q = W.place_for("Сургут", eng)
ok(q and q["name"] == "Сургут" and not q.get("chosen"), "назван другой город — поиск")

# сверка со вторым сервисом
W.metno_now = lambda lat, lon, via=None: -26.4
f = W.forecast({"lat": 61.25, "lon": 73.4})
ok(f.get("alt") == -26 and f["now"] == -41, f"расходятся на 15° — второе число: {f.get('alt')}")
say = W.say("в Сургуте", f)
ok("от минус 41 до минус 26" in say and "расходятся" in say and "ощущается" not in say, f"честно — оба числа: {say}")
W.metno_now = lambda lat, lon, via=None: -39.0
f = W.forecast({"lat": 61.25, "lon": 73.4})
ok("alt" not in f and "минус 41°" in W.say("в Сургуте", f), "расходятся меньше чем на 5° — одно число, как раньше")
W.metno_now = lambda lat, lon, via=None: None
ok("alt" not in W.forecast({"lat": 61.25, "lon": 73.4}), "второй сервис не ответил — как раньше")

# ответ модели — тем же слоем
import tools_web as TW  # noqa: E402
W.metno_now = lambda lat, lon, via=None: -26.0
out = TW.t_weather({"city": "Березовский", "days": 2}, {"engine": None})
ok("Березовский (Свердловская область)" in out or "Березовский (" in out, f"ответ модели называет область, когда тёзок несколько: {out[:120]}")
ok("от -41° до -26°" in out and "MET Norway" in out and "одно как точное" not in out or "одно число как точное не называй" in out,
   f"ответ модели — оба числа и как говорить: {out[:260]}")
src = (ROOT / "core/tools_web.py").read_text(encoding="utf-8")
ok("count\": 1" not in src.split("def t_weather")[1].split("def home_city")[0], "модель больше не берёт «первый результат» поиска")
cmd = (ROOT / "core/commands_services.py").read_text(encoding="utf-8")
ok('cmd == "weather_search"' in cmd and 'patch["place"] = keep' in cmd, "студия: поиск города и выбор с координатами")
mn = (ROOT / "ui/studio/morning.js").read_text(encoding="utf-8")
ok('core.call("weather_search"' in mn and 'core.call("morning_set", { place: p })' in mn, "«Утро с Лирой»: город — из списка")

# телефон: те же правила
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok("async function wqSearch(" in app and "function wxCityCard()" in app and "S.weatherPlace = {" in app, "телефон: «Город для погоды» — из списка")
ok("await wqCheck(place, f, mn)" in app and "await wqPlaceFor(phrase)" in app and "q = await wqPlaceFor(city)" in app, "телефон: выбранный город и сверка — и в быстрой погоде, и в ответе модели")
m = re.search(r"const wqDeg = .*?\n(function wqSay\(.*?\n\})\n", app, re.S)
js = ("const trL = (x) => x; " + (m.group(0) if m else "") +
      "process.stdout.write(JSON.stringify([wqSay('в Сургуте', {now:-41, alt:-26, feels:-50, sky:'ясно', wind:3, days:[]}, 0),"
      " wqSay('в Сургуте', {now:-41, feels:-43, sky:'ясно', wind:3, days:[]}, 0)]))")
r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
got = json.loads(r.stdout or "[]")
ok(len(got) == 2 and "от минус 41 до минус 26" in got[0] and "расходятся" in got[0] and "минус 41°" in got[1], f"телефон: оба числа, когда расходятся: {got} {r.stderr[:200]}")
# «смени город для погоды» — поиск города с областью, на компьютере и телефоне
from engine_music import MusicMixin as MM  # noqa: E402
YES = ["смени город для погоды", "Лира, поменяй мой город", "выбери город для прогноза", "ты показываешь погоду не того города"]
NO = ["поменяй музыку", "измени город доставки", "какая погода", "смени город на карте маршрута"]
ok(all(MM.WX_CITY_RX.match(x) for x in YES) and not any(MM.WX_CITY_RX.match(x) for x in NO), "компьютер: «смени город для погоды» — класс фраз")
m2 = re.search(r"const WX_CITY_RX = (/.*/);", app)
r2 = subprocess.run(["node", "-e", f"const rx = {m2.group(1) if m2 else '/$^/'}; process.stdout.write(JSON.stringify(JSON.parse(process.argv[1]).map(t => rx.test(t.toLowerCase()))))",
                     json.dumps(YES + NO, ensure_ascii=False)], capture_output=True, text=True, timeout=60)
ok(json.loads(r2.stdout or "[]") == [True] * len(YES) + [False] * len(NO), f"телефон: так же: {r2.stdout} {r2.stderr[:120]}")
dw = (ROOT / "ui/studio/dewiar.js").read_text(encoding="utf-8")
hud = (ROOT / "ui/hud.html").read_text(encoding="utf-8")
ok('p === "wxcity"' in dw and 'core.on("wxcity"' in hud, "компьютер: голосом — студия на «Утре» с открытым поиском города")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
