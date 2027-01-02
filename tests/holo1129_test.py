"""«Лира показывает» (1.0.95, владелец 29.11: «сверхсовременно и круто, и реально полезно… и уместно»).
Пока Лира объясняет или рассказывает, портрет раскрывается в окно с образом из частиц (ui/assets/holo.js) — в виджете
компьютера и на телефоне. Проверяем: когда показывать (вопрос о предмете, погода, сказка, «покажи») и когда НЕТ
(команды, дела, вопросы о своём, «нарисуй» — это картинки); охват типичных вопросов «почему / как / что такое»;
на фразах экзамена (обычная жизнь с Лирой) образ почти не всплывает; подключение в виджете, на телефоне и в студии;
живой показ в виджете начинается и заканчивается сам."""
import json, os, re, subprocess, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


JS = r"""
global.window = global; global.document = { currentScript: null, createElement() { return {}; } }; global.navigator = {};
require(process.argv[1] + '/ui/assets/holo/lib.js'); require(process.argv[1] + '/ui/assets/holo.js'); Holo._index();
const cases = JSON.parse(require('fs').readFileSync(0, 'utf8')), out = {};
for (const [k, q, a] of cases) { const p = Holo.plan(q, a); out[k] = p ? { ids: p.scenes.map(s => s.one || s.els.map(e => e.id || '').join('+')), temps: p.scenes.map(s => (s.els.find(e => e.text) || {}).text || ''), mood: p.mood, kind: p.kind } : null; }
console.log(JSON.stringify(out));
"""


def plans(cases):
    r = subprocess.run(["node", "-e", JS, str(ROOT)], input=json.dumps(cases, ensure_ascii=False), capture_output=True, text=True, timeout=60)
    if r.returncode:
        print(r.stderr[-800:])
        return {}
    return json.loads(r.stdout)


A = "Это интересный вопрос, и вот короткий ответ на него."
P = plans([
    ["saturn", "Почему у Сатурна кольца?", "Кольца Сатурна — это лёд и камень."],
    ["whale", "Лира, покажи как выглядит кит", "Вот он — синий кит."],
    ["weather", "Какая погода завтра?", "Завтра облачно, днём до плюс трёх, к вечеру дождь."],
    ["tale", "Уго, расскажи сказку", "Жила-была лиса в густом лесу. Однажды она встретила зайца у реки. Ночью взошла луна."],
    ["photo", "Объясни, что такое фотосинтез", "Растение ловит свет. Дерево берёт энергию солнца и воду."],
    ["love", "Что такое любовь?", A], ["net", "Как работает интернет?", A], ["lungs", "Как работают лёгкие?", A],
    ["sky", "Почему небо голубое?", "Свет солнца рассеивается в воздухе."],
    # не показываем
    ["remind", "Напомни завтра купить хлеб", "Поставила напоминание на завтра — купить хлеб."],
    ["music", "Включи музыку", "Включила, играет радио."],
    ["rainrem", "Если завтра будет дождь — напомни взять зонт", "Хорошо, утром проверю погоду и напомню."],
    ["draw", "Нарисуй открытку маме на день рождения", "Готово — открытка с тортом и шарами."],
    ["mine", "Что я ел сегодня на завтрак?", "Вы записали яичницу и кофе."],
    ["myfile", "Где у меня лежат песни про море?", "В папке «Музыка», там три песни."],
    ["wait", "Подожди, как будет по-английски «вчера»?", "Yesterday — так будет «вчера»."],
    ["sum", "Сколько стоят три килограмма яблок по 120 рублей?", "Три килограмма — 360 рублей."],
    ["brief", "Расскажи утро", "Доброе утро! Сегодня три дела и встреча в полдень."],
    ["hi", "Как дела?", "Отлично! Чем помочь?"],
    ["blue", "Почему небо голубое?", "Потому что синий рассеивается сильнее."],
    # 1.0.96: погода — значки Fable и температура частицами; новости — значок к каждой фразе, беда — нейтральная газета
    ["w_temp", "Какая погода завтра?", "Завтра облачно, днём до плюс трёх, к вечеру дождь."],
    ["w_storm", "Будет ли гроза?", "После обеда гроза и сильный дождь, местами град."],
    ["w_night", "Какая погода?", "Днём пасмурно, ночью ясно, около 12 градусов."],
    ["news", "Расскажи новости", "Курс доллара вырос до 92 рублей. Нефть подешевела. Сборная выиграла матч. В аварии погибли двое."],
    # 02.01: «\b» рядом с русской буквой в JS не срабатывает — «банк», «ЦБ», «ИИ», «лес», «море», «река» не узнавались, а «спорт» узнавался как порт
    ["n_bank", "Расскажи новости", "Банки снизили ставки по вкладам."], ["n_cb", "Расскажи новости", "ЦБ сохранил ставку."], ["n_ai", "Расскажи новости", "В школах появится ИИ-помощник."],
    ["n_sport", "Расскажи новости", "Спортсмены выиграли чемпионат."], ["n_port", "Расскажи новости", "В порту разгрузили первое судно."], ["n_russ", "Расскажи новости", "Россияне стали чаще ездить на колёсах, колесу удивились."],
    ["t_forest", "Расскажи сказку", "Жила-была лиса. Пошла она в лес за грибами и ягодами."], ["t_sea", "Расскажи сказку", "Плыл кит по морю. Море было тёплое."], ["t_river", "Расскажи сказку", "Жил заяц. Пришёл он к реке."],
    ["t_soup", "Расскажи сказку", "Дед поймал в реке рыбу. Кот сидел у печки. Петух кричал на заборе."],
    ["t_wheel", "Расскажи сказку", "Жила-была лиса. Подошла она к колесу и к лестнице, чаще смотрела на луну."],
    ["radio", "Включи новости", "Включаю радио с новостями."],
])
g = lambda k: (P.get(k) or {}).get("ids") or []
ok(g("saturn") == ["saturn"] and P["saturn"]["mood"] == "cosmos", f"«Почему у Сатурна кольца?» — Сатурн в космосе ({P.get('saturn')})")
ok(g("whale") == ["whale"] and P["whale"]["mood"] == "ocean", f"«покажи, как выглядит кит» — кит в океане ({P.get('whale')})")
ok(len(g("weather")) == 2 and "overcast" in g("weather")[0] and "downpour" in g("weather")[1] and P["weather"]["mood"] == "sky",
   f"погода: сначала облака, потом дождь, небо ({P.get('weather')})")
