"""Один слой «Музыки» (1.1.63; план 08.12 «один слой умений ПК ↔ телефон» — после «Денег» 1.1.53, «Дел» 1.1.54 и «Заметок»
1.1.62). Было: телефон узнавал «дальше», «пауза», «продолжи», «выключи радио» своими выражениями — одна фраза на
компьютере и телефоне значила разное («пропусти трек», «другое радио поставь» понимал только телефон; «следующая
композиция», «верни прошлую станцию» — только компьютер; «пауза» кнопкой плеера не понимал ни тот, ни другой). Теперь разбор
один: core/music.py parse()/control() и android/assets/www/musicparse.js (DewiarMusic); общий набор — data/music_phrases.json
в четырёх положениях (без музыки, музыка играет, только что спросили «какую?», кнопки плеера)."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import music as M  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


data = json.loads((ROOT / "data/music_phrases.json").read_text(encoding="utf-8"))
js = r"""
const M = require(process.argv[2]); const d = JSON.parse(require("fs").readFileSync(process.argv[3], "utf8"));
process.stdout.write(JSON.stringify(d.phrases.map(p => ({ parse: M.parse(p.say), active: M.parse(p.say, true), asked: M.parse(p.say, false, true), control: M.control(p.say), resume: M.resume(p.say) }))));
"""
f = Path(tempfile.mkdtemp()) / "run.js"
f.write_text(js, encoding="utf-8")
res = subprocess.run(["node", str(f), str(ROOT / "android/assets/www/musicparse.js"), str(ROOT / "data/music_phrases.json")],
                     capture_output=True, text=True, timeout=60)
ok(res.returncode == 0, f"телефонный разбор запускается: {res.stderr[:200]}")
jout = json.loads(res.stdout or "[]") or [{}] * len(data["phrases"])
bad_py, bad_js = [], []
for i, p in enumerate(data["phrases"]):
    s, w = p["say"], p["want"]
    g = {"parse": M.parse(s), "active": M.parse(s, active=True), "asked": M.parse(s, asked=True), "control": M.control(s), "resume": M.resume(s)}
    if g != w:
        bad_py.append((s, {k: g[k] for k in g if g[k] != w[k]}))
    if jout[i] != w:
        bad_js.append((s, {k: jout[i].get(k) for k in w if jout[i].get(k) != w[k]}))
n = len(data["phrases"])
ok(not bad_py, f"компьютер: все {n} фраз в четырёх положениях — как в наборе: {bad_py[:3]}")
ok(not bad_js, f"телефон: все {n} фраз в четырёх положениях — как на компьютере: {bad_js[:3]}")
want = {"пауза": "pause", "поставь на паузу": "pause", "продолжи музыку": "play", "продолжай": None, "продолжай рассказ": None}
ok(all(M.control(k) == v for k, v in want.items()) and M.resume("продолжай") and M.resume("верни музыку") and not M.resume("продолжай рассказ"),
   "«пауза» — кнопка; «продолжай» одно — не кнопка (это и «продолжай рассказ»), а продолжение своего радио на паузе")
import answer_rules  # noqa: E402
ok(answer_rules.RESUME_RX is M.RESUME_RX, "«продолжить радио на паузе» — одно выражение (answer_rules берёт из music)")
ok(M.parse("пропусти трек", active=True) == {"op": "next"} and M.parse("другое радио поставь", active=True) == {"op": "next"}
   and M.parse("Включи, пожалуйста, радио!") == {"op": "ask"}, "«пропусти трек», «другое радио поставь», «включи, пожалуйста, радио» — и на компьютере")
idx = (ROOT / "android/assets/www/index.html").read_text(encoding="utf-8")
ok('<script src="musicparse.js"></script>' in idx and idx.index("musicparse.js") < idx.index('<script src="app.js">'), "телефон подключает общий разбор до app.js")
src = (ROOT / "android/www-src/app/11-commands.js").read_text(encoding="utf-8")
ok("DewiarMusic.parse(" in src and "DewiarMusic.control(" in src and "MEDIA_NEXT_RX" not in src and "R_VERBS" not in src,
   "радио и кнопки чужого плеера на телефоне — через общий разбор (своих выражений нет)")
ok("if (/радио|станци|волн/.test(t)) return null;" in src and "DewiarMusic.parse(t, true)" not in src,
   "чужому плееру — только кнопки и «выключи музыку»: «не то», «другое», «обратно» — слова разговора (ревью 1.1.63)")
ok(src.index("DewiarMusic.resume(t)") < src.index('p.op === "prev") return said(await radio.prev())'), "на паузе сначала «продолжить», потом «назад» (как компьютер)")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
