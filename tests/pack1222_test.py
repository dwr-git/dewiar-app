"""Пакет 22.12 — классы, а не фразы:
№1555 деньги: «рубль 90 копеек», «1р90к», «за рубль девяносто» (молча записывалось 90) — одна сумма на компьютере и телефоне;
№1544 телефон: «выполни на компьютере…» — первый шаг действием; «задача запущена на ПК» без start_task — правда вслух;
№1543 «в мой дневник» — папка «Дневник» заметок человека, а не дневник Лиры; №1548 «открой wink» снова — программой;
№1532 большой PDF — прочитанное до срока, а не «текста в нём нет»; №1533 «outputs» — в Лаборатории; №1541 пауза — не вечно
на облике; №1554 iPhone — верхняя строка; №1536 «руки» возвращаются одной кнопкой внутри приложения."""
import os, shutil, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
TESTS = Path(__file__).resolve().parent
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


def free():
    import socket
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


LLM = free()
tmp = Path(tempfile.mkdtemp())
www = tmp / "www"
shutil.copytree(ROOT / "android/assets/www", www)
shutil.copy(ROOT / "ui/assets/entities.js", www / "entities.js")
for f in ("i18n.data.js", "i18n.tx.js", "i18n.js"):
    shutil.copy(ROOT / "ui/assets" / f, www / f)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
mock = subprocess.Popen([sys.executable, str(TESTS / "mock_llm.py"), str(LLM)])
import atexit; atexit.register(mock.kill)
time.sleep(1)


def proxy(route):
    req = route.request
    if req.method == "OPTIONS":
        return route.fulfill(status=204, headers={"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*", "Access-Control-Allow-Methods": "*"})
    try:
        r = urllib.request.urlopen(urllib.request.Request(req.url, data=req.post_data_buffer, method=req.method,
                                                          headers={"Content-Type": "application/json"}), timeout=20)
        body, status, ctype = r.read(), r.status, r.headers.get("Content-Type", "application/json")
    except urllib.error.HTTPError as e:
        body, status, ctype = e.read(), e.code, "application/json"
    route.fulfill(status=status, body=body, headers={"Access-Control-Allow-Origin": "*", "Content-Type": ctype})




sys.path.insert(0, str(ROOT / "core"))
os.environ["DEWIAR_CONFIG_DIR"] = str(tmp / "cfg")
import json  # noqa: E402
import types  # noqa: E402
import money  # noqa: E402

# ---------- деньги: компьютер = телефон ----------
SUM = {"рубль 90 копеей купил пирожное": 1.9, "купил пирожное за рубль девяносто": 1.9, "купил пирожное за рубль 90": 1.9, "2р50к за кофе": 2.5,
       "купил хлеб за 1руб90коп": 1.9, "купил хлеб за 90 копеек": .9, "пирожное 1р90к": 1.9, "заплатил 5 рублей 5 копеек за проезд": 5.05,
       "купил хлеб за рубль": 1, "купил сок за сто двадцать рублей пятьдесят копеек": 120.5, "двадцать один рубль 90 копеек за обед": 21.9,
       "купил мыло за девяносто пять копеек": .95, "потратил 20 р на такси": 20, "купил кофе за 3 рубля": 3, "купил телевизор за 2 к": 2000,
       # ревью 1.2.9: тысячи с пробелом, слово после «рубль сорок», «коп», отдельное «к»
       "заплатил 1 000 р 50 коп": 1000.5, "заплатил 1 050 рублей 50 копеек за ремонт": 1050.5, "потратил 15 000 рублей 50 копеек": 15000.5,
       "купил хлеб за рубль сорок вчера": 1.4, "потратила рубль пятьдесят в магазине": 1.5, "запиши расход рубль девяносто хлеб": 1.9,
       "купил булку за 90 коп": .9, "заплатил тысячу двести рублей 50 копеек за ремонт": 1200.5, "купил хлеб за один рубль девяносто": 1.9,
       "потратил 15 рублей 2 к обеду": 15, "купил чай за 5 руб 2 к чаю": 5, "купил кофе за 20 рублей 15 минут назад": 20, "купил булки за 5 р 3 булки": 5,
       "рубль упал": None, "рубль 20 штук": None}
SAID = {"1 000 р 50 коп": 1000.5, "1р90к": 1.9, "1 р 90 к": 1.9, "1 руб. 90 коп.": 1.9, "рубль девяносто": 1.9, "девяносто копеек": .9, "двадцать рублей 5 копеек": 20.05}
js = ("const M=require(process.argv[1]);const a=JSON.parse(process.argv[2]);process.stdout.write(JSON.stringify({p:a.p.map(q=>{const r=M.parse(q,'BYN');return r?r.amount:null}),"
      "s:a.s.map(([q,n])=>M.grounded(n,q))}))")
