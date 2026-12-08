"""Схема ответа (владелец 06.12: «сложные вопросы — там, где нужно пояснять логику, рисовать схемами… на Пульте при пошаговых
объяснениях… когда Пульт закрыт — на самой Лире вместо фото в момент объяснений… и на телефоне»). Схему находит программа
(ui/assets/ansmap.js): блок ```mermaid — как есть, шаги «1. 2. 3.» — поток, пункты «Термин — пояснение» — карта; обычный
ответ — без схемы. Пульт открыт — схема целиком на сцене (уходит с новым вопросом и по «×»), без обводок; в карточке
виджета и телефона шаги — узлами с линией прямо в ответе (владелец: «не обязательно в круге… более наглядно»), лицо говорит."""
import json, os, re, shutil, subprocess, sys, tempfile, urllib.parse
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []
SHOTS = os.environ.get("PULT_SHOTS")


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


STEPS = "Вот как устроен перевод денег:\n\n1. **Отправитель** — вводит сумму и номер получателя.\n2. Банк проверяет баланс и лимиты.\n" \
        "3. Платёжная система передаёт поручение банку получателя.\n4. Банк получателя зачисляет деньги.\n\nОбычно это занимает секунды."
POINTS = "Главное о сне:\n- **Режим** — ложиться в одно время.\n- **Свет** — вечером тусклый.\n- **Кофеин** — не позже 14:00.\n- **Экран** — убрать за час до сна."
MERM = "Схема:\n```mermaid\nflowchart LR\n  A[\"Идея\"] --> B[\"План\"] --> C[\"Дело\"]\n```\nВсё."
PLAIN = "Сегодня в Минске −3°, облачно, без осадков."
errs = []
with sync_playwright() as p:
    b = p.chromium.launch()
    # ---------- разбор ----------
    pg = b.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("about:blank"); pg.add_script_tag(path=str(ROOT / "ui/assets/ansmap.js"))
    R = pg.evaluate("(a) => a.map(([t, q]) => AnsMap.of(t, q))", [[STEPS, "как переводятся деньги"], [POINTS, "как лучше спать"], [MERM, ""], [PLAIN, "погода"],
                                                                  ["1. раз\n2. два", ""]])
    ok(R[0] and R[0]["kind"] == "steps" and R[0]["items"][0] == "Отправитель" and len(R[0]["items"]) == 4 and R[0]["src"].startswith("flowchart LR"),
       f"шаги «1. 2. 3. 4.» — поток; «Термин — пояснение» → термин: {R[0] and R[0]['items']}")
    ok(R[1] and R[1]["kind"] == "points" and R[1]["items"] == ["Режим", "Свет", "Кофеин", "Экран"] and R[1]["src"].startswith("mindmap"), f"пункты — карта разума: {R[1] and R[1]['items']}")
    ok(R[2] and R[2]["kind"] == "model" and "Идея" in R[2]["src"], "блок ```mermaid модели — как есть")
    ok(R[3] is None and R[4] is None, "обычный ответ и два шага — без схемы")
    pg.close()

    # ---------- Пульт ----------
    CORE = r"""(() => { const ready = () => { if (!window.core) return setTimeout(ready, 5);
        core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} }
        core.connected = true;
        core.call = async (c, a) => { if (c === "pad_tabs") return { tabs: [{ name: "Главное", mtime: 1 }], active: "Главное" };
          if (c === "pad_read") return { name: a.name, text: "", mtime: 1 }; if (c === "pult_data") return { notes: [], day: [] }; return {}; };
        setTimeout(() => core.emit("hello", { settings: { ui: { pult_seen: true }, features: {} } }), 250); };
      ready(); })();"""
    FAKE = """window.pywebview = { api: new Proxy({}, { get: (_, k) => (...a) => k === 'pad_size' ? Promise.resolve([840, 560]) : Promise.resolve(true) }) };"""
    URL = (ROOT / "ui/pad.html").as_uri() + "?skin=vision&cfg=" + urllib.parse.quote(json.dumps({"side": "left", "gap": 14, "clips": []}))
    pg = b.new_page(viewport={"width": 840, "height": 560}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda q: q.abort())
    pg.add_init_script(FAKE); pg.add_init_script(CORE)
    pg.goto(URL); pg.wait_for_timeout(1100)
    pg.evaluate("document.getElementById('pt-tab').click()"); pg.wait_for_timeout(500)
    pg.evaluate("(t) => { core.emit('heard', { text: 'как переводятся деньги между банками' }); core.emit('answer', { text: t, done: true }); }", STEPS)
    pg.wait_for_timeout(2500)
    r = pg.evaluate("""() => { const a = document.getElementById('pu-ans'); return { vis: !a.hidden, cls: document.getElementById('pult').classList.contains('explaining'),
      svg: !!a.querySelector(".dw-diagram svg, .am-steps li"), t: (a.querySelector('.am-t') || {}).innerText || '', sky: getComputedStyle(document.getElementById('pu-sky')).visibility }; }""")
    ok(r["vis"] and r["cls"] and r["svg"] and "переводятся деньги" in r["t"] and r["sky"] == "hidden", f"Пульт: схема целиком на сцене, циферблат уступил место ({r})")
    SHOTS and pg.screenshot(path=SHOTS + "/pult-ans.png")
    pg.evaluate("core.emit('heard', { text: 'а сколько это стоит' })"); pg.wait_for_timeout(300)
    ok(pg.evaluate("document.getElementById('pu-ans').hidden && !document.getElementById('pult').classList.contains('explaining')"), "новый вопрос — схема уходит")
    pg.evaluate("(t) => core.emit('answer', { text: t, done: true })", PLAIN); pg.wait_for_timeout(300)
    ok(pg.evaluate("document.getElementById('pu-ans').hidden"), "обычный ответ — без схемы")
    pg.evaluate("(t) => core.emit('answer', { text: t, done: true })", POINTS); pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('.pu-ans-x').click()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("document.getElementById('pu-ans').hidden"), "«×» закрывает схему")
    pg.close()

    # ---------- виджет ----------
    HCORE = r"""(() => { const ready = () => { if (!window.core) return setTimeout(ready, 5);
      core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; try { core.ws.close(); } catch (e) {} } core.connected = true;
      core.call = async () => ({}); setTimeout(() => { core.emit("hello", { settings: { ui: { skin: "neon" }, llm: { active: "m" }, features: {} }, status: {}, persona: "lira", personas: [{ id: "lira", name: "Лира" }], reminders: [], state: "idle" }); }, 150); }; ready(); })();"""
    LOOK = """() => ({ circle: document.getElementById('orb').classList.contains('mapping'), li: document.querySelectorAll('#bot .am-steps li').length,
      num: document.querySelectorAll('#bot .am-steps li > i')[2]?.innerText || '', term: (document.querySelector('#bot .am-steps b') || {}).innerText || '',
      text: document.getElementById('bot').innerText, paused: !!entity.paused })"""
    pg = b.new_page(viewport={"width": 300, "height": 560}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort()); pg.add_init_script(HCORE)
    pg.goto((ROOT / "ui/hud.html").as_uri() + "?port=1&mode=card"); pg.wait_for_timeout(1200)
    pg.evaluate("(t) => { core.emit('heard', { text: 'как переводятся деньги' }); showCap('как переводятся деньги', t); }", STEPS)
    pg.wait_for_timeout(800)
    r = pg.evaluate(LOOK)
    ok(r["li"] == 4 and r["num"] == "3" and r["term"] == "Отправитель" and "Вот как устроен" in r["text"] and "Обычно это занимает" in r["text"]
       and "1. **" not in r["text"] and not r["circle"], f"виджет: шаги в карточке — узлами, текст до и после на месте, лицо говорит ({r['text'][:70]!r})")
    pg.evaluate("() => { core.emit('state', { state: 'speaking' }); core.emit('saying', { text: 'Банк проверяет баланс и лимиты.' }); }"); pg.wait_for_timeout(500)
    cur = pg.evaluate("() => [...document.querySelectorAll('#bot .am-steps li')].map(x => x.classList.contains('cur') ? 'cur' : x.classList.contains('past') ? 'past' : '-')")
    ok(cur == ["past", "cur", "-", "-"], f"говорит второй шаг — он подсвечен, первый пройден, дальше тише: {cur}")
    SHOTS and pg.screenshot(path=SHOTS + "/hud-ans.png")
    pg.evaluate("(t) => showCap(null, t + ' ')", STEPS); pg.wait_for_timeout(200)
    ok(pg.evaluate("document.querySelectorAll('#bot .am-steps li.cur').length") == 1, "поток ответа перерисовал карточку — подсветка на месте")
    pg.evaluate("core.emit('state', { state: 'idle' })"); pg.wait_for_timeout(200)
    ok(pg.evaluate("document.querySelectorAll('#bot .am-steps li.cur').length") == 0, "договорила — подсветка снята")
    pg.evaluate("(t) => showCap('погода', t)", PLAIN); pg.wait_for_timeout(300)
    ok(pg.evaluate(LOOK)["li"] == 0, "обычный ответ — обычным текстом")
    pg.close()

    # ---------- телефон ----------
    www = Path(tempfile.mkdtemp()) / "www"
    shutil.copytree(ROOT / "android/assets/www", www)
    for f in ("entities.js", "taskorb.js", "ansmap.js", "rich.js", "i18n.data.js", "i18n.tx.js", "i18n.js"):
        shutil.copy(ROOT / "ui/assets" / f, www / f)
    shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
    (www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                    capture_output=True, text=True, check=True).stdout, encoding="utf-8")
    pg = b.new_page(viewport={"width": 400, "height": 820}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(900)
    pg.evaluate("(t) => { showYou('как переводятся деньги'); showBot(t); }", STEPS); pg.wait_for_timeout(600)
    r = pg.evaluate("() => ({ li: document.querySelectorAll('#bot .am-steps li').length, text: document.getElementById('bot').innerText })")
    ok(r["li"] == 4 and "Вот как устроен" in r["text"] and "Обычно это занимает" in r["text"], f"телефон: шаги в ответе — узлами, как в виджете ({r['li']})")
    SHOTS and pg.screenshot(path=SHOTS + "/phone-ans.png")
    pg.evaluate("(t) => showBot(t)", PLAIN); pg.wait_for_timeout(200)
    ok(pg.evaluate("document.querySelectorAll('#bot .am-steps li').length") == 0, "телефон: обычный ответ — обычным текстом")
    pg.close()
    b.close()
ok(not errs, f"без ошибок страницы: {errs[:2]}")
print("ИТОГ:", "провалов " + str(len(fails)) if fails else "всё прошло")
sys.exit(1 if fails else 0)
