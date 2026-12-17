"""Большой набор «Заметок» — уровень 1 «понимание без модели» (план владельца 16.12, п. 4; ворота — цифра не падает).
Размеченные просьбы data/notes_phrases.json так, как их говорят: с обращением («Лира, …», «лира …» без запятой, «Эй, Лира,
…»), вежливостью («Будь добра, …», «Лира, пожалуйста, …») и «…, пожалуйста» в конце (tools/corpus_notes.py). Было (1.1.96):
546 из 1003 и там, и там — «лира запиши…», «Будь добра, сделай заметку…» уходили модели, «…, пожалуйста» попадало в
заметку, «запиши видео, пожалуйста» становилось заметкой. Сейчас и дальше — не ниже data/corpus/notes.base.json."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


tmp = Path(tempfile.mkdtemp())
subprocess.run([sys.executable, str(ROOT / "tools/corpus_notes.py"), "--out", str(tmp / "notes.json")], check=True, capture_output=True)
ok((tmp / "notes.json").read_text(encoding="utf-8") == (ROOT / "data/corpus/notes.json").read_text(encoding="utf-8"),
   "data/corpus/notes.json — ровно то, что собирает tools/corpus_notes.py из data/notes_phrases.json")
r = subprocess.run([sys.executable, str(ROOT / "tools/corpus_notes.py"), "--measure", "--json", str(tmp / "m.json")],
                   capture_output=True, text=True, timeout=600)
print(r.stdout[-900:])
m = json.loads((tmp / "m.json").read_text(encoding="utf-8")) if (tmp / "m.json").exists() else {}
base = json.loads((ROOT / "data/corpus/notes.base.json").read_text(encoding="utf-8"))
ok(m.get("n") == base["n"], f"набор целиком: {m.get('n')} фраз")
ok(m.get("pc", 0) >= base["pc"], f"компьютер: {m.get('pc')} (ворота — не ниже {base['pc']}): {[x['say'] for x in m.get('bad', [])][:3]}")
ok(m.get("phone", 0) >= base["phone"], f"телефон: {m.get('phone')} (ворота — не ниже {base['phone']})")
ok(m.get("differ", 99) <= base["differ"], f"компьютер и телефон понимают одинаково: расходятся {m.get('differ')}")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
