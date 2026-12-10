"""№1421 (пакет 10.12, компьютер 1.1.68): «ты выскакиваешь тогда, когда тебя не вызывают». Окно «говорить без имени» у
человека — 60 с; через 40 с после ответа шум и разговор рядом уходили модели как вопрос, а «я тебя не вызывала» модель
обсуждала, вместо того чтобы молча уснуть.
Слой: 1) позднее продолжение (больше FOLLOW_FREE_S после ответа) — только то, что похоже на обращение ко мне: просьба,
вопрос, короткий ответ; рассказ и обрывки речи рядом — без ответа, окно закрыто; 2) «не тебе» — класс фраз: «я тебя не
вызывала», «тебя никто не звал», «я не с тобой разговариваю» — сон без модели, ложное срабатывание в счёт.
Первые секунды после ответа, ответ на её вопрос и вопрос после имени — как раньше."""
import collections, os, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
tmp = Path(tempfile.mkdtemp())
os.environ.update(DEWIAR_CONFIG_DIR=str(tmp / "cfg"), DEWIAR_STATE_DIR=str(tmp / "st"), DEWIAR_WORKSPACE=str(tmp / "ws"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import engine as E  # noqa: E402
from engine_base import late_follow_ok, FOLLOW_FREE_S  # noqa: E402
from engine_audio import NOT_ME_RX, _norm  # noqa: E402


def stub(since=None, window=60.0):
    """Ответ был since секунд назад, окно «говорить без имени» — window с от ответа (как в engine_answer)."""
    e = E.Engine.__new__(E.Engine)
    e.calls = []
    e._said, e.state, e._spoke_until = collections.deque(maxlen=40), "listening", 0.0
    e.pending_confirm, e.task_answer_until = None, 0.0
    e.tasks = SimpleNamespace(waiting=lambda: None)
    e.aliases = {"lira": ["лира"]}
    e.personas = SimpleNamespace(wake_map=lambda only=None, **k: {"лира": "lira"})
    conf = {"persona": "lira"}
    e.s = SimpleNamespace(get=lambda *k, default=None: conf.get(k[0] if len(k) == 1 else k, default))
    now = time.monotonic()
    t0 = now - (since or 0.0)
    e.follow_up_until = t0 + window
    e._follow_win = (t0, e.follow_up_until) if since is not None else None
    e._wake_phrase = ""
    e.switch_persona = lambda pid: e.calls.append(("persona", pid))
    e.ask = lambda t, **k: e.calls.append(("ask", t))
    e.go_sleep = lambda *a, **k: e.calls.append(("sleep",))
    e.set_state = lambda st: e.calls.append(("state", st))
    e.emit = lambda *a, **k: None
    e.play_tone = lambda k: e.calls.append(("tone", k))
    e._media_stop_word = lambda *a, **k: None
    e.note = lambda m, ttl=0: e.calls.append(("note",))
    e._wake_was_false = lambda why: e.calls.append(("false", why))
    return e


def asked(e):
    return any(c[0] == "ask" for c in e.calls)


# 1) класс «не тебе»: сон без модели, в счёт ложных — с вежливыми и разговорными началами
for t in ("А я тебя не вызывала.", "Я тебя не звал", "Тебя никто не звал!", "Я тебя вообще не вызывал.",
          "Так я тебя не звала", "Я не с тобой разговариваю", "Я не к тебе обращаюсь", "Не тебе говорю", "Эй, тебя не звали",
          "Ну я не с тобой говорю", "Да не тебе"):
    ok(bool(NOT_ME_RX.search(_norm(t))), f"«{t}» — звали не меня")
    e = stub(since=30)
    E.Engine.handle_text(e, t, False, True, None, dur=1.5)
    ok(not asked(e) and ("state", "idle") in e.calls and any(c[0] == "false" for c in e.calls),
       f"«{t}» в продолжении — молча сплю, модель не зову, ложное в счёт")
for t in ("А я тебя вызывала?", "Я тебя не понимаю", "Почему тебя не было вчера", "Я тебя не слышу, повтори",
          "Тебя не затруднит открыть почту?", "Я тебя не просил", "Тебя никто не спрашивал", "Тебя не слышно",
          "Не тебе решать"):
    ok(not NOT_ME_RX.search(_norm(t)), f"«{t}» — это мне, не «не тебе»")

# 2) позднее продолжение: обрывки речи рядом и чужой рассказ — не мне
room = ("сонная совсем где все подадут эстонка призы", "мама уже пришла", "ну вот так вот и получилось у них",
        "он вчера опять опоздал на работу", "положи на стол пожалуйста", "—", "")
for t in room[:-3]:
    ok(not late_follow_ok(t), f"«{t}» — не похоже на обращение")
for t in room[:4]:
    e = stub(since=40)
    E.Engine.handle_text(e, t, False, True, None, dur=2.0)
    ok(not asked(e) and ("state", "idle") in e.calls and e.follow_up_until == 0.0,
       f"через 40 с после ответа «{t}» — не отвечаю, окно закрыто")
# подсказка — один раз
e = stub(since=40)
E.Engine.handle_text(e, room[0], False, True, None, dur=2.0)
E.Engine.handle_text(e, room[1], False, True, None, dur=2.0)
ok(sum(1 for c in e.calls if c[0] == "note") <= 1, "подсказка «начните с имени» — не чаще одного раза")

# 3) позднее продолжение: просьба, вопрос, короткий ответ — мне (класс: вежливость, «а» в начале, вопрос без знака)
mine = ("Да", "нет, не надо", "Спасибо", "А сколько это стоит?", "что там с погодой", "Как там завтра", "поставь будильник на 7",
        "Ещё одну, пожалуйста", "А если завтра в девять", "Пожалуйста, перенеси на понедельник", "Слушай, а где мои заметки",
        "можно громче", "Открой почту",
        # ревью 1.1.71: команды плееру и ответу, уточнения дня и времени, поправки, ответы с вводным словом
        "громче", "тише пожалуйста", "дальше", "пропусти", "следующую", "на паузу", "продолжить", "в пятницу", "в семь вечера",
        "нет, в пятницу в семь", "не в четверг, а в пятницу", "лучше в девять", "а теперь на завтра", "по-английски", "не то",
        "это не то", "неправильно", "ты не поняла", "подробнее", "покороче", "ну да", "не, не надо", "неа", "а давай",
        "а потом", "и молоко")
for t in mine:
    ok(late_follow_ok(t), f"«{t}» — похоже на обращение")
    e = stub(since=40)
    E.Engine.handle_text(e, t, False, True, None, dur=1.5)
    ok(asked(e) or ("sleep",) in e.calls or any(c == ("tone", "sleep") for c in e.calls),
       f"через 40 с «{t}» — моё (вопрос, ответ или закрыть разговор)")

# 4) как раньше: сразу после ответа, после имени, на её вопрос, имя внутри — любая фраза моя
for t in room[:4]:
    e = stub(since=FOLLOW_FREE_S - 8)
    E.Engine.handle_text(e, t, False, True, None, dur=2.0)
    ok(asked(e), f"через {FOLLOW_FREE_S - 8:.0f} с после ответа «{t}» — как раньше, вопрос")
e = stub(since=40)
e._invited_until = time.monotonic() + 30          # Лира сама спросила («…?») или позвали по имени
E.Engine.handle_text(e, room[2], False, True, None, dur=2.0)
ok(asked(e), "ответ на её вопрос — мой даже поздно")
e = stub(since=40)
E.Engine.handle_text(e, "Лира, мама уже пришла", False, True, None, dur=2.0)
ok(asked(e), "с именем — моё")
e = stub(since=None)                               # окно не от ответа (подтверждение, будильник, после имени)
E.Engine.handle_text(e, room[1], False, True, None, dur=2.0)
ok(asked(e), "окно не после ответа — без новой строгости")
e = stub(since=40)
e.follow_up_until += 5                             # окно продлили (перебили, сказали «стоп, лучше…») — уже другое окно
E.Engine.handle_text(e, room[1], False, True, None, dur=2.0)
ok(asked(e), "продлённое окно — без новой строгости")

# 5) имя, ослышанное быстрым слухом, — по-прежнему только прежние просьбы (ревью 1.1.71: «Мама, закрой окно» — не мне)
from engine_base import to_me  # noqa: E402
ok(not to_me("Мама, закрой окно") and not to_me("убери со стола") and not to_me("зайди в магазин"),
   "просьбы людям друг к другу не стали «просьбой ко мне» при ослышанном имени")
# фраза, начатая на 18-й секунде, но распознанная на 22-й, — не «поздняя»
e = stub(since=FOLLOW_FREE_S + 2)
E.Engine.handle_text(e, room[1], False, True, None, dur=1.0)
ok(asked(e), "распознавание идёт пару секунд — не в счёт опоздания")
# окно после быстрого ответа (без модели) и после сообщения вслух — тоже строже
for f in ("core/acts_quick.py", "core/engine_remote.py"):
    ok("self._follow_win = (time.monotonic(), self.follow_up_until)" in (ROOT / f).read_text(encoding="utf-8"), f"{f}: окно помнится")

# 6) окно после ответа запоминается в engine_answer — там, где открывается «Ваша очередь»
src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok("self._follow_win = (time.monotonic(), self.follow_up_until) if follow > 0 else None" in src,
   "engine_answer помнит, когда открылось окно после ответа")
print("ИТОГ:", "OK" if not fails else f"{len(fails)} ошибок")
sys.exit(1 if fails else 0)
