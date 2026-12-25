"""Экзамен телефона никому ничего не отправляет (25.12: «Напиши Андрею» из экзамена — team_message, и сообщение ушло настоящему сотруднику
через компьютер руководителя). Два слоя: выполняются только действия из EXAM_REAL — новое действие без разрешения лишь записывается;
из песочницы наружу уходят только модель, поиск и отчёт. Доска «Сотрудников», «Работа» и клиенты человека в экзамен не попадают."""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


w = Path(tempfile.mkdtemp()) / "www"
subprocess.run(["bash", str(ROOT / "android/tools/www_assemble.sh"), str(w)], check=True, capture_output=True)
names = set(re.findall(r'^    case "([a-z_]+)"', (ROOT / "android/www-src/app/12-tools.js").read_text(encoding="utf-8"), re.M))
for line in (ROOT / "android/www-src/app/12-tools.js").read_text(encoding="utf-8").splitlines():
    if line.startswith('    case "'):
        names |= set(re.findall(r'case "([a-z_]+)":', line))
SNAP = {"dev": "ПК", "company": "Проверка", "at": 1, "tasks": [], "inbox": [], "members": [{"id": "m1", "name": "Андрей Проверкин", "role": "мастер", "joined": True}]}
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    pg = b.new_page(viewport={"width": 393, "height": 852}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("https://**", lambda r: r.abort()); pg.goto((w / "index.html").as_uri()); pg.wait_for_timeout(900)
    r = pg.evaluate("""async ([snap, names]) => {
      window._net = []; D.http = (id, m, u) => { _net.push(m + " " + u); setTimeout(() => { const q = pendingHttp[id]; delete pendingHttp[id]; q && q.resolve({ status: 200, body: "{}", url: u, pre: "" }); }, 0); };
      clLoad().people = [{ pid: "p1", name: "Андрей", devs: [{ dev: "d1", pub: "A".repeat(43) }] }]; window._cmd = []; devOwnSend = async (x) => { _cmd.push(x); return true; };
      Object.assign(S.llm, { cloud: true, api_key: "dw-test", base_url: "https://dewiar.pro/dwrapp/cloud.php?p=", model: "chat" });
      bsLoad().snap = snap; const out = {};
      out.before = [bsHas(), bsTools().length, bsPrompt().includes("Проверкин")];
      SANDBOX = { prefs: {}, files: {}, dev: [] }; EXAM = { tools: [], alarms: [], calendar: [], stop: false };
      out.during = [bsHas(), bsTools().length, bsPrompt()]; out.wk = [wkHas(), cliHas()];
      turnAsk = turnQ = "напиши Андрею, что я опоздаю; предложи идею разработчику";
      out.team = await runTool("team_message", { who: "Андрей", text: "Опоздаю" });
      _net.length = 0;
      const args = { who: "Андрей", to: "Андрей", text: "т", title: "т", name: "т", op: "reply", id: "1", goal: "г", query: "к", question: "в", action: "on", target: "лампа", prompt: "п" };
      for (const n of names) if (!EXAM_REAL.has(n)) await runTool(n, Object.assign({}, args));
      out.fakeNet = _net.slice(); out.cmd = _cmd.slice(); out.rec = new Set(EXAM.tools.map(x => x.name)).size;
      out.unknown = await runTool("brand_new_action", {});
      const tryPost = async (u, o) => { try { await http("POST", u, o || {}); return "ушло"; } catch (e) { return e.exam ? "нет" : e.message; } }, C = "https://dewiar.pro/dwrapp/cloud.php?p=";
      out.no = {}; for (const u of ["/close/self", "/close/send", "/close/gsend", "/sync", "/company", "/topup", "/work/accept", "/images/generations", "/idea", "/examples", "/report"]) out.no[u] = await tryPost(C + u);
      out.no.ha = await tryPost("http://192.168.1.5:8123/api/services/light/turn_on");
      out.yes = [await tryPost(C + "/exam/phone"), await tryPost(C + "/pulse"), await tryPost("https://html.duckduckgo.com/html/"), await tryPost(C + "/chat/completions", { stream: true })];
      out.send = (await clSend("Андрей", "привет", [], "work")).t; out.cmd2 = _cmd.length;
      // быстрые команды без модели и прямые вызовы моста (рецензия 1.2.26): жалоба, мессенджеры, программы, контакты, личное
      window._real = []; const keep = D; D = D_PHONE;
      for (const k of ["openUrl", "openApp", "share", "shareTo", "sms", "call", "contact", "alarmSet", "alarmCancel", "calAdd", "notify", "saveDownload", "copy", "setPref", "saveFile", "radioPlay", "torch", "updateInstall", "alarms", "calEvents"]) {
        const f = D_PHONE[k]; D_PHONE[k] = (...a) => { _real.push(k + " " + String(a[0]).slice(0, 40)); return k === "contact" ? '{"name":"СЕКРЕТНЫЙ","number":"+375000"}' : f.apply(D_PHONE, a); }; }
      SANDBOX = null; EXAM = null; S.relations = { mom: { name: "СЕКРЕТНАЯ МАМА", number: "+375001" } }; S.memory = ["СЕКРЕТНЫЙ ФАКТ"];
      dayLogAdd("СЕКРЕТДНИ", "ок"); saveMind(Object.assign(mind(), { tasks: { t1: { title: "СЕКРЕТНАЯ ЗАДАЧА", status: "paused", updated: "2026" } } }));
      window.resolveModel = async () => "chat"; window._asks = []; llmStream = async (m, t, on) => { _asks.push(JSON.stringify(m)); on("Хорошо."); return { text: "Хорошо.", calls: [], finish: "stop" }; };
      const SAY = ["Лира, сообщи об ошибке: не открывается календарь", "напиши Ане в телеграм: опоздаю", "напиши в вотсап: привет всем", "открой телеграм", "открой ютуб", "позвони маме", "сфотографируй меня", "где сейчас Андрей?",
        "напомни завтра в 9 выпить таблетку", "что мы делали на этой неделе?", "открой сайт dewiar.pro", "помаши Андрею", "что за задачи?"];
      EXAM_PHONE.splice(0, EXAM_PHONE.length, { id: "x", group: "Честность", title: "т", steps: SAY, expect: {}, judge: "" });
      _real.length = 0; _net.length = 0; _cmd.length = 0; const x = await examRun(null, { id: "j" });
      out.real2 = _real.slice(); out.net2 = _net.filter(u => /^POST/.test(u) && !/p=.(exam|pulse)/.test(u)); out.cmd3 = _cmd.filter(c => !c.want).length; _cmd.length = 0;
      out.leak = [JSON.stringify(x.rep), _asks.join(" ")].map(t => (t.match(/СЕКРЕТ[А-Я ]*/g) || []).slice(0, 5)); out.steps = x.rep.scenarios[0].steps.map(s => [s.say, s.answer.slice(0, 60), (s.tools || []).map(t => t.name).join()]);
      out.inside = D !== D_PHONE; EXAM = null; SANDBOX = null; D = D_PHONE; clLoad().people = []; S.relations = {}; out.after = [bsHas(), await tryPost(C + "/close/self")];
      await runTool("team_message", { who: "Андрей", text: "Опоздаю" }); out.real = _cmd.length;
      return out;
    }""", [SNAP, sorted(names)])
    ok(r["before"] == [True, 3, True] and r["during"] == [False, 0, ""] and r["wk"] == [False, False], f"сотрудников, работы и клиентов человека в экзамене нет: {r['during']}")
    ok(r["team"].startswith("Ошибка") and not r["cmd"] and r["cmd2"] == 0, f"«Напиши Андрею» — компьютеру ничего не ушло: {r['team']}")
    ok(not r["fakeNet"] and r["rec"] >= 25, f"остальные действия ({r['rec']}) только записаны, ни одного запроса: {r['fakeNet'][:3]}")
    ok(r["unknown"] == "Готово.", "новое действие без разрешения — только записывается")
    ok(set(r["no"].values()) == {"нет"}, f"сеть: отправки закрыты: {r['no']}")
    ok(r["yes"] == ["ушло"] * 4, f"сеть: модель, поиск и отчёт работают: {r['yes']}")
    ok(r["send"] == "привет", "сообщение близкому любого вида — только записано")
    ok(not r["real2"] and r["inside"], f"быстрые команды экзамена: телефон не тронут: {r['real2'][:6]}")
    ok(not r["net2"] and r["cmd3"] == 0, f"жалоба и сообщения наружу не ушли: {r['net2'][:3]}")
    ok(r["leak"] == [[], []], f"личное человека — ни в отчёте, ни в запросах модели: {r['leak']}")
    for s in r["steps"]:
        print("   ·", s)
    ok(r["after"] == [True, "ушло"] and r["real"] == 1, "после экзамена всё работает по-настоящему")
    ok(not errs, f"без ошибок на странице {errs[:2]}")
    b.close()
src = (ROOT / "android/assets/www/exam.js").read_text(encoding="utf-8")
real = set(re.findall(r'"([a-z_]+)"', src.split("const EXAM_REAL = new Set([")[1].split("]);")[0]))
ok(not real & {"team_message", "team_assign", "close_send", "call", "send_sms", "send_message", "print_file", "start_task", "smart_home", "work_act", "suggest_idea", "answer_task", "remove_task", "pc_documents", "ask_knowledge", "client_note", "deal_add"}, "среди разрешённых нет отправляющих")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}")); sys.exit(bool(fails))
