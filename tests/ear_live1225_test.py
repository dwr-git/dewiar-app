"""№1584 (25.12): слух целиком и в настоящем времени — настоящие _listen, _on_utterance, _check_worker, _stt_worker, handle_text; подставные только
микрофон, «это речь», быстрый слух, текст точной модели и сам ответ. «Лира» — пауза — просьба: вопрос доходит, даже если заговорили до конца
сверки имени; разговор рядом, видео, созвон, удержание — не мешают. (Стенд — рецензия 1.2.24.)"""
import logging, os, sys, tempfile, threading, time, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp()); (tmp / "Documents").mkdir()
os.environ.update(HOME=str(tmp), USERPROFILE=str(tmp), XDG_CONFIG_HOME=str(tmp / ".config"), DEWIAR_CONFIG_DIR=str(tmp / "c"), DEWIAR_STATE_DIR=str(tmp / "s"),
                  DEWIAR_WORKSPACE=str(tmp / "Documents/Dewiar"), http_proxy="http://127.0.0.1:9", https_proxy="http://127.0.0.1:9", HTTP_PROXY="http://127.0.0.1:9", HTTPS_PROXY="http://127.0.0.1:9")
sys.path.insert(0, str(ROOT / "core"))
import numpy as np  # noqa: E402
import engine as E  # noqa: E402
from personas import Personas  # noqa: E402
from settings import Settings  # noqa: E402
logging.disable(logging.CRITICAL)
fails, FS, FR = [], E.FRAME_S, E.FRAME


def ok(c, m):
    print(("✅ " if c else "❌ ") + m, flush=True)
    if not c:
        fails.append(m)


class Bus:
    def __getattr__(self, n):
        return lambda *a, **k: None


e = E.Engine(Settings(), Personas(), Bus(), null_player=True, server=True)
L = []
e.play_tone = lambda k, *a, **kw: L.append(k)
e.ask = lambda t, *a, **k: (L.append(("вопрос", t, e.s.get("persona"))), e.set_state("idle"))
e.aliases = {p["id"]: p.get("aliases") or p.get("wake") or [p["name"]] for p in e.personas.all() if not p.get("kids")}
e._run_turn = lambda *a, **k: None