ph = json.loads(subprocess.run(["node", "-e", js, str(ROOT / "android/assets/www/moneyparse.js"), json.dumps({"p": list(SUM), "s": list(SAID.items())}, ensure_ascii=False)],
                               capture_output=True, text=True, timeout=60).stdout)
for (q, n), j in zip(SUM.items(), ph["p"]):
    r = money.parse(q, "BYN")
    ok((r and r.get("amount")) == n and j == n, f"«{q}» → {n}: компьютер {r and r.get('amount')}, телефон {j}")
for (q, n), j in zip(SAID.items(), ph["s"]):
    ok(money.grounded(n, q) and j, f"«{q}» — человек назвал {n}")

# ---------- дневник человека ----------
import tools_notes as TN  # noqa: E402
from workspace import Workspace  # noqa: E402
MINE = ["Нужно записать в дневник, в мой дневник на это число.", "запиши в дневник: сегодня гулял", "запиши это в мой дневник", "Это в мой дневник, не в твой дневник.",
        "запиши это в заметках, папочка «Дневник»… запиши в папочку дневник", "сохрани в мой личный дневник"]
HERS = ["запиши в дневник Лиры, что мы подружились", "запиши себе в дневник, что день удался", "запиши в дневник твои мысли", "не записывай это в дневник",
        "что записано в моём дневнике?", "запиши это в свой дневник", "что у тебя в дневнике?", "спасибо, хороший был вечер", "запиши в твой дневник, что мы подружились"]
for q in MINE:
    ok(TN.my_diary_ask(q), f"дневник человека: «{q}»")
for q in HERS:
    ok(not TN.my_diary_ask(q), f"не дневник человека: «{q}»")
os.environ["DEWIAR_WORKSPACE"] = str(tmp / "ws")
ws = Workspace(None)
eng = types.SimpleNamespace(turn=types.SimpleNamespace(asked=MINE[0]))
r = TN.t_write_diary({"entry": "Гулял час."}, {"workspace": ws, "engine": eng})
f = list((tmp / "ws/Заметки/Дневник").glob("*.md"))
ok(len(f) == 1 and "Гулял час" in f[0].read_text(encoding="utf-8") and not list((tmp / "ws/Дневник").glob("*.md")), f"запись — в его папке: {r}")
TN.t_write_diary({"entry": "И поужинал."}, {"workspace": ws, "engine": eng})
ok(len(list((tmp / "ws/Заметки/Дневник").glob("*.md"))) == 1 and "И поужинал" in f[0].read_text(encoding="utf-8"), "второй раз за день — в ту же заметку")
eng.turn.asked = "спасибо, тёплый вечер"
TN.t_write_diary({"entry": "Хороший день."}, {"workspace": ws, "engine": eng})
ok(len(list((tmp / "ws/Дневник").glob("*.md"))) == 1, "сама после разговора — в свой дневник, как раньше")
ok(ws.save_note("Тест", "текст", "Дневник").startswith("Заметки/Дневник/"), "save_note в папку «Дневник» — туда, а не в корень")
ok(ws.save_note("Тест2", "текст", "Знания").startswith("Заметки/Тест2"), "главная папка без такой в заметках — в корень «Заметок», как раньше")

# ---------- открыть ещё раз ----------
from acts_quick import QuickMixin  # noqa: E402
import tools as T  # noqa: E402
opened, said = [], []


class E(QuickMixin):
    history = []

    def emit(self, *a, **k): pass

    def _say_quick(self, s, *a, **k): said.append(s)


T.t_open_url = lambda a, c: opened.append(a["url"])
e = E()
ok(not e._open_link_cmd("открой wink"), "ещё не открывали — к модели")
e._site_opened("https://wink.ru")
e.history = [{"role": "assistant", "content": "Открыл https://wink.ru в браузере."}, ]
for q in ("открой wink", "Открой Wink!", "еще раз", "открой ещё раз", "ты не открыл", "открой wink.ru", "открой сайт wink"):
    n = len(opened)
    ok(e._open_link_cmd(q) and len(opened) == n + 1 and opened[-1] == "https://wink.ru", f"«{q}» — открывает программа")
for q in ("открой калькулятор", "открой ТВ-каналы это раздел на сайте wink", "расскажи ещё раз", "открой окно"):
    n = len(opened)
    ok(not e._open_link_cmd(q) and len(opened) == n, f"«{q}» — не сюда")
for a in ("Записала трату.", "Открыла папку «Документы».", "Открытых задач нет.", "Не получилось открыть файл отчёт.docx."):
    e.history = [{"role": "assistant", "content": a}]
    ok(not e._open_link_cmd("ещё раз") and not e._open_link_cmd("ты не открыл"), f"«ещё раз» после «{a}» — не открывает сайт")
