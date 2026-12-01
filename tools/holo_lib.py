"""«Лира показывает» (1.0.95): библиотека образов из частиц -> ui/assets/holo/lib.js (window.HOLO_LIB).
Источник — data/holo/library.json (коллекция Morph, dewiar.pro/morph: 465 готовых образов — животные, космос, наука,
погода…) и data/holo/more.json (свои: тело, техника, планеты — tools/holo/more.py). JS, а не JSON: виджет и телефон открывают страницы как file://, где fetch локального файла не работает,
а <script> — работает. Грузится только когда Лире есть что показать (ui/assets/holo.js ensure()).
    python3 tools/holo_lib.py"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEEP = ("id", "name", "en", "tags", "cat", "kind", "anchor", "size", "env", "move", "y", "pos", "shape")


def arcs_up(a):
    """Полукольца коллекции Morph: автор считал, что дуга с поворотом [90,0,0] смотрит вверх (∩), а движок рисует её
    вниз (∪) — у наушников дужка оказывалась под чашками («улыбка», владелец 01.12: «нечто непонятное»), у замка дужка
    уходила в корпус, у сумок и ведра — ручки внутрь, у моста — арки вверх ногами. Переворачиваем такие дуги (-90).
    Дуги с отражением по высоте (scale y < 0, силовые линии магнита) автор уже развернул сам — их не трогаем."""
    for p in (a.get("shape") or {}).get("parts", []):
        sc = p.get("scale")
        if (p.get("type") == "torus" and p.get("arc") == 180 and p.get("rot") == [90, 0, 0]
                and not (isinstance(sc, list) and len(sc) > 1 and sc[1] < 0)):
            p["rot"] = [-90, 0, 0]
    return a


def main():
    items = json.loads((ROOT / "data/holo/library.json").read_text(encoding="utf-8"))
    items = [arcs_up(a) for a in items]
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