def run(segs, wakes, total, delay=0.2, at=()):
    """segs: [(с, по, текст точной модели; «~» — слух не считает это речью)], wakes: [(когда, имя)] быстрого слуха, at: [(когда, действие)] -> события"""
    L.clear(); e.s.update({"persona": "lira"}); e.history.clear()
    for q in (e.check_q, e.stt_q):
        while not q.empty():
            q.get_nowait()
    e.restart_audio.clear(); e._mic_ring.clear(); e._chatter.clear()
    for k, v in dict(muted=False, state="idle", vosk_wake_check=-1, _wake_no_at=[], _wake_soft_tone=0.0, _wake_tone_due=0.0, _wake_tone_at=0.0, _wake_follow_uid=-1, _name_heard=None,
                     wake_time=0.0, follow_up_until=0.0, hold=None, _invited_until=0.0, _last_final=None, last_speak_end=0.0, _quiet_until=0.0, meeting=[]).items():
        setattr(e, k, v)
    n, i, t_0, W, A = int(total / FS), [0], time.monotonic(), sorted(wakes), sorted(at, key=lambda x: x[0])
    seg = lambda t: next((k + 1 for k, s in enumerate(segs) if s[0] <= t < s[1]), 0)  # noqa: E731

    def read():
        k = i[0]; i[0] += 1; t = k * FS
        while time.monotonic() - t_0 < t:
            time.sleep(0.004)
        if A and t >= A[0][0]:
            A.pop(0)[1]()
        if k >= n:
            e.restart_audio.set(); return b"\0\0" * FR
        return np.full(FR, seg(t) * 700, dtype=np.int16).tobytes()

    def tr(pcm):
        time.sleep(delay); a = np.frombuffer(pcm, dtype=np.int16) // 700; out = []
        for v in a[::FR]:
            if v and (not out or out[-1] != v):
                out.append(int(v))
        return " ".join(segs[v - 1][2].lstrip("~") for v in out if (a == v).sum() > 0.12 * 16000)
    ck = types.SimpleNamespace(name="Точная", transcribe=tr, ready=True)
    e.wake_checker = lambda: ck; e.current_stt = lambda: ck; e._lang2 = lambda p, t: t; e._stt_timing = lambda *a: None
    e.capture = types.SimpleNamespace(read=read, close=lambda: None)
    loud = lambda f: (lambda v: v and not segs[v - 1][2].startswith("~"))(np.frombuffer(f, dtype=np.int16)[0] // 700)  # noqa: E731
    e.vad = types.SimpleNamespace(prob=lambda f: 0.9 if loud(f) else 0.02, reset=lambda: None)

    def feed(_f):
        t, o = (i[0] - 1) * FS, []
        while W and t >= W[0][0]:
            o.append(("wake", W.pop(0)[1]))
        return o
    e.spotter = types.SimpleNamespace(feed=feed, feed_stop_only=lambda f: None, rec=types.SimpleNamespace(Reset=lambda: None), last_final=None)
    e._default_mic_moved = lambda: False; e._mic_zero_step = lambda *a: None; e._stop_check = lambda *a: None
    e.status["aec"] = True; e._end_frames = 20
    e._listen(); time.sleep(delay * 2 + 0.5)
    return list(L)


threading.Thread(target=e._stt_worker, daemon=True).start(); threading.Thread(target=e._check_worker, daemon=True).start()
asks = lambda r: [x[1] for x in r if isinstance(x, tuple)]  # noqa: E731
D, N = "Напомни завтра в девять купить молоко", "~Лера"

r = run([(1, 1.6, "Лера"), (4, 6, D)], [(2.8, "лира")], 8.5); ok(asks(r) == [D] and "dismiss" not in r and r.count("wake") == 1, f"имя ослышано и отброшено, выдано позже, потом диктовка: {r}")
for nm, seg, dl, tot in (("начал через полсекунды после сигнала, сверка 1 с", (3.3, 5.3, D), 1.0, 7.5), ("сверка 2 с", (3.3, 5.8, D), 2.0, 9), ("просьба кончилась раньше сверки", (3.1, 3.7, "Напомни купить молоко"), 2.0, 8),
                         ("диктовка 9 с", (3.3, 12.3, "Напомни завтра купить молоко хлеб и позвонить маме"), 1.0, 14), ("не с глагола", (3.3, 5.3, "у меня завтра встреча в девять с Петей"), 1.0, 7.5)):
    r = run([(1.9, 2.5, N), seg], [(2.8, "лира")], tot, delay=dl); ok(asks(r) == [seg[2]] and "dismiss" not in r and "sleep" not in r[:-1], f"{nm}: {r}")
r = run([(1, 1.6, "Лера"), (2.5, 4.7, D)], [(2.8, "лира")], 7); ok(asks(r) == [D] and "dismiss" not in r, f"быстрый слух выдал имя, когда уже диктуют: {r}")
r = run([(1, 1.6, "Патрий"), (5, 7, "какая завтра погода")], [(2.8, "патрик")], 9.5); ok(r and ("вопрос", "какая завтра погода", "patrick") in r or any(isinstance(x, tuple) and x[2] != "lira" for x in r), f"звали другого — отвечает он: {r}")
r = run([(1, 1.6, "Окно"), (5, 5.6, "Окно"), (8, 10, D)], [(1.5, "лира"), (5.5, "лира")], 12.5); ok(asks(r) == [D] and r.count("dismiss") == 1, f"зовут второй раз — откликаюсь и слушаю: {r}")
r = run([(1, 2.4, "Лира, как дела")], [(1.5, "лира")], 5); ok(asks(r) == ["как дела"], f"без паузы — как раньше: {r}")
r = run([(1, 1.6, "Лира"), (4, 6, D)], [(1.5, "лира")], 8.5); ok(asks(r) == [D], f"имя вовремя, потом вопрос: {r}")
r = run([(1, 1.6, "Лера"), (24, 26, "купили хлеб и пошли домой вчера вечером")], [(2.8, "лира")], 28); ok(not asks(r), f"промолчал, разговор рядом позже — не вопрос: {r}")
V = ["вчера в театре показывали новую пьесу", "а потом мы пошли гулять по городу", "и встретили старых друзей у реки"]
r = run([(1, 6, V[0]), (8, 13, V[1]), (15, 20, V[2])], [(3, "лира"), (10, "лира"), (17, "лира")], 22); ok(not asks(r), f"видео рядом с похожим словом — молчу: {r}")
r = run([(1, 1.6, "Окно")], [(2.8, "лира")], 5, delay=1.2, at=[(3.2, lambda: e.hold_start())]); ok("dismiss" not in r, f"начали удержание во время сверки — «отбой» в диктовку не звучит: {r}"); e.hold = None
r = run([(1.9, 2.5, N)], [(2.8, "лира")], 6, delay=1.2, at=[(3.0, lambda: setattr(e, "meeting", ["Zoom"]))]); ok(r.count("wake") <= 1 and e.state == "idle", f"начался созвон — не слушаю: {r} {e.state}")
print("Провалов:", len(fails)); sys.stdout.flush()
os._exit(1 if fails else 0)
