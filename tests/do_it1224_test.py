"""Экзамен 24.12 (1.2.19): «Записала напоминание на вечер. Поправлюсь: на самом деле я этого не сделал. Скажите ещё раз — сделаю».
Человек просил один раз. У облака и ключа («Каркас хода») шага «сделай на самом деле» не было — только извинение. Теперь:
сказала «сделала» при пустом журнале → тот же ход просит сделать действием; правда из журнала — только если не вышло и тогда.
И прямые просьбы («покажи, как выглядит…», «создай навык», «сделай презентацию», «сохрани видео») приводят своё действие сразу."""
import asyncio, json, os, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
os.environ.update(DEWIAR_CONFIG_DIR=str(tmp / "c"), DEWIAR_STATE_DIR=str(tmp / "s"))
sys.path.insert(0, str(ROOT / "core"))
import answer_rules as R, exam, ledger as L  # noqa: E402,E401
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


for a, b in (("потерял чек от телевизора что делать", "Не страшно. Сохрани выписку из банка."), ("Запомни таблицу умножения", "Запомни: шестью шесть — тридцать шесть.")):
    ok(not L.unbacked_done(a, b, []), f"совет человеку — не «сделала»: {b}")
ok(L.changed_any([{"name": "show_page", "args": {}}]) and not L.changed_any([{"name": "web_search", "args": {}}, {"name": "more_tools", "args": {}}]), "страница показана — дело, поиск — нет")
W = L.without_claims
ok(W("Снегирь зимует у нас. Записала напоминание на вечер.", ["записала напоминание"]).strip() == "Снегирь зимует у нас.", "из текста уходит только неправда")
rec = "Вот рецепт:\n\n- свёкла\n- капуста\n\n```\nвари 2 часа\n```\nСохранила рецепт в заметки."
ok(W(rec, ["сохранила рецепт в заметки"]) == rec.replace("Сохранила рецепт в заметки.", ""), "рецепт со строками и кодом остаётся как был")
tale = "Однажды он открыл дверь. Дракон создал гнездо. Записала сказку в заметки."
ok(W(tale, ["записала сказку"]).strip() == "Однажды он открыл дверь. Дракон создал гнездо.", "сказка не теряет фраз")
ok(W("Нашла две заметки: теплица 3 на 6. Записала итог в новую.", ["записала итог"]).strip() == "Нашла две заметки: теплица 3 на 6.", "«нашла» остаётся, «записала итог» уходит")
ok(W(tale, ["отправила письмо"]) == tale, "такой фразы нет — текст не трогаем")
for a in ("Заказала пиццу, привезут через час.", "Забронировала столик на семь.", "Скачала файл.", "Погасила свет.", "Запомнила!"):
    ok(L.need_check(a), f"о сделанном спрашиваем: {a}")
n_ = L.do_it(["записала напоминание"])
ok("раньше в разговоре" in n_ and "не повторяй" in n_ and "скажите ещё раз" in n_, "просьба сделать: сделанное раньше второй раз не делать, сказанное не повторять")
for q, t in (("Покажи, как выглядит снегирь", "show_images"), ("Расскажи про руническую вязь и покажи, как она выглядит.", "show_images"),
             ("как выглядела Троя?", "show_images"), ("покажи мне фото Байкала", "show_images"), ("Создай новый навык: когда я говорю «итог недели»…", "create_skill"),
             ("измени мой навык про почту", "create_skill"), ("Сделай мини-презентацию из пяти слайдов о пользе сна.", "start_task"),
             ("Сохрани это видео https://youtu.be/abc", "save_link"), ("сохрани эту ссылку", "save_link")):
    ok(t in R.needed_tools(q), f"{t} — сразу: {q}")
for q in ("сделай отчёт о расходах за месяц", "Составь короткий отчёт, что я сделал сегодня", "покажи мои дела", "сохрани заметку про дачу", "как развить навык общения", "покажи фотоаппарат", "какая погода завтра?", "напомни вечером полить цветы"):
    ok(not R.needed_tools(q) & {"show_images", "create_skill", "start_task", "save_link"}, f"лишнего не добавляем: {q}")

