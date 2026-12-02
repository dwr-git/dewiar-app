"""№1262 (02.12, GigaChat, «чей Крым»): «недостаточно технической информации… спотыкается, указывая на мои папки с
данными». В вопрос уходили отрывки из папок персонажа, к вопросу не относящиеся (MCU/…SVO Output.csv), — и фильтр тем
поставщика (content_filter) мог сработать на них. Теперь: отказ фильтра при отрывках из папок — один повтор без них;
отказ и тогда — честно: фильтр срабатывает на сам вопрос."""
import os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import engine_base as EB  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


kb = "ТВОИ ЗНАНИЯ (папки): MCU/0305 SVO Output.csv — …"
msgs = [{"role": "system", "content": "правила"}, {"role": "user", "content": "чей крым\n\n" + kb},
        {"role": "user", "content": [{"type": "text", "text": "вопрос\n\n" + kb}, {"type": "image_url", "image_url": {"url": "x"}}]}]
out = EB.strip_text(msgs, kb)
ok(kb not in str(out) and "чей крым" in out[1]["content"] and out[2]["content"][1]["type"] == "image_url", f"отрывки убраны, вопрос и картинки на месте: {out[1]['content']!r}")
ok(msgs[1]["content"].endswith(kb), "исходные сообщения не тронуты")
src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
br = src[src.find('elif "content_filter" in str(e) and kbt'):src.find('elif "content_filter" in str(e) and kbt') + 1500]
ok("turn.cf_retry = True" in br and "strip_text(msgs, kbt)" in br and "фильтр срабатывает на сам вопрос" in br, "отказ фильтра — один повтор без отрывков, потом честно")
ok("turn.kb_text = kb.strip()" in src, "отрывки из папок запоминаются в ходе")
sys.exit(1 if fails else 0)
