"""1.1.89 «Заметки» (владелец 15.12: «никогда в заметки не захожу… всё в кучу смешано, все однородные, скучные; блок
полупрозрачный сливается»; макет одобрен — «Небесный»): три зоны, как в Obsidian — разделы (все, закреплённые, папки,
метки; отдельно — Блокнот Пульта и «Разобрать»), короткий список со значком вида, непрозрачный лист; «Разобрать» —
карточки с одним нажатием (note_inbox); Ctrl+K — открыть любую заметку; стрелки — по списку; плиток больше нет.
Ядро: вид заметки и «Разобрать» (core/notekind.py), note_inbox — записать тратой, поставить делом, оставить, удалить."""
import re, os
import sys
import tempfile
import time
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
os.environ["DEWIAR_WORKSPACE"] = tempfile.mkdtemp()
os.environ.setdefault("DEWIAR_DATA", tempfile.mkdtemp())
sys.path.insert(0, str(ROOT / "core"))
SHOTS = os.environ.get("DEWIAR_SHOTS")
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


# ---------- ядро: вид и «Разобрать» ----------
import notekind as K  # noqa: E402
ok(K.kind_of("- [ ] хлеб\n- [x] молоко") == "list" and K.kind_of("https://tproger.ru/news/x") == "link"
   and K.kind_of("sudo docker compose restart app") == "code" and K.kind_of("просто мысль", "a.png") == "photo"
   and K.kind_of("Идея: заметки в Лире") == "text", "вид заметки: список, ссылка, команды, фото, текст")
ib = K.inbox_of("8,19 за столовую", "8,19 за столовую", {}, "")
ok(ib and ib["what"] == "money" and ib["amount"] == 8.19 and "8,19" in ib["say"], f"«8,19 за столовую» — трата: {ib}")
ok((K.inbox_of("В расходы", "В расходы", {}, "") or {}).get("what") == "money_ask", "«В расходы» — трата без суммы")
ok((K.inbox_of("000", "", {}, "") or {}).get("what") == "empty", "«000» без текста — пустая заготовка")
d = K.inbox_of("Обновить на понедельник", "Обновить на понедельник: скачать папки с сервера", {}, "Идеи")
# в субботу и воскресенье понедельник — «послезавтра» / «завтра» (полный прогон 19.12, суббота)
ok(d and d["what"] == "dela" and re.search(r"понедельник|завтра", d["say"]), f"из «Идей» — дело с днём: {d}")
ok(K.inbox_of("Обновить на понедельник", "Обновить на понедельник: скачать папки", {}, "") is None,
   "дело с датой вне «Идей» — обычная заметка (не прячем настоящие планы)")
ok(K.inbox_of("8,19 за столовую", "8,19 за столовую", {"inbox_ok": True}, "") is None and K.inbox_of("x", "200 за такси", {"tags": ["еда"]}, "") is None
   and K.inbox_of("x", "200 за такси", {}, "Работа") is None, "«Оставить заметкой», с меткой, в своей папке — не трогаем")
ok(K.inbox_of("Идея: заметки в Лире", "В Лире есть заметки, но я их не просматриваю.", {}, "") is None, "обычная мысль — не «Разобрать»")
# ревью 1.1.89: классы, которые раньше уходили в «Разобрать» ложно
ok(all(K.inbox_of(t, "", {}, "") is None for t in ("2025", "A1", "C++", "12")), "«2025», «A1», «C++» без текста — названия, не пустые заготовки")
ok(all(K.inbox_of(t, t, {}, "") is None for t in ("3 за ночь", "5 за тобой", "1945 за родину", "10 за два дня")),
   "«3 за ночь», «5 за тобой», «1945 за родину» — не траты")
ok(K.inbox_of("Встреча выпускников", "Встреча выпускников через 10 лет", {}, "Идеи") is None, "«через 10 лет» — не «через 10 минут»")
wk = time.time() - 7 * 86400
ib = K.inbox_of("200 за такси вчера", "200 за такси вчера", {}, "", "BYN", wk)
import datetime as _dt  # noqa: E402
ok(ib and ib["date"] == (_dt.date.fromtimestamp(wk) - _dt.timedelta(days=1)).isoformat() and "·" in ib["say"].split("Другое")[-1] + ib["say"][-12:],
   f"«вчера» в заметке недельной давности — день до записи, и он виден на карточке: {ib and (ib['date'], ib['say'])}")

