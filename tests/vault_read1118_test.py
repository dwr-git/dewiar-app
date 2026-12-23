"""Сейф → секретная страница для чтения (18.11, владелец: «красивее отображать как страничку, а не сырые данные»; на его
снимке открытая страница показывала ключ подписи целиком). Общий ui/assets/secretpage.js — студия и телефон:
- разбор: заголовки, список, ряды «подпись: значение», блок JSON; секреты (пароль, код, ключ API, «sk» в JSON) — точками,
  а имена файлов, адреса, отпечатки и инструкции с пробелами — видны;
- студия: страница открывается для чтения — значения секретов нет на экране, пока не нажать; нажали — видно; «Скопировать»
  у ряда — через окно со стиранием из буфера; ссылка — во внешнем браузере; «Изменить» → текст, «Отмена» — назад к
  чтению без правок, «Сохранить» — снова чтение;
- телефон: «Показать» у страницы — тот же вид, секреты точками.
DEWIAR_SHOTS=<папка> — снимки vault-read.png, vault-read-dark.png, vault-read-phone.png."""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


SK = "QW9hN2tYUzF3cGx6R0hNZ0VWYk5kU3J5c2xQWnFMa3g5UzJ1"
API = "sk-ws-H.QZtq7Pz2Wg.MEQCIVTXau-y8utkwaJUjl9YLoRJl89E8nRJZ"
TEXT = f"""# Серверы
Сервер с картой: ssh user@10.0.0.5 -p 1666
Пароль: Kx9!vQ2#mZ
Код домофона: 4711
Нужен токен: аватар → Edit profile → Access Tokens
Ключ API: {API}
Сайт: https://gitlab.example.dev/

Заметки:
- вход через VPN
- Логин: isaev

файл net-key-ABCD1234EF56AB78.json с содержимым (открытая часть ABCD-1234):
{{
    "what": "Ключ подписи сети",
    "sk": "{SK}",
    "fp": "ABCD-1234-EF56-AB78"
}}"""
SECRETS = ["Kx9!vQ2#mZ", "4711", API, SK]
SHOT = os.environ.get("DEWIAR_SHOTS")

# ---------- разбор ----------
js = f"""const SP = require({json.dumps(str(ROOT / "ui/assets/secretpage.js"))});
const r = SP.render({json.dumps(TEXT)});
const names = ["dewiar-lira-net-key-589C9457323BDF0C.json", "/var/www/dwr/abc123def456ghi789", "gitlab.ntechnology.dev", "10.0.0.5:1666",
  "Kx9vQ2mZ8pL3nR7tW1yBq", "gh" + "p_Z8xY2wV4uT6sR8qP0oN1mL3kJ5iH7gF9eD"];
console.log(JSON.stringify({{ html: r.html, secrets: r.secrets, look: names.map(SP.looksSecret) }}));"""
R = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
html = R["html"]
ok(all(s not in html for s in SECRETS), "в разметке страницы нет ни одного секрета — только точки")
ok(all(s in R["secrets"] for s in SECRETS), "секреты — отдельно, для «Показать» и «Скопировать»")
ok("<h4 class=\"sp-h\">Серверы</h4>" in html and "sp-h sub\">Заметки" in html and "<ul class=\"sp-ul\">" in html, "заголовки и список узнаются")
ok(html.count("class=\"sp-kv\"") == 7 and html.count("class=\"sp-kvs\"") == 1 and "sp-code" in html, f"ряды «подпись: значение» и блок JSON: {html.count('class=\"sp-kv\"')}")
ok("net-key-ABCD1234EF56AB78.json" in html and "ABCD-1234-EF56-AB78" in html and "аватар → Edit profile" in html and "ssh user@10.0.0.5" in html,
   "имена файлов, отпечаток, инструкции и команды — видны")
ok(R["look"] == [False, False, False, False, True, True], f"«случайная» строка — секрет, имена и адреса — нет: {R['look']}")

