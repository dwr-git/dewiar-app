"""№1395 (09.12): «Радар: в бриф дня помещаются новости трёх дней назад». Материалы без даты в ленте (страница сайта без
RSS, VK, поиск) получали датой «когда прочли» — новость «7 декабря …», прочитанная 9-го, считалась свежей и шла в бриф
«за сутки». Слой: дата материала — из ленты, иначе из заголовка и начала текста, и только потом «когда прочли». Класс
дат: «7 декабря», «07.12.2026», «2026-12-07», «December 7», «7 Dec»; будущее (анонс) и давнее (история) — не дата материала."""
import os
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


import insight as I  # noqa: E402

now = datetime(2026, 12, 9, 8, 0)
T = now.timestamp()
cases = {"7 декабря ПВО сбила дроны над тремя регионами УрФО": "2026-12-07",
         "Брифинг Минобороны 8 декабря 2026: сводка": "2026-12-08",
         "Сводка за 07.12.2026": "2026-12-07", "Report 2026-12-05": "2026-12-05",
         "December 7, 2026: markets": "2026-12-07", "Updated 6 Dec: markets": "2026-12-06", "Sat, Dec 6th — markets": "2026-12-06",
         "Новость без даты": None, "15 декабря пройдёт форум": None, "7 декабря 1941 года: история": None,
         "28 декабря — итоги года": None, "Итоги 2025 года": None,
         # ревью 1.1.59: английские слова на «dec/nov/mar…» и «5 маяков» — не даты
         "Revenue decreased 3%": None, "Shares declined 2 percent": None, "Decision 1 of the board": None,
         "The novel 3 chapters": None, "Построили 5 маяков": None, "March 4 marchers": None, "Dec. 6 — markets": "2026-12-06"}
bad = []
for t, want in cases.items():
    ts = I.text_date(t, T)
    got = datetime.fromtimestamp(ts).strftime("%Y-%m-%d") if ts else None
    if got != want:
        bad.append((t, got, want))
ok(not bad, f"дата из текста — классом (русские и английские формы; анонс и история — не дата): {bad}")
ok(I.text_date("Опубликовано 9 декабря", T) <= T, "сегодняшняя дата — не позже «сейчас»")
ok(datetime.fromtimestamp(I.text_date("Итоги 30 декабря", datetime(2027, 1, 3).timestamp())).year == 2026, "«30 декабря» в начале января — прошлый год")

st = I.Store(tempfile.mkdtemp())
src = {"id": "s1", "name": "Новости региона", "kind": "page"}
real = time.time()
day = datetime.fromtimestamp(real)
old = (day - timedelta(days=2))
MON = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]
n = st.add_items(src, [{"title": f"{old.day} {MON[old.month - 1]} ПВО сбила дроны над тремя регионами", "url": "https://a.ru/1", "ts": 0, "text": ""},
                       {"title": "Мэрия снова ищет подрядчика на ремонт моста", "url": "https://a.ru/2", "ts": 0, "text": ""},
                       {"title": "Лента с датой", "url": "https://a.ru/3", "ts": int(real - 3 * 86400), "text": f"{day.day} {MON[day.month - 1]}"}])
by = {x["url"]: x for x in st.items()}
ok(n == 3 and datetime.fromtimestamp(by["https://a.ru/1"]["ts"]).date() == old.date(), "без даты в ленте — дата из заголовка (позавчера)")
ok(abs(by["https://a.ru/2"]["ts"] - real) < 60, "ни в ленте, ни в тексте даты нет — «когда прочли», как раньше")
ok(by["https://a.ru/3"]["ts"] == int(real - 3 * 86400), "дата из ленты главнее текста")
fresh = [x for x in st.items() if (x.get("ts") or x.get("seen") or 0) >= real - 30 * 3600]
ok([x["url"] for x in fresh] == ["https://a.ru/2"], f"в «за 30 часов» (бриф дня) — только свежее: {[x['url'] for x in fresh]}")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
