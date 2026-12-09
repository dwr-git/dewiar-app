"""Сверка слоёв на живой речи (09.12, владелец: «ткну пальцем в первую же функцию — 5 ошибок за раз; сколько ещё дыр и в
скольких слоях?»). Наборы фраз слоёв пишем мы сами — и они проходят на 100 %, а люди говорят иначе. Здесь — настоящие
просьбы людей из пакетов разработчика (строки «❓ …» журналов: то, что ушло модели, мимо слоёв программы):

    python3 tools/speech_audit.py <папка с распакованными пакетами> [--show money:model,notes:other …]

Для каждой просьбы — какой слой её заявляет сейчас (Деньги, Заметки, Дела, Музыка) и на что она похожа по словам. Итог:
  <слой>:ours  — похожа на слой и слой её берёт (раньше уходила модели — теперь программа);
  <слой>:model — похожа, но слой не берёт (кандидат в класс фраз — или правильно отдана модели: вопрос, жалоба);
  <слой>:other — похожа на один слой, а берёт другой (ошибка разбора — смотреть всегда);
  collision    — берут два слоя сразу.
Сами фразы людей в репозиторий не кладём (личное): в наборы слоёв — классы, пересказанные своими словами."""
import argparse
import collections
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
import capture  # noqa: E402
import money  # noqa: E402
import music  # noqa: E402
import when  # noqa: E402

LOOKS = {"money": r"руб|потрат|купил|расход|трат[уы]|заплат|оплатил|доход|\bчек",
         "dela": r"напомни|будильник|таймер|разбуди",
         "notes": r"запиши|заметк|в список|списке|вычеркни",
         "music": r"включи (?:радио|музык|песн|трек)|радио|музык|трек|пауз|следующ"}


def claims(t):
    out = []
    try:
        r = money.parse(t, "BYN")
        if r and r["op"] != "query":
            out.append("money:" + r["op"])
    except Exception:  # noqa: BLE001
        pass
    try:
        c = capture.parse(t)
        if c:
            out.append("notes:" + c["op"])
    except Exception:  # noqa: BLE001
        pass
    try:
        if when.parse(t):
            out.append("dela")
    except Exception:  # noqa: BLE001
        pass
    try:
        p = music.parse(t, False, False) or music.control(t)
        if p:
            out.append("music:" + str(p.get("op") if isinstance(p, dict) else p))
    except Exception:  # noqa: BLE001
        pass
    return out


def asks(folder):
    seen = {}
    for f in Path(folder).rglob("*.txt"):
        if "reports" not in f.parts:
            continue
        for ln in f.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.search(r"❓ (.+?)(?: → [^→]+)?$", ln)
            if m:
                t = re.sub(r"\s*\[приложено:.*$", "", m.group(1).strip())
                if 2 <= len(t) <= 200 and not t.startswith("("):
                    seen.setdefault(t, None)
    return list(seen)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--show", default="", help="через запятую: money:other, notes:model, collision …")
    a = ap.parse_args()
    qs = asks(a.folder)
    stat, ex = collections.Counter(), collections.defaultdict(list)
    for t in qs:
        low, c = t.lower(), claims(t)
        layers = {x.split(":")[0] for x in c}
        if len(layers) > 1:
            stat["collision"] += 1
            ex["collision"].append((t, c))
        for b, rx in LOOKS.items():
            if not re.search(rx, low):
                continue
            k = f"{b}:ours" if b in layers else f"{b}:other" if layers else f"{b}:model"
            stat[k] += 1
            ex[k].append((t, c))
    print(f"просьб, ушедших модели (уникальных): {len(qs)}")
    for k in sorted(stat):
        print(f"  {k:14} {stat[k]}")
    for k in [x.strip() for x in a.show.split(",") if x.strip()]:
        print(f"\n== {k}")
        for t, c in ex.get(k, []):
            print(f"  «{t[:120]}» → {c}")


if __name__ == "__main__":
    main()
