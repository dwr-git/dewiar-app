"""№1454 (12.12, Mac): «скриншот при нажатии на жучка не делается, хотя в настройках всё выставлено правильно». «Запись
экрана» macOS даёт приложению Dewiar.app — процессу окон; ядро — отдельный процесс в своей сессии, и система может не
считать его «Dewiar» (или помнит старый ответ, пока ядро не перезапустят). Теперь снимок для жалобы делает процесс окон
(Api.screen_png, только Mac), ядру уходит готовая картинка; не вышло — ядро пробует само, как раньше."""
import ast, os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


src = (ROOT / "ui/macui.py").read_text(encoding="utf-8")
mac = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.ClassDef) and n.name == "MacWindows")
ok(any(isinstance(f, ast.FunctionDef) and f.name == "screen_png" for f in mac.body), "Mac: снимок экрана — у процесса окон (MacWindows.screen_png)")
app = (ROOT / "ui/app.py").read_text(encoding="utf-8")
ok('"screen_png"' in app[app.index("JS_API = ("):app.index("JS_API = (") + 900], "в мосте окна — только своим страницам, с ключом")
hud = (ROOT / "ui/hud.html").read_text(encoding="utf-8")
bb = hud[hud.index('$("b-bug").onclick'):hud.index('$("b-idea").onclick')]
ok("a0.screen_png" in bb and 'img ? { image: img } : {}' in bb, "жучок виджета — тот же путь: снимок от окон, иначе ядро")
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page()
    pg.route(re.compile(r"^(https?|wss?)://"), lambda r: r.abort())
    pg.set_content("<p>x</p>")
    for api, want in (("{ screen_png: async () => 'data:image/jpeg;base64,AAA', shot_hide: async () => true }", "data:image/jpeg;base64,AAA"),
                      ("{ screen_png: async () => '', shot_hide: async () => true }", None),
                      ("{ shot_hide: async () => true }", None)):
        pg.evaluate(f"window.pywebview = {{ api: {api} }}")
        pg.add_script_tag(path=str(ROOT / "ui/assets/dewiar.js"))
        got = pg.evaluate("""async () => { core.connected = true; let a = null; core.call = async (c, x) => { a = [c, x]; return { ok: true }; };
          await core.shot({ add: true }); return a; }""")
        ok(got[0] == "bug_shot" and got[1].get("image") == want and got[1].get("add") is True,
           f"{'есть снимок от окон — ядру готовая картинка' if want else 'снимка от окон нет — ядро снимает само'}: {got[1].get('image')}")
    b.close()
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
