"""Сверка слоёв между собой (09.12, владелец: «сколько ещё этих дыр и в скольких слоях?»). У каждого слоя свой набор фраз
(data/*_phrases.json), и каждый проверялся сам по себе: «Заметки» (1.1.62) забирали «запиши в расходы», «Музыка» (1.1.63) —
«поставь будильник на 6:30» и «поставь в дела …». Здесь — каждая фраза каждого набора через все четыре разбора: её берёт
только свой слой (компьютер; телефон — те же разборы, сверка в *_layer*_test). Плюс классы из живой речи пакетов
(tools/speech_audit.py), пересказанные своими словами: чужой слой их не берёт."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
sys.path.insert(0, str(ROOT / "tools"))
from speech_audit import claims  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


D = ROOT / "data"
sets = {"money": [p["say"] for p in json.loads((D / "money_phrases.json").read_text(encoding="utf-8"))["phrases"] if p["want"]],
        "notes": [p["say"] for p in json.loads((D / "notes_phrases.json").read_text(encoding="utf-8"))["phrases"] if p["want"]],
        "dela": [p["say"] for p in json.loads((D / "dela_phrases.json").read_text(encoding="utf-8"))["phrases"] if p.get("want")],
        "music": [p["say"] for p in json.loads((D / "music_phrases.json").read_text(encoding="utf-8"))["phrases"]
                  if p["want"].get("parse") or p["want"].get("control")]}
bad = []
for layer, says in sets.items():
    for s in says:
        other = sorted({x.split(":")[0] for x in claims(s)} - {layer})
        if other:
            bad.append((layer, s, other))
ok(not bad, f"{sum(map(len, sets.values()))} фраз четырёх наборов — каждую берёт только свой слой: {bad[:6]}")

# живая речь (пересказ классов из пакетов 09.12): не музыка, не заметка — чужой слой не берёт
NOT_MUSIC = ["поставь будильник на 6:30", "поставь таймер на 10 минут", "поставь в дела на 17:45 сделать картинки",
             "поставь мне задачу на сегодня", "включи фильм Король Лев", "включи урок день 6", "включи режим изучения английского",
             "включи YouTube", "поставь ещё раз напоминание на 4:00", "включи плагин Кухня"]
ok(all(not any(x.startswith("music") for x in claims(s)) for s in NOT_MUSIC),
   f"«Музыка» не берёт будильники, дела, фильмы и уроки: {[s for s in NOT_MUSIC if any(x.startswith('music') for x in claims(s))]}")
MUSIC = ["включи Кино", "включи кино группа крови", "включи киношную музыку", "найди и включи трек Royal Hunt"]
ok(all(any(x.startswith("music") for x in claims(s)) for s in MUSIC),
   f"а группа «Кино» и «найди и включи трек» — «Музыка»: {[s for s in MUSIC if not any(x.startswith('music') for x in claims(s))]}")
NOT_NOTE = ["Запиши в расходы", "запиши в доход 200 рублей", "Запиши пожалуйста в мои расходы 1 руб 60 коп купил пирожные",
            "запиши расход 1.000", "запиши трату"]
ok(all(not any(x.startswith("notes") for x in claims(s)) for s in NOT_NOTE),
   f"«Заметки» не берут траты и доходы: {[s for s in NOT_NOTE if any(x.startswith('notes') for x in claims(s))]}")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
