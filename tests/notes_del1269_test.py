"""№1269 (02.12): «Мои файлы» → «Заметки»: «при удалении заметки остаётся пустое поле и его никак не закрыть».
Плитками заметка открывается окном поверх списка (.nt-cols.open); удаление очищало окно, но не закрывало его — пустая
панель без «×». Теперь удаление закрывает окно (ntCloseTile) и плитками, и списком."""
import os, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


NOW = time.time()
NOTES = [{"path": f"Заметки/Идея {i}.md", "title": f"Идея {i}", "mtime": NOW - i, "folder": "", "snippet": "текст", "att": 0, "img": "", "tags": [],
          "color": "", "pinned": False, "archived": False, "locked": False} for i in (1, 2, 3)]
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    pg = b.new_page(viewport={"width": 1400, "height": 900}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script("window.pywebview = { api: new Proxy({}, { get: () => () => Promise.resolve('') }) }; try { localStorage.removeItem('nt_sort'); } catch (e) {}")
    pg.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); pg.wait_for_timeout(900)
    pg.evaluate("""(notes) => { window._notes = notes; window.ask = () => Promise.resolve(true);
      core.call = (c, a) => {
        if (c === 'notes_list') return Promise.resolve(_notes);
        if (c === 'ws_read') return Promise.resolve({ path: a.path, text: '# ' + a.path.split('/').pop().replace('.md', '') + '\\n\\nтекст\\n', mtime: Date.now() / 1000 });
        if (c === 'ws_delete') { _notes = _notes.filter(n => n.path !== a.path); return Promise.resolve(true); }
        return Promise.resolve({}); };
      $('nav button[data-p="notes"]').click(); }""", NOTES)
    pg.wait_for_timeout(600)
    for mode in ("grid", "list"):
        pg.click(f'#nt-vw [data-v="{mode}"]'); pg.wait_for_timeout(400)
        pg.locator("#nt-list [data-p]").first.click(); pg.wait_for_timeout(500)
        opened = pg.evaluate("!!document.querySelector('#nt-view #nt-del')")
        pg.click("#nt-del"); pg.wait_for_timeout(500)
        st = pg.evaluate("""() => ({ open: document.querySelector('.nt-cols').classList.contains('open'), view: document.querySelector('#nt-view').innerHTML.trim(),
                                    left: document.querySelectorAll('#nt-list [data-p]').length })""")
        if mode == "grid":
            ok(opened and not st["open"] and not st["view"], f"плитками: после «Удалить» окно поверх закрыто, пустого поля нет: {st['open']}, {st['left']}")
        else:
            ok(opened and not st["open"] and ("Идея" in st["view"] or not st["view"]), f"списком: справа — следующая заметка, не пустое поле: {st['view'][:80]!r}")
    ok(pg.evaluate("document.querySelectorAll('#nt-list [data-p]').length") == 1, "две заметки удалены, третья на месте")
    b.close()
ok(not errs, f"без ошибок на странице: {errs[:3]}")
print("ИТОГ:", "всё прошло" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