import workspace  # noqa: E402
w = workspace.Workspace(None); w.ensure()
w.save_note("8,19 за столовую", "8,19 за столовую")
w.save_note("Идея", "В Лире есть заметки")
w.new_note("Купила платье за 120", "Заметки", "")                        # своя заметка из студии — не Лирина
ns = {n["title"]: n for n in w.notes(rich=True)}
ok(ns["8,19 за столовую"]["inbox"] and ns["Идея"]["inbox"] is None and ns["Идея"]["kind"] == "text", "в списке ядра — inbox и kind")
ok(ns["8,19 за столовую"]["lira"] and not ns["Купила платье за 120"]["lira"],
   "что записала Лира — отмечено (прячется из общего списка), своя заметка человека — нет (остаётся на месте)")
ok("inbox" not in (w.notes(limit=1) or [{}])[0], "без rich (подсказка модели и прочее) — без разбора трат на каждый ответ")
p = ns["8,19 за столовую"]["path"]
w.note_meta(p, {"inbox_ok": True})
ok(next(n for n in w.notes(rich=True) if n["path"] == p)["inbox"] is None and "inbox_ok: true" in w.safe(p).read_text(encoding="utf-8"),
   "«Оставить заметкой» — отметка в шапке, больше не предлагается")

# note_inbox на настоящем ядре команд: трата записана, заметка удалена
import commands_files as CF  # noqa: E402


class _M:
    added = []

    def add(self, *a, **k):
        self.added.append(a)
        return {}


class _R:
    added = []

    def add(self, *a):
        self.added.append(a)
        return {}


class Host(CF.FilesCommands):
    pass


h = Host(); h.workspace = w; h.money = _M(); h.reminders = _R(); h.recall = type("R", (), {"invalidate": lambda self: None})()
q = w.save_note("200 за такси", "200 за такси")
r = h._note_inbox(q, "money")
ok(_M.added and _M.added[0][0] == "expense" and _M.added[0][1] == 200 and not w.safe(q).exists() and "Записано тратой" in r["say"],
   f"«Записать тратой» — трата записана, заметка убрана: {r}")
q = w.save_note("Позвонить в банк", "позвонить в банк завтра в 10", folder="Идеи")
r = h._note_inbox(q, "dela")
ok(_R.added and _R.added[0][1] == "Позвонить в банк" and not w.safe(q).exists(), f"«Поставить делом» — дело поставлено: {r}")
try:
    h._note_inbox(w.save_note("Идея два", "обычная мысль про сад"), "delete")
    ok(False, "обычную заметку «Разобрать» не трогает")
except ValueError as e:
    ok("разобрана" in str(e), "обычную заметку через «Разобрать» не удалить")

# ---------- студия ----------
NOW = time.time()


def N(path, title, ago, **kw):
    return dict({"path": path, "title": title, "mtime": NOW - ago, "folder": "", "snippet": "текст", "att": 0, "img": "", "tags": [], "color": "",
                 "pinned": False, "archived": False, "locked": False, "kind": "text", "inbox": None}, **kw)


NOTES = [N("Заметки/Идея заметки в Лире.md", "Идея: заметки в Лире", 60, snippet="В Лире есть заметки, но я их не просматриваю"),
         N("Заметки/Покупки.md", "Купить в магазине", 90000, kind="list", snippet="хлеб, молоко"),
         N("Заметки/Работа/Проблемы на сервере.md", "Проблемы на сервере", 200000, folder="Работа", kind="code", pinned=True, snippet="перезапустить"),
         N("Заметки/tproger.md", "Статья на tproger", 400000, kind="link", tags=["чтение"], snippet="tproger.ru"),
         N("Заметки/Блокнот/Главное.md", "Главное", 30, folder="Блокнот", snippet="вкладка блокнота"),
         N("Заметки/8,19 за столовую.md", "8,19 за столовую", 100, snippet="8,19 за столовую", lira=True,
           inbox={"what": "money", "text": "8,19 за столовую", "amount": 8.19, "currency": "BYN", "category": "Еда", "say": "Похоже на трату: 8,19 BYN · Еда"}),
         N("Заметки/000.md", "000", 500, snippet="", lira=True, inbox={"what": "empty", "say": "Пустая заготовка — без текста"}),
         N("Заметки/Платье.md", "Купила платье за 120", 700, snippet="",
           inbox={"what": "money", "text": "Купила платье за 120", "amount": 120, "currency": "BYN", "category": "Одежда", "say": "Похоже на трату: 120 BYN · Одежда"}),
         N("Заметки/Поездка.md", "Поездка", 800000, snippet="маршрут", hid="гродно")]
