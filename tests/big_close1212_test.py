"""Вычитание (1.1.83): «Близкие» — крупным действием, как «Дела», «Почта», «Задачи». Модель видит одно действие с op
(send / read / call, на телефоне ещё where / wave) вместо россыпи узких, исполняют прежние узкие со всеми охранами (сообщение
после чужого текста — с «Выполнить?», файлы — по замку папки). Описание одно для компьютера и телефона (data/skills.json),
а подсказка про «Близких» с крупным — только имена: как писать и звонить — в описании действия."""
import json
import os
import re
import sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


import domains as D  # noqa: E402
import settings  # noqa: E402
import tools  # noqa: E402

low = lambda n, **a: D.lower({"name": n, "args": a})  # noqa: E731
s = low("close", op="send", to="маме", text="Задержусь на полчаса", remind_when="", who="x", video=True)
ok(s["name"] == "close_send" and s["args"] == {"to": "маме", "text": "Задержусь на полчаса"} and s["_as"] == "close",
   f"send → close_send, пустое и чужое — прочь: {s}")
g = low("close", op="send", to="Семья", text="Едем на дачу", remind_when="в субботу в 10", files=["/home/a/Dewiar/план.pdf"])
ok(g["args"] == {"to": "Семья", "text": "Едем на дачу", "remind_when": "в субботу в 10", "files": ["/home/a/Dewiar/план.pdf"]},
   "группа с напоминанием всем и файлами — как у узкого")
ok(low("close", op="read", who="Андрей")["name"] == "close_read" and low("close", op="read")["args"] == {}, "read → close_read (пусто — все)")
c = low("close", op="call", to="маме", video=True)
ok(c["name"] == "close_call" and c["args"] == {"to": "маме", "video": True}, f"call → close_call с видео: {c}")
ok(low("close", op="read", to="маме")["args"] == {"who": "маме"} and low("close", op="call", who="маме")["args"] == {"to": "маме"}
   and low("close", op="send", who="Андрею", text="x")["args"] == {"to": "Андрею", "text": "x"},
   "кому — to или who, как назвала модель (рецензия: read без who читал бы всех; как на телефоне)")
ok(low("close", op="wave", to="маме") == {"name": "close", "args": {"op": "wave", "to": "маме"}},
   "op, которого на компьютере нет (wave) — не опускается: вид честно ответит ошибкой")
ok("Ничего не сделано" in tools.TOOLS["close"][3]({"op": "wave"}, {}), "неизвестный op дошёл до исполнения — честная ошибка с перечнем op")
ok(set(tools.TOOLS["close"][1]["properties"]["op"]["enum"]) == set(D.LOWER["close"]), "op в описании для модели — ровно те, что умеет таблица")
ok(tools.TOOLS["close"][0] == tools.skill_text("close") and "Исаевой Людмиле" in tools.TOOLS["close"][0] and "remind_when" in tools.TOOLS["close"][0],
   "описание — из общего файла умений, с формами имени и напоминанием группе")

# в наборе хода — на месте первого узкого; переключатель; детский режим
def conf(**kw):
    c = {("llm", "big_all"): True, ("llm", "close1"): True}
    c.update({("llm", a): b for a, b in kw.items()})
    return lambda *k: c.get(k)


spec = lambda *ns: [{"name": n} for n in ns]  # noqa: E731
names = lambda sp: [D.spec_name(x) for x in sp]  # noqa: E731
sw = names(D.big_swap(spec("web_search", "close_send", "calc", "close_read", "close_call"), conf()))
ok(sw == ["web_search", "close", "calc"], f"три действия «Близких» — одним, на месте первого: {sw}")
ok(names(D.big_swap(spec("close_send", "close_call"), conf(close1=False))) == ["close"], "старое «close1: false» не читается — «Близкие» одним")
ok(names(D.big_swap(spec("close_send"), conf(), kids=True)) == ["close_send"], "детский режим и дела по расписанию — без крупных")
ok("close1" not in settings.DEFAULTS["llm"] and "close" in D.VIEW_ONLY and "close" in D.big_on(conf()), "1.2.8: «Близкие» одним — в коде; вид для модели")
ok({"close_send", "close_call"} <= D.call_names([{"name": "close", "args": {"op": "send", "to": "маме", "text": "x"}},
                                                  {"name": "close", "args": {"op": "call", "to": "маме"}}]),
   "проверки хода видят close_send и close_call за «Близкими» («написала» без отправки, «звоню» без звонка)")
ok(D.as_big("звони действием close_call, пиши close_send.", {"close"}) == "звони действием close (op call), пиши close (op send).",
   "текст программы — именами крупного")
ok(D.with_close([{"name": "close_send"}, {"name": "remember"}], {"name": "close"}) == [{"name": "close"}, {"name": "remember"}], "эксперт «Близких» — с крупным")

# правило «просят позвонить» знает, что звонить есть чем (имена хода — и узкие за крупными)
src = (ROOT / "core/answer_rules.py").read_text(encoding="utf-8")
ok('names_ = __import__("domains").narrow_of_big({x.get("name") for x in specs or []})' in src, "правила хода видят close_call за «Близкими»")

# подсказка: с крупным — только имена
import close as CL  # noqa: E402


class _C:
    _lock = __import__("threading").Lock()
    st = {"people": [{"name": "Мама"}, {"name": "Андрей"}]}


full, lean = CL.Close.prompt(_C()), CL.Close.prompt(_C(), lean=True)
ok("close_send" in full and "Мама" in full, "без крупного — подсказка как была")
ok("Мама, Андрей" in lean and "close_send" not in lean and "Людмила" not in lean and len(lean) < len(full) / 2,
   f"с крупным — только имена и «через Dewiar» ({len(full)} → {len(lean)} знаков)")
ap = (ROOT / "core/answer_prompt.py").read_text(encoding="utf-8")
ok('self.close.prompt(lean="close" in _dm.big_on(self.s.get) and self.s.get("llm", "lean_rules") is not False)' in ap,
   "короткая подсказка — по включённым крупным, а не по ходу (кэш начала запроса)")

# телефон: то же действие, те же op и ещё «где» и «помахать»
part = (ROOT / "android/www-src/app/12-tools.js").read_text(encoding="utf-8")
cl = (ROOT / "android/www-src/app/19-close.js").read_text(encoding="utf-8")
ok('close: ["close_send", "close_read", "close_call", "close_where", "close_wave"]' in part, "телефон: «Близкие» заменяют пять узких")
ok('{ name: "close", description: skill("close")' in part and 'enum: ["send", "read", "call", "where", "wave"]' in part,
   "телефон: описание из общего файла, op с where и wave")
for op, n in (("send", "close_send"), ("read", "close_read"), ("call", "close_call"), ("where", "close_where"), ("wave", "close_wave")):
    ok(f'op === "{op}") r = ["{n}"' in part, f"телефон: {op} → {n}")
ok("if (leanRules()) return \"БЛИЗКИЕ (через Dewiar — действием close)" in cl and 'return bigView("БЛИЗКИЕ' in cl,
   "телефон: подсказка с крупным — только имена; без lean — узкие имена видом крупных (личная часть не проходит bigView)")
sk = json.loads((ROOT / "data/skills.json").read_text(encoding="utf-8"))["close"]
ok("where" in sk.get("phone", "") and "wave" in sk.get("phone", "") and "where" not in sk["text"] and "files" in sk.get("pc", ""),
   "общее — общее; «где» и «помахать» — только у телефона, файлы — только у компьютера")
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok('close_where: "close (op where)"' in app and re.search(r'name === "close"\) \{', app), "app.js собран из частей")

print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
