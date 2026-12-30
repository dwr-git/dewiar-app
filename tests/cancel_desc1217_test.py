"""Стенд 17.12 (экзамен «Живые просьбы», 8 провалов из 30): «Удали напоминание, которое было на 18:00», «Слушай, напоминание
про цветы больше не нужно, я уже полил», «То, что я тебя только что попросил… ты это отмени», «Удали напоминание на 18:00 —
каждую пятницу проверить расходы» уходили модели, а та отвечала «Отменила…» и не отменяла (проверка дописывала «Поправлюсь:
на самом деле я этого не сделал»). Теперь понимает программа — один слой на компьютер и телефон (when.cancel_ask /
cancel_pick ↔ whenparse.js cancelAsk / cancelPick). Класс: время (цифрами, словами, «на 6 вечера»), слова дела, «больше не
нужно», «только что / последнее», обращение и связки в начале. Не сюда: «поставь напоминание удалить фото», «напомни отменить
подписку», «удали все напоминания», будильник, перенос."""
import json, os, shutil, subprocess, sys
from datetime import datetime, timedelta
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import acts_quick  # noqa: E402
import when  # noqa: E402

fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


YES = ["А теперь удали напоминание, которое было на 18:00.", "Слушай, напоминание про цветы больше не нужно, я уже полил",
       "То, что я тебя только что попросил, напомнить через 50 минут приготовить ужин, ты это отмени",
       "А теперь удали напоминание, которое было на 18:00. За каждую пятницу, пропроверить расходы.",
       "удали напоминание позвонить врачу", "Лира, отмени напоминание про подарок", "отмени последнее напоминание",
       "удали напоминание на шесть вечера", "Напоминание на 9 утра больше не нужно", "лира убери напоминание про стоматолога",
       "Сними, пожалуйста, напоминание про таблетки", "напоминание про собаку можно удалить", "ну и удалите напоминание в 21:30",
       # №1631: «событие» — тоже оно (soft: без слов о нём хозяин снимает только поставленное сейчас)
       "удали это событие", "отмени событие", "удали событие позвонить маме", "событие про врача больше не нужно", "убери мероприятие на 18:00"]
NO = ["поставь напоминание удалить фото", "напомни завтра отменить подписку", "удали все напоминания", "отмени будильник",
      "удали файл", "перенеси напоминание на 19", "мне больше не нужно это", "напоминай каждую пятницу удалять спам",
      "отмени таймер", "что у меня с напоминаниями?", "сделай напоминание убрать в комнате",
      # ревью 1.1.98: «последнее / только что» без слова о напоминании — не сюда
      "удали последнее сообщение", "отмени последнее действие", "удали последнее фото", "удали то, что я только что написал",
      "удали только что записанную заметку", "отмени то, что я только что поставил", "надо напомнить удалить фото",
      "удали все события", "отмени событие и поставь на 10", "какие события сегодня"]
for t in YES:
    ok(when.cancel_ask(t) is not None, f"снять: «{t}» → {when.cancel_ask(t)}")
for t in NO:
    ok(when.cancel_ask(t) is None, f"не про снятие: «{t}»")
NODE = shutil.which("node")
if NODE:
    js = (f"const W = require({json.dumps(str(ROOT / 'android/assets/www/whenparse.js'))});"
          f"console.log(JSON.stringify({json.dumps(YES + NO, ensure_ascii=False)}.map(t => W.cancelAsk(t))));")
    r = subprocess.run([NODE, "-e", js], capture_output=True, text=True, timeout=30)
    ph = json.loads(r.stdout) if r.returncode == 0 else []
    pc = [when.cancel_ask(t) for t in YES + NO]
    pc = [x and {"desc": x["desc"], "time": list(x["time"]) if x["time"] else None, "recent": x["recent"], "soft": x["soft"]} for x in pc]
    diff = [t for t, a, b in zip(YES + NO, pc, ph) if a != b]
    ok(r.returncode == 0 and not diff, f"телефон понимает так же: {diff[:3]} {r.stderr[-200:]}")


class R:
    def __init__(self, items):
        self.items = items

    def remove(self, i):
        self.items[:] = [x for x in self.items if x["id"] != i]


class E(acts_quick.QuickMixin):
    def __init__(self, items):
        self.reminders, self.alarm, self.said = R(items), None, []

    def _say_quick(self, msg, said, via=None, **k):
        self.said.append(msg)

    def emit(self, *a, **k):
        pass


now = datetime.now().replace(second=0, microsecond=0)
tom = (now + timedelta(days=1)).replace(hour=18, minute=0)
iso = lambda d: d.strftime("%Y-%m-%dT%H:%M:%S")   # noqa: E731


def rem(i, text, at, made=0):
    return {"id": i, "kind": "reminder", "at": iso(at), "text": text, "created": iso(now - timedelta(minutes=made))}


