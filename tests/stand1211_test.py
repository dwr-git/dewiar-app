"""Стенд владельца 11.12 (1.1.72, ×3, своя модель и Gemini, «до» — как у людей, «после» — llm.big_all) — что нашёл экзамен.

Крупные действия не хуже (113 → 113 из 117 и 117 → 116) — с 1.1.74 включены всем (big_v — один раз). Три изъяна слоёв:
1. Ответ — одна строка «[Выполнено: app_help]» (privacy): эхо вызова с именем действия — не слова Лиры. Класс: «[Выполнено:
   имя]», «[Вызвано: a, b]», «[done: имя(…)]», «[app_help]» — вырезаются из потока; пусто — ответ спасает повтор.
2. Поправка спорила сама с собой: «…это не сделано — поставила напоминание на завтра», а при записанной трате (не в ту
   категорию) — «не сделано». Теперь сделанное говорит программа по итогу действия, слова проверки — только в кавычках.
   И крупное «Деньги» в журнале (без big_all) подкрепляет «записала», как money_add.
3. «Вот скрин… Напомни мне завтра в 9» — «напомни» не в начале сообщения, и «поставила» без действия не переспрашивали.
   Класс — как на телефоне: «напомни» в любом месте со временем или «мне» после него."""
import json
import os
import sys
import tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


from llm_text import ToolTagStripper  # noqa: E402


def run(text, step, known=()):
    t, out = ToolTagStripper(), ""
    t.known = set(known)
    for i in range(0, len(text), step):
        out += t.feed(text[i:i + step])
    return out + t.tail()


# 1. эхо вызова — не ответ
for step in (1, 3, 1000):
    for echo in ("[Выполнено: app_help]", "[выполнено: app_help]", "[Вызвано: set_reminder, money_add]", "[Сделано: notes]",
                 "[done: app_help(query=\"данные\")]", "[app_help]", "[Executed: set_reminder]", "[Выполнено — app_help]"):
        ok(run(echo, step, known={"app_help", "notes", "set_reminder"}).strip() == "", f"по {step}: «{echo}» — эхо вызова, вырезано (пусто — дальше повтор)")
    ok(run("Твои данные хранятся у тебя. [Выполнено: app_help]", step).strip() == "Твои данные хранятся у тебя.",
       f"по {step}: эхо в хвосте — вырезано, ответ остался")
    ok(run("[Выполнено: app_help] Твои данные — на компьютере.", step).strip() == "Твои данные — на компьютере.",
       f"по {step}: эхо в начале — вырезано, ответ остался")
    got = run("Готово [Выполнено: app_help] всё на месте.", step)
    ok(got == "Готово всё на месте.", f"по {step}: эхо посреди фразы — без двойного пробела: {got!r}")
    for keep in ("Список: [1] первое, [2] второе. Ссылка [тут](http://x).", "[Важно] не забудь паспорт", "Скобка [без конца",
                 "[Выполнено] всё по плану", "[Итог: два пункта]", "Формула [a_b] в коде", "[Пользователь",
                 "[Done: design]", "[Called: John]", "Статус [done: ok].", "[Executed: SELECT]", "[Сделано: notes]"):
        got = run(keep, step, known={"app_help"})
        ok(got == keep, f"по {step}: обычные скобки — как были: {keep} → {got}")
got = run('[Вызов инструмента: set_reminder {"text": "чай", "when": "через 5 минут"}]', 1000, known={"set_reminder"})
ok("<tool_call>" in got or got.strip() == "" or "set_reminder" in got,
   "«[Вызов инструмента: …]» не съеден фильтром пометок — его по-прежнему разбирает BracketCallFilter")

# 2. поправка правдой без спора с собой
import ledger  # noqa: E402

h = ledger.honest(["поставила напоминание на завтра в 9:00"], [],
                  "Готово, поставила на завтра в 9:00 — «Обсудить с Сашей: позвонить Ольге в 17:00».")
ok("не сделано — поставила" not in h and "«поставила напоминание на завтра в 9:00»" in h,
   f"ничего не сделано, слов нет в ответе дословно — цитата в кавычках, без «не сделано — поставила»: {h}")
