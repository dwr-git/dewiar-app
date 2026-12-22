"""22.12, пользователь: «как активировать режим суфлёр? Я не нашёл. А можно сверху студии на любой форме чтобы был поиск? Прям по
названию функции набрал, он нашёл, я перешёл… столько много возможностей, что теряешься». Поиск был, но только на «Главной», а
выключенное в «Возможностях» (у новых — «Суфлёр», «Рядом», «Встречи», «Семья», «Поручения», «Клиенты») не показывал. Теперь поле —
вверху меню в любом разделе, выключенное находится и включается одним нажатием; голосом — тоже по-разному сказанное."""
import json, os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails, errs = [], []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


GUIDE = json.loads((ROOT / "data/guide.json").read_text(encoding="utf-8")); GUIDE = GUIDE if isinstance(GUIDE, list) else GUIDE.get("sections") or GUIDE.get("items")
_pl = lambda i, n, t, w, on: dict(id=i, name=n, tagline=t, words=w, installed=on, icon="🎙", color="#888", category="Разное", description=t, version="1", author="", phrases=[],  # noqa: E731
                                  uses=[], settings=[], builtin=True, video="", links=[], ui={}, page=False, data=[], theme=False, made=False, jobs=[], skills=[], mcp=[], values={}, business=False, **{"try": ""})
PLUGS = [_pl("transcribe", "Диктофон", "Запись и расшифровка", ["диктофон", "расшифруй"], True), _pl("rates", "Курсы и цены", "Курс валют", ["курс доллара"], False)]
CORE = """(() => { window.calls = []; const S0 = { ui: {}, llm: {}, features: { meet: false, near: false, prompter: false, games: true, family: false, team: false, clients: false } };
  const mix = (a, b) => { for (const k in b) if (b[k] && typeof b[k] === "object" && !Array.isArray(b[k])) mix(a[k] = a[k] || {}, b[k]); else a[k] = b[k]; return a; };
  const ready = () => { if (!window.core) return setTimeout(ready, 5);
    core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} } core.connected = true;
    core.call = async (c, a) => { calls.push([c, a]); if (c === "settings_save") { mix(S0, a.patch); setTimeout(() => core.emit("settings", { settings: S0 }), 20); return S0; } if (c === "money_summary") return { by_currency: [], days: {}, by_day: {} }; if (c === "money_list") return []; if (c === "plugins") return { plugins: PLUGS }; if (c === "guide") return GUIDE; if (c === "calendar_month") return { days: {}, year: a.year, month: a.month, money: { by_currency: [] } }; return []; };
    const hello = () => { core.emit("hello", { settings: S0, status: { state: "idle" } }); if (!(typeof S !== "undefined" && S && S.features)) setTimeout(hello, 300); }; setTimeout(hello, 200); }; ready(); })();""".replace("GUIDE", json.dumps(GUIDE, ensure_ascii=False)).replace("PLUGS", json.dumps(PLUGS, ensure_ascii=False))
