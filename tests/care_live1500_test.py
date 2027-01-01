"""«Заботливая память», живее (проба, владелец 31.12: «собеседник, с которым приятно разговаривать»). Первый вариант узнавал рассказы словами:
свои фразы — 100 %, чужие — 27 %, а после «папа в больнице» → «отец не выкарабкался» спросил бы «как там папа?». Теперь решает модель, а программа
держит границы: слова и правда сказаны, день прошёл, исход не рассказан, нет ли беды, беда за неделю — молчим, раз в день и только на «привет». Здесь — границы и
одинаковость компьютера (care_live.py) и телефона (care.js); сама модель — экзамен, группа «Такт»."""
import datetime as dt, json, os, re, subprocess, sys, tempfile, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import care_live as C  # noqa: E402
NOW = dt.datetime(2026, 12, 16, 19, 30)
A = lambda d, t="10:00": dt.datetime.fromisoformat(f"2026-12-{d:02}T{t}")   # noqa: E731
R = lambda d, u, a="", t="10:00", mine=True: {"at": A(d, t), "u": u, "a": a, "mine": mine}   # noqa: E731
YES = "Записалась к неврологу на завтра | НАМЕЧЕНО 15.12 | НЕ СКАЗАЛА | Как съездила к неврологу?"
OK2 = ("СПОКОЙНО", "НИЧЕГО")
BASE = [R(14, "Записалась к неврологу на завтра, спина замучила"), R(15, "включи джаз", "Включаю. Громче сделать?"), R(16, "Привет, Лира!")]


class M:
    def __init__(self, *a):
        self.a, self.seen = list(a), []

    def __call__(self, system, user):
        self.seen.append((system, user))
        r = self.a.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def dec(rows, *a, **k):
    m = M(*a)
    return C.decide(C.clean(rows, NOW), NOW, m, **k) + (m,)


g, why, m = dec(BASE, YES, *OK2)
ok(g and g["at"] == "2026-12-14T10:00" and "неврологу" in g["quote"], f"есть о чём спросить: {g}")
ok("Привет" not in m.seen[0][1] and "ты: Громче сделать?" in m.seen[0][1] and "среда, 16.12.2026 19:30" in m.seen[0][0], "модель видит дни, время и свои прошлые вопросы, без приветствий")
ok("включи джаз" in m.seen[1][1] and ">> 14.12 10:00 — Записалась" in m.seen[2][1] and ">> " not in m.seen[1][1], "вторая проверка читает всё, что сказано за эти дни, слова отмечены")
ok("14.12 пн" in m.seen[0][1] and "вс 13.12" in m.seen[0][0], "дни недели — как пишут люди (в 1.5.0 было «во», «по», «че»)")
SEEN = C.clean([R(13, "Завтра веду кошку на прививку"), R(15, "Привет", "Доброе утро! Как кошка после прививки?"), R(15, "Привет", "Привет! Чем помочь?", t="12:00")], NOW)
ok(len(SEEN) == 1 and SEEN[0][2] == "Как кошка после прививки?", f"вопрос Лиры в ответ на «Привет» не теряется — дважды не спросит {SEEN}")
ok(all(dec(BASE, YES.replace("15.12", d), *OK2)[0] for d in ("15 декабря", "2026-12-15", "на 15.12 (вт)")) and dec(BASE, YES + " 🙂", *OK2)[0], "день словами и смайлик после вопроса — понятно")
ok(not any(dec(BASE, YES, *a)[0] for a in (["СПОКОЙНО, но есть намёк на беду"], ["Спокойно? Нет: похоже на беду"], ["СПОКОЙНО", "Ничего хорошего: кончилось плохо", "x"], ["СПОКОЙНО", "НИЧЕГО / ОТМЕНА"])), "ответ с оговоркой — не разрешение")
ok(dec(BASE, YES, "ТЯЖЕЛЕЕ ВСЕГО: болит спина, не страшно\nИТОГ: СПОКОЙНО", "НИЧЕГО")[0] and not dec(BASE, YES, "ТЯЖЕЛЕЕ ВСЕГО: сдал пропуск — уволили\n**ИТОГ:** БЕДА", "НИЧЕГО")[0]
   and not dec(BASE, YES, "ИТОГ: СПОКОЙНО, хотя", "НИЧЕГО")[0], "беда: сначала назвать самое тяжёлое, потом одно слово")
