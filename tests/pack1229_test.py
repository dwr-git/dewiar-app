"""Пакет 29.12 (1.3.1): вопрос о тратах — в «Деньги», а не только в счета (№1617); круг Пульта — цветом во всех темах
(№1610); npm и npx в PowerShell (№1614); «Проверить» не ждёт, когда бесплатный предел кончился (№1606); вызов с опиской —
ещё раз; MCP с входом через браузер — словами (№1613); «Записать» на телефоне решает модель, «сделай из этого 5 задач» (№1607)."""
import json, os, re, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


def src(f):
    return (ROOT / f).read_text(encoding="utf-8")


# --- №1617
import modules, talk_lean, tools  # noqa: E402
MW = next(p for p in modules.PACKS if p["id"] == "money")["words"]
ASK = ["На что больше всего ушло денег в этом месяце", "На что уходит больше всего денег", "Куда ушли все деньги в декабре",
       "сколько у меня осталось денег", "куда деваются мои денежки", "на какие деньги я живу", "что с моими деньгами",
       "какая самая большая трата в декабре", "на чём можно сэкономить"]
ok([q for q in ASK if not re.search(MW, q, re.I)] == [], f"вопросы о тратах получают «Деньги»: мимо {[q for q in ASK if not re.search(MW, q, re.I)]}")
ok(not talk_lean.talk_turn(ASK[0]), "«на что ушло денег» — не «просто разговор»")
ok(not re.search(MW, "какой сегодня день", re.I) and not re.search(MW, "дай мне подумать", re.I), "«день» — не деньги")
a = {"packs": ["bills"]}
r = tools.t_more_tools(a, {})
ok("money" in a["packs"] and "Деньги" in r, f"попросила «Платежи» — «Деньги» приходят вместе: {r}")
ok("Это только постоянные счета" in src("core/engine_pay.py"), "отчёт по счетам говорит, что это не все траты")

# --- №1610: ни одна заливка SVG и color-mix не берёт --paper (бывает градиентом)
pad = src("ui/pad.html")
bad = [x for x in re.findall(r"(?:fill|stroke)\s*:\s*var\(--paper\)|color-mix\([^)]*var\(--paper\)", pad)]
ok(not bad, f"Пульт: заливки — сплошным цветом: {bad}")
try:
    from playwright.sync_api import sync_playwright
    css = "".join(re.findall(r"<style[^>]*>(.*?)</style>", pad, re.S))
    with sync_playwright() as p:
        b = p.chromium.launch()
        g = b.new_page()
        g.set_content(f"<style>{src('ui/assets/skins.css')}</style><style>{css}</style><svg><circle class='pu-face' r='9'/></svg>")
        g.add_script_tag(content=src("ui/assets/skins.js"))
        dark = g.evaluate("""() => DEWIAR_SKINS.filter(s => s.light).filter(s => { document.body.className = "skin-" + s.id + " light" + (s.neu ? " neu" : "");
          return getComputedStyle(document.querySelector(".pu-face")).fill.match(/\\d+/g).slice(0, 3).some(x => +x < 200); }).map(s => s.id)""")
        b.close()
    ok(dark == [], f"круг в светлых темах светлый, тёмный в: {dark}")
except ImportError:
    print("— без браузера")

# --- №1614
import winsys  # noqa: E402
got = {}


class Pr:
    pid, returncode = 1, 0

    def wait(self, timeout=None):
        return 1


def popen(args, stdout=None, stderr=None, **k):
    got["args"] = args
    stderr.write("Невозможно загрузить".encode("cp866"))
    return Pr()


r = winsys.shell("npm install -g x", popen=popen)
ok(got["args"][1:3] == ["-ExecutionPolicy", "RemoteSigned"], "npm.ps1 в PowerShell запускается")
ok("Невозможно" in r.stderr, f"ошибка разбора команды читается: {r.stderr!r}")
ok("&&" in winsys.ps_hint("npm i && npx y", 1, "") and not winsys.ps_hint('cmd /c "a && b"', 1, "") and not winsys.ps_hint("a && b", 0, ""),
   "«&&» в PowerShell — подсказка модели")
ok(all("Bypass" not in src(f) for f in ("core/winsys.py", "core/codework.py", "core/sandbox.py")), "защита от скачанных сценариев остаётся")

# --- №1606 и описки в вызове
import llm  # noqa: E402
OVER = ["You've used this period's free allowance. Your next rolling 7-day period starts on 28 Dec", "Free usage limit reached. Free models work in OpenCode",
        "Исчерпан суточный предел бесплатных моделей: 5 запросов в сутки", "Rate limit exceeded: free-models-per-day", "Daily limit reached for this model"]