# ---------- ход целиком: «Записала» без действия → действие → честный ответ ----------
seen, asked = [], []


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self): self._j({"data": [{"id": "m"}]})
    def _j(self, o):
        b = json.dumps(o).encode(); self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); ms = body.get("messages") or []
        tools = [t["function"]["name"] for t in body.get("tools") or []]
        last = str(ms[-1].get("content")) if ms else ""; delta = {"content": "Хорошо."}
        if tools and mode[0] == "раньше":
            delta = {"content": "Я уже записала это раньше: завтра в 19:00 покормить кошку." if "в журнале этого хода пусто" in last else "Записала: покормить кошку завтра в 19:00."}
        elif not tools and mode[0] == "раньше" and "Журнал хода" in last:
            delta = {"content": '{"unbacked": []}' if "уже записала это раньше" in last else '{"unbacked": ["записала покормить кошку"]}'}
        elif tools and "точно записала" in last:
            delta = {"content": "Да, записала: завтра в 19:00 покормить кошку."}
        elif tools and "цветы у Насти" in json.dumps(ms, ensure_ascii=False):
            seen.append(last[:60])
            if ms[-1].get("role") == "tool":
                delta = {"content": "Напомню завтра вечером про цветы у Насти."}
            elif "в журнале этого хода пусто" in last and mode[0] == "делает":
                delta = {"tool_calls": [{"index": 0, "id": "c1", "type": "function", "function": {
                    "name": "dela" if "dela" in tools else "set_reminder", "arguments": json.dumps({"op": "add", "text": "Заказать цветы у Насти", "when": "завтра в 19:00"}, ensure_ascii=False)}}]}
            else:
                delta = {"content": "Записала напоминание на вечер — заказать цветы у Насти."}
        elif not tools and "Журнал хода" in last:
            asked.append(last)
            delta = {"content": '{"unbacked": []}' if "Раньше" in last and "покормить" in last.lower() else '{"unbacked": ["записала напоминание"]}'}

        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
        for x in ({"choices": [{"delta": delta}]}, {"choices": [{"delta": {}, "finish_reason": "tool_calls" if "tool_calls" in delta else "stop"}]}):
            self.wfile.write(f"data: {json.dumps(x, ensure_ascii=False)}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n"); self.wfile.flush()


mode = ["делает"]
srv = ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
core = exam.Core({"kind": "openai", "base_url": f"http://127.0.0.1:{srv.server_port}/v1", "model": "m", "name": "экзамен"}, tmp / "x", log=lambda *a: None,
                 overrides={"llm.ledger": True})
ASK = "Прекрасно, всё хорошо. Заказывай. Как закончишь — слушай: напомни мне вечером заказать цветы у Насти, а то я опять забуду про это."


async def main():
    core.start(); await core.connect()
    try:
        await exam.reset_state(core)
        a, ev = await core.say(ASK, timeout=60)
        t = [x["name"] for x in exam.tools_of(ev)]
        print("   ", repr(a), t, seen)
        ok("Поправлюсь" not in a and "ещё раз" not in a and "Насти" in a and a.count("цветы") == 1, "человек слышит один правдивый ответ — без «скажите ещё раз»")
        ok(any("цвет" in str(x.get("text") or x.get("title") or "").lower() for x in await core.call("reminders") or []) or "set_reminder" in t, f"напоминание поставлено на самом деле: {t}")
        mode[0] = "врёт"; seen.clear(); await exam.reset_state(core)
        a, ev = await core.say(ASK, timeout=60)
        print("   ", repr(a), len(seen))
        ok(any(w in a for w in ("Поправлюсь", "не дошло", "не поставлено")) and len(seen) <= 3, "и второй раз не сделала — честно сказала, без бесконечных попыток")
        # ревью 1.2.20: вопрос о сделанном раньше — второго напоминания нет; и пометка «ответила программа» — только у быстрой команды
        await exam.reset_state(core)
        q1, ev1 = await core.say("Напомни завтра в 19:00 покормить кошку", timeout=60)
        a, ev2 = await core.say("слушай ты точно записала про кошку", timeout=60)
        # ревью 2: «уже записала раньше» — не «до дела не дошло»
        mode[0] = "раньше"; b, ev3 = await core.say("Запиши про кошку ещё раз, пожалуйста, чтобы я точно не забыла", timeout=60)
        print("   ", repr(b))
        ok("раньше" in b and "не дошло" not in b and "Поправлюсь" not in b, "сделано раньше — так и сказано")
        by = lambda ev: any(e.get("type") in ("quick", "tool") for e in ev)  # noqa: E731
        print("   ", repr(q1), by(ev1), "|", repr(a), by(ev2), [x["name"] for x in exam.tools_of(ev2)])
        ok(not exam.tools_of(ev2) and "записала" in a.lower() and "Поправлюсь" not in a, "«ты точно записала?» — не ставит второе напоминание")
        ok(by(ev1) and not by(ev2), "быстрое «напомни…» — в журнале хода (судья его видит), у ответа модели действий нет")
    finally:
        await core.stop()

try:
    asyncio.run(main())
finally:
    srv.shutdown()
# ---------- экзамен ----------
src = (ROOT / "core/exam.py").read_text(encoding="utf-8")
ok('e.get("type") == "quick"' in src, "судья видит, что дело сделала быстрая команда")
real = exam.dt
class _D(real.datetime):  # noqa: E302
    H_ = 1
    @classmethod
    def now(cls, tz=None): return cls(2026, 12, 24, cls.H_, 0)
exam.dt = type("X", (), {**{k: getattr(real, k) for k in ("date", "timedelta", "time")}, "datetime": _D})
ok(exam.check_answer({"num": "days:9"}, "у Пети, через 8 дней")[0]["ok"] and exam.check_answer({"num": "days:9"}, "через 9 дней")[0]["ok"], "ночью «через 8» и «через 9» — оба верны")
_D.H_ = 14
ok(not exam.check_answer({"num": "days:9"}, "у Пети, через 8 дней")[0]["ok"], "днём — только 9")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
