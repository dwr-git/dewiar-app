"""1.2.8 «Порядок в переключателях» (план «Дом для умной модели»): то, что давно включено всем, — в код, без переключателя;
«выключенные» ветки больше не живут. Шаг 1 — «куда вопрос» и крупные действия: llm.big_all (всем с 1.1.74), llm.expert (с
1.1.47), llm.route_layers (12.12), свои у крупных — dela, notes1, money1 (1.1.50), music1, mail1, tasks1, files1, close1;
и их одноразовые переносы expert_v, core2_v, big_v. Сохранённые прежде значения не читаются: «false» из старого файла не
возвращает россыпь узких.

Заодно — что показал прогон prefix_audit с экспертом без переключателя (класс фраз, а не одна): «Напиши стих про осень» уходило
эксперту «Близкие» (у модели два действия), «Прикинь бюджет: билеты 1200 и отель 3400» — эксперту денег без calc."""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
os.environ.setdefault("DEWIAR_CONFIG_DIR", tempfile.mkdtemp())
import domains as D  # noqa: E402
import settings  # noqa: E402

fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


GONE = ("big_all", "expert", "route_layers", "dela", "notes1", "money1", "music1", "mail1", "tasks1", "files1", "close1",
        "expert_v", "core2_v", "big_v")

# 1. переключателей нет — ни в умолчаниях, ни в коде
ok(not [k for k in GONE if k in settings.DEFAULTS["llm"]], f"умолчания llm без {', '.join(GONE[:4])}…")
src = {p.name: p.read_text(encoding="utf-8") for p in (ROOT / "core").glob("*.py")}
reads = [(n, k) for n, s in src.items() for k in GONE if re.search(r'get\(\s*"llm"\s*,\s*"' + k + r'"', s)]
ok(not reads, f"ядро их не читает: {reads[:5]}")
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok("function bigOn() { return !kidsOn(); }" in app and ".big_all" not in app, "телефон: крупные — всегда, кроме детского режима")

# 2. сохранённое «false» не читается: крупные на месте
with tempfile.TemporaryDirectory() as d:
    p = Path(d) / "settings.json"
    p.write_text(json.dumps({"llm": {k: False for k in GONE[:11]}}), encoding="utf-8")
    s = settings.Settings(p)
    specs = [{"name": n, "description": n, "parameters": {}} for n in ("set_reminder", "save_note", "money_add", "play_radio", "weather")]
    got = {x["name"] for x in D.big_swap(specs, s.get)}
    ok({"dela", "notes", "money", "music", "weather"} <= got and not got & {"set_reminder", "save_note", "money_add"},
       f"старый файл со всеми «false» — крупные всё равно: {sorted(got)}")
    ok(D.big_on(s.get) >= {"dela", "notes", "money", "music", "mail", "tasks", "files", "close"}, "big_on — все крупные")

# 3. «напиши» — сочинить или написать человеку (класс)
for q in ("Напиши стих про осень", "Напиши сочинение про лето", "Напиши мне сказку", "Лира, напиши поздравление для коллеги",
          "напиши код на питоне", "напиши короткий рассказ", "Напиши про котов", "напиши-ка стишок", "Напиши тост на свадьбу",
          "напиши резюме для вакансии", "напиши смешную историю", "напиши пожалуйста песню", "напиши, что такое квант",
          # ревью 1.2.8
          "напиши хокку про осень", "напиши пару строк о весне", "напиши роман", "напиши главу", "напиши новый пост",
          "напиши план на неделю", "напиши программу", "напиши перевод", "напиши весёлую песню", "напиши сценарий"):
    ok(D.expert_of(q, layers=True) != "close", f"«{q}» — не «Близкие»")
for q in ("Напиши маме, что опоздаю", "напиши Ане привет", "напиши брату, что я еду", "Напиши Саше привет", "напиши пожалуйста маме",
          "напиши Олегу, что встреча в 5", "напиши папе", "Лира, напиши жене, что люблю",
          # ревью 1.2.8: имена, фамилии и должности, похожие на «что сочинить»
          "напиши Роману привет", "напиши Романовой привет", "напиши Коротковой", "напиши Новосёлову, что всё ок", "напиши Веселовой",
          "напиши Планкину", "напиши главврачу, что я заболел", "напиши программисту", "напиши сценаристу", "напиши историку",
          "напиши переводчику, что текст готов", "напиши Ольге привет", "напиши Полине", "напиши Новикову", "напиши Платону"):
    ok(D.expert_of(q, layers=True) == "close", f"«{q}» — «Близкие»")
ok(D.expert_of("напиши письмо маме", layers=True) == "mail", "«напиши письмо маме» — почта")

# 4. «прикинь», «сложи» — посчитать, а не учёт денег
for q in ("Прикинь бюджет: билеты 1200 и отель 3400", "Прикинь расходы: 350 и 420", "сложи расходы 350 и 420"):
    ok(D.expert_of(q, layers=True) != "money", f"«{q}» — не эксперт денег (нужен calc)")
# ревью 1.2.8: «прикинь» в разговоре («прикинь, меня похвалили») и «сложи вещи» — не счёт; траты — по-прежнему деньги
for q in ("прикинь, у меня сегодня день рождения", "прикинь, начальник меня похвалил", "прикинь как я устал", "всё сложилось удачно",
          "сложи вещи в чемодан", "подели торт"):
    ok(D.expert_of(q, layers=True) != "info", f"«{q}» — не эксперт «узнать»")
ok(D.expert_of("поделись заметкой про покупки", layers=True) == "notes", "«поделись заметкой» — заметки («подели» не внутри слова)")
for q in ("потратил 350 на такси", "мои расходы за месяц", "запиши трату 500 на продукты", "прикинь, я потратил 500 на такси",
          "прикинь, сколько я потратил за месяц", "как сложился мой бюджет за месяц"):
    ok(D.expert_of(q, layers=True) == "money", f"«{q}» — эксперт денег")
ok(D.expert_of("Прикинь сумму 15 и 27", layers=True) == "info", "«Прикинь сумму 15 и 27» — эксперт «узнать» (calc)")

print("\nИТОГ:", "всё хорошо" if not fails else f"{len(fails)} ошибок")
sys.exit(1 if fails else 0)
