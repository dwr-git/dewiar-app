"""«Базовый разговор» 03.12: «какие у меня будильники?», «на сколько стоит будильник?», «покажи напоминания» на компьютере —
по списку и без модели, как на телефоне (уходило модели — та могла сказать «чистый лист», не посмотрев). Будильники и
напоминания — все (и будильники, как на телефоне); дела по расписанию и утренняя сводка — не события; «на завтра» — только завтрашние."""
import os, sys
from datetime import datetime, timedelta
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import acts_quick  # noqa: E402

fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


class R:
    def __init__(self, items):
        self.items = items


class E(acts_quick.QuickMixin):
    def __init__(self, items):
        self.reminders, self.alarm, self.said = R(items), None, []

    def _say_quick(self, msg, said, via=None, **k):
        self.said.append(msg)


now = datetime.now().replace(second=0, microsecond=0)
tom7 = (now + timedelta(days=1)).replace(hour=7, minute=0)
iso = lambda d: d.strftime("%Y-%m-%dT%H:%M")   # noqa: E731
items = [{"id": "a1", "kind": "alarm", "at": iso(tom7), "text": "Будильник"},
         {"id": "r1", "kind": "reminder", "at": iso(now + timedelta(hours=1)), "text": "позвонить маме"},
         {"id": "r2", "kind": "reminder", "at": iso(now + timedelta(days=3)), "text": "оплатить свет"},
         {"id": "j1", "kind": "job", "at": iso(now + timedelta(hours=2)), "text": "обход почты"},
         {"id": "r3", "kind": "reminder", "at": iso(now + timedelta(hours=3)), "text": "старое", "paused": True}]


def ask(text, its=None):
    e = E(items if its is None else its)
    return e._alarm_list_cmd(text), (e.said or [""])[-1]


h, s = ask("Лира, на сколько стоит будильник?")
ok(h and s == "Будильник — завтра в 7:00.", f"«на сколько стоит будильник?» — по списку: {s!r}")
h, s = ask("какие у меня будильники")
ok(h and "7:00" in s and "маме" not in s, f"будильники — без напоминаний: {s!r}")
h, s = ask("Лира, покажи напоминания")
ok(h and s.startswith("Напоминаний: 3.") and "позвонить маме" in s and "оплатить свет" in s and "обход почты" not in s
   and "старое" not in s and "Будильник" in s, f"напоминания — с будильником (как на телефоне), без дел по расписанию и снятых: {s!r}")
h, s = ask("какие напоминания на завтра")
ok(h and s == "Одно напоминание: завтра в 7:00 — Будильник.", f"«на завтра» — только завтрашние: {s!r}")
h, s = ask("есть ли будильник на завтра?")
ok(h and "7:00" in s, f"«есть ли будильник на завтра?» — да: {s!r}")
h, s = ask("какие у меня будильники", [])
ok(h and s == "Будильников нет.", f"пусто — так и сказать: {s!r}")
for q in ("поставь будильник на семь", "напоминание купить хлеб", "отмени будильник", "какие у меня дела", "что такое будильник"):
    h, s = ask(q)
    ok(not h, f"«{q}» — не список (решают другие команды или модель)")
# голосом списки — без двоеточия: «добавь в список покупок хлеб и молоко» уходило модели, «запиши в список дел позвонить маме»
# становилось заметкой «В список дел позвонить маме»
from capture import parse as cap  # noqa: E402
c = cap("добавь в список покупок хлеб и молоко")
ok(c == {"op": "list", "name": "Список покупок", "items": ["хлеб", "молоко"]}, f"«добавь в список покупок хлеб и молоко» — в список: {c}")
c = cap("запиши в список дел позвонить маме")
ok(c == {"op": "list", "name": "Список дел", "items": ["позвонить маме"]}, f"«запиши в список дел позвонить маме» — в список, не заметка: {c}")
ok(cap("запиши в список") is None and cap("добавь в список покупок") is None, "без пунктов — не записываем пустое (решает модель)")
ok(cap("добавь в список покупок: хлеб")["items"] == ["хлеб"] and cap("добавь хлеб в покупки")["name"] == "Список покупок", "прежние виды — как были")
# «хорошо», «понятно», «ну ладно» без имени после ответа — тишина и сон; Лира спросила — это «да», к модели
from engine_base import ack_closes, ack_phrase, thanks_phrase  # noqa: E402
ok(all(ack_phrase(x) for x in ("хорошо", "Хорошо.", "ну ладно", "ок, понял", "понятно", "ага")), "отклики — узнаются")
ok(not any(ack_phrase(x) for x in ("хорошо, включи джаз", "ладно давай", "да", "понятно, а завтра?")), "просьба или «да» — не отклик")
ok(ack_closes([{"role": "assistant", "content": "Сейчас 7:57."}]) and not ack_closes([{"role": "assistant", "content": "Включить джаз?"}])
   and not ack_closes([]), "после вопроса Лиры «хорошо» — ответ на него, а не конец разговора")
ok(thanks_phrase("понятно, спасибо"), "«понятно, спасибо» — благодарность («Пожалуйста!» и сон), а не модели")
ok("ack_phrase(text) and ack_closes(" in (ROOT / "core/engine_audio.py").read_text(encoding="utf-8"), "отклик ловится в «ваша очередь» без имени")
src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok("self._alarm_list_cmd(text, via)" in src, "команда стоит в разговоре до модели")

# телефон — то же: будильники отдельно от напоминаний
import shutil, subprocess, tempfile  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402
tmp = Path(tempfile.mkdtemp()); www = tmp / "www"
shutil.copytree(ROOT / "android/assets/www", www)
for x in ("entities.js", "rich.js", "skins.js", "skins.css", "privacy.js", "closecrypto.js", "qrcode.js", "call.js", "codes.js"):
    if (ROOT / "ui/assets" / x).exists():
        shutil.copy(ROOT / "ui/assets" / x, www / x)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
shutil.copytree(ROOT / "ui/assets/arcade", www / "arcade", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 400, "height": 820})
    pg.on("pageerror", lambda x: errs.append(str(x)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(1000)
    r = pg.evaluate("""async () => { const say = async (t) => { const a = await quick(t); return a && a.say; };
      const e = [await say('какие у меня будильники'), await say('Лира, на сколько стоит будильник?')];
      const d = new Date(); d.setDate(d.getDate() + 1); d.setHours(7, 0, 0, 0); addAlarm('Будильник', d, 'alarm');
      addAlarm('позвонить маме', new Date(Date.now() + 3600e3), 'reminder');
      return e.concat([await say('Лира, на сколько стоит будильник?'), await say('есть ли будильник на сегодня'),
        await say('какие у меня будильники'), await say('покажи напоминания')]); }""")
    ok(r[0] == "Будильников нет." and r[1] == "Будильников нет.", f"телефон: будильников нет — так и сказать: {r[:2]}")
    ok(r[2] == "Будильник — завтра в 07:00.", f"телефон: «на сколько стоит будильник?» — по списку: {r[2]!r}")
    ok(r[3] == "Будильников на сегодня нет." and r[4] == r[2], f"телефон: «на сегодня» — только сегодняшние: {r[3:5]}")
    ok(r[5] and "позвонить маме" in r[5], f"телефон: «покажи напоминания» — как было: {r[5]!r}")
    b.close()
ok(not errs, f"без ошибок страницы: {errs[:2]}")
print("ИТОГ:", "OK" if not fails else f"{len(fails)} ошибок")
sys.exit(1 if fails else 0)
