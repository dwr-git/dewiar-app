#!/usr/bin/env python3
"""Большой набор «Денег» (план владельца 16.12, п. 4) — уровень 1 «понимание без модели». Из размеченного набора
data/money_phrases.json (один слой: core/money.py и moneyparse.js на телефоне) — те же траты так, как их говорят люди:
с обращением («Лира, …», «лира …» без запятой — так приходит из распознавания, «Эй, Лира, …»), с вежливостью
(«Пожалуйста, …», «Будь добра, …», «Лира, пожалуйста, …»), «…, пожалуйста» в конце и огрехами распознавания (строчные,
без знаков). Ожидаемое — то же, что у исходной фразы.
    python3 tools/corpus_money.py                  # → data/corpus/money.json
    python3 tools/corpus_money.py --measure [--json out.json] [--file набор]   # компьютер и телефон по классам"""
import json
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRE = [("Лира, ", "имя в начале"), ("лира ", "имя в начале"), ("Эй, Лира, ", "имя в начале"), ("Пожалуйста, ", "вежливость"),
       ("Будь добра, ", "вежливость"), ("Лира, пожалуйста, ", "имя и вежливость")]
NAMED = re.compile(r"^[А-ЯЁA-Z][а-яёa-z-]+\s*,")


def build():
    d = json.loads((ROOT / "data/money_phrases.json").read_text(encoding="utf-8"))
    out = []
    for p in d["phrases"]:
        s = p["say"]
        if not NAMED.match(s):
            for pre, c in PRE:
                out.append({"say": pre + (s[0].lower() + s[1:] if pre[0].isupper() else s), "want": p["want"], "class": [c]})
        out.append({"say": s.rstrip(".!") + ", пожалуйста", "want": p["want"], "class": ["«пожалуйста» в конце"]})
        asr = re.sub(r"[,.!?:;«»\"]", "", re.sub(r"(\d)[,.](\d)", r"\1 \2", s)).lower().strip()   # «8,50» слышится «8 50»
        if asr != s:
            out.append({"say": asr, "want": p["want"], "class": ["огрехи распознавания"]})
    # ревью 1.1.97: имя без запятой перед прошедшим временем — подлежащее, не обращение; доход «2 на 3 месяца» — не доход
    for say in ["Ева потратила 20 рублей на такси", "Патрик купил хлеб за 3 рубля", "Ева получила зарплату 1000 рублей",
                "Джарвис заплатил 50 рублей за обед", "запиши в доходы 2 на 3 месяца"]:
        out.append({"say": say, "want": None, "class": ["не трата: имя — подлежащее"]})
    # стенд 18.12: трата «в столбик» без глагола и «купил X» без суммы — спросить, а не «записала» модели
    COL = [("зубная паста две тысячи рублей в категории продукты", 2000, "Продукты", "зубная паста"),
           ("такси 15 рублей", 15, "Транспорт", "такси"), ("хлеб три рубля", 3, "Продукты", "хлеб"),
           ("обед двести пятьдесят рублей", 250, "Кафе и рестораны", "обед"), ("кофе 5 руб в категории кафе", 5, "Кафе и рестораны", "кофе"),
           ("бензин 80 рублей", 80, None, "бензин"), ("молоко и хлеб 7 рублей", 7, "Продукты", "молоко и хлеб"),
           ("аптека сорок рублей", 40, None, "аптека"), ("стрижка 30 рублей в категории красота", 30, "Красота", "стрижка"),
           ("кофе 5 рублей в категории мои хотелки", 5, "Мои хотелки", "кофе"),
           ("мужские носки 10 рублей в категории одежда", 10, "Одежда", "мужские носки")]
    for pre in ("", "Лира, ", "Запиши: "):
        for say, amt, cat, note in COL:
            w = {"op": "add", "kind": "expense", "amount": amt, "category": cat, "note": note}
            if pre == "Запиши: ":
                continue                                           # «запиши: …» — своя форма (LOG_RX), уже в наборе
            out.append({"say": pre + say, "want": {k: v for k, v in w.items() if v is not None}, "class": ["трата в столбик"]})
    for say in ["Купил молоко", "купила хлеб", "Лира, купил сыр", "оплатила интернет", "заплатил за свет"]:
        out.append({"say": say, "want": {"op": "ask"}, "class": ["купил — без суммы: спросить"]})
    for say in ["билет стоит 20 рублей", "курс 3 рубля", "зарплата 2000 рублей", "у меня 500 рублей", "купил молоко?",
                "я купил новую машину вчера", "штраф 50 рублей", "долг 100 рублей",
                # ревью 1.2.0: цена и рассказ, чужое, желание, выигрыш, другой день, две суммы, крупная вещь, вопрос
                "молоко подорожало до 3 рублей", "молоко уже 3 рубля", "пицца у них 30 рублей", "раньше хлеб 1 рубль",
                "машина 5000 долларов", "у соседа машина 5000 долларов", "мама на лекарства 50 рублей", "хочу телефон 2000 рублей",
                "вода 1 рубль?", "выиграл 100 рублей", "вчера хлеб 2 рубля", "в среду такси 15 рублей", "кофе 2 штуки 10 рублей",
                "хлеб 2 и молоко 3 рубля", "молоко 3 рубля или 4 рубля", "в магазине у дома хлеб 2 рубля", "молоко аж 3 рубля",
                "купил бы машину", "купил тебе", "купил ничего",
                "кофе там 5 рублей", "ого кофе 5 рублей", "кофе наверное 5 рублей", "кофе тоже 5 рублей", "молоко два с половиной рубля"]:
        out.append({"say": say, "want": None, "class": ["не трата: цена, курс, вопрос"]})
    return {"about": "Набор «Денег» по классам (tools/corpus_money.py — пересобрать; не править руками).", "cur": d["cur"],
            "phrases": out}


