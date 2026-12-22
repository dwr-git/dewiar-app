"""План «Стабильно», шаг 4 на телефоне (1.0.50): «Дела», «Заметки», «Деньги» — крупными действиями, как на компьютере (одно
описание — data/skills.json). Модель видит крупное, исполняет прежнее узкое (bigLower) со всеми его проверками; правила и
проверки программы — именами крупных (bigView, без lookbehind — старые WebView). S.llm.big_all === false (стенд «до/после» переносит llm.*) и детский режим —
как было. Проверяющий 1.0.50: неизвестный op — ошибка, а не «сделано»; done по find; узкие имена — «наши» для записи текстом;
чтение крупным в записи текстом исполняется; итоги действий — именами крупных."""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


src = (ROOT / "android/www-src/app/12-tools.js").read_text(encoding="utf-8") + (ROOT / "android/www-src/app/09-brain-ask.js").read_text(encoding="utf-8")
ok("(?<" not in src.split("BIG_AS_RX")[1][:400], "регулярное выражение имён — без lookbehind (старые WebView)")
www = Path(tempfile.mkdtemp()) / "www"
shutil.copytree(ROOT / "android/assets/www", www)
shutil.copy(ROOT / "ui/assets/entities.js", www / "entities.js")
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
FLOW = """async (plan) => {
  Object.assign(S.llm, { kind: "openai", base_url: "https://dewiar.pro/dwrapp/cloud.php?p=", api_key: "dw-x", model: "chat", cloud: true });
  S.onboarded = true; window.resolveModel = async () => "chat"; window.sleep = (ms) => new Promise(r => setTimeout(r, 5));
  window.quick = async () => null;                  // быстрые команды без модели — мимо: проверяем ход модели
  const NL = String.fromCharCode(10, 10), seen = [];
  const sse = (o) => "data: " + JSON.stringify(o) + NL;
  window.http = async (m, u, o) => {
    if (!o.onChunk) return { status: 200, body: "{}" };
    const body = typeof o.body === "string" ? JSON.parse(o.body) : o.body; seen.push(body);
    const step = body.messages.filter(x => x.role === "tool").length;
    const out = step < plan.calls.length ? sse({ choices: [{ delta: { tool_calls: [{ index: 0, id: "c" + step, function: { name: plan.calls[step][0], arguments: JSON.stringify(plan.calls[step][1]) } }] } }] })
      : sse({ choices: [{ delta: { content: plan.say } }] });
    o.onChunk(out + "data: [DONE]" + NL); return { status: 200, body: "" };
  };
  await ask(plan.ask);
  for (let i = 0; i < 300 && busy; i++) await new Promise(r => setTimeout(r, 30));
  const tools = seen[0].tools.map(t => t.function.name), last = seen[seen.length - 1].messages;
  return { tools, sys: seen[0].messages[0].content, desc: (seen[0].tools.find(t => t.function.name === "dela") || {}).function,
           alarms: JSON.parse(D.alarms()).map(x => x.title), notes: typeof noteList === "function" ? noteList().map(x => x.title) : [],
           money: typeof moneyList === "function" ? moneyList().map(x => x.amount) : [], toolMsgs: last.filter(x => x.role === "tool").map(x => x.name + ": " + x.content),
           userMsgs: last.filter(x => x.role === "user").map(x => typeof x.content === "string" ? x.content : ""), rounds: seen.length, bot: document.querySelector("#bot").textContent, log: PLOG.slice(-25) };
}"""
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 393, "height": 852}); errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(800)
    # набор действий: крупные на месте первого узкого, описание — из общего файла
    r = pg.evaluate("""() => { const t = toolSpecs().map(x => x.name), base = toolSpecsBase().map(x => x.name);
        return { t, base, d: toolSpecs().find(x => x.name === "dela").description === skill("dela"),
                 low: [bigLower("dela", { op: "add", text: "позвонить маме", when: "завтра в 9", junk: 1 }), bigLower("dela", { op: "list", when: "что сделано за неделю" }),
                       bigLower("dela", { op: "cancel", find: "чай" }), bigLower("dela", { op: "done", items: ["Тренировка"] }),
                       bigLower("notes", { op: "new", title: "Покупки", text: "хлеб" }), bigLower("notes", { op: "find", query: "ремонт" }),
                       bigLower("money", { op: "add", amount: 6, text: "кофе" }), bigLower("money", { op: "report" }), bigLower("money", { op: "zzz" }),
                       bigLower("set_reminder", { text: "x" })],
                 view: [bigView("поставь set_reminder и потом money_add."), bigView("Входящие/save_note.txt"), bigView("tesseract-find_notes")] }; }""")
    t, base = r["t"], r["base"]
    ok({"dela", "notes", "money"} <= set(t) and not ({"set_reminder", "list_reminders", "cancel_reminder", "mark_done", "save_note", "find_notes", "money_add", "money_find", "money_report"} & set(t)),
       f"в наборе — «Дела», «Заметки», «Деньги» вместо 10 узких: {t[:8]}")
    ok(t.index("dela") == base.index("set_reminder") and r["d"], "«Дела» — на месте первого узкого, описание — из data/skills.json")
    ok("money_fix" in t and "calendar_add" in t, "исправление траты и календарь — свои действия, как были")
    L = r["low"]
    ok(L[0] == {"name": "set_reminder", "args": {"text": "позвонить маме", "when": "завтра в 9"}, "as": "dela"}, f"dela add → set_reminder (чужие ключи — прочь): {L[0]}")
    ok(L[1]["name"] == "done_report" and L[1]["args"] == {"days": 7} and L[2] == {"name": "cancel_reminder", "args": {"id": "чай"}, "as": "dela"}
       and L[3]["name"] == "mark_done" and L[3]["args"] == {"items": ["Тренировка"]}, "list «что сделано за неделю» → done_report 7; cancel → cancel_reminder; done → mark_done")
    ok(L[4] == {"name": "save_note", "args": {"title": "Покупки", "text": "хлеб"}, "as": "notes"} and L[5]["args"] == {"query": "ремонт"}, "notes new → save_note, find → find_notes")
    ok(L[6]["name"] == "money_add" and L[6]["args"]["kind"] == "expense" and L[6]["args"]["amount"] == 6 and L[6]["args"]["note"] == "кофе"
       and L[7] == {"name": "money_report", "args": {"period": "month"}, "as": "money"}, "money add → money_add (расход, note из text), report → месяц")
    ok(L[8] is None and L[9] is None, "неизвестный op и узкое имя — не опускаются")
    ok(r["view"][0] == "поставь dela (op add) и потом money (op add)." and r["view"][1] == "Входящие/save_note.txt" and r["view"][2] == "tesseract-find_notes",
       f"текст программы — именами крупных; путь и ссылка — как есть: {r['view']}")
    r = pg.evaluate("""() => { const k = knownNames(toolSpecs()), T = '[Вызов инструмента: ';
        return { done: bigLower("dela", { op: "done", find: "Тренировка" }), d1: bigLower("dela", { op: "list", when: "что выполнено" }).name,
                 d2: bigLower("dela", { op: "list", when: "что нужно выполнить завтра" }).name, k: ["set_reminder", "money_find", "dela"].every(n => k.has(n)),
                 rd: bareCalls(T + 'notes {"op":"find","query":"ремонт"}]', k).length, wr: bareCalls(T + 'dela {"op":"add","text":"x"}]', k).length,
                 nr: bareCalls(T + 'find_notes {"query":"ремонт"}]', k).length, ct: [BIG_CONTENT.has("find_notes"), BIG_CONTENT.has("money_add")],
                 bad: bigBadOp("dela", { op: "postpone" }) }; }""")
    ok(r["done"]["args"] == {"items": ["Тренировка"]} and r["d1"] == "done_report" and r["d2"] == "list_reminders",
       f"done по find; «что выполнено» → итог, «что нужно выполнить» → список: {r}")
    ok(r["k"] and r["rd"] == 1 and r["wr"] == 0 and r["nr"] == 1, f"запись текстом: чтение крупным исполняется, запись — нет; узкое имя знакомо: {r}")
    ok(r["ct"] == [True, False] and r["bad"].startswith("Ошибка: у dela здесь нет op «postpone»") and "add, move, cancel, done, list" in r["bad"],
       f"содержимое не переписывается; неизвестный op — ошибка с перечнем: {r['bad']}")
    # весь ход: модель зовёт крупное — исполняет узкое
    R = pg.evaluate(FLOW, {"ask": "Напомни завтра в 9 позвонить маме", "calls": [["dela", {"op": "add", "text": "Позвонить маме", "when": "завтра в 9"}]], "say": "Напомню завтра в 9."})
    ok("Позвонить маме" in R["alarms"], f"«Дела» op add — напоминание поставлено: {R['alarms']}")
    ok(any(m.startswith("dela: ") for m in R["toolMsgs"]), f"итог — к вызову модели («dela»), история — по её имени: {R['toolMsgs'][:2]}")
    ok("dela (op add)" in R["sys"] and "set_reminder" not in R["sys"], "правила — именами крупных (в подсказке нет set_reminder)")
    ok(not errors, f"без ошибок страницы {errors[:2]}")
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(800)
    R = pg.evaluate(FLOW, {"ask": "Запиши в заметку список покупок: хлеб, молоко", "calls": [["notes", {"op": "new", "title": "Покупки", "text": "хлеб, молоко"}]], "say": "Записала."})
    ok(any(m.startswith("notes: Записано") for m in R["toolMsgs"]), f"«Заметки» op new — заметка сохранена: {R['toolMsgs'][:1]}")
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(800)
    R = pg.evaluate(FLOW, {"ask": "Купил кофе за 6", "calls": [["money", {"op": "add", "amount": 6, "category": "Кафе", "text": "кофе"}]], "say": "Записала."})
    print("DBG", json.dumps({k: R[k] for k in ("toolMsgs", "rounds", "bot", "log")}, ensure_ascii=False)[:1500]) if os.environ.get("DBG") else None
    ok(any("🔧 money_add → Записано" in x for x in R["log"]) and "Записала расход 6" in R["bot"],
       f"«Деньги» op add — трата записана узким, итог сказала программа: {R['bot']}")
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(800)
    R = pg.evaluate(FLOW, {"ask": "Запиши расход 500", "calls": [["money", {"op": "add", "amount": 700}]], "say": "Записала."})
    ok(any("суммы 700 нет в словах человека" in m for m in R["toolMsgs"]) or any("суммы нет в словах человека" in x for x in R["log"]),
       f"охрана «сумма — из слов человека» работает и для «Денег»: {R['log'][-4:]}")
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(800)
    R = pg.evaluate(FLOW, {"ask": "Перенеси напоминание про чай на вечер", "calls": [["dela", {"op": "postpone", "find": "чай", "when": "вечером"}]], "say": "Перенесла."})
    print("DBG", json.dumps({k: R[k] for k in ("toolMsgs", "bot", "rounds")}, ensure_ascii=False), R["log"][-6:]) if os.environ.get("DBG") else None
    ok(any("🔧 dela → Ошибка: у dela здесь нет op «postpone»" in x for x in R["log"]) and R["rounds"] == 3,
       f"неизвестный op — ошибка в журнале хода, «Перенесла» идёт на проверку журнала (третий запрос): {R['log'][-3:]}")
    # 1.2.8: переключателя нет — сохранённое «false» не читается (детский режим — как было, отдельно)
    r = pg.evaluate("() => { S.llm.big_all = false; const a = toolSpecs().map(x => x.name); delete S.llm.big_all; return { a }; }")
    ok("dela" in r["a"] and "set_reminder" not in r["a"], "llm.big_all = false больше не читается — «Дела» одним")
    ok(not errors, f"без ошибок страницы {errors[:2]}")
    b.close()
print("ALL OK" if not fails else f"ошибок: {len(fails)}")
sys.exit(1 if fails else 0)
