"""1.1.86 «Надёжное действие» (владелец 15.12: «первый же простейший тест — перенести событие — и не справляется… мы
бесконечно ставим латки?»). Модель получила 4 действия «Дел», не вызвала ни одного и сказала «Перенесла…». Смена метода:
просьба о делах, деньгах, заметках — первый шаг хода ТОЛЬКО действием (tool_choice required, llm.force_first) — сказать
«сделала» без действия модель не может; вопрос («что у меня завтра?», «напомни, что за ссылка?») — как раньше. Замер — не
нашими фразами, а пересказом настоящих просьб людей: группа экзамена «Живые просьбы», проверка — состояние мира
(напоминание правда перенесено), стенд: --group "Живые просьбы" --base llm.force_first=false --set llm.force_first=true --repeat 5."""
import json, os, re, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
os.environ.setdefault("DEWIAR_STATE_DIR", tempfile.mkdtemp()); os.environ.setdefault("DEWIAR_CONFIG_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import engine_answer as EA  # noqa: E402

for s in ("Что у меня завтра?", "напомни, что за ссылка?", "Напомни сайт на какой вкладке делать сайт?",
          "какие у меня сейчас стоят напоминания", "А какие у меня есть напоминания сейчас?", "сколько я потратил за неделю",
          "Слушай, а что там у меня с напоминалками", "есть ли что-то на завтра", "Когда у меня стоматолог?",
          # ревью 1.1.86: голосом «?» нет; «ты записала?» в конце; неполная просьба — модель уточняет, а не выдумывает
          "Напомни, во сколько у меня стоматолог", "Напомни мне, какие у меня дела на сегодня", "А сегодня какие заметки",
          "Мои дела на завтра", "Я хочу узнать, сколько я потратил", "Я просил тебя: запиши 500 на такси. Ты записала?",
          "Купил молоко", "Запиши расход", "Поставь будильник", "Перенеси стоматолога", "Сколько будет стоить 6 вещей по 127 рублей? Проверь калькулятором."):
    ok(not EA.act_ask(EA.ask_core(s)), f"вопрос — модель отвечает как раньше: «{s}»")
for s in ("Там я оставлял напоминание про столик на 23 декабря, нужно перенести на 23 января",
          "Нет. Зачем ты перенесла задачу на 16? Перенеси обратно на 15:00.",
          "А теперь удали напоминание, которое было на 18:00.", "добавь в список покупок молоко и хлеб",
          "купил продукты на 34 рубля, добавь в расходы", "Э-э-э, напомни в 9:30 завтра позвонить сыну Коле",
          "У меня через 35 минут уточнение по поводу субботы, я уже уточнил, отмени", "ой, не 20, а 25",
          "Напоминание поставь на 16:00 на сегодня сделать листовку для кафе. Слышала меня?",
          "Можешь передвинуть напоминание про столик на 23 января?", "А можешь поставить будильник на 7?",
          "Удали заметку про Гродно.", "Найди в моих заметках что-нибудь про сериалы. Только покажи, ничего не меняй и не удаляй.",
          "Поставишь напоминание на 9?", "Перенесёшь стоматолога на пятницу?", "Можно перенести стоматолога на пятницу?",
          "А можно напомнить мне завтра в 9 про врача?", "Перенести стоматолога на пятницу?", "Купил молоко за 3 рубля"):
    ok(EA.act_ask(EA.ask_core(s)), f"дело — первый шаг только действием: «{s}»")
ok(EA.FORCE_FIRST == {"reminders", "money", "notes"}, "направления дел: дела, деньги, заметки")

src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok(re.search(r'if ex_ in FORCE_FIRST and act_ask\(ask_core\(text\)\) and PromptMixin\._llm_switch\(self, "force_first", prof\):\s*\n\s*turn\.force_call = True', src)
   is not None, "ядро: эксперт дел, просьба — turn.force_call (первый шаг — tool_choice required)")
ok('sprof = dict(prof, _force_call=True) if getattr(turn, "force_call", False) and specs else prof' in src, "первый вызов модели берёт force_call")
# «доделать, а не извиняться»: «сделала» без подтверждения журналом — шаг заново, только действием (раз за ход); до проверки
# «сделала» не звучит (весь шаг придержан, пока действий нет)
ok("and not changed_any(done_calls):" in src and "if _ledger.says_done(step_text):" in src and "act_redo = True" in src
   and "step < 4 and specs" in src
   and re.search(r"act_redo = True[\s\S]{0,200}retract\(drop=True\)[\s\S]{0,80}turn\.force_call = True", src) is not None,
   "сказала «сделала», а изменений за ход не было — переделать шаг действием (не после удачного или упавшего действия)")
ok('if gate[0] and getattr(turn, "act_turn", False) and not changed_any(done_calls):\n                    strict[0] = True' in src,
   "пока изменений нет (только смотрела) — «сделала» не звучит до проверки, и после переделки тоже")
look = [{"name": "dela", "args": {"op": "list"}}, {"name": "more_tools", "args": {}}, {"name": "notes", "args": {"op": "find"}},
        {"name": "money", "args": {"op": "report"}}]
ok(not EA.changed_any(look), "список, поиск, отчёт, more_tools — не изменения")
ok(EA.changed_any(look + [{"name": "dela", "args": {"op": "move"}}]) and EA.changed_any([{"name": "money_add", "args": {}}]),
   "перенос, запись — изменения (удачные или нет)")
import ledger  # noqa: E402
ok(ledger.says_done("Перенесла: теперь напомню 23 января в 9:00 — «сегодня привезут столик».")
   and not ledger.backed("Перенесла: теперь напомню 23 января в 9:00.", []), "живой ответ из теста владельца — «сделала» без журнала")
ok(ledger.backed("Перенесла напоминание на 23 января.", [{"name": "change_reminder", "ok": True, "out": {}}]),
   "с действием переноса в журнале — правда, переделывать не нужно")
ok(not ledger.says_done("Не перенесла: такого напоминания не нашла.") and not ledger.says_done("Сегодня 450. Ничего нового не записала."),
   "честное «не перенесла» и «ничего не записала» — не «сделала»")
ok(ledger.says_done("Сдвинула на час.") and ledger.says_done("Поменяла время на 12:00.") and bool(ledger.MAYBE.search("Сдвинула на час")),
   "«сдвинула / поменяла / изменила» — журнал видит (и грубый отбор)")
ok(ledger.backed("Нашла заметку «Поездка» и удалила её.", [{"name": "find_notes", "ok": True}, {"name": "delete_files", "ok": True}])
   and ledger.backed("Отменила повтор: теперь только сегодня.", [{"name": "dela", "args": {"op": "move"}, "ok": True}]),
   "«нашла и удалила», «отменила повтор» переносом — подкреплены")
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok("LG_NEG_BEFORE" in app and "поменял[а-яё]*|изменил[а-яё]*" in app, "телефон: те же слова и отрицание")
st = (ROOT / "core/settings.py").read_text(encoding="utf-8")
ok('"force_first": "auto"' in st, "переключатель llm.force_first (auto — у облака Dewiar)")
llm = (ROOT / "core/llm.py").read_text(encoding="utf-8")
ok('"required" if p.get("_force_call") and base not in _no_force' in llm and "_no_force" in llm,
   "сервер без tool_choice — повтор без него (как у force_call)")

# стенд: «до» можно задать явно (--base), «Живые просьбы» — состояние мира и день
ex = (ROOT / "core/exam.py").read_text(encoding="utf-8")
ok('ap.add_argument("--base"' in ex and "stand.parse_sets(a.base)" in ex, "стенд: --base — честное «без / с»")
ok('if "day" in want and at.date() != (dt.datetime.fromtimestamp(t_start) + dt.timedelta(days=int(want["day"]))).date()' in ex, "экзамен: напоминание на нужный день (day)")
sc = json.loads((ROOT / "data/exam/scenarios.json").read_text(encoding="utf-8"))["scenarios"]
live = [x for x in sc if x.get("group") == "Живые просьбы"]
ok(len(live) >= 45, f"группа «Живые просьбы»: {len(live)} сценариев")
ok(sum(1 for x in live if x.get("state")) >= len(live) - 2, "почти у всех — проверка состоянием мира, а не словами")
ok(len({x["id"] for x in sc}) == len(sc), "id сценариев не повторяются")
mv = next((x for x in live if x["id"] == "live_move_olddate"), {})
ok(mv.get("state", {}).get("reminder", {}).get("day") == 39 and any("{date+39}" in s["say"] for s in mv.get("steps", [])),
   "живой тест владельца — сценарием: перенос на {date+39}, проверка дня")
ask = {x["id"]: x for x in live}
ok(ask.get("live_ask_amount", {}).get("state", {}).get("money", {}).get("count") == 0
   and ask.get("live_ask_alarm", {}).get("state", {}).get("reminder", {}).get("none"), "неполная просьба — сценарии «ничего не выдумала»")
# новые проверки состояния мира: деньги (всё названное, ровно N записей), заметка удалена (другие на месте)
import asyncio  # noqa: E402
import exam  # noqa: E402


class FakeCore:
    def __init__(self, money=(), files=None):
        self.money, self.files = list(money), dict(files or {})

    async def call(self, cmd, **a):
        if cmd == "money_list":
            return self.money
        if cmd == "ws_tree":
            return {"items": [{"type": "dir", "path": "Заметки", "children": [
                {"type": "file", "name": k.split("/")[-1], "path": k, "mtime": 0} for k in self.files if not k.startswith("Память")]},
                {"type": "dir", "path": "Память", "children": [{"type": "file", "name": "Было.md", "path": "Память/Было.md"}]}]}
        if cmd == "ws_read":
            return {"text": self.files.get(a.get("path"), "")}
        return None


def st(core, state):
    return asyncio.run(exam.check_state(core, state, 0))


two = [{"amount": 54788.89, "kind": "income"}, {"amount": -40000, "kind": "expense"}]
r = st(FakeCore(two), {"money": {"all": [{"amount": 54788.89, "kind": "income"}, {"amount": 40000, "kind": "expense"}], "count": 2}})
ok(all(x["ok"] for x in r) and len(r) == 2, "деньги: доход и расход — обе записи, ровно две")
r = st(FakeCore([{"amount": 54788.89, "kind": "expense"}, {"amount": 40000, "kind": "expense"}]),
       {"money": {"all": [{"amount": 54788.89, "kind": "income"}, {"amount": 40000, "kind": "expense"}]}})
ok(not r[0]["ok"], "деньги: зарплата расходом — провал")
r = st(FakeCore(two + [{"amount": 450, "kind": "expense"}]), {"money": {"count": 2}})
ok(not r[0]["ok"], "деньги: «ничего не записывай», а запись прибавилась — провал")
r = st(FakeCore([]), {"money": {"count": 0}})
ok(r[0]["ok"], "деньги: вопрос без записи — ок")
files = {"Заметки/Сериалы.md": "Тьма, Чернобыль", "Заметки/Поездка.md": "Гродно, гостиница"}
r = st(FakeCore(files=files), {"note_gone": {"any": ["гродно"], "keep": ["сериал"]}})
ok(not r[0]["ok"] and r[1]["ok"], "заметки: про Гродно осталась — провал (по тексту, не только по имени)")
files.pop("Заметки/Поездка.md")
r = st(FakeCore(files=files), {"note_gone": {"any": ["гродно"], "keep": ["сериал"]}})
ok(all(x["ok"] for x in r), "заметки: удалена, другая на месте — ок (Память не в счёт)")
r = st(FakeCore(files={}), {"note_gone": {"keep": ["сериал"]}})
ok(len(r) == 1 and not r[0]["ok"], "заметки: «только покажи», а заметка пропала — провал")

if fails:
    sys.exit(1)
print("ALL OK")
