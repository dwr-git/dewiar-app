"""«Заметки» одним действием (CORE2, шаг 5): notes(op=new|add|find) вместо save_note / update_note / find_notes у эксперта
заметок, за переключателем llm.notes1 (по умолчанию выключено — сначала стенд). Результаты — те же честные: новая — путь,
дописано — «Готово, сохранено… теперь в заметке N знаков»."""
import os, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
tmp = Path(tempfile.mkdtemp())
os.environ["DEWIAR_CONFIG_DIR"] = str(tmp / "cfg"); os.environ["DEWIAR_STATE_DIR"] = str(tmp / "st")
os.environ["DEWIAR_WORKSPACE_DIR"] = str(tmp / "ws")
import tools as T  # noqa: E402
import tools_notes as TN  # noqa: E402
import domains as D  # noqa: E402
import settings as S  # noqa: E402
import workspace as W  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


s = S.Settings(tmp / "cfg" / "s.json")
ws = W.Workspace(s) if "settings" in W.Workspace.__init__.__code__.co_varnames or W.Workspace.__init__.__code__.co_argcount > 1 else W.Workspace()
ctx = {"settings": s, "workspace": ws}
try:
    TN.t_notes({"op": "fly"}, ctx); bad = ""
except Exception as e:  # noqa: BLE001
    bad = str(e)
ok("new" in bad and "find" in bad, "незнакомая операция — подсказка")
r = TN.t_notes({"op": "new", "title": "Ремонт", "text": "- купить краску"}, ctx)
ok("Ремонт" in r and "Записал" in r, f"new: «{r}»")
r = TN.t_notes({"op": "add", "note": "Ремонт", "text": "- позвонить мастеру"}, ctx)
ok(r.startswith("Готово, сохранено") and "теперь в заметке" in r, f"add: «{r[:80]}…»")
r = TN.t_notes({"op": "find", "query": "мастеру"}, ctx)
ok("Ремонт" in r, "find — находит")
ok("notes" in T.TOOLS and '"dela", "money", "notes")' in (ROOT / "core/tools.py").read_text(encoding="utf-8"), "в общий список не попадает — только эксперту")
sub = [{"name": n} for n in ("save_note", "find_notes", "update_note", "remember")]
ok([x["name"] for x in D.with_notes(sub, {"name": "notes"})] == ["notes", "remember"], "у эксперта: одно «Заметки» вместо трёх")
ok(S.DEFAULTS["llm"].get("notes1") is True and S.DEFAULTS["llm"].get("core2_v") == 1, "переключатель llm.notes1 — всем с 1.1.50 (стенд владельца 07.12 ×5 не хуже)")
ok('ex_ == "notes" and self.s.get("llm", "notes1") is True' in (ROOT / "core/engine_answer.py").read_text(encoding="utf-8"),
   "в движке: эксперт заметок и только с llm.notes1")
sys.exit(1 if fails else 0)
