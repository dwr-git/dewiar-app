"""Один слой «Дел» (1.1.54; главное правило владельца 07.12: «делаем так, как нужно, а не лишь бы залатать»). У телефона
был свой разбор напоминаний, и на общем наборе фраз он ошибался в 9 из 57, компьютер — в 1 (замер 08.12, tools/dela_measure.py).
Теперь разбор один: core/when.py parse() на компьютере и android/assets/www/whenparse.js (DewiarWhen) на телефоне. Общий
набор — data/dela_phrases.json (классами: время цифрами и словами, «полседьмого», «без пятнадцати», «через полтора часа»,
время впереди, вежливость, кавычки, повторы «по будням, кроме пятницы», «каждые 2 часа», «каждый месяц 5 числа», ночь до 4
утра, «сегодня в 8», когда уже прошло):
— обе стороны дают ровно ожидаемое (вид, текст, время, повтор, «час без утра/вечера»);
— телефон подключает whenparse.js (index.html), быстрые напоминания телефона — через DewiarWhen."""
import json, os, re, subprocess, sys, tempfile
from datetime import datetime, timedelta
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import when as W  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


D = json.loads((ROOT / "data/dela_phrases.json").read_text(encoding="utf-8"))
PH = D["phrases"]
NOWS = [datetime.strptime(p.get("now") or D["now"], "%Y-%m-%d %H:%M") for p in PH]


def norm_text(s):
    return re.sub(r"[.\s]+$", "", str(s or "").strip().lower().replace("ё", "е"))


def rep_norm(r):
    if not r:
        return None
    return {k: (sorted(v) if isinstance(v, list) else v) for k, v in r.items() if k in ("kind", "days", "time", "minutes", "day", "to_day", "from", "to")}


def judge(got, want, now):
    if want is None:
        return "" if not got else f"поставил, а не должен: {got.get('text')!r} {got.get('at')}"
    if not got:
        return "не понял"
    bad = []
    if got.get("kind") != want["kind"]:
        bad.append(f"вид {got.get('kind')} ≠ {want['kind']}")
    if norm_text(got.get("text")) != norm_text(want["text"]):
        bad.append(f"текст {got.get('text')!r} ≠ {want['text']!r}")
    a = want["at"]
    wa = now + timedelta(minutes=int(a[1:])) if a.startswith("+") else datetime.strptime(a, "%Y-%m-%d %H:%M")
    ga = got.get("at")
    if not ga or abs((ga - wa).total_seconds()) > 70:
        bad.append(f"время {ga} ≠ {wa}")
    if rep_norm(got.get("repeat")) != rep_norm(want.get("repeat")):
        bad.append(f"повтор {rep_norm(got.get('repeat'))} ≠ {rep_norm(want.get('repeat'))}")
    if bool(got.get("guessed")) != bool(want.get("guessed")):
        bad.append(f"«час без утра/вечера»: {got.get('guessed')} ≠ {bool(want.get('guessed'))}")
    return "; ".join(bad)


js = r"""
const W = require(process.argv[2]); const d = JSON.parse(require("fs").readFileSync(process.argv[3], "utf8"));
const p2 = (n) => String(n).padStart(2, "0"), f = (x) => `${x.getFullYear()}-${p2(x.getMonth() + 1)}-${p2(x.getDate())} ${p2(x.getHours())}:${p2(x.getMinutes())}`;
const out = d.phrases.map(p => { const [dd, tt] = (p.now || d.now).split(" "), [y, mo, da] = dd.split("-").map(Number), [h, mi] = tt.split(":").map(Number);
  const r = W.parse(p.say, new Date(y, mo - 1, da, h, mi)); return r && Object.assign({}, r, { at: f(r.at) }); });
process.stdout.write(JSON.stringify(out));
"""
f = Path(tempfile.mkdtemp()) / "run.js"
f.write_text(js, encoding="utf-8")
res = subprocess.run(["node", str(f), str(ROOT / "android/assets/www/whenparse.js"), str(ROOT / "data/dela_phrases.json")],
                     capture_output=True, text=True, timeout=60)
