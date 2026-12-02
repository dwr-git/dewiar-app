"""№1264 (02.12, Windows 11): «нужно добавить в персонаже выбор голоса Windows» — в карточке персонажа список русских голосов
системы («Ирина», «Павел», «Светлана»…) и «Автоматически по полу» (как раньше, №1260). Проверяем на поддельном COM тем же
кодом SAPI_PY: список голосов без повторов, выбранный по имени звучит у любого персонажа, неизвестное имя — по полу;
ядро отдаёт список командой sapi_voices; студия показывает выбор только на Windows и сохраняет voice.sapi."""
import json, os, re, subprocess, sys, tempfile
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




def run(a):
    return subprocess.run([sys.executable, "-c", tts.SAPI_PY], input=json.dumps(a), capture_output=True, text=True,
                          env=dict(os.environ, PYTHONPATH=str(fake)), timeout=30)


def voice(**a):
    r = run(dict({"text": "привет"}, **a))
    return ([ln[6:] for ln in r.stderr.splitlines() if ln.startswith("VOICE=")] or [r.stderr[-200:]])[0]


lst = json.loads(run({"list": True}).stdout.strip() or "[]")
ok([v["name"] for v in lst] == ["Microsoft Irina", "Microsoft Pavel", "Svetlana (offline)"] and lst[1]["gender"] == "male",
   f"список русских голосов системы — без повторов, с полом: {lst}")
ok(voice(gender="male", slot=0, name="Svetlana (offline)") == "Svetlana (offline)", "выбран «Svetlana (offline)» — звучит он, даже у героя")
ok(voice(gender="female", slot=1, name="Microsoft Irina") == "Microsoft Irina", "выбрана «Ирина» — звучит она, а не очередная по номеру")
ok(voice(gender="female", slot=1, name="Нет такого") == "Svetlana (offline)" and voice(gender="female", slot=1) == "Svetlana (offline)",
   "голос удалили из Windows или «автоматически» — по полу и номеру, как раньше (№1260)")
src = (ROOT / "core/tts.py").read_text(encoding="utf-8")
ok('"name": str(voice_cfg.get("sapi") or "")' in src, "персонаж с voice.sapi — имя голоса уходит в SAPI")
ok(tts.sapi_voices() == [] if os.name != "nt" else True, "не Windows — список пуст (выбора нет)")
ct = (ROOT / "core/commands_tasks.py").read_text(encoding="utf-8")
ok('cmd == "sapi_voices"' in ct and "sapi_voices()" in ct, "ядро: команда sapi_voices")

# ---------- студия: выбор в карточке персонажа ----------
html = (ROOT / "ui/settings.html").read_text(encoding="utf-8"); pj = (ROOT / "ui/studio/personas.js").read_text(encoding="utf-8")
ok('id="e-sapi-f" hidden>Голос Windows<select id="e-sapi">' in html, "в карточке персонажа — «Голос Windows» рядом с «Голос Vosk TTS»")
from playwright.sync_api import sync_playwright  # noqa: E402
import copy  # noqa: E402
from settings import DEFAULTS  # noqa: E402
SS = copy.deepcopy(DEFAULTS); SS["ui"]["preset"] = "done"; SS["ui"]["welcome"] = "done"; SS["tts"]["engine"] = "espeak"
PER = [{"id": "lira", "name": "Лира", "gender": "female", "wake": ["лира"], "voice": {"piper": "ru_RU-irina-medium", "sapi": ""}, "builtin": True, "style": "orbital", "color": "#8A9BFF"}]
CORE = r"""(() => { window.calls = []; const ready = () => { if (!window.core) return setTimeout(ready, 5);
  core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; try { core.ws.close(); } catch (e) {} }
  core.call = async (c, a) => { calls.push([c, a]); if (c === "sapi_voices") return { voices: [{ name: "Microsoft Irina Desktop - Russian", gender: "female" },
      { name: "Microsoft Pavel", gender: "male" }, { name: "Svetlana (offline)", gender: "female" }] };
    if (c === "persona_save") return { id: a.persona.id }; if (c === "settings") return SS0; return {}; };
  setTimeout(() => core.emit("hello", { settings: SS0, personas: PER0, persona: "lira", presets: {}, piper_voices: {}, voice_fx: [] }), 200); }; ready(); })();"""
WIN = "Object.defineProperty(navigator, 'userAgent', { get: () => 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)' }); Object.defineProperty(navigator, 'platform', { get: () => 'Win32' });"
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    for win in (True, False):
        pg = b.new_page(viewport={"width": 1300, "height": 900}); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route(re.compile(r"^https?://"), lambda r: r.abort())
        pg.add_init_script("window.pywebview = { api: new Proxy({}, { get: () => () => Promise.resolve(true) }) };")
        if win:
            pg.add_init_script(WIN)
        pg.add_init_script(f"window.SS0 = {json.dumps(SS, ensure_ascii=False)}; window.PER0 = {json.dumps(PER, ensure_ascii=False)};")
        pg.add_init_script(CORE)
        pg.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); pg.wait_for_timeout(1500)
        pg.evaluate("openEditor(PER0[0])"); pg.wait_for_timeout(500)
        if win:
            ok(pg.evaluate("IS_WIN") and pg.is_visible("#e-sapi"), "Windows: «Голос Windows» в карточке виден")
            opts = pg.evaluate("[...document.querySelectorAll('#e-sapi option')].map(o => o.textContent)")
            ok(opts == ["Автоматически по полу", "Irina — женский", "Pavel — мужской", "Svetlana (offline) — женский"], f"имена — коротко, с полом: {opts}")
            pg.select_option("#e-sapi", "Svetlana (offline)"); pg.wait_for_timeout(100)
            ok("«Svetlana (offline)»" in pg.inner_text("#e-vhint"), f"подсказка называет выбранный голос: {pg.inner_text('#e-vhint')!r}")
            pg.evaluate("ed.id = 'lira'"); pg.click("#e-listen"); pg.wait_for_timeout(200)
            vt = [a for c, a in pg.evaluate("calls") if c == "voice_test"]
            ok(vt and vt[-1]["voice"].get("sapi") == "Svetlana (offline)", "«Послушать» — выбранным голосом, ещё до сохранения")
            pg.click("#e-save"); pg.wait_for_timeout(300)
            sv = [a for c, a in pg.evaluate("calls") if c == "persona_save"]
            ok(sv and sv[-1]["persona"]["voice"].get("sapi") == "Svetlana (offline)", "сохранено в голос персонажа (voice.sapi)")
        else:
            ok(not pg.is_visible("#e-sapi") and not any(c == "sapi_voices" for c, a in pg.evaluate("calls")),
               "не Windows — выбора нет и ядро не спрашиваем")
        pg.close()
    ok(not errs, f"без ошибок на странице: {errs}")
    b.close()

print("ИТОГ:", "всё прошло" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
