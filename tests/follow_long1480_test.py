"""№1480 (пакет 15.12, компьютер 1.1.82): «обрывается через 25–35 секунд… не держит длинный диалог, и всё, что просил
записать, потерялось». Человек: «У меня на сегодня и на завтра пять задач» → ответ Лиры → 25 с диктует задачи без имени —
и «длинная фраза без имени — похоже, говорят не со мной»: всё пропало.
Слой: длинный ответ ждут, когда Лира спросила или попросила перечислить (в последних фразах ответа «?», «перечислите»,
«диктуйте», «какие…») или когда человек сам объявил список («пять задач», «запиши», «сейчас перечислю»). Тогда длинная
фраза без имени — мне. Чужой разговор рядом после обычного ответа — как раньше, без ответа. Класс фраз, а не одна."""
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
from engine_base import awaits_long  # noqa: E402

H = lambda u, a: [{"role": "user", "content": u}, {"role": "assistant", "content": a}]  # noqa: E731
for u, a in (("У меня на сегодня и на завтра пять задач.", "Хорошо. Какие задачи?"),
             ("У меня на сегодня и на завтра пять задач.", "Отлично. Напоминание при этом не поставлено."),
             ("Запиши мои дела", "Готова."), ("Сейчас перечислю покупки", "Слушаю."),
             ("Мне надо три вещи сделать", "Давайте запишем — перечислите их."),
             ("Расскажи что-нибудь", "Могу рассказать про космос или про море. О чём рассказать?"),
             ("Как дела", "Всё хорошо! А у вас как прошёл день?")):
    ok(awaits_long(H(u, a)), f"«{u}» → «{a}» — жду длинный ответ")
for u, a in (("Какая погода?", "В Минске плюс два, облачно."), ("Включи джаз", "Включила джаз."),
             ("Сколько времени", "Сейчас 14:05.")):
    ok(not awaits_long(H(u, a)), f"«{u}» → «{a}» — длинная фраза после такого ответа обычно разговор рядом")


def stub(hist, since=3.0):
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
    e.follow_up_until = now - since + 60
    e._follow_win = (now - since, e.follow_up_until)
    e._wake_phrase = ""
    e.history = hist
    e.switch_persona = lambda pid: None
    e.ask = lambda t, **k: e.calls.append(("ask", t))
    e.go_sleep = lambda *a, **k: e.calls.append(("sleep",))
    e.set_state = lambda st: e.calls.append(("state", st))
    e.emit = lambda *a, **k: None
    e.play_tone = lambda k: None
    e._media_stop_word = lambda *a, **k: None
    e.note = lambda m, ttl=0: e.calls.append(("note",))
    e._wake_was_false = lambda why: None
    return e


DICT = ("Напоминай каждый час, что сделал, что не сделал. Первая задача — нарисовать схему для кино. Вторая задача — сделать "
        "проект для МВД. Третья задача — сделать исполнительную документацию для объекта, четвёртая — позвонить подрядчику")
e = stub(H("У меня на сегодня и на завтра пять задач.", "Хорошо, давайте запишем. Какие это задачи?"))
E.Engine.handle_text(e, DICT, False, True, None, dur=25.0)
ok(("ask", DICT) in e.calls, "Лира спросила «какие задачи?» — 25-секундная диктовка без имени уходит ей, а не пропадает")
e = stub(H("У меня на сегодня и на завтра пять задач.", "Поняла. Напоминание при этом не поставлено."))
E.Engine.handle_text(e, DICT, False, True, None, dur=25.0)
ok(("ask", DICT) in e.calls, "человек сам объявил «пять задач» — его длинное продолжение тоже мне")
ROOM = ("ну а он ему говорит что завтра опять придётся ехать на дачу потому что там трубы и вообще всё надо проверять а "
        "потом ещё в магазин заехать и маме позвонить чтобы она не волновалась и вообще")
e = stub(H("Какая погода?", "В Минске плюс два, облачно."))
E.Engine.handle_text(e, ROOM, False, True, None, dur=20.0)
ok(not any(c[0] == "ask" for c in e.calls), "после обычного ответа длинный разговор рядом — как раньше, без ответа")

print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
