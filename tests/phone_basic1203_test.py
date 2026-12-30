"""«Базовый разговор» на телефоне (1.1.29; на компьютере — 1.1.27, tests/basic_talk_test.py). Владелец 02.12: «Алиса в
базовом лучше». Обычные фразы колонки телефон понимал хуже компьютера — уходили модели (маленькая модель на телефоне могла
ответить «Готово», ничего не сделав). Настоящий app.js в Chromium, без модели (все внешние адреса закрыты):
- «отмени» сразу после таймера, будильника, напоминания — снято только что поставленное; через 2 минуты — уже нет;
- «поставь будильник» без времени — «На какое время?»; ответ «на 7:30» или «на семь» — будильник; второй раз — нет;
- «отмени будильник» — ближайший; «на 8:30» — тот; «все будильники» — все; нет будильников — решает модель;
- «повтори», «что ты сказала?» — последний ответ ещё раз; «повтори таблицу умножения» — вопрос модели;
- «сколько будет 17 умножить на 3», «два плюс два», «15% от 2400» — калькулятором; «сколько стоит хлеб» — модели;
- радио: «нет, другую» — другая станция; «хватит музыки» — выключить;
- погода: «какая погода в Минске?» — «а завтра?», «а в Москве?» следом — та же погода, без имени и без модели."""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m, flush=True)
    if not c:
        fails.append(m)


# В JS «\\b» знает только латиницу: /это\\b/, /\\bии\\b/, /да\\b/ не срабатывали никогда («запиши это» → заметка «Это»,
# «запомни это» → факт, согласие «да» на отправку идеи не принималось, «рано» в будильнике не замечалось). Граница у
# кириллицы — (?![а-яё]) и (?:^|[^а-яё]) (взгляд назад нельзя: старый Safari веб-версии, web_oldsafari1028)
import re  # noqa: E402
bad = []
for f in list((ROOT / "android/www-src/app").glob("*.js")) + list((ROOT / "ui/assets").rglob("*.js")) + list((ROOT / "ui/studio").glob("*.js")) + [ROOT / "ui/hud.html", ROOT / "ui/settings.html"]:
    # holo.js — эталон «Образов» (holo_lock: без просьбы владельца не трогаем); там тоже \\b у «ии», «цб», «банк», «лес»,
    # «море» — темы не узнаются; исправить, когда владелец разрешит
    if f.name.endswith(".min.js") or "vendor" in f.parts or not f.exists() or f.name == "holo.js":
        continue
    for i, ln in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if re.search(r"\\b[а-яёА-ЯЁ]|[а-яёА-ЯЁ]\\b", ln):
            bad.append(f"{f.name}:{i}")
