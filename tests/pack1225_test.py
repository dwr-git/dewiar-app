"""Пакет 25.12 (1.2.24). №1583: дневник за вчера («в 8:00 был урок… запиши в папочку „Мой дневник“») — три отказа «это дело со временем».
№1581: россиянин в Стамбуле — «428 рублей» записано как 428 TRY, выбрать валюту на телефоне негде. №1579: «какой прочитать?» — имя
файла, вставленное из ответа Лиры, не считалось выбором, а PDF на рабочем столе модель читала скриптами."""
import json, os, shutil, subprocess, sys, tempfile, time, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
tmp = Path(tempfile.mkdtemp()); home = tmp / "home"
os.environ.update(DEWIAR_CONFIG_DIR=str(tmp / "c"), DEWIAR_STATE_DIR=str(tmp / "s"), DEWIAR_WORKSPACE=str(home / "Documents/Dewiar"), HOME=str(home), USERPROFILE=str(home))
for d in ("Documents/Dewiar", "Desktop", "Downloads", ".ssh"):
    (home / d).mkdir(parents=True, exist_ok=True)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


# ---------------- дневник и дела ----------------
from quality_answer import appt_ask  # noqa: E402
DIARY = ["Итак вчера 24-го, в четверг, 8:00 утра был урок, потом мама готовила. И так запиши это в папочку мой дневник", "Запиши в дневник: сегодня в 9:00 занятие отменили",
         "Запиши, что вчера в 15:00 был массаж", "Запиши: 23 декабря ходил на тренировку в 18:00", "Запиши в папку Здоровье: приём у врача 12 декабря", "Запиши в журнал: созвон в 10:30 прошёл хорошо"]
PLAN = ["Запиши тренировку на вторник в 18, вчера пропустил", "Запиши: был у стоматолога, в среду в 15 снова приём", "Запиши: завтра в 10 экзамен, взять дневник",
        "Запиши: в пятницу в 9 сдать журнал", "Запиши: встреча прошла хорошо, следующая встреча в пятницу в 12", "Запиши встречу с Ирой на вторник в 12", "Завтра в 13 у меня массаж, запиши", "Запиши меня на завтра в 15 к стоматологу", "Запиши созвон в 10:30 с Петей", "запиши: в пятницу в 18:00 тренировка",
        "Вчера забыл — запиши на завтра в 9 позвонить врачу", "Запиши встречу с Ирой на вторник, она была не против"]
for t in DIARY:
    ok(not appt_ask(t), f"запись, а не дело впереди: «{t[:60]}»")
for t in PLAN:
    ok(appt_ask(t), f"дело впереди: «{t[:60]}»")
src = (ROOT / "core/engine_tools.py").read_text(encoding="utf-8")
ok('not getattr(turn, "appt_told", False)' in src, "второй раз за ход в «Дела» не отправляем — заметка записывается")

# ---------------- валюта ----------------
import money as M  # noqa: E402
p = lambda t, d: (M.parse(t, d) or {}).get("currency")  # noqa: E731
ok(p("купил кофе за 8 рублей", "UAH") == "UAH", "Украина: «рублями» по привычке зовут гривны — основная")
for d in ("TRY", "GEL", "EUR", "KZT"):
    ok(p("обед сегодня 428 рублей", d) == "RUB" and p("купил хлеб за 259 руб", d) == "RUB", f"основная {d}, сказано «рублей» — рубли")
    ok(p("купил хлеб за 259", d) == d and p("купил кофе за 5 долларов", d) == "USD", f"основная {d}: без валюты — она, доллары — доллары")
import datetime as dt  # noqa: E402
for t, dd in (("обед сегодня 428 рублей", 0), ("сегодня, такси 300 рублей", 0)):
    r = M.parse(t, "RUB") or {}; ok(r.get("amount") and r["date"] == (dt.date.today() - dt.timedelta(days=dd)).isoformat(), f"«{t}» — записано без модели: {r}")
