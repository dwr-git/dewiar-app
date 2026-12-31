"""1.1.85 «Память», шаг 1 — даты, понятные и через неделю. «Завтра у мамы операция» записывалось в «Обо мне» как есть, и
через неделю модель читала, что операция «завтра». Теперь при записи слова времени становятся датой — на компьютере
(core/memdates.py, Workspace.remember) и на телефоне (memdates.js, memAdd) одинаково: общий набор data/mem_dates.json.
Привычки («каждую пятницу», «по субботам», «обычно в среду») и слова-ловушки («завтракать», «в среде Linux») не трогаем;
факты, пришедшие синхронизацией, не переписываем (их дату поставило устройство, где их сказали)."""
import datetime as dt
import json, os, re, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
os.environ["DEWIAR_STATE_DIR"] = str(tmp / "st"); os.environ["DEWIAR_CONFIG_DIR"] = str(tmp / "cfg")
os.environ["DEWIAR_WORKSPACE"] = str(tmp / "ws")
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import memdates  # noqa: E402

SET = json.loads((ROOT / "data/mem_dates.json").read_text(encoding="utf-8"))
T = dt.date.fromisoformat(SET["today"])
bad = [(s, memdates.absolute(s, T), w) for s, w in SET["cases"] if memdates.absolute(s, T) != w]
ok(not bad, f"компьютер: набор из {len(SET['cases'])} фраз — даты как надо" + (f"; расходятся: {bad[:4]}" if bad else ""))

JS = r"""
global.window = {}; require(process.argv[1]);
const set = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const [y, m, d] = set.today.split('-').map(Number), t = new Date(y, m - 1, d);
const out = set.cases.map(([s]) => window.DewiarMemDates.absolute(s, t));
console.log(JSON.stringify(out));
"""
r = subprocess.run(["node", "-e", JS, str(ROOT / "android/assets/www/memdates.js"), str(ROOT / "data/mem_dates.json")],
                   capture_output=True, text=True, timeout=60)
try:
    got = json.loads(r.stdout)
except Exception:  # noqa: BLE001
    got = []
    print(r.stderr[-800:])
badj = [(s, g, w) for (s, w), g in zip(SET["cases"], got) if g != w]
ok(len(got) == len(SET["cases"]) and not badj, "телефон: тот же набор — те же даты" + (f"; расходятся: {badj[:4]}" if badj else ""))

# дни недели на каждый день недели «сегодня» — компьютер и телефон согласны (граница недели, «следующая», «прошлая»)
PH = ["в пятницу встреча", "в следующую среду врач", "в прошлый понедельник был в театре", "в это воскресенье дача",
      "через пару дней приезд", "на выходных гости", "в следующем месяце отпуск"]
days = [T + dt.timedelta(days=i) for i in range(7)] + [dt.date(2026, 12, 31), dt.date(2027, 1, 31)]
py = [[memdates.absolute(p, d) for p in PH] for d in days]
JS2 = r"""
global.window = {}; require(process.argv[1]);
const days = JSON.parse(process.argv[2]), ph = JSON.parse(process.argv[3]);
console.log(JSON.stringify(days.map(s => { const [y, m, d] = s.split('-').map(Number); const t = new Date(y, m - 1, d); return ph.map(p => window.DewiarMemDates.absolute(p, t)); })));
"""
r = subprocess.run(["node", "-e", JS2, str(ROOT / "android/assets/www/memdates.js"), json.dumps([d.isoformat() for d in days]),
                    json.dumps(PH, ensure_ascii=False)], capture_output=True, text=True, timeout=60)
js = json.loads(r.stdout or "[]")
diff = [(days[i].isoformat(), PH[j], py[i][j], js[i][j]) for i in range(len(days)) for j in range(len(PH)) if js and py[i][j] != js[i][j]]
ok(js and not diff, "каждый день недели и границы месяца и года — компьютер и телефон одинаково" + (f": {diff[:3]}" if diff else ""))

# запись: Workspace.remember ставит даты, а синхронизация — нет
import workspace  # noqa: E402
ws = workspace.Workspace(None)
ws.remember("Завтра у мамы операция")
txt = ws.memory_get()
tom = dt.date.today() + dt.timedelta(days=1)
yr = f" {tom.year} года" if tom.year != dt.date.today().year else ""     # 31 декабря «завтра» — уже другой год, и он назван
ok(f"{tom.day} {memdates.MONTHS_GEN[tom.month - 1]}{yr} у мамы операция" in txt and "Завтра у мамы" not in txt, f"«запомни: завтра у мамы операция» — в памяти дата: {txt.strip().splitlines()[-1:]}")
ws.remember("Послезавтра приедет брат", dates=False)
txt = ws.memory_get()
ok("Послезавтра приедет брат" in txt, "факт из синхронизации (dates=False) — как пришёл")
src = (ROOT / "core/sync_apply.py").read_text(encoding="utf-8") + (ROOT / "core/sync_snap.py").read_text(encoding="utf-8")
ok(len(re.findall(r"remember\([^)]*dates=False", src)) >= 2, "синхронизация пишет факты без пересчёта дат")

# телефон: memAdd пропускает факт через DewiarMemDates; файл подключён в index.html
app = (ROOT / "android/www-src/app/05-talk.js").read_text(encoding="utf-8")
ok(re.search(r"function memAdd\(f[^)]*\)[^\n]*DewiarMemDates\.absolute", app) is not None, "телефон: memAdd ставит даты")
ok('<script src="memdates.js"></script>' in (ROOT / "android/assets/www/index.html").read_text(encoding="utf-8"), "memdates.js подключён")

if fails:
    sys.exit(1)
print("ALL OK")
