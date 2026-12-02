"""Идея №489 (02.12): «В „Музыке“ слайдер громкости — менять громкость сразу при движении; значок „Динамик“ — кнопка
mute/unmute». Было: громкость уходила в плеер, только когда отпустили ползунок; ниже 10 % и «без звука» — нельзя
(v=0 превращался в 0,8). Теперь: пока ведёте — каждые ~90 мс; значок — «без звука» и обратно к прежней; 0 не запоминается."""
import os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import radio as R  # noqa: E402
r = R.Radio.__new__(R.Radio)
ok(r.set_volume(0) == 0.0 and r.set_volume(0.05) == 0.1 and r.set_volume(0.6) == 0.6, "плеер: ровно 0 — без звука, иначе не ниже 10 %")
em = (ROOT / "core/engine_mymusic.py").read_text(encoding="utf-8")
blk = em[em.find('elif act == "vol"'):em.find('elif act == "seek"')]
ok('0.8 if a.get("v") is None' in blk and "if v > 0" in blk, "ядро: v=0 — без звука (не 0,8), и «без звука» не запоминается")
js = (ROOT / "ui/studio/mymusic.js").read_text(encoding="utf-8")
ok('$("#mm-vol").oninput = () => { MMV.drag = true; mmVolShow(); mmVolSend(false); }' in js and "#mm-mute" in js, "студия: громкость — пока ведёте ползунок; значок — «без звука»")
html = (ROOT / "ui/settings.html").read_text(encoding="utf-8")
ok('id="mm-mute"' in html and 'id="mm-vol" min="0"' in html, "кнопка динамика в плеере, ползунок — от нуля")
sys.exit(1 if fails else 0)