e._site_opened("https://a.example/one")
e.history = [{"role": "assistant", "content": "Вот ссылка: https://b.example/two"}]
ok(e._open_link_cmd("открой ссылку") and opened[-1] == "https://b.example/two", f"«открой ссылку» — новая ссылка из ответа: {opened[-1]}")
e._site_opened("https://youtube.com/watch?v=abc")
ok(e._open_link_cmd("открой youtube") and opened[-1] == "https://youtube.com", f"«открой youtube» — сайт, а не прошлый ролик: {opened[-1]}")

# ---------- большой PDF ----------
import pdftext  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402
pdf = tmp / "big.pdf"
c = canvas.Canvas(str(pdf))
for i in range(400):
    for y in range(60):
        c.drawString(40, 800 - y * 12, f"Article {i} line {y} of the code with some words to parse " * 2)
    c.showPage()
c.save()
try:
    full = pdftext.pages(pdf, timeout=2)
    ok(len(full) == 400, "без partial — либо целиком, либо ошибка")
except pdftext.PdfTextError as x:
    ok("не разобрался" in str(x), "указателю «Моих файлов» неполный текст не отдаём — ошибка, как раньше")
got = pdftext.pages(pdf, timeout=5, partial=True)
ok(got and "Article 0" in got[0], f"не успели целиком — отдаём прочитанное: {len(got)} страниц")
ok(len(got) == 400 or "прочитаны первые" in got[-1], "и честно: сколько страниц прочитано")
ok("PdfTextError" in (ROOT / "core/answer_direct.py").read_text(encoding="utf-8"), "совсем не вышло — причина, а не «текста в нём нет»")

# ---------- папка лаборатории, веб-версия ----------
import tools_pc as TP  # noqa: E402
(tmp / "ws/Лаборатория/outputs").mkdir(parents=True)
(tmp / "ws/Лаборатория/outputs/calc.html").write_text("x", encoding="utf-8")
went = []
TP.base.launch = lambda cmd, *a, **k: went.append(cmd[-1])
for q in ("outputs", "outputs/calc.html"):
    TP.t_open_path({"path": q}, {"workspace": ws})
ok(len(went) == 2 and all("Лаборатория" in str(x) for x in went), f"«outputs» — в Лаборатории: {went}")
ok('status-bar-style" content="black">' in (ROOT / "tools/build_web.sh").read_text(encoding="utf-8"), "iPhone: полоса состояния — отдельно от страницы")
ok("html.web #top { padding-top: calc(12px + env(safe-area-inset-top" in (ROOT / "android/assets/www/app.css").read_text(encoding="utf-8"), "iPhone: верхняя строка — ниже выреза")
orb = ("global.window={};global.document={createElement(){return{style:{}}},head:{appendChild(){}},getElementById(){return null}};require(process.argv[1]);const T=window.TaskOrb||global.TaskOrb,n=Date.now();"
       "const p=(s,h)=>!!T.pick([{id:1,status:s,updated:new Date(n-h*3600e3).toISOString()}]);process.stdout.write(JSON.stringify([p('paused',590),p('paused',.2),p('running',5)]))")
o = subprocess.run(["node", "-e", orb, str(ROOT / "ui/assets/taskorb.js")], capture_output=True, text=True, timeout=60)
ok(o.stdout == "[false,true,true]", f"на паузе больше часа — облик свободен: {o.stdout or o.stderr[-300:]}")

