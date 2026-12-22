#!/usr/bin/env python3
"""Витрина Лиры (1.1.95, владелец 16.12: «обновить, где рассказывается о Лире… прикрепив новые изображения красивые: какая
Лира красивая сейчас в разных образах, как работает в виде диктофона и других функций, которые ещё не были показаны»).
Картинки для README на GitHub и страницы «Скачать» — из НАСТОЯЩЕГО интерфейса (телефон — android/assets/www, студия —
ui/settings.html) на подменённом мосте и ядре, плюс сцены в общем стиле tools/readme_images.py:

    python3 tools/showcase.py [папка, по умолчанию docs/img] [только: looks,recorder,studio,consult,cloud,notes]

looks.webp — Лира и Патрик в своих образах; recorder.webp — диктофон на телефоне: запись с кольцом волны и выжимка;
dictophone.webp — «Диктофон» в студии с выжимкой; cloud.webp — «Облако Лиры»; notes.webp — «Заметки»; consult.webp — «Консультант по ссылке».
Сеть не нужна. Ширина — 880 точек в двойной чёткости, как у остальных картинок README.
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
sys.path.insert(0, str(ROOT / "tools"))
import personas as P  # noqa: E402
from readme_images import CSS  # noqa: E402  (шрифты, фон-сцена, стекло — как у обложки и «Команды»)

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else ROOT / "docs/img"
ONLY = set((sys.argv[2] if len(sys.argv) > 2 else "").split(",")) - {""}


def want(k):
    return not ONLY or k in ONLY


def save(png, name, w=None):
    im = Image.open(png)
    if w:
        im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    im.save(OUT / f"{name}.webp", "WEBP", quality=88, method=6)
    print(OUT / f"{name}.webp")


def scene(tmp, name, body, css="", wait=1500, js=""):
    """Сцена 880 px в стиле README: тёмный фон с туманностью, шрифты Manrope / Unbounded."""
    (tmp / f"{name}.html").write_text(f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}{css}</style></head>
<body><div class="scene" id="scene">{body}</div>{js}</body></html>""", encoding="utf-8")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 920, "height": 1400}, device_scale_factor=2)
        pg.goto((tmp / f"{name}.html").as_uri()); pg.wait_for_timeout(wait)
        png = tmp / f"{name}.png"
        pg.locator("#scene").screenshot(path=str(png), omit_background=True)
        b.close()
    save(png, name)


# ---------- Лира в образах ----------
def looks(tmp):
    def cell(pid, look):
        f = f"av/{pid}-{look['id']}.webp" if look["id"] else f"av/{pid}.webp"
        return f'<figure><img src="{f}" alt=""><figcaption>{look["name"]}</figcaption></figure>'
    lira = [{"id": "", "name": "Лира"}] + [x for x in P.LOOKS["lira"] if (ROOT / f"data/avatars/lira-{x['id']}.webp").exists()]
    pat = [{"id": "", "name": "Патрик"}] + [x for x in P.LOOKS["patrik"] if (ROOT / f"data/avatars/patrik-{x['id']}.webp").exists()]
    body = f"""<div class="lk-h"><h2>Одна Лира — много образов</h2><p>То же лицо, голос и характер — другая причёска, наряд и настроение.
      «Сама — по времени»: вечером Лира переодевается в домашнее. Образ меняется кнопкой или словами «смени образ».</p></div>
      <div class="lk-g">{''.join(cell('lira', x) for x in lira)}</div>
      <div class="lk-h2"><b>Патрик</b><span>деловой собеседник — тоже в образах</span></div>
      <div class="lk-g lk-p">{''.join(cell('patrik', x) for x in pat)}</div>"""
    css = """
.scene { padding: 34px 34px 30px; }
.lk-h h2 { font-size: 26px; margin-bottom: 8px; }
.lk-h p { color: var(--t3); font-size: 14.5px; max-width: 64ch; line-height: 1.55; margin-bottom: 22px; }
.lk-g { display: grid; grid-template-columns: repeat(7, 1fr); gap: 12px 10px; }
.lk-p { grid-template-columns: repeat(7, 1fr); }
figure { display: flex; flex-direction: column; align-items: center; gap: 7px; }
figure img { width: 100%; aspect-ratio: 1; object-fit: cover; border-radius: 50%; background: #050508;
  box-shadow: 0 0 0 2px rgba(255,255,255,.06), 0 14px 26px -14px rgba(255,122,198,.45); }
figcaption { font-size: 12.5px; color: var(--t2); }
.lk-h2 { display: flex; align-items: baseline; gap: 10px; margin: 24px 0 12px; }
.lk-h2 b { font-family: Unbounded, Manrope, sans-serif; font-weight: 600; color: var(--t1); font-size: 17px; }
.lk-h2 span { color: var(--t3); font-size: 13.5px; }
.lk-p figure img { box-shadow: 0 0 0 2px rgba(255,255,255,.06), 0 14px 26px -14px rgba(120,219,255,.45); }
"""
    scene(tmp, "looks", body, css, wait=1200)


