"""№1573 (24.12, 1.2.19): «Радар»: две новости с одного источника, в одно время, с одной сутью, но разные хештеги. Одно событие —
одна карточка, в конце — кто ещё о нём пишет. Класс: тот же источник и разные, другими словами, продолжение; а сводки за разные
дни, разные числа и разные события одной темы не склеиваются. «Не то» — про всё событие."""
import json, os, sys, tempfile, time, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp()); os.environ.update(DEWIAR_STATE_DIR=str(tmp / "st"), DEWIAR_CONFIG_DIR=str(tmp / "cf"))
sys.path.insert(0, str(ROOT / "core"))
import engine_insight as EI, insight as I  # noqa: E402,E401
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


now = time.time(); N = [0]


def it(title, summ, src="ИА", h=1.0, sig=5, tags=()):
    N[0] += 1
    return {"id": f"x{N[0]}", "src": "s1", "src_name": src, "kind": "rss", "title": title, "url": f"https://e.x/{N[0]}", "ts": int(now - h * 3600), "seen": int(now),
            "text": "", "a": {"signal": sig, "summary": summ, "why": "", "type": "incident", "tags": list(tags), "entities": []}}


T = "Два человека погибли при взрыве газа в частном доме в Нижнем Тагиле"
a = it(T, "При взрыве газа в частном доме в Нижнем Тагиле погибли два человека. Других деталей в тексте не приведено.", "metholi", 2, 5, ["частный дом"])
b = it(T, "При взрыве газа в частном доме в Нижнем Тагиле погибли два человека. Сообщается о самом факте ЧП и жертвах.", "metholi", 2, 4, ["взрыв газа"])
c = it("Взрыв газа в частном доме Нижнего Тагила: погибли двое", "Взрыв газа произошёл в частном доме в Нижнем Тагиле, погибли два человека, работают экстренные службы.", "E1.ru", 1)
SAME = [(a, b, "тот же источник, тот же заголовок, другие теги"), (a, c, "другой источник, другими словами")]
DIFF = [(it("Курс доллара на сегодня", "Доллар подорожал до 91 рубля, евро почти не изменился за день.", h=1), it("Курс доллара на сегодня", "Доллар подешевел до 90 рублей, евро подрос вслед за нефтью.", h=25), "сводки за разные дни"),
        (it("ПВО уничтожила 100 беспилотников за ночь", "Силы ПВО уничтожили за ночь сто беспилотников над регионами.", h=1), it("ПВО уничтожила 57 беспилотников за ночь", "Силы ПВО уничтожили за ночь беспилотники над регионами.", h=9), "разные числа"),
        (a, it("Пожар в частном доме в Нижнем Тагиле потушили за час", "Пожарные потушили возгорание на улице Ленина, пострадавших нет, причина — проводка.", h=3), "разные события в одном городе"),
        (it("Погода в Екатеринбурге", "Днём снег и минус восемь, ветер северный.", h=1), it("Дороги Екатеринбурга", "На ремонт магистралей выделят миллиард рублей.", h=2), "короткие заголовки")]
G = "Компания сообщила об этом в понедельник, аналитики ждали таких новостей на рынке ещё с прошлой недели."
for u, v in (("Акции Газпрома выросли на Московской бирже", "Акции Газпрома упали на Московской бирже"), ("Курс доллара вырос на Московской бирже", "Курс евро вырос на Московской бирже"),
             ("Взрыв газа в жилом доме в Уфе: есть пострадавшие", "Взрыв газа в жилом доме в Омске: есть пострадавшие"),
             ("Google представила новую модель искусственного интеллекта", "Anthropic представила новую модель искусственного интеллекта"),
             ("Министр транспорта назначен президентом", "Министр транспорта уволен президентом"),
             ("ПВО сбила 100 беспилотников над регионами", "ПВО сбила беспилотники над регионами")):
    DIFF.append((it(u, G, h=1), it(v, G, h=9), f"один шаблон, разное: «{u[:40]}» / «{v[:40]}»"))      # проверяющий 24.12
for x, y, m in SAME:
    ok(I.same_event(x, y) and I.same_event(y, x), f"одно событие: {m}")
for x, y, m in DIFF:
    ok(not I.same_event(x, y), f"разные новости: {m}")