# ---------- телефон: поручение компьютеру ----------
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 393, "height": 820}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route(f"http://127.0.0.1:{LLM}/**", proxy)
        pg.route("https://**", lambda r: r.abort())
        pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(900)
        ev = lambda js, *a: pg.evaluate(js, *a)
        ev("() => { window.syncChan = () => ({}); S.sync.on = true; syncStatus.devices = [{ name: 'ПК', pc: true, seen: Date.now() / 1000 }]; }")
        for q in ("Лира, выполни на подключённом компьютере задачу: узнай имя компьютера", "сделай на моём компьютере отчёт по продажам", "поручи компьютеру собрать презентацию",
                  "найди на рабочем компьютере договор с Ивановым", "Выполни один реальный вызов start_task: title X"):
            ok(ev("q => actArea(q)", q) == "tasks", f"компьютеру: «{q[:50]}»")
        for q in ("какие задачи выполняются на компьютере?", "запиши: купить мышку для компьютера", "сделай громкость на компьютере тише музыку", "что ты умеешь на компьютере", "найди в интернете цены на ноутбук", "узнай цену на ноутбук",
                  "посчитай, сколько стоит кредит на ноутбук 3000 на 12 месяцев", "проверь погоду, я на компьютере сижу", "передай Маше, что я на компьютере",
                  "сделай картинку: кот сидит на ноутбуке", "проверь, что с задачей на компьютере", "поставь фильм на компьютере", "напомни завтра в 9 включить компьютер"):
            ok(ev("q => actArea(q)", q) != "tasks", f"не поручение: «{q}»")
        F = "([q, a, acts]) => lgTaskFalse(q, a, acts)"
        for a in ("Хозяин, задача LIRA-PC-009 запущена на ПК. Статус: передана на выполнение.", "Отправила задачу компьютеру.", "Поручение передано компьютеру."):
            ok(ev(F, ["выполни на компьютере проверку", a, []]) and not ev(F, ["выполни на компьютере проверку", a, [{"name": "start_task", "ok": True}]]), f"без start_task — неправда, с ним — правда: «{a[:40]}»")
        for a in ("Задача не запущена: компьютер спит.", "Могу передать это компьютеру.", "Хорошая задача, давай подумаем."):
            ok(not ev(F, ["выполни на компьютере проверку", a, []]), f"не утверждение: «{a}»")
        # ревью 1.2.9: правду не поправляем
        for q, a, acts in (("ну что там с задачей", "Задача уже выполняется, готово два шага.", []), ("мои задачи", "Две задачи: одна запущена, вторая на паузе.", []),
                           ("запиши задачу позвонить врачу", "Поставила задачу «Позвонить врачу» на завтра.", [{"name": "dela", "ok": True}]),
                           ("напиши Ивану", "Поручение Ивану отправлено.", [{"name": "close_send", "ok": True}]),
                           ("выполни на компьютере проверку", "Когда компьютер включится, задача будет запущена.", [])):
            ok(not ev(F, [q, a, acts]), f"правда — не поправляем: «{a[:45]}»")
        # весь ход: модель повторяет прошлую фразу без вызова — программа требует действие, и задача уходит
        ev(f"""() => {{ Object.assign(S.llm, {{ kind: "openai", base_url: "http://127.0.0.1:{LLM}/v1", model: "chat", name: "тест", cloud: true }}); saveS();
            window.say = () => {{}}; window.__sent = []; window.__n = 0; window.__forced = [];
            window.taskToPc = (t, g) => __sent.push([t, g]);
            window.llmStream = async (msgs, tools, onText, sig, o) => {{
              const sys = String((msgs[0] || {{}}).content || '');
              if (sys.startsWith('Проверка честности')) return {{ text: '{{"unbacked": []}}', calls: [] }};
              __n++; const names = (tools || []).map(t => t.function ? t.function.name : t.name); __forced.push(names.join(','));
              if (__n === 2) return {{ text: '', calls: [{{ id: 'c1', name: 'start_task', args: JSON.stringify({{ title: 'Проверка', goal: 'имя компьютера' }}) }}] }};
              const t = 'Задача запущена на ПК, результат будет в «Сделанное».'; if (onText) onText(t); return {{ text: t, calls: [] }}; }}; }}""")
        ev("t => { ask(t); }", "Выполни на подключённом компьютере задачу: узнай имя компьютера и версию Windows")
        for _ in range(60):
            pg.wait_for_timeout(250)
            if not ev("busy"):
                break
        ok(len(ev("__sent")) == 1, f"задача ушла компьютеру один раз: {ev('__sent')}")
        ok("start_task" in ev("__forced")[0] and "weather" not in ev("__forced")[0], f"первый шаг — только действия поручения: {ev('__forced')[:2]}")
        # «руки» вернуть одной кнопкой
        ev("""() => { S.handsOk = true; busy = false; showCard(''); D.handsState = () => 'none'; D.updateGet = (u, s) => { window.__upd = [u, s]; }; D.web = false;
              window.http = async () => ({ body: JSON.stringify({ android: { version: '9.0.0', apk: 'Dewiar-9.0.0.apk', hands_apk: 'Dewiar-9.0.0-hands.apk', hands_sha256: 'abc' } }) }); handsWatch(false); }""")
        ok(ev("!!document.querySelector('#hands-back')"), "стоит обычная, а руки работали — карточка «Вернуть»")
        ev("document.querySelector('#hands-back') && document.querySelector('#hands-back').click()"); pg.wait_for_timeout(1200)
        ok(str((ev("window.__upd") or [""])[0]).endswith("Dewiar-9.0.0-hands.apk") and ev("window.__upd")[1] == "abc", f"качает «с руками» внутри приложения: {ev('window.__upd')}")
        ok(not errs, f"без ошибок страницы: {errs[:2]}")
        b.close()
finally:
    mock.terminate()
    shutil.rmtree(tmp, ignore_errors=True)
print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
