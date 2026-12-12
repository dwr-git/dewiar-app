"""№1445 (12.12): «Сколько сейчас свободной оперативной памяти?» — второй раз Лира отвечала прежней цифрой из истории:
факты от инструментов шли в историю с пометкой «опирайся на это, не ищи заново», и для меняющегося состояния это неверно.
Класс — всё, что меняется само: память и процессор, погода, время, почта и сообщения, дела и задачи, итоги денег, экран,
вывод команд о памяти и месте, поиск курса и новостей; внешний IP — нет (facts1022). Такие факты и результаты вызовов в истории — со временем, когда узнано (дата и часы — строка не меняется от
хода к ходу, кэш подсказки цел), и пометкой «это меняется — если спрашивают, как сейчас, узнай заново»."""
import os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import engine_base as E  # noqa: E402
from answer_rules import hist_calls, team_window  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


live = [("system_status", {}, "Свободно 7,4 ГБ ОЗУ из 16"), ("weather", {"city": "Минск"}, "+3, облачно"),
        ("read_emails", {}, "3 новых письма"), ("list_reminders", {"when": "сегодня"}, "2 дела"),
        ("money_report", {}, "Итог месяца 420"), ("task_status", {}, "в работе")]
for name, a, out in live:
    f = E.fact_line(name, a, out)
    ok(f"[на {E.live_stamp()}]" in f, f"меняется — со временем: {f}")
for name, a, out in (("web_search", {"query": "столица Перу"}, "Лима"), ("calc", {"expr": "2+2"}, "4"), ("read_file", {"path": "a.txt"}, "текст"),
                       ("run_command", {"cmd": "curl -s ifconfig.me"}, "203.0.113.7")):
    ok("[на " not in E.fact_line(name, a, out), f"постоянное — без времени: {name}")
ok(E.fact_line("system_status", {}, "x") == E.fact_line("system_status", {}, "x"), "строка одна и та же (кэш)")

hist = [{"role": "user", "content": "Сколько свободной памяти?"},
        {"role": "assistant", "content": "Свободно 7,4 ГБ.", "who": "lira",
         "facts": [E.fact_line("system_status", {}, "Свободно 7,4 ГБ ОЗУ из 16"), E.fact_line("web_search", {"query": "ОЗУ"}, "что такое ОЗУ")]},
        {"role": "user", "content": "А сейчас сколько свободной памяти?"}]
w = team_window(hist, "lira", lambda x: "Лира")
c = next(m["content"] for m in w if m["role"] == "assistant")
ok("узнай заново" in c and "system_status() [на " in c and "старое число не повторяй" in c, f"в истории — «меняется, узнай заново»: {c}")
ok("не ищи заново: web_search(ОЗУ)" in c and "не ищи заново: system_status" not in c, "постоянное — как было, «не ищи заново»")

calls = hist_calls([{"name": "system_status", "args": {}, "result": "Свободно 7,4 ГБ"}, {"name": "calc", "args": {"expr": "2+2"}, "result": "4"},
                    {"name": "money_report", "as": {"name": "money", "args": {"op": "report"}}, "args": {}, "result": "Итог 420"}])
ok(calls[0]["result"].startswith("[данные на ") and "узнай заново" in calls[0]["result"], f"вызов в истории — со временем: {calls[0]['result']}")
ok(calls[1]["result"] == "4", "постоянный вызов — как был")
ok(calls[2]["name"] == "money" and calls[2]["result"].startswith("[данные на "), "крупное «Деньги» (op report) — меняется по узкому, которое исполнилось")
# проверяющий 1.1.79: живое — и по команде, по словам поиска, по op крупного
for name, a, want in (("run_command", {"command": "free -h"}, True), ("server_run", {"command": "df -h"}, True),
                      ("run_command", {"command": "curl -s ifconfig.me"}, False), ("web_search", {"query": "курс доллара сегодня"}, True),
                      ("web_search", {"query": "столица Перу"}, False), ("dela", {"op": "list"}, True), ("dela", {"op": "add"}, False),
                      ("money", {"op": "report"}, True), ("smart_home", {}, True), ("tv", {"action": "status"}, True)):
    ok(E.is_live(name, a) == want, f"меняется ли: {name} {a} → {want}")
ok(not ({"media_status", "now_playing", "ha_states"} & E.LIVE_TOOLS), "в классе — только настоящие действия")
# гарантия в коде: цифры о системе без проверки за ход переделываются — и на фразу жалобы, и на «А сейчас?»
from quality_answer import sys_asked, system_invented  # noqa: E402
for a, p in (("Сколько сейчас свободной памяти?", ""), ("А сейчас?", "Сколько сейчас свободной памяти?"), ("а теперь сколько?", "сколько оперативки"),
             ("Какой заряд батареи?", ""), ("ещё раз проверь", "Сколько места на диске?")):
    ok(sys_asked(a, p), f"вопрос о системе: «{a}» (после «{p}»)")
ok(not sys_asked("А сейчас?", "Какая погода в Минске?"), "«А сейчас?» после погоды — не о системе")
ok(system_invented("А сейчас?", "Свободно 7,4 ГБ.", (), "Сколько сейчас свободной памяти?").startswith("ПРОВЕРКА"),
   "«А сейчас?» → старая цифра без system_status — переделать")
ok(system_invented("А сейчас?", "Свободно 6,9 ГБ.", ("system_status",), "Сколько сейчас свободной памяти?") == "", "проверила — так и есть")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
