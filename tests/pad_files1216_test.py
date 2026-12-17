"""1.1.92, владелец (16.12, Пульт — «очень много работаю в редакторе у виджета»): «для идеала не хватает возможности
прикреплять архивы прямо внутри редактора… он бы отображался, нажимаем и скачиваем… и изображения прямо кучей вставлять,
чтобы маленькими миниатюрами». Теперь:
1. Любой файл (бросить, вставить, кнопка) — во «Вложения» вкладки, в тексте плашка «📎 имя · размер»: щелчок — открыть
   программой системы (исполняемое — только в папке), правая кнопка — показать в папке. Файл до 20 МБ, картинка — до 12.
2. Несколько картинок сразу — один ряд миниатюр («![a](…) ![b](…)» одной строкой), щелчок — крупно; одна — как раньше.
3. Markdown туда-обратно без потерь; телефон и «Заметки» студии узнают строку из нескольких вложений и собирают её обратно
   одной строкой (иначе на телефоне — сырой Markdown, а в студии ряд рассыпался бы)."""
import base64, json, os, re, subprocess, sys, tempfile, urllib.parse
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
os.environ["DEWIAR_WORKSPACE_DIR"] = str(tmp / "ws")
os.environ["DEWIAR_WORKSPACE"] = str(tmp / "ws")
import settings as ST  # noqa: E402
import workspace as W  # noqa: E402
import pad as PD  # noqa: E402
import export as X  # noqa: E402

# ---------- 1. ядро: файл во вкладку, размер, открыть ----------
s = ST.Settings(tmp / "s.json")
shared = []
P = PD.Pad(W.Workspace(s), s, share=lambda rel, paths: shared.append(paths))
P.tabs()
b64 = lambda data: "data:application/octet-stream;base64," + base64.b64encode(data).decode()
r = P.attach("Главное", "скрины (замечания).zip", b64(b"PK\x03\x04" + b"x" * 5000))
ok(r["line"].startswith("📎 [скрины (замечания).zip](Вложения/") and not r["image"] and r["size"] == 5004,
   f"архив — плашкой «📎 [имя](Вложения/…)», с размером: {r['line']}, {r.get('size')}")
link = re.search(r"\]\(([^)]+)\)", r["line"]).group(1)
ok("%20" in link and "%28" in link and " " not in link, f"скобки и пробелы в ссылке закодированы (не рвут Markdown): {link}")
ok(shared and shared[-1] == [r["path"]], "файл — своим устройствам, как картинки")
info = P.info([link, "Вложения/нет-такого.zip", "../секрет.txt"])
ok(info[link] == {"size": 5004, "name": "скрины (замечания).zip"} and info["Вложения/нет-такого.zip"] is None and info["../секрет.txt"] is None,
   f"размеры плашек: есть — байты, нет (ещё едет) — None, чужой путь — None: {info}")
opened = []
X.open_file = lambda p: opened.append(("open", Path(p).name))
X.reveal = lambda p: opened.append(("folder", Path(p).name))
P.open(link); P.open(link, folder=True)
ok(opened == [("open", "скрины (замечания).zip"), ("folder", "скрины (замечания).zip")], f"щелчок — открыть, правая — в папке: {opened}")
for bad in ("../../.ssh/id_rsa", "Вложения/../../s.json", "/etc/passwd", "Вложения/x.exe:a.pdf", "./../Вложения/x"):
    try:
        P.open(bad); ok(False, f"чужой путь «{bad}» — открылся!")
    except (PD.PadError, W.WorkspaceError, ValueError):
        ok(True, f"чужой путь «{bad}» — отказ")
try:
    P.attach("Главное", "большой.zip", b64(b"x" * (21 * 1048576))); ok(False, "файл больше 20 МБ лёг")
except PD.PadError as e:
    ok("20 МБ" in str(e), f"файл больше 20 МБ — понятный отказ: {e}")
