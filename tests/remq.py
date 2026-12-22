"""Перенос напоминаний на компьютере без всего движка: настоящие «Дела» (tools_remind.Reminders) + acts_quick (понимание —
core/rem_move.py). ask(фраза) -> (сделано, сказано); перенесено ли — смотреть в .reminders."""
from acts_quick import QuickMixin


class RemQ(QuickMixin):
    def __init__(self, reminders):
        self.reminders, self.history, self.said, self.events, self.s = reminders, [], [], [], {}

    def _g(self, m):
        import gender
        return gender.feminine(m)

    def emit(self, ev, **k):
        self.events.append((ev, k))

    def _reminder_public(self, x):
        return dict(x)

    def _say_quick(self, m, said=None, via=None, **k):
        m = self._g(m)
        self.said.append(m)
        self.history += [{"role": "user", "content": said}, {"role": "assistant", "content": m}]

    def ask(self, text):
        n = len(self.said)
        done = self._rem_reply_cmd(text) or self._rem_move_cmd(text)
        return bool(done), " ".join(self.said[n:])