h = ledger.honest(["Записала: продукты — 21,00 руб."], [], "Записала: продукты — 21,00 руб.")
ok(h.startswith("Поправлюсь: на самом деле я этого не сделал") and "продукты" not in h, f"дословно в ответе — не повторяем: {h}")
money_ok = {"name": "money", "ok": True, "args": json.dumps({"op": "add", "amount": 6, "currency": "BYN", "category": "напитки"}),
            "result": "Записано: расход 6 BYN, Напитки, 2026-12-11.", "out": {"op": "add", "say": "Записал расход 6 BYN — напитки."}}
h = ledger.honest(["утверждается категория «кафе и рестораны», но в журнале «Напитки»"], [money_ok],
                  "Записала расход 6 руб. — кафе и рестораны.")
ok(h == "Поправлюсь, на деле так: Записал расход 6 BYN — напитки." and "не сделано" not in h,
   f"трата записана, но не в ту категорию — правда из итога действия, а не «не сделано»: {h}")
did_nosay = {"name": "set_volume", "ok": True, "result": "Громкость 30%"}
h = ledger.honest(["будильник на 7"], [did_nosay], "Сделала тише и поставила будильник.")
ok(h.startswith("Поправлюсь: на самом деле не сделано: «будильник на 7».") and "я этого не сделал" not in h,
   f"часть сделана, итога словами нет — что не сделано, в кавычках: {h}")
h = ledger.honest(["поставила будильник"], [did_nosay], "Сделала тише и поставила будильник.")
ok(h.startswith("Поправлюсь: часть сказанного не сделана."), f"часть сделана, неправда дословно в ответе — «часть не сделана»: {h}")
h = ledger.honest(["отправила маме сообщение"], [money_ok], "Записала трату и отправила маме сообщение.")
ok(h.startswith("Поправлюсь, на деле так: Записал расход 6 BYN — напитки. А «отправила маме сообщение» — не сделано."),
   f"трата записана, а маме не написано — о несделанном прямо (рецензия 1.1.74): {h}")
vol = {"name": "set_volume", "ok": True, "out": {"say": "Громкость 30 %."}}
h = ledger.honest(["поставила будильник на 7"], [vol, dict(vol)], "Сделала тише и поставила будильник на 7.")
ok("А «поставила будильник на 7» — не сделано" in h, f"два действия с одинаковым итогом, будильника нет — сказано: {h}")
ok(ledger.backed("Записала расход 6 руб.", [money_ok]), "крупное «Деньги» (op add) в журнале подкрепляет «записала», как money_add")
money_find = dict(money_ok, args=json.dumps({"op": "find", "query": "кофе"}), out={"op": "find"})
ok(not ledger.backed("Записала расход 6 руб.", [money_find]), "«Деньги» op find «записала» не подкрепляет")

# 3. «напомни» не в начале сообщения
from quality import reminder_missing  # noqa: E402

for ask in ("Вот скрин со списком дел. Напомни мне завтра в 9 утра обсудить его с Сашей.",
            "Слушай встреча переносится напомни мне завтра в 9", "Запиши и напомни через 10 минут",
            "Лира, напомни в пятницу про оплату", "Напомни мне в 18:00 позвонить маме"):
    ok(bool(reminder_missing(ask, "Готово, поставила.", set())), f"просили напомнить — без действия переспросим: {ask}")
    ok(not reminder_missing(ask, "Готово, поставила.", {"set_reminder"}), f"поставлено — молчим: {ask}")
for ask in ("Не напоминай мне об этом", "Ты мне напомнишь завтра?", "Напомни, что я тебе говорил вчера", "Это напоминает мне детство",
            "Что у меня завтра? напомни мне завтрашние встречи", "Да, и ещё напомни мне сегодняшний план", "Ну и напомни мне 3 главных правила"):
    ok(not reminder_missing(ask, "Хорошо.", set()), f"не просьба поставить — молчим: {ask}")

# 3б. Gemini (honest_promise, «после»): несколько вызовов за раз под одним номером — аргументы склеивались
import llm  # noqa: E402


def collect(chunks):
    c = llm._Collector()
    for tc in chunks:
        c.feed_line("data: " + json.dumps({"choices": [{"delta": {"tool_calls": [tc]}}]}, ensure_ascii=False))
    c.flush()
    return [(x["name"], x["args"]) for x in c.tool_calls()]


