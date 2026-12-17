"""Большой набор «Музыки» — уровень 1 «понимание без модели» (план владельца 16.12, п. 4; ворота — цифра не падает).
Размеченные просьбы data/music_phrases.json (пять положений: просто, радио играет, только что спросили «какую?», кнопка,
продолжить своё) так, как их говорят: с обращением («Лира, включи музыку», «лира …», «Эй, Лира, …»), вежливостью и
«пожалуйста» в конце — и без запятой (tools/corpus_music.py). Было (1.1.96): 47 из 543 и там, и там — почти всё с «Лира,»
или «пожалуйста» уходило модели. Обращение и вежливость — общий слой core/lead.py (телефон — leadparse.js). Сейчас и
дальше — не ниже data/corpus/music.base.json."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


tmp = Path(tempfile.mkdtemp())
subprocess.run([sys.executable, str(ROOT / "tools/corpus_music.py"), "--out", str(tmp / "music.json")], check=True, capture_output=True)
ok((tmp / "music.json").read_text(encoding="utf-8") == (ROOT / "data/corpus/music.json").read_text(encoding="utf-8"),
   "data/corpus/music.json — ровно то, что собирает tools/corpus_music.py из data/music_phrases.json")
r = subprocess.run([sys.executable, str(ROOT / "tools/corpus_music.py"), "--measure", "--json", str(tmp / "m.json")],
                   capture_output=True, text=True, timeout=600)
print(r.stdout[-900:])
m = json.loads((tmp / "m.json").read_text(encoding="utf-8")) if (tmp / "m.json").exists() else {}
base = json.loads((ROOT / "data/corpus/music.base.json").read_text(encoding="utf-8"))
ok(m.get("n") == base["n"], f"набор целиком: {m.get('n')} фраз")
ok(m.get("pc", 0) >= base["pc"], f"компьютер: {m.get('pc')} (ворота — не ниже {base['pc']}): {[x['say'] for x in m.get('bad', [])][:3]}")
ok(m.get("phone", 0) >= base["phone"], f"телефон: {m.get('phone')} (ворота — не ниже {base['phone']})")
ok(m.get("differ", 99) <= base["differ"], f"компьютер и телефон понимают одинаково: расходятся {m.get('differ')}")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