ok([x for x in OVER if not llm.free_over(x)] == ["Rate limit exceeded: free-models-per-day"] or [x for x in OVER if not llm.free_over(x)] == [],
   f"предел на день или неделю узнан: {[x for x in OVER if not llm.free_over(x)]}")
ok(not any(map(llm.free_over, ["Rate limit reached for requests per minute, try again in 20s", "Too many requests. Please try again later", "high demand"])),
   "минутный предел — ждём, как раньше")
ok("_quick=True" in src("core/llm.py") and 'not p.get("_quick")' in src("core/llm.py"), "«Проверить» не ждёт повторов")
ok(all(llm.CALL_BROKEN_RX.search(x) for x in ["XML syntax error on line 7: unexpected EOF", "expected element type <function> but have <parameter>"])
   and not llm.CALL_BROKEN_RX.search("model not found"), "вызов с опиской узнан")
ok("elif broken:" in src("core/tasks.py"), "в задаче описка — повтор шага, а не конец")

# --- Ollama установлена, но не запущена: запускаем сами
import subprocess as sp, tempfile  # noqa: E402,E401
d = Path(tempfile.mkdtemp())
(d / "Programs/Ollama").mkdir(parents=True)
(d / "Programs/Ollama/ollama app.exe").write_text("")
ok((llm.ollama_launch("win32", {"LOCALAPPDATA": str(d)}, lambda n: None) or [""])[0].endswith("ollama app.exe"), "Windows — приложение Ollama")
ok(llm.ollama_launch("darwin", {}, lambda n: None) == ["open", "-g", "-a", "Ollama"], "Mac — без окна поверх")
runs, opened = [], [False]
keep = (llm.ollama_installed, llm.ollama_launch, llm._port_open, sp.Popen)
llm.ollama_installed, llm.ollama_launch = lambda: True, lambda: ["x"]
llm._port_open = lambda h, p, timeout=0: opened[0]


def fake(argv, **k):
    runs.append(argv)
    opened[0] = True


sp.Popen = fake
ok(llm._ollama_wake("http://127.0.0.1:11434/v1") and runs == [["x"]], "не отвечает своя Ollama — запустила и дождалась")
ok(not llm._ollama_wake("http://127.0.0.1:11434/v1") and len(runs) == 1, "второй раз за 10 минут — не запускаем")
llm._OLL_WOKE[0] = 0
ok(not llm._ollama_wake("http://192.168.1.5:11434/v1") and not llm._ollama_wake("http://127.0.0.1:8080/v1") and len(runs) == 1, "чужой компьютер и другой порт — не трогаем")
llm.ollama_installed, llm.ollama_launch, llm._port_open, sp.Popen = keep

# --- №1613
ok("Вход через браузер" in src("core/mcp.py"), "MCP 401/403 — словами, что делать")

# --- №1607
import when  # noqa: E402
SPLIT = ["Напомни завтра зайти в днс, упаковать книгу, купить пижаму и отдать наклейки, сделай из этого 5 задач с возможностью их отмечать",
         "напомни в пятницу про хлеб, молоко и сыр, разбей на отдельные задачи", "напомни завтра купить хлеб и молоко, раздели это на два дела",
         "напомни вечером полить цветы и вынести мусор, запиши это списком"]
ONE = ["напомни завтра сделать задачи по математике", "напомни в 18:00 разделить счёт с Леной", "напомни завтра купить хлеб, молоко и сыр",
       "напомни в пятницу составить список гостей", "напомни завтра сделать дело"]
ok([x for x in SPLIT if when.parse(x)] == [], f"просят разложить — решает модель: {[x for x in SPLIT if when.parse(x)]}")
ok([x for x in ONE if not when.parse(x)] == [], f"обычные напоминания — сразу: {[x for x in ONE if not when.parse(x)]}")
node = shutil.which("node")
if node:
    js = "var window=globalThis;\n" + src("android/assets/www/whenparse.js") + f"\nconst P=x=>!!window.DewiarWhen.parse(x,new Date());console.log(JSON.stringify([{json.dumps(SPLIT)}.filter(P),{json.dumps(ONE)}.filter(x=>!P(x))]))"
    r = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=30)
    ok(r.returncode == 0 and json.loads(r.stdout) == [[], []], f"телефон — так же: {r.stdout[:300]}{r.stderr[-200:]}")
ask = src("android/www-src/app/09-brain-ask.js")
ok("const capModel = " in ask and "!capModel && (!fast" in ask and "capModel ? [CAP_NOTE().replace(" in ask, "«Записать»: что это — решает модель")
ok("if (capModel && !ranTools && !sink.text().trim())" in ask, "модель не ответила — мысль всё равно в «Идеях»")
print("—" * 40)
print("Провалов:", len(fails))
sys.exit(1 if fails else 0)