ok(not M.parse("сегодня курс 90 рублей", "RUB") and not M.parse("вчера машина 5000 рублей", "RUB"), "курс и цена — не трата")
ok(p("купил хлеб за 5 рублей", "BYN") == "BYN" and p("купил хлеб за 5 рублей", "RUB") == "RUB", "Беларусь и Россия — как раньше")
CMD = {"Валюта по умолчанию рубли": "RUB", "Я же сказал что валюта всегда рубли": "RUB", "веди траты всегда в долларах": "USD", "сделай основную валюту евро": "EUR",
       "поменяй валюту по умолчанию на белорусские рубли": "BYN", "смени валюту на рубли": "RUB", "веди траты в рублях": "RUB", "пусть будет валюта рубли": "RUB", "переключи валюту на рубли": "RUB", "сделай основной валютой доллары": "USD", "валюта в рублях": "RUB",
       "Почему try опять, валюта рубли": "", "какая валюта по умолчанию?": "", "курс валюты теперь какой": "", "поменяй валюту у последней записи на рубли": "", "считай до десяти": ""}
# рецензия 1.2.24: слова те же, просьба другая
CMD.update(dict.fromkeys(["валюта по умолчанию не доллары, а рубли", "не веди траты в долларах, теперь только в рублях", "напомни поменять валюту на доллары, всегда забываю",
                          "какую валюту теперь брать в Турцию, доллары или евро", "расскажи про основные валюты: доллар, евро", "можно ли теперь поменять валюту евро на рубли",
                          "теперь переведи валюту из долларов в рубли", "веди себя всегда как настоящий доллар", "ребёнок теперь считает рубли"], ""))
for t, w in CMD.items():
    ok(M.currency_cmd(t) == w, f"«{t}» → {w or 'не настройка'}: {M.currency_cmd(t)!r}")
ok(M.currency_cmd("валюта по умолчанию рубли", "BYN") == "BYN", "чьи рубли — по дому человека")
ok(M.currency_near("Обед 428 рублей и такси 5 долларов", 428, "TRY") == "RUB" and M.currency_near("Обед 428 рублей и такси 5 долларов", 5, "TRY") == "USD"
   and M.currency_near("1 200 ₽ за обед", 1200, "TRY") == "RUB" and not M.currency_near("кофе 5", 5, "TRY") and M.currency_near("12 ₽ на транспорт", 12, "BYN") == "BYN" and M.currency_near("12 российских рублей", 12, "BYN") == "RUB", "валюта — та, что названа у этой суммы")
for hm, want in (("BYN", "BYN"), ("UAH", "UAH"), ("RUB", "RUB")):
    M.RUB_HOME[0] = hm; ok(p("обед сегодня 428 рублей", "USD") == want, f"дом {hm}, выбраны доллары: «рубли» — {want}: {p('обед сегодня 428 рублей', 'USD')}")
M.RUB_HOME[0] = "RUB"
import tools_money as TM  # noqa: E402
box = tmp / "money.json"; mm = M.Money(box); mm.currency_fn = lambda: "TRY"
for ask, args, want in (("Обед в кафе вышел 428 рублей, отметь", {"amount": 428, "currency": "TRY"}, "RUB"), ("Обед 430 рублей и такси 5 долларов", {"amount": 430}, "RUB"),
                        ("Обед вышел двести рублей", {"amount": 200, "currency": "TRY"}, "RUB"), ("Обед вышел 2 тысячи рублей", {"amount": 2000, "currency": "TRY"}, "RUB"),
                        ("кофе 77 лир", {"amount": 77, "currency": "TRY"}, "TRY"), ("такси 90", {"amount": 90}, "TRY")):
    TM.t_money_add(dict({"kind": "expense", "note": "x"}, **args), {"money": mm, "turn_text": lambda a=ask: a, "engine": None})
    ok(mm.items[-1]["currency"] == want, f"модель назвала {args.get('currency')}, сказано «{ask}» → {want}: {mm.items[-1]['currency']}")

# рецензия 1.2.24: быстрый разбор заметок не пишет будущее дело молча
import capture as CP  # noqa: E402
for t in ("Запиши тренировку на вторник в 18, вчера пропустил", "Запиши: был у стоматолога, в среду в 15 снова приём", "Запиши: встреча прошла хорошо, следующая встреча в пятницу в 12",
          "Запиши созвон на вторник в 12, встретились сегодня с Петей", "Запиши: завтра в 10 экзамен, взять дневник", "Запиши: завтра в 12 забрать папку, в папке договор",
          "Запиши встречу с Ирой на вторник, она была не против"):
    ok(not CP.parse(t) and appt_ask(t), f"дело впереди — не заметка молча: «{t}» {CP.parse(t)}")

