"""№1298 (03.12): «когда вы почините vosk tts… работает 1–2 диалога и сам отваливается и переходит на пипер… переустановка
Windows не помогла». Vosk на этом компьютере синтезировал фразу из 55 знаков 5,3 с — и через три такие фразы Лира сама
ставила Piper; человек выбирал Vosk снова — и всё повторялось. Теперь: выбрал Vosk руками — он и остаётся."""
import os
import sys
import types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import engine_remote as ER  # noqa: E402


class FakeS:
    def __init__(self, tts):
        self.d = {"tts": dict(tts), "persona": "lira"}

    def get(self, *k):
        v = self.d
        for x in k:
            v = (v or {}).get(x)
        return v

    def update(self, p):
        self.d["tts"].update(p["tts"])


notes = []


def vme(tts, load=139):
    return types.SimpleNamespace(s=FakeS(tts), vosk_tts=types.SimpleNamespace(load_s=load), note=notes.append,
                                 apply_engines=lambda: None, ensure_voice=lambda p: None)


# как раньше: Vosk по умолчанию, медленный — сам на Piper, с подсказкой, как вернуть насовсем
m = vme({"engine": "vosk"})
for _ in range(3):
    ER.RemoteMixin._vosk_slow(m, 55, 5.3)
ok(m.s.d["tts"]["engine"] == "piper" and notes and "больше менять не буду" in notes[-1],
   f"Vosk не выбран руками — после трёх медленных фраз Piper и подсказка: {m.s.d['tts']}")

# выбран руками — остаётся, сколько бы фраз ни было медленными
notes.clear()
m = vme({"engine": "vosk", "vosk_keep": True})
for _ in range(10):
    ER.RemoteMixin._vosk_slow(m, 55, 5.3)
ok(m.s.d["tts"]["engine"] == "vosk" and not notes, "Vosk выбран руками — десять медленных фраз, голос тот же, без подсказок")

# студия: смена голоса руками ставит или снимает vosk_keep
src = (ROOT / "core/commands_brain.py").read_text(encoding="utf-8")
ok('"vosk_keep": after["tts"].get("engine") == "vosk"' in src, "студия: выбрали Vosk — запомнили выбор; выбрали другой — сняли")

if fails:
    sys.exit(1)
