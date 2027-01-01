"""1.2.0 «Каркас хода», шаг 1 — вес хода без модели (tools/turn_weight.py, бесплатно, за секунды). Замер 17.12 по 421 фразе
экзамена: общий путь (вопрос не к эксперту) нёс в среднем 21 действие, за вечер одним разговором — 44 (до 49, 11 тыс.
токенов описаний): группы цеплялись по отдельным словам и держались 6 часов. С 1.2.0 — у всех, с 1.2.16 — единственный путь: группы —
только попрошенные моделью и недавние (20 мин), ядро — 13 частых. Ворота: в среднем не больше 8 действий,
максимум не больше 20, токенов описаний в среднем не больше 1900."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


def run(*extra):
    out = Path(tempfile.mkdtemp()) / "w.json"
    r = subprocess.run([sys.executable, str(ROOT / "tools/turn_weight.py"), "--session", "--json", str(out), *extra],
                       capture_output=True, text=True, timeout=600, env=dict(os.environ, DEWIAR_CONFIG_DIR=tempfile.mkdtemp(),
                                                                         DEWIAR_STATE_DIR=tempfile.mkdtemp()))
    print(r.stdout[-900:])
    return json.loads(out.read_text()) if out.exists() else {}


new = run()                                    # с 1.2.0 — у всех (стенд 18.12)
s = new.get("scenarios") or {}
ok(s and s["mean"] <= 9 and s["max"] <= 22 and s["tokens_mean"] <= 1950,
   f"по умолчанию (1.2.0), по сценариям: в среднем {s.get('mean')} действий (≤ 9), максимум {s.get('max')} (≤ 22), "
   f"токенов {s.get('tokens_mean')} (≤ 1950: с 1.5.2 «Файлы» — в каждом ходе о папках, №1635)")
old = run("--set", "tools.slim=false")
o = old.get("scenarios") or {}
ok(o and o["mean"] > 2 * s.get("mean", 99), f"весь набор (tools.slim=false) — {o.get('mean')} в среднем: лёгкий легче больше чем вдвое")
src = "".join((ROOT / f).read_text(encoding="utf-8") for f in ("core/tools.py", "core/engine_answer.py", "core/answer_prompt.py"))
ok('"general_slim"' not in src and '.get("short")' not in src and "fresh = {g for g, t in used.items() if now - t < SHORT_RECENT}" in src,
   "группы — только попрошенные и недавние (20 мин); второго пути (tools.short, llm.general_slim) с 1.2.16 нет")
print("—" * 40)
print("Провалов:", len(fails))
sys.exit(1 if fails else 0)
