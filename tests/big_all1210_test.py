"""План «Стабильно», шаг 4 (1.2.0): крупные действия в каждом ходе, а не только у эксперта. Пакет 10.12: слова угадывают
направление в 25 % ходов с действиями, остальным модель видела в среднем 48 действий. Переключатель llm.big_all (с 1.2.8 — в коде; пока
выключен — включится после стенда ×5): вне эксперта узкие «Дел», «Заметок» и «Денег» заменяются крупными «Дела», «Заметки»,
«Деньги»; беседа и другие направления — как были."""
import json, os, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
tmp = Path(tempfile.mkdtemp())
os.environ.update(DEWIAR_CONFIG_DIR=str(tmp / "cfg"), DEWIAR_STATE_DIR=str(tmp / "st"), DEWIAR_WORKSPACE=str(tmp / "ws"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import domains as D  # noqa: E402
import settings  # noqa: E402
import tools  # noqa: E402


def spec(n):
    d, p = tools.TOOLS[n][:2]
    return {"name": n, "description": d, "parameters": p}


def names(sp):
    return [D.spec_name(x) for x in sp]


def conf(**kw):
    c = {("llm", "big_all"): True, ("llm", "dela"): True, ("llm", "notes1"): True, ("llm", "money1"): True, ("llm", "music1"): True,
         ("llm", "mail1"): True}
    c.update({("llm", k): v for k, v in kw.items()})
    return lambda *k: c.get(k)


narrow = sorted(D.DELA_REPLACES | D.NOTES_REPLACES | D.MONEY_REPLACES)
other = ["weather", "web_search", "open_app", "remember", "money_fix", "calendar_list", "schedule_job", "more_tools"]
full = [spec(n) for n in narrow + other]

ok("big_all" not in settings.DEFAULTS["llm"] and "big_v" not in settings.DEFAULTS["llm"],
   "1.2.8: переключателя llm.big_all нет — крупные в коде (всем с 1.1.74, стенд 11.12)")
ok(names(D.big_swap(full, conf(big_all=False))) == names(D.big_swap(full, conf())), "сохранённое прежде «false» больше не читается")
got = names(D.big_swap(full, conf()))
ok(not set(got) & set(narrow), f"включено — узких «Дел», «Заметок», «Денег» нет: {sorted(set(got) & set(narrow))}")
ok({"dela", "notes", "money"} <= set(got) and set(other) <= set(got), "крупные — есть; остальные действия хода — на месте")
ok(len(got) == len(other) + 3, f"действий меньше: {len(full)} → {len(got)}")
# «Музыка»: радио, песня, YouTube, Яндекс Музыка, кнопки плеера, громкость — одним действием
mus = [spec(n) for n in sorted(D.MUSIC_REPLACES) + ["weather"]]
g = names(D.big_swap(mus, conf()))
ok(g == ["music", "weather"], f"музыка и звук — одно «Музыка»: {g}")
ok(names(D.big_swap(mus, conf(music1=False))) == g, "старое «music1: false» не читается")
ok(names(D.big_swap(full + mus, conf(), kids=True)) == names(full + mus), "детский режим — набор как был (крупное умеет больше)")
ok('"more_tools", "dela", "money", "notes", "music", "mail"' in (ROOT / "core/tools.py").read_text(encoding="utf-8"),
   "«Музыка» не идёт в общий список сама — только заменой")
# исполнение — узкое: охраны, журнал, подтверждения — по узким именам
L = D.lower
ok(L({"name": "music", "args": {"op": "radio", "query": "джаз", "percent": 5}}) == {"name": "play_radio", "args": {"query": "джаз"}, "_as": "music", "_op": "radio"},
   "radio → play_radio (только свои аргументы)")
ok(L({"name": "music", "args": {"op": "Pause"}})["args"] == {"action": "pause"} and L({"name": "music", "args": {"op": "prev"}})["args"] == {"action": "previous"},
   "кнопки плеера → media_control с action")
ok(L({"name": "music", "args": {"op": "stop"}})["name"] == "media_control", "stop → media_control stop (выключить радио)")
ok(L({"name": "music", "args": {"op": "volume", "change": -10}})["args"] == {"change": -10}, "volume → set_volume")
# «Почта»: список, письмо, отправка (с подтверждением узкого), удаление, спам, пересылка, таблица — одно действие
mail = [spec(n) for n in sorted(D.MAIL_REPLACES) + ["mailing", "weather"]]
g = names(D.big_swap(mail, conf()))
ok(g == ["mail", "mailing", "weather"], f"почта — одно «Почта», рассылка — своё действие: {g}")
for call, want in (({"op": "list", "unread_only": True, "text": "x"}, ("read_emails", {"unread_only": True})),
                   ({"op": "read", "uid": "7"}, ("read_email", {"uid": "7"})),
                   ({"op": "send", "to": "a@b.ru", "subject": "Тема", "body": "Текст", "reply_to": "3"},
                    ("send_email", {"to": "a@b.ru", "subject": "Тема", "body": "Текст", "reply_to": "3"})),
                   ({"op": "spam", "uid": "Андрей"}, ("manage_email", {"uid": "Андрей", "action": "spam"})),
                   ({"op": "forward", "uid": "3", "to": "x@y.ru", "note": "см."}, ("manage_email", {"uid": "3", "to": "x@y.ru", "note": "см.", "action": "forward"})),
                   ({"op": "table", "days": 30}, ("mail_table", {"days": 30}))):
    lc = L({"name": "mail", "args": call})
    ok((lc["name"], lc["args"]) == want, f"«Почта» {call['op']} → {want[0]}: {lc['args']}")
# «Дела», «Заметки», «Деньги» — та же таблица (ревью: при llm.big_all их исполняют узкие — с охранами _use_tool)
for call, want in (({"op": "add", "text": "позвонить", "when": "в 9"}, ("set_reminder", {"text": "позвонить", "when": "в 9"})),
                   ({"op": "move", "find": "автобус", "when": "в 7"}, ("change_reminder", {"id": "автобус", "text": "автобус", "when": "в 7"})),
                   ({"op": "cancel", "find": "автобус"}, ("cancel_reminder", {"id": "автобус"})),
                   ({"op": "done", "items": ["хлеб"]}, ("mark_done", {"items": ["хлеб"]})),
                   ({"op": "list"}, ("list_reminders", {})), ({"op": "list", "when": "что сделано за неделю"}, ("done_report", {"days": 7}))):
    lc = L({"name": "dela", "args": call})
    ok((lc["name"], lc["args"]) == want, f"«Дела» {call} → {want[0]}: {lc['args']}")
for call, want in (({"op": "new", "title": "Т", "text": "x"}, "save_note"), ({"op": "add", "note": "Т", "text": "y"}, "update_note"),
                   ({"op": "find", "query": "мастер"}, "find_notes")):
    ok(L({"name": "notes", "args": call})["name"] == want, f"«Заметки» {call['op']} → {want}")
lc = L({"name": "money", "args": {"op": "add", "kind": "expense", "amount": 5}})
ok(lc["name"] == "money_add" and lc["args"] == {"kind": "expense", "amount": 5}, "«Деньги» add → money_add (без op)")
lc = L({"name": "money", "args": {"op": "add", "amount": 5, "text": "кофе", "category": "Еда", "лишнее": 1}})
ok(lc["args"] == {"kind": "expense", "amount": 5, "category": "Еда", "note": "кофе"},
   f"без kind — расход; text — в note; чужие ключи — мимо (не уйдут в недостающее поле): {lc['args']}")
ok(L({"name": "music", "args": {"op": "video", "url": "https://youtu.be/x"}})["args"] == {"query": "https://youtu.be/x"},
   "ролик по ссылке — ссылка не теряется")
ok(L({"name": "dela", "args": {"op": "add", "text": "x", "_truncated": True}})["args"].get("_truncated"),
   "оборванные аргументы — пометка остаётся (охрана «не выполняю с обрезанными»)")
# итог узкого -> итог крупного: дела впереди после add, подсказка «не нашёл» — в словах крупного; ошибка — без состояния
class _R:
    items = []
ctx = {"reminders": _R()}
lc = L({"name": "dela", "args": {"op": "add", "text": "x"}})
ok(D.after(lc, "Поставлено: завтра в 9 — x.", ctx).startswith("Поставлено: завтра в 9 — x. ") and D.after(lc, "Ошибка: нет", ctx) == "Ошибка: нет"
   and D.after(lc, "Не выполнено: ответ оборвался", ctx) == "Не выполнено: ответ оборвался"
   and D.after(lc, "«Дела» сейчас на паузе после сбоя", ctx) == "«Дела» сейчас на паузе после сбоя",
   "после «Дела» add — что впереди; после ошибки, отказа охраны, паузы — ничего")
ok("dela(op=list)" in D.after(L({"name": "dela", "args": {"op": "move", "find": "x"}}), "Не нашёл такого — посмотри list_reminders и возьми id", ctx),
   "«не нашёл» — подсказка в словах «Дела»")
ok(D.after({"name": "weather"}, "+5", ctx) == "+5", "не крупное — итог как есть")
# правила и подсказки проверок: узкие имена — именами крупных, если в ходе крупное, а узкого нет
ok(D.as_big("Поставь set_reminder, потом list_reminders; play_radio и media_control.", ["dela", "music"])
   == "Поставь dela (op add), потом dela (op list); music (op radio) и music (op play, pause, next, previous, stop).",
   "правила о set_reminder и play_radio — словами dela и music")
ok(D.as_big("set_reminder", ["set_reminder", "dela"]) == "set_reminder" and D.as_big("set_reminder", ["weather"]) == "set_reminder",
   "узкое есть в ходе или крупного нет — текст как был")
ok({"set_reminder", "play_radio"} <= D.narrow_of_big({"dela", "music"}) and D.narrow_of_big({"weather"}) == {"weather"},
   "правила узких идут в ход, где их заменило крупное")
for op, n in (("song", "play_music"), ("video", "play_youtube"), ("yandex", "yandex_music")):
    ok(L({"name": "music", "args": {"op": op, "query": "x"}})["name"] == n, f"{op} → {n}")
bad = {"name": "music", "args": {"op": "громко"}}
ok(L(bad) is bad and "Ничего не включено" in tools.TOOLS["music"][3]({"op": "громко"}, {}), "неизвестный op — честная подсказка модели, ничего не включено")
ok(L({"name": "weather", "args": {}})["name"] == "weather", "остальные вызовы — как есть")
ok(D.call_names([{"name": "music", "args": {"op": "stop"}}]) == {"music", "media_control"}, "для проверок хода «Музыка» stop — это и media_control")
size = lambda sp: len(json.dumps(sp, ensure_ascii=False))
ok(size(D.big_swap(full, conf())) < size(full) - 2500, f"описаний меньше: {size(full)} → {size(D.big_swap(full, conf()))} знаков")
# 1.2.8: своих переключателей у крупных больше нет — старое «money1: false» не читается
g = names(D.big_swap(full, conf(money1=False)))
ok("money" in g and "money_add" not in g and "dela" in g, "старое «money1: false» не читается — «Деньги» и «Дела» крупные")
# узких нет (беседа, другое направление) — крупное не добавляется
g = names(D.big_swap([spec(n) for n in ("weather", "more_tools")], conf()))
ok(g == ["weather", "more_tools"], f"узких нет — ничего не добавлено: {g}")
g = names(D.big_swap([spec("set_reminder"), spec("weather")], conf()))
ok(g == ["dela", "weather"], f"только напоминания — только «Дела»: {g}")
ok(D.big_swap([], conf()) == [] and D.big_swap(None, conf()) is None, "пустой ход — как был")
# дважды — то же (ход расширили more_tools, и замена прошла ещё раз)
once = D.big_swap(full, conf())
ok(names(D.big_swap(once, conf())) == names(once), "повторная замена ничего не меняет")

# крупное с op — то же узкое для проверок хода (своя модель: «поставила без set_reminder» не срабатывает на «Дела»)
cn = D.call_names([{"name": "dela", "args": {"op": "add", "text": "x"}}, {"name": "money", "args": {"op": "Add "}},
                   {"name": "notes", "args": {"op": "find"}}, {"name": "weather", "args": {}}, {"name": "dela", "args": "битые"}])
ok(cn == {"dela", "set_reminder", "money", "money_add", "notes", "find_notes", "weather"}, f"имена вызовов: {sorted(cn)}")
ok(D.call_names([{"name": "dela", "args": {}}]) == {"dela"}, "без op — только само имя (не угадываем)")
src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok("c_run = _dom_lower(c, self.s.get)" in src and "r_ = self._use_tool(turn, c_run, sentences)" in src
   and '"name": c_run.get("name")' in src and "self._fast_confirm(ask0, [_dom_lower(c, self.s.get) for c in calls]" in src
   and '__import__("domains").after(c_run, r_, self.toolbox.ctx())' in src and '"as": {"name": c.get("name")' in src
   and "called |= {_dom_lower(c, self.s.get).get(\"name\") for c in calls}" in src,
   "в ходе: исполняет узкое, журнал и быстрое подтверждение — по узкому, история модели — как она звала")
ok('called_n |= __import__("domains").call_names(calls)' in src and "reminder_missing(ask_said, turn.full, called_n)" in src
   and "money_claim(ask_said, step_text, called_n)" in src and "remind_placed(called, done_calls)" in src,
   "в ходе: проверки «не вызвала» видят и узкие имена крупных; «напоминание стоит» — по итогам, как было (неудачный перенос — не стоит)")
ok("specs = _dom.big_swap(specs, self.s.get, kids=self._kids_on() or getattr(turn, \"via_job\", False) or getattr(turn, \"raw\", False))" in src
   # 1.2.1: пятое место — переспрос просит действие не из лёгкого набора (его группа приходит в ход)
   and src.count('__import__("domains").big_swap(') == 5 and src.count('getattr(turn, "via_job", False) or getattr(turn, "raw", False))') == 6,
   "в ходе: вне эксперта и после more_tools (из беседы, от эксперта, новая группа) — тоже крупные")
# выключено — «Дела», «Заметки», «Деньги» исполняют свои обработчики (эксперт — как было); «Музыка» — всегда узким
import engine_answer as EA  # noqa: E402
dc = {"name": "dela", "args": {"op": "add", "text": "x"}}
ok(EA._dom_lower(dc, conf(big_all=False))["name"] == "set_reminder" and EA._dom_lower(dc, conf())["name"] == "set_reminder",
   "«Дела» опускаются в узкое всегда (1.2.8: без переключателя)")
ok(EA._dom_lower({"name": "music", "args": {"op": "stop"}}, conf(big_all=False))["name"] == "media_control"
   and EA._dom_lower({"name": "mail", "args": {"op": "list"}}, conf(big_all=False))["name"] == "read_emails", "«Музыка», «Почта» — всегда узким")
# история между ходами — вызов модели («music»), а не невидимое ей узкое
from answer_rules import hist_calls  # noqa: E402
h = hist_calls([{"name": "play_radio", "args": {"query": "джаз"}, "result": "Играет джаз",
                 "as": {"name": "music", "args": {"op": "radio", "query": "джаз"}}}, {"name": "weather", "args": {}, "result": "+5"}])
ok(h[0]["name"] == "music" and h[0]["args"].get("op") == "radio" and h[1]["name"] == "weather", f"история: {h}")
# быстрое подтверждение по узкому: «что впереди» и итог месяца — не вслух
import fast_confirm as FC  # noqa: E402
fsrc = (ROOT / "core/fast_confirm.py").read_text(encoding="utf-8")
ok('if c.get("_as") == "dela":' in fsrc and 'if c.get("_as") == "money":' in fsrc, "быстрое подтверждение: хвост состояния крупного — не вслух")
# «Каркас хода»: в журнал идут исполненные узкие имена; крупные имена «подкреплением» не считаются (ревью 2: «Дела» list —
# не основание для «перенесла»)
import ledger as LG  # noqa: E402
fam = {n for _rx, ns in LG._FAMILY for n in ns}
ok(not {"dela", "notes", "money", "music"} & fam, "журнал хода: крупное имя (чтение op=list/find) не подкрепляет «сделала»")
# «Сеть Лиры»: пауза и громкость «Музыкой» — безопасны, как media_control и set_volume
import llm_net as LN  # noqa: E402
ok(LN.net_calls_filter([{"name": "music", "args": {"op": "pause"}}], "поставь на паузу", {"pause"}) == [{"name": "music", "args": {"op": "pause"}}]
   and not LN.net_calls_filter([{"name": "music", "args": {"op": "video", "query": "клип"}}], "клип", set()),
   "сеть: «Музыка» pause проходит, video (YouTube) — нет")
ok('if n in ("music", "mail", "tasks", "files", "close"):' in (ROOT / "core/tools.py").read_text(encoding="utf-8"), "в студии нет пустых переключателей «Музыка», «Почта», «Задачи», «Файлы», «Близкие» (включают узкие)")
ok("if not called_n & MEMORY_TOOLS" in src, "«запомни» после «Дела» не пишется ещё и в память")
ap = (ROOT / "core/answer_prompt.py").read_text(encoding="utf-8")
ok('dom_.as_big(out, set(getattr(self, "_rule_names", None) or ()) | dom_.big_on(self.s.get))' in ap and "narrow_of_big(names)" in ap,
   "правила к действиям: и для крупных, их словами (при llm.big_all) — одинаково в каждом ходе (кэш подсказки, 1.1.74)")
# 1.1.74: крупное — на место первого узкого (не в начало): набор действий в разговоре только растёт, кэш у сервера цел
sw = names(D.big_swap([{"name": "web_search"}, {"name": "money_add"}, {"name": "calc"}, {"name": "money_find"}], conf()))
ok(sw == ["web_search", "money", "calc"], f"крупное — на месте первого узкого: {sw}")
import answer_rules as AR  # noqa: E402
ok({"dela", "notes", "money", "music"} <= AR.CORE_TOOLS, "малое окно своей модели: крупные — среди главных действий")
print("ИТОГ:", "OK" if not fails else f"{len(fails)} ошибок")
sys.exit(1 if fails else 0)
