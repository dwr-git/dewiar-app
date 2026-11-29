"""«Лира показывает» (1.0.95): библиотека образов из частиц -> ui/assets/holo/lib.js (window.HOLO_LIB).
Источник — data/holo/library.json (коллекция Morph, dewiar.pro/morph: 465 готовых образов — животные, космос, наука,
погода…) и data/holo/more.json (свои: тело, техника, планеты — tools/holo/more.py). JS, а не JSON: виджет и телефон открывают страницы как file://, где fetch локального файла не работает,
а <script> — работает. Грузится только когда Лире есть что показать (ui/assets/holo.js ensure()).
    python3 tools/holo_lib.py"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEEP = ("id", "name", "en", "tags", "cat", "kind", "anchor", "size", "env", "move", "y", "pos", "shape")


def main():
    items = json.loads((ROOT / "data/holo/library.json").read_text(encoding="utf-8"))
    more = ROOT / "data/holo/more.json"                     # свои образы Лиры (tools/holo/more.py): чего не было в коллекции
    if more.exists():
        have = {a.get("id") for a in items}
        items += [a for a in json.loads(more.read_text(encoding="utf-8")) if a.get("id") not in have]
    out = [{k: a[k] for k in KEEP if k in a} for a in items if a.get("id") and (a.get("shape") or {}).get("parts")]
    js = ("/* Сгенерировано tools/holo_lib.py из data/holo/library.json — не править руками. */\n"
          "window.HOLO_LIB=" + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n")
    (ROOT / "ui/assets/holo/lib.js").write_text(js, encoding="utf-8")
    print(len(out), "образов,", len(js.encode()) // 1024, "КБ")


if __name__ == "__main__":
    main()
