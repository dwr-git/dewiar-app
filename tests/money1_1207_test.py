"""«Деньги» одним действием (CORE2, шаг 4; владелец 06.12: «~15 крупных инструментов с честным результатом вместо 110
узких»). money(op=add|find|report) вместо money_add / money_find / money_report у эксперта денег, за переключателем
llm.money1 (по умолчанию выключено — сначала стенд); после записи — итог месяца (модель видит настоящее, а не угадывает);
исправление (money_fix) остаётся отдельным — с подтверждением человека; быстрое подтверждение понимает и «Деньги»."""
import os, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
tmp = Path(tempfile.mkdtemp())
os.environ["DEWIAR_CONFIG_DIR"] = str(tmp / "cfg"); os.environ["DEWIAR_STATE_DIR"] = str(tmp / "st")
import tools_money as TM  # noqa: E402
import fast_confirm as F  # noqa: E402
from money import Money  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


m = Money(tmp / "money.json")
ctx = {"money": m, "turn_text": lambda: "запиши 25 рублей продукты"}
try:
    TM.t_money({"op": "fly"}, ctx); bad = ""
except Exception as e:  # noqa: BLE001
    bad = str(e)
ok("add" in bad and "report" in bad, "незнакомая операция — подсказка")
r = TM.t_money({"op": "add", "kind": "expense", "amount": 25, "category": "Продукты"}, ctx)
ok(r.startswith("Записано: расход") and "За этот месяц: расходы" in r, f"add: записано и итог месяца — «{r[-60:]}»")
TM.t_money({"op": "add", "kind": "income", "amount": 1000, "category": "Зарплата"}, dict(ctx, turn_text=lambda: "получил зарплату 1000"))
r = TM.t_money({"op": "add", "kind": "expense", "amount": 10, "category": "Транспорт"}, ctx)
ok("расходы 35" in r.replace(" ", " ") and "доходы 1" in r, f"итог считает всё за месяц: «{r[-60:]}»")
r = TM.t_money({"op": "add", "kind": "expense", "amount": 70000, "category": "Мебель", "note": "бюджет на мебель"}, ctx)
ok(r.startswith("Не записано") and "За этот месяц" not in r, "бюджет — не трата, итога нет")
r = TM.t_money({"op": "find", "amount": 10}, ctx)
ok("money_fix" in r and "10" in r, "find — как прежде, дальше money_fix")
r = TM.t_money({"op": "report"}, ctx)
ok("записей: 3" in r, "report — итоги")
s = F.confirm("запиши 26 рублей продукты", [{"name": "money", "args": {"op": "add"}}],
              [TM.t_money({"op": "add", "kind": "expense", "amount": 26, "category": "Продукты"}, ctx)])
ok(s.startswith("Записал расход 26") and "месяц" not in s, f"быстрое подтверждение — без итога месяца: «{s}»")
ok(F.confirm("отчёт за месяц", [{"name": "money", "args": {"op": "report"}}], ["…"]) == "", "отчёт — говорит модель")

import tools as T  # noqa: E402
import domains as D  # noqa: E402
import settings as S  # noqa: E402
ok("money" in T.TOOLS and '"more_tools", "dela", "money"' in (ROOT / "core/tools.py").read_text(encoding="utf-8"),
   "в общий список «Деньги» не попадают — только эксперту")
sub = [{"name": n} for n in ("money_add", "money_find", "money_fix", "money_report", "month_summary", "payments")]
out = [x["name"] for x in D.with_money(sub, {"name": "money"})]
ok(out == ["money", "money_fix", "month_summary", "payments"], f"у эксперта: одно «Деньги» вместо трёх, исправление — отдельно: {out}")
ok(S.DEFAULTS["llm"].get("money1") is True and S.DEFAULTS["llm"].get("core2_v") == 1, "переключатель llm.money1 — всем с 1.1.50 (стенд владельца 07.12 ×5 не хуже)")
ea = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok('ex_ == "money" and self.s.get("llm", "money1") is True' in ea, "в движке: эксперт денег и только с llm.money1")
sys.exit(1 if fails else 0)
