"""Большой набор «Дел» — уровень 1 «понимание без модели» (план владельца 16.12, п. 4: наборы человеческих фраз под каждую
функцию, ворота выпуска — цифра функции не падает). 1200 фраз по классам (tools/corpus_dela.py: время цифрами и словами,
«в половине восьмого», «без пятнадцати», через сколько, дни недели и даты словами, время до и после дела, вежливость,
«можешь / не забудь напомнить», «напомни-ка», имя в начале, огрехи распознавания). Каждую разбирают core/when.py
(компьютер) и quick() в app.js (телефон, в браузере). Было (1.1.96): компьютер 496, телефон 605, расходились 145 —
«Лира, напомни…», «можешь напомнить…», «двадцать пятого декабря», «в час тридцать дня» уходили модели, а «с днём
рождения» теряло «днём». Ревью: «Поставь таймер на час тридцать» — длительность, а не 13:30; «тридцатого января» — одинаково на телефоне. Сейчас и дальше — не ниже data/corpus/dela.base.json."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


tmp = Path(tempfile.mkdtemp())
subprocess.run([sys.executable, str(ROOT / "tools/corpus_dela.py"), "--out", str(tmp / "dela.json")], check=True, capture_output=True)
ok((tmp / "dela.json").read_text(encoding="utf-8") == (ROOT / "data/corpus/dela.json").read_text(encoding="utf-8"),
   "data/corpus/dela.json — ровно то, что собирает tools/corpus_dela.py (набор не правят руками)")
r = subprocess.run([sys.executable, str(ROOT / "tools/dela_measure.py"), "--file", str(ROOT / "data/corpus/dela.json"), "--quiet",
                    "--json", str(tmp / "m.json")], capture_output=True, text=True, timeout=900)
m = json.loads((tmp / "m.json").read_text(encoding="utf-8")) if (tmp / "m.json").exists() else {}
base = json.loads((ROOT / "data/corpus/dela.base.json").read_text(encoding="utf-8"))
print(r.stdout[-1500:])
ok(m.get("n") == base["n"], f"набор целиком: {m.get('n')} фраз")
ok(m.get("pc", 0) >= base["pc"], f"компьютер: {m.get('pc')} из {m.get('n')} (ворота — не ниже {base['pc']})")
ok(m.get("phone", 0) >= base["phone"], f"телефон: {m.get('phone')} из {m.get('n')} (ворота — не ниже {base['phone']})")
ok(m.get("differ", 99) <= base["differ"], f"компьютер и телефон понимают одинаково: расходятся {m.get('differ')} (не больше {base['differ']})")
cls = m.get("classes") or {}
ok(len(cls) >= 12 and all(v[0] >= 50 for v in cls.values()), f"классов {len(cls)}, в каждом не меньше 50 фраз: { {k: v[0] for k, v in cls.items() if v[0] < 50} }")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
