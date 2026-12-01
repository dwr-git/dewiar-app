"""№1227 (01.12, Windows 10, 1.1.13): «после перезапуска микрофон надо руками выключать, причём жать на кнопку 2 раза».
Выключенный микрофон помнится и после перезапуска (№649, ui.mic_off), но значок в виджете был тем же — только розовым,
а подсказка при запуске — «Выключить микрофон»: человек нажимал — и включал, потом выключал снова. Теперь выключенный
микрофон — перечёркнутый значок и подсказка «Включить микрофон» с первой секунды; одно нажатие — включён, и это тоже
помнится. Настоящее ядро (запуск с mic_off) и настоящий виджет."""
import json, os, socket, subprocess, sys, tempfile, time
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
TESTS = Path(__file__).resolve().parent
PY = os.environ.get("DEWIAR_PY") or sys.executable
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


def free():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


tmp = Path(tempfile.mkdtemp())
PORT = free()
cfg = tmp / "cfg"; cfg.mkdir()
(cfg / "settings.json").write_text(json.dumps({"persona": "lira", "audio": {"sounds": False}, "stt": {"engine": "vosk"},
                                               "ui": {"news_seen": "99.0.0", "welcome": "done", "mic_off": True},
                                               "tts": {"engine": "off"}, "updates": {"auto_check": False}}))
env = dict(os.environ, DEWIAR_CONFIG_DIR=str(cfg), DEWIAR_STATE_DIR=str(tmp / "st"), DEWIAR_PORT=str(PORT), DEWIAR_ASSUME_AEC="1",
           DEWIAR_WORKSPACE_DIR=str(tmp / "ws"), DEWIAR_FAKE_RAM_GB="16", DEWIAR_FAKE_CORES="8", DEWIAR_DRY_TOOLS=str(tmp / "dry.jsonl"))
core = subprocess.Popen([PY, str(ROOT / "core/main.py"), "--wav", str(TESTS / "silence90.wav"), "--null-audio"], env=env,
                        stdout=open(tmp / "core.log", "w"), stderr=subprocess.STDOUT)
try:
    for _ in range(300):
        if (cfg / "token").exists():
            break
        time.sleep(0.2)
    tok = (cfg / "token").read_text().strip()
    time.sleep(2)
    with sync_playwright() as p:
        b = p.chromium.launch()
        hud = b.new_page(viewport={"width": 360, "height": 600})
        hud.goto((ROOT / "ui/hud.html").as_uri() + f"?token={tok}&port={PORT}&mode=card")
        for _ in range(60):
            if hud.evaluate("document.getElementById('b-mic').classList.contains('on')"):
                break
            time.sleep(0.25)
        st = lambda: hud.evaluate("(() => { const b = document.getElementById('b-mic'); return { on: b.classList.contains('on'), "
                                  "title: b.title, slash: b.innerHTML.includes('M4 4l16 16') }; })()")
        s0 = st()
        ok(s0["on"] and s0["slash"], f"запуск с выключенным микрофоном: значок перечёркнут сразу {s0}")
        ok(s0["title"] == "Включить микрофон", f"подсказка — «Включить микрофон», а не «Выключить» ({s0['title']})")
        hud.evaluate("document.getElementById('b-mic').click()"); time.sleep(1.2)
        s1 = st()
        ok(not s1["on"] and not s1["slash"] and s1["title"] == "Выключить микрофон", f"одно нажатие — микрофон включён {s1}")
        sj = json.loads((cfg / "settings.json").read_text(encoding="utf-8"))
        ok(not (sj.get("ui") or {}).get("mic_off"), "включили — и это запомнено (ui.mic_off = false)")
        hud.evaluate("document.getElementById('b-mic').click()"); time.sleep(1.2)
        s2 = st()
        ok(s2["on"] and s2["slash"], f"ещё нажатие — снова выключен и перечёркнут {s2}")
        sj = json.loads((cfg / "settings.json").read_text(encoding="utf-8"))
        ok((sj.get("ui") or {}).get("mic_off") is True, "выключили — помнится до следующего запуска")
        if os.environ.get("DEWIAR_SHOTS"):
            hud.screenshot(path=os.environ["DEWIAR_SHOTS"] + "/mic-off-1227.png")
        b.close()
finally:
    core.terminate()
    try:
        core.wait(10)
    except subprocess.TimeoutExpired:
        core.kill()

if fails:
    print(f"\n❌ провалов: {len(fails)}")
    sys.exit(1)
print("\n✅ выключенный микрофон виден сразу после запуска — одно нажатие включает")
