"""Сейф → секретная страница: пустые строки — как написал человек (07.12, владелец: «куда пропадают переходы на следующую
строку? Очень неудобно, что на секретных страницах нет форматирования»). Общий ui/assets/secretpage.js — студия и телефон.
Было: правило .sp-p { margin: 0 } перебивало отступ абзаца — четыре строки шли подряд, как одна.
Класс: одна пустая строка — отступ абзаца, две и три — заметно больше; строки без пустой — вплотную (один абзац); то же для
рядов «подпись: значение» (пустая строка — новая группа) и списков; первая строка — без отступа сверху; ряды и секреты
по-прежнему точками."""
import os, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


TEXT = ("Первый абзац\n\nВторой абзац через строку\nТретий абзац\n\n\nЧетвертый абзац через 2 строки\n\n"
        "Логин: misha\nПароль: Qw7!x9zz\n\n\nПочта: a@b.c\n\n- пункт\n- два")
d = Path(tempfile.mkdtemp())
(d / "secretpage.js").write_text((ROOT / "ui/assets/secretpage.js").read_text(encoding="utf-8"), encoding="utf-8")
(d / "p.html").write_text('<!doctype html><meta charset="utf-8"><body style="font-family:sans-serif;width:700px">'
                          '<div id="v"></div><script src="secretpage.js"></script></body>', encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto((d / "p.html").as_uri())
    r = pg.evaluate("""(t) => { const r = SecretPage.render(t); const v = document.getElementById('v'); v.innerHTML = r.html;
      const top = (el) => el.getBoundingClientRect().top, bot = (el) => el.getBoundingClientRect().bottom;
      const k = [...v.querySelector('.sp').children];
      return { n: k.length, cls: k.map(e => e.className), gaps: k.slice(1).map((e, i) => Math.round(top(e) - bot(k[i]))),
               first: Math.round(top(k[0]) - top(v)), lh: parseFloat(getComputedStyle(k[0]).lineHeight),
               secret: v.textContent.includes('Qw7!x9zz') }; }""", TEXT)
    g = r["gaps"]
    ok(r["n"] == 6, f"блоки: абзац, абзац (две строки вместе), абзац, ряды, ряды, список: {r['cls']}")
    ok(r["first"] == 0, f"первая строка — без отступа сверху: {r['first']}")
    ok(g[0] >= 12, f"одна пустая строка — видимый отступ абзаца (было 0): {g[0]} px")
    ok(g[1] >= g[0] + r["lh"] * 0.8, f"две пустые строки — заметно больше одной: {g[1]} px против {g[0]} px")
    ok(g[2] >= 12 and g[3] >= g[1] - 2, f"пустая строка между рядами — новая группа с отступом: {g[2]}, {g[3]} px")
    ok("sp-kvs" in r["cls"][3] and "sp-kvs" in r["cls"][4] and "sp-ul" in r["cls"][5], "ряды — группами, список — списком")
    ok(not r["secret"], "пароль по-прежнему точками")
    ok(not errs, f"без ошибок: {errs[:2]}")
    b.close()
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
