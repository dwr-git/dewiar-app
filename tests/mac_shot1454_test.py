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
# №1455: «Запись экрана» включена, а не действует — подпись без сертификата Apple меняется с выпуском; раз на выпуск, при
# запуске окон и только если разрешения нет — tccutil reset своего (pro.dewiar.app), macOS спросит про новую сборку
import types, tempfile
sys.path.insert(0, str(ROOT / "core"))
import macsys  # noqa: E402
runs, home = [], tempfile.mkdtemp()
fakeq = types.SimpleNamespace(CGPreflightScreenCaptureAccess=lambda: fakeq.ok)
sys.modules["Quartz"] = fakeq
os.environ["HOME"] = home
macsys.subprocess = types.SimpleNamespace(run=lambda a, **k: (runs.append(a), types.SimpleNamespace(returncode=0))[1])
os.environ.pop("DEWIAR_APP_BUNDLE", None); fakeq.ok = False
ok(macsys.tcc_refresh() is False and not runs, "не из приложения (исходники) — не трогаем")
os.environ["DEWIAR_APP_BUNDLE"] = "/Applications/Dewiar.app"; fakeq.ok = True
ok(macsys.tcc_refresh() is False and not runs, "разрешение действует — не трогаем")
fakeq.ok = False
ok(macsys.tcc_refresh() is True and runs == [["tccutil", "reset", "ScreenCapture", "pro.dewiar.app"]], f"нет — сбросить только своё: {runs}")
ok(macsys.tcc_refresh() is False and len(runs) == 1, "второй раз в этом выпуске — нет (не стереть разрешение, данное уже сейчас)")
ok("«−»" in macsys.SCREEN_HELP and "после обновления" in macsys.SCREEN_HELP, "подсказка: включён, но не действует — «−», затем «+»")
mac_src = (ROOT / "ui/macui.py").read_text(encoding="utf-8")
ok("threading.Thread(target=_tcc_fresh" in mac_src, "проверка — при запуске окон")
# №1457: разрешение включили после запуска окон — у процесса «нет» до перезапуска, а screencapture (новый процесс) снимает:
# свежий процесс подтверждает — снимок отдаём и окно macOS «запрашивает разрешение» не дёргаем
asked = []
fakeq.CGRequestScreenCaptureAccess = lambda: asked.append(1)
fakeq.ok = False
def fake_run(a, **k):
    if a[0] == "screencapture":
        Path(a[-1]).write_bytes(b"PNGDATA")
    return types.SimpleNamespace(returncode=0, stdout="yes\n" if a[0] == sys.executable else "", stderr="")
macsys.subprocess = types.SimpleNamespace(run=fake_run)
macsys.windows_named = lambda: False
ok(macsys.screenshot() == b"PNGDATA" and not asked, "включили после запуска: свежий процесс видит окна — снимок есть, без окна «запрашивает разрешение»")
def fake_run_no(a, **k):
    if a[0] == "screencapture":
        Path(a[-1]).write_bytes(b"WALLPAPER")
    return types.SimpleNamespace(returncode=0, stdout="no\n" if a[0] == sys.executable else "", stderr="")
macsys.subprocess = types.SimpleNamespace(run=fake_run_no)
try:
    macsys.screenshot(); got = ""
except RuntimeError as e:
    got = str(e)
ok("Выйти" in got and asked == [1], "и правда нет — подсказка (перезапустить целиком) и окно macOS — один раз")
del sys.modules["Quartz"]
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
