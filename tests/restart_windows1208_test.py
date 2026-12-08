"""Обновление 1.1.56 (владелец 08.12, 22:58: «обновление полностью сломало пульт и всё»): установщик перезапустил ядро, оно
остановилось через 4 с после запуска, и 5 с до выхода на каждую команду окон отвечало «cannot schedule new futures after
shutdown». Окна считали ядро живым, к новому не переподключались — Пульт так и стоял пустой с «Нет связи с Dewiar».
Класс — перезапуск ядра при открытых окнах (обновление, «отключись», выход из меню):
— ядро, начав останавливаться, сразу закрывает подключения окон — окна переподключаются к следующему ядру;
— команды прежнему ядру после остановки не превращаются в «cannot schedule…»;
— Пульт после переподключения перечитывает вкладки, даже если первое чтение не удалось."""
import asyncio, json, os, re, signal, subprocess, sys, tempfile, time, urllib.parse
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
TESTS = ROOT / "tests"
PY = os.environ.get("DEWIAR_PY") or sys.executable
fails, errs = [], []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import websockets  # noqa: E402
tmp = Path(tempfile.mkdtemp()); PORT, LLM_PORT = 8833, 8163
(tmp / "cfg").mkdir()
(tmp / "cfg/settings.json").write_text(json.dumps({"persona": "lira", "stt": {"engine": "vosk"}, "tts": {"engine": "off"},
    "audio": {"sounds": False, "follow_up_seconds": 0},
    "llm": {"active": "m", "profiles": {"m": {"name": "mock", "kind": "openai", "base_url": f"http://127.0.0.1:{LLM_PORT}/v1", "model": "chat"}}}}))
env = dict(os.environ, DEWIAR_CONFIG_DIR=str(tmp / "cfg"), DEWIAR_STATE_DIR=str(tmp / "st"), DEWIAR_PORT=str(PORT),
           DEWIAR_ASSUME_AEC="1", DEWIAR_WORKSPACE_DIR=str(tmp / "ws"))
mock = subprocess.Popen([sys.executable, str(TESTS / "mock_llm.py"), str(LLM_PORT)])
core = subprocess.Popen([PY, str(ROOT / "core/main.py"), "--wav", str(TESTS / "silence90.wav"), "--null-audio"], env=env,
                        stdout=open(tmp / "core.log", "w"), stderr=subprocess.STDOUT)
R = {}


async def run():
    ws = None
    for _ in range(300):
        await asyncio.sleep(0.2)
        if (tmp / "cfg/token").exists():
            try:
                ws = await websockets.connect(f"ws://127.0.0.1:{PORT}", max_size=None)
                break
            except OSError:
                continue
    await ws.send(json.dumps({"cmd": "hello", "token": (tmp / "cfg/token").read_text().strip()}))
    replies, closed = {}, asyncio.Event()

    async def reader():
        try:
            async for raw in ws:
                e = json.loads(raw)
                if e.get("type") == "reply":
                    replies[e["id"]] = e
        except Exception:  # noqa: BLE001
            pass
        closed.set()
    asyncio.ensure_future(reader())
    await asyncio.sleep(2)
    await ws.send(json.dumps({"id": 1, "cmd": "pad_tabs", "args": {}}))
    for _ in range(100):
        if 1 in replies:
            break
        await asyncio.sleep(0.05)
    R["before"] = (replies.get(1) or {}).get("ok")
    t0 = time.monotonic()
    core.send_signal(signal.SIGTERM)                    # как установщик и «отключись»: остановка ядра
    # окно продолжает слать команды, пока ядро выходит
    for i in range(2, 30):
        try:
            await ws.send(json.dumps({"id": i, "cmd": "pad_tabs", "args": {}}))
        except Exception:  # noqa: BLE001
            break
        if closed.is_set():
            break
        await asyncio.sleep(0.1)
    try:
        await asyncio.wait_for(closed.wait(), 6)
    except asyncio.TimeoutError:
        pass
    R["closed_in"] = time.monotonic() - t0 if closed.is_set() else None
    R["bad"] = [r.get("error") for r in replies.values() if not r.get("ok") and "schedule" in str(r.get("error"))]
asyncio.run(run())
try:
    core.wait(10)
except subprocess.TimeoutExpired:
    core.kill()
mock.terminate()
log = (tmp / "core.log").read_text(encoding="utf-8", errors="replace")
ok(R.get("before") is True, "ядро отвечает окну до остановки")
ok(R.get("closed_in") is not None and R["closed_in"] < 2.5, f"начало останавливаться — подключение окна закрыто сразу ({R.get('closed_in') and round(R['closed_in'], 2)} с), окно переподключится к новому ядру")
ok(not R.get("bad") and "cannot schedule" not in log, f"ни одной команды «cannot schedule new futures» окну: {R.get('bad')[:2] if R.get('bad') else ''}")
ok("Окна отключены: ядро останавливается" in log, "в журнале ядра — окна отключены при остановке")

# Пульт: первое чтение упало (застал прежнее ядро на выходе) — после переподключения (hello) перечитывает
from playwright.sync_api import sync_playwright  # noqa: E402
CORE = r"""(() => { const ready = () => { if (!window.core) return setTimeout(ready, 5);
    core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} }
    core.connected = true; window.__dead = true;
    core.call = async (c, a) => { if (window.__dead) throw new Error("cannot schedule new futures after shutdown");
      if (c === "pad_tabs") return { tabs: [{ name: "Главное", mtime: 1 }], active: "Главное" };
      if (c === "pad_read") return { name: a.name, text: "Купить хлеб", mtime: 1 }; if (c === "sync_status") return { available: false }; return {}; };
    setTimeout(() => core.emit("hello", { settings: { ui: { pult_seen: true }, features: {} } }), 250); };
  ready(); })();"""
FAKE = """window.pywebview = { api: new Proxy({}, { get: (_, k) => (...a) => k === 'pad_size' ? Promise.resolve([840, 560]) : Promise.resolve(true) }) };"""
URL = (ROOT / "ui/pad.html").as_uri() + "?skin=vision&cfg=" + urllib.parse.quote(json.dumps({"side": "left", "gap": 14, "clips": []}))
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 840, "height": 560}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda q: q.abort())
    pg.add_init_script(FAKE); pg.add_init_script(CORE)
    pg.goto(URL); pg.wait_for_timeout(1200)
    st0 = pg.evaluate("document.body.innerText")
    pg.evaluate("() => { window.__dead = false; core.emit('hello', { settings: { ui: { pult_seen: true }, features: {} } }); }"); pg.wait_for_timeout(900)
    txt = pg.evaluate("document.body.innerText")
    ok("Нет связи с Dewiar" in st0, "прежнее ядро на выходе — Пульт пишет «Нет связи»")
    ok("Купить хлеб" in txt and "Нет связи с Dewiar" not in txt, "новое ядро подключилось — Пульт сам перечитал вкладку и убрал «Нет связи»")
    ok(not errs, f"без ошибок JavaScript: {errs[:2]}")
    b.close()
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