# ---------------- файл вне папки ассистента ----------------
import tools_docs as TD  # noqa: E402
from tools_base import ToolError  # noqa: E402
from workspace import Workspace  # noqa: E402
ws = Workspace(None); TD._ws = lambda ctx: ws
body = "\n".join(f"{i:04d} операция по карте, {i} рублей" for i in range(900))
(home / "Desktop/Выписка по счёту (1).txt").write_text(body, encoding="utf-8"); (home / "Desktop/заметка.docx").write_bytes(b"x"); (home / ".ssh/key.txt").write_text("секрет"); (tmp / "чужое.txt").write_text("чужое")
priv = {"files": "all"}
ctx = {"engine": types.SimpleNamespace(s=types.SimpleNamespace(get=lambda *k: priv), _att_read={}, workspace=ws)}


def rd(path, **k):
    try:
        return TD.t_read_file(dict(path=path, **k), ctx)
    except ToolError as e:
        return f"ОШИБКА {e}"


r = rd(str(home / "Desktop/Выписка по счёту (1).txt")); ok(r.startswith("0000 операция") and "кусок 1 из" in r, "файл с рабочего стола по полному пути — читается, с числом кусков")
whole = "".join(rd("Выписка по счёту (1).txt", part=k) for k in (1, 2, 3, 4)); ok("0899 операция" in whole and "конец файла" in whole, "и просто по имени, до конца")
for nm, to in (("ссылка-ssh.txt", home / ".ssh/key.txt"), ("ссылка-наружу.txt", tmp / "чужое.txt")):
    try:
        (home / "Desktop" / nm).symlink_to(to); ok(rd(nm).startswith("ОШИБКА") and rd(str(home / "Desktop" / nm)).startswith("ОШИБКА"), f"ссылка наружу не читается ни по имени, ни по пути: {nm}")
    except OSError:
        pass
for bad in (str(home / ".ssh/key.txt"), str(tmp / "чужое.txt"), "../../чужое.txt", str(home / "Desktop/нет.txt")):
    ok(rd(bad).startswith("ОШИБКА"), f"не читается: {Path(bad).name}")
priv["files"] = "folder"; ok(rd("Выписка по счёту (1).txt").startswith("ОШИБКА"), "замок «только папка ассистента» — вне её не читаем"); priv["files"] = "all"
for k in ("pdf", "docx", "xlsx"):
    head = (ROOT / f"data/skills/{k}/SKILL.md").read_text(encoding="utf-8")[:900]; ok("read_file" in head and "Скрипты" in head or "скрипты" in head, f"навык {k}: прочитать — read_file, а не скрипт")

# ---------------- «какой прочитать?» — именем ----------------
from acts_files import FilesQuickMixin as FilesMixin  # noqa: E402
f = FilesMixin.__new__(FilesMixin)
P = ["/a/Выписка по счёту дебетовой карты (1).pdf", "/b/Выписка по счёту дебетовой карты (1).pdf", "/c/Справка.pdf"]
f._found_file = {"paths": P, "op": "read", "at": time.monotonic(), "say": "Какой прочитать?", "ask": "прочитай", "places": ["в «Моих файлах»", "на рабочем столе", "в «Загрузках»"]}
for t, w in (("Выписка по счёту дебетовой карты (1).pdf» в «Моих файлах»", 0), ("Выписка по счёту дебетовой карты (1).pdf на рабочем столе", 1), ("Выписка по счёту дебетовой карты (1).pdf", 0), ("давай справка.pdf", 2),
             ("удали Справка.pdf", None), ("Отправь Справка.pdf маме", None), ("не открывай Справка.pdf", None), ("переименуй Справка.pdf в отчёт", None), ("сколько весит Справка.pdf?", None),
             ("не надо Справка.pdf, другой", None), ("прочитай Справка.pdf", 2), ("прочитай Справка.pdf и скажи, какая сумма в конце", 2), ("давай Справка.pdf, пожалуйста", 2), ("нет, не нужно", None), ("Справка.pdf или Выписка по счёту дебетовой карты (1).pdf", None)):
    ok(f._file_named(t) == w, f"«{t[:60]}» → {w}: {f._file_named(t)}")