r = I.same_events([a, b, c, DIFF[2][1]])
ok([x["id"] for x in r] == [c["id"], DIFF[2][1]["id"]] and {s["id"] for s in r[0]["also"]} == {a["id"], b["id"]}, "осталась самая свежая, у неё — остальные источники")
ok("also" not in a and "also" not in c, "сами материалы не тронуты")
strong, weak = it(T, a["a"]["summary"], "ТАСС", 5, sig=9), it(T, a["a"]["summary"], "пересказ", 1, sig=4)
r = I.same_events([weak, strong]); ok([x["id"] for x in r] == [strong["id"]] and r[0]["also"][0]["src"] == "пересказ", "на карточке — сильный материал, а не свежий слабый пересказ")
r = I.same_events([dict(weak, watch=True), strong]); ok([x["id"] for x in r] == [weak["id"]], "отмеченный ☆ не прячется")
r = I.same_events([dict(weak, fb=-1), strong]); ok(len(r) == 2 and not any(x.get("also") for x in r), "«Не то» не забирает к себе другие материалы")
t0 = time.time(); big = [it(f"Новость {i} про завод номер {i} и город {i % 40}", f"Суть новости {i}: завод {i} выпустил изделие {i * 7} для города {i % 40}", h=i % 300 / 10) for i in range(300)]
I.same_events(big); ok(time.time() - t0 < 2.5, f"300 материалов — быстро: {time.time() - t0:.2f} с")


class S:
    d = {"insight": {"mission": "Нижний Тагил"}, "ui": {"lang": "ru"}}
    def get(self, a, k=None): v = self.d.get(a); return v if k is None else (v or {}).get(k)
    def update(self, p): [self.d.setdefault(k, {}).update(v) for k, v in p.items()]
    def active_llm(self): return {}
eng = types.SimpleNamespace(s=S(), emit=lambda *a, **k: None, push=lambda *a, **k: None)
eng.insight = EI.Radar(eng, tmp / "s"); eng.insight.st.add_sources("https://vc.ru/ai"); eng.insight.st.save("items", [a, b, c, DIFF[2][1]])
f = EI.command(eng, "insight_feed", {})
ok(len(f["items"]) == 2 and len(f["items"][0]["also"]) == 2, f"лента: {[(x['title'][:30], len(x['also'])) for x in f['items']]}")
ok(len(eng.insight.events(30)) == 2 and len(eng.insight.analyzed(30)) == 4, "бриф и «Пульт» — по событиям, счёт материалов прежний")
from playwright.sync_api import sync_playwright  # noqa: E402
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page(viewport={"width": 1100, "height": 800}); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("**/*", lambda q: q.abort() if q.request.url.startswith("http") else q.continue_())
    pg.add_init_script("window.pywebview = { api: new Proxy({}, { get: () => () => Promise.resolve(true) }) };")
    pg.add_init_script("""(() => { const R = %s; window.__m = []; const ready = () => { if (!window.core) return setTimeout(ready, 5); core.retry = () => {}; core.connect = () => {};
      if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} } core.connected = true;
      core.call = async (c, a) => { if (c === 'insight_mark') __m.push(a); return c in R ? R[c] : null; }; }; ready(); })();""" % json.dumps({"insight_feed": f, "insight_pulse": EI.command(eng, "insight_pulse", {})}, ensure_ascii=False))
    pg.goto((ROOT / "ui/settings.html").as_uri() + "?port=1&lang=ru"); pg.wait_for_timeout(900)
    pg.evaluate("document.querySelector('nav button[data-p=insight]').click()"); pg.wait_for_timeout(500)
    pg.evaluate("document.querySelector('#rd-tabs button[data-t=feed]').click()"); pg.wait_for_timeout(600)
    tx = pg.inner_text("#rd-fl"); ok(tx.count("Нижнего Тагила: погибли двое") == 1 and "Ещё об этом: metholi" in tx, f"карточка одна, источники названы: {tx[:260]!r}")
    pg.locator("#rd-fl .rd-item [data-fb='-1']").first.click(); pg.wait_for_timeout(200); m = pg.evaluate("__m")
    ok(m and m[0]["fb"] == -1 and len(m[0]["also"]) == 2, "«Не то» — про всё событие")
    if os.environ.get("SHOT"):
        pg.locator("#rd-fl").screenshot(path=os.environ["SHOT"])
    ok(not [e for e in errs if "insight" in e], f"без ошибок: {errs[:2]}"); br.close()
EI.command(eng, "insight_mark", {"id": c["id"], "fb": -1, "also": [a["id"], b["id"]]})
ok([x["id"] for x in eng.insight.analyzed(30)] == [DIFF[2][1]["id"]], "повтор вместо карточки не всплывает")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}"); sys.exit(1 if fails else 0)
