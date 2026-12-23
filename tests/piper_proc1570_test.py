"""№1570 (23.12, Windows 10, новый человек, 1.2.17): «Ошибка в виджете: нет связи с ядром». Ядро падало с 0xC0000374 (порча
памяти в библиотеке) через 7 секунд после каждого запуска — на приветствии запасным голосом Piper; сторож поднимал его три
раза, оно снова здоровалось и снова падало. Класс: чужая библиотека голоса не должна ронять ядро (№323 — голос Windows,
№400, №895 — Piper). Теперь на Windows Piper — в своём процессе (tts.PiperProc, tts_worker.py --piper).
- звук, частота, темп и нужная модель доходят; две модели (русская и английская) — в одном процессе;
- процесс упал посреди фразы — ядро живо, исключение с кодом; второй раз — голос больше не берём до перезапуска, фразу
  говорит следующий голос; ошибка одной фразы — не падение;
- без работы процесс закрывается, следующая фраза поднимает его снова;
- включено на Windows, на Linux и Mac — как было."""
import os, sys, tempfile, time, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
os.environ.update(HOME=str(tmp), XDG_DATA_HOME=str(tmp / "d"), XDG_CONFIG_HOME=str(tmp / "c"), XDG_STATE_HOME=str(tmp / "s"))
FAILS = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        FAILS.append(m)


fake = tmp / "fake" / "piper"
fake.mkdir(parents=True)
(fake / "phonemize_espeak.py").write_text("ESPEAK_DATA_DIR = '/tmp'\n")
(fake / "__init__.py").write_text('''
import os, types
class SynthesisConfig:
    def __init__(self, length_scale=1.0): self.length_scale = length_scale
class PiperVoice:
    @staticmethod
    def load(m, config_path=None, espeak_data_dir=None):
        v = PiperVoice(); v.m = m
        open(os.environ["FAKE_LOG"], "a").write(f"{os.getpid()} {os.path.basename(m)}\\n")
        return v
    def synthesize(self, text, syn_config=None):
        if "плохая" in text: raise ValueError("плохой текст")
        if "умри" in text or "die" in text: os.abort()
        if "зависни" in text:
            import time; time.sleep(60)
        rate = 16000 if "en_" in self.m else 22050
        for part in (1, 2):
            yield types.SimpleNamespace(sample_rate=rate, audio_int16_bytes=bytes([part, 0]) * int(1000 * syn_config.length_scale))
''')
log = tmp / "loads.log"; log.write_text("")
os.environ["FAKE_LOG"] = str(log)
os.environ["PYTHONPATH"] = str(tmp / "fake") + os.pathsep + os.environ.get("PYTHONPATH", "")
sys.path.insert(0, str(tmp / "fake")); sys.path.insert(0, str(ROOT / "core"))
import tts  # noqa: E402
tts.VOICES_DIR = tmp / "voices"; tts.VOICES_DIR.mkdir()
RU, EN = "ru_RU-irina-medium", "en_US-amy-medium"
for v in (RU, EN):
    (tts.VOICES_DIR / f"{v}.onnx").write_bytes(b"x"); (tts.VOICES_DIR / f"{v}.onnx.json").write_text("{}")

os.environ.pop("DEWIAR_PIPER_PROC", None)
name = os.name
try:
    tts.os = types.SimpleNamespace(**{k: getattr(os, k) for k in dir(os) if not k.startswith("__")}); tts.os.name = "nt"
    win = tts.PiperTTS.apart(); tts.os.name = "posix"; lin = tts.PiperTTS.apart()
finally:
    tts.os = os
ok(win and not lin and os.name == name, "на Windows Piper — в своём процессе, на Linux и Mac — как было")