# ---------- диктофон на телефоне ----------
GOOD = {"title": "Планёрка по запуску", "summary": "Запуск переносим на март; бюджет утверждён, дизайн — к 20 января.",
        "points": ["Бюджет утверждён", "Дизайн — к 20 января"], "decisions": ["Запуск — в марте"],
        "tasks": [{"what": "Подготовить смету", "who": "Олег", "when": "до пятницы"}, {"what": "Позвонить юристу", "who": "Анна", "when": "завтра"},
                  {"what": "Согласовать макеты", "who": "", "when": "к 20 января"}]}
SETUP = """(good) => {
  window.calls = [];
  Object.assign(D, { recStart: () => (calls.push(["start"]), ""), recPause: () => {}, recStop: () => {}, recCancel: () => {}, recStatus: () => "{}",
    pickAudio: () => {}, transcribeFile: (id, path) => calls.push(["tr", id, path]), fileInfo: () => "{}", fileChunk: () => "" });
  S.onboarded = true; S.llm.base_url = "https://example.invalid/v1";
  S.stt = Object.assign({}, S.stt, { engine: "server", url: "https://stt.example/v1", key: "k" }); saveS();
  window.llmStream = async () => ({ text: "```json\\n" + JSON.stringify(good) + "\\n```" });
  window.ev = (o) => N.ev(JSON.stringify(o));
  if (typeof closeSheets === "function") closeSheets(); clearCard();
}"""


def phone_www(tmp):
    www = tmp / "www"
    if www.exists():
        return www
    shutil.copytree(ROOT / "android/assets/www", www)
    for x in ("entities.js", "rich.js", "skins.js", "skins.css", "recui.js", "recbrief.js"):
        if (ROOT / "ui/assets" / x).exists():
            shutil.copy(ROOT / "ui/assets" / x, www / x)
    shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
    (www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                    capture_output=True, text=True, check=True).stdout, encoding="utf-8")
    (www / "radio.js").write_text("window.DEWIAR_RADIO = [];", encoding="utf-8")
    (www / "briefspec.js").write_text("window.DEWIAR_BRIEF = " + json.dumps(json.loads((ROOT / "data/recbrief.json").read_text(encoding="utf-8")),
                                      ensure_ascii=False) + ";", encoding="utf-8")
    return www