# ---------- столбцы (23.12, владелец: «красиво выставляю отступы… после сохранения — каша») ----------
# люди и пароли выдуманы
STAFF = [("Цветков Олег Иванович", "cvetkov@site.example", "Ab3dEfgh9KlM"), ("Лис Анна Петровна", "lis@site.example", "xY7zQw2eRt5U"),
         ("Преображенская Наталья Андреевна", "n.preobr@site.example", "Qq1Ww2Ee3Rr4"), ("Ким Пётр Олегович", "kim@site.example", "Zz9Xx8Cc7Vv6")]
COLS = "\n".join(f"{a:<35}{b_:<26}{c}" for a, b_, c in STAFF)
CASES = {
    "own": COLS,                                                                     # ровно по пробелам
    "crooked": "\n".join("   ".join(r) for r in STAFF),                             # разделено пробелами, но не выровнено
    "tabs": "\n".join("\t".join(r) for r in STAFF),                                 # вставлено из таблицы
    "hole": COLS.replace("lis@site.example", " " * 16),                              # пустая клетка посередине
    "xls": "Имя\tПочта\tПароль\nОлег\to@b.example\tqwe123\nАнна\t\tzxc456",         # с заголовком, пустая клетка, простые пароли
    "one": "Логин: isaev    Пароль: Kx9vQ2",                                         # две пары в одной строке
    "kv": "Логин:    isaev\nПароль:   Kx9vQ2",                                       # выровненные «подпись: значение» — ряды, как были
    "prose": "Первая фраза.  Вторая фраза.\nЕщё одна.  И ещё одна.",                 # двойной пробел после точки — не столбцы
    "indent": "Дома\n    в шкафу, вторая полка\n    в папке",                        # отступы — как написаны
    "parts": "Артикул   Штук\nболт   12\nгайка   40",                               # не секреты — видны
}
# ревью 1.2.18: секрет, который раньше прятал ряд, столбцы не открывают; данные — не шапка; названия с номером — не пароли
SEED = "abandon ability able about above absent"
CASES.update({
    "colon": "Логин     : isaev\nПароль    : Kx9vQ2", "eq": "login    = isaev\npassword = Kx9vQ2", "dash": "Логин    — isaev\nПароль   — Kx9vQ2",
    "tabcolon": "Логин\t: isaev\nПароль\t: Kx9vQ2", "nbsp": "Логин\u00a0\u00a0: isaev\r\nПароль\u00a0\u00a0: Kx9vQ2",
    "dbl": "Логин  от почты: isaev\nПароль  от почты: Kx9vQ2",
    "seed": f"Кошелёк     : MetaMask\nSeed-фраза  : {SEED}", "seed1": f"Seed-фраза: {SEED}   Сеть: ETH", "seedcol": f"Кошелёк\tSeed-фраза\nMeta\t{SEED}",
    "ruledkv": "Логин: isaev   Пароль: Kx9vQ2\n--------\nЛогин: petrov   Пароль: Zz9Xx8",
    "digits": "№1\tЛогин\tПароль\n1\ta\tKx9vQ2", "colhead": "Логин:\tПароль:\nisaev\tKx9vQ2", "first": "Пароль\tЛогин\nKx9vQ2\tisaev",
})
HEX = ["9f8e7d6c5b4a39281706f5e4d3c2b1a0", "a1b2c3d4e5f60718293a4b5c6d7e8f90"]
CASES.update({"hexrows": f"Ключ карт   {HEX[0]}   прод\nКлюч погоды   {HEX[1]}   тест", "hextab": f"Token\t{HEX[0]}\tдома\nПочта\ta@b.example\tстарая",
              "beside": f"Токен: {HEX[0]}   Логин: petrov", "beside2": "Пароль: Kx9vQ2   Логин: petrov"})