cases = [  # (что стоит, что сказали, какое снято или None — решает модель / честный ответ)
    ([rem("a", "Проверить расходы", tom), rem("b", "Полить цветы", tom.replace(hour=20))], YES[0], "a"),
    ([rem("a", "Вечером полить цветы", tom.replace(hour=21)), rem("b", "Позвонить маме", tom)], YES[1], "a"),
    ([rem("a", "Позвонить маме", tom, 30), rem("b", "Приготовить ужин", now + timedelta(minutes=50), 1)], YES[2], "b"),
    ([rem("a", "Проверять расходы", tom), rem("b", "Позвонить маме", tom), rem("c", "Проверить расходы", tom.replace(hour=19))], YES[3], "a"),
    ([rem("a", "Проверить расходы", tom), rem("b", "Позвонить маме", tom)], "отмени последнее напоминание", None),
    ([rem("a", "Проверить расходы", tom, 9), rem("b", "Позвонить маме", tom.replace(hour=11), 2)], "отмени последнее напоминание", "b"),
    ([rem("a", "Проверить расходы", tom), rem("b", "Позвонить маме", tom)], "удали напоминание на 18:00", None),
    ([rem("a", "Выгулять собаку", tom.replace(hour=6))], "удали напоминание на 18:00", None),
    ([rem("a", "Выгулять собаку", tom.replace(hour=18))], "удали напоминание на 6", "a"),
    # ревью 1.1.98: слова названы, а не подходят — не снимаем «любое на это время» или «последнее»
    ([rem("a", "Проверить расходы", tom), rem("b", "Позвонить врачу", tom.replace(hour=9)), rem("c", "Купить хлеб", tom.replace(hour=12), 0)],
     "удали напоминание про врача на 18:00", None),
    ([rem("a", "Проверить расходы", tom, 9), rem("c", "Купить хлеб", tom.replace(hour=12), 1)], "удали напоминание про цветы которое я недавно просил", None),
    ([rem("a", "Выгулять собаку", tom.replace(hour=9))], "удали напоминание вечером в 9", None),
    ([rem("a", "Выгулять собаку", tom.replace(hour=9)), rem("b", "Позвонить маме", tom.replace(hour=21))], "удали напоминание вечером в 9", "b"),
    ([rem("a", "Выпить воды", tom.replace(hour=10))], "отмени напоминание про воду", "a"),
]
for items, say, want in cases:
    its = [dict(x) for x in items]
    e = E(its)
    did = e._rem_del_cmd(say)
    gone = [x["id"] for x in items if not any(y["id"] == x["id"] for y in its)]
    ok(gone == ([want] if want else []), f"«{say}» при {[x['text'] + ' ' + x['at'][11:16] for x in items]}: снято {gone}, сказано {e.said}")
e = E([rem("a", "Выгулять собаку", tom.replace(hour=6))])
ok(e._rem_del_cmd("удали напоминание на 18:00") and e.said and e.said[0].startswith("На 18:00 напоминаний нет. Сейчас стоят:"),
   f"на названное время ничего — так и говорит, со списком: {e.said}")
# ревью 1.1.98: часть суток словом и полночь — «утром в 12» = 12:00, «ночью в 12» и «в 12 ночи» = 0:00 (компьютер и телефон)
N0 = datetime(2026, 12, 17, 15, 0)
H12 = [("напомни утром в 12 позвонить", 12), ("напомни ночью в 12 выключить свет", 0), ("напомни в 12 ночи проверить", 0),
       ("напомни завтра днём в 2 забрать посылку", 14), ("напомни вечером в 9 вынести мусор", 21)]
for t, h in H12:
    r = when.parse(t, N0)
    ok(r and r["at"].hour == h, f"«{t}» — {h}:00: {r and r['at']}")
if NODE:
    js = (f"const W = require({json.dumps(str(ROOT / 'android/assets/www/whenparse.js'))}); const now = new Date(2026, 11, 17, 15, 0);"
          f"console.log(JSON.stringify({json.dumps([t for t, _ in H12], ensure_ascii=False)}.map(t => new Date(W.parse(t, now).at).getHours())));")
    r = subprocess.run([NODE, "-e", js], capture_output=True, text=True, timeout=30)
    ok(r.returncode == 0 and json.loads(r.stdout) == [h for _, h in H12], f"телефон — те же часы: {r.stdout.strip()} {r.stderr[-200:]}")
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok("hitOk(title, stems(desc), desc.split(\" \"))" in app and "keys.has(sk(w))" in app and "listAsk(text)" in app,
   "телефон: короткие слова по падежам («про воду» ↔ «Выпить воды»), список — по фразе со знаками, как на компьютере")
print("—" * 40)
print("Провалов:", len(fails))
sys.exit(1 if fails else 0)
