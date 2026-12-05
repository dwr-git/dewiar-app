"""«Короткая подсказка» и новый разговор (1.1.42, стенд 05.12): группы действий прошлых разговоров держались 20 минут, и за
экзамен копились почти все — 54 действия вместо ядра, подсказка короче всего на 4 %. Теперь новый разговор начинает набор
действий с чистого листа — только когда «Короткая подсказка» включена; выключена — ничего не трогаем."""
import os, sys, tempfile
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
from answer_prompt import PromptMixin  # noqa: E402


class S:
    def __init__(self, short):
        self.d = {"tools": {"short": short}}

    def get(self, *k, default=None):
        cur = self.d
        for x in k:
            if not isinstance(cur, dict) or x not in cur:
                return default
            cur = cur[x]
        return cur


class Conv:
    def archive(self, h):
        pass

    def reset(self):
        pass

    def public(self, h):
        return {}


class E(PromptMixin):
    def __init__(self, short):
        self.toolbox, self.conv, self.history, self.events = T.Toolbox(S(short), None), Conv(), [{"role": "user"}], []

    def emit(self, *a, **k):
        self.events.append(a)


names = lambda xs: {x["name"] for x in xs}  # noqa: E731
e = E(True)
e.toolbox.specs("что у меня в календаре на завтра")
ok("calendar_list" in names(e.toolbox.specs("привет")), "в разговоре про календарь группа «Мой день» держится")
e.new_conversation()
ok("calendar_list" not in names(e.toolbox.specs("привет")), "новый разговор — набор действий снова только ядро")
ok(not e.history and e.events, "разговор при этом начат заново, как раньше")

e = E(None)
e.toolbox.specs("что у меня в календаре на завтра")
before = dict(e.toolbox.__dict__.get("_used", {})), dict(e.toolbox.__dict__.get("_offered", {}))
e.new_conversation()
after = dict(e.toolbox.__dict__.get("_used", {})), dict(e.toolbox.__dict__.get("_offered", {}))
ok(before == after, "«Короткая подсказка» выключена — набор не трогаем")

print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