os.environ["DEWIAR_PIPER_PROC"] = "1"
p = tts.PiperTTS()
say = lambda text, vid=RU, **kw: list(p.synth(text, {"piper": vid}, **kw))
got = say("Привет!")
ok(got == [(22050, b"\1\0" * 1000 + b"\2\0" * 1000)], f"звук и частота дошли: {[(r, len(b)) for r, b in got]}")
ok(len(say("Быстрее", speed=2.0)[0][1]) == 2000, "темп доходит до голоса")
ok(say("Hello", EN, norm=False)[0][0] == 16000, "английский голос — своя модель и частота")
pids = {x.split()[0] for x in log.read_text().split("\n") if x}
ok(len(pids) == 1 and str(os.getpid()) not in pids and len(log.read_text().split("\n")) == 3, "обе модели — в одном отдельном процессе, каждая загружена раз")


def fails(text):
    try:
        say(text); return ""
    except RuntimeError as e:
        return str(e)


e = fails("плохая фраза")
ok("плохой текст" in e and p.falls == 0 and p.usable(RU), f"ошибка одной фразы — не падение: {e}")
e = fails("умри")
ok("код" in e and p.falls == 1 and p.usable(RU), f"процесс упал — ядро живо, код в тексте: {e}")
ok(say("Снова тут")[0][0] == 22050, "следующая фраза поднимает процесс заново")
fails("умри")
ok(p.falls == 2 and p.has(RU) and not p.usable(RU), "упал второй раз — до перезапуска этот голос не берём (и заново не качаем)")

# цепочка голосов: Piper не берём — говорит голос Windows, а не тишина; английское — тем же голосом, что и русское
from engine_remote import RemoteMixin  # noqa: E402
sysv = types.SimpleNamespace(name="Голос Windows", available=lambda: True, synth=lambda t, v, s: iter([(22050, b"w" * 10)]))
me = RemoteMixin.__new__(RemoteMixin)
me.s = types.SimpleNamespace(get=lambda *k, **kw: {"engine": "vosk"}.get(k[-1]))
me.tts_remote, me.vosk_tts, me.espeak, me.piper = None, types.SimpleNamespace(ready=False, error=""), sysv, p
ok([x.name for x in me._engines_for_speech({"piper": RU})] == ["Голос Windows"], "после двух падений — голос Windows")
ok(b"".join(b for _, b in me._synth_mixed(sysv, "Скажи How are you today, пожалуйста", {"piper": RU, "_gender": "female"}, 1.0)).strip(b"w") == b"", "английские слова — тоже им")
me.piper = tts.PiperTTS()
ok([x.name for x in me._engines_for_speech({"piper": RU})] == ["Piper", "Голос Windows"], "новый запуск — Piper снова первый запасной")

# без работы процесс закрывается
q = me.piper; tts.PiperProc.IDLE = 2.0
list(q.synth("Раз", {"piper": RU})); child = q.proc.p
ok(child.poll() is None, "после фразы процесс наготове")
end = time.monotonic() + 15
while q.proc.p is not None and time.monotonic() < end:
    time.sleep(0.1)
ok(q.proc.p is None and child.wait(3) is not None, "без работы — закрыт, память свободна")
ok(list(q.synth("Два", {"piper": RU}))[0][0] == 22050 and q.falls == 0, "следующая фраза — снова в строю, падением это не считается")

tts.PiperProc.IDLE = 300
# ревью 1.2.18: слух и Vosk ещё грузятся (общий замок тяжёлых загрузок занят) — приветствие Piper их не ждёт
import ortcfg, threading  # noqa: E402,E401
r = tts.PiperTTS(); t0 = time.monotonic()
with ortcfg.HEAVY:
    th = threading.Thread(target=lambda: list(r.synth("Привет", {"piper": RU})), daemon=True); th.start(); th.join(30)
ok(not th.is_alive(), f"пока грузятся слух и основной голос, Piper говорит сразу ({time.monotonic() - t0:.1f} с)")

# завис, а не упал — закрываем и говорим другим голосом
r.proc.limit = 3.0; t0 = time.monotonic()
try:
    list(r.synth("зависни", {"piper": RU})); e = ""
except tts.VoiceDown as x:
    e = str(x)
ok(e and time.monotonic() - t0 < 20 and r.falls == 1, f"завис — закрыт за {time.monotonic() - t0:.1f} с, это падение: {e}")

