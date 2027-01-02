"""Радар в «Образах»: у технологичных новостей разные картинки, по смыслу (02.01.2027, владелец: «почти для всех технологичных новостей выбирается одна и та же иконка»).
Тема новости → несколько образов, показанные только что не повторяются. И беда узнаётся с начала слова: «software», «хранение», «двойной» — не «война» и не «ранен»."""
import os, re, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


OWN = ["👇 В США предложили обязать GitHub и Hugging Face собирать персональные данные пользователей из Китая", "Сбер представил GreenVLA 2.0 — новое поколение физического ИИ",
       "🚨 Anthropic признала, что скрытый сбор данных о пользователях Claude проводился и на смартфонах.", "🌟 Alibaba выпустила Qwen-Image-3.5 -, способную редактировать изображение более 100 раз подряд без потери качества"]
FEED = OWN + ["OpenAI представила новую модель GPT", "Google обновила Gemini", "DeepSeek выпустил новую версию языковой модели", "ИИ-агенты научились покупать билеты", "Mistral открыла код новой модели",
              "Nvidia показала новый чип для ИИ", "xAI получила новый раунд инвестиций", "ElevenLabs: ИИ-голос не отличить от живого", "Claude обошёл всех в бенчмарке по программированию", "Apple готовит новую нейросеть"]
WANT = [{"padlock", "eye", "shield", "key"}, {"robot", "hand", "gear"}, {"padlock", "eye", "shield", "key"}, {"easel", "camera", "paintbrush"}]
CALM = ["Microsoft software получил обновление", "Сохранение файлов в Windows стало быстрее", "Apple выпустила двойной адаптер для iPhone", "Google перенесла дедлайн: new deadline for Android apps", "Умеренный рост продаж смартфонов", "Xiaomi: awards за дизайн"]
SAD = ["В аварии погибли двое", "Взрыв на заводе: есть раненые", "Война продолжается", "Two killed in car crash", "Автоавария на трассе"]
OTHER = {"Сборная выиграла матч": "stadium", "Нефть подешевела": "oil_barrel", "В порту разгрузили первое судно": "container_ship", "Банки снизили ставки по вкладам": "bank", "В музее открылась выставка": "theater_masks"}
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    tmp = ROOT / "ui/assets"; pg.goto((tmp / "holo.js").as_uri())
    pg.set_content("<body></body>")
    for f in ("holo/morph-core.js", "holo/lib.js", "holo/figs.js", "holo.js"):
        pg.add_script_tag(content=(tmp / f).read_text(encoding="utf-8"))
    pg.evaluate("Holo.ready()")
    run = lambda L: pg.evaluate("""L => { const out = []; for (const t of L) { const s = Holo._news(t, out.slice(-8))[0]; out.push(s ? s.icon : ""); } return out; }""", L)   # noqa: E731
    got = run(FEED)
    ok(all(g in w for g, w in zip(got, WANT)), f"четыре новости со снимков владельца — каждая о своём: {got[:4]}")
    ok("" not in got and all(got[i] not in got[max(0, i - 6):i] for i in range(len(got))) and got.count("chip") <= 1, f"14 новостей подряд — без повторов рядом: {got}")
    ok(got == run(FEED), "та же лента — те же картинки (не мелькают при каждом открытии)")
    gen = run(["Новости ИИ, часть %d" % i for i in range(10)]); ok(len(set(gen)) >= 8, f"десять новостей просто про ИИ — не меньше восьми разных: {gen}")
    ids = pg.evaluate("HOLO_LIB.map(x => x.id)"); src = (tmp / "holo.js").read_text(encoding="utf-8"); blk = src[src.index("const TOPICS = ["):src.index("// из подходящих")]
    used = {x for m in re.findall(r'\[("[a-z_", ]+")\]', blk) for x in re.findall(r'"([a-z_]+)"', m)}
    ok(len(used) > 35 and used <= set(ids), f"все {len(used)} образов тем есть в библиотеке {sorted(used - set(ids))}")
    ok(all(x != "newspaper" and x for x in run(CALM)), f"«software», «сохранение», «двойной», «deadline» — не беда: {run(CALM)}")
    ok(set(run(SAD)) == {"newspaper"}, f"беда — по-прежнему газета: {run(SAD)}")
    o = {t: run([t])[0] for t in OTHER}; ok(o == OTHER, f"прочие новости — как были: {o}")
    ok(not errs, f"без ошибок {errs[:1]}"); b.close()
sc = (ROOT / "ui/assets/scene.js").read_text(encoding="utf-8")
ok("out.slice(-8).map(o => o.id)" in sc and "root.Holo._world(" in sc, "«Радар» передаёт, что уже показано; без темы — не всегда один и тот же глобус")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