ok(len(g("tale")) >= 3 and "fox" in g("tale")[0] and P["tale"]["mood"] == "dusk", f"сказка: сцена к каждой фразе, сумерки ({g('tale')})")
ok(any("tree" in x for x in g("photo")), f"объяснение: образы из фраз ответа — дерево, солнце ({g('photo')})")
ok(g("love") in (["heart"], ["rose"]), f"понятие без фигуры — к близкому образу: любовь → сердце или роза ({g('love')})")
ok(g("net") == ["internet"] and g("lungs") == ["lungs"], f"свои новые образы: интернет, лёгкие ({g('net')}, {g('lungs')})")
ok([x.split("+")[0] for x in g("w_temp")] == ["overcast", "downpour"] and (P.get("w_temp") or {}).get("temps", [""])[0] == "+3°",
   f"погода: пасмурно «+3°», потом дождь — температура частицами ({g('w_temp')}, {(P.get('w_temp') or {}).get('temps')})")
ok([x.split("+")[0] for x in g("w_storm")][:3] == ["thunderstorm", "downpour", "hail"], f"гроза, ливень, град — по порядку ({g('w_storm')})")
ok(any(x.startswith("cloudy_night") or x.startswith("clear_night") for x in g("w_night")), f"«ночью ясно» — ночной значок ({g('w_night')})")
ok([x.split("+")[0] for x in g("news")] == ["chart_up", "oil_barrel", "stadium", "newspaper"] and P["news"]["kind"] == "news", f"новости: курс вверх, нефть, матч, беда — газета ({g('news')})")
flat = lambda k: " ".join(g(k))   # noqa: E731
ok(g("n_bank")[:1] == ["bank"] and g("n_cb")[:1] == ["bank"] and g("n_ai")[0] in ("neuron", "brain", "galaxy", "chip", "data_stream", "bulb", "neuron_dish", "constellation", "gear", "brain_gyri") and g("n_port")[:1] == ["container_ship"], f"короткие слова узнаются: банк, ЦБ, ИИ, порт ({g('n_bank')}, {g('n_cb')}, {g('n_ai')}, {g('n_port')})")
ok(g("n_sport")[:1] == ["stadium"] and "chip" not in flat("n_russ") and "forest" not in flat("n_russ"), f"внутри чужого слова — нет: «спортсмены» не порт, «россияне» не ИИ, «колесу» не лес ({g('n_sport')}, {g('n_russ')})")
ok("river" in g("t_soup")[0] and "river" not in " ".join(g("t_soup")[1:]), f"река — только в своей фразе, а не фоном всего рассказа ({g('t_soup')})")
ok("forest" in flat("t_forest") and P["t_sea"]["mood"] == "ocean" and "sea" in flat("t_sea") and "river" in flat("t_river") and "forest" not in flat("t_wheel"), f"место действия: лес, море, река; «лестница», «колесу», «чаще» — не лес ({g('t_forest')}, {g('t_sea')}, {g('t_river')}, {g('t_wheel')})")
for k in ("radio", "remind", "music", "rainrem", "draw", "mine", "myfile", "wait", "sum", "brief", "hi", "blue"):
    ok(P.get(k) is None, f"не показываем: {k} ({P.get(k)})")