ok(res.returncode == 0, f"телефонный разбор запускается: {res.stderr[:300]}")
jout = json.loads(res.stdout or "[]") or [None] * len(PH)
bad_py, bad_js = [], []
for p, n, gj in zip(PH, NOWS, jout):
    gp = W.parse(p["say"], n)
    if gj:
        gj["at"] = datetime.strptime(gj["at"], "%Y-%m-%d %H:%M")
    jp, jj = judge(gp, p["want"], n), judge(gj, p["want"], n)
    if jp:
        bad_py.append(f"{p['say']}: {jp}")
    if jj:
        bad_js.append(f"{p['say']}: {jj}")
ok(not bad_py, f"компьютер: все {len(PH)} фраз набора — как надо: {bad_py[:3]}")
ok(not bad_js, f"телефон: все {len(PH)} фраз набора — как надо: {bad_js[:3]}")
for b in (bad_py + bad_js)[:12]:
    print("   ·", b)
# аргументы модели (set_reminder when + text): компьютер (tools_remind._when) и телефон (whenArgs) — одно и то же
import shutil  # noqa: E402
import tools_remind as TR  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402
www = Path(tempfile.mkdtemp()) / "www"
shutil.copytree(ROOT / "android/assets/www", www)
for f_ in ("entities.js", "spend.js", "i18n.data.js", "i18n.tx.js", "i18n.js"):
    shutil.copy(ROOT / "ui/assets" / f_, www / f_)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page()
    pg.route("**/*", lambda r: r.abort() if r.request.url.startswith("http") else r.continue_())
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(900)
    ph = pg.evaluate("""async (items) => { const out = [];
      for (const a of items) { let made = null; const keep = window.addAlarm;
        window.addAlarm = (title, at, kind, repeat) => { made = { title, at: +at, repeat: repeat || "" }; return { id: "x", at: +at }; };
        await runTool("set_reminder", Object.assign({}, a)); window.addAlarm = keep; out.push(made); }
      return out; }""", D["tool"])
    b.close()
diff = []
_now = datetime.now(); _today = f"{_now.day} " + "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()[_now.month - 1]
for a, m in zip(D["tool"], ph):
    if _today in a["when"]:                                # «25 декабря» в сам этот день: час уже прошёл — сравнивать нечего (25.12)
        continue
    w_, rep_, _t, _k = TR._when(dict(a))
    rep_, _t = TR._fix_days(dict(a), rep_, _t)
    if rep_ and rep_.get("kind") == "weekly" and rep_.get("days") and w_.weekday() not in rep_["days"]:
        w_ = W.next_time(rep_, datetime.now())
    pa = datetime.fromtimestamp(m["at"] / 1000) if m else None
    prep = {"": None, "daily": {"kind": "daily"}, "weekdays": {"kind": "weekly", "days": [0, 1, 2, 3, 4]}}.get(m["repeat"] if m else "", "?")
    if m and m["repeat"].startswith("i:"):
        prep = {"kind": "interval", "minutes": int(m["repeat"][2:])}
    crep = {k: v for k, v in (rep_ or {}).items() if k in ("kind", "days", "minutes")} or None
    if not m or abs((pa - w_).total_seconds()) > 70 or prep != crep:
        diff.append(f"{a['when']!r}: компьютер {w_:%d.%m %H:%M} {crep}, телефон {pa and f'{pa:%d.%m %H:%M}'} {prep}")
ok(not diff, f"время от модели: компьютер и телефон ставят одно и то же ({len(D['tool'])} случаев): {diff[:3]}")
idx = (ROOT / "android/assets/www/index.html").read_text(encoding="utf-8")
cmd = (ROOT / "android/www-src/app/11-commands.js").read_text(encoding="utf-8")
ok('<script src="whenparse.js"></script>' in idx, "телефон подключает whenparse.js")
ok("DewiarWhen.parse(" in cmd, "быстрые напоминания телефона — через общий разбор (DewiarWhen)")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
