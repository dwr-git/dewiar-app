"""Вызов, записанный текстом, — один слой для компьютера и телефона (08.12; проверяющий 1.1.54: «главное исправление не
срабатывает на том самом ответе владельца», «на телефоне формы нет», «после письма поиск в интернете из скобок унёс бы чужие
слова»). Набор записей data/bracket_phrases.json: обе стороны — core/llm_text.py (ToolTagStripper, поток кусками) и
android/assets/www/app.js (bareCalls) — разбирают его одинаково; ext — в ходе уже читали внешнее."""
import json, os, subprocess, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import llm  # noqa: E402

D = json.loads((ROOT / "data/bracket_phrases.json").read_text(encoding="utf-8"))
K = set(D["known"])


def pc(text, ext, step):
    t = llm.ToolTagStripper(); t.known = set(K); t.no_bracket = ext; out = ""
    for i in range(0, len(text), step):
        out += t.feed(text[i:i + step])
    out += t.tail()
    calls = [{"name": c["name"], "args": c["args"]} for c in t.calls()]
    return out, calls


js = r"""const src = require('fs').readFileSync(process.argv[1], 'utf8');
const a = src.indexOf('const callName ='), b = src.indexOf('/* вызов функции из текста');
eval(src.slice(a, b).replace('function bareCalls', 'globalThis.bareCalls = function').replace('function jsonEnd', 'globalThis.jsonEnd = function'));
const D = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8')), K = new Set(D.known);
console.log(JSON.stringify(D.phrases.map(p => bareCalls(p.say, K, { ext: p.ext }))));"""
r = subprocess.run(["node", "-e", js, str(ROOT / "android/assets/www/app.js"), str(ROOT / "data/bracket_phrases.json")],
                   capture_output=True, text=True)
phone = json.loads(r.stdout or "null") if r.returncode == 0 else None
ok(phone is not None, f"телефон: разбор загрузился {r.stderr[-300:]}")
for i, p in enumerate(D["phrases"]):
    want = [p["want"]] if p["want"] else []
    for step in (len(p["say"]), 3):
        out, calls = pc(p["say"], p["ext"], step)
        good = calls == want and (out == p["say"] if not want else want[0]["name"] not in out)   # запись вызова не остаётся в ответе
        ok(good, f"компьютер{' кусками' if step == 3 else ''}: {p['why']} → {calls}")
    if phone is not None:
        ok(phone[i] == want, f"телефон: {p['why']} → {phone[i]}")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
