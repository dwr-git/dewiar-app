"""Стенд 18.12 (live_list_tomorrow): «Напомни завтра в 16 забрать заказ…», потом болтовня, потом «А что у меня завтра?» — планы
(напоминания, встречи, дела) уже были в подсказке, а модель ещё раз вызвала set_reminder (дубль остановила программа, но ответ
вышел «…Оно уже стоит…» дважды). Слой: вопрос о планах без просьбы сделать — ответ по данным, без действий (engine_answer:
agenda_context → specs = []); с просьбой сделать («…и перенеси звонок») — действия остаются. Проверка на живом ядре с моделью-
заглушкой: что ушло модели."""
import asyncio, json, os, socket, subprocess, sys, tempfile, time
from pathlib import Path
import websockets
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent); TESTS = ROOT / "tests"
FAILS = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        FAILS.append(m)


def free():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


tmp = Path(tempfile.mkdtemp()); LLM, PORT = free(), free(); LOG = tmp / "full.jsonl"
mock = subprocess.Popen([sys.executable, str(TESTS / "mock_llm.py"), str(LLM)], env=dict(os.environ, MOCK_LOG_FULL=str(LOG)))
cfg = tmp / "cfg"; cfg.mkdir()
(cfg / "settings.json").write_text(json.dumps({"persona": "lira", "audio": {"sounds": False}, "ui": {"news_seen": "99.0.0", "welcome": "done"},
    "stt": {"engine": "vosk"}, "tts": {"engine": "off"}, "updates": {"auto_check": False},
    "llm": {"active": "m", "profiles": {"m": {"name": "Мок", "kind": "openai", "base_url": f"http://127.0.0.1:{LLM}/v1", "model": "mock"}}}}))
env = dict(os.environ, DEWIAR_CONFIG_DIR=str(cfg), DEWIAR_STATE_DIR=str(tmp / "st"), DEWIAR_PORT=str(PORT), DEWIAR_ASSUME_AEC="1",
           DEWIAR_WORKSPACE_DIR=str(tmp / "ws"), DEWIAR_UPDATE_URL="http://127.0.0.1:9/none.json")
core = subprocess.Popen([sys.executable, str(ROOT / "core/main.py"), "--wav", str(TESTS / "silence90.wav"), "--null-audio"], env=env,
                        stdout=open(tmp / "core.log", "w"), stderr=subprocess.STDOUT)
for _ in range(150):
    time.sleep(0.2)
    if (cfg / "token").exists():
        break
time.sleep(2); tok = (cfg / "token").read_text().strip()
ANS = {}
SAY = ["Напомни завтра в 16 забрать заказ из пункта выдачи", "Привет, как дела?", "А что у меня завтра?",
       "Какие планы на завтра? И напомни в 9 позвонить в банк"]


async def go():
    async with websockets.connect(f"ws://127.0.0.1:{PORT}", max_size=None) as ws:
        await ws.send(json.dumps({"cmd": "hello", "token": tok}))
        for n, t in enumerate(SAY, 1):
            await ws.send(json.dumps({"id": n, "cmd": "say", "args": {"text": t}}))
            end = time.time() + 20
            while time.time() < end:
                try:
                    e = json.loads(await asyncio.wait_for(ws.recv(), 1))
                except asyncio.TimeoutError:
                    continue
                if e.get("type") == "answer" and e.get("done"):
                    ANS[t] = e.get("text") or ""
                    break
            await asyncio.sleep(1)
asyncio.run(go())
core.terminate(); mock.terminate()
reqs = [json.loads(x) for x in open(LOG, encoding="utf-8")] if LOG.exists() else []


def req_for(t):
    return next((r for r in reversed(reqs) if t in str((r["messages"] or [{}])[-1].get("content"))), None)


ok("16:00" in ANS.get(SAY[0], ""), f"напоминание поставила программа: {ANS.get(SAY[0], '')[:70]!r}")
r = req_for("А что у меня завтра?")
flat = json.dumps(r["messages"], ensure_ascii=False) if r else ""
ok(r is not None and "ПЛАНЫ ПОЛЬЗОВАТЕЛЯ" in flat and "забрать заказ" in flat.lower(), "планы на завтра — в подсказке модели")
ok(r is not None and r["tools"] == [], f"вопрос о планах — без действий: {(r or {}).get('tools', [])[:6]}")
r2 = req_for("напомни в 9 позвонить в банк")
ok(r2 is not None and any(x in r2["tools"] for x in ("set_reminder", "dela")), f"с просьбой сделать — действия на месте (и не поставлено без модели с вопросом в тексте): {(r2 or {}).get('tools', [])[:8]}")
src = (tmp / "core.log").read_text(encoding="utf-8", errors="replace")
ok("Вопрос о планах — отвечаю по данным, без действий" in src, "в журнале видно, почему без действий")
sys.path.insert(0, str(ROOT / "core"))
from answer_rules import own_plans_ask  # noqa: E402
for t in ("А что у меня завтра?", "Какие у меня планы на завтра?", "что у нас по плану?", "чем я занят в пятницу?", "Какие планы на завтра?"):
    ok(own_plans_ask(t), f"чистый вопрос о своих планах — без действий: «{t}»")
for t in ("Какое расписание электричек на завтра?", "Какие планы на выходные и какая будет погода?", "какие дела на завтра, сколько стоит доллар?",
          "что у меня завтра? Перешли список Пете", "расписание уроков на завтра у сына", "Какие планы на завтра? И напомни в 9 позвонить",
          "какие дела на завтра? Вычеркни звонок маме", "Мои дела на завтра: стирка, уборка, бассейн",
          "Какие у меня планы на завтра? Подготовь список покупок"):
    ok(not own_plans_ask(t), f"ревью 1.2.0: не только о своих планах — действия остаются: «{t}»")
print("\nИТОГ:", "все проверки прошли" if not FAILS else f"не прошло {len(FAILS)}")
sys.exit(1 if FAILS else 0)