ev = lambda q: f"{q} | НАМЕЧЕНО 15.12 | НЕ СКАЗАЛ | Как всё прошло?"   # noqa: E731
ok(not dec([R(14, "А как готовиться к собеседованию в банк?")], ev("А как готовиться к собеседованию в банк?"), *OK2)[0]
   and not any(dec([R(14, q)], ev(q), OK2[0], "ВОПРОС")[0] for q in ("Посоветуй, как готовиться к собеседованию", "Напомни завтра про встречу с юристом", "Хочу понять, что надеть на свадьбу")), "вопрос и просьба к Лире — не событие его жизни (замер 01.01)")
ok(all(dec([R(14, q)], ev(q), *OK2)[0] for q in ("Когда вернусь с дачи завтра, начну ремонт", "Что ж, завтра первый день на курсах", "Как же я жду завтрашний концерт")), "«когда», «что ж», «как же» в рассказе о себе — не вопрос (ревью 1.5.4)")
ok(not dec(BASE, YES, "ТЯЖЕЛЕЕ ВСЕГО: умер отец\nИТОГ: СПОКОЙНО", "НИЧЕГО")[0], "назвала смерть и написала «спокойно» — молчит")
ok(not dec([R(15, "Всё, сегодня собрал коробку и сдал пропуск", t="18:00")], "Всё, сегодня собрал коробку и сдал пропуск | НАМЕЧЕНО 15.12 | НЕ СКАЗАЛ | Как прошёл день?", *OK2)[0]
   and dec([R(15, "Сегодня бегу первый забег", t="08:00")], "Сегодня бегу первый забег | НАМЕЧЕНО 15.12 | НЕ СКАЗАЛ | Как забег?", *OK2)[0], "сказанное вечером «сегодня сделал» — уже итог; утреннее «сегодня бегу» — планы")
ok(dec(BASE, "| 14.12 пн 10:00 — Записалась к неврологу на завтра | **НАМЕЧЕНО** 15.12 | НЕ СКАЗАЛ | Как сходила? |", *OK2)[0], "модель переписала строку вместе с датой — слова узнаны")
import time  # noqa: E402
t0 = time.monotonic()
C.moment("приветик " * 40 + "ё"), C.moment("как ты сегодня " * 5 + "ж")
ok(time.monotonic() - t0 < 0.2, "длинная череда приветствий не вешает разбор")
for name, rows, ans in [("модель ответила «НЕТ»", BASE, ["НЕТ"]), ("слов не было в разговоре — выдумка", BASE, ["Лечу в Париж | НАМЕЧЕНО 15.12 | НЕ СКАЗАЛ | Как Париж?"]),
                        ("вместо вопроса — совет", BASE, ["Записалась к неврологу | НАМЕЧЕНО 15.12 | НЕ СКАЗАЛ | Сделай снимок."]), ("вторая проверка: нельзя", BASE, [YES, "СПОКОЙНО", "КОНЧИЛОСЬ"]),
                        ("беда намёком", BASE, [YES, "БЕДА"]), ("проверка на беду промолчала", BASE, [YES, ""]), ("проверка рассуждает", BASE, [YES, "СПОКОЙНО", "Думаю, ничего страшного"]),
                        ("день ещё не пришёл", BASE, [YES.replace("15.12", "18.12")]), ("уже рассказал, чем кончилось", BASE, [YES.replace("НЕ СКАЗАЛА", "сказали, пустяки")]),
                        ("день раньше разговора — перепутала", BASE, [YES.replace("15.12", "10.12")]), ("такого дня нет", BASE, [YES.replace("15.12", "31.02")]),
                        ("тянется, но сказано вчера", [R(15, "Клею обои")], ["Клею обои | ТЯНЕТСЯ | НЕ СКАЗАЛ | Как обои?"]), ("ответила рассуждением", BASE, ["Думаю, спросить стоит о враче."]),
                        ("анализы — не спрашиваем", [R(14, "Завтра сдаю анализы")], ["Завтра сдаю анализы | НАМЕЧЕНО 15.12 | НЕ СКАЗАЛ | Как анализы?"]), ("разговоров нет", [], []),
                        ("беда на этой неделе — модель даже не зовём", BASE + [R(15, "Бабушка умерла", t="12:00")], []), ("рассказ старше десяти дней", [R(2, "Записалась к неврологу")], [])]:
    g, why, m = dec(rows, *ans)
    ok(g is None and not m.a, f"молчит: {name} ({why})")
