"""№1369 (07.12, телефон 1.0.27, OnePlus): «Вместо того чтобы добавлять в задачи, Лира добавляет в заметки дела» —
«Запиши на 12:00 спустить яблоки в подвал» и «Запиши в задачи, что в 12:00 яблоки в подвал» уходили в заметки без модели,
«Добавь задачу на 13:30 вытащить шланг из канашки» — модели, и она дело не ставила. Дело со временем — напоминание сразу,
без модели; без времени, «в заметки», «в список покупок» — как раньше. На компьютере — то же (answer_rules.APPT_RX)."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails, errs = [], []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


sys.path.insert(0, str(ROOT / "core"))
from answer_rules import APPT_RX, APPT_TIME_RX  # noqa: E402
from when import parse as parse_when  # noqa: E402
for text, what in (("Запиши на 12:00 спустить яблоки в подвал", "Спустить яблоки в подвал"), ("Запиши в задачи что в 12:00 яблоки в подвал", "Яблоки в подвал"),
                   ("Добавь задачу на 13:30 вытащить шланг из канашки", "Вытащить шланг из канашки"), ("Лира, добавь дело на завтра в 9 позвонить Ане", "Позвонить Ане")):
    m = APPT_RX.match(text); r = m and APPT_TIME_RX.search(m.group("rest")) and parse_when("напомни " + m.group("rest"))
    ok(bool(r) and r["text"] == what, f"компьютер: «{text}» — дело со временем: {r and (r['at'], r['text'])}")
ok(not APPT_RX.match("запиши купить молоко") and not APPT_RX.match("Запиши в заметки встреча в 12:00 перенесена"), "компьютер: без времени и «в заметки» — заметка")
tmp = Path(tempfile.mkdtemp()); www = tmp / "www"
shutil.copytree(ROOT / "android/assets/www", www)
for x in ("entities.js", "rich.js"):
    shutil.copy(ROOT / "ui/assets" / x, www / x)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 400, "height": 820}, timezone_id="Europe/Moscow")
    ctx.add_init_script("Date.now = (() => { const o = Date.now, s = new Date(2026, 11, 7, 9, 11).getTime() - o(); return () => o() + s; })();"
                        "{ const D0 = Date; window.Date = class extends D0 { constructor(...a) { if (!a.length) super(D0.now()); else super(...a); } static now() { return D0.now(); } }; }")
    pg = ctx.new_page(); pg.on("pageerror", lambda x: errs.append(str(x)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(900)

    def run(text):
        r = pg.evaluate("""async (t) => { const n0 = notes().length, a0 = JSON.parse(D.alarms()).length;
            const r = await quick(t); const al = JSON.parse(D.alarms());
            return { say: r && r.say || "", notes: notes().length - n0, alarms: al.length - a0, last: al.length > a0 ? al[al.length - 1] : null }; }""", text)
        if r["last"]:
            r["hm"] = pg.evaluate("(at) => { const d = new Date(at); return [d.getDate(), d.getHours(), d.getMinutes()]; }", r["last"]["at"])
        return r

    for text, hm, what in (("Запиши на 12:00 спустить яблоки в подвал", [7, 12, 0], "Спустить яблоки в подвал"),
                           ("Запиши в задачи что в 12:00 яблоки в подвал", [7, 12, 0], "Яблоки в подвал"),
                           ("Добавь задачу на 13:30 вытащить шланг из канашки", [7, 13, 30], "Вытащить шланг из канашки"),
                           ("Лира, добавь дело на завтра в 9 позвонить Ане", [8, 9, 0], "Позвонить ане")):
        r = run(text)
        ok(r["alarms"] == 1 and r["notes"] == 0 and r.get("hm") == hm and r["last"]["title"].lower() == what.lower() and "Напомню" in r["say"],
           f"«{text}» — напоминание {hm}, не заметка: {r.get('hm')} {r['last'] and r['last']['title']!r} {r['say']!r}")
    r = run("Добавь на 13:30 задание")
    ok(r["alarms"] == 0 and r["notes"] == 0 and not r["say"], f"«добавь на 13:30 задание» — о чём? решает модель: {r['say']!r}")
    r = run("Запиши купить молоко")
    ok(r["notes"] == 1 and r["alarms"] == 0, "«запиши купить молоко» — по-прежнему заметка")
    r = run("Запиши в заметки встреча в 12:00 перенесена")
    ok(r["notes"] == 1 and r["alarms"] == 0, "«запиши в заметки … в 12:00 …» — заметка, раз сказали «в заметки»")
    r = run("Добавь в список покупок хлеб")
    ok(r["alarms"] == 0 and "список" in r["say"].lower() or "«Список покупок»" in r["say"], f"список покупок — как раньше: {r['say']!r}")
    ok(not errs, f"без ошибок на странице: {errs[:2]}")
    b.close()
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