FILES = {"Заметки/Идея заметки в Лире.md": "# Идея: заметки в Лире\n\nВ Лире есть заметки, но я их никогда не просматриваю.\n\n### Что проверить\n\n- [x] мусор отдельно\n- [ ] Ctrl+K\n"}
INIT = """([notes, files]) => { window._calls = []; window._notes = notes; window._files = files; window._toasts = [];
  const t0 = window.toast; window.toast = (m, ms) => { _toasts.push(m); return t0 && t0(m, ms); };
  core.call = (c, a) => { _calls.push([c, a]);
    if (c === 'notes_list') return Promise.resolve(a && a.q ? _notes.filter(n => (n.title + ' ' + n.snippet + ' ' + (n.hid || '')).toLowerCase().includes(a.q.toLowerCase())) : _notes);
    if (c === 'ws_read') return Promise.resolve({ path: a.path, text: _files[a.path] || '# ' + a.path.split('/').pop().replace('.md', '') + '\\n\\nтекст\\n', mtime: Date.now() / 1000 });
    if (c === 'note_inbox') { _notes = _notes.filter(n => n.path !== a.path); return Promise.resolve({ say: 'Записано тратой: 8,19 BYN · Еда', left: _notes.filter(n => n.inbox).length }); }
    return Promise.resolve({}); };
  $('nav button[data-p="notes"]').click(); }"""