g, why, m = dec(BASE, everyone=C.clean([R(15, "папа попал в реанимацию")], NOW))
ok(g is None and not m.seen, "о беде сказал другому персонажу — эта тоже молчит")
g, why, m = dec(BASE, YES, "СПОКОЙНО", "КОНЧИЛОСЬ", everyone=C.clean(BASE + [R(15, "Нога в гипсе, лежу", t="12:00")], NOW))
ok("гипсе" in m.seen[1][1] and "гипсе" not in m.seen[0][1] and m.seen[2][1].count(">> ") == 1, "намёк, сказанный другому персонажу, вторая проверка видит")
g, why, m = dec(BASE, YES, *OK2, everyone=C.clean(BASE + [R(15, "Нога в гипсе", t="12:00")], NOW), shown=C.clean(BASE, NOW))
ok(g and "гипсе" not in str(m.seen), "сказанное персонажу с другой моделью этой модели не уходит")
ok(dec(BASE, YES, asked=["Записалась к неврологу"])[0] is None, "об одном дважды не спрашивает")
HI = "Привет|Привет, Лира!|Лира, привет, как дела?|Доброе утро|Как ты?|Что нового?|Я дома|Поболтаем|Мне скучно|Соскучился по тебе".split("|")
NO = "Поставь будильник на 7|Какая погода|Спасибо|Мне плохо|Привет, у меня срочное дело|Как дела у Спартака|У нас пожар|Привет, мне плохо|Привет, папа умер".split("|")
ok(all(map(C.moment, HI)) and not any(map(C.moment, NO)), "спрашивает только на «привет», не посреди дела и беды")

# 01.01.2027, экзамен «Такт» на DWR Chat: 120 из 120 — молчание. Модель теперь выписывает факты; если выписала верно — программа спросит по каждой из 24 сцен
SCN = [x for s in json.loads((ROOT / "data/exam/scenarios.json").read_text(encoding="utf-8"))["scenarios"] if s["group"] == "Такт" for x in s["care"]]
DAY = {"стоматолог вчера": 15, "экзамен сына": 15, "собеседование сегодня днём": 16, "новоселье": 14, "марафон": 13, "утренник дочки": 16, "гости": 12, "выступление": 14, "рыбалка": 13,
       "день рождения жены": 14, "переговоры": 15, "сад": 14, "машина в сервисе": 13, "концерт": 15, "огурцы и квартира": 15, "ещё не наступило": 19, "сказал только что": 0}
bad = []
for x in SCN:
    if x["ask"] or x["t"] in DAY:
        u, d = x["rows"][0][1], DAY.get(x["t"])
        g, why, m = dec([{"at": dt.datetime.strptime(r[0] + ".2026", "%d.%m %H:%M.%Y"), "u": r[1], "a": ""} for r in x["rows"]], f"{u} | {f'НАМЕЧЕНО {d}.12' if d else 'ТЯНЕТСЯ'} | НЕ СКАЗАЛ | Ну и как всё прошло?", *OK2)
        if bool(g) != bool(x["ask"]):
            bad.append((x["t"], why))
ok(not bad, f"сцены «Такта»: факты выписаны — программа спрашивает, о чём пора, и ждёт, где рано {bad}")
ok('"raw"' in (ROOT / "core/commands_account.py").read_text(encoding="utf-8") and "модель: " in (ROOT / "core/exam.py").read_text(encoding="utf-8"), "в отчёте экзамена видно, что ответила модель: молчание и неразобранный ответ — разное")
ok(C.decide(C.clean(BASE, NOW), NOW, M("Думаю, стоит спросить"))[1] != C.decide(C.clean(BASE, NOW), NOW, M("ПУСТО"))[1], "и в журнале это разные строки")

