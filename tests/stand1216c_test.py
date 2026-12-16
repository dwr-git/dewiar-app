"""Пакеты 16.12, 14:19 и 14:22 (телефон 1.0.59).

1) Отказ сервера после действия. «В заметки: напомнить заму…» — модель вызвала notes с неровными аргументами (op «»),
   телефон вернул эти аргументы серверу как есть, сервер ответил 400 без слова tool/function — и телефон НАВСЕГДА перешёл на
   «действия текстом», хотя секунду назад тот же сервер принял их полем (в настройках отчёта — tools_prompt облака).
   Теперь: в истории аргументы — всегда ровный JSON; отказ при истории вызовов — этот ответ действиями текстом, без отметки
   «навсегда» (как _flat в llm.py); следующий вопрос — снова полем tools.
2) №1503: поручения хранит каждый компьютер у себя, а на «покажи доску» отвечают все — пустая доска рабочего компьютера
   заменила домашнюю с поручением. Теперь доска с другого компьютера сменяет нынешнюю, только если на ней есть люди или
   дела (или нынешняя пуста); команда уходит с адресом — компьютером этой доски, чужой компьютер её не выполняет, а его
   ответ телефон не принимает."""
import json, os, shutil, subprocess, sys, tempfile, types
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


# ---------- компьютер: команда к доске другого компьютера — не выполняется ----------
import acts_devices as AD  # noqa: E402

ran = []
fake = types.SimpleNamespace(TEAM_CMDS={"assign"}, device_name=lambda: "Дом", _team_publish=lambda res=None: ran.append(res),
                             team=types.SimpleNamespace(assign=lambda *a, **k: ran.append("assign") or {"name": "Оля", "sent": True}))
AD.DevicesMixin.team_phone_cmd(fake, {"id": "c1", "cmd": "assign", "a": {"who": "Оля", "title": "Отчёт"}, "ts": 9e15, "dev": "Работа"})
ok(ran == [], f"команда к доске «Работа» — компьютер «Дом» её не выполняет и не отвечает: {ran}")
AD.DevicesMixin.team_phone_cmd(fake, {"id": "c2", "cmd": "assign", "a": {"who": "Оля", "title": "Отчёт"}, "ts": 9e15, "dev": "Дом"})
ok("assign" in ran, "команда к своей доске — выполнена")
ran.clear()
AD.DevicesMixin.team_phone_cmd(fake, {"id": "c3", "cmd": "assign", "a": {"who": "Оля", "title": "Отчёт"}, "ts": 9e15})
ok("assign" in ran, "команда без адреса (телефон до 1.0.60) — как раньше, выполнена")

# ---------- телефон ----------
www = Path(tempfile.mkdtemp()) / "www"
shutil.copytree(ROOT / "android/assets/www", www)
for x in ("entities.js", "rich.js", "skins.js", "skins.css"):
    if (ROOT / "ui/assets" / x).exists():
        shutil.copy(ROOT / "ui/assets" / x, www / x)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