# Piper — основной голос: процесс наготове
r.keep = True; r.proc.limit = 90; r.proc.IDLE = 0.2; list(r.synth("Раз", {"piper": RU})); time.sleep(0.8)
ok(r.proc.p is not None and r.proc.p.poll() is None, "Piper — основной голос: после паузы процесс наготове")
r.proc.close()

# падает уже при запуске — тоже падение
real = tts.PiperProc._start
tts.PiperProc._start = lambda self: (_ for _ in ()).throw(RuntimeError("не запустился"))
r = tts.PiperTTS()
for _ in (1, 2):
    try:
        list(r.synth("Раз", {"piper": RU}))
    except tts.VoiceDown:
        pass
tts.PiperProc._start = real
ok(r.falls == 2 and not r.usable(RU), "не запускается — два раза и больше не пробуем")

# весь путь речи: упал посреди ответа — ту же фразу и дальше говорит следующий голос, ничего не пропадает
import queue  # noqa: E402
from engine import Engine  # noqa: E402


class Player:
    rate = 22050

    def start(self, x): self.rate = x
    def write(self, b): return True
    def finish(self): pass


def talk(sentences, main="vosk", vosk=None):
    said = []

    class V:
        def __init__(self, name): self.name = name
        def available(self): return True
        def synth(self, t, v, s):
            said.append((self.name, t.strip())); yield 22050, b"w\0" * 100
    me = Engine.__new__(Engine)
    me.s = types.SimpleNamespace(get=lambda *k, **kw: {("tts", "engine"): main, ("tts", "speed"): 1.0}.get(k))
    me.notes, me.piper, me.espeak, me.tts_remote = [], tts.PiperTTS(), V("Windows"), None
    me.vosk_tts = V("Vosk"); me.vosk_tts.ready, me.vosk_tts.error = bool(vosk), ""
    real_synth = me.piper.synth

    def spy(t, *a, **kw):
        got = list(real_synth(t, *a, **kw)); said.append(("Piper", t.strip())); yield from got
    me.piper.synth = spy
    me._voice_cfg = lambda: {"piper": RU, "_gender": "female"}; me._output_muted = lambda: False; me._fx_name = lambda v: "off"
    me.set_state = lambda s: None; me._wait_vosk_tts = lambda v: None; me.note = me.notes.append; me.player = Player(); me._said = []; me.null_player = True
    turn = types.SimpleNamespace(cancel=threading.Event(), spoken=[])
    qq = queue.Queue()
    for x in sentences + [None]:
        qq.put(x)
    me._speak_worker(turn, qq)
    if me.piper.proc: me.piper.proc.close()
    return said, me


said, me = talk(["Первая фраза.", "Вторая умри.", "Третья фраза."])
ok([n for n, _ in said] == ["Piper", "Windows", "Windows"] and "умри" in said[1][1], f"упал на второй фразе — её и третью сказал другой голос: {said}")
said, me = talk(["Герой сказал: you will die tomorrow, и ушёл."], vosk=True)
ok("Vosk" in {n for n, _ in said} and any("ушёл" in t for _, t in said) and not getattr(me, "_vosk_fails", 0), f"упал на английском куске — фразу дочитал голос персонажа: {said}")
said, me = talk(["Раз умри.", "Два."], main="piper", vosk=True)
me.piper.falls = 2
ok([x.name for x in me._engines_for_speech()] == ["Vosk", "Windows"], "Piper выбран основным, но падает, а Vosk готов — говорит Vosk")
me.vosk_tts.ready = False; me.espeak.available = lambda: False
ok(me._engines_for_speech() == [] and me._engines_for_speech() == [] and len(me.notes) == 1 and "отвечаю текстом" in me.notes[0], f"говорить нечем — человек узнаёт почему, один раз: {me.notes}")
q.proc.close()
print("\nИТОГ:", "всё прошло" if not FAILS else f"провалов {len(FAILS)}")
sys.exit(1 if FAILS else 0)