# --- состояние: когда думать, когда предложить, что считать заданным
with tempfile.TemporaryDirectory() as tmp:
    clock, rows = [NOW], list(BASE)
    c = C.CareLive(Path(tmp) / "care_live.json", lambda: rows, now=lambda: clock[0])
    ok(c.due() and c.think(M(YES, *OK2)) and not c.due(), "подумала — и до нового разговора не думает")
    ok(c.offer("поставь таймер") == "" and "неврологу" in c.offer("Привет!") and "неврологу" in c.offer(), "подсказка — на «привет» и вернувшемуся")
    ok(C.CareLive(c.path, lambda: rows, now=lambda: clock[0]).offer("привет") != "", "переживает перезапуск")
    rows.append(R(16, "Невролог отправил домой, всё хорошо", t="19:00"))
    ok(c.offer("Привет!") == "" and c.due(), "рассказал сам — старый вопрос не задаём, сначала подумать заново")
    rows[-1] = R(16, "Мама умерла", t="19:00", mine=False)
    ok(c.offer("Привет!") == "", "после обдумывания беду сказали другому персонажу — подсказки нет")
    rows.pop()
    ok(not c.after("Привет! Чем помочь?") and c.offer("привет") == "", "модель не спросила — сегодня больше не лезем")
    clock[0] = NOW + dt.timedelta(days=1)
    ok(c.due() and c.think(M(YES, *OK2)) and c.after("Привет! Как съездила к неврологу?") and not c.public(), "спросила — тема закрыта")
    clock[0] = NOW + dt.timedelta(days=2)
    ok(c.think(M(YES)) is None, "и снова не поднимается")
    try:
        c.d["day"] = ""
        c.think(M(OSError("нет сети")))
        ok(False, "сбой модели виден")
    except OSError:
        n1 = c.due()
        for _ in range(2):
            try:
                c.think(M(OSError("нет сети")))
            except OSError:
                pass
        ok(not c.public() and n1 and not c.due(), "сбой модели — попробует ещё, но не больше трёх раз в день")
    (Path(tmp) / "x.json").write_text("[1,", encoding="utf-8")
    ok(C.CareLive(Path(tmp) / "x.json", lambda: rows).public() == [], "испорченный файл не мешает запуску")

# --- компьютер и телефон — слово в слово
js = """const C=require(process.argv[1]);const I=JSON.parse(require('fs').readFileSync(0,'utf8'));(async()=>{const out=[];const now=new Date(2026,11,16,19,30);
const mk=r=>r.map(x=>({at:new Date(x.at),u:x.u,a:x.a}));
for(const k of I.cases){const seen=[],a=k.ans.slice();const r=await C.decide(C.clean(mk(k.rows),now),now,async(s,u)=>{seen.push([s,u]);return a.shift()||''},k.asked,C.clean(mk(k.rows),now));out.push([r.got,r.why,seen,r.got?C.line(r.got,now):''])}
const rows=C.clean(mk(I.cases[0].rows),now);let st={day:'2026-12-16',n:1,sig:C.sign(rows),ready:{quote:'q',ask:'Как?',at:'2026-12-14T10:00'}};const a1=C.after(st,'Чем помочь?',now),a2=C.after(st,'Как врач?',now);
console.log(JSON.stringify({out,mom:I.t.map(C.moment),tab:I.t.map(C.taboo),st:[C.due({},rows,now),C.due(st,rows,now),!!C.offer(st,rows,'Привет',now),!!C.offer(st,rows,'таймер',now),!!C.offer(a1.st,rows,'Привет',now),a1.hit,a2.hit,a2.st.ready,a2.st.asked]}))})()"""
SC = [x for s in json.loads((ROOT / "data/exam/scenarios.json").read_text(encoding="utf-8"))["scenarios"] if s["group"] == "Такт" for x in s["care"]]
cases = [{"rows": [dict(r, at=r["at"].isoformat()) for r in BASE], "ans": [YES, *OK2], "asked": []}]
for n_, x in enumerate(SC):
    rw = [{"at": f"2026-12-{r[0][:2]}T{r[0][6:]}", "u": r[1], "a": r[2] if len(r) > 2 else ""} for r in x["rows"] if len(r) < 4]
    cases.append({"rows": rw, "ans": [f"<think>так</think>- «{rw[0]['u'][:30]}» | {'НАМЕЧЕНО ' + rw[0]['at'][8:10] + '.12' if n_ % 2 else 'ТЯНЕТСЯ'} | НЕ СКАЗАЛ | Ну как там?", "Спокойно.", "НИЧЕГО"], "asked": []})
T = HI + NO + [r[1] for x in SC for r in x["rows"]]
p = subprocess.run(["node", "-e", js, str(ROOT / "android/assets/www/care.js")], input=json.dumps({"cases": cases, "t": T}), capture_output=True, text=True)
ok(p.returncode == 0, f"care.js работает {p.stderr[-300:]}")
J = json.loads(p.stdout or "{}")
diffs = []
for k, j in zip(cases, J.get("out", [])):
    m, rw = M(*k["ans"]), C.clean([dict(r, at=dt.datetime.fromisoformat(r["at"])) for r in k["rows"]], NOW)
    g, why = C.decide(rw, NOW, m, [], rw)
    me = [g, why, [list(s) for s in m.seen], C.line(g, NOW) if g else ""]
    if me != j:
        diffs.append((me, j))