SETUP = """() => {
  const base = "https://api.example-llm.ai/v1";
  window.BASE = base;
  Object.assign(S.llm, { kind: "openai", name: "api.example-llm.ai", base_url: base, model: "qwen", cloud: false, no_kwargs: true });
  delete S.llm.tools_prompt; delete S.llm.tp_mark; S.onboarded = true; saveS();
  window.seen = []; window.srv = { rejectHist: "" };
  const sse = (t) => t.match(/[\\s\\S]{1,9}/g).map(c => "data: " + JSON.stringify({ choices: [{ delta: { content: c } }] }) + "\\n\\n").join("") + "data: [DONE]\\n\\n";
  // вызов с оборванными аргументами — как в отчёте (op «»)
  const sseCall = (name, raw) => "data: " + JSON.stringify({ choices: [{ delta: { tool_calls: [{ index: 0, id: "c1", function: { name, arguments: raw } }] } }] }) + "\\n\\ndata: " + JSON.stringify({ choices: [{ delta: {}, finish_reason: "tool_calls" }] }) + "\\n\\ndata: [DONE]\\n\\n";
  const real = window.http;
  window.http = async (m, u, o) => {
    if (!/example-llm/.test(u)) return real(m, u, o);
    const body = typeof o.body === "string" ? JSON.parse(o.body) : o.body; seen.push(body);
    const hist = body.messages.some(x => x.role === "tool" || (x.role === "assistant" && x.tool_calls));
    // настоящий сервер: аргументы прошлого вызова — не JSON → 400
    const badArgs = body.messages.some(x => x.role === "assistant" && (x.tool_calls || []).some(c => { try { JSON.parse(c.function.arguments); return false; } catch (e) { return true; } }));
    if (badArgs || (srv.rejectHist && body.tools && hist)) return { status: 400, body: JSON.stringify({ error: { message: "upstream returned HTTP 400" } }) };
    const last = body.messages[body.messages.length - 1];
    const toolResp = last.role === "tool" || /<tool_response>/.test(JSON.stringify(last));
    let s;
    if (toolResp) s = sse("Нашла: OlliteRT.");
    else if (body.tools) s = sseCall("web_search", '{"query": "local llm android');
    else if (/<tools>/.test(body.messages[0].content)) s = sse('<tool_call>\\n{"name": "web_search", "arguments": {"query": "local llm android"}}\\n</tool_call>');
    else s = sse("Без действий.");
    o.onChunk && o.onChunk(s); return { status: 200, body: "" };
  };
  window.runTool = async (n, a) => (window.ran = (window.ran || []).concat(n), "Найдено: OlliteRT — github.com/NightMean/OlliteRT");
  history = []; saveH();
}"""
Q = "найди на гитхаб варианты локальной модели для телефона"
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 390, "height": 844}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(900)
    pg.evaluate(SETUP)

    # 1а. оборванные аргументы — в историю ровным JSON, сервер не отказывает
    pg.evaluate("async (q) => { seen.length = 0; window.ran = []; await ask(q); }", Q)
    st = pg.evaluate("() => ({ n: seen.length, tp: S.llm.tools_prompt || null, ran: window.ran, args: (seen[1] && seen[1].messages.filter(m => m.role === 'assistant' && m.tool_calls).map(m => m.tool_calls[0].function.arguments)) || [] })")
    good = all(isinstance(json.loads(a), dict) for a in st["args"]) if st["args"] else False
    ok(good and st["n"] == 2, f"оборванные аргументы вызова — в истории ровный JSON, второй круг без отказа: {st['args']} (запросов {st['n']})")
    ok(st["tp"] is None, "способ передачи действий не изменился")

    # 1б. сервер всё же отказал при истории вызовов (400 без слова tool) — этот ответ текстом, без отметки навсегда
    pg.evaluate("async (q) => { srv.rejectHist = 'x'; seen.length = 0; window.ran = []; await ask(q); }", Q)
    st = pg.evaluate("() => ({ tp: S.llm.tools_prompt || null, n: seen.length, text: seen.length > 2 && /<tools>/.test(seen[2].messages[0].content) && !seen[2].tools,"
                     " log: PLOG.filter(l => l.includes('🛠')).slice(-1)[0] || '', ans: (history[history.length - 1] || {}).content || '' })")
    ok(st["tp"] is None, f"отказ при истории вызовов — НЕ «навсегда текстом» (tools_prompt: {st['tp']})")
    ok(st["text"] and "этот ответ: действия текстом" in st["log"], f"этот ответ — действия и история текстом, строкой в журнале: {st['log'][-100:]}")
    ok("OlliteRT" in st["ans"], f"ответ по результату действия дошёл: {st['ans'][:80]}")
    pg.evaluate("async (q) => { srv.rejectHist = ''; seen.length = 0; await ask(q); }", Q)
    ok(pg.evaluate("() => !!seen[0].tools && seen[0].tools.length > 30"), "следующий вопрос — снова полем tools")

    # 2. №1503: доски двух компьютеров
    T = lambda dev, at, members, tasks: {"team": {"company": "Ромашка", "boss": "Михаил", "dev": dev, "at": at, "members": members, "tasks": tasks}}
    full = T("Дом", 1000, [{"id": "m1", "name": "Оля", "joined": True}], [{"id": "t1", "who": "m1", "name": "Оля", "title": "Отчёт", "state": "new"}])
    pg.evaluate("(b) => { BS = null; fileSave('boss.json', '{}'); bsTake(b); }", full)
    pg.evaluate("(b) => bsTake(b)", T("Работа", 2000, [], []))
    s = pg.evaluate("() => bsLoad().snap")
    ok(s["dev"] == "Дом" and len(s["tasks"]) == 1, f"пустая доска рабочего компьютера (новее) не заменила домашнюю с поручением: {s['dev']}, дел {len(s['tasks'])}")
    pg.evaluate("(b) => bsTake(b)", T("Дом", 3000, [{"id": "m1", "name": "Оля", "joined": True}], []))
    ok(pg.evaluate("() => bsLoad().snap.at") == 3000, "свежая доска того же компьютера — принята, даже пустая по делам")
    pg.evaluate("(b) => bsTake(b)", T("Работа", 4000, [{"id": "m9", "name": "Петя", "joined": True}], []))
    ok(pg.evaluate("() => bsLoad().snap.dev") == "Работа", "на другом компьютере появились люди — доска сменилась на него")
    pg.evaluate("(b) => { BS = null; fileSave('boss.json', '{}'); bsTake(b); }", full)
    sent = pg.evaluate("""async () => { window.sentOwn = []; const was = window.devOwnSend; window.devOwnSend = async (b) => (sentOwn.push(b), true);
        try { await bsCmd('assign', { who: 'Оля', title: 'Отчёт' }); } catch (e) { } window.devOwnSend = was; return sentOwn; }""")
    ok(sent and (sent[0].get("team_cmd") or {}).get("dev") == "Дом", f"команда с телефона — с адресом компьютера этой доски: {sent[:1]}")
    pid = pg.evaluate("() => bsLoad().pend.slice(-1)[0].id")
    bad = T("Работа", 5000, [], []); bad["team_res"] = {"id": pid, "ok": False, "err": "в команде нет «Оля»"}
    pg.evaluate("(b) => bsTake(b)", bad)
    ok(pg.evaluate("(id) => bsLoad().pend.some(x => x.id === id)", pid), "ответ чужого компьютера на команду — не принят, ждём компьютер этой доски")
    good = T("Дом", 6000, [{"id": "m1", "name": "Оля", "joined": True}], []); good["team_res"] = {"id": pid, "ok": True, "name": "Оля", "sent": True}
    pg.evaluate("(b) => bsTake(b)", good)
    ok(pg.evaluate("(id) => !bsLoad().pend.some(x => x.id === id)", pid), "ответ своего компьютера — принят")
    ok(not errs, f"без ошибок на странице: {errs}")
    b.close()
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