def recorder(tmp):
    import math
    www = phone_www(tmp)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(1500)
        pg.evaluate(SETUP, GOOD); pg.wait_for_timeout(300)
        pg.evaluate("() => document.querySelector('#b-att').click()"); pg.wait_for_timeout(200)
        pg.evaluate("() => document.querySelector('#att-menu [data-a=rec]').click()"); pg.wait_for_timeout(400)
        lv = [round(abs(math.sin(i / 2.7)) * .75 + (0.15 if i % 7 == 0 else 0), 3) for i in range(1, 90)]
        pg.evaluate("(lv) => { lv.forEach((l, i) => ev({ type: 'rec', state: 'rec', sec: 2714 + i * 0.1, level: l })); }", lv)
        pg.wait_for_timeout(900)
        pg.screenshot(path=str(tmp / "ph-rec.png"))
        pg.evaluate("() => document.querySelector('.dwrec-st').click()")
        pg.evaluate("() => ev({ type: 'rec', state: 'idle', done: { path: '/data/rec/Запись 17.12 10-02.aac', name: 'Запись 17.12 10-02.aac', sec: 2723, size: 10900000 } })")
        pg.wait_for_timeout(300)
        pg.evaluate("() => document.querySelector('.dwrec-go').click()"); pg.wait_for_timeout(400)
        tr = pg.evaluate("calls.find(c => c[0] === 'tr')")
        pg.evaluate("(id) => ev({ type: 'audio_text', id, text: '[0:00] Начинаем планёрку.\\n[12:40] Смету готовит Олег до пятницы.\\n[31:05] Запуск — в марте.', sec: 2723, name: 'x' })", tr[1])
        pg.wait_for_timeout(1200)
        pg.screenshot(path=str(tmp / "ph-brief.png"))
        b.close()
    body = """<div class="rc-h"><h2>Диктофон: запись — и сразу суть</h2><p>Скрепка → «Записать звук»: хоть час, хоть три. Вокруг Лиры — кольцо
      волны голоса, на телефоне запись идёт и с погасшим экраном. «Стоп» — и одним нажатием расшифровка и выжимка: суть, о чём
      договорились, задачи с ответственными и сроками. «В заметки» и «Напомнить о задачах». Записи — в «Облаке Лиры».</p></div>
      <div class="rc-row"><figure><img src="ph-rec.png"><figcaption>Идёт запись</figcaption></figure>
      <figure><img src="ph-brief.png"><figcaption>Выжимка через минуту</figcaption></figure></div>"""
    css = """
.scene { padding: 34px 34px 30px; }
.rc-h h2 { font-size: 26px; margin-bottom: 8px; }
.rc-h p { color: var(--t3); font-size: 14.5px; line-height: 1.55; margin-bottom: 24px; }
.rc-row { display: flex; justify-content: center; gap: 34px; }
.rc-row figure { display: flex; flex-direction: column; align-items: center; gap: 10px; }
.rc-row img { width: 300px; border-radius: 34px; box-shadow: 0 0 0 7px #0b0c12, 0 0 0 8px rgba(255,255,255,.08), 0 30px 60px -20px rgba(0,0,0,.7); }
.rc-row figcaption { font-size: 13px; color: var(--t3); margin-top: 8px; }
"""
    scene(tmp, "recorder", body, css, wait=900)


# ---------- студия: «Диктофон», «Консультант по ссылке» ----------
def shots(tmp, test):
    """Кадры проверки студии (DEWIAR_SHOTS): она сама ставит подменённое ядро и данные. -> папка кадров."""
    import os
    d = tmp / "shots"; d.mkdir(exist_ok=True)
    r = subprocess.run([sys.executable, str(ROOT / "tests" / test)], capture_output=True, text=True,
                       env=dict(os.environ, DEWIAR_SHOTS=str(d), DEWIAR_SYS_LANG="ru", PYTHONDONTWRITEBYTECODE="1"))
    if r.returncode:
        print(f"{test}: {r.stdout[-600:]}{r.stderr[-300:]}")
    return d


def consult(tmp):
    d = shots(tmp, "consult_link1216_test.py")
    shutil.copy(d / "consult-prev.png", tmp / "consult-prev.png")
    im = Image.open(d / "consult-live.png")                    # карточка — до «И в Telegram»: ссылка, QR-код, заявки, код для сайта
    im.crop((0, 0, im.width, round(im.height * .735))).save(tmp / "consult-live.png")
    body = """<div class="cs-h"><h2>Консультант по ссылке</h2><p>Настроенную Лиру можно дать другим людям: ссылка — в соцсети и
      мессенджер, QR-код — на визитку и витрину. Она отвечает вашим клиентам своим характером и по вашим знаниям — цены, адрес,
      доставка, — даже когда компьютер выключен. Оставили контакт — заявка приходит вам. И кнопкой в углу вашего сайта.</p></div>
      <div class="cs-row"><figure class="cs-prev"><img src="consult-prev.png"><figcaption>Так видит человек по ссылке</figcaption></figure>
      <figure class="cs-live"><img src="consult-live.png"><figcaption>Так — вы: ссылка, QR-код, заявки</figcaption></figure></div>"""
    css = """
.scene { padding: 34px 34px 30px; }
.cs-h h2 { font-size: 26px; margin-bottom: 8px; }
.cs-h p { color: var(--t3); font-size: 14.5px; line-height: 1.55; margin-bottom: 24px; }
.cs-row { display: flex; gap: 26px; align-items: flex-start; justify-content: center; }
.cs-row figure { display: flex; flex-direction: column; align-items: center; gap: 12px; }
.cs-row img { border-radius: 26px; object-fit: cover; object-position: top; box-shadow: 0 30px 60px -24px rgba(0,0,0,.75); }
.cs-prev img { width: 330px; } .cs-live img { width: 440px; }
.cs-row figcaption { font-size: 13px; color: var(--t3); }
"""
    scene(tmp, "consult", body, css, wait=700)


