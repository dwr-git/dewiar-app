"""Вычитание 1.1.81 (с 1.2.15 — без переключателя llm.lean_rules): правила «Дел», «Заметок», «Денег», «СЧЁТ» и «КАРТИНКИ» — не
отдельным куском подсказки, а в описании самого действия (data/skills.json — крупные, core/tools.py — calc, show_images):
одно место у способности, подсказка короче на ~1,5 тыс. знаков. Решает набор включённых крупных, а не действия хода —
иначе кэш начала запроса пропадает (prefix_cache1104). Узкое в ходе само (детский режим, дело по расписанию) — правило
остаётся; набор действий неизвестен — все правила. Телефон — так же (doneRules)."""
import json, os, re, subprocess, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import answer_prompt as A  # noqa: E402
import done as D  # noqa: E402
import tools as T  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


ON = {("llm", "big_all"): True, ("llm", "dela"): True, ("llm", "notes1"): True, ("llm", "money1"): True, ("llm", "music1"): True,
      ("llm", "rules_with_tools"): False}


class S:
    def __init__(self, **kw): self.v = {**ON, **{("llm", k): v for k, v in kw.items()}}
    def get(self, *k, default=None): return self.v.get(k, default)


class E(A.PromptMixin):
    pass


def rules(names, **kw):
    e = E(); e.s, e._rule_names = S(**kw), None if names is None else set(names); e._music_service = lambda: "radio"
    return e._tool_rules()


PLAN, NOTE, MONEY, CALC, PIC = "ДЕЛА. «Запланируй", "сохраняй заметку (save_note)", "записывай в учёт денег", "СЧЁТ:", "КАРТИНКИ:"
lean_a, lean_b = rules({"dela", "notes", "money", "calc", "show_images", "web_search"}), rules({"web_search", "weather"})
ok(not any(x in lean_a for x in (PLAN, NOTE, MONEY, CALC, PIC)), "крупные включены — правил дел, заметок, денег, счёта и картинок в подсказке нет")
ok(lean_a == lean_b, "одинаково в любом ходе (есть ли крупные в этом ходе или нет) — кэш начала запроса цел")
ok("СЛОВА НЕ ДЕЙСТВУЮТ" in lean_a and "СХЕМЫ:" in lean_a, "общее (слова не действуют, схемы) — на месте")
full = rules(None)
import domains as DM  # noqa: E402
big = lambda x: DM.as_big(x, DM.big_on(None))   # noqa: E731 — в подсказке действия названы крупными именами
ok(all(big(x) in full for x in (PLAN, NOTE, MONEY, CALC, PIC)), "набор действий хода неизвестен — все правила")
ok(rules({"web_search"}, big_all=False, lean_rules=False) == rules({"web_search"}), "сохранённые «big_all: false» (1.2.8) и «lean_rules: false» (1.2.15) не читаются — правила те же")
kids = rules({"set_reminder", "mark_done", "save_note"})
ok(PLAN in kids and "mark_done" in kids and NOTE in kids, "узкие в ходе (детский режим, дело по расписанию) — их правила остаются")
ok(len(full) - len(lean_a) > 1200, f"подсказка короче на {len(full) - len(lean_a)} знаков")
# куда переехало: в описание способности
sk = json.loads((ROOT / "data/skills.json").read_text(encoding="utf-8"))
# 1.1.83: и «запомни сразу», «свой дневник», «большое — задачей» — в описаниях remember, write_diary и «Задач»
MEM, DIARY, TASK = "запомни одной фразой (remember)", "запиши туда (write_diary)", "запусти фоновую задачу (start_task)"
lean_t = rules({"tasks", "remember", "write_diary", "web_search"}, tasks1=True)
ok(not any(x in lean_t for x in (MEM, DIARY, TASK)), "remember, дневник и «Задачи» — правил в подсказке нет")
ok(all(big(x) in full for x in (MEM, DIARY, TASK)), "и они — когда набор неизвестен")
ok(TASK in rules({"start_task"}), "узкий start_task в ходе (дело по расписанию) — его правило остаётся")
ok("без лишних вопросов" in sk["remember"]["text"] and "длина и стиль ответов" in sk["remember"]["text"], "remember: «сразу, без вопросов; как любит, чтобы работали» — в описании")
ok("твой опыт жизни" in T.TOOLS["write_diary"][0] and "результат-файл" in T.TOOLS["tasks"][0] and "media-transcribe" in T.TOOLS["tasks"][0],
   "дневник и «Задачи» — правила в своём описании")
ok("План на день" in sk["dela"]["text"] and "встречу с Ирой" in sk["dela"]["text"] and "рядом могут быть чужие" in sk["dela"]["text"]
   and "undo" in sk["dela"]["text"], "«Дела»: план на день, встреча — дело, не перечислять чужим, отмена отметки — в описании")
ok("[[Название другой заметки]]" in sk["notes"]["text"] and "#тег" in sk["notes"]["text"], "«Заметки»: связи [[…]] и #теги — в описании")
ok("НЕ это, а remember" in sk["money"]["text"], "«Деньги»: бюджет — не трата — в описании")
import tools as T  # noqa: E402
ok("покажи сам расчёт" in T.TOOLS["calc"][0] and "как о показанных" in T.TOOLS["show_images"][0], "calc и show_images — правила в своём описании")
# телефон
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok("function leanRules() { try { return bigOn(); }" in app
   and "if (!leanRules()) parts.push(doneRules())" in app and '(leanRules() ? "" : "СЧЁТ:' in app and '(leanRules() ? "СХЕМЫ: " : "КАРТИНКИ И СХЕМЫ:' in app,
   "телефон: правила дел, счёта и картинок — с крупными в описании действий, без крупных (детский режим, big_all=false) — в подсказке")
ok("покажи сам расчёт с числами" in app and "говори о них как о показанных; не говори «вот изображение»" in app, "телефон: calc и show_images — правила в своём описании")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
