"""№1311 (04.12, Windows 10, «нет связи с ядром»): ядро падало с 0xC0000374 (порча памяти) — 25 раз за три дня, последний —
на «удержании»: микрофон выключен, каждое нажатие открывало его заново, и каждое открытие перезапускало PortAudio
(Pa_Terminate/Pa_Initialize). Теперь PortAudio перезапускается, только когда Windows сменила микрофон по умолчанию (№134
работает как прежде), а не на каждое открытие."""
import os
import sys
import types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
os.environ["DEWIAR_FAKE_DEFMIC"] = "2|Microphone (Q9-1)"
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


log = {"init": 0}


class Stream:
    def __init__(self, **k): pass
    def start(self): pass
    def stop(self): pass
    def close(self): pass


sd = types.ModuleType("sounddevice")
sd.RawInputStream = Stream
sd.PortAudioError = type("PortAudioError", (Exception,), {})
sd._terminate = lambda: None
sd._initialize = lambda: log.__setitem__("init", log["init"] + 1)
sd.default = types.SimpleNamespace(device=[0, 0])
sd.query_devices = lambda *a: [{"name": "Microphone (Q9-1)", "hostapi": 0, "max_input_channels": 1, "max_output_channels": 0}]
sys.modules["sounddevice"] = sd

import audio_io  # noqa: E402

for _ in range(10):                                    # десять «удержаний» подряд: открыть — закрыть
    c = audio_io.Capture(device="")
    c.open()
    c.close()
ok(log["init"] == 1, f"тот же микрофон по умолчанию — PortAudio перезапущен один раз, а не на каждое открытие ({log['init']})")
os.environ["DEWIAR_FAKE_DEFMIC"] = "3|Headset (Sony WH-1000XM4)"   # Windows сделала главной гарнитуру
c = audio_io.Capture(device="")
c.open()
c.close()
ok(log["init"] == 2 and c.def_sig == (3, "Headset (Sony WH-1000XM4)"), "сменился микрофон по умолчанию — перечитали (№134)")
c = audio_io.Capture(device="")
c.open()
c.close()
ok(log["init"] == 2, "и снова тот же — без перезапуска")

if fails:
    sys.exit(1)
