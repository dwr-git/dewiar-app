"""1.1.93, владелец (16.12, Пульт): «вставка файлов в редактор — не хватает, чтобы в меню был элемент или правой клавишей
„вставить файл“… не понятно, куда вставляется, — должно туда, где стоит курсор»; «и вставить не только с компьютера, но и из
уже загруженного в „Облако Лиры“». Теперь: правая кнопка и кнопка на панели — «Файл с компьютера…» и «Из «Облака Лиры»…»;
файл встаёт туда, где был курсор (окно выбора и загрузка фокус уводят — курсор запоминаем); бросили — в точку броска.
Из облака — копией во «Вложения» вкладки (едет с заметкой на телефон); чужие пути и слишком большие — понятный отказ."""
import base64, json, os, re, sys, tempfile, types, urllib.parse
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


tmp = Path(tempfile.mkdtemp())
os.environ["DEWIAR_STATE_DIR"] = str(tmp / "st")
os.environ["DEWIAR_WORKSPACE"] = str(tmp / "ws")
os.environ["DEWIAR_WORKSPACE_DIR"] = str(tmp / "ws")
import settings as ST  # noqa: E402
import workspace as W  # noqa: E402
import pad as PD  # noqa: E402

s = ST.Settings(tmp / "s.json")
ws = W.Workspace(s)
P = PD.Pad(ws, s)
P.tabs()
kn = tmp / "ws" / "Знания"; kn.mkdir(parents=True, exist_ok=True)
(kn / "Договор.pdf").write_bytes(b"%PDF-1.4 " + b"x" * 3000)
(kn / "Схема.png").write_bytes(b"\x89PNG" + b"0" * 500)
(kn / "Запись 16.12.ogg").write_bytes(b"OggS" + b"0" * 900)
(kn / "секрет.sh").write_bytes(b"rm -rf /")
P.knowledge = types.SimpleNamespace(root=kn)                 # как knowledge.Knowledge.root — свойство, не метод
lst = P.cloud_list()
names = [f["name"] for f in lst]
ok(set(names) == {"Договор.pdf", "Схема.png", "Запись 16.12.ogg"} and {f["kind"] for f in lst} >= {"pdf", "image", "audio"},
   f"список «Облака Лиры» — файлы, что облако берёт (без .sh): {names}")
r = P.attach_cloud("Главное", "Договор.pdf")
ok(r["line"].startswith("📎 [Договор.pdf](Вложения/") and not r["image"] and (P.root() / "Вложения" / "Договор.pdf").read_bytes().startswith(b"%PDF"),
   f"из облака — копией во «Вложения» вкладки, плашкой: {r['line']}")
r2 = P.attach_cloud("Главное", "Схема.png")
ok(r2["image"] and r2["line"].startswith("![Схема]("), "картинка из облака — картинкой")
for bad in ("../s.json", "/etc/passwd", "нет-такого.pdf", "секрет.sh/../Договор.pdf"):
    try:
        P.attach_cloud("Главное", bad); ok(False, f"«{bad}» — принят")
    except PD.PadError as e:
        ok(True, f"«{bad}» — отказ: {e}")
big = kn / "Большой.pdf"; big.write_bytes(b"0" * (21 * 1048576))
try:
    P.attach_cloud("Главное", "Большой.pdf"); ok(False, "больше 20 МБ — принят")
except PD.PadError as e:
    ok("он и так в «Облаке Лиры»" in str(e), f"больше 20 МБ — понятно: {e}")
# Ubuntu: брошено из файлового менеджера — только адрес; ядро берёт файл с диска
d = tmp / "Изображения"; d.mkdir()
(d / "1.png").write_bytes(b"\x89PNG" + b"1" * 300); (d / "classificatory.zip").write_bytes(b"PK" + b"z" * 900)
ra = P.attach_path("Главное", str(d / "1.png"))
rz = P.attach_path("Главное", str(d / "classificatory.zip"))
ok(ra["image"] and rz["line"].startswith("📎 [classificatory.zip]("), f"путь с диска — картинка и плашка: {ra['line']}, {rz['line']}")
for bad in (str(d), "relative/1.png", str(d / "нет.png")):
    try:
        P.attach_path("Главное", bad); ok(False, f"«{bad}» — принят")
    except PD.PadError:
        ok(True, f"«{bad}» — отказ")
lk = d / "ссылка.png"; lk.symlink_to(d / "1.png")
try:
    P.attach_path("Главное", str(lk)); ok(False, "символическая ссылка принята")
except PD.PadError:
    ok(True, "символическая ссылка — отказ")
