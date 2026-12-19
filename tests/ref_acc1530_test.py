"""№1530 (19.12, Юрий, телефон 1.0.68: «не синхронизируются данные о рефералах», «куда-то исчез мой реферал»): на компьютере в
созвездии двое приглашённых, на телефоне — пусто. Телефон думал моделью по чужому ключу (не Dewiar): карточка «Пригласить
друга» показывалась только при мозге Dewiar, а /ref спрашивался ключом мозга. Приглашения — у человека: вход аккаунтом или
ключ Dewiar синхронизации (syncCred) → refCred/refReq. Студия: «Скопировать» без кода — не «undefined»."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


tmp = Path(tempfile.mkdtemp())
www = tmp / "www"
shutil.copytree(ROOT / "android/assets/www", www)
shutil.copy(ROOT / "ui/assets/entities.js", www / "entities.js")
for f in ("i18n.data.js", "i18n.tx.js", "i18n.js"):
    shutil.copy(ROOT / "ui/assets" / f, www / f)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 393, "height": 820}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://**", lambda r: r.abort())
        pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(900)
        r = pg.evaluate("""async () => { const sent = [];
            window.http = async (m, url, o) => { sent.push([m, url, (o.headers || {}).Authorization]); return { status: 200, body: JSON.stringify({ code: "AB12CD", link: "https://dewiar.pro/r/AB12CD", invited: [{ rid: "x" }, { rid: "y" }] }) }; };
            Object.assign(S.llm, { cloud: false, kind: "openai", base_url: "https://anymodel.org/v1", api_key: "sk-other", model: "cc/claude" });
            S.account = { token: "acc-token", login: "yuri" };
            const c = refCred(); const d = await refReq("GET", "/ref");
            return { token: c && c.token, auth: sent[0] && sent[0][2], url: sent[0] && sent[0][1], n: (d.invited || []).length }; }""")
        ok(r["token"] == "acc-token" and r["auth"] == "Bearer acc-token" and "?p=/ref" in (r["url"] or "") and r["n"] == 2,
           f"мозг по чужому ключу, вход аккаунтом — приглашения спрашиваются аккаунтом, а не ключом мозга: {r}")
        r2 = pg.evaluate("""() => { S.account = {}; S.sync = {}; return refCred(); }""")
        ok(r2 is None, "ни входа, ни ключа Dewiar — приглашений нет (понятная просьба войти, а не «undefined»)")
        ok(not errs, f"без ошибок страницы: {errs[:2]}")
        b.close()
finally:
    shutil.rmtree(tmp, ignore_errors=True)
src = (ROOT / "android/www-src/app/15-leisure-settings.js").read_text(encoding="utf-8")
ok('if (refCred()) h.push(`<div class="card refc" id="ref-card">' in src, "карточка «Пригласить друга» — при входе или ключе Dewiar, а не только при мозге Dewiar")
st = (ROOT / "ui/studio/refs.js").read_text(encoding="utf-8")
ok("if (!d || !d.link || !d.code) { toast(" in st, "студия: «Скопировать» без кода — понятная фраза, не «undefined»")
print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
