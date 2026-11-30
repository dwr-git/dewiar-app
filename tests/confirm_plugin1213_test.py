"""№1213 (30.11, «Домашний кинотеатр»): «Лира каждый раз просит разрешение на использование плагина… Как это можно
включить один раз». Действие плагина спрашивало «Выполнить?» каждый раз, и сказать «всегда» было нельзя. Теперь у вопроса
о действии плагина — «всегда» (голосом и кнопкой): это действие этого плагина дальше без вопроса (настройка tools.confirm,
та же, что в студии); опасное (защита сама просит подтверждения) — по-прежнему каждый раз."""
import os, queue, sys, threading, time
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import srctext  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


from engine_tools import ToolsMixin  # noqa: E402
from engine_base import Turn  # noqa: E402
import tools as T  # noqa: E402


class E(ToolsMixin):
    def __init__(self):
        self.pending_confirm, self.events, self.follow_up_until = None, [], 0

    def emit(self, k, **d):
        self.events.append((k, d))

    def set_state(self, s):
        pass


def ask(e, turn, q, reply, **kw):
    sent, said, out = queue.Queue(), [], {}

    def drain():
        while True:
            x = sent.get()
            if isinstance(x, tuple):
                x[1].set()
                return
            said.append(x)
    threading.Thread(target=drain, daemon=True).start()
    th = threading.Thread(target=lambda: out.update(r=e._confirm(turn, q, sent, timeout=5, **kw))); th.start()
    for _ in range(50):
        if e.pending_confirm:
            break
        time.sleep(0.05)
    e._answer_confirm(reply)
    th.join(6)
    return out.get("r"), said


e = E(); t = Turn(1)
q = "Выполнить действие «Плагин «Домашний кинотеатр»: stop_tv»?"
r, said = ask(e, t, q, "всегда", always="plugin", again=0)
ok(r == "always" and "действие плагина больше не буду" in said[0], f"вопрос о действии плагина — с «всегда»: {said}")
ev = [d for k, d in e.events if k == "confirm"][-1]
ok(ev.get("always") is True and "плагина" in (ev.get("always_title") or ""), "кнопка «Всегда» в виджете и «Чате» — с подписью про плагин")
r, said = ask(e, t, q, "да", always="plugin", again=1)
ok(r is True and said == ["Выполнить и это?"], f"второй за ход — коротко: {said}")
src = srctext.text(ROOT, "core/engine_tools.py")
ok('self.s.update({"tools": {"confirm": {name: False}}})' in src and "self.mcp.has(name) and not why and not warn_q" in src,
   "«всегда» запоминается для этого действия плагина; после чтения чужого текста и опасное — спрашиваем всё равно")


class M:
    def has(self, n): return n == "mcp_movie_stop"
    def server_of(self, n): return "movie"
    def needs_confirm(self, n): return True


class S:
    def __init__(self, conf): self.conf = conf
    def get(self, *k, default=None): return self.conf if k == ("tools", "confirm") else default


tb = T.Toolbox.__new__(T.Toolbox)
tb.mcp, tb.hooks, tb.skills = M(), {}, None
tb.s = S({})
ok(tb.policy("mcp_movie_stop") == (True, True), "по умолчанию действие плагина спрашивает")
tb.s = S({"mcp_movie_stop": False})
ok(tb.policy("mcp_movie_stop") == (True, False), "после «всегда» — без вопроса")
print("ИТОГ:", "все проверки пройдены" if not fails else f"не пройдено {len(fails)}")
sys.exit(1 if fails else 0)
