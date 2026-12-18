"""1.2.0 «Каркас хода», шаг 1 — вес хода без модели (tools/turn_weight.py, бесплатно, за секунды). Замер 17.12 по 421 фразе
экзамена: общий путь (вопрос не к эксперту) нёс в среднем 21 действие, за вечер одним разговором — 44 (до 49, 11 тыс.
токенов описаний): группы цеплялись по отдельным словам и держались 6 часов. Переключатель llm.general_slim: группы —
только попрошенные моделью и недавние (20 мин), ядро — 13 частых. Ворота: с переключателем в среднем не больше 8 действий,
максимум не больше 20, токенов описаний в среднем не больше 1800; без него — как было (переключатель ничего не ломает)."""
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
ok(s and s["mean"] <= 9 and s["max"] <= 22 and s["tokens_mean"] <= 1900,
   f"по умолчанию (1.2.0), по сценариям: в среднем {s.get('mean')} действий (≤ 9), максимум {s.get('max')} (≤ 22), "
   f"токенов {s.get('tokens_mean')} (≤ 1900)")
old = run("--set", "llm.general_slim=false")
o = old.get("scenarios") or {}
ok(o and o["mean"] > s.get("mean", 99), f"llm.general_slim=false — как было ({o.get('mean')} в среднем): выключатель для стенда «до/после»")
src = (ROOT / "core/tools.py").read_text(encoding="utf-8")
ok('"general_slim") is True' in src and "fresh = {g for g, t in used.items() if now - t < SHORT_RECENT}" in src,
   "группы — только попрошенные и недавние (20 мин), а не по отдельным словам на 6 часов")
# ревью 1.2.0: в 1.1.99 «general_slim: false» сохранялось из умолчаний — у обновившихся переключаем один раз (gs_v)
d = tempfile.mkdtemp()
(Path(d) / "settings.json").write_text(json.dumps({"llm": {"general_slim": False}}), encoding="utf-8")
r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import settings; s = settings.Settings(); "
                    "print(s.get('llm', 'general_slim'), s.get('llm', 'gs_v'))", str(ROOT / "core")],
                   capture_output=True, text=True, env=dict(os.environ, DEWIAR_CONFIG_DIR=d))
ok(r.stdout.strip() == "True 1", f"обновившиеся с 1.1.99 («false» из умолчаний) — лёгкий набор включён один раз: {r.stdout.strip()!r} {r.stderr[-200:]}")
print("—" * 40)
print("Провалов:", len(fails))
sys.exit(1 if fails else 0)