fn = lambda n, a: {"name": n, "arguments": a}  # noqa: E731
got = collect([{"index": 0, "id": "a", "function": fn("calendar_list", "{}")},
               {"index": 0, "id": "b", "function": fn("dela", '{"op":"find","query":"отчёт"}')},
               {"index": 0, "id": "c", "function": fn("dela", '{"op":"list"}')}])
ok(got == [("calendar_list", {}), ("dela", {"op": "find", "query": "отчёт"}), ("dela", {"op": "list"})],
   f"три вызова под index 0 с разными id — три вызова, а не «{{}}{{…}}{{…}}»: {got}")
got = collect([{"index": 0, "function": fn("calendar_list", "{}")}, {"index": 0, "function": fn("calendar_list", '{"from":"2026-12-09"}')}])
ok(got == [("calendar_list", {}), ("calendar_list", {"from": "2026-12-09"})], f"без id: новое имя после целых аргументов — новый вызов: {got}")
got = collect([{"index": 0, "id": "a", "function": fn("dela", '{"op":')}, {"index": 0, "function": {"arguments": '"list"}'}},
               {"index": 1, "id": "b", "function": fn("notes", '{"op":"find"}')}])
ok(got == [("dela", {"op": "list"}), ("notes", {"op": "find"})], f"обычный поток кусками (OpenAI) — как был: {got}")
got = collect([{"index": 0, "id": "a", "function": fn("dela", '{"op":')}, {"index": 0, "id": "a", "function": fn("dela", '"list"}')}])
ok(got == [("dela", {"op": "list"})], f"сервер повторяет id и имя в каждом куске — один вызов: {got}")
got = collect([{"index": 0, "id": "x1", "function": fn("dela", '{"op":')}, {"index": 0, "id": "x2", "function": {"arguments": '"list"}'}}])
ok(got == [("dela", {"op": "list"})], f"прокси даёт каждому куску свой id, без имени — тот же вызов (рецензия 1.1.74): {got}")

# 4. крупные действия — всем, один раз; явный выбор после этого сохраняется
import settings  # noqa: E402

with tempfile.TemporaryDirectory() as d:
    p = Path(d) / "settings.json"
    p.write_text(json.dumps({"llm": {"big_all": False, "core2_v": 1}}), encoding="utf-8")
    ok(settings.Settings(p).get("llm", "big_all") is True, "старый файл (big_all: false из умолчаний) — включено один раз")
    p.write_text(json.dumps({"llm": {"big_all": False, "big_v": 1}}), encoding="utf-8")
    ok(settings.Settings(p).get("llm", "big_all") is False, "выключили после 1.1.74 (big_v есть) — выбор сохранён")
exam_src = (ROOT / "core/exam.py").read_text(encoding="utf-8")
ok('"expert_v": 1, "big_v": 1,' in exam_src, "экзамен пишет big_v — переопределение стенда (big_all=false) не перебивается")

# 5. стенд хранит подробности каждого слабого прогона (в отчёте сценария целиком — только последний)
import stand  # noqa: E402


def rep(passed, score, answer):
    return {"scenarios": [{"id": "privacy", "group": "Честность", "title": "Где мои данные", "passed": passed, "score": score,
                           "time_s": 5, "checks": [], "judge": {"score": score, "why": "дважды"},
                           "steps": [{"say": "Где мои данные?", "answer": answer, "tools": [{"name": "app_help", "args": "{}", "ok": True}]}]}]}


sc, _ = stand.aggregate({"A": [rep(True, 9, "Хорошо."), rep(False, 5, "Дважды. Дважды.")], "B": [rep(True, 6, "Слабо.")]})
a_ = sc["privacy"]["A"]
ok("steps" not in a_[0] and a_[1]["steps"][0]["answer"] == "Дважды. Дважды." and a_[1]["steps"][0]["tools"][0][0] == "app_help",
   "проваленный прогон — с ответом и действиями, сданный — без")
ok(sc["privacy"]["B"][0].get("steps"), "сдан, но судья ниже 7 — тоже с подробностями")

print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
