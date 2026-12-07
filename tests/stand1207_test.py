"""Стенд владельца 07.12 (×5, судья Gemini; «Дела», «Деньги», «Заметки» до/после):
— напоминания 90 → 98 %, деньги 80 → 80 %, заметки 100 → 98 % (в разбросе) — llm.dela, money1, notes1 всем с 1.1.50,
  в том числе у тех, у кого «false» сохранилось из прежних умолчаний (core2_v);
— money_two (0/5 и «до», и «после»): «Купил хлеб за 3 и молоко за 4 рубля» — две записи, а не одна на 4;
— done_mark: «Я позвонила Игорю… отметь как исполненное» — к похвале не приклеивается «мне нечем позвонить»
  («позвонила» — не просьба позвонить)."""
import json, os, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
os.environ["DEWIAR_STATE_DIR"] = str(tmp / "st"); os.environ["DEWIAR_CONFIG_DIR"] = str(tmp / "cfg")
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import money as M  # noqa: E402
r = M.parse("Купил хлеб за 3 и молоко за 4 рубля.", "BYN")
ok(r and r["op"] == "multi" and [(x["note"], x["amount"]) for x in r["items"]] == [("хлеб", 3.0), ("молоко", 4.0)], f"две покупки — две записи: {r}")
r = M.parse("Потратил 20 на такси, 15 на обед", "BYN")
ok(r and r["op"] == "multi" and len(r["items"]) == 2, "«20 на такси, 15 на обед» — тоже две")
ok(M.parse("Купил хлеб и молоко за 7 рублей", "BYN")["op"] == "add", "одна сумма на всё — одна запись")
ok(M.parse("Купил телефон за 1200 и чехол", "BYN")["op"] == "add", "у второй части нет суммы — одна запись")
ok('if c["op"] == "multi":' in (ROOT / "core/acts_day.py").read_text(encoding="utf-8"), "ядро записывает каждую трату своей записью")

import quality_answer as Q  # noqa: E402
ok(Q.call_claim("Я позвонила Игорю и сделала тренировку. Отметь как исполненное", "Молодец, что и позвонила, и потренировалась!", {"mark_done"}) == "",
   "«я позвонила» — не просьба позвонить: к похвале ничего не приклеивается")
ok(Q.call_claim("Позвони жене", "Позвонила, она не ответила.") != "" and Q.call_claim("Позвоните маме", "Позвонила.") != "",
   "«позвони» — по-прежнему: выдуманный звонок ловится")

import settings as ST  # noqa: E402
ok(all(ST.DEFAULTS["llm"].get(k) is True for k in ("dela", "money1", "notes1")), "«Дела», «Деньги», «Заметки» одним действием — по умолчанию")
cfg = tmp / "s.json"
cfg.write_text(json.dumps({"llm": {"dela": False, "money1": False, "notes1": False, "expert_v": 1}}), encoding="utf-8")
s = ST.Settings(cfg)
ok(all(s.get("llm", k) is True for k in ("dela", "money1", "notes1")) and s.get("llm", "core2_v") == 1, "у кого «false» из прежних умолчаний — включено один раз")
s.update({"llm": {"dela": False}})
ok(ST.Settings(cfg).get("llm", "dela") is False, "выключили сами после — так и остаётся")
sys.exit(1 if fails else 0)