with sync_playwright() as pw:
    b_ = pw.chromium.launch(); errs = []
    for skin in ("", "neusky"):
        pg = b_.new_page(viewport={"width": 1440, "height": 900}); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.add_init_script("window.pywebview = { api: new Proxy({}, { get: () => () => Promise.resolve('') }) }; try { localStorage.removeItem('nt_sort'); } catch (e) {}")
        pg.goto((ROOT / "ui/settings.html").as_uri() + "?port=1" + (f"&skin={skin}" if skin else "")); pg.wait_for_timeout(900)
        pg.evaluate(INIT, [NOTES, FILES]); pg.wait_for_timeout(800)
        side = pg.evaluate("[...document.querySelectorAll('#nt-side .nt-sec')].map(b => b.dataset.f + '=' + b.textContent.trim())")
        rows = pg.evaluate("[...document.querySelectorAll('#nt-list .nt-row b')].map(x => x.textContent)")
        if not skin:
            ok(side[:2] == ["=Все заметки6", "@pin=Закреплённые1"] and "/Работа=Работа1" in side and "@pad=Блокнот Пульта1" in side
               and any(x.startswith("@inbox=Разобрать") and x.endswith("3") for x in side), f"разделы: все, закреплённые, папки, Блокнот, «Разобрать» со счётчиком: {side}")
            ok(rows[0] == "Проблемы на сервере" and "Главное" not in rows and "8,19 за столовую" not in rows and "Купила платье за 120" in rows and len(rows) == 6,
               f"«Все заметки» — без вкладок Блокнота и без того, что записала Лира, а своя заметка «Купила платье за 120» — на месте: {rows}")
            ok(pg.evaluate("[...document.querySelectorAll('#nt-list .nt-row .nt-ico')].map(i => i.className.replace('nt-ico ', ''))")[:2] == ["k-code", "k-text"],
               "у строки — значок вида")
            ok(not pg.evaluate("document.querySelector('#nt-vw') || document.querySelector('.nt-tile')"), "плиток больше нет")
            bg = pg.evaluate("getComputedStyle(document.querySelector('#nt-view')).backgroundColor")
            ok(bg.startswith("rgb(") or (bg.startswith("rgba(") and bg.rstrip(")").split(",")[-1].strip() in ("1", "1.0")), f"лист заметки непрозрачный: {bg}")
            fs = pg.evaluate("""() => { const s = new Set(); document.querySelectorAll('#nt-list .nt-row b, #nt-list .nt-row em, #nt-list .nt-row small, #nt-side .nt-sec, #nt-list .nt-gh, #nt-view .nt-body p, #nt-view .nt-h')
              .forEach(e => s.add(getComputedStyle(e).fontSize)); return [...s]; }""")
            ok(len(fs) <= 3, f"шрифт раздела — не больше трёх размеров: {fs}")
            # стрелки — по списку
            pg.click("#nt-list .nt-row"); pg.keyboard.press("ArrowDown"); pg.wait_for_timeout(400)
            ok(pg.evaluate("document.querySelector('#nt-list .nt-row.cur b').textContent") == "Идея: заметки в Лире", "стрелка вниз — следующая заметка")
            pg.click("#nt-view .nt-body"); pg.keyboard.press("ArrowDown"); pg.wait_for_timeout(400)
            ok(pg.evaluate("document.querySelector('#nt-list .nt-row.cur b').textContent") == "Идея: заметки в Лире",
               "щёлкнули по листу — стрелка листает заметку, а не открывает следующую (ревью)")
            # Ctrl+K
            pg.keyboard.press("Control+k"); pg.wait_for_timeout(200)
            ok(pg.evaluate("document.querySelector('#nt-k').open && document.activeElement.id === 'nt-kq'") and pg.evaluate("!document.querySelector('#p-home').classList.contains('cur')"),
               "Ctrl+K на «Заметках» — свой быстрый переход, а не общий поиск студии")
            pg.keyboard.type("глав"); pg.wait_for_timeout(400)
            hits = pg.evaluate("[...document.querySelectorAll('#nt-kres .nt-kh b')].map(x => x.textContent)")
            ok(hits and hits[0] == "Главное" and any("Создать" in x for x in hits), f"по паре букв — заметка (и вкладка Блокнота), «Создать…»: {hits}")
            pg.keyboard.press("Enter"); pg.wait_for_timeout(500)
            pad_ok = pg.evaluate("document.querySelector('#nt-side .nt-sec.on').dataset.f") == "@pad"
            # Enter раньше поиска по тексту (ревью): ждём ядро, а не создаём двойника
            pg.keyboard.press("Control+k"); pg.wait_for_timeout(200); pg.keyboard.type("гродно"); pg.keyboard.press("Enter"); pg.wait_for_timeout(700)
            ok(not [c for c in pg.evaluate("_calls") if c[0] == "ws_new_note"] and pg.evaluate("document.querySelector('#nt-list .nt-row.cur b').textContent") == "Поездка",
               "Enter сразу после ввода — открыта найденная по тексту заметка, а не новая")
            pg.click('#nt-side [data-f="@pad"]'); pg.wait_for_timeout(300)
            ok(pad_ok and pg.evaluate("document.querySelector('#nt-list .nt-row.cur b').textContent") == "Главное",
               "Enter — открыта, раздел переключился на Блокнот Пульта")
            # «Разобрать»
            pg.click('#nt-side [data-f="@inbox"]'); pg.wait_for_timeout(400)
            cards = pg.evaluate("[...document.querySelectorAll('#nt-list .nt-ib')].map(c => [c.querySelector('b').textContent, [...c.querySelectorAll('[data-a]')].map(b => b.dataset.a)])")
            ok(cards == [["«8,19 за столовую»", ["money", "delete", "keep"]], ["«000»", ["delete", "keep"]], ["«Купила платье за 120»", ["money", "delete", "keep"]]] and pg.evaluate("getComputedStyle(document.querySelector('#nt-view')).display") == "none",
               f"«Разобрать» — карточки с действиями, лист скрыт: {cards}")
            if SHOTS:
                pg.screenshot(path=str(Path(SHOTS) / "notes189-inbox.png"))
            pg.click('#nt-list .nt-ib [data-a="money"]'); pg.wait_for_timeout(500)
            ok(["note_inbox", {"path": "Заметки/8,19 за столовую.md", "act": "money"}] in pg.evaluate("_calls") and any("тратой" in t for t in pg.evaluate("_toasts")),
               "«Записать тратой» — команда ядра и итог")
            pg.click('#nt-side [data-f=""]'); pg.wait_for_timeout(500)
            pg.set_viewport_size({"width": 900, "height": 900}); pg.wait_for_timeout(300)
            ok(pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), "узкое окно — без прокрутки вбок")
            pg.set_viewport_size({"width": 1440, "height": 900}); pg.wait_for_timeout(300)
        if SHOTS:
            pg.click('#nt-list .nt-row[data-p="Заметки/Идея заметки в Лире.md"]'); pg.wait_for_timeout(500)
            pg.screenshot(path=str(Path(SHOTS) / f"notes189-{skin or 'brand'}.png"))
        pg.close()
    b_.close()
ok(not errs, f"без ошибок на странице: {errs[:3]}")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
