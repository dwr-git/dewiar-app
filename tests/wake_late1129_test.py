"""Голос на Ubuntu (владелец 29.11): «говорю „Лира“ — слышу звук, что она слышит… второго звука, что уже не слушает, нет»;
«„Лира как дела“ — звук срабатывает, а в ответ ничего». Причина: короткое «Лира» кончилось раньше, чем быстрый слух выдал
имя, и сверку он назначал СЛЕДУЮЩЕЙ фразе (utt_id + 1). Имя подтверждала прошлая фраза, а ожидание оставалось — следующая
(«как дела») шла на сверку имени, имени в ней нет → вопрос пропадал с «отбоем»; молчали — не звучало ничего.
Теперь: сверяем фразу с именем, подтвердилось — следующая фраза вопрос; не подтвердилось или сверять нечего 8 с — «отбой»."""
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
    e.calls, e.states, e.asked, e.events, e.tones = [], [], [], [], []
    e.health_use = lambda w, n=1: e.calls.append(w)
    e.stopping = threading.Event()
    e.check_q, e.stt_q = Q(e), queue.Queue()
    e._stop_check = lambda *a: None
    e._check_voiceprint = lambda *a: False
    it = iter(texts)
    checker = SimpleNamespace(name="GigaAM", transcribe=lambda pcm: next(it))
    e.wake_checker = lambda: checker
    e.current_stt = lambda: checker
    e.barge_done, e.meeting, e.status = {}, [], {"aec": False}
    e.aliases = {"lira": ["лира"]}
    e.personas = SimpleNamespace(wake_map=lambda kids=False: {"лира": "lira"})
    e.s = SimpleNamespace(get=lambda *k, default=None: {("persona",): "lira"}.get(k, default))
    e.emit = lambda kind, **k: e.events.append(kind)
    e.set_state = lambda st: e.states.append(st)
    e.handle_text = lambda t, w, f, forced=None, dur=None: e.asked.append(t)
    e.interrupt = lambda *a, **k: None
    e.play_tone = lambda k: e.tones.append(k)
    e._chatter = collections.deque(maxlen=20)
    e.state, e.wake_time, e._vosk_wake_word = "idle", 5.0, "лира"
    return e


pcm = lambda s: b"\0\0" * int(16000 * s)
# 1) «Лира» (фраза 3), быстрый слух выдал имя после её конца → ждал фразу 4; потом «как дела» (фраза 4)
e = make(["Лира"])
e.vosk_wake_check, e._wake_soft_tone = 4, time.monotonic() - 1
e.check_q.put(("utt", pcm(0.7), 3)); e.check_q.put(("utt", pcm(1.0), 4))
E.Engine._check_worker(e)
ok(e.asked == ["Лира"] and "wake_ok" in e.calls and e.vosk_wake_check == -1, f"имя подтвердилось в той фразе, где оно было: {e.asked} {e.calls}")
ok(e.stt_q.qsize() == 1 and "dismiss" not in e.tones and "wake_no" not in e.calls, "«как дела» после имени — вопрос, а не сверка имени (без «отбоя»)")

# 2) быстрый слух ослышался: в прошлой фразе имени нет → «отбой», ожидание снято
e = make(["вчера в театре сломалась скрипка"])
e.vosk_wake_check, e._wake_soft_tone = 4, time.monotonic() - 1
e.check_q.put(("utt", pcm(2.0), 3))
E.Engine._check_worker(e)
ok(e.vosk_wake_check == -1 and "wake_no" in e.calls and e.tones == ["dismiss"], f"не подтвердилось — «отбой»: {e.tones} {e.calls}")

# 3) «Лира, как дела» целиком, имя пришло поздно — вопрос идёт, а следующую фразу вопросом не считаем
e = make(["Лира, как дела"])
e.vosk_wake_check, e._wake_soft_tone = 4, time.monotonic() - 1
e.check_q.put(("utt", pcm(1.6), 3))
E.Engine._check_worker(e)
ok(e.asked == ["Лира, как дела"] and getattr(e, "_wake_follow_uid", -1) == -1, "вся фраза — вопрос; следующая чужая фраза — не вопрос")

# 4) сверять нечего 8 с — «отбой» в потоке слуха
src = (ROOT / "core/ears_listen.py").read_text(encoding="utf-8")
ok("now - soft_at > 8" in src and 'self._wake_count("wake_no")' in src, "«слушаю» прозвучало, а фраза не пришла — через 8 с «отбой»")
print("—" * 40)
print("Провалов:", len(fails))
sys.exit(1 if fails else 0)