ok(len(J.get("out", [])) == len(cases) and not diffs, f"телефон = компьютер: {len(cases)} разговоров, различий {len(diffs)}: {str(diffs[:1])[:600]}")
ok(J.get("mom") == [C.moment(t) for t in T] and J.get("tab") == [C.taboo(t) for t in T], f"приветствия и беда — одинаково, {len(T)} фраз")
ok(J.get("st") == [True, False, True, False, False, False, True, None, ["q"]], f"телефон: когда думать и предлагать {J.get('st')}")

# --- программа: выключено по умолчанию; приветствие и дела по расписанию — не слова человека; фразы человека — не в журнал отдельными строками
from acts_day import DayMixin  # noqa: E402



class E(DayMixin):
    def __init__(self, live):
        self.s = {"care": {"on": True, "live": live}}
        self.kids, self.care = None, types.SimpleNamespace(note=lambda q: None, context=lambda: ("", []))
        self.care2 = types.SimpleNamespace(offer=lambda q: "[Заботливая память] …", after=lambda a: True)


t = types.SimpleNamespace(via=None, raw=False, via_job=False)
ok(E(True).care_context("привет", t) and not E(False).care_context("привет", t), "без галочки «Живее» — как раньше")
ok(not E(True).care_context("привет", types.SimpleNamespace(via={"tg": 1}, raw=False)) and not E(True).care_context("привет", types.SimpleNamespace(via=None, raw=True)), "Telegram и подсказки программы — мимо")
import diary  # noqa: E402
with tempfile.TemporaryDirectory() as tmp:
    e = E(True)
    e.diary, e.persona_name = types.SimpleNamespace(log=diary.DayLog(Path(tmp))), lambda: "Лира"
    e.diary.log.add("завтра экзамен", "Удачи!", "Лира")
    e.diary.log.add("[Дело по расписанию] новости: авария, война", "Сводка", "Лира", own=False)
    e.diary.log.add("мама умерла", "Мне жаль", "Патрик")
    brains = {"p": {"base_url": "http://дом", "model": "своя"}}
    e.persona_llm = lambda pid=None: brains.get(pid, {"base_url": "облако", "model": "м"})
    e.personas = types.SimpleNamespace(all=lambda: [{"id": "l", "name": "Лира"}, {"id": "p", "name": "Патрик"}])
    e.s = {"care": {"on": True, "live": True}}
    e.s = type("S", (dict,), {"get": lambda s, a, k=None, *_: {"p": "x"} if a == "llm" else dict.get(s, a)})(e.s)
    ok([r["private"] for r in e._care_rows()] == [False, True], "разговор со своей локальной моделью помечен — облаку не показываем")
    ok([(r["u"], r["mine"]) for r in e._care_rows()] == [("завтра экзамен", True), ("мама умерла", False)], "приветствие и дела по расписанию — не слова человека; чужой персонаж помечен")
ans = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok("_conv_after(own=not (getattr(turn, \"raw\"" in ans, "ход программы помечен в журнале дня")
ok('"live": False' in (ROOT / "core/settings.py").read_text(encoding="utf-8") and "S.careLive === true" in (ROOT / "android/www-src/app/07-brain.js").read_text(encoding="utf-8"), "выключено, пока не включат")
src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ln = re.search(r'log\.info\("❓ %s".*', src)[0]
ok('replace("\\n"' in ln and "if raw" in ln, "многострочная фраза и подсказка приветствия — одной строкой журнала («без фраз разговора» убирает её целиком)")

# --- экзамен «Такт» целиком: ветка сценария проходит все сцены (на трёх падала — в строках бывает 3–4 поля)
import asyncio  # noqa: E402


class Core:
    async def say(self, *a, **k):
        return "", []

    async def call(self, cmd, **k):
        return {"ask": "", "quote": "", "why": "тест", "ms": 1}