OPEN = {"codes": "Секретарь   Ольга   кабинет 5\nБухгалтер   Инна   кабинет 7", "keys": "Ключи   у мамы\nPassport   в сейфе\nФразовый словарь   том 1",
        "phones": "Олег   GalaxyS23Ultra\nАнна   iPhone15ProMax\nКим   RedmiNote12", "things": "прихожая   ключ от дачи\nсарай   лопата", "models": "Олег   Galaxy-S23\nАнна   MacBook-M3\nКим   iPhone15Pro",
        "hosts": "Server-01   10.0.0.1\nServer-02   10.0.0.2", "casual": "Позвонить в  банк про карту\nСпросить у Анны про  лимит",
        "ruled": "Олег Иванов   o@b.example   да\n--------\nАнна   a@b.example   нет"}
CASES.update(OPEN)
js = f"""const SP = require({json.dumps(str(ROOT / "ui/assets/secretpage.js"))}); const C = {json.dumps(CASES)};
console.log(JSON.stringify(Object.fromEntries(Object.entries(C).map(([k, v]) => [k, SP.render(v)]))));"""
C = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
size = lambda k: (C[k]["html"].count("<tr>"), C[k]["html"].count("<td") + C[k]["html"].count("<th>"))
PW = [r[2] for r in STAFF]
for k in ("own", "crooked", "tabs", "hole"):
    ok(size(k) == (4, 12) and C[k]["secrets"] == PW and not any(x in C[k]["html"] for x in PW), f"столбцы «{k}» — таблица 4×3, пароли точками: {size(k)}")
ok("<td></td>" in C["hole"]["html"], "пустая клетка остаётся на своём месте")
ok(size("xls") == (3, 9) and "<th>Пароль</th>" in C["xls"]["html"] and C["xls"]["secrets"] == ["qwe123", "zxc456"], f"с заголовком «Пароль» — скрыт весь столбец: {size('xls')}")
ok(C["one"]["secrets"] == ["Kx9vQ2"] and "Kx9vQ2" not in C["one"]["html"], "«Логин: …    Пароль: …» в одной строке — пароль скрыт")
ok("sp-tab" not in C["kv"]["html"] and C["kv"]["html"].count('class="sp-kv"') == 2 and "Kx9vQ2" not in C["kv"]["html"], "«Подпись:   значение» — ряды, как раньше")
ok(not any("sp-tab" in C[k]["html"] for k in ("prose", "indent")) and "<br>    в шкафу" in C["indent"]["html"], "обычный текст — не таблица, отступы сохранены")
ok(size("parts") == (3, 6) and not C["parts"]["secrets"], "обычные столбцы — без точек")

for k in ("colon", "eq", "dash", "tabcolon", "nbsp", "dbl", "seed", "seed1", "seedcol", "ruledkv", "digits", "colhead", "first"):
    h = C[k]["html"]
    ok(not any(x in h for x in ("Kx9vQ2", "Zz9Xx8", "abandon", "ability")) and C[k]["secrets"], f"«{k}» — секрет закрыт точками")
for k in ("hexrows", "hextab", "beside", "beside2"):      # ревью, второй проход: секрет не попадает и в невидимые подписи (data-l, aria-label)
    ok(not any(x in C[k]["html"] for x in HEX + ["Kx9vQ2"]) and "<th" not in C[k]["html"], f"«{k}» — секрета нет нигде в разметке, строка с данными — не шапка")
ok("petrov" in C["beside"]["html"] and "petrov" in C["beside2"]["html"], "логин рядом с паролем — виден")
ok("isaev" in C["first"]["html"] and "<th>Логин</th>" in C["first"]["html"], "«Пароль, Логин» — закрыт столбец паролей, а не логинов")
ok(not any(C[k]["secrets"] for k in OPEN), f"вещи, модели, серверы, люди — без точек: {[k for k in OPEN if C[k]['secrets']]}")
ok("sp-tab" not in C["casual"]["html"], "случайный двойной пробел — не столбцы")
ok("<th" not in C["ruled"]["html"] and C["ruled"]["html"].count("<tr>") == 2, "черта под данными — первая строка не шапка")
SLOW = {"casual": "\n".join("слово " * (i % 7 + 1) + " ещё  слова" for i in range(3000))[:50000], "short": "а  б\nвв г\nд  ее  ж\n" * 3500, "spaces": " " * 49990 + "x",
        "tabs": ("а \t" * 40 + "\n") * 400}
