"""«Образы из частиц» в виджете — эталон (владелец 01.12, утренняя сводка на 1.1.9: «просто прекрасно!!! Важно это не
испортить, очень уж удачно особенно визуализация получается»). Вид держат три вещи: движок частиц
(ui/assets/holo/morph-core.js), выбор и показ образов (ui/assets/holo.js) и его место в виджете (строки ui/hud.html с
«holo»). Проверка — «растяжка»: любое их изменение замечается. Менять только по просьбе владельца или исправляя
ошибку; тогда — посмотреть виджет глазами (сводка, погода, вопрос «почему») и обновить отпечатки ниже с причиной.
Новые образы в библиотеку (holo/lib.js) — можно. «Образы» (scene.js) — тоже эталон (владелец 01.12: «восторг… не сломать»):
код сценариев под отпечатком, стиль кнопок — нет."""
import hashlib, os, re, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
KEEP = {  # файл → отпечаток (01.12, 1.1.12 = вид 1.1.9; в holo.js с 1.1.10 добавлены только _news/_weather для «Образов»)
    "ui/assets/holo/morph-core.js": "1c015fd47a175c5c92ae22057f97d60387f1ff6eca19ace4baaea4ee8bc00cfb",   # 01.12, 23:00: + деталь field (точки от генератора — «Космос»); motion eq и setBands; прежние образы не тронуты (снимки сверены)
    "ui/assets/holo.js": "6027443644617ad3715786858e4659a5364bd81d9c69fa00944c3a7dc4bd6783",
    "ui/hud.html#holo": "f6665b327304480f9d00ad1b04f416da6cc2ff448bf437cb4c3657f29eb1ebde",
    # «Образы» (1.1.10; владелец 01.12, утро: «как оно под Радар показывает новости и погоду… просто восторг, эстетическое
    # удовольствие!!! теперь не сломать это»): сценарии, Радар, «Сны», погода — код scene.js без строк стиля (кнопки и
    # отступы подправлять можно)
    "ui/assets/scene.js!code": "66c8d6ca326258382e34dbe5e2d41935c63cd6458074cd90d02cb03224c62b74",   # 01.12, 23:00: «Музыка» до идеала — эквалайзер и плазма своими холстами (sceneviz.js), «Космос» из генераторов, набор образов без невнятных, «Сама» по умолчанию и погода, картинку можно перетащить (снимки сверены)
}
fails = []
for name, want in KEEP.items():
    f, _, part = name.partition("#")
    f, _, code = f.partition("!")
    text = (ROOT / f).read_text(encoding="utf-8")
    if part:
        text = "\n".join(l for l in text.splitlines() if part in l)
    if code:                                             # без строк стиля: "….sc-x{…}" + — только код сценариев
        text = "\n".join(l for l in text.splitlines() if not re.match(r'^\s*"[^"]*"\s*\+?\s*$', l))
    got = hashlib.sha256(text.encode()).hexdigest()
    good = got == want
    print(("✅ " if good else "❌ ") + f"{name}: {'как в эталоне' if good else 'изменён — вид образов в виджете мог поменяться: посмотреть глазами и обновить отпечаток (' + got + ')'}")
    if not good:
        fails.append(name)
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
