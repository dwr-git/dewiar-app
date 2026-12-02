"""№1260 (02.12, Windows 11): «Персонажи: при голосе Windows («Ирина», «Павел», «Svetlana (offline)») голос персонажа
изменить нельзя — на всех персонажах один голос». Брали первый голос нужного пола. Теперь — по номеру персонажа среди
того же пола (_slot): героиням по очереди разные женские голоса системы, героям — мужские; голос, который Windows
перечисляет дважды (SAPI и OneCore), считается один раз. Проверяем на поддельном COM (comtypes) в отдельном процессе —
тем же кодом SAPI_PY, что идёт в Windows."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import tts  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


fake = Path(tempfile.mkdtemp())
(fake / "comtypes").mkdir()
(fake / "comtypes" / "__init__.py").write_text("def CoInitialize():\n    pass\n", encoding="utf-8")
(fake / "comtypes" / "client.py").write_text('''
import sys
VOICES = [("Microsoft Irina", "Female"), ("Microsoft Pavel", "Male"), ("Svetlana (offline)", "Female"), ("Microsoft Irina", "Female")]
class Tok:
    def __init__(self, n, g): self.n, self.g = n, g
    def GetAttribute(self, k): return {"Language": "419", "Gender": self.g}.get(k, "")
    def GetDescription(self): return self.n
class Lst:
    def __init__(self, l): self.l = l; self.Count = len(l)
    def Item(self, i): return self.l[i]
class Voice:
    Rate = 0
    def GetVoices(self): return Lst([Tok(*v) for v in VOICES])
    def __setattr__(self, k, v):
        if k == "Voice": sys.stderr.write("VOICE=" + v.n + "\\n")
        object.__setattr__(self, k, v)
    def Speak(self, t, f): pass
class Obj:
    def SetId(self, *a): raise OSError("нет OneCore")
    def GetData(self): return b"\\0\\0"
def CreateObject(name):
    return Voice() if name == "SAPI.SpVoice" else Obj()
''', encoding="utf-8")


def voice(gender, slot):
    r = subprocess.run([sys.executable, "-c", tts.SAPI_PY], input=json.dumps({"text": "привет", "gender": gender, "slot": slot}),
                       capture_output=True, text=True, env=dict(os.environ, PYTHONPATH=str(fake)), timeout=30)
    return ([ln[6:] for ln in r.stderr.splitlines() if ln.startswith("VOICE=")] or [r.stderr[-200:]])[0]


got = [voice("female", i) for i in range(3)]
ok(got == ["Microsoft Irina", "Svetlana (offline)", "Microsoft Irina"], f"героини по очереди — разные женские голоса (повтор Ирины не в счёт): {got}")
ok(voice("male", 0) == voice("male", 1) == "Microsoft Pavel", "герои — мужской голос (он один)")
src = (ROOT / "core/tts.py").read_text(encoding="utf-8")
syn = src[src.find("class SapiTTS"):src.find("class MacSayTTS")]
ok('"slot": n' in syn and '_slot' in syn, "номер персонажа уходит в SAPI (как у Vosk: _slot, иначе по имени)")
ok("«Речь» → «Управление голосами» → «Добавить голоса»" in syn, "№1265: путь к русскому голосу — как в Windows 11 («Управление голосами»), не только Windows 10")
sys.exit(1 if fails else 0)