# охват: типичные вопросы любопытства (60 штук) — образ находится почти всегда
QS = ["Почему у Сатурна кольца?", "Как растёт дерево?", "Что такое чёрная дыра?", "Почему киты поют?", "Как устроено сердце человека?",
      "Почему вулкан извергается?", "Как летает самолёт?", "Сколько живут слоны?", "Где живут пингвины?", "Что такое ДНК?",
      "Как работают лёгкие?", "Почему идёт дождь?", "Как появляется радуга?", "Что такое атом?", "Почему Луна меняет форму?",
      "Как пчёлы делают мёд?", "Почему кошки мурлыкают?", "Как устроена ракета?", "Что такое вирус?", "Как работает мозг?",
      "Почему листья желтеют осенью?", "Как образуются снежинки?", "Что такое галактика?", "Как устроен глаз?", "Почему море солёное?",
      "Как работает интернет?", "Что такое электричество?", "Как работает двигатель автомобиля?", "Почему бывает гроза?", "Что такое землетрясение?",
      "Как устроена Солнечная система?", "Где жили динозавры?", "Как спят дельфины?", "Почему у жирафа длинная шея?", "Что такое пирамиды Египта?",
      "Как устроен компьютер?", "Как работает холодильник?", "Как растёт ребёнок?", "Что такое Марс?", "Как устроен вертолёт?",
      "Что такое кровь?", "Почему трава зелёная?", "Как растут грибы?", "Что такое кислород?", "Как работает магнит?",
      "Почему птицы улетают на юг?", "Что такое любовь?", "Как работает экономика?", "Что такое время?", "Что такое квантовый компьютер?",
      "Как устроена клетка?", "Что такое ипотека?", "Как работает Wi-Fi?", "Где находится Байкал?", "Что такое бактерия?",
      "Как устроен Юпитер?", "Почему бывает ураган?", "Что такое молекула?", "Как устроен зуб?", "Что такое идея?"]
P2 = plans([[str(i), q, A] for i, q in enumerate(QS)])
hit = sum(1 for v in P2.values() if v)
ok(hit >= 54, f"охват вопросов «почему / как / что такое»: {hit} из {len(QS)} (было 33 до своих образов и понятий)")

# фразы экзамена — обычная жизнь с Лирой: дела, команды, о своём. Образ — редкость, а не на каждый ответ
says = []
t = (ROOT / "data/exam/scenarios.json").read_text(encoding="utf-8")
says += [json.loads('"' + m + '"') for m in re.findall(r'"say": "((?:[^"\\]|\\.)*)"', t)]
P3 = plans([[str(i), q, q + " — вот ответ на это подробно."] for i, q in enumerate(says)])
shown = [says[int(k)] for k, v in P3.items() if v]
ok(len(says) > 150 and len(shown) <= 3, f"фразы экзамена: образ у {len(shown)} из {len(says)} ({shown[:3]})")

# библиотека и подключение
lib = (ROOT / "ui/assets/holo/lib.js").read_text(encoding="utf-8")
for i in ("saturn", "whale", "lungs", "internet", "wifi", "solar_system", "jupiter", "molecule", "thunderstorm", "clear_night", "chart_up", "kremlin", "earthquake"):
    ok(f'"id":"{i}"' in lib, f"в библиотеке есть «{i}»")
