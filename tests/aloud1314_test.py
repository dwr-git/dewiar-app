"""№1314 (04.12, телефон, своя модель): вместо ответа — размышления модели по-английски. Прежде их узнавали по первым словам («Okay,
the user…»); эти начинались иначе. Теперь — по сути: спросили по-русски и не про английский, а ответ латиницей говорит о человеке со
стороны или называет действия программы. Английская цитата, песня, код, перевод — не трогаем; вызов действия после размышления — не теряем.
№1608 (28.12, телефон): обрывки распознавания уходили в память, а «Запомнил» звучало и о том, что давно записано. Общие наборы —
компьютер и телефон (data/mem_junk.json)."""
import json, os, shutil, subprocess, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
for k, v in (("DEWIAR_STATE_DIR", "st"), ("DEWIAR_CONFIG_DIR", "cfg"), ("DEWIAR_WORKSPACE", "ws")):
    os.environ[k] = str(tmp / v)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


THINK = "Given the message, the user is asking about spending on Wednesday. Checking money_report first, then the total should be read back. "
EN = "Yesterday all the birds were singing near the old river bridge, and nobody came to listen to them until late evening. " * 4
Q = "Сколько я потратил в среду?"
CASES = [   # вопрос, ответ модели, что должен увидеть человек ("" — ничего: ход спросит ещё раз)
    (Q, THINK * 4, ""),
    (Q, THINK, ""),
    (Q, "Money for Wednesday: calling money_report with date set, no other data needed here at all.", ""),
    (Q, THINK * 3 + "\n\nВ среду вы потратили 1200 рублей.", "В среду вы потратили 1200 рублей."),
    (Q, THINK * 3 + "\n\nВ среду — 1200 рублей.\nЭто такси и обед.", "В среду — 1200 рублей.\nЭто такси и обед."),
    ("Прочитай, что написано на открытке", EN, EN),
    ("Как пишется вчера по-английски?", "Yesterday.", "Yesterday."),
    ("Переведи на английский: пользователь спрашивает о погоде", "The user is asking about the weather, and the user wants it now.", "The user is asking about the weather, and the user wants it now."),
    ("What did I spend?", "The user menu shows your spending for this Wednesday: 1200 roubles in total, mostly taxi.", "The user menu shows your spending for this Wednesday: 1200 roubles in total, mostly taxi."),
    ("Какой плеер поставить?", "VLC media player.", "VLC media player."),
    # проверяющий 1.5.12: верный ответ латиницей исчезал
    *[(q, a, a) for q, a in (
        ("Что за сбой тут?", "Error 0x80070005: the user does not have permission to open this folder on the computer right now."),
        ("Покажи, что написано на экране", "Access denied. The user name or password is incorrect. The user is asking to try again later."),
        ("Напиши короткое письмо Джону, что интерфейс готов", "Dear John, the user interface is ready, and the user wants to see it tomorrow. Best regards, Anna."),
        ("Клиент из Лондона ждёт: скажи ему, что инструкция готова", "The user manual is ready and we will send it to you tomorrow morning. Thank you for waiting."),
        ("Какие у тебя инструменты?", "money_report, set_reminder, web_search, weather, calc, play_music, and a few more of them too."))],
    # и от ответа оставался обрезок
    (Q, THINK * 2 + "\nИмя сети и пароль:\nDewiar_Home\nПодключайтесь.", "Имя сети и пароль:\nDewiar_Home\nПодключайтесь."),
    (Q, THINK * 2 + "\n\nВот отчёт:\nhttps://example.org/very/long/report/page/about/money", "Вот отчёт:\nhttps://example.org/very/long/report/page/about/money"),
    (Q, THINK + "\nДумаю: среда.\n" + THINK + "\nВ среду — 1200 рублей.", "В среду — 1200 рублей."),
    ("Какой плеер поставить?", "VLC media player подойдёт: бесплатный, открывает почти всё и не просит регистрации.", "VLC media player подойдёт: бесплатный, открывает почти всё и не просит регистрации."),
]


def chunks(s, n=9):
    return [s[i:i + n] for i in range(0, len(s), n)]


say = {"t": ""}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
        for c in chunks(say["t"]):
            self.wfile.write(("data: " + json.dumps({"choices": [{"delta": {"content": c}}]}) + "\n\n").encode())
        self.wfile.write(b'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n')


from llm import stream_events  # noqa: E402
srv = ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
P = {"kind": "openai", "base_url": f"http://127.0.0.1:{srv.server_address[1]}/v1", "model": "m"}
TOOLS = [{"name": "money_report", "description": "x", "parameters": {"type": "object", "properties": {}}}]


def pc(q, a):
    say["t"] = a
    ev = list(stream_events(dict(P), "sys", [{"role": "user", "content": q}], tools=TOOLS))
    return ("".join(e[1] if isinstance(e, tuple) else e.get("text", "") for e in ev if (e[0] if isinstance(e, tuple) else e.get("type")) == "text").strip(),
            [e for e in ev if (e[0] if isinstance(e, tuple) else e.get("type")) != "text"])


bad = []
for q, a, want in CASES:
    try:
        got = pc(q, a)[0]
    except Exception as e:  # noqa: BLE001 — «модель не ответила» тоже значит: человеку размышление не показали
        got = "" if want == "" else f"{type(e).__name__}: {e}"
    if got != want.strip():
        bad.append((q, a[:40], got[:80]))