def dictophone(tmp):
    d = shots(tmp, "studio_dict1217_test.py")
    im = Image.open(d / "studio-dict-recpage.png"); W, H = im.size
    im.crop((round(W * .19), round(H * .015), round(W * .905), round(H * .765))).save(tmp / "dict-page.png")
    body = """<div class="cs-h"><h2>«Диктофон» в студии</h2><p>Записать встречу или лекцию прямо с компьютера, расшифровать готовую
      запись созвона или видео — и найти по всем записям, о чём говорили. У каждой — выжимка: суть, договорённости, задачи.</p></div>
      <img class="dp" src="dict-page.png">"""
    css = """
.scene { padding: 34px 34px 34px; }
.cs-h h2 { font-size: 26px; margin-bottom: 8px; }
.cs-h p { color: var(--t3); font-size: 14.5px; line-height: 1.55; margin-bottom: 22px; }
.dp { width: 100%; border-radius: 22px; display: block; box-shadow: 0 30px 60px -24px rgba(0,0,0,.75); }
"""
    scene(tmp, "dictophone", body, css, wait=700)


# ---------- студия на выдуманных данных: «Облако Лиры», «Заметки» ----------
NOTE = """# Поездка в Грузию

Летим **14 марта**, рейс в 8:40. Возвращаемся ==22 марта== вечером.

## Собрать до вылета

- [x] Паспорта и страховка
- [x] Перевести деньги в лари
- [ ] Переходник для розеток
- [ ] Лекарства для Ани

## Где живём

| Город | Ночей | Адрес |
| --- | --- | --- |
| Тбилиси | 4 | Сололаки, у фуникулёра |
| Сигнахи | 2 | дом с видом на долину |
| Батуми | 2 | у моря |

> Хозяйка в Сигнахи просит написать за день, она встретит.
"""
NOTES = [("Поездка в Грузию", "", "Летим 14 марта, рейс в 8:40. Возвращаемся 22 марта вечером.", ["поездки"], "#5EE0B5"), ("Рецепт хачапури", "", "Мука, сулугуни, йогурт. Тесто — час в тепле.", ["кухня"], "#FFC978"),
         ("Идеи для дачи", "", "Дорожка из камня, сирень у забора, лавка под яблоней.", [], ""), ("Что подарить маме", "", "Розы, тёплый плед, билеты в театр.", ["семья"], "#FF8FA8"),
         ("Конспект: сон и память", "", "Во сне мозг перебирает день: важное — в долгую память.", ["учёба"], "#8B8CF7"), ("Список книг", "", "Стругацкие, Водолазкин, «Дом, в котором…»", [], ""),
         ("Настройка роутера", "", "Имя сети, канал 11, гостевая — отдельно.", [], "")]
DRIVE = {"why": "", "used": 78_400_000, "quota": 209715200, "busy": "", "devices": [{"name": "Дом", "app": "pc", "me": True}, {"name": "Ноутбук", "app": "pc"}, {"name": "Телефон Ани", "app": "phone"}],
         "files": [{"name": n, "kind": k, "size": z, "here": True} for n, k, z in (("Инструкция к котлу.pdf", "pdf", 4_200_000), ("Договор аренды.docx", "doc", 320_000), ("Смета ремонта.xlsx", "sheet", 86_000),
                   ("Билеты Тбилиси.pdf", "pdf", 640_000), ("Планёрка 18 декабря.m4a", "audio", 31_000_000), ("Кухня — эскиз.jpg", "image", 2_800_000), ("Лекция об истории Рима.pdf", "pdf", 18_400_000), ("Фото с дачи.zip", "archive", 21_000_000))]}


