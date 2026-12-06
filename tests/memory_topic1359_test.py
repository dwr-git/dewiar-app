"""№1359 (06.12): «прокладывать маршруты в Яндекс Картах» попало в «Обо мне» → «Деньги»: слово «карта» было в теме
денег (банковская карта), а у «карт» два смысла. Теперь карты и маршруты — «Поездки», оплата картой банка — «Деньги»."""
import os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import memory as M  # noqa: E402
fails = []
for t, want in (("Маршруты прокладывать в Яндекс Картах, а не в Google", "Поездки"), ("При всех маршрутах — только Яндекс Карты", "Поездки"),
                ("Оплачивает картой Сбербанка", "Деньги"), ("Копит на машину, кредит 200 тысяч рублей", "Деньги"),
                ("Любит путешествовать на море", "Поездки")):
    got = M.classify(t)[1]
    print(("✅ " if got == want else "❌ ") + f"«{t}» → {got}")
    if got != want:
        fails.append(t)
sys.exit(1 if fails else 0)
