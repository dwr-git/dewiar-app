#!/usr/bin/env python3
"""Большой набор «Почты» (план владельца 16.12, п. 4) — уровень 1 «понимание без модели». Из размеченного набора
data/mail_phrases.json (core/mail_ask.py; почта — только на компьютере) — те же просьбы так, как их говорят: с обращением,
вежливостью и без знаков, строчными, как пишет распознавание речи. Ожидаемое — то же, что у исходной фразы.
    python3 tools/corpus_mail.py                  # → data/corpus/mail.json
    python3 tools/corpus_mail.py --measure [--json out.json] [--file набор]"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRE = [("Лира, ", "имя в начале"), ("лира ", "имя в начале"), ("Пожалуйста, ", "вежливость"), ("Будь добра, ", "вежливость"),
       ("Лира, пожалуйста, ", "имя и вежливость"), ("А ", "продолжение разговора"), ("Ну давай, ", "продолжение разговора")]
INF = {"Проверь ": "Можешь проверить ", "Посмотри ": "Можешь посмотреть ", "Прочитай ": "Можешь прочитать ", "Отметь ": "Можешь отметить "}


def build():
    d = json.loads((ROOT / "data/mail_phrases.json").read_text(encoding="utf-8"))
    out = []
    for p in d["phrases"]:
        s, w = p["say"], p["want"]
        out.append({"say": s, "want": w, "class": p["class"]})
        for pre, c in PRE:
            out.append({"say": pre + s[0].lower() + s[1:], "want": w, "class": [c]})
        if not s.endswith("?"):
            out.append({"say": s.rstrip(".!") + ", пожалуйста", "want": w, "class": ["«пожалуйста» в конце"]})
            for a, b in INF.items():
                if s.startswith(a) and " и " not in s:
                    out.append({"say": b + s[len(a):], "want": w, "class": ["вежливость"]})
        asr = re.sub(r"\s+", " ", re.sub(r"[,!?:;«»\"—]|\.(?=\s|$)", " ", s)).lower().strip()
        out.append({"say": asr, "want": w, "class": ["огрехи распознавания"]})
    return {"about": "Набор «Почты» по классам (tools/corpus_mail.py — пересобрать; не править руками).", "phrases": out}


DEF = {"who": "", "unread": False, "box": "", "today": False, "limit": 8}


def match(got, want):
    if want is None or not got:
        return (want is None) == (not got)
    return got["op"] == want["op"] and (want["op"] == "seen" or all(got.get(k, v) == want.get(k, v) for k, v in DEF.items()))


def measure(path):
    sys.path.insert(0, str(ROOT / "core"))
    import mail_ask as M
    ph = json.loads(Path(path).read_text(encoding="utf-8"))["phrases"]
    by, okp, bad = defaultdict(lambda: [0, 0]), 0, []
    for p in ph:
        g = M.parse(p["say"])
        a = match(g, p["want"])
        okp += a
        for c in p["class"]:
            by[c][0] += 1
            by[c][1] += a
        if not a:
            bad.append({"say": p["say"], "pc": g, "want": p["want"]})
    return {"n": len(ph), "pc": okp, "classes": dict(by), "bad": bad}


def main():
    if "--measure" in sys.argv:
        f = sys.argv[sys.argv.index("--file") + 1] if "--file" in sys.argv else ROOT / "data/corpus/mail.json"
        m = measure(f)
        for c, (n, a) in sorted(m["classes"].items()):
            print(f"  {c:<28} {a * 100 // n:>3} %   ({n})")
        print(f"ИТОГ: {m['pc']} из {m['n']}")
        if "--json" in sys.argv:
            Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
        return
    dst = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else ROOT / "data/corpus/mail.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(build(), ensure_ascii=False, indent=0), encoding="utf-8")
    print(dst)


if __name__ == "__main__":
    main()