def match(got, want, cur):
    if want is None:
        return got is None
    if not got:
        return False
    for k, v in want.items():
        if k == "items":
            gi = got.get("items") or []
            if len(gi) != len(v) or not all(match(g, w, cur) for g, w in zip(gi, v)):
                return False
        elif k == "amount":
            if abs(float(got.get("amount") or 0) - float(v)) > 0.001:
                return False
        elif k == "currency":
            if v and got.get(k) != v:
                return False
        elif got.get(k) != v:
            return False
    if want.get("op") == "add" and "currency" not in want and got.get("currency") != cur:
        return False
    return True


def measure(path):
    sys.path.insert(0, str(ROOT / "core"))
    import money as M
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    cur, ph = d["cur"], d["phrases"]
    today, yday = date.today().isoformat(), (date.today() - timedelta(days=1)).isoformat()

    def norm(r):
        if not r:
            return r
        r = dict(r)
        if "date" in r:
            r["date"] = {today: "today", yday: "yesterday"}.get(r["date"], r["date"])
        if "items" in r:
            r["items"] = [norm(x) for x in r["items"]]
        return r
    js = Path(tempfile.mkdtemp()) / "run.js"
    js.write_text('const M=require(process.argv[2]);const d=JSON.parse(require("fs").readFileSync(process.argv[3],"utf8"));'
                  'process.stdout.write(JSON.stringify(d.phrases.map(p=>M.parse(p.say,d.cur))));', encoding="utf-8")
    jo = json.loads(subprocess.run(["node", str(js), str(ROOT / "android/assets/www/moneyparse.js"), str(path)],
                                   capture_output=True, text=True, timeout=120).stdout)
    by, okp, okf, differ, bad = defaultdict(lambda: [0, 0, 0]), 0, 0, 0, []
    for p, j in zip(ph, jo):
        gp = norm(M.parse(p["say"], cur))
        a, b = match(gp, p["want"], cur), match(j, p["want"], cur)
        okp += a; okf += b; differ += a != b
        for c in p.get("class") or []:
            x = by[c]; x[0] += 1; x[1] += a; x[2] += b
        if not (a and b):
            bad.append({"say": p["say"], "pc": gp, "phone": j, "want": p["want"]})
    return {"n": len(ph), "pc": okp, "phone": okf, "differ": differ, "classes": dict(by), "bad": bad}


def main():
    if "--measure" in sys.argv:
        f = sys.argv[sys.argv.index("--file") + 1] if "--file" in sys.argv else ROOT / "data/corpus/money.json"
        m = measure(f)
        for c, (n, a, b) in sorted(m["classes"].items()):
            print(f"  {c:<24} {a * 100 // n:>3} % / {b * 100 // n:>3} %   ({n})")
        print(f"ИТОГ: компьютер {m['pc']} из {m['n']}, телефон {m['phone']} из {m['n']}, расходятся {m['differ']}")
        if "--json" in sys.argv:
            Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(m, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        return
    dst = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else ROOT / "data/corpus/money.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(build(), ensure_ascii=False, indent=0), encoding="utf-8")
    print(dst)


if __name__ == "__main__":
    main()