ok(not bad, f"в JS нет «\\b» у русских букв (там он не срабатывает): {bad[:5]}")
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
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 400, "height": 820})
    pg.on("pageerror", lambda x: errs.append(str(x)))
    pg.route("https://**", lambda r: r.abort())
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(1000)
    q = lambda t: pg.evaluate("async (t) => { const r = await quick(t); return r ? (r.say || '') : null; }", t)  # noqa: E731
    al = lambda: pg.evaluate("JSON.parse(D.alarms() || '[]').map(x => [x.id, x.kind, x.title, new Date(x.at).getHours(), new Date(x.at).getMinutes()])")  # noqa: E731
    clear = lambda: pg.evaluate("JSON.parse(D.alarms() || '[]').forEach(x => D.alarmCancel(x.id))")  # noqa: E731

    clear()
    ok(q("поставь таймер на 5 минут") == "Таймер на 5 минут." and len(al()) == 1, "таймер поставлен")
    r = q("Лира, отмени")
    ok(r == "Таймер отменён." and not al(), f"«Лира, отмени» сразу после таймера — снят: {r!r} {al()}")
    ok(q("отмени") is None, "второй раз «отмени» — уже нечего (решает модель или «стоп»)")
    q("напомни через 10 минут позвонить маме")
    pg.evaluate("lastMade.at -= 180000")
    ok(q("отмени") is None and len(al()) == 1, "через 3 минуты «отмени» — уже не про напоминание")
    clear()
    q("напомни через 10 минут позвонить маме")
    r = q("нет, не надо")
    ok(r == "Напоминание отменено." and not al(), f"«нет, не надо» после напоминания — снято: {r!r}")

    r = q("Лира, поставь будильник")
    ok(r == "На какое время поставить будильник?" and not al(), f"«поставь будильник» без времени — спрашивает время: {r!r}")
    r = q("На 7:30")
    a = al()
    ok(r and r.startswith("Будильник") and len(a) == 1 and a[0][1] == "alarm" and (a[0][3], a[0][4]) == (7, 30), f"ответ «на 7:30» — будильник на 7:30: {r!r} {a}")
    r = q("на 8:00"); a = al()                             # №1631: сразу после — это поправка, а не второй будильник
    ok(r and "было" in r and len(a) == 1 and (a[0][3], a[0][4]) == (8, 0), f"«на 8:00» сразу после будильника — он же, на 8:00: {r!r} {a}")
    clear()
    q("поставь будильник")
    r = q("на семь")
    a = al()
    ok(r and len(a) == 1 and a[0][3] in (7, 19) and a[0][4] == 0, f"«на семь» словами — будильник: {r!r} {a}")
    clear()
    q("разбуди меня")
    r = q("давай на семь тридцать")
    a = al()
    ok(r and len(a) == 1 and a[0][3] in (7, 19) and a[0][4] == 30, f"«разбуди меня» — «давай на семь тридцать»: 7:30, а не 37: {r!r} {a}")
    clear()

    # 1.1.29: «разбуди меня завтра в семь утра» ставилось на 9:00 — часы словами не понимались
    for t, hm in (("разбуди меня завтра в семь утра", (7, 0)), ("разбуди меня в семь тридцать", (7, 30)), ("напомни в восемь вечера выпить таблетку", (20, 0)),
                  ("напомни завтра в двадцать один пятнадцать позвонить маме", (21, 15))):
        clear(); r = q(t); a = al()
        ok(len(a) == 1 and (a[0][3], a[0][4]) == hm, f"«{t}» — {hm[0]}:{hm[1]:02d}: {r!r} {a}")
    for t, title in (("поставь таймер на полчаса", "Таймер на полчаса"), ("засеки 5 минут", "Таймер на 5 минут"), ("таймер на час", "Таймер на час")):
        clear(); r = q(t); a = al()
        ok(len(a) == 1 and a[0][1] == "timer" and a[0][2] == title, f"«{t}» — таймер без модели: {r!r} {a}")
    clear()
    import datetime as dt
    WD = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]
    # до 4 утра «завтра» — наступающий день (№1253), то есть нынешнее число: прогон 23.12 в 00:30 падал
    tm = dt.date.today() + dt.timedelta(days=0 if dt.datetime.now().hour < 4 else 1)
    r = q("какое завтра число")
    ok(r and r.startswith("Завтра " + WD[tm.weekday()]) and f" {tm.day} " in r, f"«какое завтра число» — по часам: {r!r}")
    r = q("какой сегодня день недели")
    ok(r and r.startswith("Сегодня " + WD[dt.date.today().weekday()]), f"«какой сегодня день недели»: {r!r}")
    n = (dt.date(dt.date.today().year + 1, 1, 1) - dt.date.today()).days
    r = q("сколько дней до нового года")
    ok(r == f"Дней до Нового года: {n}.", f"«сколько дней до нового года» — {n}: {r!r}")

    pg.evaluate("D.alarmSet(JSON.stringify({ id: 'a1', title: 'Будильник', kind: 'alarm', at: (() => { const d = new Date(); d.setDate(d.getDate() + 1); d.setHours(7, 0, 0, 0); return +d; })() }))")
    pg.evaluate("D.alarmSet(JSON.stringify({ id: 'a2', title: 'Будильник', kind: 'alarm', at: (() => { const d = new Date(); d.setDate(d.getDate() + 1); d.setHours(8, 30, 0, 0); return +d; })() }))")
    r = q("выключи будильник на 8:30")
    ok([x[0] for x in al()] == ["a1"] and "снят" in (r or ""), f"два будильника — «на 8:30» снимает тот: {r!r} {al()}")
    r = q("Лира, отмени будильник")
    ok(not al() and "снят" in (r or ""), f"«отмени будильник» — снят: {r!r}")
    ok(q("отмени будильник") is None, "будильников нет — решает модель")
    pg.evaluate("for (const [id, h] of [['b1', 6], ['b2', 9]]) D.alarmSet(JSON.stringify({ id, title: 'Будильник', kind: 'alarm', at: Date.now() + h * 3600e3 }))")
    r = q("удали все будильники")
    ok(not al() and r == "Сняла будильники: 2.", f"«удали все будильники» — все: {r!r}")

    pg.evaluate("history.push({ role: 'user', content: 'как зовут кота Шрёдингера' }, { role: 'assistant', content: 'У кота Шрёдингера нет имени — он мысленный эксперимент.', who: 'lira' })")
    for t in ("повтори", "Лира, повтори", "что ты сказала?", "не расслышал", "скажи ещё раз"):
        r = q(t)
        ok(r == "У кота Шрёдингера нет имени — он мысленный эксперимент.", f"«{t}» — тот же ответ ещё раз, без модели: {r!r}")
    ok(q("повтори таблицу умножения") is None, "«повтори таблицу умножения» — вопрос модели")

    for t, want in (("сколько будет 17 умножить на 3", "17 умножить на 3 — будет 51."), ("сколько будет два плюс два", "2 плюс 2 — будет 4."),
                    ("посчитай 1200 разделить на 7", "1200 разделить на 7 — будет 171,4286."), ("15% от 2400", "15% от 2 400 — это 360."),
                    ("сколько будет 15 процентов от 2400", "15% от 2 400 — это 360.")):
        r = q(t)
        ok(r == want, f"«{t}» — калькулятором: {r!r}")
    ok(q("сколько стоит хлеб") is None and q("сколько лет Пушкину") is None, "«сколько стоит хлеб», «сколько лет Пушкину» — модели")

    n0 = pg.evaluate("notes().length")
    r = q("запиши купить молоко")
    ok(r == "Записала в заметки." and pg.evaluate("notes().slice(-1)[0].text") == "Купить молоко", f"«запиши купить молоко» — заметка, как на компьютере: {r!r}")
    sp = q("запиши потраченные 500 рублей")          # 1.1.53: трата — тем же разбором, что на компьютере (money.parse)
    ok(q("запиши меня к врачу") is None and q("запиши это") is None and sp is not None and sp.startswith("Записала расход 500"),
       f"«запиши меня к врачу», «запиши это» — не заметка (модели); «запиши потраченные 500 рублей» — трата, как на компьютере: {sp!r}")
    ok(pg.evaluate("notes().length") == n0 + 1, "лишних заметок нет")

    # радио: играет — «нет, другую», «хватит музыки»
    r = pg.evaluate("""async () => { const st = [{ name: 'Тест Рок' }, { name: 'Тест Поп' }]; let cur = st[0], on = true, nexts = 0, stops = 0;
      radio.on = () => on; radio.recent = () => true; radio.next = async () => { nexts++; cur = st[1]; return { ok: true, station: cur }; };
      radio.stop = () => { stops++; on = false; };
      const a = await quick('нет, другую'), b = await quick('не, давай другую'), c = await quick('хватит музыки');
      return [a && a.say, b && b.say, c && c.say, nexts, stops]; }""")
    ok(r[3] == 2 and r[0].startswith("Играет «") and r[4] == 1 and r[2] in ("Выключила радио.", "Выключил радио."),
       f"радио: «нет, другую» — другая станция; «хватит музыки» — выключить: {r}")

    # погода: следом «а завтра?», «а в Москве?»
    r = pg.evaluate("""async () => { const seen = [];
      window.dewiarWeb = async (k, u) => { seen.push(u); return { text: JSON.stringify(/geocoding/.test(u)
        ? { results: [{ name: /Moskv|%D0%9C%D0%BE%D1%81|Москв/.test(decodeURIComponent(u)) ? 'Москва' : 'Минск', latitude: 53.9, longitude: 27.5 }] }
        : { current: { temperature_2m: -3, apparent_temperature: -7, weather_code: 3, wind_speed_10m: 4 },
            daily: { time: ['a', 'b', 'c'], temperature_2m_min: [-5, -8, -9], temperature_2m_max: [-1, -2, -3], weather_code: [3, 71, 3], precipitation_probability_max: [10, 60, 5] } }) }; };
      const h = window.http; window.http = async (m, u, o) => { if (/open-meteo/.test(u)) throw new Error('нет'); return h(m, u, o); };
      try { const a = await quick('какая погода в Минске?'), b = await quick('а завтра?'), c = await quick('а в Москве?'), d = await quick('а завтра что?');
        return [a && a.say, b && b.say, c && c.say, d && d.say]; } finally { window.http = h; } }""")
    ok(r[0] and "Минск" in r[0], f"погода в Минске — числами: {r[0]!r}")
    ok(r[1] and r[1].startswith("Завтра") and "Минск" in r[1], f"«а завтра?» следом — прогноз на завтра там же: {r[1]!r}")
    ok(r[2] and "Москв" in r[2], f"«а в Москве?» следом — погода в Москве: {r[2]!r}")
    ok(r[3] and r[3].startswith("Завтра"), f"«а завтра что?» — тоже: {r[3]!r}")
    pg.evaluate("wxLast.at -= 300000")
    ok(q("а завтра?") is None, "через 5 минут «а завтра?» — уже не про погоду")
    b.close()
ok(not errs, f"без ошибок на странице: {errs[:3]}")
print("ALL OK" if not fails else f"FAILED: {len(fails)}")
sys.exit(1 if fails else 0)
