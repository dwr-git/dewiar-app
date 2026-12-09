"""№1397 (09.12, тот же компьютер, что №1311, Windows 10, гарнитура picun B1 и микрофон Q9-1): «Ошибка в виджете: нет связи
с ядром» — ядро снова падало с 0xC0000374 (порча памяти): закрыли микрофон после «удержания», через секунду заговорил ответ,
или удержание прерывало звучащий ответ. PortAudio не терпит, чтобы один поток открывался, пока другой закрывается в
другом потоке: открытия шли под замком _SD_LOCK, а закрытия (микрофон, вывод голоса) — нет. Слой: любой вход в PortAudio
(открыть, запустить, остановить, закрыть, прервать) — под одним замком.
Проверка: подставной sounddevice замечает, если два потока одновременно внутри PortAudio; микрофон открывается и
закрывается в одном потоке, голос — в другом, по 40 раз."""
import os
import sys
import threading
import time
import types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
os.environ["DEWIAR_FAKE_DEFMIC"] = "2|Microphone (Q9-1)"
os.environ["DEWIAR_AUDIO_BACKEND"] = "sounddevice"
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


inside, overlap, calls = [0], [], [0]
guard = threading.Lock()


def pa(name):
    with guard:
        inside[0] += 1
        calls[0] += 1
        if inside[0] > 1:
            overlap.append(name)
    time.sleep(0.002)
    with guard:
        inside[0] -= 1


class Stream:
    def __init__(self, **k): pa("open")
    def start(self): pa("start")
    def stop(self): pa("stop")
    def close(self): pa("close")
    def abort(self): pa("abort")
    def write(self, b): return False


sd = types.ModuleType("sounddevice")
sd.RawInputStream = sd.RawOutputStream = Stream
sd.PortAudioError = type("PortAudioError", (Exception,), {})
sd._terminate = lambda: None
sd._initialize = lambda: None
sd.default = types.SimpleNamespace(device=[0, 0])
sd.query_devices = lambda *a: [{"name": "Microphone (Q9-1)", "hostapi": 0, "max_input_channels": 1, "max_output_channels": 0},
                               {"name": "Наушники (picun B1 Stereo)", "hostapi": 0, "max_input_channels": 0, "max_output_channels": 2}]
sys.modules["sounddevice"] = sd

import audio_io  # noqa: E402

audio_io.OUT_MARK[0] = None


def mic():
    for _ in range(40):
        c = audio_io.Capture(device="")
        c.open()
        c.close()


def voice():
    for _ in range(40):
        p = audio_io.Player(device="")
        p.start(22050)
        p.stop()


ts = [threading.Thread(target=mic), threading.Thread(target=voice)]
[t.start() for t in ts]
[t.join(60) for t in ts]
ok(calls[0] >= 40 * 7, f"оба потока работали с PortAudio: вызовов {calls[0]}")
ok(not overlap, f"PortAudio — по одному: микрофон и голос не входят в него одновременно (наложений {len(overlap)}: {overlap[:5]})")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
