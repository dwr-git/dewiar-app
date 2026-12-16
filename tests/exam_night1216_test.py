"""Стенд «Живые просьбы» 15–16.12 шёл ночью (22:57–02:38) — экзамен сам себе испортил замер:
1) сценарии отмены («отмени ужин», «про цветы больше не нужно») требовали ещё и «напоминание поставлено как надо» —
   0/5 при судье 10/10: у отмены (только gone) такой проверки нет;
2) после полуночи «завтра» у Лиры — наступающий день (№1253), а проверки ждали календарное «завтра» и {date+N} от
   календарной даты: день сценария ночью — day0 (вчерашняя дата), как у Лиры; судье — то же правило словами."""
import asyncio, datetime as dt, os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


import exam  # noqa: E402
import when  # noqa: E402

night, day = dt.datetime(2026, 12, 16, 1, 30), dt.datetime(2026, 12, 16, 14, 0)
ok(exam.day0(night) == dt.date(2026, 12, 15) and exam.day0(day) == dt.date(2026, 12, 16) and exam.day0(night.timestamp()) == dt.date(2026, 12, 15),
   "day0: ночью — вчерашняя дата, днём — сегодняшняя (и по отметке времени)")
ok(exam.day0(night) + dt.timedelta(days=1) == when.word_day("завтра", night), "«завтра» экзамена ночью = «завтра» Лиры (when.word_day)")
ok(exam.fill("на {date+1}", dt.date(2026, 12, 15)) == "на 16 декабря", "{date+N} — от дня, который дали")


class Core:
    def __init__(self, items):
        self.items = items

    async def call(self, name, *a, **k):
        return self.items if name == "reminders" else []


t_night = night.timestamp()
tomorrow_night = dt.datetime.combine(when.word_day("завтра", night), dt.time(16, 0)).isoformat()
r = asyncio.run(exam.check_state(Core([{"id": "1", "text": "Отправить отчёт бухгалтеру", "at": tomorrow_night}]),
                                 {"reminder": {"any": ["отчёт"], "day": 1, "hm": "16:00"}}, t_night))
ok(r and r[0]["ok"], f"ночью «завтра в 16» = наступающий день — проверка «поставлено как надо» сдана: {r}")
r = asyncio.run(exam.check_state(Core([]), {"reminder": {"gone": ["ужин"]}}, t_night))
ok(not [c for c in r if c["name"] == "напоминание поставлено как надо"], f"отмена (только gone) — без «поставлено как надо»: {r}")
src = (ROOT / "core/exam.py").read_text(encoding="utf-8")
ok("Ночью, до 4 утра, «завтра» у помощника" in src, "судье ночью — правило «ночного завтра» словами")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
