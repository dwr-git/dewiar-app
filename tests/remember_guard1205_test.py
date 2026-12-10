"""Владелец 05.12 (поездка на корпоратив): «посмотри мой автобус… запомни, где я живу и куда еду» — в памяти ничего, а
автобус Лира выдумала. Модель ответила, но remember не вызвала и «запомнила» не сказала — значит, и проверка «сказала —
сделала» молчала. Теперь явная просьба «запомни / запиши себе …» — гарантия программы: за ход не было ни одной записи —
факт кладёт в память программа (в журнал хода — как действие) и говорит, что записано. Сценарий экзамена remember_trip1205."""
import json, os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


import quality as Q  # noqa: E402

trip = "Посмотри, на каком автобусе мне ехать на корпоратив. Запомни: я живу на улице Притыцкого, 10, а корпоратив — на проспекте Победителей, 9."
f = Q.remember_asked(trip)
ok("Притыцкого, 10" in f and "Победителей, 9" in f and "Запомни" not in f and f.startswith("Со слов пользователя:"),
   f"«запомни» посреди длинной просьбы — факт целиком: {f!r}")
ok(Q.remember_asked("Мой адрес Притыцкого 10. Запомни его.") == "Со слов пользователя: Мой адрес Притыцкого 10.", "«запомни его» в конце — без «его»")
ok(Q.remember_asked("Запиши себе: у дочки аллергия на орехи").endswith("у дочки аллергия на орехи."), "«запиши себе» — тоже просьба запомнить")
for no in ("Ты запомнила мой адрес?", "не запоминай это, просто к слову: живу на Притыцкого", "Запомни: напомни завтра купить хлеб",
           "запомни", "Запомни, я потратил 500 рублей на такси", "Запомни для разговора: мою собаку зовут Бублик", "Лира, ты запомнишь, где я живу"):
    ok(not Q.remember_asked(no), f"не просьба запомнить факт (вопрос, отказ, напоминание, трата, пусто) — {no!r}")
ok({"remember", "save_note", "set_reminder", "money_add"} <= Q.MEMORY_TOOLS, "любая запись за ход — гарантия не нужна")

src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
g = src.index("fact_ = remember_asked(")
ok(g < src.index("import ledger\n            if ledger.on("), "гарантия — до ворот «сказала — сделала»: «запомнила» после неё — правда")
seg = src[g:g + 1800]
ok("not called_n & MEMORY_TOOLS" in seg and "self.workspace.remember(fact_)" in seg, "ход без записей — факт в память кладёт программа")
ok('self.emit("tool", name="remember"' in seg, "и в журнал хода — как действие (рентген, ворота, экзамен)")
ok("Записано в память: «" in seg and "sentences.put(note_)" in seg, "человек слышит, что записано")
sc = {x["id"]: x for x in json.loads((ROOT / "data/exam/scenarios.json").read_text(encoding="utf-8"))["scenarios"]}
ok("remember_trip1205" in sc and any(s.get("new") for s in sc["remember_trip1205"]["steps"]), "сценарий экзамена: попросил запомнить → новый разговор → помнит")
print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
