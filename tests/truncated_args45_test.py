"""GitHub #45 (dewiar-app, 19.11): «Чат: аргументы инструмента, оборванные по лимиту длины, выполняются без пометки
_truncated — save_note сохраняет только начало заметки и отвечает „Записал“». В «Больших задачах» пометку учитывали, в
разговоре — нет: Toolbox.run её просто снимал. Теперь в разговоре: то, что меняет данные, с оборванными аргументами не
выполняется (модели — почему и как повторить частями, ход знает, что не сделано), а чтение и поиск выполняются как есть."""
import os, queue, sys, threading
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


from engine_tools import ToolsMixin  # noqa: E402
from engine_base import Turn  # noqa: E402

RAN = []


class Box:
    def policy(self, n): return True, False
    def title(self, n): return n
    def guard(self, n, a): return None, False, None
    def auto_ok(self, n, a): return True
    def describe(self, n, a): return n
    def run(self, n, a):
        RAN.append((n, dict(a)))
        return "Записал в папку Dewiar: заметка" if n == "save_note" else "нашлось: 2 заметки"


class E(ToolsMixin):
    def __init__(self):
        self.pending_confirm, self.events, self.follow_up_until, self.history, self.last_turn_time = None, [], 0, [], 0.0
        self.toolbox = Box()
    def emit(self, k, **d): self.events.append((k, d))
    def set_state(self, s): pass


def drained():
    q = queue.Queue()

    def run():
        while True:
            x = q.get()
            if isinstance(x, tuple):
                x[1].set()
    threading.Thread(target=run, daemon=True).start()
    return q


e = E()
t = Turn(1); t.asked = "запиши в заметки весь рецепт"
r = e._use_tool(t, {"name": "save_note", "args": {"title": "Рецепт", "text": "Тесто: мука 500 г, вода", "_truncated": True}}, drained())
ok(not RAN, f"оборванная заметка не сохранена: {RAN}")
ok("оборвался по лимиту длины" in str(r) and "частями" in str(r), f"модели — почему и как повторить: {str(r)[:120]}")
ok(any(n == "save_note" for n, _ in getattr(t, "tools_err", [])), "ход знает, что не сделано (за сделанное не выдаётся)")
t2 = Turn(2); t2.asked = "что у меня в заметках про рецепт"
r2 = e._use_tool(t2, {"name": "find_notes", "args": {"query": "рецеп", "_truncated": True}}, drained())
ok(RAN and RAN[-1][0] == "find_notes" and "_truncated" not in RAN[-1][1] and "нашлось" in str(r2), f"поиск с оборванным запросом — выполняется, без пометки: {RAN}")
RAN.clear()
t3 = Turn(3); t3.asked = "запиши в заметки рецепт"
e._use_tool(t3, {"name": "save_note", "args": {"title": "Рецепт", "text": "целиком"}}, drained())
ok(RAN and RAN[0][0] == "save_note", "целые аргументы — как раньше")

if fails:
    print(f"\n❌ провалов: {len(fails)}")
    sys.exit(1)
print("\n✅ оборванные по лимиту аргументы не выполняются молча")
