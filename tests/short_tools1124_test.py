"""Лёгкий набор действий (1.0.70 — проба tools.short, 1.2.0 — у всех, с 1.2.16 — единственный путь): в вопросе — частые
действия; остальное ядро — группами «Мой день» и «Программа»: по словам вопроса, по недавнему делу или по просьбе модели
(more_tools). Пользовались — остаётся 20 минут. Подключённые программы (MCP, плагины) — целиком: в группах терялись (№507)."""
import os, sys, tempfile, time
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
os.environ.update(DEWIAR_STATE_DIR=str(tmp / "st"), DEWIAR_CONFIG_DIR=str(tmp / "cfg"))
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


import tools as T  # noqa: E402


class S:
    def __init__(self, **tools): self.d = {"tools": tools}

    def get(self, *k, default=None):
        cur = self.d
        for x in k:
            if not isinstance(cur, dict) or x not in cur:
                return default
            cur = cur[x]
        return cur


class MCP:
    def specs(self):
        return [{"name": f"mcp_seagate-work-organizer_{i}", "description": "[seagate-work-organizer] x", "parameters": {}} for i in range(4)]

    def server_of(self, n): return "seagate-work-organizer" if n.startswith("mcp_seagate") else ""
    def has(self, n): return n.startswith("mcp_seagate")


names = lambda xs: [x["name"] for x in xs]  # noqa: E731
size = lambda xs: sum(len(str(x)) for x in xs)  # noqa: E731
nb = lambda **t: T.Toolbox(S(**t), None)  # noqa: E731
a, b = nb(slim=False).specs("привет, как дела?"), nb().specs("привет, как дела?")
ok(len(b) < len(a) / 3 and size(b) < size(a) * 0.4, f"простой вопрос: действий {len(a)} → {len(b)}, объём {size(a)} → {size(b)} знаков")
core_b = [n for n in names(b) if n in T.TOOLS and n != "more_tools"]
ok(set(core_b) <= T.SHORT_CORE | T.GS_ALWAYS | {"use_skill", "read_skill_file"}, f"в вопросе — только частые: {sorted(core_b)}")
mt = next(x for x in b if x["name"] == "more_tools")["description"]
ok("day — Мой день" in mt and "app — Программа" in mt, "остальное — в списке групп more_tools")
for old in ({"short": True}, {"short": False}):
    ok(names(nb(**old).specs("привет, как дела?")) == names(b), f"сохранённое прежде tools.short={old['short']} не читается")
for q, want in (("напомни завтра в 9 позвонить маме", "set_reminder"), ("отметь, что уборку я сделал", "mark_done"),
                ("сделай громче", "set_volume"), ("что у меня в календаре на завтра", "calendar_list"),
                ("каждое утро присылай сводку", "schedule_job"), ("найди в интернете курс доллара", "web_search"), ("сколько свободной памяти", "system_status")):
    ok(want in names(nb().specs(q)), f"«{q}» — есть {want}")
ok("mark_done" in names(nb().specs("ну так", keep={"day"})), "модель попросила «day» — следующим шагом действия «Моего дня» есть")
ok(T.t_more_tools({"packs": ["day"]}, {}).startswith("Добавлены действия: Мой день"), "more_tools знает «day»")
ok(sum(n.startswith("mcp_") for n in names(T.Toolbox(S(), None, mcp=MCP()).specs("привет"))) == 4, "подключённая программа — целиком в каждом вопросе")
t = nb(); t.specs("что в календаре")
ok("calendar_list" not in names(t.specs("привет")), "предложенная и не тронутая — на следующий вопрос не остаётся")
t._used["day"] = time.time() - 10 * 60
ok("calendar_list" in names(t.specs("привет")), "пользовались 10 минут назад — осталась")
t._used["day"] = time.time() - 3600
ok("calendar_list" not in names(t.specs("привет")), "пользовались час назад — ушла (стенд 25.11: с 6 часами набор копился)")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
