"""30.11 (владелец): 1) «Вижн» (тёплое серое стекло) — в студии плохо читается; «тему в тёмно-синих, как редактор у
виджета» — на месте «Вижн» (тот же id: кто его выбрал, получит новую) «Полночь»: глубокий сине-чёрный, как блокнот;
тем в списке не прибавилось. 2) Значок открытого блокнота в виджете — синим акцентом («цвет ссылок, приелся», на
«Вижн» сливался) — теперь цветом значков нижней панели и спокойной подложкой. Студия «Полночь» — все 56 разделов читаются
(tests/contrast1018_test.py с DEWIAR_VIVID="vision")."""
import os
import re
import sys
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


js = (ROOT / "ui/assets/skins.js").read_text(encoding="utf-8")
css = (ROOT / "ui/assets/skins.css").read_text(encoding="utf-8")
ok('{ id: "vision", name: "Полночь"' in js and "Вижн" not in js, "«Вижн» → «Полночь» (тот же id)")
ok(len(re.findall(r'\{ id: "', js)) == 24, f"тем в списке столько же (1.2.9 — плюс «Нефрит»; 1.1.50: 27 − 8 неудачных, 1.1.66 — «Ночной» вернули, №1399; №1450 — ещё три): {len(re.findall(r'{ id: \"', js))}")
blk = css[css.find("html body.skin-vision > #card"):css.find("\n.skin-vision {")]
ok("#a49d94" not in css and "#101117" in blk and "rgba(72,76,112" in blk and "grain" not in blk, "фон — как «Пульт»: графит с сиреневым отсветом, без зерна и тёплого серого")
hud = (ROOT / "ui/hud.html").read_text(encoding="utf-8")
m = re.search(r"#b-pad\.on, #b-play\.on \{([^}]*)\}", hud)
ok(m and "var(--accent" not in m.group(1) and "var(--ink" in m.group(1), "открытый блокнот — цветом значков, не акцентом")
th = (ROOT / "ui/studio/theme.css").read_text(encoding="utf-8")
# 1.1.89 «Заметки»: светлых кнопок-фильтров («Все») больше нет — выбранный раздел слева подсвечен акцентом поверх фона темы
# (текст — цветом темы), а не светлой плашкой, на которой тёмным темам нужен был свой цвет текста
scss = (ROOT / "ui/studio/studio.css").read_text(encoding="utf-8")
ok("nt-fc" not in (ROOT / "ui/studio/notes.js").read_text(encoding="utf-8") and ".nt-sec.on { background: color-mix(in srgb, var(--accent) 15%, transparent)" in scss,
   "студия на тёмных темах: выбранный раздел заметок читается (подсветка акцентом, текст — цветом темы)")
# владелец 30.11: «первым рядом — 5 дизайнов: Небесный, Полночь, Фирменная, Туманность, Сияние — они самые главные»
sk = (ROOT / "ui/assets/skins.js").read_text(encoding="utf-8")
first = re.findall(r'\{ id: "(\w+)", name: "[^"]+", group: "([^"]+)"', sk)
ok([i for i, _ in first[:6]] == ["neusky", "vision", "brand", "neon", "nebula", "aurora"] and {g for _, g in first[:6]} == {"Главные"}
   and all(g != "Главные" for _, g in first[6:]), f"в «Оформлении» первым рядом — главные темы, «Неон» сразу после «Фирменной» (01.12): {first[:7]}")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