src = (ROOT / "core/commands_files.py").read_text(encoding="utf-8")
ok('"pad_attach_path"' in src, "команда pad_attach_path")
ok('"pad_cloud_list"' in src and '"pad_attach_cloud"' in src, "команды pad_cloud_list и pad_attach_cloud")

from playwright.sync_api import sync_playwright  # noqa: E402
MD = "# План\n\nПервый абзац про сроки.\n\nВторой абзац про бюджет.\n\nТретий абзац в конце.\n"
CORE = r"""(() => { window.calls = []; const ready = () => { if (!window.core) return setTimeout(ready, 5);
  core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; try { core.ws.close(); } catch (e) {} } core.connected = true;
  core.call = async (c, a) => { calls.push([c, a]); if (c === "pad_tabs") return { tabs: [{ name: "Главное", mtime: 1 }], active: "Главное" };
    if (c === "pad_cloud_list") return [{ name: "Договор.pdf", size: 3009, kind: "pdf" }, { name: "Запись 16.12.ogg", size: 904, kind: "audio" }];
    if (c === "pad_attach_cloud") return { line: `📎 [${a.file}](Вложения/${encodeURIComponent(a.file)})`, image: false, size: 3009 };
    if (c === "pad_info") return Object.fromEntries(a.links.map(l => [l, { size: 3009, name: decodeURIComponent(l.split("/").pop()) }]));
    if (c === "pad_write") { window.wrote = a.text; return { mtime: 2 }; }
    if (c === "pad_read") return { name: a.name, text: MDTEXT, mtime: 1 }; return {}; };
  setTimeout(() => core.emit("hello", { settings: { ui: { skin: "vision" } }, status: { state: "idle" } }), 150); }; ready(); })();""".replace("MDTEXT", json.dumps(MD))
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    pg = b.new_page(viewport={"width": 760, "height": 900}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort()); pg.add_init_script(CORE)
    pg.goto((ROOT / "ui/pad.html").as_uri() + "?skin=vision&cfg=" + urllib.parse.quote(json.dumps({"side": "right", "gap": 14, "clips": []})))
    pg.wait_for_timeout(2500)
    # курсор — в конце второго абзаца; правая кнопка
    pg.evaluate("""() => { const p = [...document.querySelectorAll('#ed p')].find(x => x.textContent.includes('бюджет')); const r = document.createRange();
      r.selectNodeContents(p); r.collapse(false); const s = getSelection(); s.removeAllRanges(); s.addRange(r); window.P2 = p; }""")
    box = pg.evaluate("(() => { const r = P2.getBoundingClientRect(); return [r.right - 5, r.top + r.height / 2]; })()")
    pg.mouse.click(box[0], box[1], button="right"); pg.wait_for_timeout(200)
    labels = pg.evaluate("[...document.querySelectorAll('#aim button span')].map(x => x.textContent)")
    ok("Файл с компьютера…" in labels and "Из «Облака Лиры»…" in labels, f"правая кнопка: «Файл с компьютера…» и «Из «Облака Лиры»…»: {labels[:6]}")
    pg.evaluate("() => [...document.querySelectorAll('#aim button')].find(b => b.textContent.includes('Облака')).click()"); pg.wait_for_timeout(400)
    items = pg.evaluate("[...document.querySelectorAll('#cldp .cpl button span')].map(x => x.textContent)")
    ok(items == ["Договор.pdf", "Запись 16.12.ogg"], f"окно «Из «Облака Лиры»»: {items}")
    pg.fill("#cldp .cpq", "запись"); pg.wait_for_timeout(100)
    ok(pg.evaluate("document.querySelectorAll('#cldp .cpl button').length") == 1, "поиск по имени")
    pg.fill("#cldp .cpq", "")
    pg.evaluate("() => { document.querySelector('#ed').blur(); getSelection().removeAllRanges(); }")   # фокус ушёл (как после окна выбора)
    pg.evaluate("() => document.querySelector('#cldp [data-f=\"Договор.pdf\"]').click()"); pg.wait_for_timeout(500)
    order = pg.evaluate("[...document.querySelector('#ed').children].map(x => x.querySelector('.pfile') ? 'ФАЙЛ' : x.textContent.trim()).filter(Boolean)")
    ok(order.index("ФАЙЛ") == order.index("Второй абзац про бюджет.") + 1 and order[-1] == "Третий абзац в конце.",
       f"файл встал туда, где был курсор (после второго абзаца), а не в конец: {order}")
    ok(pg.evaluate("calls.some(c => c[0] === 'pad_attach_cloud' && c[1].file === 'Договор.pdf' && c[1].name === 'Главное')"), "из облака — pad_attach_cloud во вкладку")
    # кнопка панели — то же меню
    pg.evaluate("() => document.querySelector('.tool[data-c=\"image\"]').click()"); pg.wait_for_timeout(200)
    ok(not pg.evaluate("document.querySelector('#aim').hidden") and "Из «Облака Лиры»…" in pg.evaluate("document.querySelector('#aim').textContent"),
       "кнопка «Картинка или файл» на панели — меню: с компьютера или из облака")
    pg.keyboard.press("Escape")
    # бросили файл в первый абзац — встал там
    pg.evaluate("""async () => { const p = [...document.querySelectorAll('#ed p')].find(x => x.textContent.includes('сроки')); const r = p.getBoundingClientRect();
      const dt = new DataTransfer(); dt.items.add(new File([new Uint8Array(20)], 'смета.xlsx', { type: 'application/vnd.ms-excel' }));
      core.call = ((c0) => async (c, a) => c === 'pad_attach' ? { line: '📎 [смета.xlsx](Вложения/' + encodeURIComponent('смета.xlsx') + ')', image: false, size: 20 } : c0(c, a))(core.call);
      document.querySelector('#ed').dispatchEvent(new DragEvent('drop', { dataTransfer: dt, clientX: r.right - 3, clientY: r.top + r.height / 2, bubbles: true, cancelable: true })); }""")
    pg.wait_for_timeout(600)
    order = pg.evaluate("[...document.querySelector('#ed').children].map(x => x.querySelector('.pfile') ? x.querySelector('.pf-n').textContent : x.textContent.trim()).filter(Boolean)")
    ok(order.index("смета.xlsx") == order.index("Первый абзац про сроки.") + 1, f"бросили — в точку броска: {order}")
    # Ubuntu: файловый менеджер отдал только адреса file:// — все три, а не ссылка на первый
    pg.evaluate("""async () => { core.call = ((c0) => async (c, a) => { if (c !== 'pad_attach_path') return c0(c, a); calls.push([c, a]);
        const n = a.path.split('/').pop(); return /\\.png$/.test(n) ? { line: '![' + n + '](Вложения/' + encodeURIComponent(n) + ')', image: true } : { line: '📎 [' + n + '](Вложения/' + encodeURIComponent(n) + ')', image: false }; })(core.call);
      const p = [...document.querySelectorAll('#ed p')].find(x => x.textContent.includes('Третий')); const r = p.getBoundingClientRect();
      const dt = new DataTransfer(); dt.setData('text/uri-list', 'file:///home/dewiar/%D0%A0%D0%B0%D0%B1%D0%BE%D1%87%D0%B8%D0%B9/1.png\\r\\nfile:///home/dewiar/2.png\\r\\nfile:///home/dewiar/classificatory.zip\\r\\nfile:///home/dewiar/.bashrc');
      document.querySelector('#ed').dispatchEvent(new DragEvent('drop', { dataTransfer: dt, clientX: r.right - 3, clientY: r.top + r.height / 2, bubbles: true, cancelable: true })); }""")
    pg.wait_for_timeout(700)
    st = pg.evaluate("""() => ({ paths: calls.filter(c => c[0] === 'pad_attach_path').map(c => c[1].path), gal: [...document.querySelectorAll('#ed p.pgal img')].length,
      chip: [...document.querySelectorAll('#ed .pfile .pf-n')].map(x => x.textContent), link: document.querySelector('#ed').innerHTML.includes('file://') })""")
    ok(st["paths"] == ["/home/dewiar/Рабочий/1.png", "/home/dewiar/2.png", "/home/dewiar/classificatory.zip"], f"адреса file:// — путями ядру, все три (скрытый .bashrc — мимо): {st['paths']}")
    ok(st["gal"] == 2 and "classificatory.zip" in st["chip"] and not st["link"], f"две картинки — рядом миниатюр, архив — плашкой, ссылки file:// в тексте нет: {st}")
    # страница не получила ничего — пути отдаёт окно (dwNativeDrop)
    pg.evaluate("""() => { const dt = new DataTransfer(); dt.setData('text/uri-list', 'https://example.org/x');   // WebKitGTK: адресов страница не видит
      document.querySelector('#ed').dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true })); }""")
    pg.evaluate("() => window.dwNativeDrop(['/home/dewiar/отчёт.pdf'])"); pg.wait_for_timeout(500)
    ok(pg.evaluate("calls.some(c => c[0] === 'pad_attach_path' && c[1].path === '/home/dewiar/отчёт.pdf')"), "пути от окна (Linux) — во вкладку")
    ok(not errs, f"без ошибок на странице: {errs}")
    b.close()
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
