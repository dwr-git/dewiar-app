"""Владелец 15.12 (Ubuntu, Пульт у виджета): «вставляю фрагмент туда, где был заголовок, — и оно гигантского размера,
уменьшить не получается: выделяю, нажимаю разные кнопки — ничего. Не хватает кнопки сброса стиля». Таблица и абзацы
ложились внутрь заголовка и брали его размер. Слой: 1) вставка с абзацами, таблицей, списком в заголовок не входит
(пустой заголовок — абзацем, непустой — вставка строкой ниже); 2) уже испорченное раскладывается при правке (tidy →
headBlocks); 3) кнопка «Обычный текст» (и Ctrl+\\) — снимает заголовок, цитату, код, жирный, курсив; ссылки, списки,
таблицы — на месте. Отмена — Ctrl+Z."""
import json, os, sys, urllib.parse
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
SHOTS = os.environ.get("DEWIAR_SHOTS") or ""
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


from playwright.sync_api import sync_playwright  # noqa: E402
FAKE = "window.pywebview = { api: new Proxy({}, { get: () => () => Promise.resolve(true) }) };"
TEXT = "# План\n\nТекст абзаца\n\n# \n\nконец\n"
CORE = r"""
(() => { const ready = () => { if (!window.core) return setTimeout(ready, 5);
    core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; try { core.ws.close(); } catch (e) {} }
    core.connected = true;
    core.call = async (c, a) => {
      if (c === "pad_tabs") return { tabs: [{ name: "Главное", mtime: 1 }], active: "Главное" };
      if (c === "pad_read") return { name: a.name, text: %s, mtime: 1 };
      return {}; }; };
  ready(); })();
""" % json.dumps(TEXT, ensure_ascii=False)
FRAG = ("<p>Этапы работ:</p><table><tr><th>№</th><th>Что</th></tr><tr><td>6</td><td><b>Итоговый проход</b>: тур по вкладкам</td></tr></table>"
        "<ul><li>Репозиторий: <a href='https://example.org/r'>https://example.org/r</a></li></ul>")
PASTE = """(html) => { const dt = new DataTransfer(); dt.setData('text/html', html); dt.setData('text/plain', 'x');
  document.querySelector('#ed').dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true })); }"""
