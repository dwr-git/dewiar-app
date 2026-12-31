"""Владелец, 02.12, 20:22: «„Лира, включи музыку“ — спрашивает какую. Отвечаю — а она спросила и не слушает. Снова
прошу — опять спрашивает и опять не слушает». Быстрый ответ без модели («Какую музыку включить? …») после озвучки ставил
«жду имя» — ответ без имени не слышали. Теперь быстрый ответ-вопрос открывает «ваша очередь» (не меньше 8 с), как ответ
модели; утверждение («Включаю «Рок FM».») — нет; микрофон выключен или фразу перебили — тоже нет. И весь путь:
«включи музыку» → вопрос → «рок» без имени (как продолжение разговора) → играет станция с роком."""
import os, sys, threading, time, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import engine_base as EB  # noqa: E402
import acts_quick as AQ  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


class S:
    def get(self, a, k=None):
        return {"audio": {"follow_up_seconds": 6}}.get(a, {}).get(k) if k else None


def eng(**kw):
    e = types.SimpleNamespace(s=S(), history=[], turn=None, turn_n=0, _turn_lock=threading.Lock(), states=[], follow_up_until=0.0, **kw)
    e.radio = kw.get("radio")
    e._g = lambda m: m
    e.emit = lambda *a, **k: None
    e._conv_after = lambda **k: None
    e._cancel_locked = lambda: None
    e.set_state = lambda st: e.states.append(st)
    e._speak_worker = lambda turn, q: (time.sleep(0.05), setattr(e, "spoke", True))
    e.say = types.MethodType(AQ.QuickMixin._say_quick, e)
    return e


def run(e, msg):
    e.say(msg, "включи музыку")
    for _ in range(100):
        if e.states:
            break
        time.sleep(0.02)
    return e.states[-1] if e.states else None


e = eng()
st = run(e, "Какую музыку включить? Например: поп, рок, джаз — или скажите название станции.")
left = e.follow_up_until - time.monotonic()
ok(st == "listening" and 7 <= left <= 8.5 and e._invited_until > e.follow_up_until, f"спросила — слушает ответ без имени: {st}, ещё {left:.1f} с")
e = eng(radio=types.SimpleNamespace(playing=True, station={"name": "Рок FM"}))
ok(run(e, "Включаю «Рок FM».") == "idle" and e.follow_up_until == 0.0, "включила музыку — разговор не держит: в микрофоне песня, а не человек")
e = eng()
st = run(e, "Сейчас 23:47.")
left = e.follow_up_until - time.monotonic()
ok(st == "listening" and 5 <= left <= 6.5 and not getattr(e, "_invited_until", 0),
   f"ответила без модели («Сейчас 23:47») — разговор держит, как ответ модели («ваша очередь» {left:.1f} с; «Базовый разговор» 02.12)")
e = eng()
e.say = types.MethodType(lambda self, m, s_: AQ.QuickMixin._say_quick(self, m, s_, then=lambda: None), e)
ok(run(e, "Пожалуйста!") == "idle", "«спасибо» → «пожалуйста» и сон — разговор не держит")
e = eng(muted=True)
ok(run(e, "Какую музыку включить?") == "idle", "микрофон выключен — «ваша очередь» не открывается")
e = eng(_echo_until=time.monotonic() + 30)
ok(run(e, "Какую музыку включить?") == "idle", "без шумоподавления хвост своей речи ещё слышен — не открываем (как у ответа модели)")
src = (ROOT / "core/engine_music.py").read_text(encoding="utf-8")
ok(src.count('self._say_quick("Какую музыку включить?') == 1 and src.count('self._say_quick("Что включить?') == 1,
   "оба вопроса про музыку — быстрым ответом, значит, теперь и с «ваша очередь»")
ok('if op == "ask" and asked or op == "ask" and re.search(' in src, "спросили, а человек снова «включи музыку» — играет последняя станция, второй раз не спрашиваем")

# ---------- ответ модели с вопросом (владелец 02.12, 20:25: «если Лира спрашивает — она должна слушать ответ») ----------
import engine_answer as EA  # noqa: E402


class S2:
    def __init__(self, sec): self.sec = sec
    def get(self, a, k=None):
        return {"audio": {"follow_up_seconds": self.sec, "turn_tone": False}, "llm": {}}.get(a, {}).get(k) if k else "lira"


def fin(full, sec, **tk):
    e = types.SimpleNamespace(s=S2(sec), history=[], _echo_until=0.0, follow_up_until=0.0, _turn_lock=threading.Lock(), states=[], ev=[])
    e._conv_after = e._pause_ok = lambda **k: None
    e.emit = lambda t, **k: e.ev.append(t)
    e.play_tone = lambda *a: None
    e.set_state = lambda st: e.states.append(st)
    turn = types.SimpleNamespace(full=full, via=None, cancel=threading.Event(), t0=time.monotonic(), **tk)
    e.turn = turn
    EA.AnswerMixin._turn_finish(e, turn, "вопрос")
    return e


e = fin("Какую музыку включить — рок или джаз?", 0)
ok(e.states[-1:] == ["listening"] and e.follow_up_until - time.monotonic() >= 7, f"модель спросила, а «сколько ждать» — 0: всё равно слушает ответ ≥ 8 с: {e.states}")
ok(getattr(e, "_invited_until", 0) > e.follow_up_until, "ответ на её вопрос принимается и длинным (как после имени)")
e = fin("Готово, включила джаз.", 0)
ok(e.states[-1:] == ["idle"], "без вопроса и с «не ждать» — разговор закрыт, как выбрано")
e = fin("Какую музыку включить?", 0, typed=True)
ok(e.states[-1:] == ["idle"], "вопрос набран текстом — микрофон не открываем")
print("ИТОГ:", "всё прошло" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
