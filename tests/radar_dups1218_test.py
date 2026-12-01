"""№1218 (01.12, «Радар»: «задваивание и затраивание в гипотезах. А также выдача исторической статьи, где прямо указаны
даты, за свежую текущую новость»). Гипотеза, повторяющая открытую другими словами (и с другим сроком), не добавляется;
уже накопленные повторы убираются при открытии «Разума» (остаётся первая). Разные гипотезы — остаются. Разбор знает дату
событий: материал о делах прошлых лет — не свежая новость (сигнал ≤ 2, пометка old), свежий — как был."""
import json, os, sys, tempfile, time
from datetime import datetime, timedelta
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


import insight as I  # noqa: E402
today = datetime.now().date()
due = lambda d: (today + timedelta(days=d)).isoformat()
x = {"id": "a1", "title": "t", "src_name": "s", "url": "u", "text": "x", "ts": time.time(), "a": {"signal": 8, "summary": "s"}}
A = "К 2027 году в России будет принят федеральный закон, полностью криминализирующий распространение любой информации о действиях ВС РФ в зоне СВО без официального согласования."
B = "До 2027-01-26 в России будет принят федеральный закон, криминализирующий распространение информации о действиях ВС РФ в зоне СВО без официального согласования."
C = "К январю 2027 года в Нижнем Тагиле будут введены жёсткие локальные ограничения на покупку ГСМ несовершеннолетними для контроля за оборотом топлива."
D = "К 2027-01-26 промышленная безопасность объектов ТЭК и металлургии в Свердловской области станет стандартом для защиты от БПЛА."
m = I.apply_evolve({}, json.dumps({"theses": [], "new_hyps": [{"text": A, "due": due(30)}, {"text": C, "due": due(40)}]}), [x])
m = I.apply_evolve(m, json.dumps({"theses": [], "new_hyps": [{"text": B, "due": due(50)}, {"text": D, "due": due(50)}]}), [x])
txt = [h["text"] for h in m["hyps"]]
ok(txt == [A, C, D], f"тот же прогноз другими словами — не добавлен, новый — добавлен: {len(txt)} ({[t[:30] for t in txt]})")
old = {"hyps": [{"id": str(i), "text": t, "due": due(30), "state": "open", "at": int(time.time())} for i, t in enumerate([A, C, B, A + " ", D, C])]}
c, gone = I.clean_hyps(old)
ok([h["text"] for h in c["hyps"]] == [A, C, D] and gone == 3, f"накопленные повторы убираются, первая остаётся: убрано {gone}")
closed = {"hyps": [{"id": "z", "text": A, "due": due(5), "state": "confirmed", "at": int(time.time())}, {"id": "y", "text": B, "due": due(30), "state": "open", "at": int(time.time())}]}
ok(len(I.clean_hyps(closed)[0]["hyps"]) == 2, "подтверждённая и открытая с похожим текстом — обе остаются (история)")
s, u = I.analyze_prompt("ниша", x)
ok('"when"' in s and "прошлых лет" in s, "разбор спрашивает дату событий; старое — не свежая новость")
past = (today - timedelta(days=900)).isoformat()
a = I.parse_analysis(json.dumps({"summary": "В 2024 году завод перепрофилировали", "signal": 8, "when": past}))
ok(a["signal"] <= 2 and a.get("old") == past, f"материал о делах прошлых лет — сигнал ≤ 2 и пометка: {a}")
f = I.parse_analysis(json.dumps({"summary": "Вчера завод перепрофилировали", "signal": 8, "when": (today - timedelta(days=1)).isoformat()}))
n = I.parse_analysis(json.dumps({"summary": "Завод перепрофилировали", "signal": 7}))
ok(f["signal"] == 8 and "old" not in f and n["signal"] == 7 and "old" not in n, "свежий и без даты — как были")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