# ревью 1.1.92: файл без расширения — не «картинка .png»; ` в имени — убран (рвал плашку)
for nm, want in (("Makefile", "📎 [Makefile](Вложения/Makefile)"), ("LICENSE", "📎 [LICENSE](Вложения/LICENSE)"), ("отчёт.докс", "📎 [отчёт.докс]("), ("a`b`c.zip", "📎 [a b c.zip](")):
    rr = P.attach("Главное", nm, b64(b"data"))
    ok(rr["line"].startswith(want) and not rr["image"], f"«{nm}» — плашкой, с настоящим расширением: {rr['line']}")
rr = P.attach("Главное", "", b64(b"\x89PNG" + b"0" * 50))
ok(rr["image"] and ".png)" in rr["line"], f"снимок из буфера без имени — картинка .png, как раньше: {rr['line']}")
r2 = P.attach("Главное", "фото.png", b64(b"\x89PNG" + b"0" * 100))
ok(r2["image"] and r2["line"].startswith("![фото]("), "картинка — как раньше, «![имя](…)»")
src = (ROOT / "core/commands_files.py").read_text(encoding="utf-8")
ok('cmd == "pad_info"' in src and 'cmd == "pad_open"' in src, "команды студии pad_info и pad_open")

# ---------- 2. Пульт: туда-обратно, вставка кучи, плашка ----------
from playwright.sync_api import sync_playwright  # noqa: E402
PNG = base64.b64encode(bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360f8cfc0000003010100c9fe92ef0000000049454e44ae426082")).decode()
MD = "# Замечания\n\nПункт первый — смотри скрины.\n\n📎 [скрины (2).zip](Вложения/скрины%20%282%29.zip)\n\n![a](Вложения/a.png) ![b](Вложения/b.png)\n\nКонец.\n"
PAD_CORE = r"""(() => { window.calls = []; window.n = 0; const ready = () => { if (!window.core) return setTimeout(ready, 5);
  core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; try { core.ws.close(); } catch (e) {} } core.connected = true;
  core.call = async (c, a) => { calls.push([c, a]); if (c === "pad_tabs") return { tabs: [{ name: "Главное", mtime: 1 }], active: "Главное" };
    if (c === "pad_file") return { url: "data:image/png;base64,PNGB64" };
    if (c === "pad_info") return Object.fromEntries(a.links.map(l => [l, /нет/.test(l) ? null : { size: 4404019, name: decodeURIComponent(l.split("/").pop()) }]));
    if (c === "pad_attach") { n++; const img = /\.png$/.test(a.filename); const l = "Вложения/" + encodeURIComponent(a.filename);
      return { line: img ? `![${a.filename}](${l})` : `📎 [${a.filename}](${l})`, image: img, size: 4404019 }; }
    if (c === "pad_write") { window.wrote = a.text; return { mtime: 2 }; }
    if (c === "pad_read") return { name: a.name, text: MDTEXT, mtime: 1 }; return {}; };
  setTimeout(() => core.emit("hello", { settings: { ui: { skin: "vision" } }, status: { state: "idle" } }), 150); }; ready(); })();""".replace("MDTEXT", json.dumps(MD)).replace("PNGB64", PNG)
FAKE = "window.pywebview = { api: { scene_pic: (src, name) => { window.scenePic = [src, name]; return Promise.resolve(true); } } };"
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    pg = b.new_page(viewport={"width": 760, "height": 1000}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort())
    pg.add_init_script(FAKE); pg.add_init_script(PAD_CORE)
    pg.goto((ROOT / "ui/pad.html").as_uri() + "?skin=vision&cfg=" + urllib.parse.quote(json.dumps({"side": "right", "gap": 14, "clips": []})))
    pg.wait_for_timeout(2500)
    rt = pg.evaluate("(md) => PadMD.html2md(PadMD.md2html(md))", MD)
    ok(rt == MD, f"Markdown с плашкой и рядом миниатюр — туда-обратно без потерь:\n{rt}")
    ok(pg.evaluate("(md) => PadMD.md2html(md)", "📎 [x](https://e.com/a.zip)").count("pfile") == 0, "«📎 [x](https://…)» — обычная ссылка, не плашка")
    ok(pg.evaluate("(md) => PadMD.md2html(md)", "![a](Вложения/a.png)\n![b](Вложения/b.png)").count("pgal") == 0, "картинки на разных строках — как раньше, не ряд")
    for odd in ("📎 [`x`.zip](Вложения/x.zip)\n", "`📎 [a](Вложения/a.zip)` и текст\n", "- пункт 📎 [п.pdf](Вложения/%D0%BF.pdf) в строке\n"):
        ok(pg.evaluate("(md) => PadMD.html2md(PadMD.md2html(md))", odd) == odd, f"туда-обратно: {odd!r}")
    lost = pg.evaluate("() => PadMD.html2md('<p class=\"pgal\"><img data-src=\"Вложения/a.png\"> подпись <img data-src=\"Вложения/b.png\"></p>')")
    ok("подпись" in lost, f"набранное между миниатюрами не теряется (ревью): {lost!r}")
    xss = pg.evaluate("(md) => PadMD.md2html(md)", '📎 [a" onmouseover="alert(1)](Вложения/x.zip)')
    ok('onmouseover="' not in xss, f"имя файла экранировано: {xss[:160]}")
    st = pg.evaluate("""() => { const f = document.querySelector('#ed .pfile'), g = document.querySelector('#ed p.pgal');
      const im = g ? [...g.querySelectorAll('img')].map(i => i.getBoundingClientRect().height) : [];
      return { name: f && f.querySelector('.pf-n').textContent, size: f && f.querySelector('.pf-s').textContent, ce: f && f.getAttribute('contenteditable'),
               n: im.length, h: im, wide: document.querySelector('#ed').getBoundingClientRect().width }; }""")
    ok(st["name"] == "скрины (2).zip" and st["size"] == "4,2 МБ" and st["ce"] == "false", f"плашка в листе: имя, размер, цельная: {st}")
    ok(st["n"] == 2 and all(0 < h <= 100 for h in st["h"]), f"ряд миниатюр — две плитки высотой не больше 96 px: {st['h']}")
    ok(pg.evaluate("document.querySelector('#ed .pfile').title").startswith("скрины (2).zip — открыть"), "в подсказке плашки — настоящее имя файла")
    pg.click("#ed .pfile")
    pg.dblclick("#ed .pfile")
    ok(pg.evaluate("calls.filter(c => c[0] === 'pad_open').length") == 2, "двойной щелчок по плашке — файл открывается один раз (щелчок + двойной = 2)")
    pg.evaluate("calls.splice(0, calls.length)")
    pg.click("#ed .pfile")
    pg.click("#ed .pfile", button="right")                     # 17.12: правая — меню файла («Показать в папке» — в нём)
    pg.click("[data-act=fildir]")
    op = pg.evaluate("calls.filter(c => c[0] === 'pad_open').map(c => [c[1].link, c[1].folder])")
    ok(op == [["Вложения/скрины%20%282%29.zip", False], ["Вложения/скрины%20%282%29.zip", True]], f"щелчок — открыть, меню → «Показать в папке»: {op}")
    pg.click("#ed p.pgal img")
    pg.dblclick("#ed p.pgal img")
    ok(pg.evaluate("!!window.scenePic"), "миниатюра — двойной щелчок крупно, как у картинки")
    # вставили кучу: три картинки и архив
    pg.evaluate("() => { const ps = document.querySelectorAll('#ed p'); const l = ps[ps.length - 1]; const r = document.createRange(); r.selectNodeContents(l); r.collapse(false); getSelection().removeAllRanges(); getSelection().addRange(r); }")
    pg.evaluate("""async (png) => { const bin = Uint8Array.from(atob(png), c => c.charCodeAt(0));
      const fs = ['s1.png', 's2.png', 's3.png'].map(n => new File([bin], n, { type: 'image/png' })).concat([new File([new Uint8Array(10)], 'отчёт.pdf', { type: 'application/pdf' })]);
      const dt = new DataTransfer(); fs.forEach(f => dt.items.add(f));
      document.querySelector('#ed').dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true })); }""", PNG)
    pg.wait_for_timeout(1500)
    st = pg.evaluate("() => ({ gal: [...document.querySelectorAll('#ed p.pgal')].map(p => p.querySelectorAll('img').length), files: [...document.querySelectorAll('#ed .pfile .pf-n')].map(x => x.textContent), w: window.wrote || '' })")
    ok(st["gal"] == [2, 3], f"три картинки сразу — новый ряд миниатюр: {st['gal']}")
    ok(st["files"] == ["скрины (2).zip", "отчёт.pdf"], f"PDF — плашкой: {st['files']}")
    pg.wait_for_timeout(1500)
    w = pg.evaluate("window.wrote || ''")
    ok("![](Вложения/s1.png) ![](Вложения/s2.png) ![](Вложения/s3.png)" in w and "📎 [отчёт.pdf](Вложения/" in w,
       f"в файл вкладки — ряд одной строкой и плашка: {w[-260:]}")
    # убрали из ряда две — осталась одна: обычная картинка
    pg.evaluate("() => { const g = document.querySelectorAll('#ed p.pgal')[1]; const ims = g.querySelectorAll('img'); PadImg.remove(ims[0]); PadImg.remove(g.querySelectorAll('img')[0]); }")
    ok(pg.evaluate("document.querySelectorAll('#ed p.pgal').length") == 1, "в ряду осталась одна картинка — уже не ряд")
    ok(not errs, f"без ошибок на странице: {errs}")
    b.close()

# ---------- 3. телефон и «Заметки» студии узнают строку из нескольких вложений ----------
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
rx = re.search(r"const NOTE_LINK_LINE = (/.*?/gm);", app).group(1)
notes = (ROOT / "ui/studio/notes.js").read_text(encoding="utf-8")
cut = notes[notes.index("const NT_LINK ="):notes.index("const ntCompose")]
compose = re.search(r"const ntCompose = .*", notes).group(0)
cnt = re.search(r"const noteAttCount = .*", app).group(0)
JS = f"""
const NOTE_LINK_LINE = {rx};
const t = "Текст\\n\\n![a](Вложения/a.png) ![b](Вложения/b.png)\\n📎 [x.zip](Вложения/x.zip)\\n![c](https://e.com/c.png) ![d](Вложения/d.png)\\n";
const hid = t.replace(NOTE_LINK_LINE, "").replace(/\\n{{3,}}/g, "\\n\\n").trim();
{cut}
{compose}
const d = ntParse("Заметки/Блокнот/Главное.md", "# Главное\\n\\nПункт\\n\\n![a](Вложения/a.png) ![b](Вложения/b.png)\\n📎 [x.zip](Вложения/x.zip)\\n");
const back = ntCompose(d);
d.att.splice(0, 1);
const noteLinks = (t) => (String(t || "").match(NOTE_LINK_LINE) || []).map(x => x.trim());
{cnt}
console.log(JSON.stringify({{ hid, links: t.match(NOTE_LINK_LINE), n: d.att.length + 1, back, after: ntCompose(d), cnt: noteAttCount({{ text: t }}) }}));
"""
res = subprocess.run(["node", "-e", JS], capture_output=True, text=True)
if res.returncode:
    print(res.stderr[-1500:])
out = json.loads(res.stdout)
ok(out["hid"] == "Текст\n\n![c](https://e.com/c.png) ![d](Вложения/d.png)", f"телефон прячет из текста и ряд, и плашку (сетевая картинка остаётся): {out['hid']!r}")
ok(out["links"] == ["![a](Вложения/a.png) ![b](Вложения/b.png)", "📎 [x.zip](Вложения/x.zip)"], f"и возвращает их строками как были: {out['links']}")
ok(out["n"] == 3 and "![a](Вложения/a.png) ![b](Вложения/b.png)\n📎 [x.zip](Вложения/x.zip)" in out["back"],
   f"студия: три вложения, ряд собирается обратно одной строкой: {out['back']!r}")
ok("![b](Вложения/b.png)\n📎 [x.zip]" in out["after"], f"убрали одну картинку из ряда — остальное на месте: {out['after']!r}")
ok(out["cnt"] == 3, f"телефон считает вложения по ссылкам, не по строкам: {out['cnt']}")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
