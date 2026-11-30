"""№1188 (пакет 30.11, «Обучение»): последний шаг урока 5 «Давай поиграем» не засчитывался — фраза открывала окно игр
быстрым путём (_window_cmd) и ответ возвращался раньше, чем курс слышал фразу. Теперь курс слушает до всех быстрых путей
(игры, суфлёр, отдых, окна), и шаг засчитывается."""
import os
import re
import sys
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
sys.path.insert(0, str(ROOT / "tests"))
import srctext  # noqa: E402

fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


src = srctext.text(ROOT, "core/engine_answer.py")
body = src[src.find("    def _ask(self"):]
i_heard = body.find("self.course.heard(text)")
firsts = {n: body.find(k) for n, k in (("суфлёр", 'self.emit("prompter", kind="open")'), ("отдых", "self._rest_voice(text)"),
                                       ("игра", "self._game_voice(text)"), ("окна", "self._window_cmd(text)"),
                                       ("компьютер", "self._pc_cmd(text)"))}
ok(i_heard > 0 and all(i_heard < v for v in firsts.values() if v > 0) and body.count("self.course.heard(text)") == 1,
   f"курс слышит фразу до быстрых путей (один раз): {firsts}, курс — {i_heard}")

import course as C  # noqa: E402
steps = [s for L in C.BY_ID["week"]["lessons"] for s in L["steps"]] if "week" in C.BY_ID else \
    [s for c in C.BY_ID.values() for L in c["lessons"] for s in L["steps"]]
rx = next((s["rx"] for s in steps if "поиграем" in s.get("say", "")), None)
ok(rx and re.search(rx, "давай поиграем"), "фраза «Давай поиграем» подходит к шагу урока")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
