"""«Мозг» по порядку (владелец 12.12, 22:23–22:29: «в разделе мозг ничего не понятно вообще… чтобы и функции все были и
возможности не урезались… не вывалено всё сразу… по нажатию нужное открывалось… не сломай и не убери ничего нужного»).
Сверху — «Сейчас думает»: какой мозг, одна главная беда с кнопкой («Перейти на аккаунт», «Пополнить», «Подключить»),
«Проверить», «Сменить мозг». Способы подключения — под «Сменить мозг» (открыты сами, пока мозга нет); расход, лимиты и
запасной мозг, подключённые модели, тонкие настройки — свёрнуты. Проверка: каждое поле и кнопка прежнего раздела (1.1.82) —
на месте и открывается нажатием; беды — по порядку важности."""
import json, os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


# все поля и кнопки «Мозга» в 1.1.82 (до перестройки)
OLD_IDS = ["p-brain", "cloud-card", "cc-sub", "cc-pct", "cc-fill", "cc-turns", "cc-top", "cc-use", "cc-ref", "cc-pair", "cc-off", "cc-per", "cc-prev", "cc-prev-t", "cc-prev-go", "cc-co", "cc-co-t", "cc-co-go", "cc-join", "cc-join-code", "cc-join-go", "cc-join-res", "cc-new-open", "cc-pair-res", "cc-pay", "cc-ym", "cc-ym-sums", "cc-ym-own", "cc-ym-go", "cc-ym-note", "cc-cx", "cc-cx-seg", "cc-cx-qr", "cc-cx-addr", "cc-cx-addr-cp", "cc-cx-code", "cc-cx-code-cp", "cc-cx-warn", "cc-cx-rate", "cc-cx-open", "cc-cx-note", "cc-man", "cc-man-h", "cc-topup", "cp-amount", "cp-note", "cp-shot", "cp-shot-t", "cp-shot-s", "cp-img", "cp-file", "cp-send", "cp-res", "cp-list", "cc-usage", "cc-model-w", "cc-model", "cc-fb", "cc-lim", "cc-lim-d", "cc-lim-m", "cc-auto", "cc-auto-t", "cc-auto-on", "cc-auto-below", "cc-auto-amt", "cc-auto-cap", "cc-auto-st", "cc-auto-forget", "cc-stt-w", "cc-stt", "wz", "w-dwkey", "dk-have", "dk-have-go", "dk-join", "jn-name", "jn-contact", "jn-note", "jn-go", "jn-res", "dk-acc", "dk-or", "dk-key", "dk-go", "dk-url", "dk-res", "w-server", "sv-host", "sv-port", "sv-go", "sv-found", "sv-what", "sv-model", "sv-use", "sv-res", "w-local", "discover", "discres", "lc-how", "lc-steps", "w-cloud", "ck-prov", "ck-url-f", "ck-url", "ck-key", "ck-go", "ck-hint", "ck-px", "ck-pxbox", "ck-found", "ck-sel-f", "ck-model", "ck-own-f", "ck-model-own", "ck-use", "ck-res", "w-done", "w-toconnect", "profiles", "own-fb-w", "own-fb-res", "own-fb", "presets"]
OLD_KEYS = ["llm.think_auto", "llm.history_turns", "llm.history_reset_seconds"]
html = (ROOT / "ui/settings.html").read_text(encoding="utf-8")
sec = html[html.index('<section id="p-brain">'):html.index('<section id="p-ears">')]
now = set(re.findall(r'\bid="([^"]+)"', sec))
ok(not [i for i in OLD_IDS if i not in now], f"все {len(OLD_IDS)} полей и кнопок прежнего «Мозга» на месте: нет {[i for i in OLD_IDS if i not in now]}")
ok(all(f'data-k="{k}"' in sec for k in OLD_KEYS), "настройки размышлений и памяти разговора — на месте (проба «короткая инструкция» убрана в 1.2.15)")
ok(all(f'data-w="{w}"' in sec for w in ("dwkey", "local", "server", "cloud")), "четыре способа подключения — на месте")

