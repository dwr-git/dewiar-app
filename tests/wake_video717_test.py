"""№717 (14.11): «смотрю видео на YouTube — он включается, записывает часть голосового от видео, я его останавливаю — он
опять включается». По журналу: «Имя посреди долгого звука (10,7 с)… (16,5 с)» — «агент», «Оскар», «Патрик» звучали в ролике.
Теперь имя посреди сплошной речи дольше 6 с, когда есть точная модель, — не отклик сразу, а проверка (имя должно звучать
обращением в начале фразы). Короче 6 с или без точной модели — как раньше: слушаю с имени."""
import collections, os, queue, sys, threading, time
from pathlib import Path
from types import SimpleNamespace
import numpy as np
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import engine as E  # noqa: E402


def run(sound_s, checker, verify=None, noisy=False):
    e = E.Engine.__new__(E.Engine)
    e.calls, e.tones = [], []
    e.play_tone = lambda k: e.tones.append(k)
    e.s = SimpleNamespace(get=lambda *k, default=None: {("audio", "end_silence_ms"): 650, ("audio", "barge_in"): "smart",
                                                        ("audio", "wake_verify"): verify}.get(k, default))
    e.health_use = lambda *a: e.calls.append(a)
    e.stopping, e.restart_audio, e.muted, e.state = threading.Event(), threading.Event(), False, "idle"
    e.status, e.meeting, e.alarm, e.utt_id, e.wake_time = {"aec": True}, [], None, 7, 0.0
    e._listen_peak = e._listen_vad = 0.0
    e._pending_media_stop, e.check_q, e.stt_q = 0.0, queue.Queue(), queue.Queue()
    e.radio = SimpleNamespace(playing=False)
    e._meeting_ignores = lambda p: False
    e._noisy = lambda: noisy
    e.wake_checker = lambda: checker
    e._level = lambda *a: None
    e.interrupt = lambda *a, **k: None
    e.emit = lambda *a, **k: None
    e.vosk_wake_check, e._vosk_wake_word = -1, ""
    e.follow_up_until, e.pending_confirm, e._said, e._spoke_until = 0.0, None, collections.deque(maxlen=40), 0.0
    got = []
    e._on_utterance = lambda pcm, t0, now: got.append(len(pcm) / 2 / 16000)
    frames = int(sound_s / E.FRAME_S)
    name_at = frames - int(0.4 / E.FRAME_S)
    total = frames + int(2.0 / E.FRAME_S)
    st = {"i": 0}

    def read():
        i = st["i"]; st["i"] += 1
        if i >= total:
            e.stopping.set()
            return b"\0" * (E.FRAME * 2)
        return (np.random.default_rng(i).normal(0, 2000, E.FRAME)).astype(np.int16).tobytes() if i < frames else b"\0" * (E.FRAME * 2)
    e.capture = SimpleNamespace(read=read)
    e.vad = SimpleNamespace(prob=lambda f: 0.9 if st["i"] <= frames else 0.05, reset=lambda: None)
    e.spotter = SimpleNamespace(feed=lambda f: [("wake", "агент")] if st["i"] == name_at else [], rec=SimpleNamespace(Reset=lambda: None), last_final=None)
    e.set_state = lambda s_: setattr(e, "state", s_)
    e.wav_input = None
    e._mic_ring = collections.deque(maxlen=40)
    e._quiet_until = 0.0
    e.hold = None
    E.Engine._listen(e)
    return e, got


GIGA = SimpleNamespace(name="GigaAM", ready=True)
e, got = run(16.5, GIGA)
ok(e.state == "idle" and e.tones == [] and e.vosk_wake_check not in (-1, None) and e._vosk_wake_word == "агент",
   f"«агент» посреди 16 с речи из видео — не откликаюсь сразу, проверит точная модель: {e.state}, {e.tones}")
ok(got and got[0] < 3.0, f"на проверку — фраза с имени, а не 16 с ролика ({got[0] if got else '—'})")
e, got = run(4.0, GIGA, verify=False)
ok(e.state == "listening" and e.tones == ["wake"] and e.vosk_wake_check == -1, "проверка выключена: имя после 4 с звука — слушаю сразу, как раньше")
# 19.11 (владелец: «десяток ложных срабатываний за день»): по умолчанию каждое имя от быстрого слуха проверяет точная модель.
# 21.11 (владелец: «команда проваливается в тишину… звук сразу после имени, а сверка пусть идёт после»): сигнал «слушаю» —
# на паузе после имени, ещё до подтверждения; состояние — после проверки
e, got = run(4.0, GIGA)
ok(e.state == "idle" and e.tones == ["wake"] and e.vosk_wake_check not in (-1, None) and ("wake_spot",) in e.calls,
   f"имя после 4 с звука — сигнал сразу, «слушаю» — после проверки точной моделью: {e.state}, {e.tones}")
ok(getattr(e, "_wake_tone_at", 0) > 0, "время сигнала запомнено — после подтверждения он не повторится (listen_for_command)")
# 22.11 (владелец: «как в умных колонках — два звука: при ложном срабатывании нужен второй звук отбоя, иначе нет ощущения,
# что всё закончилось»): «слушаю» прозвучало до сверки, а точная модель имя не подтвердила — «отбой»
ok(getattr(e, "_wake_soft_tone", 0) > 0, "сигнал до сверки запомнен — если не подтвердится, прозвучит «отбой»")
E.Engine._wake_dismiss(e)
ok(e.tones == ["wake", "dismiss"] and not e._wake_soft_tone, f"не подтвердилось — второй звук, «отбой»: {e.tones}")
E.Engine._wake_dismiss(e)
ok(e.tones == ["wake", "dismiss"], "«отбой» — один раз")
import audio_io as AU  # noqa: E402
ok(len({AU.tone(k) for k in ("wake", "dismiss", "sleep", "turn")}) == 4, "«отбой» на слух отличается от «слушаю», «сплю» и «ваша очередь»")
src = (ROOT / "core/ears_name.py").read_text(encoding="utf-8")
w = src[src.index("от быстрого слуха не подтвердилось — это не обращение"):][:600]
ok("self._wake_dismiss()" in w and "self._wake_soft_tone = 0.0                  # подтвердилось" in src,
   "«отбой» — при «не подтвердилось»; подтвердилось — «отбоя» не будет")
e, got = run(4.0, GIGA, noisy=True)
ok(e.state == "idle" and e.tones == [], f"вокруг разговор — сигнала до проверки нет (там быстрый слух ошибается чаще): {e.tones}")
E.Engine._wake_dismiss(e)
ok(e.tones == [], "сигнала не было (вокруг разговор) — и «отбоя» нет")
ok(got and got[0] < 3.0, f"и на проверку — фраза с имени ({got[0] if got else '—'})")
e, got = run(16.5, None)
ok(e.state == "listening", "нечем проверить (нет точной модели) — как раньше, слушаю с имени")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
