#!/usr/bin/env python3
"""Большой набор «Близких» (план владельца 16.12, п. 4) — уровень 1 «понимание без модели». Из размеченного набора
data/people_phrases.json (один слой: core/people_ask.py и peopleparse.js на телефоне) — те же просьбы так, как их говорят:
с обращением, вежливостью («можешь написать…», «…, пожалуйста») и без знаков, строчными — как пишет распознавание речи.
Ожидаемое — то же, что у исходной фразы (слова сообщения сравниваем без знаков и регистра).
    python3 tools/corpus_people.py                  # → data/corpus/people.json
    python3 tools/corpus_people.py --measure [--json out.json] [--file набор]   # компьютер и телефон по классам"""
import json
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRE = [("Лира, ", "имя в начале"), ("лира ", "имя в начале"), ("Эй, Лира, ", "имя в начале"), ("Пожалуйста, ", "вежливость"),
       ("Будь добра, ", "вежливость"), ("Лира, пожалуйста, ", "имя и вежливость"), ("А теперь ", "продолжение разговора"),
       ("Ну давай, ", "продолжение разговора")]
MODAL = [("Напиши ", "написать "), ("Отправь ", "отправить "), ("Передай ", "передать "), ("Скажи ", "сказать "),
         ("Позвони ", "позвонить "), ("Набери ", "набрать ")]
DAT = {"mama": ["маме", "мамочке"], "papa": ["папе"], "luda": ["Людмиле", "Люде", "Людочке", "Исаевой"], "andr": ["Андрею", "Андрюше"],
       "alex": ["Алексею", "Лёше", "Лёхе", "Петрову"], "nast": ["Анастасии", "Насте", "Настеньке"], "dima": ["Дмитрию", "Диме", "Мите"],
       "vera": ["Вере"], "baba": ["бабушке"]}


def bare(s):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", str(s or "").lower().replace("ё", "е"))).strip()


def build():
    d = json.loads((ROOT / "data/people_phrases.json").read_text(encoding="utf-8"))
    out = []
    for p in d["phrases"]:
        s, w, own = p["say"], p["want"], p["class"]
        out.append({"say": s, "want": w, "class": own})
        low = s[0].lower() + s[1:]
        for pre, c in PRE:
            if not (pre.startswith("А ") and s.startswith("А ")) and not s.startswith("Андрей, "):
                out.append({"say": pre + low, "want": w, "class": [c]})
        if not s.endswith("?"):
            out.append({"say": s.rstrip(".!") + ", пожалуйста", "want": w, "class": ["«пожалуйста» в конце"]})
        for a, b in MODAL:
            if s.startswith(a):
                out.append({"say": "Можешь " + b + s[len(a):], "want": w, "class": ["вежливость"]})
        asr = re.sub(r"\s+", " ", re.sub(r"[,.!?:;«»\"—]", " ", s)).lower().strip()
        # без знаков «маме папе и вере» и «когда я доеду я на месте» уже другая фраза — такие не размножаем
        if not (w and len(w.get("to", [])) > 2) and own[0] != "не нам: время и условие":
            out.append({"say": asr, "want": w, "class": ["огрехи распознавания"]})
    for pid, names in DAT.items():                       # каждый близкий всеми именами, какими его зовут
        for n in names:
            out.append({"say": f"Напиши {n}, что я уже еду", "want": {"op": "send", "to": [pid], "text": "Я уже еду"}, "class": ["имена и ласково"]})
            out.append({"say": f"позвони {n.lower()}", "want": {"op": "call", "to": [pid], "video": False}, "class": ["имена и ласково"]})
    return {"about": "Набор «Близких» по классам (tools/corpus_people.py — пересобрать; не править руками).", "people": d["people"],
            "groups": d["groups"], "phrases": out}


def match(got, want):
    if want is None or not got:
        return (want is None) == (not got)
    return (got["op"] == want["op"] and got["to"] == want["to"] and bare(got.get("text")) == bare(want.get("text"))
            and bool(got.get("video")) == bool(want.get("video")))


def measure(path):
    sys.path.insert(0, str(ROOT / "core"))
    import people_ask as P
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    ph = d["phrases"]
    js = Path(tempfile.mkdtemp()) / "run.js"
    js.write_text('const fs=require("fs"),vm=require("vm"),w=process.argv[2]+"/";global.window=global;'
                  'for(const f of ["leadparse.js","peopleparse.js"])vm.runInThisContext(fs.readFileSync(w+f,"utf8"));'
                  'const d=JSON.parse(fs.readFileSync(process.argv[3],"utf8"));'
                  'process.stdout.write(JSON.stringify(d.phrases.map(p=>DewiarPeople.parse(p.say,d.people,d.groups))));', encoding="utf-8")
    r = subprocess.run(["node", str(js), str(ROOT / "android/assets/www"), str(path)], capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise SystemExit(r.stderr[-1500:])
    by, okp, okf, differ, bad = defaultdict(lambda: [0, 0, 0]), 0, 0, 0, []
    for p, j in zip(ph, json.loads(r.stdout)):
        g = P.parse(p["say"], d["people"], d["groups"])
        a, b = match(g, p["want"]), match(j, p["want"])
        okp += a
        okf += b
        differ += (g or None) != (j or None)             # буква в букву: и слова, и «кому»
        for c in p["class"]:
            x = by[c]
            x[0] += 1
            x[1] += a
            x[2] += b
        if not (a and b) or (g or None) != (j or None):
            bad.append({"say": p["say"], "pc": g, "phone": j, "want": p["want"]})
    return {"n": len(ph), "pc": okp, "phone": okf, "differ": differ, "classes": dict(by), "bad": bad}


def main():
    if "--measure" in sys.argv:
        f = sys.argv[sys.argv.index("--file") + 1] if "--file" in sys.argv else ROOT / "data/corpus/people.json"
        m = measure(f)
        for c, (n, a, b) in sorted(m["classes"].items()):
            print(f"  {c:<28} {a * 100 // n:>3} % / {b * 100 // n:>3} %   ({n})")
        print(f"ИТОГ: компьютер {m['pc']} из {m['n']}, телефон {m['phone']} из {m['n']}, расходятся {m['differ']}")
        if "--json" in sys.argv:
            Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
        return
    dst = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else ROOT / "data/corpus/people.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(build(), ensure_ascii=False, indent=0), encoding="utf-8")
    print(dst)


if __name__ == "__main__":
    main()
