"""Владелец 12.12 (Mac): «сумма в российских рублях, хотя я всё добавлял в белорусских рублях и в долларах». «Валюта» —
«Как в системе», а система Mac (пояс, язык) — российская: итоги месяца в ₽ по курсу, и новая «купил хлеб на 5» записалась бы
в рубли России. Слой: «как в системе» — сначала валюта, в которой человек сам ведёт деньги (записи общие для всех его
устройств), и только без записей — догадка по системе. Класс: одна валюта, две вперемешку, доллары изредка, мало записей,
выбранная вручную валюта главнее."""
import os
import sys
import tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
os.environ["DEWIAR_REGION"] = "RU"                     # система «российская», как на Mac владельца
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


from money import Money  # noqa: E402
from acts_day import DayMixin as Mixin  # noqa: E402  (класс с _auto_currency)


class Eng(Mixin):
    def __init__(self, items, chosen=""):
        self.s = type("S", (), {"get": lambda _s, a, b, d=None: chosen if (a, b) == ("money", "currency") else d})()
        self.money = Money(Path(tempfile.mkdtemp()) / "money.json", None, self._default_currency)
        for i, (cur, amt) in enumerate(items):
            self.money.add("expense", amt, cur, note=f"x{i}", date=f"2026-12-{1 + i % 28:02d}")


e = Eng([("BYN", 12), ("BYN", 6), ("USD", 20), ("BYN", 47.61), ("USD", 20), ("BYN", 1.51)])
ok(e._default_currency() == "BYN", f"белорусские рубли и доллары изредка — «как в системе» = BYN, а не RUB системы: {e._default_currency()}")
it = e.money.add("expense", 5, None, note="хлеб")
ok(it["currency"] == "BYN", "новая трата без валюты — в белорусских рублях")
ok(Eng([("BYN", 3), ("USD", 4)])._default_currency() == "RUB", "две записи — мало: догадка по системе")
ok(Eng([("USD", 3), ("USD", 4), ("EUR", 5)])._default_currency() == "USD", "ведёт в долларах — доллары")
ok(Eng([("USD", 1), ("EUR", 2), ("BYN", 3), ("PLN", 4)])._default_currency() == "RUB", "вперемешку без большинства — по системе")
ok(Eng([("BYN", 1), ("BYN", 2), ("BYN", 3)], chosen="EUR")._default_currency() == "EUR", "выбранная вручную валюта главнее записей")
ok(Eng([])._default_currency() == "RUB", "записей нет — как раньше, по системе")
src = (ROOT / "core/acts_day.py").read_text(encoding="utf-8")
ok('"currency_auto": self._auto_currency()' in src, "студия «Как в системе — …» показывает ту же валюту")

print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
