"""№1449 (12.12): «Память и душа» — «узлы очень быстро вращаются»: при «Анимация: вкл» физика графа оставалась включённой, и
узлы с дугами без конца кружили. Раскладка готова — узлы стоят (физика выключается в обоих режимах); «Анимация» — только
огоньки по связям. №1447 (Mac): «Запись экрана» включена, а проверка macOS «нет» — снимок всё равно делается (mac1104)."""
import os, re, subprocess, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


src = (ROOT / "ui/studio/memory.js").read_text(encoding="utf-8")
stab = next((ln for ln in src.splitlines() if "stabilizationIterationsDone" in ln and "physics" in ln), "")
ok(re.search(r"physics:\s*\{\s*enabled:\s*false", stab) and "else" not in stab and "startPulses" in stab,
   "после раскладки физика выключается всегда, не только без анимации")
apply_ = src[src.index("function memMotionApply"):src.index("function drawSparks")]
ok("physics: { enabled: true }" not in apply_, "«Анимация: вкл» не включает физику снова (только огоньки)")
ok("mNet.getPositions()" in src and "n.x = p.x" in src, "ревью 1.1.79: новый узел при обновлении — рядом с соседом, а не в кучу в середине")
r = subprocess.run(["node", "--check", str(ROOT / "ui/studio/memory.js")], capture_output=True, text=True)
ok(r.returncode == 0, f"memory.js без ошибок синтаксиса {r.stderr[:200]}")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