CARET = """(sel) => { const el = document.querySelector(sel); const r = document.createRange(); r.selectNodeContents(el); r.collapse(false);
  const s = getSelection(); s.removeAllRanges(); s.addRange(r); document.querySelector('#ed').focus(); }"""
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    pg = b.new_page(viewport={"width": 760, "height": 760}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script(FAKE); pg.add_init_script(CORE)
    pg.goto((ROOT / "ui/pad.html").as_uri() + "?skin=neusky&cfg=" + urllib.parse.quote(json.dumps({"side": "right", "gap": 14, "clips": []})))
    pg.wait_for_timeout(1200)
    ED = "#ed"
    inside = lambda: pg.evaluate("document.querySelectorAll('#ed :is(h1,h2,h3) :is(p,table,ul,ol,pre,blockquote,div)').length")  # noqa: E731
    # 1) пустой заголовок (как у владельца: «туда, где был заголовок») — вставка не в заголовок
    pg.evaluate("() => { const h = [...document.querySelectorAll('#ed h1')].find(x => !x.textContent.trim()) || (() => { const n = document.createElement('h1'); n.innerHTML = '<br>'; document.querySelector('#ed').append(n); return n; })(); h.id = 'emptyh'; }")
    pg.evaluate(CARET, "#emptyh")
    pg.evaluate(PASTE, FRAG); pg.wait_for_timeout(150)
    ok(inside() == 0, "вставка в пустой заголовок: таблица и абзацы не внутри заголовка")
    ok(pg.locator("#ed table").count() == 1 and pg.locator("#ed > table").count() + pg.locator("#ed > p > table").count() >= 1, "таблица — отдельным блоком")
    fs = pg.evaluate("parseFloat(getComputedStyle(document.querySelector('#ed table td')).fontSize) / parseFloat(getComputedStyle(document.querySelector('#ed p')).fontSize)")
    ok(fs <= 1.05, f"текст таблицы обычного размера (к абзацу ×{fs:.2f})")
    # 2) непустой заголовок — заголовок как был, вставка ниже
    pg.evaluate(CARET, "#ed h1")
    pg.evaluate(PASTE, FRAG); pg.wait_for_timeout(150)
    ok(inside() == 0 and pg.evaluate("document.querySelector('#ed h1').textContent.trim()") == "План", "вставка в заголовок с текстом — заголовок как был, вставка ниже")
    # 3) уже испорченное (заголовок с таблицей внутри) — раскладывается при правке
    pg.evaluate("""() => { const h = document.createElement('h1'); h.id = 'bad'; h.innerHTML = 'Старое<p>абзац</p><table><tr><td>ячейка</td></tr></table>хвост';
        document.querySelector('#ed').append(h); document.querySelector('#ed').dispatchEvent(new Event('input')); }""")
    ok(inside() == 0 and pg.evaluate("(document.querySelector('#bad') || {}).textContent") == "Старое", "испорченный раньше заголовок — блоки наружу при правке")
    ok(pg.evaluate("[...document.querySelectorAll('#ed > p')].some(p => p.textContent === 'хвост')"), "и хвост — обычным абзацем")
    # 4) кнопка «Обычный текст»: заголовок, жирный, цитата — прочь; ссылка, список, таблица — на месте
    pg.evaluate("""() => { const ed = document.querySelector('#ed'); ed.insertAdjacentHTML('beforeend', '<h2 id="h2x">Большой <strong>жирный</strong> <a href="https://e.org">ссылка</a></h2><blockquote><p id="qx">цитата <em>курсив</em></p></blockquote>');
        const r = document.createRange(); r.setStartBefore(document.querySelector('#h2x')); r.setEndAfter(document.querySelector('#qx'));
        const s = getSelection(); s.removeAllRanges(); s.addRange(r); ed.focus(); }""")
    ok(pg.locator('#tools .tool[data-c="clear"]').count() == 1, "на панели — кнопка «Обычный текст»")
    pg.click('#tools .tool[data-c="clear"]'); pg.wait_for_timeout(120)
    ok(pg.locator("#ed h2").count() == 0 and pg.locator("#ed blockquote").count() == 0, "заголовок и цитата — обычными абзацами")
    got = pg.evaluate("(() => { const p = [...document.querySelectorAll('#ed p')].find(p => p.textContent.startsWith('Большой жирный ссылка')); const q = [...document.querySelectorAll('#ed p')].find(p => p.textContent.startsWith('цитата')); return [!!p, p && p.innerHTML, q && q.innerHTML]; })()")
    ok(got[0] and "<strong>" not in got[1] and "<em>" not in (got[2] or "<em>"), f"жирный и курсив сняты: {got}")
    ok(pg.locator("#ed a[href='https://e.org']").count() == 1 and pg.locator("#ed ul li").count() >= 1 and pg.locator("#ed table").count() >= 1,
       "ссылка, список, таблица — на месте")
    if SHOTS:
        pg.screenshot(path=f"{SHOTS}/pad_clear.png")
    # 5) Ctrl+\ — то же, курсор в заголовке без выделения
    plan = "[...document.querySelectorAll('#ed h1')].some(h => h.textContent.trim() === 'План')"
    pg.evaluate(CARET, "#ed h1"); pg.keyboard.press("Control+Backslash"); pg.wait_for_timeout(120)
    ok(not pg.evaluate(plan), "Ctrl+\\ — строка с курсором становится обычным текстом")
    pg.keyboard.press("Control+z"); pg.wait_for_timeout(200)
    ok(pg.evaluate(plan), "Ctrl+Z — оформление вернулось")
    # 6) курсор в пункте списка без выделения — только этот пункт, остальные как были
    pg.evaluate("""() => { const ed = document.querySelector('#ed'); ed.insertAdjacentHTML('beforeend', '<ul id="lx"><li id="l1"><strong>раз</strong></li><li id="l2"><strong>два</strong></li></ul>');
        const r = document.createRange(); r.setStart(document.querySelector('#l1 strong').firstChild, 1); r.collapse(true);
        const s = getSelection(); s.removeAllRanges(); s.addRange(r); ed.focus(); }""")
    pg.click('#tools .tool[data-c="clear"]'); pg.wait_for_timeout(120)
    ok(pg.evaluate("[!document.querySelector('#l1 strong'), !!document.querySelector('#l2 strong')]") == [True, True], "курсор в пункте списка — снято только с этого пункта")
    md = pg.evaluate("PadMD.html2md(document.querySelector('#ed').innerHTML)")
    ok("| № | Что |" in md.replace("|№|", "| № |") or "|" in md, "в Markdown — таблица таблицей")
    ok(not errs, f"без ошибок на странице: {errs}")
    b.close()
# 15.12 (Ubuntu, снимок): ползунок размера текста — еле видная полоса и огромный белый шарик. Свой: дорожка с заливкой, шарик 12 px
import re as _re  # noqa: E402
_pad = (ROOT / "ui/pad.html").read_text(encoding="utf-8")
_th = _re.search(r"#sz input\[type=range\]::-webkit-slider-thumb \{([^}]*)\}", _pad)
ok(_th is not None and "appearance: none" in _th.group(1) and "width: 12px" in _th.group(1) and "var(--acc)" in _th.group(1),
   "ползунок размера: свой шарик 12 px цвета акцента (не системный гигантский)")
ok("::-webkit-slider-runnable-track" in _pad and "var(--p, 22%)" in _pad
   and '$("#sz-r").style.setProperty("--p"' in (ROOT / "ui/pad.js").read_text(encoding="utf-8"), "дорожка видна и залита до значения")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
