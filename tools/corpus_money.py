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
