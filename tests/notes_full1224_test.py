"""Пакет и перепроверка 24.12 (1.2.23). №1577: заметка со складом на пять стеллажей — Лира видела первые 600 знаков и 17 раз отвечала «такой
ленты нет»: заметка, о которой речь, приходит целиком, длинная — места со словами вопроса и честно сколько осталось. №1576: говорят с
Патриком на своей модели, а фоновая работа звала модель Лиры — сервер выгружал то одну, то другую. Экзамен: дата в when, «завтра» и один
день прогноза, «Кошку покормить.» — сделано, «дочка нарисовала открытку» — «включить плагин?», навык второй раз, имена параметров в
ответе человеку, у судьи — параметры последнего вызова у всех."""
import datetime as dt, json, os, shutil, subprocess, sys, tempfile, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
tmp = Path(tempfile.mkdtemp())
os.environ.update(DEWIAR_CONFIG_DIR=str(tmp / "c"), DEWIAR_STATE_DIR=str(tmp / "s"), DEWIAR_WORKSPACE_DIR=str(tmp / "w"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


# ---------------- заметка целиком: компьютер ----------------
import tools_notes as TN  # noqa: E402
SHELF = "\n".join(f"## Стеллаж {s}\n" + "\n".join(f"{p}-я полка:\n" + "\n".join(f"- {20 + s} × 0,{p}{k}, {3000 + 100 * s + 10 * p + k} мм — {k + 1} шт., Bahco"
                  for k in range(9)) for p in range(1, 7)) for s in range(1, 8)).replace("## Стеллаж 3\n", "## Стеллаж 3\nлевая сторона\n")
SHELF = SHELF.replace("- 23 × 0,54, 3354 мм — 5 шт., Bahco", "- 35 × 1,1, 4200 мм — 3 шт., Schwarzmaier")
ok(len(SHELF) > TN.NOTE_FULL and "Schwarzmaier" in SHELF, f"склад на семь стеллажей: {len(SHELF)} знаков")
from workspace import Workspace  # noqa: E402 — настоящая папка: read() отдаёт словарь, и подмена строкой прятала ошибку (рецензия 24.12)
os.environ["DEWIAR_WORKSPACE"] = str(tmp / "w"); WS = Workspace(None); NT = WS.ensure() / "Заметки"; NT.mkdir(parents=True, exist_ok=True)
for n_, x_ in (("Склад исправленный", SHELF), ("Склад", "- 12 × 1, 100 мм"), ("Коротко", "Ключ у соседки"), ("Праздники", "День рождения Пети 3 мая"), ("Семья", "Мама, день рождения 9 июня"),
               ("Полотно", "слово " * 1500 + "35 × 1,1 тут " + "слово " * 5000)):
    (NT / f"{n_}.md").write_text(x_, encoding="utf-8")
_ws = TN._ws; TN._ws = lambda ctx: WS
hit = lambda *p: types.SimpleNamespace(search=lambda q, limit=8: [{"path": x, "snippet": "начало"} for x in p])  # noqa: E731
TN._memory_hits = TN._chat_hits = lambda ctx, q: ""
said = {"t": ""}
ctx = lambda *p: {"recall": hit(*p), "turn_text": lambda: said["t"]}  # noqa: E731
A, B = "Заметки/Склад исправленный.md", "Заметки/Коротко.md"
for t in ("35х1.1 4200", "есть ленты 35 x 1,1?", "35*1.1"):
    said["t"] = t; r = TN.t_find_notes({"query": "склад исправленный"}, ctx(A, B))
    ok("Schwarzmaier" in r and "Стеллаж 3" in r and "частей" in r and "part" in r and len(r) < 8000, f"«{t}» — строка нашлась в середине заметки, с её стеллажом: {len(r)} знаков")
said["t"] = "сколько всего лент?"; whole = "".join(TN.t_find_notes({"query": "склад исправленный", "part": k}, ctx(A)) for k in range(1, 9))
ok(all(f"Стеллаж {s}\n" in whole for s in range(1, 8)) and "здесь часть 2" in whole and all(x in whole for x in SHELF.split("\n")), "по частям читается вся, ни одной строки не потеряно")
ok(TN.t_find_notes({"query": "склад исправленный"}, ctx("Заметки/Склад.md", A)).startswith(A), "«Склад» и «Склад исправленный» — берём названную")
ok(TN.t_find_notes({"query": "склад"}, ctx("Заметки/Склад.md", A)).startswith("Заметки/Склад.md:\n- 12"), "просто «склад» — «Склад»")
r = TN.t_find_notes({"query": "день рождения мамы"}, ctx("Заметки/Праздники.md", "Заметки/Семья.md")); ok("Праздники" in r and "Семья" in r and "read_file" in r, "совпало только в тексте — показаны обе, ни одна не спрятана")
said["t"] = "35х1.1"; r = TN.t_find_notes({"query": "полотно"}, ctx("Заметки/Полотно.md")); ok("35 × 1,1 тут" in r and len(r) < 8000, f"одна строка на 40 тысяч знаков — место найдено: {len(r)}")
ok(all(TN.note_view(SHELF, (), k) for k in ("2", "abc", 99, -1, None, 2.0)), "part как угодно — без падений")
ok(TN.t_find_notes({"query": "ключ"}, ctx(B)).strip().startswith(B + ":\nКлюч у соседки"), "короткая — целиком и без пометок")
r = TN.t_find_notes({"query": "лента"}, ctx(A, "Заметки/Склад.md")); ok("read_file" in r and "Schwarzmaier" not in r, "какая заметка — неясно: список отрывков, как раньше")
ok(TN.t_find_notes({"query": "склад"}, {"recall": hit("obsidian:Склад.md"), "turn_text": lambda: ""}).startswith("obsidian:") , "Obsidian — отрывком, как раньше")
TN._ws = _ws

# ---------------- две модели на одном сервере ----------------
from answer_models import ModelsMixin  # noqa: E402
LM = "http://127.0.0.1:1234/v1"


class S:
    def __init__(self, persona, main, profs): self.p, self.m, self.d = persona, main, profs
    def get(self, *k): return {("persona",): self.p, ("llm", "persona"): {"patrik": "b"}, ("llm", "persona_model"): {}, ("llm", "profiles"): self.d, ("tasks", "llm"): ""}.get(k)
    def active_llm(self): return dict(self.d[self.m])


def eng(persona, a, b):
    e = ModelsMixin.__new__(ModelsMixin); e.s = S(persona, "a", {"a": a, "b": b}); return e


one, two = {"base_url": LM, "model": "qwen-9b"}, {"base_url": LM + "/", "model": "gemma-26b"}
cloud = {"base_url": "https://dewiar.pro/dwrapp/cloud.php?p=", "model": "chat", "cloud": True}
ok(eng("patrik", one, two).aux_llm()["model"] == "gemma-26b", "говорят с Патриком — фоновая работа на его модели, Лирину не загружаем (№1576)")
ok(eng("patrik", one, dict(two, base_url="http://localhost:1234")).aux_llm()["model"] == "gemma-26b", "localhost и 127.0.0.1, с /v1 и без — один сервер")
ok(eng("lira", one, two).aux_llm()["model"] == "qwen-9b", "говорят с Лирой — на её")
ok(eng("patrik", cloud, two).aux_llm()["model"] == "chat", "общий мозг — облако, у Патрика свой: фоновая работа по-прежнему в облаке")
ok(eng("patrik", one, dict(two, base_url="http://192.168.1.5:1234/v1")).aux_llm()["model"] == "qwen-9b", "разные серверы друг другу не мешают")
ok(eng("patrik", one, two).llm_profile()["model"] == "gemma-26b", "фоновая задача без своей модели — тоже")
src = (ROOT / "core/answer_prompt.py").read_text(encoding="utf-8"); seg = src[src.index("def _conv_fold("):src.index("def _conv_archive(")]
ok("active_llm" not in seg and seg.count("persona_llm") == 3 and "aux_llm" in (ROOT / "core/engine_music.py").read_text(encoding="utf-8").split("def diary_ask(")[1][:500], "содержание и сцену разговора пишет модель собеседника (и облаку не уходит разговор со своей моделью)")

# ---------------- напоминание: дата в when ----------------
import tools_remind as TR  # noqa: E402
from tools_base import ToolError  # noqa: E402
day = dt.datetime.now().date() + dt.timedelta(days=5); d = day.isoformat()
for w in (f"{d} 12:00", f"{d}T12:00", f"{d}T12:00:00", f"{d} в 12:00", f"на {d} 12:00", f"{d}, 12:00", f"{d} в 12", f"{d} 12:00 (вторник)", f"{d} 12:00:00.000", f"{d} в 12 часов", f"{d} в 12 дня"):
    ok(TR._when({"when": w, "text": "Встреча с Ирой"})[0] == dt.datetime.combine(day, dt.time(12)), f"when «{w}» — на этот день, а не на завтра")
wd = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"][day.weekday()]
ok(TR._when({"when": f"{wd} 12:00", "text": "Встреча"})[0] == dt.datetime.combine(day, dt.time(12)), f"when «{wd} 12:00» — тоже")
try:
    TR._when({"when": d, "text": "Встреча"}); ok(False, "день без часа — спросить")
except ToolError as e:
    ok("во сколько" in str(e), "день без часа — спросить, а не угадать")
ok(TR._when({"when": f"{d} в 9 вечера", "text": "x"})[0].hour == 21, "«в 9 вечера» — 21:00")
try:
    TR._when({"when": f"{d} после 12:00 или 13:00", "text": "x"}); ok(False, "дата есть, время непонятно — не угадывать")
except ToolError:
    ok(True, "дата есть, время непонятно — не угадывать")
ok(TR._when({"when": "завтра в 9", "text": "Встреча — послезавтра в 12"})[0].hour == 9, "слова — как раньше")

# ---------------- «Кошку покормить.» ----------------
marked = []
dn = types.SimpleNamespace(add=lambda l, w: marked.append(l) or {"items": l, "stats": {"today": 1}}, public=lambda: {}, stats=lambda: {"today": 1, "items": []})
import done as D  # noqa: E402
D.say = D.said = lambda *a: "Отмечено."
for t, free in (("Кошку покормить.", False), ("полить цветы", False), ("Позвонить маме", False), ("Кошку покормила", True), ("Отметь: полить цветы", True), ("Готово, полить цветы", True),
                ("Сходить в магазин сделано", True), ("Пить воду", False), ("не забыть позвонить", False), ("вычеркни позвонить маме", True), ("засчитай помыть посуду", True), ("галочку на покормить кошку", True),
                ("помыть посуду ✅", True), ("Помыть посуду — всё", True), ("мне удалось дозвониться", True), ("Кровать заправлена", True), ("десять приседаний", True), ("Посуда помыта", True), ("зачёт, помыть окна", True)):
    marked.clear()
    try:
        TR.t_mark_done({"items": [t]}, {"done": dn, "turn_text": lambda: t}); did = True
    except ToolError as e:
        did = False; msg = str(e)
    ok(did == free and bool(marked) == free, f"«{t}» — {'отмечено' if free else 'дело впереди, не отмечено'}")

# ---------------- №1578: у одного из устройств часы на час позади ----------------
import time as _t  # noqa: E402
from when import after_done, next_after  # noqa: E402
if hasattr(_t, "tzset"):
    old_tz = os.environ.get("TZ")

    def zone(z): os.environ["TZ"] = z; _t.tzset()
    for rep in ({"kind": "weekly", "days": [0, 1, 2, 3], "time": "17:48"}, {"kind": "daily", "time": "17:48"}, {"kind": "monthly", "day": 24, "time": "17:48"}):
        zone("Etc/GMT-3"); at = dt.datetime(2026, 12, 24, 17, 48).timestamp()
        for z in ("Etc/GMT-2", "Etc/GMT-1", "Etc/GMT-5", "Etc/GMT-3"):          # сработало на компьютере с другими часами — следующий раз у всех
            zone(z); n = next_after(rep, dt.datetime.fromtimestamp(at)).timestamp(); d2 = after_done(rep, dt.datetime.fromtimestamp(at), dt.datetime.fromtimestamp(at + 5)).timestamp()
            zone("Etc/GMT-3"); m, m2 = dt.datetime.fromtimestamp(n), dt.datetime.fromtimestamp(d2)
            ok(m.date() > dt.date(2026, 12, 24) and m == m2 and (m.hour, m.minute) == (17, 48), f"«{rep['kind']}» после звонка в 17:48 на часах {z} — в Минске {m:%d.%m %H:%M}, а не сегодня ещё раз")
    os.environ.pop("TZ", None) if old_tz is None else os.environ.update(TZ=old_tz); _t.tzset()
src = (ROOT / "core/tools_remind.py").read_text(encoding="utf-8"); seg = src[src.index("def _loop("):src.index("# значения repeat из схемы")]
ok("next_time(" not in seg and seg.count("next_after(") >= 5, "сработавшее, опоздавшее и сработавшее на сервере — всегда от самого срока")

# ---------------- погода ----------------
from tools_web import days_asked  # noqa: E402
T = dt.date(2026, 12, 24)
for t, n in (("Если завтра в Минске будет дождь — напомни", 2), ("а послезавтра?", 3), ("какая погода в субботу", 3), ("в среду дождь?", 7), ("средняя температура", 1), ("на выходных", 4), ("погода на неделю", 7), ("через три дня дождь?", 4), ("прогноз на 5 дней", 5), ("погода", 1)):
    ok(days_asked(t, T) == n, f"«{t}» — прогноз на {n} дн.: {days_asked(t, T)}")

# ---------------- плагин — по просьбе, а не по слову ----------------
import plugins  # noqa: E402
pl = plugins.Plugins.__new__(plugins.Plugins); pl._on = lambda: set()
pl.items = {i: dict(json.loads((ROOT / f"data/plugins/{i}/plugin.json").read_text(encoding="utf-8")), builtin=True) for i in ("artist", "tenders", "recruiter")}
for t, w in (("Сегодня с утра всё валилось из рук, зато вечером дочка нарисовала мне открытку, и стало тепло.", None), ("Получила открытку от подруги", None), ("Мы вчера обсуждали логотип", None),
             ("Нарисуй открытку маме", "artist"), ("Нужен логотип для кофейни", "artist"), ("логотип для отдела", "artist"), ("логотип: стол и стул", "artist"), ("оформи открытку: дочка просила", "artist"), ("Подруга подарила мне рисунок", None), ("составь резюме, работал сварщиком", "recruiter"), ("Логотип для кофейни", "artist"), ("Дочка нарисовала открытку, сделай такую же иллюстрацию", "artist"), ("Найди тендеры на видеонаблюдение", "tenders")):
    r = pl.match_off(t); ok((r or {}).get("id") == w, f"«{t[:50]}» — {w or 'ничего не предлагаем'}")

# ---------------- поправка — без слов для модели ----------------
import ledger as L  # noqa: E402
ERR = "скажи, когда напомнить: when («через 10 минут», «завтра в 9», «каждый день в 8») или in_minutes, или at (ГГГГ-ММ-ДД ЧЧ:ММ)"
act = [{"name": "set_reminder", "title": "Напоминания", "ok": False, "result": ERR}]
a = L.honest(["Записала"], act, "Записала."); b = L.honest(["Записала"], act, "Записала. Когда напомнить?")
ok("записал" not in a + b and "Когда напомнить?" in a and "when" not in a and "in_minutes" not in a and "ещё раз" not in a, f"не хватило времени — вопрос человеку: {a}")
ok("when" not in b and "?" not in b and "жду ответа" in b, f"вопрос уже задан — второй раз не спрашиваем: {b}")
c = L.honest(["Отправила"], [{"name": "mail", "title": "Почта", "ok": False, "result": "сервер не принял пароль"}], "Отправила.")
ok("не принял пароль" in c, f"настоящая причина — как была: {c}")
for e_ in ("нужна подписка «Близкие»", "нужно подключить почту в студии", "нет файла report_final.pdf", "invalid_grant", "не найден контакт anna_k"):
    x_ = L.honest(["Отправила"], [{"name": "mail", "title": "Почта", "ok": False, "result": e_}], "Отправила."); ok(e_.split()[-1] in x_ and "Не вышло" in x_, f"причина не спрятана: {x_}")

# ---------------- экзамен: свои параметры у каждого вызова ----------------
import exam as X  # noqa: E402
ev = [{"type": "tool", "name": "show_images", "status": "run", "args": {"query": "руны"}}, {"type": "tool", "name": "show_images", "status": "done", "result": "нет"},
      {"type": "tool", "name": "show_images", "status": "run", "args": {"query": "runes"}}, {"type": "tool", "name": "show_images", "status": "done", "result": "3", "full": "3" * 4000},
      {"type": "tool", "name": "set_reminder", "status": "error", "args": {"text": "x"}, "error": "когда?"}]
r = X.tools_of(ev)
ok([json.loads(x["args"]) for x in r] == [{"query": "руны"}, {"query": "runes"}, {"text": "x"}], f"у каждого вызова — свои параметры: {[x['args'] for x in r]}")
ok(len(r[1]["result"]) == 4000, "судье — прочитанное целиком, а не начало")

# ---------------- навык второй раз за ход ----------------
src = (ROOT / "core/engine_tools.py").read_text(encoding="utf-8")
ok(src.index('getattr(turn, "skills_made", ())') < src.index("question = warn_q or"), "созданный в этом ходе навык второй раз не создаём и «Выполнить?» не спрашиваем")

# ---------------- телефон ----------------
if shutil.which("node"):
    js = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")

    def cut(a, z):
        i = js.index(a); return js[i:js.index(z, i) + len(z)]
    code = cut("const NOTE_GENERIC =", "\n") + cut("const NOTE_FULL =", "\n}\n") + cut("function wxDaysAsked(", "\n}\n") + cut("function whenIso(", "\n}\n") + cut("const DELO_INF =", "\n") + cut("const DELO_AHEAD_RX =", "\n") + cut("const DELO_DONE_RX =", "\n") + cut("const LG_ASK_MODEL =", "\n") + """
      const say = 1; const S = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      const v = q => noteView(S.t, noteWords(q)), w = x => { const a = { when: x }; whenIso(a); return a; };
      console.log(JSON.stringify({ hit: ['35х1.1 4200', 'есть ленты 35 x 1,1?', '35*1.1'].map(v), parts: [1, 2, 3, 4, 5, 6, 7, 8].map(k => noteView(S.t, [], k)), short: noteView('Ключ', ['ключ']),
        words: noteWords('Посмотри в заметке склад исправленный 35 × 1,1'), days: ['завтра дождь', 'а послезавтра', 'средняя температура', 'на неделю', 'через три дня', 'прогноз на 5 дней', 'в субботу'].map(x => wxDaysAsked(x, new Date(2026, 11, 24))),
        iso: ['2026-12-29 12:00', '2026-12-29T9:00', 'вторник 12:00', 'завтра в 9', '2026-12-29, 12:00', '2026-12-29 в 9 вечера', '2026-12-29 12:00 (вторник)'].map(w), bad: ['2026-12-29', '2026-12-29 после 12 или 13'].map(x => whenIso({ when: x })),
        ahead: ['Кошку покормить.', 'Пить воду', 'Кровать заправлена', 'помыть посуду ✅', 'вычеркни позвонить маме', 'Посуда помыта', 'Позвонить маме'].map(x => DELO_AHEAD_RX.test(x) && !DELO_DONE_RX.test(x)), ask: [S.err, 'Ошибка: не понял время — спроси у пользователя, когда напомнить.', 'сеть недоступна', 'Ошибка: нужно разрешение на уведомления', 'файл my_doc.pdf не найден'].map(x => LG_ASK_MODEL.test(x)) }));"""
    o = subprocess.run(["node", "-e", code], input=json.dumps({"t": SHELF, "err": ERR}), capture_output=True, text=True); r = json.loads(o.stdout or "{}")
    ok(o.returncode == 0, "телефон: функции работают " + o.stderr[-300:])
    ok(all("Schwarzmaier" in x and "Стеллаж 3" in x and "частей" in x and len(x) < 7800 for x in r["hit"]) and r["short"] == "Ключ", "телефон: строка из середины заметки, короткая — целиком (№1577)")
    ok(all(x in "\n".join(r["parts"]) for x in SHELF.split("\n")) and all(len(x) < 7800 for x in r["parts"]), "телефон: по частям читается вся, и каждая часть влезает в 8000 знаков")
    ok(r["words"] == ["посмотри", "склад", "исправленный", "35x1.1"], f"телефон: «в заметке» — не слово для поиска: {r['words']}")
    ok(r["days"] == [2, 3, 1, 7, 4, 5, 3], f"телефон: дней прогноза — сколько спросили: {r['days']}")
    ok([x.get("at") or x["when"] for x in r["iso"]] == ["2026-12-29T12:00", "2026-12-29T09:00", "в вторник в 12:00", "завтра в 9", "2026-12-29T12:00", "2026-12-29T21:00", "2026-12-29T12:00"] and all(r["bad"]), f"телефон: дата в when: {r['iso']}")
    ok(r["ahead"] == [True, True, False, False, False, False, True], f"телефон: дело впереди или сделано: {r['ahead']}")
    ok(r["ask"] == [True, True, False, False, False], "телефон: подсказка модели — не причина для человека")
shutil.rmtree(tmp, ignore_errors=True)
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}"); sys.exit(1 if fails else 0)
