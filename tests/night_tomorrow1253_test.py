"""№1253 (телефон, 02.12, 00:12): «Разбуди завтра в 6:41» — будильник встал на 3 декабря, а человек (ещё не ложился) имел
в виду наступающее утро; утром «почему будильник не сработал?». И из значка «Записать» та же фраза без «меня» ушла в «Идеи».
Теперь: до 4 утра «завтра» — сегодняшняя дата (компьютер core/when.py и телефон 10-time.js), подтверждение — «утром в 6:41»,
а не «сегодня в 6:41»; «разбуди завтра…» — будильник и без «меня»."""
import json, os, shutil, subprocess, sys
from datetime import datetime
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import when as W  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


night, day = datetime(2026, 12, 2, 0, 12), datetime(2026, 12, 2, 10, 0)
r = W.parse("разбуди меня завтра в 6:41", now=night)
ok(r and r["at"] == datetime(2026, 12, 2, 6, 41), f"компьютер, 00:12: «завтра в 6:41» — наступающее утро: {r and r['at']}")
ok(W.human(r["at"], night) == "утром в 6:41", f"подтверждение ночью — «утром в 6:41»: {W.human(r['at'], night)}")
r = W.parse("напомни послезавтра в 9 позвонить маме", now=night)
ok(r and r["at"] == datetime(2026, 12, 3, 9, 0), f"«послезавтра» ночью — следующая дата: {r and r['at']}")
r = W.parse("напомни завтра в 6:41 вставать", now=day)
ok(r and r["at"] == datetime(2026, 12, 3, 6, 41), "днём «завтра» — как было")
ok(W.human(datetime(2026, 12, 2, 18, 0), datetime(2026, 12, 2, 9, 0)) == "сегодня в 18:00", "днём «сегодня в 18:00» — как было")

node = shutil.which("node")
if node:
    js = r"""
const fs = require("fs"), vm = require("vm"), root = process.argv[2];
const ctx = { console, Date, String, Math, RegExp, Object, JSON, pad: n => String(n).padStart(2, "0"), LBRX: (a, b) => new RegExp(a, b),
  whenDays: () => null, repNorm: x => x, rollRepeat: d => d, window: {}, D: {}, MON: ["января","февраля","марта","апреля","мая","июня","июля","августа","сентября","октября","ноября","декабря"],
  document: { addEventListener() {}, getElementById() { return null; }, querySelector() { return null; }, querySelectorAll() { return []; } } };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(root + "/android/www-src/app/10-time.js", "utf8") + ";this.parseWhen=parseWhen;", ctx);
const out = {};
for (const [k, now] of [["night", new Date(2026, 11, 2, 0, 12)], ["day", new Date(2026, 11, 2, 10, 0)]]) {
  for (const t of ["завтра в 6:41", "послезавтра в 9"]) { const w = ctx.parseWhen(" " + t + " ", now); out[k + ":" + t] = w ? [w.at.getDate(), w.at.getHours(), w.at.getMinutes()] : null; }
}
console.log(JSON.stringify(out));
"""
    f = Path(os.environ.get("TMPDIR", "/tmp")) / "night1253.js"
    f.write_text(js, encoding="utf-8")
    p = subprocess.run([node, str(f), str(ROOT)], capture_output=True, text=True, timeout=60)
    d = json.loads(p.stdout or "{}") if not p.returncode else {}
    if p.returncode:
        print(p.stderr[-500:])
    ok(d.get("night:завтра в 6:41") == [2, 6, 41], f"телефон, 00:12: «завтра в 6:41» — 2 декабря: {d.get('night:завтра в 6:41')}")
    ok(d.get("night:послезавтра в 9") == [3, 9, 0], f"телефон ночью: «послезавтра» — 3 декабря: {d.get('night:послезавтра в 9')}")
    ok(d.get("day:завтра в 6:41") == [3, 6, 41], "телефон днём: «завтра» — как было")
tm = (ROOT / "android/www-src/app/10-time.js").read_text(encoding="utf-8")
ok('now.getHours() < 4 && d.getHours() < 12 && d > now ? "утром в "' in tm, "телефон: подтверждение ночью — «утром в …»")
cm = (ROOT / "android/www-src/app/11-commands.js").read_text(encoding="utf-8")
# 1.1.54: «разбуди…» разбирает общий слой «Дел» (whenparse.js, тот же набор, что core/when.py) — будильник и без «меня»
node_ = shutil.which("node")
if node_:
    pw = subprocess.run([node_, "-e", "global.window=global;require(process.argv[1]);const n=new Date(2026,11,2,0,12);"
                         "console.log(JSON.stringify(['разбуди завтра в 6:41','разбуди меня завтра в 6:41'].map(t=>{const r=DewiarWhen.parse(t,n);"
                         "return r&&[r.kind,r.at.getDate(),r.at.getHours(),r.at.getMinutes()];})))", str(ROOT / "android/assets/www/whenparse.js")],
                        capture_output=True, text=True)
    ok(json.loads(pw.stdout or "null") == [["alarm", 2, 6, 41]] * 2, f"телефон: «разбуди завтра в 6:41» — будильник и без «меня» (не «Идеи»): {pw.stdout.strip()}")
ok("DewiarWhen.parse(" in cm, "телефон: команды «Дел» — через общий слой")
tl = (ROOT / "android/www-src/app/12-tools.js").read_text(encoding="utf-8")
ok("q.includes(String(i.id).toLowerCase())" in tl, "телефон: отмена находит id и с хвостом строки списка («id …: завтра в 06:41 — Будильник»)")
ok((ROOT / "android/assets/www/app.js").read_text(encoding="utf-8").count("DewiarWhen.parse(") >= 1
   and "whenparse.js" in (ROOT / "android/assets/www/index.html").read_text(encoding="utf-8"), "app.js собран, whenparse.js подключён")
if fails:
    print(f"\nИТОГ: провалов {len(fails)}"); sys.exit(1)
print("\nИТОГ: всё прошло")
