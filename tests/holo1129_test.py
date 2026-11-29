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
for (const [k, q, a] of cases) { const p = Holo.plan(q, a); out[k] = p ? { ids: p.scenes.map(s => s.one || s.els.map(e => e.id).join('+')), mood: p.mood, kind: p.kind } : null; }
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
])
g = lambda k: (P.get(k) or {}).get("ids") or []
ok(g("saturn") == ["saturn"] and P["saturn"]["mood"] == "cosmos", f"«Почему у Сатурна кольца?» — Сатурн в космосе ({P.get('saturn')})")
ok(g("whale") == ["whale"] and P["whale"]["mood"] == "ocean", f"«покажи, как выглядит кит» — кит в океане ({P.get('whale')})")
ok(len(g("weather")) == 2 and "cloud" in g("weather")[0] and "rain" in g("weather")[1] and P["weather"]["mood"] == "sky",
   f"погода: сначала облака, потом дождь, небо ({P.get('weather')})")
ok(len(g("tale")) >= 3 and "fox" in g("tale")[0] and P["tale"]["mood"] == "dusk", f"сказка: сцена к каждой фразе, сумерки ({g('tale')})")
ok(any("tree" in x for x in g("photo")), f"объяснение: образы из фраз ответа — дерево, солнце ({g('photo')})")
ok(g("love") in (["heart"], ["rose"]), f"понятие без фигуры — к близкому образу: любовь → сердце или роза ({g('love')})")
ok(g("net") == ["internet"] and g("lungs") == ["lungs"], f"свои новые образы: интернет, лёгкие ({g('net')}, {g('lungs')})")
for k in ("remind", "music", "rainrem", "draw", "mine", "myfile", "wait", "sum", "brief", "hi", "blue"):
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
for i in ("saturn", "whale", "lungs", "internet", "wifi", "solar_system", "jupiter", "molecule"):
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
        pg.add_init_script("Object.defineProperty(navigator,'hardwareConcurrency',{get:()=>8})"); pg.add_init_script(CORE)
        pg.goto((ROOT / "ui/hud.html").as_uri() + "?port=1&mode=card"); pg.wait_for_timeout(1200)
        pg.evaluate("() => { core.emit('heard', { text: 'Напомни завтра купить хлеб' }); core.emit('answer', { text: 'Поставила напоминание на завтра.', done: true }); }")
        pg.wait_for_timeout(1500)
        ok(not pg.evaluate("!!document.querySelector('.holo-host')"), "на команду — без показа")
        pg.evaluate("() => { core.emit('heard', { text: 'Почему у Сатурна кольца?' }); core.emit('answer', { text: 'Кольца Сатурна — это миллиарды кусочков льда и камня.', done: true }); }")
        pg.wait_for_timeout(3000)
        ok(pg.evaluate("!!document.querySelector('.holo-host.l-portal canvas')"), "на вопрос о Сатурне — окно-портал с частицами")
        ok(pg.evaluate("document.getElementById('card').classList.contains('holo-on')"), "портрет спрятан, пока идёт показ")
        pg.wait_for_timeout(16000)
        ok(not pg.evaluate("!!document.querySelector('.holo-host')") and not pg.evaluate("document.getElementById('card').classList.contains('holo-on')"),
           "показ сам закончился (ответ без голоса прочитан), портрет вернулся")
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