def studio(tmp, name, page, width, height, sel, js="", skin="neusky"):
    """Страница настоящей студии на подменённом ядре -> кадр элемента sel (tmp/name.png)."""
    from playwright.sync_api import sync_playwright
    import re
    import time
    now = int(time.time())
    lst = [{"path": f"Заметки/{t}.md", "title": t, "folder": fo, "mtime": now - i * 86400 * 2, "snippet": sn, "tags": tg, "color": c} for i, (t, fo, sn, tg, c) in enumerate(NOTES)]
    core = """(() => { const ready = () => { if (!window.core) return setTimeout(ready, 5);
      core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} } core.connected = true;
      const S0 = { ui: {}, llm: {}, features: {} };
      core.call = async (c, a) => { if (c === "notes_list") return LIST; if (c === "ws_read") return { text: NOTE, mtime: Date.now() / 1000 }; if (c === "drive_status") return DRIVE;
        if (c === "transcribe_list") return { items: [] }; if (c === "knowledge") return { files: [], folders: [] }; if (c === "settings_save") return S0; return []; };
      setTimeout(() => core.emit("hello", { settings: S0, status: { state: "idle" } }), 200); }; ready(); })();"""
    core = core.replace("LIST", json.dumps(lst, ensure_ascii=False)).replace("NOTE", json.dumps(NOTE, ensure_ascii=False)).replace("DRIVE", json.dumps(DRIVE, ensure_ascii=False))
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": width, "height": height}, device_scale_factor=2)
        pg.route(re.compile(r"^https?://"), lambda r: r.abort())
        pg.add_init_script("window.pywebview = { api: new Proxy({}, { get: () => () => Promise.resolve(true) }) };"); pg.add_init_script(core)
        pg.goto((ROOT / "ui/settings.html").as_uri() + "?port=1&skin=" + skin); pg.wait_for_timeout(1200)
        pg.evaluate("p => document.querySelector(`nav button[data-p=${p}]`).click()", page); pg.wait_for_timeout(600)
        if js:
            pg.evaluate(js); pg.wait_for_timeout(700)
        pg.locator(sel).first.screenshot(path=str(tmp / f"{name}.png"))
        b.close()


PAGE_CSS = """
.scene { padding: 34px 34px 34px; }
.cs-h h2 { font-size: 26px; margin-bottom: 8px; }
.cs-h p { color: var(--t3); font-size: 14.5px; line-height: 1.55; margin-bottom: 22px; }
.dp { width: 100%; border-radius: 22px; display: block; box-shadow: 0 30px 60px -24px rgba(0,0,0,.75); }
"""


def cloud(tmp):
    studio(tmp, "cloud-page", "docs", 1180, 1000, "#ld")
    scene(tmp, "cloud", """<div class="cs-h"><h2>«Облако Лиры»</h2><p>Положили файл на компьютере — он же на ноутбуке и телефоне. Лира знает, что внутри:
      «какое давление держать в котле?» — ответит по инструкции. Файлы зашифрованы, ключ есть только у ваших устройств.</p></div>
      <img class="dp" src="cloud-page.png">""", PAGE_CSS, wait=700)


def notes(tmp):
    studio(tmp, "notes-page", "notes", 1360, 830, "#p-notes", "document.querySelector('#p-notes').style.padding = '24px 26px'; ntOpen('Заметки/Поездка в Грузию.md')")
    scene(tmp, "notes", """<div class="cs-h"><h2>«Заметки»</h2><p>Заметка правится сразу такой, как выглядит: заголовки, дела, таблицы, код. Дело отмечается
      одним нажатием прямо при чтении. Внутри — обычный Markdown: те же файлы открывает Obsidian.</p></div>
      <img class="dp" src="notes-page.png">""", PAGE_CSS, wait=700)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp())
    shutil.copytree(ROOT / "android/assets/www/fonts", tmp / "fonts")
    shutil.copytree(ROOT / "data/avatars", tmp / "av")
    if want("looks"):
        looks(tmp)
    if want("recorder"):
        recorder(tmp)
    if want("studio"):
        dictophone(tmp)
    if want("consult"):
        consult(tmp)
    if want("cloud"):
        cloud(tmp)
    if want("notes"):
        notes(tmp)
    site = ROOT / "server/dwrapp"                       # страница «Скачать» → «Что Лира умеет сейчас» (в открытой копии сайта нет)
    if site.is_dir():
        for k in ("looks", "recorder", "consult", "cloud", "notes"):
            if (OUT / f"{k}.webp").exists():
                shutil.copy(OUT / f"{k}.webp", site / f"dewiar_{k}.webp")
    return 0


if __name__ == "__main__":
    sys.exit(main())
