"""№1299 (03.12, «Это фиаско»): на телефоне «что у меня в радаре?», «посмотри в компьютере в радаре» — Лира рассказывала
про «Близкие» → «Рядом» (радар близких) и говорила, что из «Радара» к ней ничего не приходит. Бриф дня Радара и главное
теперь приходят телефону (mind:radarhl) — в подсказку Лиры, с пометкой, что это «Радар» компьютера, а не «Рядом»."""
import json
import os
import subprocess
import sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


snap = (ROOT / "core/sync_snap.py").read_text(encoding="utf-8")
ok('out["mind:radarhl"]' in snap and "_radar(h).highlights()" in snap, "компьютер: бриф и главное Радара — в обмен")
ok('[:4]' in snap and '[:160]' in snap, "коротко: до 4 материалов, без лишнего")
js = (ROOT / "android/www-src/app/16-sync.js").read_text(encoding="utf-8")
ok('it.id === "radarhl"' in js and "m.radarhl =" in js, "телефон: принимает бриф Радара")
ok('window.t("mind.radar"' in js and "2 * 864e5" in js, "в подсказку — только свежий (до двух дней)")
for lang in ("ru", "en"):
    d = json.loads((ROOT / f"data/i18n/{lang}.json").read_text(encoding="utf-8"))
    ok("{head}" in d.get("mind.radar", "") and "{items}" in d.get("mind.radar", "") and "{h}" in d.get("mind.radar_head", ""), f"тексты на {lang}")
ok("Рядом" in json.loads((ROOT / "data/i18n/ru.json").read_text(encoding="utf-8"))["mind.radar"], "сказано, что это не «Рядом»")
# подсказка собирается: mindPrompt с брифом
i = js.index("function mindPrompt()")
e = js.index("\n}\n", i) + 3
ru = json.loads((ROOT / "data/i18n/ru.json").read_text(encoding="utf-8"))
node = ("const RU = " + json.dumps({k: ru[k] for k in ("mind.radar", "mind.radar_head")}, ensure_ascii=False) + ";\n"
        "global.window = { t: (k, p) => RU[k].replace(/\\{(\\w+)\\}/g, (_, n) => p[n]) };\n"
        "const persona = () => ({ name: 'Лира' }); const mindBody = (t) => String(t || '');\n"
        "const mind = () => ({ souls: {}, insights: null, radarhl: { day: new Date().toISOString().slice(0, 10), headline: 'ИИ дешевеет',"
        " items: [{ title: 'Цены на модели упали', why: 'вдвое за месяц' }] } });\n" + js[i:e] + "\nconsole.log(mindPrompt());")
out = subprocess.run(["node", "-e", node], capture_output=True, text=True)
ok("РАДАР КОМПЬЮТЕРА" in out.stdout and "ИИ дешевеет" in out.stdout and "«Цены на модели упали» — вдвое за месяц" in out.stdout,
   "подсказка телефона: бриф и главное Радара " + (out.stderr[-200:] if out.returncode else ""))
ok("m.radarhl" in (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8"), "app.js собран")

if fails:
    sys.exit(1)
