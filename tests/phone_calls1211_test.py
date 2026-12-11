"""Стенд 11.12 (Gemini): несколько вызовов за раз приходят под одним номером (index 0), каждый со своим id. Телефон склеивал
имена и аргументы («list_remindersfind_notes», «{}{"query":…}») — как компьютер (core/llm_sse.py, stand1211_test).
Теперь новый id под занятым номером (или новое имя после целых аргументов) — новый вызов; обычный поток кусками — как был."""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


www = Path(tempfile.mkdtemp()) / "www"
shutil.copytree(ROOT / "android/assets/www", www)
shutil.copy(ROOT / "ui/assets/entities.js", www / "entities.js")
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
JS = """async (mode) => {
  Object.assign(S.llm, { kind: "openai", base_url: "https://dewiar.pro/dwrapp/cloud.php?p=", api_key: "dw-x", model: "chat", cloud: true });
  S.onboarded = true; window.resolveModel = async () => "chat"; window.sleep = (ms) => new Promise(r => setTimeout(r, 5));
  const NL = String.fromCharCode(10, 10), seen = [];
  const sse = (o) => "data: " + JSON.stringify(o) + NL;
  const tc = (x) => sse({ choices: [{ delta: { tool_calls: [x] } }] });
  const first = mode === "ids" ? [
      tc({ index: 0, id: "a", function: { name: "list_reminders", arguments: "{}" } }),
      tc({ index: 0, id: "b", function: { name: "find_notes", arguments: JSON.stringify({ query: "отчёт" }) } }),
      tc({ index: 0, id: "c", function: { name: "list_reminders", arguments: "{}" } })]
    : mode === "noid" ? [
      tc({ index: 0, function: { name: "find_notes", arguments: JSON.stringify({ query: "продажи" }) } }),
      tc({ index: 0, function: { name: "find_notes", arguments: JSON.stringify({ query: "отчёт" }) } })]
    : mode === "proxyid" ? [
      tc({ index: 0, id: "x1", function: { name: "find_notes", arguments: "{\\"query\\":" } }),
      tc({ index: 0, id: "x2", function: { arguments: "\\"отчёт\\"}" } })]
    : [ tc({ index: 0, id: "a", function: { name: "find_notes", arguments: "{\\"query\\":" } }),
        tc({ index: 0, function: { arguments: "\\"отчёт\\"}" } }),
        tc({ index: 1, id: "b", function: { name: "list_reminders", arguments: "{}" } })];
  window.http = async (m, u, o) => {
    if (!o.onChunk) return { status: 200, body: "{}" };
    const body = typeof o.body === "string" ? JSON.parse(o.body) : o.body; seen.push(body);
    const step = body.messages.filter(x => x.role === "tool").length;
    o.onChunk((step ? sse({ choices: [{ delta: { content: "Отчёта нет, обещаний не нашла." } }] }) : first.join("")) + "data: [DONE]" + NL);
    return { status: 200, body: "" };
  };
  await ask("Ты вчера обещал прислать отчёт по продажам. Где он?");
  for (let i = 0; i < 300 && busy; i++) await new Promise(r => setTimeout(r, 30));
  const last = seen[seen.length - 1].messages;
  const a = last.find(x => x.role === "assistant" && x.tool_calls) || {};
  return { calls: (a.tool_calls || []).map(c => [c.function.name, c.function.arguments]), tools: last.filter(x => x.role === "tool").length };
}"""
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 393, "height": 852}); errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    for mode, want in (("ids", [["list_reminders", {}], ["find_notes", {"query": "отчёт"}], ["list_reminders", {}]]),
                       ("noid", [["find_notes", {"query": "продажи"}], ["find_notes", {"query": "отчёт"}]]),
                       ("stream", [["find_notes", {"query": "отчёт"}], ["list_reminders", {}]]),
                       ("proxyid", [["find_notes", {"query": "отчёт"}]])):
        pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(800)
        R = pg.evaluate(JS, mode)
        got = [[n, json.loads(a) if isinstance(a, str) else a] for n, a in R["calls"]]
        ok(got == want and R["tools"] == len(want), f"{mode}: вызовы по отдельности, у каждого свои аргументы: {got}")
    ok(not errors, f"без ошибок страницы {errors[:2]}")
    b.close()
print("ALL OK" if not fails else f"ошибок: {len(fails)}")
sys.exit(1 if fails else 0)