ok((ROOT / "ui/assets/holo/morph-core.js").exists(), "движок Morph рядом (грузится только когда есть что показать)")
holo = (ROOT / "ui/assets/holo.js").read_text(encoding="utf-8")
ok("loseContext" in holo and "prefers-reduced-motion" in holo and "hardwareConcurrency" in holo, "холст отдаёт видеокарту; слабое устройство и «меньше движения» — без показа")
ok(holo.count('"#') >= 63 and "lastSky" in holo and "skyblue" in holo and "obsidian" not in holo, "21 тёмное небо по цветовому кругу («Небо 1» — главное у погоды), без повтора подряд")
hud = (ROOT / "ui/hud.html").read_text(encoding="utf-8")
ok('<script src="assets/holo.js">' in hud and "holoStart(e.text)" in hud and 'core.on("heard", e => { holoQ' in hud, "виджет: показ после ответа, новый вопрос — стоп")
ok('"holo": True' in (ROOT / "core/settings.py").read_text(encoding="utf-8"), "по умолчанию включено (ui.holo)")
ok('data-k="ui.holo"' in (ROOT / "ui/settings.html").read_text(encoding="utf-8"), "студия → «Оформление» → «Образы из частиц»")
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok("holoAfter(text," in app and 'id="ap-holo"' in app and "liteState" in app[app.index("function holoAfter"):app.index("function holoAfter") + 300],
   "телефон: показ после ответа, переключатель, в лёгком режиме — нет")
ok('<script src="holo.js">' in (ROOT / "android/assets/www/index.html").read_text(encoding="utf-8"), "телефон: holo.js подключён")
asm = (ROOT / "android/tools/www_assemble.sh").read_text(encoding="utf-8")
ok("holo.js" in asm and "holo/lib.js" in asm and "morph-core.js" in asm, "сборка телефона и веба кладёт holo.js, движок и библиотеку")