import settings  # noqa: E402
D = json.loads(json.dumps(settings.DEFAULTS, default=str))
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    pg = b.new_page(viewport={"width": 1280, "height": 1000}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort())
    pg.add_init_script("window.pywebview = { api: new Proxy({}, { get: () => () => Promise.resolve(true) }) };")
    pg.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); pg.wait_for_timeout(900)
    pg.evaluate("""(d) => { S = d; S.llm = Object.assign({}, S.llm, { active: 'c1', profiles: { c1: { cloud: true, name: 'Dewiar', title: 'Gemini 2.5 Flash', api_key: 'dw-x' },
        l1: { name: 'LM Studio', base_url: 'http://localhost:1234/v1', model: 'qwen3-8b' } } });
      window.__CL = { connected: true, active: true, tail: '9m3s', percent: 100, turns: 900, balance: 3.2, limits: { day: 0, month: 5 } }; window.__used = [];
      core.call = (c, a) => { __used.push([c, a]); return c === 'llm_test' ? Promise.resolve(a.profile.cloud ? { ok: true, total_ms: 1340, model: 'x', reply: 'да' } : { ok: false, error: 'LM Studio не запущена' })
        : c === 'cloud_status' ? Promise.resolve(__CL) : c === 'cloud_connect' ? Promise.resolve(Object.assign(__CL = Object.assign({}, __CL, { account: true, tail: '' }))) : Promise.resolve({}); };
      DW.acc = { logged_in: true, login: 'misha' }; cloudFill(__CL);
      document.querySelector('nav button[data-p="brain"]').click(); renderProfiles(); }""", D)
    pg.wait_for_timeout(400)
    vis = lambda sel: pg.evaluate(f"(() => {{ const e = document.querySelector('{sel}'); return !!e && e.checkVisibility({{ contentVisibilityAuto: true, visibilityProperty: true }}) && !!(e.offsetWidth || e.offsetHeight); }})()")
    txt = lambda sel: pg.inner_text(sel)
    ok("Модели Dewiar" in txt("#bn-name") and "по ключу …9m3s" in txt("#bn-sub"), f"сверху — какой мозг думает сейчас: {txt('#bn-name')} / {txt('#bn-sub')}")
    ok(vis("#bn-warn") and "по ключу …9m3s" in txt("#bn-warn-t") and txt("#bn-fix") == "Перейти на аккаунт",
       "вошли аккаунтом, а модели по ключу (№1459) — одна строка и кнопка «Перейти на аккаунт»")
    ok(not vis("#br-change") and vis("#bn-change"), "мозг есть — способы подключения свёрнуты под «Сменить мозг»")
    ok(not vis("#cc-fb") and not vis("#profiles") and not vis('#br-more .switch'), "расход и запасной мозг, модели, тонкие настройки — свёрнуты")
    ok(vis("#cc-top") and vis("#cc-pct"), "баланс и «Пополнить» — на виду")
    ok(vis("#bn-keep"), "рядом — «Оставить ключ» (свой купленный ключ — не напоминать)")
    pg.click("#bn-fix"); pg.wait_for_timeout(300)
    ok(["cloud_connect", {"use": "account"}] in pg.evaluate("__used") and not vis("#bn-warn") and "по аккаунту" in txt("#bn-sub"),
       f"«Перейти на аккаунт» — модели по аккаунту, строка беды ушла: {txt('#bn-sub')}")
    pg.evaluate("() => { window.__CL = { connected: true, active: true, tail: '9m3s', percent: 90, turns: 900 }; DW.cloud = __CL; S.cloud = Object.assign({}, S.cloud, { keep_key: true }); brNow(); }")
    pg.wait_for_timeout(200)
    ok(not vis("#bn-warn"), "«Оставить ключ» нажато — строка больше не напоминает")
    pg.evaluate("() => { window.__CL = Object.assign({}, __CL, { account: true, tail: '' }); DW.cloud = __CL; brNow(); }")
    pg.click("#bn-change"); pg.wait_for_timeout(200)
    ok(vis("#br-change") and vis('#wz [data-w="dwkey"]') and txt("#bn-change") == "Свернуть", "«Сменить мозг» — четыре способа на виду")
    pg.click('#wz [data-w="cloud"]'); pg.wait_for_timeout(200)
    ok(vis("#ck-key") and vis("#ck-prov"), "способ «Ключ сервиса» — его поля открываются нажатием")
    pg.click("#bn-change"); pg.wait_for_timeout(200)
    ok(not vis("#br-change") and not pg.evaluate("!!document.querySelector('.wtile.cur')"), "«Свернуть» — способы убраны")
    pg.evaluate("() => { const t = document.querySelector('#wz [data-w=\"dwkey\"]'); t.click(); }"); pg.wait_for_timeout(200)
    ok(vis("#br-change") and vis("#dk-key"), "нажатие плитки из другого раздела («Компания», ссылка «подключить мозг») само открывает способы")
    for sel in ("#cc-more", "#br-models", "#br-more"):
        pg.evaluate(f"document.querySelector('{sel}').open = true")
    pg.wait_for_timeout(200)
    ok(vis("#cc-fb") and vis("#cc-lim-d") and vis("#profiles") and vis('#br-more .switch') and vis('[data-k="llm.history_turns"]'),
       "раскрыли — запасной мозг, лимиты, модели и тонкие настройки на месте")
    ok(txt("#br-models-n") == "· 2", "сколько моделей подключено — видно на свёрнутом")
    # своя модель не отвечает — «Проверить» говорит это сверху
    pg.evaluate("() => { S.llm.active = 'l1'; renderProfiles(); }"); pg.wait_for_timeout(200)
    pg.click("#bn-test"); pg.wait_for_timeout(300)
    ok("LM Studio" in txt("#bn-name") and vis("#bn-warn") and "не ответила" in txt("#bn-warn-t") and txt("#bn-fix") == "Сменить мозг",
       f"своя модель не ответила на «Проверить» — так и сказано, с «Сменить мозг»: {txt('#bn-warn-t')}")
    # №1649: у говорящего персонажа свой мозг — «Сейчас думает» он, а не общий
    pg.evaluate("""() => { active = 'lira'; personas = [{ id: 'lira', name: 'Лира' }, { id: 'patrik', name: 'Патрик' }]; BN.test = null;
      S.llm.active = 'l1'; S.llm.persona = { lira: 'c1' }; S.llm.persona_model = {}; brNow(); }"""); pg.wait_for_timeout(200)
    ok("Модели Dewiar" in txt("#bn-name") and vis("#bn-own") and "«Лира»" in txt("#bn-own-t") and "Общий — LM Studio" in txt("#bn-own-t"),
       f"№1649: мозг Лиры — сверху, об общем — строкой: {txt('#bn-name')} / {txt('#bn-own-t')}")
    pg.evaluate("() => { __used.length = 0; }"); pg.click("#bn-test"); pg.wait_for_timeout(300)
    ok([u[1]["profile"].get("cloud") for u in pg.evaluate("__used") if u[0] == "llm_test"] == [True], "«Проверить» проверяет тот же мозг, что показан")
    pg.evaluate("() => { active = 'patrik'; brNow(); }")
    ok("LM Studio" in txt("#bn-name") and not vis("#bn-own"), "говорит Патрик без своего мозга — общий, лишней строки нет")
    pg.evaluate("() => { S.llm.persona = { patrik: 'l1' }; S.llm.persona_model = { patrik: 'gemma-3' }; brNow(); }")
    ok("gemma-3" in txt("#bn-name") and "gemma-3" in txt("#bn-sub") and vis("#bn-own"), f"своя модель того же сервера — в названии: {txt('#bn-name')}")
    pg.evaluate("() => { S.llm.persona = { lira: 'нет-такого' }; S.llm.persona_model = {}; active = 'lira'; brNow(); }")
    ok("LM Studio" in txt("#bn-name") and not vis("#bn-own"), "выбранный мозг удалили — общий, как в ядре")
    pg.evaluate("() => { S.llm.persona = {}; }")
    # кончились талеры
    pg.evaluate("() => { S.llm.active = 'c1'; renderProfiles(); window.__CL = Object.assign({}, __CL, { empty: true, percent: 0 }); cloudFill(__CL); brNow(); }"); pg.wait_for_timeout(200)
    ok(vis("#bn-warn") and "закончились" in txt("#bn-warn-t") and txt("#bn-fix") == "Пополнить", "талеры кончились — «Пополнить» сверху")
    pg.click("#bn-fix"); pg.wait_for_timeout(300)
    ok(vis("#cc-pay"), "«Пополнить» открывает способы оплаты")
    # мозга нет — способы открыты сами
    pg.evaluate("() => { S.llm.active = ''; S.llm.profiles = {}; renderProfiles(); window.__CL = { connected: false }; cloudFill(__CL); brNow(); }"); pg.wait_for_timeout(200)
    ok(txt("#bn-name") == "Не подключён" and vis("#br-change") and not vis("#bn-change") and not vis("#bn-test"), "мозга нет — способы открыты сами, «Сменить» и «Проверить» не нужны")
    ok(not errs, f"без ошибок на странице: {errs[:2]}")
    b.close()

print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