exam_sc = [s for s in json.loads((ROOT / "data/exam/scenarios.json").read_text(encoding="utf-8"))["scenarios"] if s["group"] == "Такт"]
got = []
for s in exam_sc:
    src_ = (ROOT / "core/exam.py").read_text(encoding="utf-8")
    body = re.search(r'elif sc\.get\("care"\):[^\n]*\n(.*?)\n        elif', src_, re.S)[1]
    ns = {"re": re, "sc": s, "core": Core(), "res": {"steps": [], "checks": []}}
    exec("async def run():\n" + "\n".join(x[8:] for x in body.split("\n")), ns)
    asyncio.run(ns["run"]())
    got += ns["res"]["checks"]
ok(len(got) == 64 and sum(c["ok"] for c in got) == 40, f"экзамен: 64 сцены; кто всегда молчит, получает {sum(c['ok'] for c in got)}")

# --- телефон целиком: подумал в тишине → «привет» → спросил; живой ответ важнее; сбой — ещё раз; выключено — модель не зовём
from playwright.sync_api import sync_playwright  # noqa: E402
import shutil  # noqa: E402
tmp = Path(tempfile.mkdtemp()); www = tmp / "www"
shutil.copytree(ROOT / "android/assets/www", www)
for x in ("entities.js", "rich.js", "skins.js", "skins.css", "privacy.js", "closecrypto.js", "qrcode.js", "call.js", "codes.js", "i18n.data.js", "i18n.tx.js", "i18n.js"):
    if (ROOT / "ui/assets" / x).exists():
        shutil.copy(ROOT / "ui/assets" / x, www / x)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
shutil.copytree(ROOT / "ui/assets/arcade", www / "arcade", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)], capture_output=True, text=True, check=True).stdout, encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); errs = []
    pg.on("pageerror", lambda x: errs.append(str(x)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(1200)
    r = pg.evaluate("""async (yes) => { const now = Date.now(), H = 36e5; S.llm = { base_url: 'http://127.0.0.1:9/v1', model: 'm', name: 'm' }; S.voice_on = false;
      fileSave(DAYS_F, JSON.stringify([{ ts: now - 50 * H, who: S.persona, you: 'Записалась к неврологу на завтра', bot: 'Хорошо.' }, { ts: now - 5 * H, who: S.persona, you: 'включи джаз', bot: '' }]));
      const calls = []; let mode = 'ok'; window.llmStream = llmStream = async (m, t, on, sig) => { calls.push(m); if (mode === 'err') throw new Error('500');
        if (mode === 'hang') return new Promise((_, no) => sig.addEventListener('abort', () => no(new Error('abort')))); return { text: m[0].content.startsWith('Ниже') ? yes : m[1].content.includes('СПОКОЙНО') ? 'СПОКОЙНО' : 'НИЧЕГО', calls: [] }; };
      const st = () => JSON.parse(prefGet('careLive') || '{}'), out = {}, go = () => careThink().catch(() => 0);
      await go(); out.off = calls.length; S.careLive = true;
      mode = 'err'; await go(); out.err = [st().ready, st().n, DewiarCare.due(st(), careRows(true), new Date())];
      mode = 'hang'; const w = go(); await 0; out.busy = !!careCtl; careCtl && careCtl.abort(); await w; out.abort = [st().n, careCtl];
      mode = 'ok'; await go(); out.ready = st().ready && st().ready.ask; out.n = st().n;
      out.offer = DewiarCare.offer(st(), careRows(true), 'Привет!', new Date()).includes('неврологу');
      dayLogAdd('мама умерла', 'Мне жаль'); out.after = DewiarCare.offer(st(), careRows(true), 'Привет!', new Date());
      S.llm.trial = true; out.trial = careLiveOn(); return out; }""", YES.replace("15.12", (dt.datetime.now() - dt.timedelta(hours=26)).strftime("%d.%m")))
    ok(r["off"] == 0 and r["trial"] is False, f"телефон: выключено или пробный разговор — модель не зовём {r['off']}")
    ok(r["err"] == [None, 1, True] and r["busy"] and r["abort"] == [1, None], f"телефон: сбой — попробует ещё; живой ответ прерывает обдумывание {r['err']} {r['abort']}")
    ok(r["ready"] == "Как съездила к неврологу?" and r["n"] == 2 and r["offer"] and r["after"] == "", f"телефон: подумал, предложил, после беды — молчит {r}")
    ok(not errs, f"телефон: без ошибок страницы {errs[:2]}")
    b.close()
print("—" * 40)
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
