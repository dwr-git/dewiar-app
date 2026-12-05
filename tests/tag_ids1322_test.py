"""№1322 (05.12, телефон, «OpenCode Go / hy4-flash»): «служебная информация в выводе модели, и почему-то не полный
ответ» — модель писала вызовы как у GLM, но у каждого тега свой номер: «<tool_calls:6124c78e><tool_call:6124c78e>web_search
<arg_key:6124c78e>query</arg_key:6124c78e><arg_value:…>…». Вызовы не разбирались, разметку человек видел текстом.
Теперь номер у тега убирается, вызовы выполняются — и на телефоне, и на компьютере."""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


TXT = ("<tool_calls:6124c78e>\n<tool_call:6124c78e>web_search<arg_key:6124c78e>query</arg_key:6124c78e>\n"
       "<arg_value:6124c78e>site:docs.nextcloud.com photos</arg_value:6124c78e>\n</tool_call:6124c78e>\n"
       "<tool_call:6124c78e>web_search<arg_key:6124c78e>query</arg_key:6124c78e><arg_value:6124c78e>immich features"
       "</arg_value:6124c78e></tool_call:6124c78e></tool_calls:6124c78e>")
WANT = [["web_search", {"query": "site:docs.nextcloud.com photos"}], ["web_search", {"query": "immich features"}]]

# компьютер
from llm_text import ToolTagStripper, parse_tool_call  # noqa: E402
for step in (1, 5, 1000):
    t = ToolTagStripper(); t.known = {"web_search"}
    out = "".join(t.feed(TXT[i:i + step]) for i in range(0, len(TXT), step)) + (t.tail() or "")
    got = [[c["name"], c["args"]] for c in (parse_tool_call(r) for r in t.found) if c]
    ok(not out.strip() and got == WANT, f"компьютер, куски по {step}: вызовы разобраны, разметки в тексте нет")
t = ToolTagStripper(); out = t.feed("Сейчас 10:30, курс < 5 и <b:1>") + (t.tail() or "")
ok(out == "Сейчас 10:30, курс < 5 и <b:1>", "обычный текст с «<» и двоеточием — не тронут")

# телефон
www = Path(tempfile.mkdtemp()) / "www"
shutil.copytree(ROOT / "android/assets/www", www)
shutil.copy(ROOT / "ui/assets/entities.js", www / "entities.js")
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")


def sse(t, step):
    s = "".join("data: " + json.dumps({"choices": [{"delta": {"content": t[i:i + 9]}}]}, ensure_ascii=False) + "\n\n" for i in range(0, len(t), 9))
    s += "data: " + json.dumps({"choices": [{"delta": {}, "finish_reason": "stop"}]}) + "\n\ndata: [DONE]\n\n"
    return [s[i:i + step] for i in range(0, len(s), step)]


with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(800)
    for name, text in (("calls", TXT), ("plain", "Сейчас 10:30, курс < 5 и <b:1> — всё.")):
        r = pg.evaluate("""async (chunks) => {
            S.llm.kind = "openai"; S.llm.base_url = "https://opencode.ai/zen/go/v1"; S.llm.model = "hy4-flash";
            window.resolveModel = async () => "hy4-flash";
            window.http = async (m, u, o) => { for (const c of chunks) o.onChunk(c); return { status: 200, body: "" }; };
            const shown = [];
            const r = await llmStream([{ role: "user", content: "сравни" }], [{ name: "web_search", parameters: {} }], (t) => shown.push(t));
            return { text: r.text, shown: shown.join(""), calls: r.calls.map(c => [c.name, JSON.parse(c.args || "{}")]) };
        }""", sse(text, 13))
        if name == "calls":
            ok(r["calls"] == WANT and "tool_call" not in r["shown"] and "arg_key" not in r["shown"],
               f"телефон: вызовы разобраны, разметки на экране нет: {r['calls']} · «{r['shown'][:60]}»")
        else:
            ok(r["shown"].strip() == "Сейчас 10:30, курс < 5 и <b:1> — всё." and not r["calls"], "телефон: обычный текст — как был: " + r["shown"])
    ok(not errs, f"без ошибок страницы: {errs[:2]}")
    b.close()
if fails:
    sys.exit(1)
print("ALL OK")