f._file_named("сколько весит Справка.pdf?"); f._file_named("вторую"); ok(f._file_more is False, "хвост прошлой фразы не прилипает к следующему ответу")
import time as _t; t0_ = _t.monotonic(); M.currency_cmd("валюта" + " теперь" * 2000); M.currency_near("123 456 " * 9000, 5, "TRY"); ok(_t.monotonic() - t0_ < 1, "длинный текст не тормозит разбор")
f._found_file["at"] -= 1e6; ok(f._file_named("Справка.pdf") is None, "вопрос был давно — не выбор")

# ---------------- телефон ----------------
if shutil.which("node"):
    app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
    line = lambda a: app[app.index(a):app.index("\n", app.index(a)) + 1]  # noqa: E731
    fn = lambda a: app[app.index(a):app.index("\n}\n", app.index(a)) + 3]  # noqa: E731
    code = "globalThis.window = globalThis; let S = {}, M_ = []; const money = () => M_;" + "require(process.argv[1]); const LBRX = null;" \
        + "const CUR_HOME = 'TRY';" + line("let CUR = CUR_HOME;") + fn("function curRefresh(") + line("const curRub =") + """
      const D = globalThis.DewiarMoney, q = JSON.parse(require('fs').readFileSync(0, 'utf8')), out = {};
      out.cur = q.cur.map(([t, d]) => (D.parse(t, d) || {}).currency); out.cmd = q.cmd.map(t => D.currencyCmd(t, 'RUB'));
      out.a = curRefresh(); M_ = [1, 2, 3].map(i => ({ currency: i < 3 ? 'RUB' : 'TRY', date: '2026-12-2' + i })); out.few = curRefresh(); M_ = [1, 2, 3, 4].map(i => ({ currency: i < 4 ? 'RUB' : 'TRY', date: '2026-12-2' + i })); out.b = curRefresh(); S.currency = 'USD'; out.c = curRefresh(); out.codes = D.CODES.length;
      console.log(JSON.stringify(out));"""
    cur = [[t, d] for d in ("TRY", "EUR") for t in ("обед сегодня 428 рублей", "купил хлеб за 259", "купил кофе за 5 долларов")] + [["купил хлеб за 5 рублей", "BYN"], ["купил хлеб за 5 рублей", "RUB"], ["купил хлеб за 5 рублей", "UAH"]]
    o = subprocess.run(["node", "-e", code, str(ROOT / "android/assets/www/moneyparse.js")], input=json.dumps({"cur": cur, "cmd": list(CMD)}), capture_output=True, text=True)
    r = json.loads(o.stdout or "{}"); ok(o.returncode == 0, "телефон: код работает " + o.stderr[-400:])
    ok(r.get("cur") == ["RUB", "TRY", "USD", "RUB", "EUR", "USD", "BYN", "RUB", "UAH"], f"телефон: валюта из слов: {r.get('cur')}")
    ok(r.get("cmd") == list(CMD.values()), f"телефон: «валюта по умолчанию»: {[(t, a) for t, a, w in zip(CMD, r.get('cmd') or [], CMD.values()) if a != w]}")
    ok(r.get("few") == "TRY", "телефон: две записи из трёх в другой валюте — ещё не привычка")
    ok([r.get(k) for k in "abc"] == ["TRY", "RUB", "USD"] and r.get("codes") >= 18, f"телефон: по поясу → как ведёт сам → выбранная: {[r.get(k) for k in 'abc']}")
    ok('id="spp-cur"' in app, "телефон: «Валюта» — в «Тратах»")
    code = line("const LB_ONE =") + app[app.index("const LBRX ="):app.index("\n};\n", app.index("const LBRX =")) + 4]
    code += line("const APPT_TIME =") + line("const APPT_WHAT =") + line("const APPT_NOT =") + line("const APPT_PAST =") + line("const APPT_AHEAD =") + line("const apptTold =") + line("function apptAsk(") + "console.log(JSON.stringify(JSON.parse(require('fs').readFileSync(0, 'utf8')).map(apptAsk)))"
    o = subprocess.run(["node", "-e", code], input=json.dumps(DIARY + PLAN), capture_output=True, text=True); r = json.loads(o.stdout or "[]")
    ok(r == [False] * len(DIARY) + [True] * len(PLAN), f"телефон: дневник и дела — так же: {r} {o.stderr[-300:]}")
shutil.rmtree(tmp, ignore_errors=True)
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}"); sys.exit(1 if fails else 0)
