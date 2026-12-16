"""«Консультант по ссылке» (1.1.94; владелец 15.12 — человек спрашивал «можно ли выслать ссылку на настроенную
Лиру-продажника?», а «Чат для сайта» не находили):
1) раздел называется «Консультант по ссылке» — в меню, на странице, в руководстве и в подсказке «?»;
2) виден и без включённых «Клиентов»: заявки — списком в самом разделе (из карточек клиентов — не только за сеанс),
   «Клиенты» — предложением; включены — у заявки «Открыть»;
3) ссылка первой — с QR-кодом и «Сохранить QR-код», код для сайта — вторым, свёрнут;
4) Лира отвечает на «можно дать ссылку на тебя другим?» по руководству — КЛАСС вопросов, а не одна фраза; шаблоны «вопрос
   о приложении» — одни на компьютере и телефоне (data/app_ask.json), и телефон прикладывает руководство так же осторожно."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


# ---------- 4. класс вопросов «дать ссылку на тебя» — руководство к вопросу ----------
import guide  # noqa: E402

SHARE = ["Можно дать ссылку на тебя другим?",
         "можно ли выслать ссылку на настроенную Лиру-продажника?",
         "Слушай, а можно дать ссылку на тебя другим людям? Чтобы они тоже с тобой поговорили",
         "Как поделиться тобой с клиентами?",
         "как скинуть ссылку на тебя подруге?",
         "Как дать клиентам поговорить с тобой?",
         "Хочу, чтобы у меня на сайте был консультант, отвечал людям и собирал заявки. Так можно?"]
for q in SHARE:
    a = guide.attach(q, "pc")
    ok("Консультант по ссылке" in a, f"«{q}» — руководство «Консультант по ссылке»")
for q in ["как отправить маме сообщение", "скинь ссылку на погоду", "дай ссылку на рецепт борща", "Есть у тебя любимая книга?",
          "можно тебя попросить включить музыку", "Как дела?"]:
    ok("Консультант по ссылке" not in guide.attach(q, "pc"), f"«{q}» — не про консультанта")

# ревью 1.1.94: обычные житейские «как …» — не вопрос о приложении (руководство к ним не прикладываем) — класс
EVERYDAY = ["как поделиться пиццей с сыном", "как выслать резюме на сайте hh", "как отправить заявку на визу",
            "как получить загранпаспорт ребёнку", "как найти потерянный телефон", "как дать понять сыну, что я его люблю",
            "как дать ребёнку лекарство", "как дать денег сыну в долг", "как скинуть вес к лету", "как отправить посылку в Минск",
            "как поделиться радостью с мамой", "скинь мне рецепт борща", "отправь Пете письмо"]
for q in EVERYDAY:
    ok(not guide.attach(q, "pc"), f"«{q}» — житейское, руководство не прикладываем")
# одни шаблоны на компьютере и телефоне — и одинаково понимаются (JS без просмотра назад)
aa = json.loads((ROOT / "data/app_ask.json").read_text(encoding="utf-8"))
ok("(?<" not in aa["q"] and "(?<" not in aa["about"], "шаблоны без просмотра назад — телефон их тоже понимает")
phrases = SHARE + ["как отправить маме сообщение", "Есть у тебя видеоуроки?", "как пригласить маму", "Как сварить борщ?",
                   "А можно показать тебя друзьям?", "как давать задания сотрудникам через Телеграм?"]
js = ("const d = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8')); const Q = new RegExp(d.q, 'i'), A = new RegExp(d.about, 'i');"
      "const l = JSON.parse(process.argv[2]); console.log(JSON.stringify(l.map(q => Q.test(q) && A.test(q))));")
r = subprocess.run(["node", "-e", js, str(ROOT / "data/app_ask.json"), json.dumps(phrases)], capture_output=True, text=True)
phone = json.loads(r.stdout or "[]")
pc = [guide.app_ask(q) for q in phrases]
ok(phone == pc, f"«вопрос о приложении» — телефон и компьютер решают одинаково: {phone} / {pc}")
ok(all(pc[:len(SHARE)]), "весь класс «дать ссылку на тебя» — вопрос о приложении")

app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok("DEWIAR_APP_ASK" in app and "const APP_Q = /" not in app, "телефон берёт шаблоны из data/app_ask.json, своей копии нет")
ok("appAsk(text) && guideSure(text).length" in app and "function guideSure(" in app,
   "телефон прикладывает руководство, только если слово вопроса — в ключевых словах раздела (как компьютер)")
# guideSure на деле: тот же код, что в app.js, на настоящем руководстве
src19 = (ROOT / "android/www-src/app/19-close.js").read_text(encoding="utf-8")
part = src19[src19.index("const G_STOP"):src19.index("\n}\n", src19.index("function guideSure(")) + 3]
js2 = ("const window = { DEWIAR_GUIDE: JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8')) };\n" + part
       + "\nconsole.log(JSON.stringify(JSON.parse(process.argv[2]).map(q => (guideSure(q)[0] || {}).id || '')));")
r2 = subprocess.run(["node", "-e", js2, str(ROOT / "data/guide.json"), json.dumps(["Можно дать ссылку на тебя другим?", "Есть у тебя любимая книга?"])],
                    capture_output=True, text=True)
r3 = subprocess.run(["node", "-e", ("const window = { DEWIAR_GUIDE: JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8')) };\n" + part
                     + "\nconst d = JSON.parse(require('fs').readFileSync(process.argv[3], 'utf8')); const Q = new RegExp(d.q, 'i'), A = new RegExp(d.about, 'i');"
                     + "\nconsole.log(JSON.stringify(JSON.parse(process.argv[2]).filter(q => Q.test(q) && A.test(q) && guideSure(q).length)));"),
                     str(ROOT / "data/guide.json"), json.dumps(EVERYDAY), str(ROOT / "data/app_ask.json")], capture_output=True, text=True)
ok((r3.stdout or "").strip() == "[]", f"телефон: житейские «как …» руководство не цепляют: {r3.stdout.strip() or r3.stderr[-200:]}")
ok("(appAsk(ask) && guideSure(ask).length)" in app, "телефон переспрашивает «загляни в руководство» только при уверенном разделе")
ok('typeof s === "string" && s ? new RegExp(s, "i") : /(?!x)x/' in app, "нет шаблонов — «вопрос о приложении» не совпадает ни с чем (а не со всем)")
ok((r2.stdout or "").strip() == '["sitechat",""]', f"телефон: guideSure находит консультанта и не цепляется к «любимой книге»: {r2.stdout.strip() or r2.stderr[-200:]}")
asm = (ROOT / "android/tools/www_assemble.sh").read_text(encoding="utf-8")
ok("data/app_ask.json" in asm and "DEWIAR_APP_ASK" in asm, "сборка телефона и веб-версии кладёт шаблоны в guide.js")
# сам guide.js — как в сборке: руководство и шаблоны
line = next(l for l in asm.splitlines() if "DEWIAR_APP_ASK" in l and "python3" in l)
code = re.search(r"python3 -c '(.+)' \\$", line).group(1)
out = subprocess.run([sys.executable, "-c", code, str(ROOT / "data/guide.json"), str(ROOT / "data/app_ask.json")], capture_output=True, text=True).stdout
ok(out.startswith("window.DEWIAR_GUIDE = [") and "window.DEWIAR_APP_ASK = {" in out, "guide.js собирается: руководство и шаблоны")

# руководство — новое имя; старое — подсказкой «раньше назывался»
gd = {s["id"]: s for s in json.loads((ROOT / "data/guide.json").read_text(encoding="utf-8"))}
sc = gd["sitechat"]
ok(sc["title"].startswith("«Консультант по ссылке»") and any("QR" in h for h in sc["how"]) and any("Чат для сайта" in t for t in sc["tips"]),
   "руководство: «Консультант по ссылке», QR-код, «раньше назывался «Чат для сайта»»")
ok(not any(w in {"тебя", "тобой", "тебе"} for k in sc["keywords"] for w in k.split()),
   "в ключевых словах нет «тебя/тобой» — иначе «Есть у тебя любимая книга?» находила бы консультанта")
old = [s["id"] for s in gd.values() if s["id"] != "sitechat" and "«Чат" in json.dumps(s, ensure_ascii=False) and "для сайта»" in json.dumps(s, ensure_ascii=False)]
ok(not old, f"старое имя в руководстве не осталось: {old}")

# ---------- 2. заявки — из карточек «Клиентов», не за сеанс ----------
import sitechat  # noqa: E402

clients = SimpleNamespace(st={"clients": {
    "c1": {"name": "Анна", "log": [{"ts": 100, "t": "Заявка с сайта (12.12 10:00): +7 900 111-22-33 — хочет доставку\nПосетитель: привет"}]},
    "c2": {"name": "Борис", "log": [{"ts": 300, "t": "Заявка из Telegram (13.12 11:00): @boris"}, {"ts": 50, "t": "Позвонить в пятницу"}]},
    "c3": {"name": "Вера", "log": [{"ts": 200, "t": "Заявка через консультанта · tea.dewiar.pro (12.12 12:00): vera@mail.ru"}]},
    "c4": {"name": "Глеб", "log": [{"ts": 400, "t": "Договорились о встрече"}]},
    "c5": {"name": "Дина", "log": [{"ts": 500, "t": "Заявка с сайта tea.dewiar.pro (14.12 09:00): +7 911 000-00-00"}]},
    "c6": {"name": "Ева", "log": [{"ts": 450, "t": "Заявка через консультанта (14.12 08:00): eva@mail.ru"}, {"ts": 1, "t": None}]}}})
host = SimpleNamespace(clients=clients)
fake = SimpleNamespace(host=host, recent=[], LEAD_RX=sitechat.SiteChat.LEAD_RX)
lst, total = sitechat.SiteChat.leads(fake)
ok(total == 4 and [x["name"] for x in lst] == ["Ева", "Борис", "Вера", "Анна"], f"заявки консультанта — из карточек, новые сверху: {[x['name'] for x in lst]}")
ok("Дина" not in [x["name"] for x in lst], "заявка с формы «Сайтов» — не консультанта, в список не попадает")
ok([x["contact"] for x in lst] == ["eva@mail.ru", "@boris", "vera@mail.ru", "+7 900 111-22-33"] and lst[1]["via"] == "tg" and lst[2]["via"] == "site",
   "контакт — без пометки и разговора; Telegram отмечен")
ls, ts = sitechat.SiteChat.leads(fake, site="tea")
ok(ts == 1 and ls[0]["name"] == "Вера", f"у своего консультанта сайта — только его заявки: {[x['name'] for x in ls]}")
lst2, t2 = sitechat.SiteChat.leads(SimpleNamespace(host=SimpleNamespace(), recent=[{"ts": 1, "name": "X", "contact": "x", "cid": "c"}], LEAD_RX=sitechat.SiteChat.LEAD_RX))
ok(t2 == 1 and lst2[0]["name"] == "X", "нет «Клиентов» в ядре — заявки за сеанс, как раньше")
src = (ROOT / "core/sitechat.py").read_text(encoding="utf-8")
take = src[src.index("def take("):src.index("def poll(")]
ok('"Заявка из Telegram" if lead.get("via") == "tg" else f"Заявка через консультанта{where}"' in take and 'f"{head} ({when}): {contact}"' in take
   and 'where = f" · {lead[\'site\']}.dewiar.pro"' in take,
   "запись заявки в карточке — того вида, что читает leads()")

# ---------- 1–3. студия ----------
html = (ROOT / "ui/settings.html").read_text(encoding="utf-8")
nav = re.search(r'<button data-p="sitechat"[^>]*>[^<]*</button>', html).group(0)
ok(">Консультант по ссылке<" in nav and " hidden" not in nav, "в меню — «Консультант по ссылке», виден всегда")
ok("Чат для сайта" not in html, "старого имени в студии нет")
ok("sitechat" not in (ROOT / "ui/studio/brain.js").read_text(encoding="utf-8").split("function featuresApply")[1].split("\n}")[0].replace("«Консультант по ссылке»", ""),
   "«Возможности» больше не прячут раздел вместе с «Клиентами»")
ok('p === "sitechat"' not in (ROOT / "ui/studio/show.js").read_text(encoding="utf-8"), "«Что показывать» не считает раздел выключенным без «Клиентов»")

FAKE_CORE = """(() => {
  window.calls = [];
  const base = { persona: "", title: "Чайный двор", greeting: "", brief: "", kb: "", folders: false, ask_contact: true, per_ip: 40, per_day: 500, on: true, kb_chars: 0,
    remote: { id: "abc123def0", link: "https://dewiar.pro/dwrapp/sitechat.php?id=abc123def0", embed: '<script src="https://dewiar.pro/dwrapp/sitechat.js" data-id="abc123def0" async></script>', today: 3, total: 41 },
    error: "", recent: window.LEADS || [], leads_total: (window.LEADS || []).length, signed: true };
  const ready = () => { if (!window.core) return setTimeout(ready, 5);
    core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} }
    core.call = async (c, a) => { calls.push([c, a]);
      if (c === "sitechat_get" || c === "sitechat_save") return Object.assign({}, base, { recent: window.LEADS || [], leads_total: (window.LEADS || []).length });
      return {}; };
    setTimeout(() => core.emit("hello", {}), 200); };
  ready(); })();"""

SHOTS = os.environ.get("DEWIAR_SHOTS")
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None
if sync_playwright:
    with sync_playwright() as p:
        b = p.chromium.launch(); errors = []
        st = b.new_page(viewport={"width": 1360, "height": 1000}, device_scale_factor=2 if SHOTS else 1); st.on("pageerror", lambda e: errors.append(str(e)))
        st.route(re.compile(r"^https?://"), lambda r: r.abort())
        st.add_init_script(FAKE_CORE)
        st.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); st.wait_for_timeout(1500)
        st.evaluate("""() => { personas = [{ id: "lira", name: "Лира", color: "#5aa9e6", character: "тёплая", knowledge: [], avatar_url: "../data/avatars/lira.webp" }];
            if (!S) S = {}; S.persona = "lira"; S.features = { clients: false }; featuresApply();
            window.save = async (patch) => { calls.push(["save", patch]); S.features = Object.assign({}, S.features, patch.features || {}); }; }""")
        ok(st.locator('nav button[data-p="sitechat"]').is_visible(), "«Клиенты» выключены — «Консультант по ссылке» всё равно в меню")
        st.evaluate("document.querySelector('nav button[data-p=\"sitechat\"]').click()"); st.wait_for_timeout(700)
        h1 = st.inner_text("#p-sitechat h1"); ok(h1.startswith("Консультант по ссылке"), f"заголовок раздела: {h1!r}")
        ok(st.locator("#sc-live").is_visible() and st.locator("#sc-qr svg").count() == 1, "опубликован — ссылка с QR-кодом")
        ok(st.evaluate("(() => { const l = document.querySelector('#sc-link').getBoundingClientRect(), c = document.querySelector('#sc-code-w').getBoundingClientRect(); return l.top < c.top; })()")
           and not st.evaluate("document.querySelector('#sc-code-w').open"), "ссылка — первой, код для сайта — ниже и свёрнут")
        ok("Заявок пока нет" in st.inner_text("#sc-leads") and st.locator("#sc-cl").is_hidden(), "заявок нет — так и сказано, без предложения «Клиентов»")
        st.evaluate("""() => { window.LEADS = [{ ts: 1765800000, name: "Анна", contact: "+7 900 111-22-33", cid: "c1", via: "site" }, { ts: 1765700000, name: "Борис", contact: "@boris", cid: "c2", via: "tg" }]; loadSitechat(); }""")
        st.wait_for_timeout(500)
        lt = st.inner_text("#sc-leads")
        ok("Анна" in lt and "Борис" in lt and "Telegram" in lt and st.locator("#sc-leads [data-cpv]").count() == 2 and st.locator("#sc-leads [data-cl]").count() == 0,
           f"заявки списком здесь; без «Клиентов» — «Копировать контакт»: {lt[:120]!r}")
        ok("2" in st.inner_text("#sc-stats") and st.locator("#sc-cl").is_visible(), "счётчик заявок и предложение включить «Клиенты»")
        if SHOTS:
            st.locator("#sc-live").scroll_into_view_if_needed(); st.wait_for_timeout(200)
            st.screenshot(path=str(Path(SHOTS) / "consult-link.png"), full_page=False)
            st.locator("#sc-live").screenshot(path=str(Path(SHOTS) / "consult-live.png"))
            st.locator("#sc-prev").screenshot(path=str(Path(SHOTS) / "consult-prev.png"))
        st.click("#sc-cl-on"); st.wait_for_timeout(500)
        sv = [a for c, a in st.evaluate("calls") if c == "save"]
        ok(sv and sv[-1].get("features", {}).get("clients") is True, f"«Включить «Клиенты»» — включает: {sv[-1:]}")
        ok(st.locator("#sc-leads [data-cl]").count() == 2 and st.locator("#sc-cl").is_hidden(), "теперь у заявок — «Открыть» в «Клиентах»")
        st.evaluate("document.querySelector('#sc-code-w summary').click()"); st.wait_for_timeout(200)
        ok(st.locator("#sc-code").is_visible() and "sitechat.js" in st.input_value("#sc-code"), "«На свой сайт — кнопка в углу» раскрывается — код на месте")
        ok(not errors, f"без ошибок страницы: {errors[:2]}")
        b.close()

print("\nИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
