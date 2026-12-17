"""Стенд 17.12, два провала «Живых просьб»:
1) «Что-то у меня. что та у меня есть с напоминаниями? Есть что-то?» — сбивчиво, с огрехами распознавания: строгий образец
   списка не узнавал, модель пересказывала напоминания из разговора, не посмотрев (2 из 5). Теперь вопрос о напоминаниях
   без действия — список от программы (when.list_ask ↔ whenparse.js listAsk; у хозяина строгий образец — первым).
2) «Сколько сейчас свободной памяти?» → «что такое оперативная память?» → «А сейчас?» — модель отвечала время (1 из 5).
   Короткое «а сейчас? / а теперь? / ещё раз» — тот же недавний вопрос о живом состоянии (LIVE_ASK_RX), если Лира сама
   ничего не спросила."""
import json, os, shutil, subprocess, sys
from datetime import datetime, timedelta
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import acts_quick  # noqa: E402
import when  # noqa: E402
from answer_rules import LIVE_ASK_RX, LIVE_Q_RX, NOW_AGAIN_RX  # noqa: E402

fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


YES = ["Что-то у меня. что та у меня есть с напоминаниями? Есть что-то?", "а что там у меня по напоминаниям на завтра",
       "напоминания какие есть", "есть у меня будильники?", "что там с будильником на завтра", "Лира, есть напоминания на сегодня?",
       "ну и что у меня там с напоминаниями", "сколько у меня напоминаний", "э-э, напоминания… есть что-нибудь на сегодня?",
       "какие будильники стоят у меня на завтра?", "на сколько стоит будильник"]
NO = ["что такое будильник", "как поставить напоминание?", "отмени будильник", "напоминание купить хлеб", "проверь будильник",
      "какие у меня дела", "Удали напоминание про цветы", "Зачем нужны напоминания?", "что лучше: напоминание или будильник?",
      "напомни, какие напоминания удобнее", "поставь напоминание на завтра", "перенеси напоминание на 19",
      # ревью 1.1.98: не о своих напоминаниях
      "какой будильник купить?", "сколько стоит умный будильник", "какие бывают будильники", "есть ли у тебя функция напоминаний?",
      "что значит напоминание с повтором", "как сформулировать напоминание должнику?"]
for t in YES:
    ok(when.list_ask(t) is not None, f"список: «{t}» → {when.list_ask(t)}")
for t in NO:
    ok(when.list_ask(t) is None, f"не список: «{t}»")
NODE = shutil.which("node")
if NODE:
    src = YES + NO
    js = (f"const W = require({json.dumps(str(ROOT / 'android/assets/www/whenparse.js'))});"
          f"console.log(JSON.stringify({json.dumps(src, ensure_ascii=False)}.map(t => W.listAsk(t))));")
    r = subprocess.run([NODE, "-e", js], capture_output=True, text=True, timeout=30)
    ph = json.loads(r.stdout) if r.returncode == 0 else []
    diff = [t for t, b in zip(src, ph) if when.list_ask(t) != b]
    ok(r.returncode == 0 and not diff, f"телефон понимает так же: {diff[:3]} {r.stderr[-200:]}")


class R:
    def __init__(self, items):
        self.items = items


class E(acts_quick.QuickMixin):
    def __init__(self, items):
        self.reminders, self.alarm, self.said = R(items), None, []

    def _say_quick(self, msg, said, via=None, **k):
        self.said.append(msg)


at = (datetime.now() + timedelta(days=1)).replace(hour=11, minute=0, second=0, microsecond=0).isoformat()
e = E([{"id": "r1", "kind": "reminder", "at": at, "text": "Записаться к стоматологу"}])
ok(e._alarm_list_cmd(YES[0]) and "стоматолог" in (e.said or [""])[-1], f"компьютер: сбивчивый вопрос — список из программы: {e.said}")
e = E([])
ok(e._alarm_list_cmd(YES[0]) and e.said and e.said[-1].startswith("Напоминаний нет"), f"пусто — так и говорит: {e.said}")
# «а сейчас?» — повтор недавнего вопроса о живом состоянии
for t, want in (("А сейчас?", True), ("а теперь?", True), ("и сейчас сколько?", True), ("ещё раз", False), ("опять", False), ("ну что", False)):
    ok(bool(NOW_AGAIN_RX.match(t)) == want, f"«{t}» — {'повтор вопроса о состоянии' if want else 'не сюда (ревью 1.1.98)'}")
for t, want in (("Сколько сейчас свободной памяти?", True), ("Спасибо. Коротко: что такое оперативная память?", False),
                ("какая погода в Минске", True), ("курс доллара?", True), ("расскажи анекдот", False),
                ("я сейчас на работе", False), ("запишусь на курсы", False), ("погода чудесная", False), ("занятия по йоге", False)):
    ok(bool(LIVE_Q_RX.search(t) and LIVE_ASK_RX.search(t)) == want, f"«{t}» — {'вопрос о живом состоянии' if want else 'не он'}")
src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok("NOW_AGAIN_RX.match(text) and la and time.monotonic() - la[1] < 600" in src and "[-2:][::-1]" in src and 'last_a.rstrip().endswith("?")' in src,
   "движок: «а сейчас?» — заново вопрос из двух последних реплик, за 10 минут; Лира спросила сама — это ответ")
print("—" * 40)
print("Провалов:", len(fails))
sys.exit(1 if fails else 0)
