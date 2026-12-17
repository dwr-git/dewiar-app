#!/usr/bin/env python3
"""Большой набор «Музыки» (план владельца 16.12, п. 4) — уровень 1 «понимание без модели». Из размеченного набора
data/music_phrases.json (один слой: core/music.py и musicparse.js на телефоне) — те же просьбы так, как их говорят люди:
с обращением («Лира, …», «лира …» без запятой — так приходит из распознавания, «Эй, Лира, …»), с вежливостью
(«Пожалуйста, …», «Будь добра, …», «Лира, пожалуйста, …»), «…, пожалуйста» в конце и огрехами распознавания (строчные,
без знаков). Ожидаемое — то же, что у исходной фразы.
    python3 tools/corpus_music.py                  # → data/corpus/music.json
    python3 tools/corpus_music.py --measure [--json out.json] [--file набор]   # компьютер и телефон по классам"""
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
    d = json.loads((ROOT / "data/music_phrases.json").read_text(encoding="utf-8"))
    out = []
    for p in d["phrases"]:
        s = p["say"]
        if not NAMED.match(s):
            for pre, c in PRE:
                out.append({"say": pre + (s[0].lower() + s[1:] if pre[0].isupper() else s), "want": p["want"], "class": [c]})
        out.append({"say": s.rstrip(".!") + ", пожалуйста", "want": p["want"], "class": ["«пожалуйста» в конце"]})
        asr = re.sub(r"[,.!?:;«»\"]", "", s).lower().strip()
        if asr != s:
            out.append({"say": asr, "want": p["want"], "class": ["огрехи распознавания"]})
    # ревью 1.1.97: «не забудь включить…» — отложенное (напоминание), не включать сейчас
    # (ответ на «какую музыку?» — как раньше: любая фраза там — название)
    for say in ["не забудь включить музыку в 7 утра", "Лира, не забудь включить радио вечером", "не забудь выключить музыку в 11"]:
        q = " ".join(re.sub(r"[^\w\s-]", " ", say.lower()).split()).replace("лира ", "", 1)
        asked = None if "музыку в 7" in say else {"op": "play", "query": q, "strict": True}
        out.append({"say": say, "want": {"parse": None, "active": None, "asked": asked, "control": None, "resume": False},
                    "class": ["не сейчас: «не забудь …»"]})
    return {"about": "Набор «Музыки» по классам (tools/corpus_music.py — пересобрать; не править руками).", "phrases": out}


def measure(path):
    sys.path.insert(0, str(ROOT / "core"))
    import music as M
    ph = json.loads(Path(path).read_text(encoding="utf-8"))["phrases"]
    js = Path(tempfile.mkdtemp()) / "run.js"
    js.write_text('const M=require(process.argv[2]);const d=JSON.parse(require("fs").readFileSync(process.argv[3],"utf8"));'
                  'process.stdout.write(JSON.stringify(d.phrases.map(p=>({parse:M.parse(p.say),active:M.parse(p.say,true),'
                  'asked:M.parse(p.say,false,true),control:M.control(p.say),resume:M.resume(p.say)}))));', encoding="utf-8")
    jo = json.loads(subprocess.run(["node", str(js), str(ROOT / "android/assets/www/musicparse.js"), str(path)],
                                   capture_output=True, text=True, timeout=120).stdout)
    by, okp, okf, differ, bad = defaultdict(lambda: [0, 0, 0]), 0, 0, 0, []
    for p, j in zip(ph, jo):
        s = p["say"]
        g = {"parse": M.parse(s), "active": M.parse(s, active=True), "asked": M.parse(s, asked=True), "control": M.control(s),
             "resume": M.resume(s)}
        a, b = g == p["want"], j == p["want"]
        okp += a; okf += b; differ += g != j
        for c in p.get("class") or []:
            x = by[c]; x[0] += 1; x[1] += a; x[2] += b
        if not (a and b):
            bad.append({"say": s, "pc": {k: g[k] for k in g if g[k] != p["want"][k]},
                        "phone": {k: j.get(k) for k in p["want"] if j.get(k) != p["want"][k]}})
    return {"n": len(ph), "pc": okp, "phone": okf, "differ": differ, "classes": dict(by), "bad": bad}


def main():
    if "--measure" in sys.argv:
        f = sys.argv[sys.argv.index("--file") + 1] if "--file" in sys.argv else ROOT / "data/corpus/music.json"
        m = measure(f)
        for c, (n, a, b) in sorted(m["classes"].items()):
            print(f"  {c:<24} {a * 100 // n:>3} % / {b * 100 // n:>3} %   ({n})")
        print(f"ИТОГ: компьютер {m['pc']} из {m['n']}, телефон {m['phone']} из {m['n']}, расходятся {m['differ']}")
        if "--json" in sys.argv:
            Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(m, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        return
    dst = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else ROOT / "data/corpus/music.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(build(), ensure_ascii=False, indent=0), encoding="utf-8")
    print(dst)


if __name__ == "__main__":
    main()