js = f"""const SP = require({json.dumps(str(ROOT / "ui/assets/secretpage.js"))}); const C = JSON.parse(require("fs").readFileSync(0, "utf8"));
console.log(JSON.stringify(Object.entries(C).map(([k, v]) => {{ const t = Date.now(); SP.render(v.slice(0, 50000)); return [k, Date.now() - t]; }})));"""
T = json.loads(subprocess.run(["node", "-e", js], input=json.dumps(SLOW), capture_output=True, text=True, check=True, timeout=120).stdout)
ok(all(t < 1500 for _, t in T), f"страница в 50 тысяч знаков открывается сразу, мс: {T}")

# ---------- студия ----------
FAKE = ("window.pywebview = { api: new Proxy({}, { get: (_, k) => k === 'clip_secret' ? ((t, s) => { (window.clips = window.clips || []).push([t, s]); return Promise.resolve(true); })"
        " : k === 'open_url' ? ((u) => { (window.opened = window.opened || []).push(u); return Promise.resolve(true); }) : (...a) => Promise.resolve(true) }) };")
CORE = r"""
(() => { window.calls = []; window.V = [{ id: "p1", name: "Серверы", kind: "page", value: %s }];
  const pub = () => V.map(x => { const o = Object.assign({}, x); o.lines = x.value.split("\n").filter(l => l.trim()).length; delete o.value; return o; });
  const ready = () => { if (!window.core) return setTimeout(ready, 5);
    core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} }
    core.call = async (c, a) => { calls.push([c, a]);
      if (c === "vault_list") return { items: pub() };
      if (c === "vault_reveal") return { value: (V.find(x => x.id === a.id) || {}).value || "" };
      if (c === "vault_put") { const x = V.find(i => i.id === a.id); Object.assign(x, a); const o = Object.assign({}, x); delete o.value; return { item: o, items: pub() }; }
      return {}; };
    setTimeout(() => core.emit("hello", {}), 200); };
  ready(); })();
""" % json.dumps(TEXT)
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    pg = b.new_page(viewport={"width": 1400, "height": 1100}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort())
    pg.add_init_script(FAKE); pg.add_init_script(CORE)
    pg.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('nav button[data-p=\"vault\"]').click()"); pg.wait_for_timeout(500)
    pg.click(".vl-item[data-id='p1'] .vl-name"); pg.wait_for_timeout(300)
    seen = pg.inner_text("#vl-view")
    ok(pg.is_visible("#vl-view") and pg.is_hidden("#vl-ptext") and all(s not in seen for s in SECRETS), "открыта для чтения — секретов на экране нет")
    ok(pg.text_content("#vl-form-h").startswith("Серверы") and "Секретная страница · 16 строк" in pg.text_content("#vl-form-h"), f"заголовок — имя страницы: {pg.text_content('#vl-form-h')}")
    if SHOT:
        Path(SHOT).mkdir(parents=True, exist_ok=True); pg.locator("#vl-form").screenshot(path=str(Path(SHOT) / "vault-read.png"))
    dots = pg.locator("#vl-view .sp-kv:has-text('Ключ API') .sp-dots")
    dots.click(); pg.wait_for_timeout(100)
    ok(API in pg.inner_text("#vl-view") and SK not in pg.inner_text("#vl-view"), "нажали на точки — виден только этот секрет")
    dots.click(); pg.wait_for_timeout(100)
    ok(API not in pg.inner_text("#vl-view"), "ещё раз — снова точки")
    pg.hover("#vl-view .sp-kv:has-text('Пароль')"); pg.click("#vl-view .sp-kv:has-text('Пароль') .sp-ib"); pg.wait_for_timeout(150)
    ok(pg.evaluate("window.clips && window.clips.pop()") == ["Kx9!vQ2#mZ", 30], "«Скопировать» у пароля — через окно, со стиранием через 30 с")
    pg.click("#vl-view .sp-code .sp-ib"); pg.wait_for_timeout(150)
    ok(SK in pg.evaluate("window.clips.pop()[0]"), "блок JSON копируется целиком")
    pg.click("#vl-view .sp-a"); pg.wait_for_timeout(100)
    ok((pg.evaluate("window.opened") or [None])[-1] == "https://gitlab.example.dev/", f"ссылка — во внешнем браузере: {pg.evaluate('window.opened')}")
    pg.click("#vl-pedit"); pg.wait_for_timeout(150)
    ok(pg.is_visible("#vl-ptext") and pg.input_value("#vl-ptext") == TEXT and pg.text_content("#vl-cancel") == "Отмена", "«Изменить» — текст страницы")
    pg.fill("#vl-ptext", TEXT + "\nлишнее"); pg.dispatch_event("#vl-ptext", "input"); pg.click("#vl-cancel"); pg.wait_for_timeout(200)
    ok(pg.locator(".dwq button.yes").count() == 1, "«Отмена» с правками — сначала вопрос")
    pg.click(".dwq button.yes"); pg.wait_for_timeout(200)
    ok(pg.is_visible("#vl-view") and "лишнее" not in pg.inner_text("#vl-view") and pg.input_value("#vl-ptext") == TEXT and pg.is_visible("#vl-form"),
       "«Отмена» — назад к чтению, правки отброшены, страница открыта")
    pg.click("#vl-pedit"); pg.fill("#vl-ptext", TEXT + "\nНовая строка: тут"); pg.dispatch_event("#vl-ptext", "input"); pg.click("#vl-save"); pg.wait_for_timeout(300)
    ok(pg.is_visible("#vl-view") and "Новая строка" in pg.inner_text("#vl-view") and pg.evaluate("V[0].value").endswith("тут"), "«Сохранить» — снова чтение, с правкой")
    pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
    ok(pg.is_hidden("#vl-form") and pg.input_value("#vl-ptext") == "", "Esc при чтении — страница закрыта, текста в поле нет")
    pg.evaluate("() => studioSkin('brand')"); pg.wait_for_timeout(150)
    pg.click(".vl-item[data-id='p1'] .vl-name"); pg.wait_for_timeout(300)
    if SHOT:
        pg.locator("#vl-form").screenshot(path=str(Path(SHOT) / "vault-read-dark.png"))
    pg.set_viewport_size({"width": 720, "height": 900}); pg.wait_for_timeout(200)
    ok(pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), "узкое окно — без прокрутки вбок")

    pg.set_viewport_size({"width": 1400, "height": 1100}); pg.evaluate("() => studioSkin('neu')"); pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
    pg.evaluate("(t) => { V[0].value = t; }", COLS); pg.click(".vl-item[data-id='p1'] .vl-name"); pg.wait_for_timeout(400)
    xs = pg.evaluate("[...document.querySelectorAll('#vl-view .sp-tab tr')].map(r => [...r.children].map(c => Math.round(c.getBoundingClientRect().left)))")
    ok(len(xs) == 4 and all(x == xs[0] for x in xs), f"столбцы на экране — ровно друг под другом: {xs[:2]}")
    w0 = pg.evaluate("document.querySelector('#vl-view .sp-tab').offsetWidth")
    pg.locator("#vl-view .sp-tab .sp-dots").nth(1).click(); pg.wait_for_timeout(100)
    ok(PW[1] in pg.inner_text("#vl-view") and PW[0] not in pg.inner_text("#vl-view"), "нажали на точки в строке — виден только её пароль")
    ok(abs(pg.evaluate("document.querySelector('#vl-view .sp-tab').offsetWidth") - w0) <= 2, "показали пароль — таблица не дёрнулась")
    if SHOT:
        pg.locator("#vl-form").screenshot(path=str(Path(SHOT) / "vault-cols.png"))
    pg.click("#vl-pedit"); pg.wait_for_timeout(150)
    ok(pg.input_value("#vl-ptext") == COLS, "«Изменить» — тот же текст, до пробела")

    # ---------- телефон ----------
    www = Path(tempfile.mkdtemp()) / "www"
    subprocess.run(["bash", str(ROOT / "android/tools/www_assemble.sh"), str(www)], check=True, capture_output=True)
    ph = b.new_page(viewport={"width": 393, "height": 852}); ph.on("pageerror", lambda e: errs.append(str(e)))
    ph.goto((www / "index.html").as_uri()); ph.wait_for_timeout(1000)
    ph.evaluate("""(t) => { SF.list = [{ id: "p1", name: "Серверы", kind: "page", value: t }]; SF.cur = "p1"; openSafe(); SF.k = {}; SF.view = "card";
        sfCard(document.getElementById("safe-body")); }""", TEXT); ph.wait_for_timeout(200)
    ok("Скрыт" in ph.inner_text("#sf-pv"), "телефон: страница скрыта, пока не «Показать»")
    ph.click("#sf-show"); ph.wait_for_timeout(150)
    t = ph.inner_text("#sf-pv")
    ok(ph.locator("#sf-pv .sp-kv").count() == 7 and "Серверы" in t and all(s not in t for s in SECRETS), "телефон: «Показать» — страница как документ, секреты точками")
    ph.evaluate("window._copies = []; Dewiar.copy = (x) => { window._copies.push(x); return true; }; 0")
    ph.click("#sf-pv .sp-kv:has-text('Код домофона') .sp-ib"); ph.wait_for_timeout(100)
    ok(ph.evaluate("window._copies[0]") == "4711", "телефон: «Скопировать» у ряда")
    ok(ph.evaluate("document.documentElement.scrollWidth <= innerWidth"), "телефон: без прокрутки вбок")
    if SHOT:
        ph.screenshot(path=str(Path(SHOT) / "vault-read-phone.png"), full_page=True)
    ph.evaluate("""(t) => { SF.list[0].value = t; SF.k = {}; SF.view = "card"; sfCard(document.getElementById("safe-body")); }""", COLS); ph.wait_for_timeout(200)
    ph.click("#sf-show"); ph.wait_for_timeout(200)
    ok(ph.locator("#sf-pv .sp-tab tr").count() == 4 and not any(x in ph.inner_text("#sf-pv") for x in PW) and ph.evaluate("document.documentElement.scrollWidth <= innerWidth"),
       "телефон: столбцы — по человеку, пароли точками, без прокрутки вбок")
    ph.evaluate("""(t) => { SF.list[0].value = t; SF.k = {}; SF.view = "card"; sfCard(document.getElementById("safe-body")); }""", "Сервер   Порт   Пароль\nпочта   993   Kx9vQ2"); ph.wait_for_timeout(200)
    if ph.locator("#sf-pv .sp-tab").count() == 0:
        ph.click("#sf-show"); ph.wait_for_timeout(200)
    ok(ph.evaluate("[...document.querySelectorAll('#sf-pv .sp-tab td[data-l]')].map(d => getComputedStyle(d, '::before').content)") == ['"Сервер: "', '"Порт: "', '"Пароль: "'],
       "телефон: шапка таблицы — подписью у каждого значения")
    ph.evaluate("""(t) => { SF.list[0].value = t; SF.k = {}; SF.view = "card"; sfCard(document.getElementById("safe-body")); }""", COLS); ph.wait_for_timeout(200)
    if ph.locator("#sf-pv .sp-tab").count() == 0:
        ph.click("#sf-show"); ph.wait_for_timeout(200)
    ok(ph.evaluate("[...document.querySelectorAll('#sf-pv .sp-tab td')].every(d => getComputedStyle(d).borderTopWidth === '0px')"), "телефон: черта — только между людьми")
    if SHOT:
        ph.evaluate("document.querySelectorAll('.toast, #toast').forEach(e => e.remove())"); ph.screenshot(path=str(Path(SHOT) / "vault-cols-phone.png"))
    b.close()
ok(not errs, f"без ошибок на странице: {errs[:3]}")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
