"""№1584 (25.12, владелец, Ubuntu): «слышу звук реакции, диктую напоминание — и слышу звук отбоя». «Лира» сказано отдельно, точная модель ослышала
его раньше, чем имя выдал быстрый слух, — и сверяли СЛЕДУЮЩУЮ фразу («напомни…»), где имени нет. Теперь сверяем само имя: сходится — следующая
фраза вопрос; нет — «отбой» сразу. Зовут снова и снова — верим быстрому слуху; вокруг разговор — нет."""
import collections, os, queue, sys, threading, time
from pathlib import Path
from types import SimpleNamespace
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import engine as E  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


class Q(queue.Queue):
    def __init__(self, e):
        super().__init__(); self.e = e

    def get(self, *a, **k):
        if self.empty():
            self.e.stopping.set()
            return ("stop", b"", -5)
        return super().get(*a, **k)


def make(texts):
    e = E.Engine.__new__(E.Engine)
    e.calls, e.asked, e.tones, e.heard = [], [], [], []
    e.health_use = lambda w, n=1: e.calls.append(w)
    e.stopping = threading.Event(); e.check_q, e.stt_q = Q(e), queue.Queue()
    e._stop_check = lambda *a: None; e._check_voiceprint = lambda *a: False
    it = iter(texts)

    def tr(pcm):
        e.heard.append(len(pcm) / 32000); return next(it)
    checker = SimpleNamespace(name="GigaAM", transcribe=tr)
    e.wake_checker = lambda: checker; e.current_stt = lambda: checker
    e.barge_done, e.meeting, e.status = {}, [], {"aec": False}
    e.aliases = {"lira": ["лира"]}; e.personas = SimpleNamespace(wake_map=lambda kids=False: {"лира": "lira"})
    e.s = SimpleNamespace(get=lambda *k, default=None: {("persona",): "lira"}.get(k, default))
    e.emit = lambda kind, **k: None; e.handle_text = lambda t, w, f, forced=None, dur=None: e.asked.append(t)
    e.interrupt = lambda *a, **k: None; e.play_tone = lambda k: e.tones.append(k)
    e._chatter = collections.deque(maxlen=20); e.vosk_wake_check, e.utt_id, e._wake_soft_tone = -1, 3, 0.0
    e.state, e.wake_time, e._vosk_wake_word, e.hold, e.switch_persona = "idle", 5.0, "лира", None, lambda pid: None

    def st(x):
        e.state = x
    e.set_state = st
    return e


def go(e):
    e.stopping.clear(); E.Engine._check_worker(e)


def spot(e):
    """Быстрый слух выдал имя, фразы сейчас нет (как в ears_listen)."""
    e.vosk_wake_check = e.utt_id + 1; e._wake_soft_tone = time.monotonic() - 1
    e.check_q.put(("name", pcm(2.5), e.utt_id + 1))


pcm = lambda s: b"\0\0" * int(16000 * s)  # noqa: E731
# как у владельца: «Лира» (фраза 3) точная модель услышала «Лера» и отбросила; потом быстрый слух выдал имя; человек диктует (фраза 4)
for word in ("Лера.", "Ира", "Лиру", "Лира"):
    e = make([word]); e.check_q.put(("utt", pcm(0.7), 3)); go(e)
    if word == "Лира":
        ok(e.asked == ["Лира"], "точная модель сама узнала имя — как было"); continue
    spot(e); go(e)
    ok(e.state == "listening" and "wake_ok" in e.calls and "dismiss" not in e.tones and e.vosk_wake_check == -1 and len(e.heard) == 1,
       f"«{word}» и быстрый слух сошлись — слушаю вопрос, без второй проверки: {e.state} {e.calls} {e.tones}")

# человек уже начал диктовать, пока сверяли: фраза 4 ждёт в очереди — это вопрос
e = make(["Лера"]); e.check_q.put(("utt", pcm(0.7), 3)); go(e); spot(e); e.utt_id = 4; e.check_q.put(("utt", pcm(4.5), 4)); go(e)
ok(e.stt_q.qsize() == 1 and e.stt_q.get()[3] == "lira" and "wake_no" not in e.calls and "dismiss" not in e.tones, f"«напомни…» следом — вопрос, а не «отбой»: {e.calls} {e.tones}")

# фразу с именем слух не выделил (тихо) — сверяем звук последних секунд
e = make(["Лира"]); spot(e); go(e)
ok(e.state == "listening" and e.heard == [2.5], f"тихое «Лира» без фразы — проверяем сам звук: {e.state} {e.heard}")

# ослышался: в комнате сказали другое — «отбой» сразу, до диктовки
e = make(["вчера смотрели фильм про войну и мир"]); spot(e); go(e)
ok(e.state == "idle" and e.tones == ["dismiss"] and "wake_no" in e.calls and e.vosk_wake_check == -1, f"не имя — «отбой» сразу: {e.tones} {e.calls}")

# зовут второй раз подряд, точная модель всё не слышит — верим; в комнате разговор — нет; через минуту — снова с начала
e = make(["окно", "стол там"]); spot(e); go(e); e.utt_id += 1; spot(e); go(e)
ok(e.state == "listening" and e.calls.count("wake_no") == 1, f"второй раз за 40 с — откликаюсь: {e.state} {e.calls}")
e = make(["окно", "стол там"]); spot(e); go(e); e._chatter.extend([time.monotonic()] * 5); e.utt_id += 1; spot(e); go(e)
ok(e.state == "idle", "вокруг разговор — быстрому слуху не верим и со второго раза")
e = make(["окно", "стол там"]); spot(e); go(e); e._wake_no_at = [time.monotonic() - 60]; e.utt_id += 1; spot(e); go(e)
ok(e.state == "idle", "прошлый зов был давно — не считается")
# длинная фраза без имени: с третьего раза, со второго — нет
e = make(["какая сегодня погода в Минске и будет ли дождь"]); e._wake_no_at = [time.monotonic()]; e.vosk_wake_check = 3; e.check_q.put(("utt", pcm(4), 3)); go(e)
ok(e.stt_q.empty() and "wake_no" in e.calls, "длинная фраза без имени со второго раза — ещё нет")

src = (ROOT / "core/ears_listen.py").read_text(encoding="utf-8")
ok('self.check_q.put(("name"' in src and "if not in_speech and self.check_q.empty():" in src, "слух отправляет на сверку само имя, когда фразы нет")
ok("maxlen=80" in (ROOT / "core/engine.py").read_text(encoding="utf-8"), "в памяти — последние 2,5 с звука")
print("Провалов:", len(fails))
sys.exit(1 if fails else 0)
