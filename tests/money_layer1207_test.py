"""Один слой «Денег» (1.1.53; владелец 07.12, №1374–1375: «с затратами просто позорище… Лира не справляется с простейшими
вещами»). Телефон понимал только «запиши в расходы …», остальное уходило модели, а та говорила «записала», не записав.
Теперь разбор один: core/money.py parse() на компьютере и android/assets/www/moneyparse.js на телефоне. Общий набор фраз —
data/money_phrases.json (классами: падежи, копейки, «вчера», две покупки, валюты, огрехи распознавания «купил два за…»):
— обе стороны дают ровно ожидаемое (сумма, категория, пометка, валюта, дата, несколько покупок, отмена, вопрос, «не про деньги»);
— телефон подключает moneyparse.js (index.html), быстрая запись трат на телефоне — через DewiarMoney."""
import json, os, subprocess, sys, tempfile
from datetime import date, timedelta
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import money as M  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


data = json.loads((ROOT / "data/money_phrases.json").read_text(encoding="utf-8"))
cur = data["cur"]
TODAY, YDAY = date.today().isoformat(), (date.today() - timedelta(days=1)).isoformat()


def norm_py(r):
    if not r:
        return r
    r = dict(r)
    if "date" in r:
        r["date"] = {TODAY: "today", YDAY: "yesterday"}.get(r["date"], r["date"])
    if "items" in r:
        r["items"] = [norm_py(x) for x in r["items"]]
    return r


def match(got, want):
    if want is None:
        return got is None
    if not got:
        return False
    for k, v in want.items():
        if k == "items":
            gi = got.get("items") or []
            if len(gi) != len(v) or not all(match(g, w) for g, w in zip(gi, v)):
                return False
        elif k == "amount":
            if abs(float(got.get("amount") or 0) - float(v)) > 0.001:
                return False
        elif k == "currency" and v and got.get(k) != v:
            return False
        elif k not in ("currency",) and got.get(k) != v:
            return False
    if want.get("op") in ("add",) and "currency" not in want and got.get("currency") != cur:
        return False
    return True


js = r"""
const M = require(process.argv[2]); const d = JSON.parse(require("fs").readFileSync(process.argv[3], "utf8"));
const out = { phrases: d.phrases.map(p => M.parse(p.say, d.cur)), more: d.more.map(p => M.parseMore(p.say, p.last, d.cur)) };
process.stdout.write(JSON.stringify(out));
"""
f = Path(tempfile.mkdtemp()) / "run.js"
f.write_text(js, encoding="utf-8")
res = subprocess.run(["node", str(f), str(ROOT / "android/assets/www/moneyparse.js"), str(ROOT / "data/money_phrases.json")],
                     capture_output=True, text=True, timeout=60)
ok(res.returncode == 0, f"телефонный разбор запускается: {res.stderr[:200]}")
jout = json.loads(res.stdout or '{"phrases": [], "more": []}')
bad_py, bad_js, differ = [], [], []
for i, p in enumerate(data["phrases"]):
    g_py = norm_py(M.parse(p["say"], cur))
    g_js = (jout["phrases"] or [None] * len(data["phrases"]))[i] if jout["phrases"] else None
    if not match(g_py, p["want"]):
        bad_py.append((p["say"], g_py))
    if not match(g_js, p["want"]):
        bad_js.append((p["say"], g_js))
for i, p in enumerate(data["more"]):
    g_py = norm_py(M.parse_more(p["say"], p["last"], cur))
    g_js = jout["more"][i] if jout["more"] else None
    if not match(g_py, p["want"]):
        bad_py.append((p["say"], g_py))
    if not match(g_js, p["want"]):
        bad_js.append((p["say"], g_js))
n = len(data["phrases"]) + len(data["more"])
ok(not bad_py, f"компьютер: все {n} фраз набора разобраны как надо: {bad_py[:3]}")
ok(not bad_js, f"телефон: все {n} фраз набора разобраны как надо: {bad_js[:3]}")
# телефон подключает общий разбор и пишет трату через него
idx = (ROOT / "android/assets/www/index.html").read_text(encoding="utf-8")
cmd = (ROOT / "android/www-src/app/11-commands.js").read_text(encoding="utf-8")
ok('<script src="moneyparse.js"></script>' in idx, "телефон подключает moneyparse.js")
ok("window.DewiarMoney" in cmd and "M.parse(t, CUR)" in cmd, "быстрая запись трат на телефоне — через общий разбор (DewiarMoney)")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
