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

    def get(self, i):
        return next((dict(x) for x in self.items if x["id"] == i), None)

    def remove(self, i):
        self.items[:] = [x for x in self.items if x["id"] != i]

    def update(self, i, patch):
        for x in self.items:
            if x["id"] == i:
                x.update(patch)
                return dict(x)


class E(acts_quick.QuickMixin):
    def __init__(self, items):
        self.reminders, self.alarm, self.said = R(items), None, []

    def _say_quick(self, msg, said, via=None, **k):
        self.said.append(msg)

    def emit(self, *a, **k):
        pass

    def _reminder_public(self, x):
        return dict(x)


now = datetime.now().replace(second=0, microsecond=0)
# до 4 утра «завтра» — наступающий день, то есть сегодня (№1253) — прогон после полуночи падал (06.12, 02:00)
TOMORROW = "сегодня" if datetime.now().hour < 4 else "завтра"
tom7 = (now + timedelta(days=1)).replace(hour=7, minute=0)
iso = lambda d: d.strftime("%Y-%m-%dT%H:%M")   # noqa: E731
items = [{"id": "a1", "kind": "alarm", "at": iso(tom7), "text": "Будильник"},
         # сегодняшнее: через час — но не за полночь (прогон в 23:56 давал «завтра в 0:56», 09.12)
         {"id": "r1", "kind": "reminder", "at": iso(min(now + timedelta(hours=1), now.replace(hour=23, minute=59))
                                                   if now.hour >= 4 else now + timedelta(hours=1)), "text": "позвонить маме"},
         {"id": "r2", "kind": "reminder", "at": iso(now + timedelta(days=3)), "text": "оплатить свет"},
         {"id": "t1", "kind": "timer", "at": iso(now + timedelta(minutes=5)), "text": "Таймер"},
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
ok(h and s.startswith("Напоминаний: 3.") and "позвонить маме" in s and "оплатить свет" in s and "обход почты" not in s and "Таймер" not in s
   and "старое" not in s and "Будильник" in s, f"напоминания — с будильником (как на телефоне), без дел по расписанию и снятых: {s!r}")
# до 4 утра «завтра» — нынешнее число (№1253): эти три проверки — для дня
h, s = ask("какие напоминания на завтра")
ok(now.hour < 4 or h and s == "Одно напоминание: завтра в 7:00 — Будильник.", f"«на завтра» — только завтрашние: {s!r}")
h, s = ask("есть ли будильник на завтра?")
ok(now.hour < 4 or h and "7:00" in s, f"«есть ли будильник на завтра?» — да: {s!r}")
h, s = ask("какие у меня будильники", [])
ok(h and s == "Будильников нет.", f"пусто — так и сказать: {s!r}")
for q in ("поставь будильник на семь", "напоминание купить хлеб", "отмени будильник", "отключи будильник", "Лира, отключи будильник", "проверь будильник", "какие у меня дела", "что такое будильник"):
    h, s = ask(q)
    ok(not h, f"«{q}» — не список (решают другие команды или модель)")
# «удали напоминание позвонить врачу» — снято (было: «удали» = «-ли», как «позвонили», — «Отметила… первое дело»)
import dayplan  # noqa: E402
ok(dayplan.parse_done("удали напоминание позвонить врачу") is None and dayplan.parse_done("позвонил врачу"), "«удали …» — не «сделано»")
its = [dict(x) for x in items]
e = E(its)
ok(e._rem_del_cmd("Лира, удали напоминание позвонить маме") and not any(x["id"] == "r1" for x in its)
   and e.said[-1].startswith("Напоминание «позвонить маме»") and e.said[-1].endswith("удалено."), f"«удали напоминание позвонить маме» — снято: {e.said[-1:]}")
ok(e._rem_del_cmd("отмени напоминание про свет") and not any(x["id"] == "r2" for x in its), "«отмени напоминание про свет» — снято")
ok(not e._rem_del_cmd("удали напоминание купить хлеб") and any(x["id"] == "a1" for x in its), "не нашлось — решает модель, будильник не тронут")
two = [{"id": "x1", "kind": "reminder", "at": iso(now + timedelta(hours=1)), "text": "позвонить маме"},
       {"id": "x2", "kind": "reminder", "at": iso(now + timedelta(hours=5)), "text": "позвонить маме"}]
ok(not E(two)._rem_del_cmd("удали напоминание позвонить маме"), "два одинаковых — модель спросит, какое")
# «будильник на 6:30 по будням» ставился на 18:30 (повтор в 1–6 без «утра» считался дневным и у будильника)
import when  # noqa: E402
for q in ("поставь будильник на 6:30 по будням", "разбуди в 6:30 по будням", "будильник на 6:30 каждый день"):
    r = when.parse(q)
    ok(r and r["repeat"]["time"] == "06:30" and r["at"].hour == 6, f"«{q}» — в 6:30 утра: {r and (r['at'], r['repeat'])}")
r = when.parse("напоминай каждый день в 3 пить таблетку")
ok(r and r["repeat"]["time"] == "15:00", "напоминание «каждый день в 3» — днём, как раньше")
# «перенеси напоминание забрать ребёнка на 19:00» — без модели; время не цифрами или два подходящих — модели
its = [{"id": "m1", "kind": "reminder", "at": iso(now.replace(hour=18, minute=0) + timedelta(days=1)), "text": "забрать ребёнка"},
       {"id": "m2", "kind": "reminder", "at": iso(now + timedelta(days=2)), "text": "оплатить свет"}]
e = E(its)
ok(e._rem_move_cmd("Лира, перенеси напоминание забрать ребёнка на завтра в 19:00") and its[0]["at"].endswith("T19:00:00")
   and e.said[-1].startswith("Перенёс «забрать ребёнка»: было ") and e.said[-1].endswith("стало " + TOMORROW + " в 19:00."), f"перенесено: {e.said[-1:]} {its[0]['at']}")
ok(e._rem_move_cmd("перенеси напоминание забрать ребёнка на утро") and its[0]["at"].endswith("T09:00:00") and "стало " in e.said[-1],
   f"часть дня — час из неё, с ответом «было — стало» (1.2.13: слой rem_move): {e.said[-1:]}")
ok(not e._rem_move_cmd("перенеси встречу с Игорем на 15:00"), "не нашлось напоминания — модели (может, это календарь)")
# «поставь ещё один таймер на 5 минут», «отмени таймер на 5 минут» (при двух таймерах — тот, что на 5)
r = when.parse("поставь ещё один таймер на 5 минут")
ok(r and r["kind"] == "timer" and 290 <= (r["at"] - datetime.now()).total_seconds() <= 310, f"«ещё один таймер на 5 минут» — таймер: {r and r['at']}")
ok((when.parse("заведи еще один будильник на 8") or {}).get("kind") == "alarm", "«ещё один будильник на 8» — будильник")
its = [{"id": "t10", "kind": "timer", "at": iso(now + timedelta(minutes=10)), "text": "Таймер"},
       {"id": "t5", "kind": "timer", "at": (datetime.now() + timedelta(minutes=4, seconds=50)).isoformat(timespec="seconds"), "text": "Таймер"}]
e = E(its)
ok(e._timer_cmd("отмени таймер на 5 минут") and [x["id"] for x in its] == ["t10"], f"«отмени таймер на 5 минут» — снят пятиминутный: {[x['id'] for x in its]}")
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
# «что в списке покупок?», «что купить?» — пункты сразу (на компьютере чтения списка не было — модель искала по заметкам)
import tempfile as _tf  # noqa: E402
wsd = Path(_tf.mkdtemp()); (wsd / "Заметки").mkdir()
(wsd / "Заметки/Список покупок.md").write_text("# Список покупок\n\n- хлеб\n- молоко\n- [x] яйца\n- [ ] сыр\n", encoding="utf-8")
(wsd / "Заметки/Список дел.md").write_text("# Список дел\n\n", encoding="utf-8")


os.environ["DEWIAR_WORKSPACE"] = str(wsd)
import workspace as WSM  # noqa: E402
e = E([]); e.workspace = WSM.Workspace(None)                 # чтение списка — workspace.list_items (1.1.64)
ok(e._list_read_cmd("Лира, что в списке покупок?") and e.said[-1] == "Список покупок — 3: хлеб, молоко, сыр.", f"«что в списке покупок?» — пункты, без вычеркнутых: {e.said[-1:]}")
ok(e._list_read_cmd("что купить") and "хлеб" in e.said[-1], "«что купить?» — список покупок")
ok(e._list_read_cmd("прочитай список дел") and e.said[-1] == "«Список дел» пуст.", f"пустой — так и сказать: {e.said[-1:]}")
n0 = len(e.said)
ok(not e._list_read_cmd("что в списке фильмов"), f"списка нет — решает модель (поищет): {e.said[n0:]}")
ok(not e._list_read_cmd("составь список покупок"), "«составь список» — не чтение")
# «вычеркни молоко из списка покупок» — сразу, без модели
os.environ["DEWIAR_WORKSPACE"] = str(wsd)
import workspace as WSM  # noqa: E402
(wsd / "Заметки/Список покупок.md").write_text("# Список покупок\n\n- хлеб\n- молоко 2 л\n- сыр\n", encoding="utf-8")
e = E([]); e.workspace = WSM.Workspace(None)
ok(e._list_del_cmd("Лира, вычеркни молоко из списка покупок") and e.said[-1] == "Вычеркнула из «Список покупок»: молоко 2 л."
   and "молоко" not in (wsd / "Заметки/Список покупок.md").read_text(encoding="utf-8"), f"«вычеркни молоко из списка покупок»: {e.said[-1:]}")
ok(e._list_del_cmd("удали хлеб и сыр из покупок") and "хлеб" not in (wsd / "Заметки/Список покупок.md").read_text(encoding="utf-8"),
   "«удали хлеб и сыр из покупок» — оба")
ok(not e._list_del_cmd("вычеркни икру из списка покупок") and not e._list_del_cmd("удали файл из папки"), "нет такого пункта или не список — решает модель")
# «что у меня в заметках?» — сколько и последние, как на телефоне
import time as _t  # noqa: E402
(wsd / "Заметки/Рецепт борща.md").write_text("# Рецепт борща\n", encoding="utf-8"); _t.sleep(0.05)
(wsd / "Заметки/Идея подарка.md").write_text("книга\n", encoding="utf-8")
e = E([]); e.workspace = WSM.Workspace(None)
ok(e._notes_show_cmd("Лира, что у меня в заметках?") and e.said[-1].startswith("Вот ваши заметки — 4 заметки, новые сверху: «Идея подарка», «Рецепт борща»"),
   f"«что у меня в заметках?» — сколько и последние: {e.said[-1:]}")
ok(not e._notes_show_cmd("запиши в заметки купить хлеб"), "«запиши в заметки…» — не сюда")
# «что сейчас играет?» — по плееру; ничего не играет — модели (может, про другую программу)
class Rd:
    def __init__(self, st):
        self.st = st

    def status(self):
        return self.st


e = E([]); e.radio = Rd({"playing": True, "station": "Relax FM", "paused": ""})
ok(e._playing_cmd("Лира, что сейчас играет?") and e.said[-1] == "Играет «Relax FM».", f"«что сейчас играет?» — станция: {e.said[-1:]}")
e.radio = Rd({"playing": False, "station": "", "paused": "Relax FM"})
ok(e._playing_cmd("какая это станция") and e.said[-1].startswith("На паузе «Relax FM»"), "на паузе — так и сказать")
e.radio = Rd({"playing": False, "station": "", "paused": ""})
ok(not e._playing_cmd("что играет") and not e._playing_cmd("что за погода"), "не играет — решает модель; другое — не сюда")
its = [dict(x) for x in items]
e = E(its)
ok(e._alarm_off_cmd("удали будильник на 8") and any(x["id"] == "a1" for x in its) and e.said[-1].startswith("Будильника на 8 нет. Стоит: завтра в 7:00"),
   f"«удали будильник на 8», а стоит на 7:00 — ничего не снято, сказано, какой стоит: {e.said[-1:]}")
ok(e._alarm_off_cmd("удали будильник на 7") and not any(x["id"] == "a1" for x in its), "«удали будильник на 7» — снят")
its = [dict(x) for x in items]
e = E(its)
ok(e._alarm_off_cmd("Лира, отключи будильник") and not any(x["id"] == "a1" for x in its) and "снят" in e.said[-1],
   f"«отключи будильник» — снят (в 1.1.31 «отключи» принималось за имя — и звучал список): {e.said[-1:]}")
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
    r = pg.evaluate("""async () => { const a = await quick('поставь будильник на 6:30 по будням'), b = await quick('напоминай каждый день в 3 пить таблетку');
      const l = JSON.parse(D.alarms() || '[]'), x = l.find(y => /таблетк/.test(y.title)) || { at: 0 }, z = l.filter(y => y.kind === 'alarm').pop();
      return [a && a.say, b && b.say, new Date(x.at).getHours(), new Date(z.at).getHours()]; }""")
    ok(r[3] == 6 and r[2] == 15 and "3 утра" in (r[1] or ""), f"телефон: будильник по будням в 6:30 — утром; «каждый день в 3» — в 15:00 с подсказкой: {r}")
    r = pg.evaluate("""async () => { const p = radio.playing, c = radio.current; radio.playing = () => true; radio.current = () => ({ name: 'Relax FM' });
      try { const a = await quick('Лира, что сейчас играет?'); return a && a.say; } finally { radio.playing = p; radio.current = c; } }""")
    ok(r == "Играет «Relax FM».", f"телефон: «что сейчас играет?» — станция: {r!r}")
    r = pg.evaluate("""async () => { const d = new Date(); d.setDate(d.getDate() + 1); d.setHours(8, 15, 0, 0); addAlarm('Будильник', d, 'alarm');
      const a = await quick('Лира, отключи будильник на 8:15'); return [a && a.say, JSON.parse(D.alarms() || '[]').some(x => x.kind === 'alarm' && new Date(x.at).getHours() === 8)]; }""")
    ok(r[0] and "снят" in r[0] and not r[1], f"телефон: «отключи будильник на 8:15» — снят: {r}")
    r = pg.evaluate("""async () => { const d = new Date(); d.setDate(d.getDate() + 1); d.setHours(7, 0, 0, 0); const x = addAlarm('Будильник', d, 'alarm');
      const a = await quick('удали будильник на 9'); const still = JSON.parse(D.alarms() || '[]').some(y => y.id === x.id); cancelAlarm(x.id); return [a && a.say, still]; }""")
    ok(r[0] and r[0].startswith("Будильника на 9 нет") and r[1], f"телефон: «удали будильник на 9», а стоит на 7 — не снят: {r}")
    r = pg.evaluate("""async () => { const d = new Date(); d.setDate(d.getDate() + 1); d.setHours(18, 0, 0, 0); addAlarm('забрать ребёнка', d, 'reminder');
      const a = await quick('Лира, перенеси напоминание забрать ребёнка на завтра в 19:30');
      const x = JSON.parse(D.alarms() || '[]').filter(y => y.title === 'забрать ребёнка');
      const b = await quick('перенеси встречу с Игорем на 15:00');
      return [a && a.say, x.length, x[0] && new Date(x[0].at).getHours(), x[0] && new Date(x[0].at).getMinutes(), b && b.say]; }""")
    ok(r[0] and r[0].startswith("Перенёс «забрать ребёнка»: было ") and r[0].endswith("стало " + TOMORROW + " в 19:30.") and r[1] == 1 and r[2] == 19 and r[3] == 30 and not r[4],
       f"телефон: «перенеси напоминание … на завтра в 19:30» — одно, на 19:30; встреча не из напоминаний — модели: {r}")
    r = pg.evaluate("""async () => { const a = await quick('какие у меня напоминания на завтра');
      relAsk = { rel: 'mom', at: Date.now() }; const b = await quick('напиши маме что я опоздаю'); const c = relAsk; relAsk = null;
      return [a && a.say, b && b.say, !!c]; }""")
    ok(now.hour < 4 or r[0] and "Позвонить врачу" not in r[0] and ("завтра" in r[0] or r[0].startswith("На завтра")), f"телефон: «напоминания на завтра» — только завтрашние: {r[0]!r}")
    ok(not (r[1] or "").startswith("Не нашёл"), f"телефон: после «как мама записана?» просьба «напиши маме…» — не имя контакта: {r[1]!r}")
    r = pg.evaluate("""async () => { const say = async (q) => { const a = await quick(q); return a && a.say; };
      const a = await say('поставь таймер на 10 минут'), b = await say('поставь ещё один таймер на 5 минут'), c = await say('отмени таймер на 5 минут');
      const l = JSON.parse(D.alarms() || '[]').filter(x => x.kind === 'timer').map(x => x.title); await say('отмени все таймеры'); return [b, c, l]; }""")
    ok(r[0] == "Таймер на 5 минут." and r[1] == "Таймер отменён." and r[2] == ["Таймер на 10 минут"], f"телефон: «ещё один таймер на 5», «отмени таймер на 5 минут» — тот самый: {r}")
    import datetime as dt_
    far = dt_.date.today() + dt_.timedelta(days=40)                 # не «31 декабря»: в сам этот день ответ — «Это сегодня»
    far = f"{far.day} " + "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()[far.month - 1]
    r = pg.evaluate("""async (far) => { const say = async (q) => { const a = await quick(q); return a && a.say; };
      return [await say('Лира, добавь в список покупок хлеб и молоко'), await say('что в списке покупок'), await say('вычеркни молоко из списка покупок'),
        await say('что купить'), await say('запиши в список дел позвонить маме'), await say('сколько дней до ' + far),
        notes().find(n => n.title === 'Список покупок').text]; }""", far)
    ok(r[0].endswith("в «Список покупок»: хлеб, молоко. Теперь там 2 пункта.") and r[1] == "Список покупок — 2: хлеб, молоко." and r[2].endswith("из «Список покупок»: молоко.")
       and r[3] == "Список покупок — 1: хлеб." and r[4].endswith("в «Список дел»: позвонить маме.") and r[6] == "- хлеб",
       f"телефон: списки, как на компьютере (та же заметка «Список покупок» с пунктами «- …»): {r}")
    ok(r[5] and r[5].startswith(f"Дней до {far}:"), f"телефон: «сколько дней до {far}» — по календарю: {r[5]!r}")
    r = pg.evaluate("""async () => { addAlarm('позвонить врачу', new Date(Date.now() + 7200e3), 'reminder');
      const a = await quick('удали напоминание позвонить врачу');
      return [a && a.say, JSON.parse(D.alarms() || '[]').some(x => x.title === 'позвонить врачу'), (doneStats().today || 0)]; }""")
    ok(r[0] and r[0].startswith("Напоминание «позвонить врачу» (") and r[0].endswith(") удалено.") and not r[1] and r[2] == 0,
       f"телефон: «удали напоминание позвонить врачу» — снято, а не «сделано»: {r}")
    b.close()
ok(not errs, f"без ошибок страницы: {errs[:2]}")
print("ИТОГ:", "OK" if not fails else f"{len(fails)} ошибок")
sys.exit(1 if fails else 0)
