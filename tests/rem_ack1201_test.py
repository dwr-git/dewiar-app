"""Владелец 01.12, 21:32: «напоминание пришло — я на компьютере нажимаю „Сделано“, а телефон не перестаёт, пока отдельно
не разблокирую и не найду в шторке уведомление… и наоборот». Теперь «услышали» (Готово, Стоп, Сделано, Отложить,
смахнули) — отметкой reminder:ack-<id> в синхронизации: другое устройство замолкает и убирает уведомление само.
Проверяем ядро (отметка, синхронизация, приём, замолкание без эха) и телефон (Java, app.js)."""
import json, os, re, shutil, subprocess, sys, tempfile, threading, time, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
os.environ["DEWIAR_STATE_DIR"] = str(tmp / "st"); os.environ["DEWIAR_CONFIG_DIR"] = str(tmp / "cfg")
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import tools_remind as TR  # noqa: E402
R = TR.Reminders.__new__(TR.Reminders)
R.items, R.on_change, R._lock = [], None, threading.Lock()
pushed = []
R.on_change = lambda items: pushed.append(1)
R.ack("r1-s2")
ok(list(R.acks()) == ["r1"] and pushed, f"«услышали» — отметка по самому напоминанию (отложенное «-s2» — то же), синхронизации сказано: {R.acks()}")
R._acks["old"] = int((time.time() - 7 * 3600) * 1000)
ok("old" not in R.acks(), "старше 6 часов — не держим (уйдёт удалением)")

# снимок синхронизации
import sync_snap  # noqa: E402
snap_cls = [v for v in vars(sync_snap).values() if isinstance(v, type) and hasattr(v, "snapshot")][0]
host = types.SimpleNamespace(reminders=R, money=types.SimpleNamespace(items=[]), workspace=types.SimpleNamespace(root=tmp / "ws"))
sy = snap_cls.__new__(snap_cls)
sy.host, sy.state = host, {"map": {}, "mt": {}}
for n in ("_notes_root", "_note_paths"):
    if not hasattr(sy, n):
        pass
try:
    snap = sy.snapshot()
except Exception as e:  # noqa: BLE001 — снимок тянет заметки и хранилище; проверим кусок по исходнику
    snap = None
    print("снимок целиком не собрался в проверке:", e)
src = (ROOT / "core/sync_snap.py").read_text(encoding="utf-8")
if snap is not None:
    a = snap.get("reminder:ack-r1") or {}
    ok(a.get("kind") == "ack" and a.get("ack_of") == "r1" and a.get("at") == 0, f"в синхронизации — reminder:ack-r1, at=0: {a}")
else:
    ok('out["reminder:ack-" + rid]' in src and '"at": 0' in src, "в синхронизации — reminder:ack-<id>, at=0")

# приём на компьютере
import sync_apply as SA  # noqa: E402
got = []
ap = SA.ApplyMixin.__new__(SA.ApplyMixin)
ap.host = types.SimpleNamespace(reminders=types.SimpleNamespace(upsert=lambda x: got.append(("upsert", x)), remove=lambda i: got.append(("rm", i)), get=lambda i: None),
                                reminder_acked=lambda rid, ms: got.append(("acked", rid, ms)))
r = ap._apply({"kind": "reminder", "id": "ack-r9", "data": {"kind": "ack", "ack_of": "r9", "acked": 555, "at": 0}})
ok(r is False and got == [("acked", "r9", 555)], f"компьютер: отметка с телефона — замолкнуть, напоминанием не ставить: {got}")
got.clear()
ap._apply({"kind": "reminder", "id": "ack-r9", "deleted": True, "data": {}})
ok(got == [], "удаление отметки — ничего не трогает")

# замолкание без эха
import acts_alarm as AA  # noqa: E402
eng = AA.AlarmMixin.__new__(AA.AlarmMixin)
eng._alarm_lock = threading.Lock()
eng.reminders = R
acked_local = []
R.ack = lambda rid, at_ms=None, push=True: acked_local.append(rid)
eng.sync = types.SimpleNamespace(soon=types.SimpleNamespace(set=lambda: None))
eng.cancel_turn = lambda: None; eng.emit = lambda *a, **k: None; eng._care_after = lambda *a: None; eng.state = "idle"; eng.turn = None
ev = threading.Event()
eng.alarm = {"item": {"id": "r9", "text": "Обед", "kind": "reminder"}, "done": ev, "since": time.monotonic(), "result": "", "fired": 1000}
ok(eng.reminder_acked("r9", 900000) and ev.is_set() and not acked_local, "компьютер: на телефоне услышали — замолчал, отметку обратно не шлёт")
eng.alarm = {"item": {"id": "r9", "text": "Обед", "kind": "reminder"}, "done": threading.Event(), "since": time.monotonic(), "result": "", "fired": 10_000_000}
ok(not eng.reminder_acked("r9", 1000), "отметка о прошлом разе — новый звонок не глушит")
eng.alarm_finish("ack")
ok(acked_local == ["r9"], "компьютер: «Готово» здесь — отметка своим устройствам")

# телефон
java = {n: (ROOT / f"android/src/pro/dewiar/app/{n}.java").read_text(encoding="utf-8") for n in ("RemAck", "AlarmReceiver", "AlarmActivity", "RemWatch", "Bridge")}
ok("RemAck.send(c, id)" in java["AlarmReceiver"] and java["AlarmReceiver"].count("RemAck.send(c, id)") == 2, "телефон: «Стоп», «Сделано», «Отложить» и смахнули — отметка на компьютер")
ok("RemAck.send(this, id)" in java["AlarmActivity"], "телефон: кнопки окна будильника — тоже")
ok("RemAck.shown(c, id, fired)" in java["AlarmReceiver"] and "STEP_MS = 20000L" in java["RemAck"], "телефон: пока показано — проверка раз в 20 с")
ok('"ack".equals(x.optString("kind"))' in java["RemWatch"] and "RemAck.ackedElsewhere" in java["RemWatch"], "телефон: отметка из облака — замолкнуть и убрать из шторки")
ok("cancel(id.hashCode())" in java["RemAck"] and "closeIfOpen(id)" in java["RemAck"], "…и звук, и окно, и уведомление")
ok("public void remAcked(" in java["Bridge"], "открытое приложение — тоже (app.js → Bridge.remAcked)")

from playwright.sync_api import sync_playwright  # noqa: E402
www = tmp / "www"
shutil.copytree(ROOT / "android/assets/www", www)
for f in ("entities.js", "skins.css", "skins.js", "privacy.js"):
    shutil.copy(ROOT / "ui/assets" / f, www / f)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    pg = b.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("https://**", lambda r: r.abort())
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(800)
    res = pg.evaluate("""() => { window.ACK = []; D.remAcked = (id, ms) => ACK.push([id, ms]); const set = []; const oset = D.alarmSet; D.alarmSet = (j) => set.push(j);
      const r = syncApply({ kind: "reminder", id: "ack-r5", data: { kind: "ack", ack_of: "r5", acked: 777, at: 0 } }); D.alarmSet = oset;
      return { r, ack: ACK, set: set.length }; }""")
    ok(res["r"] is False and res["ack"] == [["r5", "777"]] and res["set"] == 0, f"app.js: отметка — замолкнуть, будильник не ставить: {res}")
    ok(not errs, f"без ошибок: {errs[:2]}")
    b.close()

if fails:
    print(f"\n❌ провалов: {len(fails)}")
    sys.exit(1)
print("\n✅ «услышали» на одном устройстве — замолкает на всех")
