"""План «Стабильно», шаг 2 — умение описано один раз (владелец: «одна функция — одно место и одно название на компьютере и
телефоне»). До: у 39 общих действий описания для модели расходились — совпадало одно; правка на компьютере не доходила до
телефона. Теперь умения ядра (Дела, Деньги, Заметки, Память) — в data/skills.json: общее описание + только то, чем платформы
правда различаются (параметры, как устроено). Компьютер (core/tools.py) и телефон (app.js, константа SKILLS при сборке)
берут текст оттуда; правка — у обоих сразу."""
import json, os, re, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import tools  # noqa: E402

sk = {k: v for k, v in json.loads((ROOT / "data/skills.json").read_text(encoding="utf-8")).items() if not k.startswith("_")}
ok(len(sk) >= 10, f"умений ядра в общем файле: {len(sk)}")
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
part = (ROOT / "android/www-src/app/12-tools.js").read_text(encoding="utf-8")
m = re.search(r"^const SKILLS = (\{.*\});", app, re.M)
ok(m and json.loads(m.group(1)) == sk, "в app.js — тот же файл умений (собирается tools/app_join.py)")
for n, s in sk.items():
    ok(set(s) <= {"text", "pc", "phone"} and s.get("text"), f"{n}: общее описание есть, лишних полей нет")
    ok(n in tools.TOOLS and tools.TOOLS[n][0] == tools.skill_text(n), f"{n}: компьютер — описание из общего файла")
    ok(f'{{ name: "{n}", description: skill("{n}")' in part, f"{n}: телефон — описание из общего файла")
    ok(not re.search(r"(?<![а-яё])(?:телефон|компьютер)", s["text"], re.I), f"{n}: в общем тексте нет слов одной платформы")
ok("{CUR}" not in tools.TOOLS["money_add"][0] and "основная валюта" in tools.TOOLS["money_add"][0], "компьютер: {CUR} — «основная валюта»")
ok('replace(/\\{CUR\\}/g, CUR)' in part, "телефон: {CUR} — валюта человека")
# правка одного умения — его проверки, а не весь набор (tools/test_impact.py, владелец 13.11: «проверка за 15–20 минут»)
sys.path.insert(0, str(ROOT / "tools"))
import test_impact as TI  # noqa: E402
if TI.MAP.is_file():
    TI.changed = lambda base: ["data/skills.json", "android/assets/www/app.js"]   # правка умения меняет и строку SKILLS в app.js
    TI.skills_changed = lambda base: {"money_add"}
    TI.app_only_skills = lambda base: True
    got, why = TI.pick("HEAD", verbose=False)
    ok(got != "ALL" and len(got) < 150 and "money_twin1210_test.py" in got and "skills_one1210_test.py" in got,
       f"правка «money_add» — только её проверки: {len(got) if got != 'ALL' else 'ВСЕ'} ({why[-1] if why else ''})")
if fails:
    sys.exit(1)
print("ALL OK")
