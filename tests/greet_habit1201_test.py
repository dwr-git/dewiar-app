"""Владелец 01.12, 21:01 (в который раз): «открыл вечером компьютер — опять сообщила, что завтра нужно взять карту на
обед… боролись с этим много раз». Итог дня привычки уже не называл (данные без привычек + проверка quality.habit_said),
а «С возвращением» и утренняя сводка шли мимо проверки: модель брала привычку из «Скоро» (не фильтровалось) или из
памяти и говорила её. Теперь: «Скоро» без привычек; приветствие и сводка — ход без привычек (назвала — фраза не звучит,
ответ переделывается), и проверка ловит привычку «на завтра»."""
import os, sys, types
from datetime import datetime, timedelta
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


import engine_music as EM  # noqa: E402
from quality import habit_said  # noqa: E402
now = datetime.now()
t1, t2 = (now + timedelta(minutes=20)).strftime("%H:%M"), (now + timedelta(minutes=50)).strftime("%H:%M")
if (now + timedelta(minutes=50)).date() != now.date():
    print("около полуночи — «Скоро» не проверяю")
else:
    cal = {"days": {now.date().isoformat(): [
        {"type": "reminder", "time": t1, "title": "Обед, не забудь взять карту", "id": "r1"},
        {"type": "reminder", "time": t2, "title": "Позвонить Андрею про договор", "id": "r2"}]}}
    e = types.SimpleNamespace(reminders=types.SimpleNamespace(items=[{"id": "r1", "text": "Обед, не забудь взять карту", "kind": "reminder",
                                                                      "repeat": {"kind": "weekly", "days": [0, 1, 2, 3, 4]}},
                                                                     {"id": "r2", "text": "Позвонить Андрею про договор", "kind": "reminder"}]),
                              done=types.SimpleNamespace(items=[]), calendar_month=lambda y, m: cal)
    e._habits = types.MethodType(EM.MusicMixin._habits, e)
    e._habit_pred = types.MethodType(EM.MusicMixin._habit_pred, e)
    up = EM.MusicMixin._upcoming(e)
    ok([x[1] for x in up] == ["Позвонить Андрею про договор"], f"«Скоро» при возвращении — без привычки «взять карту»: {up}")

# 01.12, 20:56 (снимок владельца): «…а завтра к 12:28 не забудь карту на обед» — у него это ДЕЛО по расписанию, не
# напоминание; дела в привычки не попадали
ej = types.SimpleNamespace(reminders=types.SimpleNamespace(items=[
    {"id": "j1", "kind": "job", "text": "Обед не забудь взять карту", "repeat": {"kind": "weekly", "days": [0, 1, 2, 3, 4]}},
    {"id": "j2", "kind": "job", "preset": "evening", "text": "Итог дня: что сделано из дел на сегодня…", "repeat": {"kind": "daily"}},
    {"id": "j3", "kind": "job", "brief": True, "text": "Утренняя сводка", "repeat": {"kind": "daily"}}]), done=types.SimpleNamespace(items=[]))
ids, texts = EM.MusicMixin._habits(ej)
ok("j1" in ids and "Обед не забудь взять карту" in texts, f"повторяющееся ДЕЛО — тоже привычка: {ids}, {texts}")
ok("j2" not in ids and "j3" not in ids, "сами итог дня и утренняя сводка — не привычки (иначе проверка ловила бы «итог» в итоге)")
ej._habits = types.MethodType(EM.MusicMixin._habits, ej)
hp = EM.MusicMixin._habit_pred(ej)
ok(habit_said("Сегодняшняя задача уже позади, а завтра к 12:28 не забудь карту на обед.", hp), "«завтра к 12:28 не забудь карту на обед» — поймано по делу")
import acts_day  # noqa: E402
day_cls = [v for v in vars(acts_day).values() if isinstance(v, type) and hasattr(v, "agenda_context")][0]
tom = (now + timedelta(days=1)).date()
cal2 = {"days": {now.date().isoformat(): [], tom.isoformat(): [
    {"type": "reminder", "kind": "job", "id": "j1", "time": "12:28", "title": "Обед не забудь взять карту", "repeat": {"kind": "weekly"}},
    {"type": "reminder", "id": "r9", "time": "15:00", "title": "Позвонить Андрею"}]}}
import engine_tools as ETL  # noqa: E402
ag_eng = types.SimpleNamespace(AGENDA_Q=ETL.ToolsMixin.AGENDA_Q, WEEKDAY_Q=ETL.ToolsMixin.WEEKDAY_Q, calendar_month=lambda y, m: cal2,
                               workspace=types.SimpleNamespace(memory_get=lambda: ""), _habits=ej._habits)
greet = ("Дела и напоминания на сегодня: нет.\n\n[Пользователь вернулся к компьютеру — первый раз за день, не было 9 ч] Поздоровайся первым, "
         "коротко скажи главное на сегодня из этих данных: погода, встречи и дела, что ждёт, важные письма, что готово.")
ag = day_cls.agenda_context(ag_eng, greet)
if ag:
    plan_part = ag.split("Повторяющ")[0] if "Повторяющ" in ag else ag
    ok("Обед" not in plan_part.split("\n", 1)[-1] and "Позвонить Андрею" in ag, f"«С возвращением»: в планах на завтра — без ежедневного дела: {ag[-300:]!r}")
else:
    print("справка о планах для приветствия пуста — дела туда не попадают вовсе")

h = types.SimpleNamespace(titles=["обед не забудь взять карту"])
ok(habit_said("Добрый вечер, Миша! Завтра нужно взять карту на обед.", h), "«завтра нужно взять карту на обед» — привычка названа")
ok(habit_said("Привет, Миша. Скоро обед, не забудь взять карту.", h), "«скоро обед, не забудь взять карту» — тоже")
ok(not habit_said("С возвращением, Миша! В 21:30 — загрузить видео на Ютуб.", h), "разовое дело — можно")
src = srctext.text(ROOT, "core/engine_answer.py")
ok('str(shown or "").startswith("👋") or "[Утро с Лирой]" in text' in src and "turn.no_habits = True" in src,
   "приветствие «С возвращением» и утренняя сводка — ход без привычек (проверка habit_said и тишина фразы)")

if fails:
    print(f"\n❌ провалов: {len(fails)}")
    sys.exit(1)
print("\n✅ привычки не звучат ни в итоге, ни в приветствии, ни в сводке")
