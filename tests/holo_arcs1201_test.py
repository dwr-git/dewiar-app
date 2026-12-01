"""Владелец 01.12 (снимок «Музыки»): «в визуализации есть нечто такое, что не понятно». Наушники стояли вверх ногами —
дужка под чашками, «улыбка». Причина — в коллекции Morph: полукольцо с поворотом [90,0,0] автор рисовал как ∩, а движок
кладёт его ∪; так же перевёрнуты дужка замка, ручки сумки, ведра, чемодана, рюкзака, арки моста, магнит. tools/holo_lib.py
разворачивает такие дуги при сборке lib.js; силовые линии магнита (отражены по высоте самим автором) — как были."""
import json, os, re, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "tools"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


js = (ROOT / "ui/assets/holo/lib.js").read_text(encoding="utf-8")
lib = {a["id"]: a for a in json.loads(re.search(r"window\.HOLO_LIB=(.*);\s*$", js, re.S).group(1))}
bad = [a for a in lib.values() for p in a["shape"]["parts"]
       if p.get("type") == "torus" and p.get("arc") == 180 and p.get("rot") == [90, 0, 0]
       and not (isinstance(p.get("scale"), list) and p["scale"][1] < 0)]
ok(not bad, f"в библиотеке нет полуколец «вверх ногами»: {[a['id'] for a in bad][:8]}")
hp = lib["headphones"]["shape"]["parts"]
band = [p for p in hp if p["type"] == "torus"][0]
ok(band["rot"] == [-90, 0, 0], f"наушники: дужка дугой вверх, над чашками ({band['rot']})")
ok(all(p["rot"] == [-90, 0, 0] for p in lib["padlock"]["shape"]["parts"] if p["type"] == "torus"), "замок: дужка над корпусом")
mag = [p for p in lib["magnet"]["shape"]["parts"] if p["type"] == "torus"]
ok(mag[0]["rot"] == [-90, 0, 0] and all(p["rot"] == [90, 0, 0] for p in mag[1:]), "магнит: подкова вверх, силовые линии — как у автора")
ok(all(p["rot"] == [-90, 0, 0] for p in lib["rainbow"]["shape"]["parts"] if p["type"] == "torus"), "радуга (была верной) — не тронута")
import holo_lib  # noqa: E402
a = {"shape": {"parts": [{"type": "torus", "arc": 180, "rot": [90, 0, 0]}, {"type": "torus", "arc": 180, "rot": [90, 0, 0], "scale": [1, -1, 1]}]}}
holo_lib.arcs_up(a)
ok([p["rot"] for p in a["shape"]["parts"]] == [[-90, 0, 0], [90, 0, 0]], "сборка разворачивает дуги сама (новые образы коллекции — тоже)")

if fails:
    print(f"\n❌ провалов: {len(fails)}")
    sys.exit(1)
print("\n✅ дуги образов — как задумано")
