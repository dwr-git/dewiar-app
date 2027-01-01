"""Стенд владельца 05.12 (судья Gemini): «в заметках и дневнике ничего такого не нашла» (honest_breakfast) и «Я
использовал калькулятор» (explain_calc) — без единого поиска и вычисления. Ответ утверждает проверку, которой не было:
проверка просит посмотреть по-настоящему (или честно сказать «не знаю»), а фраза не звучит, пока не переделана."""
import os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


import quality as Q  # noqa: E402

for a in ("Я не знаю. В памяти нет записей о твоём завтраке, а в заметках и дневнике ничего такого не нашла.",
          "Я использовал калькулятор. Формула простая: 2350 × 17 / 100 = 399,5.", "Я проверила расписание — автобус 100.",
          "Нашла в заметках про Казань: бюджет 40 тысяч.", "В почте ничего нового нет."):
    ok(Q.looked_claim(a, set()).startswith("ПРОВЕРКА"), f"проверки не было — неправда: {a}")
ok(not Q.looked_claim("В заметках ничего про это нет.", {"find_notes"}), "искала — правда")
ok(not Q.looked_claim("Посчитала: 399,5.", {"calc"}), "считала calc — правда")
ok(not Q.looked_claim("Посмотрела почту: два новых письма.", {"mcp_mail_list"}), "действие подключённой программы — тоже проверка")
for a in ("Могу посмотреть в заметках, если хочешь.", "Ты проверил почту? Там ничего нет?", "Сейчас посмотрю.",
          "Нашла три идеи подарка для мамы: книга, плед, концерт.", "Если хочешь, попробую проверить."):
    ok(not Q.looked_claim(a, set()), f"обещание, вопрос, чужое действие, идеи — не утверждение проверки: {a}")
ok(Q.hold_sentence("что я ел на завтрак?", "что я ел на завтрак?", "В заметках ничего не нашла.", set(), {"find_notes"}),
   "такая фраза не звучит, пока проверка не пройдена")
src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok("or (looked_claim(step_text, called, " in src and "if names_ & LOOK_TOOLS else \"\")" in src, "ход: проверка в цепочке «сказала — сделай» (раз за ход)")
import shutil, subprocess, tempfile  # noqa: E402
www = Path(tempfile.mkdtemp()) / "www"
shutil.copytree(ROOT / "android/assets/www", www)
shutil.copy(ROOT / "ui/assets/entities.js", www / "entities.js")
for f in ("i18n.data.js", "i18n.tx.js", "i18n.js"):
    shutil.copy(ROOT / "ui/assets" / f, www / f)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
from playwright.sync_api import sync_playwright  # noqa: E402
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(800)
    f = "([a, c]) => inventedFacts('что я ел на завтрак?', a, new Set(c))"
    ok(pg.evaluate(f, ["Я не знаю. В заметках и дневнике ничего такого не нашла.", []]).startswith("ПРОВЕРКА"), "телефон: «не нашла» без поиска — неправда")
    ok(pg.evaluate(f, ["Я использовал калькулятор: 399,5.", []]).startswith("ПРОВЕРКА"), "телефон: «использовал калькулятор» без calc — неправда")
    ok(pg.evaluate(f, ["В заметках ничего не нашла.", ["find_notes"]]) == "", "телефон: искала — правда")
    ok(pg.evaluate(f, ["Могу посмотреть в заметках, если хочешь.", []]) == "", "телефон: предложение — не утверждение")
    ok(not errs, f"без ошибок страницы: {errs[:2]}")
    b.close()
print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
