"""№1334 (05.12, Windows 11): «не скачивается женский голос, только аварийный ставится, перезагружал и тд». По журналу:
Hugging Face обрывал скачивание (WinError 10054) — GigaAM пытался 17 минут, и только потом начинала грузиться голос Vosk
(он лежит на сайте Dewiar); голос Piper (запасной) качался с Hugging Face трижды в минуту, и в окне висело «говорю
аварийным голосом eSpeak», даже когда Лира уже говорила голосом Vosk. Теперь: голос Vosk — первым, до распознавания;
Piper не скачался — снова через полчаса; при голосе Vosk запасной Piper не пугает человека «аварийным голосом».
Голоса Piper сайт кладёт к себе той же кнопкой «Скачать модели речи на сайт» — tests/models_fetch1025_test.py."""
import os, sys, time
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
os.environ.setdefault("DEWIAR_SYS_LANG", "ru")
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


import ears_models  # noqa: E402


class S:
    def __init__(self, engine):
        self.d = {"tts": {"engine": engine}, "ui": {}}

    def get(self, sec, key=None, default=None):
        v = self.d.get(sec, {})
        return v.get(key, default) if key else v


class Piper:
    def __init__(self):
        self.tries, self.mirror = 0, None

    def has(self, vid):
        return False

    def ensure(self, vid, on_progress=None):
        self.tries += 1
        raise OSError("[WinError 10054] Удаленный хост принудительно разорвал существующее подключение")


class Vosk:
    ready = True


class M(ears_models.ModelsMixin):
    def __init__(self, engine="vosk"):
        self.s, self.piper, self.vosk_tts, self.notes, self.order = S(engine), Piper(), Vosk(), [], []
        self.personas = type("P", (), {"get": lambda self_, pid: {"voice": {"piper": "ru_RU-irina-medium"}}})()

    def note(self, t):
        self.notes.append(t)

    def _load(self, *a):
        pass

    def _loaded(self, *a):
        pass

    def _mirror(self, key):
        return None

    def ensure_vosk_tts(self):
        self.order.append("vosk")


m = M()
m.ensure_voice("lira")
ok(m.piper.tries == 1 and m.notes[-1] == "", f"голос Vosk готов, запасной Piper не скачался — никакого «аварийного голоса»: {m.notes}")
ok(not any("eSpeak" in n or "аварийн" in n for n in m.notes), "слов «аварийный eSpeak» больше нет")
m.ensure_voice("lira"); m.ensure_voice("lira")
ok(m.piper.tries == 1, "не скачался — снова не раньше чем через полчаса (а не трижды в минуту)")
m._piper_retry_at = time.monotonic() - 1
m.ensure_voice("lira")
ok(m.piper.tries == 2, "через полчаса — новая попытка")

p = M("piper")
p.ensure_voice("lira")
ok(p.notes[-1].startswith("Голос не скачался") and "через полчаса" in p.notes[-1], f"выбран сам Piper — честно, что голоса нет и когда снова: {p.notes[-1]}")

src = (ROOT / "core/ears_models.py").read_text(encoding="utf-8")
bl = src[src.index("def _background_loads"):src.index("def _gigaam_fail_text")]
ok(bl.index("self.ensure_vosk_tts()") < bl.index("self._asr_load("), "запуск: голос Vosk — до точного распознавания (GigaAM)")

print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
