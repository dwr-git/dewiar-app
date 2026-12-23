"""Погода, как у колонки (1.1.30; «Базовый разговор»): «сколько градусов», «какая температура завтра», «нужен ли зонт»,
«будет ли завтра дождь», «пойдёт ли снег в Москве» — уходили модели. Теперь сразу, без модели, на компьютере
(core/weatherq.py) и на телефоне (app.js wqParse/wqSay): сначала ответ («Зонт пригодится», «Вряд ли»), потом прогноз дня."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import weatherq as W  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m, flush=True)
    if not c:
        fails.append(m)


CASES = {"сколько градусов": ("", 0, None), "сколько градусов завтра": ("", 1, None), "какая температура": ("", 0, None),
         "нужен ли зонт": ("", 0, "umbrella"), "брать ли зонт завтра": ("", 1, "umbrella"), "будет ли завтра дождь": ("", 1, "rain"),
         "пойдёт ли снег в москве": ("Москве", 0, "snow"), "будет ли дождь в Нижнем Новгороде": ("Нижнем Новгороде", 0, "rain")}
for t, (city, day, ask) in CASES.items():
    r = W.parse(t) or {}
    ok(r and r.get("city") == city and r.get("day") == day and r.get("ask") == ask, f"компьютер: «{t}» — {r}")
for t in ("сколько градусов в бутылке водки", "нужен ли зонт для фото", "будет ли дождь из денег"):
    ok(W.parse(t) is None, f"компьютер: «{t}» — не погода")
F = {"now": -3, "feels": -7, "sky": "пасмурно", "wind": 4, "days": [{"min": -5, "max": -1, "sky": "небольшой снег", "rain": 60},
                                                                      {"min": 2, "max": 6, "sky": "ясно", "rain": 5}]}
ok(W.say("в Москве", F, 0, "umbrella") == "Зонт пригодится: сегодня в Москве небольшой снег, вероятность осадков 60%, от минус 5 до минус 1°.",
   "«нужен ли зонт» — сначала ответ, потом прогноз")
ok(W.say("Минск", F, 1, "rain").startswith("Вряд ли: Минск, завтра — ясно"), "«будет ли завтра дождь» — «вряд ли», когда ясно")
ok(W.say("в Москве", F, 0, "snow").startswith("Да: сегодня в Москве небольшой снег"), "«пойдёт ли снег» — «да»")
ok('W.say(where, f, c["day"], c.get("ask"))' in (ROOT / "core/engine_music.py").read_text(encoding="utf-8"), "ядро передаёт вид вопроса в ответ")

# «какое завтра число», «какой день будет послезавтра» — по часам компьютера, как на телефоне (1.1.30)
import types, datetime as dt  # noqa: E401,E402
import acts_quick as AQ  # noqa: E402
e = types.SimpleNamespace(said=[]); e._say_quick = lambda msg, said, via=None, **k: e.said.append(msg)
clock = types.MethodType(AQ.QuickMixin._clock_cmd, e)
WD = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]
for t, k, n in (("Какое завтра число?", "Завтра", 1), ("Лира, какой день будет послезавтра", "Послезавтра", 2), ("какой завтра день недели", "Завтра", 1)):
    d = dt.date.today() + dt.timedelta(days=n - (dt.datetime.now().hour < 4))      # до 4 утра «завтра» — наступающий день (№1253)
    ok(clock(t) and e.said[-1].startswith(f"{k} {WD[d.weekday()]}, {d.day} "), f"компьютер: «{t}» — {e.said[-1:]}")
ok(clock("какое сегодня число") and e.said[-1].startswith("Сегодня "), "«какое сегодня число» — как раньше")

from playwright.sync_api import sync_playwright  # noqa: E402
tmp = Path(tempfile.mkdtemp()); www = tmp / "www"
shutil.copytree(ROOT / "android/assets/www", www)
for x in ("entities.js", "rich.js", "skins.js", "skins.css", "privacy.js", "closecrypto.js", "qrcode.js", "call.js", "codes.js"):
    if (ROOT / "ui/assets" / x).exists():
        shutil.copy(ROOT / "ui/assets" / x, www / x)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
shutil.copytree(ROOT / "ui/assets/arcade", www / "arcade", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page()
    pg.on("pageerror", lambda x: errs.append(str(x)))
    pg.route("https://**", lambda r: r.abort())
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(1000)
    for t, (city, day, ask) in CASES.items():
        r = pg.evaluate("(t) => wqParse(t)", t) or {}
        ok(r and r.get("city") == city and r.get("day") == day and r.get("ask") == ask, f"телефон: «{t}» — {r}")
    ok(pg.evaluate("wqParse('сколько градусов в бутылке водки')") is None, "телефон: «сколько градусов в бутылке водки» — не погода")
    r = pg.evaluate("""async () => { S.weatherCity = 'в Москве'; saveS();
      window.dewiarWeb = async (k, u) => ({ text: JSON.stringify(/geocoding/.test(u) ? { results: [{ name: 'Москва', latitude: 55.7, longitude: 37.6 }] }
        : { current: { temperature_2m: -3, apparent_temperature: -7, weather_code: 3, wind_speed_10m: 4 },
            daily: { time: ['a', 'b', 'c'], temperature_2m_min: [-5, 2, 1], temperature_2m_max: [-1, 6, 3], weather_code: [71, 0, 3], precipitation_probability_max: [60, 5, 10] } }) });
      const h = window.http; window.http = async (m, u, o) => { if (/open-meteo/.test(u)) throw new Error('нет'); return h(m, u, o); };
      try { const a = await quick('Лира, нужен ли зонт?'), b = await quick('будет ли завтра дождь'), c = await quick('сколько градусов');
        return [a && a.say, b && b.say, c && c.say]; } finally { window.http = h; } }""")
    ok(r[0] and r[0].startswith("Зонт пригодится: сегодня в Москве"), f"телефон: «нужен ли зонт?» — {r[0]!r}")
    ok(r[1] and r[1].startswith("Вряд ли: завтра в Москве ясно"), f"телефон: «будет ли завтра дождь» — {r[1]!r}")
    ok(r[2] and r[2].startswith("Сейчас в Москве минус 3°") or (r[2] or "").startswith("Сейчас в Москве −3"), f"телефон: «сколько градусов» — {r[2]!r}")
    b.close()
ok(not errs, f"без ошибок на странице: {errs[:3]}")
print("ALL OK" if not fails else f"FAILED: {len(fails)}")
sys.exit(1 if fails else 0)
