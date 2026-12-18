"""№1517 (18.12, Роман, MAX): утренняя сводка в мессенджере кончалась «Открыть подробнее в «Радаре»?», на «открой по пинаеву»
Лира не открыла ничего (из чата и нечем) и пообещала «открою оба варианта». Слой: предлагаем только то, что делается в любом
чате, — рассказать подробнее и дать ссылку на материал; «открыть в «Радаре»» модели не подсказываем (сводка и подсказка Радара)."""
import os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import morning  # noqa: E402
d = {"date": "2026-12-18", "weekday": "пятница", "time": "08:00", "city": "", "weather": None, "today": None, "team": None, "clients": None,
     "mail": None, "tasks": None,
     "radar": {"headline": "", "items": [{"title": "Пинаев объяснил, почему ухудшилось качество воды", "why": "сигнал о состоянии сетей",
                                          "url": "https://t.me/s/example/1", "signal": 8}]}}
src = (ROOT / "core/morning.py").read_text(encoding="utf-8")
txt = morning.context(d)
ok("https://t.me/s/example/1" in txt and "Пинаев" in txt, f"в сводке у материала Радара — ссылка: {txt[-160:]!r}")
ok("предложи открыть в «Радаре»" not in src and "предложи рассказать подробнее" in src and "Не обещай открыть страницу сама" in src,
   "сводка предлагает рассказать подробнее, а не открыть")
ins = (ROOT / "core/engine_insight.py").read_text(encoding="utf-8")
ok("предложить открыть в «Радаре»" not in ins and "offer to open it in Radar" not in ins and "предложить рассказать подробнее" in ins
   and "(ссылка: {x['url']})" not in ins, "подсказка Радара в разговоре — «рассказать подробнее», без ссылок (подсказка каждого хода не растёт)")
print("—" * 40)
print("Провалов:", len(fails))
sys.exit(1 if fails else 0)
