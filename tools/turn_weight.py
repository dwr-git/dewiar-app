#!/usr/bin/env python3
"""Вес хода без модели (1.2.0 «Каркас хода», владелец 17.12: «снова будет гоняться 5 часов и снимет 20 долларов?»): сколько
действий и токенов их описаний уходит в модель на каждую фразу сценариев экзамена — тем же отбором, что в ходе
(Toolbox.specs → «просто разговор» talk_lean → эксперт domains.expert_of/narrow → крупные domains.big_swap). Бесплатно и
за секунды: замер «было → стало» для вычитания до стенда с моделью.

    python3 tools/turn_weight.py                 # по сценариям: каждый — свой разговор
    python3 tools/turn_weight.py --session       # и все фразы подряд одним разговором (как у человека за вечер)
    python3 tools/turn_weight.py --json out.json # цифры в файл (сравнить два прогона)
    python3 tools/turn_weight.py --set llm.general_slim=true   # с переключателем"""
import json
import os
import statistics
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
os.environ.setdefault("DEWIAR_CONFIG_DIR", tempfile.mkdtemp())
os.environ.setdefault("DEWIAR_STATE_DIR", tempfile.mkdtemp())


def warm_says():
    """Фразы разогрева (шаг {"warm": true}, 1.2.10) — из core/exam.py: ходы разговора те же, что были, считаем и их."""
    import ast
    src = (ROOT / "core/exam.py").read_text(encoding="utf-8")
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "WARM":
            return [m["content"] for m in ast.literal_eval(node.value) if m["role"] == "user"]
    raise SystemExit("core/exam.py: нет WARM")


def phrases():
    warm = warm_says()
    sc = json.loads((ROOT / "data/exam/scenarios.json").read_text(encoding="utf-8"))["scenarios"]
    for x in sc:
        steps = []
        for s in x.get("steps") or []:
            steps += warm if isinstance(s, dict) and s.get("warm") else [s.get("say") if isinstance(s, dict) else s]
        yield x["id"], x.get("group", ""), [s for s in steps if s]


def weight(specs):
    return sum(len(json.dumps(x, ensure_ascii=False)) for x in specs) // 3      # ≈ токены (русский текст ~3 знака на токен)


def turn_specs(tb, s, text):
    import domains
    import modules
    import talk_lean
    specs = tb.specs(text)
    if talk_lean.talk_turn(text, [], modules.wanted(text)):
        return domains.big_swap(talk_lean.lean_specs(specs), s.get, kids=False), "разговор"
    ex = domains.expert_of(text, layers=True)
    sub = domains.narrow(specs, ex) if ex else None
    if ex and sub is None and ex in {g["id"] for g in modules.groups()}:   # как engine: группа эксперта — явно (turn.packs)
        sub = domains.narrow(tb.specs(text, keep={ex}), ex)
    return domains.big_swap(sub or specs, s.get, kids=False), ("эксперт " + ex if sub else "общий")


def run(session=False):
    import settings
    import tools
    s = settings.Settings()
    rows, tb = [], tools.Toolbox(s, None)
    for sid, group, steps in phrases():
        if not session:
            tb = tools.Toolbox(s, None)
        for q in steps:
            sp, how = turn_specs(tb, s, q)
            rows.append({"id": sid, "group": group, "q": q[:80], "n": len(sp), "tokens": weight(sp), "how": how.split()[0]})
    return rows


def report(rows, title):
    ns, ts = [r["n"] for r in rows], [r["tokens"] for r in rows]
    print(f"== {title}: ходов {len(rows)}")
    print(f"   действий за ход: медиана {statistics.median(ns)}, среднее {statistics.mean(ns):.1f}, больше 12 — "
          f"{sum(n > 12 for n in ns)} ({100 * sum(n > 12 for n in ns) / len(ns):.0f} %), максимум {max(ns)}")
    print(f"   токенов описаний: медиана {statistics.median(ts)}, среднее {statistics.mean(ts):.0f}, максимум {max(ts)}")
    by = {}
    for r in rows:
        by.setdefault(r["how"], []).append(r["n"])
    print("   путь: " + ", ".join(f"{k} {len(v)} (ср. {statistics.mean(v):.1f})" for k, v in sorted(by.items())))
    return {"turns": len(rows), "median": statistics.median(ns), "mean": round(statistics.mean(ns), 1), "over12": sum(n > 12 for n in ns),
            "max": max(ns), "tokens_mean": round(statistics.mean(ts)), "tokens_max": max(ts)}


def main():
    if "--set" in sys.argv:                       # --set llm.general_slim=true — как у стенда
        import settings
        k, v = sys.argv[sys.argv.index("--set") + 1].split("=", 1)
        sec, key = k.split(".", 1)
        settings.DEFAULTS[sec][key] = json.loads(v)
    out = {"scenarios": report(run(False), "каждый сценарий — свой разговор")}
    if "--session" in sys.argv:
        out["session"] = report(run(True), "все фразы одним разговором")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