# живой показ в виджете: начинается после ответа и сам заканчивается, портрет возвращается
try:
    from playwright.sync_api import sync_playwright
    CORE = r"""(() => { const ready = () => { if (!window.core) return setTimeout(ready, 5);
      core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; try { core.ws.close(); } catch (e) {} } core.connected = true;
      core.call = async () => ({}); setTimeout(() => { core.emit("hello", { settings: { ui: { skin: "snow" }, llm: { active: "m" }, features: {}, tts: { text_only: true } }, status: {},
        persona: "lira", personas: [{ id: "lira", name: "Лира", color: "#9BD4FF" }], reminders: [], state: "idle" }); }, 120); }; ready(); })();"""
    errs = []
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        pg = b.new_page(viewport={"width": 300, "height": 540}); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route(re.compile(r"^https?://"), lambda r: r.abort())
        pg.add_init_script("Object.defineProperty(navigator,'hardwareConcurrency',{get:()=>8}); window.HOLO_SOFT = 1"); pg.add_init_script(CORE)
        pg.goto((ROOT / "ui/hud.html").as_uri() + "?port=1&mode=card"); pg.wait_for_timeout(1200)
        pg.evaluate("() => { core.emit('heard', { text: 'Напомни завтра купить хлеб' }); core.emit('answer', { text: 'Поставила напоминание на завтра.', done: true }); }")
        pg.wait_for_timeout(1500)
        ok(not pg.evaluate("!!document.querySelector('.holo-host')"), "на команду — без показа")
        lo = pg.evaluate("""() => { const P = WebGLRenderingContext.prototype, P2 = window.WebGL2RenderingContext && WebGL2RenderingContext.prototype, was = P.getParameter, was2 = P2 && P2.getParameter, r = [];
          for (const n of [16, 12, 11, 8]) { const f = w => function (k) { return k === 34921 ? n : w.call(this, k); }; P.getParameter = f(was); if (P2) P2.getParameter = f(was2);
            const c = document.createElement('canvas'); c.style.cssText = 'width:90px;height:90px'; document.body.append(c);
            try { const s = new Morph.Stage(c, { count: 3000, hq: true }); s.show(HOLO_LIB.find(x => x.id === 'saturn').shape); s._draw(true); let on = 0; for (const k in s.buf) if (s.buf[k].l >= 0) on++; r.push([n, on, s.gl.getError()]); s.destroy(); }
            catch (e) { r.push([n, 99, String(e).slice(0, 80)]); } c.remove(); }
          P.getParameter = was; if (P2) P2.getParameter = was2; return r; }""")
        ok(all(x[1] <= x[0] and x[2] == 0 for x in lo), f"старые видеокарты и WebView: атрибутов не больше, чем они умеют {lo}")
        pg.evaluate("() => { core.emit('heard', { text: 'Почему у Сатурна кольца?' }); core.emit('answer', { text: 'Кольца Сатурна — это миллиарды кусочков льда и камня.', done: true }); }")
        pg.wait_for_timeout(3000)
        ok(pg.evaluate("!!document.querySelector('.holo-host.l-banner canvas')"), "на вопрос о Сатурне — экран во всю ширину с частицами")
        rr = pg.evaluate("() => getComputedStyle(document.querySelector('.holo-host')).borderRadius")
        ok(rr.split()[-1] in ("0px",) or rr.endswith(" 0px 0px"), f"скругление только сверху, низ прямой ({rr})")
        ok(pg.evaluate("document.getElementById('card').classList.contains('holo-on')"), "портрет спрятан, пока идёт показ")
        pg.wait_for_timeout(2000)
        lay = pg.evaluate("""() => { const q = id => document.getElementById(id).getBoundingClientRect(), h = document.querySelector('.holo-host').getBoundingClientRect();
          return { holoBottom: h.bottom, bubTop: q('bubble').top, bubBottom: q('bubble').bottom, capTop: document.getElementById('cap').classList.contains('show') ? q('cap').top : 1e9 }; }""")
        ok(lay["holoBottom"] <= (lay["bubTop"] + lay["bubBottom"]) / 2 + 2 and lay["bubBottom"] <= lay["capTop"] + 1,
           f"экран кончается на середине строки «Лира · Стоп», строка не налезает на ответ (владелец 29.11): {lay}")
        bl = pg.evaluate("() => { const L = holoLayout('banner'), b = document.getElementById('bubble'); return { h: L.box.h, w: L.box.w, cw: document.getElementById('card').clientWidth, pill: b.offsetTop + L.dy + b.offsetHeight / 2 }; }")
        ok(abs(bl["h"] - bl["pill"]) <= 3 and abs(bl["w"] - bl["cw"]) <= 2, f"вид «экран во всю ширину»: от края до края, «Лира · Стоп» — на его нижнем крае ({bl})")
        pg.wait_for_timeout(16000)
        ok(not pg.evaluate("!!document.querySelector('.holo-host')") and not pg.evaluate("document.getElementById('card').classList.contains('holo-on')"),
           "показ сам закончился (ответ без голоса прочитан), портрет вернулся")
        fg = pg.evaluate("""() => Object.keys(window.HOLO_FIGS || {}).map(id => { const q = HOLO_FIGS[id].make(20000); let m = 0, bad = 0;
          for (const v of q.to) { if (!isFinite(v)) bad++; m = Math.max(m, Math.abs(v)); } return [id, q.fig, q.to.length, bad, +m.toFixed(2), !!HOLO_LIB.find(x => x.id === id)]; })""")
        ok([f[0] for f in fg] == ["whale", "jellyfish", "butterfly"] and all(f[1] and f[2] == 60000 and not f[3] and .6 < f[4] < 2.2 and f[5] for f in fg),
           f"02.01: кит, медуза и бабочка — фигуры ручной работы: точек сколько просили, без дыр, в рамке, есть и в библиотеке {fg}")
        pg.evaluate("() => { core.emit('heard', { text: 'Почему у Сатурна кольца?' }); core.emit('answer', { text: 'Кольца Сатурна — это лёд и камень, много-много.', done: true }); }")
        pg.wait_for_timeout(2500)
        pg.evaluate("() => core.emit('heard', { text: 'Стоп, другое' })")
        pg.wait_for_timeout(900)
        ok(not pg.evaluate("!!document.querySelector('.holo-host')"), "новый вопрос — показ сразу уходит")
        b.close()
    ok(not errs, f"без ошибок страницы: {errs[:2]}")
except ImportError:
    print("(playwright нет — живой показ не проверен)")

print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
