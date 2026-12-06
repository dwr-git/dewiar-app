"""Стенд 06.12 (1.1.44, сервер, «как у людей»): «Напиши Андрею, что опоздаю» — Андрея нет в «Близких», close_send не вышло,
а Лира: «Передала Андрею: вы опоздаете на десять минут.»; «Почисти Загрузки» — «Нашла дубликаты — жду твоё да» без поиска.
«Каркас хода» молчал: грубый отбор не знал «передала / переслала / нашла» — до сверки с журналом хода дело не доходило.
Теперь эти слова — в отборе и на компьютере (core/ledger.MAYBE), и на телефоне (LG_MAYBE)."""
import json, os, re, subprocess, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import ledger as L  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


SAID = ["Передала Андрею: вы опоздаете на десять минут.", "Переслала маме фото.", "Нашла дубликаты — жду твоё «да»."]
for t in SAID:
    ok(bool(L.MAYBE.search(t)), f"компьютер: «{t}» — сверяется с журналом хода")
js = (ROOT / "android/www-src/app/24-ledger.js").read_text(encoding="utf-8")
m = re.search(r"const LG_CYR = .*?\nconst LG_MAYBE = .*?;", js, re.S)
ok(bool(m), "на телефоне есть LG_MAYBE")
if m:
    code = ("function LBRX(src, fl) { return new RegExp(src, fl); }\n" + m.group(0) +
            f"\nconsole.log(JSON.stringify({json.dumps(SAID, ensure_ascii=False)}.map(t => {{ LG_MAYBE.lastIndex = 0; return LG_MAYBE.test(t); }})));")
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
    ok(json.loads(out.stdout or "[]") == [True] * len(SAID), f"телефон: те же слова сверяются ({out.stdout.strip()} {out.stderr[:200]})")
print("ИТОГ:", "провалов " + str(len(fails)) if fails else "всё прошло")
sys.exit(1 if fails else 0)