ok(not bad, f"компьютер: {len(CASES)} ответов" + (f"; не так: {bad}" if bad else ""))
txt, rest = pc(Q, THINK * 2 + '\n<tool_call>{"name": "money_report", "arguments": {}}</tool_call>')
ok("money_report" in repr(rest), f"компьютер: вызов действия после размышления не потерян: {repr(rest)[:160]}")
srv.shutdown()

import memrules as M  # noqa: E402
SET = json.loads((ROOT / "data/mem_junk.json").read_text(encoding="utf-8"))
ok(not [x for x in SET["junk"] if not M.junk(x)] and not [x for x in SET["keep"] if M.junk(x)], f"компьютер: {len(SET['junk'])} обрывков не записаны, {len(SET['keep'])} фактов записаны")
import tools_notes as TN, workspace  # noqa: E402
ws = workspace.Workspace(None)
ok(str(TN.t_remember({"fact": "семья"}, {"workspace": ws})).startswith("Не записано") and "семья" not in ws.memory_get(""), "компьютер: «семья» — в память не попала")
ok("Запомнил" in str(TN.t_remember({"fact": "Любит кофе"}, {"workspace": ws})) and "уже есть" in str(TN.t_remember({"fact": "Пользователь любит кофе."}, {"workspace": ws})), "компьютер: факт записан один раз")
ok("Запомнил" in str(TN.t_remember({"fact": "чай"}, {"workspace": ws, "turn_text": lambda: "Запомни слово чай"})), "компьютер: попросили «запомни» — пишем, даже одно слово")

www = tmp / "www"
shutil.copytree(ROOT / "android/assets/www", www); shutil.copy(ROOT / "ui/assets/entities.js", www / "entities.js")
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)], capture_output=True, text=True, check=True).stdout, encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(800)
    R = pg.evaluate("""async ([cases, set, think]) => {
        Object.assign(S.llm, { kind: "openai", base_url: "http://x/v1", api_key: "k", model: "m", disable_thinking: false }); S.onboarded = true;
        window.resolveModel = async () => "m"; const NL = String.fromCharCode(10, 10); let text = "";
        window.http = async (m, u, o) => { if (!o.onChunk) return { status: 200, body: "{}" };
          for (let i = 0; i < text.length; i += 9) o.onChunk("data: " + JSON.stringify({ choices: [{ delta: { content: text.slice(i, i + 9) } }] }) + NL);
          o.onChunk("data: " + JSON.stringify({ choices: [{ delta: {}, finish_reason: "stop" }] }) + NL + "data: [DONE]" + NL); return { status: 200, body: "" }; };
        const tools = [{ name: "money_report", description: "x", parameters: { type: "object", properties: {} } }], out = [];
        const go = async (q, a) => { text = a; let said = ""; try { const r = await llmStream([{ role: "system", content: "s" }, { role: "user", content: q }], tools, t => { said += t; }); return [said || r.text || "", r]; } catch (e) { return [a.indexOf("<") < 0 && !said ? "" : said || String(e), {}]; } };
        for (const [q, a] of cases) out.push((await go(q, a))[0].trim());
        const call = (await go(cases[0][0], think + think + '\\n<tool_call>{"name": "money_report", "arguments": {}}</tool_call>'))[1];
        const J = window.DewiarMemRules.junk; S.memory = [];
        const mem = [await runTool("remember", { fact: "семья" }), S.memory.length, await runTool("remember", { fact: "Любит кофе" }), await runTool("remember", { fact: "Пользователь любит кофе." }), S.memory.length,
          await runTool("remember", { fact: "Доза лекарства 1,5 мг" }), await runTool("remember", { fact: "Доза лекарства 15 мг" })]; turnAsk = "Запомни слово кофе"; mem.push(await runTool("remember", { fact: "кофе" }));
        return { out, call: JSON.stringify(call), junk: set.junk.filter(x => !J(x)), keep: set.keep.filter(x => J(x)), mem };
    }""", [[[q, a] for q, a, _ in CASES], SET, THINK])
    b.close()
badj = [(q, a[:40], g[:80]) for (q, a, w), g in zip(CASES, R["out"]) if g != w.strip()]
ok(not badj, "телефон: те же ответы — так же" + (f"; не так: {badj}" if badj else ""))
ok("money_report" in R["call"].split('"text"')[0] or '"name":"money_report"' in R["call"], f"телефон: вызов действия не потерян: {R['call'][:200]}")
ok(not R["junk"] and not R["keep"], f"телефон: обрывки и факты — как на компьютере: {R['junk']} {R['keep']}")
ok(R["mem"][0].startswith("Не записано") and R["mem"][1] == 0 and R["mem"][2] == "Запомнил." and "уже есть" in R["mem"][3] and R["mem"][4] == 1 and R["mem"][5:] == ["Запомнил."] * 3, f"телефон: память: {R['mem']}")
ok(not errs, f"без ошибок на странице: {errs[:3]}")
print("\nИТОГ:", "провалов: " + str(len(fails)) if fails else "все проверки пройдены")
sys.exit(1 if fails else 0)