SHOT = os.environ.get("DEWIAR_SHOTS")
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1360, "height": 860}); pg.on("pageerror", lambda e: errs.append(str(e) + str(getattr(e, "stack", ""))[-300:]))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort()); pg.add_init_script("window.pywebview = { api: new Proxy({}, { get: () => () => Promise.resolve(true) }) };"); pg.add_init_script(CORE)
    pg.goto((ROOT / "ui/settings.html").as_uri() + "?port=1&skin=neusky"); pg.wait_for_function("typeof S !== 'undefined' && S && S.features", timeout=20000); pg.wait_for_timeout(500)
    rows = lambda: pg.evaluate("[...document.querySelectorAll('#fd-res .fd-row')].map(r => [r.querySelector('b').textContent, r.querySelector('small').textContent])")

    def find(q):
        pg.keyboard.press("Control+k"); pg.wait_for_timeout(80); pg.fill("#fd-q", q); pg.wait_for_timeout(250); return rows()
    for sec in ("notes", "calendar", "brain", "tasks"):
        pg.evaluate("s => document.querySelector(`nav button[data-p=${s}]`).click()", sec); pg.wait_for_timeout(120)
        if not pg.is_visible("#fd-q"):
            ok(False, f"поиск виден в разделе {sec}")
    ok(True, "поиск виден в любом разделе")
    for q in ("суфлёр", "суфлер", "телесуфлёр", "режим суфлер", "как активировать режим суфлёр?", "где включить суфлер", "суфле", "подсказки на встрече"):
        r = find(q); ok(r and r[0][0] == "Суфлёр" and "выключено — включить и открыть" in r[0][1], f"«{q}» — первым «Суфлёр», с честным «выключено»: {r[:2]}")
    if SHOT:
        pg.screenshot(path=str(Path(SHOT) / "find-features.png"))
    bx = pg.evaluate("(() => { const r = document.querySelector('#fd-res').getBoundingClientRect(); return [r.left >= 0, r.right <= innerWidth, r.top > 0, r.width > 300, document.elementFromPoint(r.left + 200, r.top + 30).closest('#fd-res') !== null]; })()")
    ok(all(bx), f"найденное — поверх страницы, целиком в окне: {bx}")
    find("суфлёр"); pg.keyboard.press("Enter"); pg.wait_for_timeout(700)
    ok(pg.evaluate("[document.querySelector('#p-prompter').classList.contains('cur'), document.querySelector('nav button[data-p=prompter]').offsetParent !== null]") == [True, True], "Enter — включён, раздел в меню и открыт")
    ok([c[1]["patch"]["features"] for c in pg.evaluate("calls") if c[0] == "settings_save" and "features" in c[1]["patch"]] == [{"prompter": True}], "включили только его")
    r = find("суфлёр"); ok(r and r[0][0] == "Суфлёр" and "выключено" not in r[0][1] and sum(x[0] == "Суфлёр" for x in r) == 1, f"включён — обычным разделом, одной строкой: {r[:2]}")
    for q, want in (("crm", "Клиенты"), ("сделки", "Клиенты"), ("поручения", "Поручения сотрудникам"), ("семейный бюджет", "Семья"), ("где близкие на карте", "Рядом")):
        r = find(q); ok(r and any(want == x[0] and "выключено" in x[1] for x in r[:3]), f"«{q}» — «{want}»: {[x[0] for x in r[:3]]}")
    find("рядом"); pg.evaluate("[...document.querySelectorAll('#fd-res .fd-row')].find(r => r.querySelector('b').textContent === 'Рядом').click()"); pg.wait_for_timeout(900)
    ok(pg.evaluate("[document.querySelector('#p-close').classList.contains('cur'), document.querySelector('#cl-tabs button[data-t=near]').classList.contains('on')]") == [True, True], "«Рядом» — включено и открыта нужная вкладка «Близких»")
    r = find("заметки"); pg.keyboard.press("Enter"); pg.wait_for_timeout(300); ok(pg.evaluate("document.querySelector('#p-notes').classList.contains('cur')"), "обычный раздел — как раньше")
    brain = lambda: (pg.evaluate("document.querySelector('nav button[data-p=brain]').click()"), pg.wait_for_timeout(150)); brain()     # в «Заметках» Ctrl+K — поиск заметки
    r = find("диктофон"); ok(r and r[0][0] == "Диктофон" and "плагин" not in r[0][1], f"«диктофон» — свой раздел первым, а не статья: {r[:2]}")
    pg.keyboard.press("Enter"); pg.wait_for_timeout(300); ok(pg.evaluate("[document.querySelector('#p-plg').classList.contains('cur'), PLP.cur]") == [True, "transcribe"], "и открывается")
    r = find("курс доллара"); ok(r and r[0][0] == "Курсы и цены" and "плагин — добавить?" in r[0][1], f"плагин, который не стоит, — с честным «добавить?»: {r[:2]}")
    r = find("потратил"); ok(r and r[0][0].startswith("Деньги"), f"«потратил» — «Деньги»: {r[:2]}")
    pg.keyboard.press("Enter"); pg.wait_for_timeout(700)
    ok(pg.evaluate("[document.querySelector('#p-calendar').classList.contains('cur'), document.querySelector('#cal-tabs [data-ct=money]').classList.contains('on')]") == [True, True], "и открыта вкладка «Деньги»")
    r = find("how to turn on prompter mode"); ok(isinstance(r, list) and pg.evaluate("FD.q") != "", "английский вопрос — ищется по слову, а не целиком")
    pg.keyboard.press("Control+k"); pg.wait_for_timeout(80); pg.fill("#fd-q", "заметки"); pg.keyboard.press("Enter"); pg.wait_for_timeout(400)
    ok(pg.evaluate("document.querySelector('#p-notes').classList.contains('cur')"), "Enter сразу за последней буквой — по набранному")
    brain(); find("почта"); pg.evaluate("document.querySelector('nav').scrollTop = 40"); pg.wait_for_timeout(100)
    ok(pg.evaluate("(() => { const a = document.querySelector('#fd-q').closest('.fd-box').getBoundingClientRect(), b = document.querySelector('#fd-res').getBoundingClientRect(); return Math.abs(b.top - a.bottom - 8) < 2; })()"), "меню прокрутили — список остаётся под полем")
    pg.keyboard.press("Escape"); pg.keyboard.press("Escape")
    pg.evaluate("navToggle(true)"); pg.keyboard.press("Escape"); pg.evaluate("document.querySelector('nav button[data-p=brain]').click()"); pg.keyboard.press("Control+k"); pg.wait_for_timeout(150)
    ok(pg.is_visible("#fd-q") and pg.evaluate("document.activeElement.id") == "fd-q", "меню спрятано — Ctrl+K вернёт его с курсором в поиске")
    ok(not errs, f"без ошибок JavaScript: {errs[:2]}")
    b.close()
sys.path.insert(0, str(ROOT / "core"))
import prompter  # noqa: E402
YES = ["Включи суфлёр", "Лира, активируй режим суфлёр", "активируй суфлера", "Открой режим суфлёра", "запусти телесуфлёр", "режим суфлёр", "пожалуйста, включи суфлёр", "можешь включить суфлёр", "хочу включить режим суфлер", "включить суфлёр", "включи-ка суфлёр", "лира включи суфлёр", "Лира, будь добра, открой суфлёр", "включи суфлёр, пожалуйста"]
NO = ["Как активировать режим суфлёр?", "Что такое суфлёр", "выключи суфлёр", "суфлёр в театре — кто это", "Напиши про суфлёра", "режим суфлёр выключи", "покажи суфлёрам дорогу", "включи суфлёр завтра в 9", "включи свет"]
ok(all(prompter.asked(x) for x in YES) and not any(prompter.asked(x) for x in NO), f"голосом — по-разному сказанное: {[x for x in YES if not prompter.asked(x)]} {[x for x in NO if prompter.asked(x)]}")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
