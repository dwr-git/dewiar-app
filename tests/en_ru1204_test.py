"""Владелец 04.12: «голос ESpeech очень приятный, но английские слова читает просто сильно плохо — может, переложить на
транскрипцию?» ESpeech знает только русский: английское слово в русской фразе — русскими буквами по словарю произношения CMU
с ударением «+» (его понимает ESpeech), нет в словаре — правилами; имена программ — как прежде."""
import os
import sys
import tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


d = tempfile.mkdtemp()
cmu = Path(d) / "cmudict.dict"
cmu.write_text("computer K AH0 M P Y UW1 T ER0\ndeadline D EH1 D L AY2 N\nfeedback F IY1 D B AE2 K\nmeeting M IY1 T IH0 NG\n"
               "google G UW1 G AH0 L\nbutton B AH1 T AH0 N\ntop T AA1 P\nteam T IY1 M\nmeeting(2) M IY1 T IH0 N\n"
               "know N OW1 # comment\n", encoding="utf-8")
os.environ["TTS_CMUDICT"] = str(cmu)
import speechnorm as S  # noqa: E402
S.CMUDICT, S._CMU = str(cmu), None

cases = {"meeting": "м+итинг", "deadline": "д+эдлайн", "feedback": "ф+идбэк", "computer": "кэмпь+ютэр", "button": "б+атн",
         "top": "топ", "team": "т+им", "know": "н+оу", "Google": "гугл", "YouTube": "ютуб", "API": "эй-пи-ай", "Dewiar": "Дэви+ар"}
for w, want in cases.items():
    got = S.en_ru(w)
    ok(got == want, f"{w} → {got} (ждали {want})")
ok(S.en_ru("Meeting") == "М+итинг", "с большой буквы — с большой")
t = S.en_ru_text("Сегодня meeting, потом deadline и feedback от team.")
ok(t == "Сегодня м+итинг, потом д+эдлайн и ф+идбэк от т+им.", f"во фразе: {t}")
ok(S.en_ru("zzqx") == S.latin_word("zzqx"), "нет в словаре — правилами")
S.CMUDICT, S._CMU = "/нет/такого", None
ok(S.en_ru("meeting") == S.latin_word("meeting"), "нет словаря — правилами, без падения")

app = (ROOT / "server/voices/app.py").read_text(encoding="utf-8")
ok("from speechnorm import en_ru_text" in app and "text = en_ru_text(text)" in app, "служба голосов: перед ударениями ESpeech")
ok('"english_words":' in app, "в /health видно, загружен ли словарь")
ok("cmudict.dict -o /opt/cmudict.dict || true" in (ROOT / "server/voices/Dockerfile").read_text(encoding="utf-8"), "словарь — в образе службы")

if fails:
    sys.exit(1)
