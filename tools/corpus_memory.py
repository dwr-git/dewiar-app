#!/usr/bin/env python3
"""Большой набор «Памяти» (план владельца 16.12, п. 4) — уровень 1 «понимание без модели». Из размеченного набора
data/memory_phrases.json (core/mem_ask.py = memask.js: забыть факт, откуда он известен) — те же просьбы так, как их говорят: с обращением,
вежливостью и без знаков, строчными, как пишет распознавание речи. Ожидаемое — то же, что у исходной фразы.
    python3 tools/corpus_memory.py                  # → data/corpus/memory.json
    python3 tools/corpus_memory.py --measure [--json out.json] [--file набор]"""
import json
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRE = [("Лира, ", "имя в начале"), ("лира ", "имя в начале"), ("Пожалуйста, ", "вежливость"), ("Будь добра, ", "вежливость"),
       ("Лира, пожалуйста, ", "имя и вежливость"), ("А ", "продолжение разговора"), ("Ну давай, ", "продолжение разговора")]
INF = {"Забудь, ": "Можешь забыть, ", "Забудь про ": "Можешь забыть про "}


def build():
    d = json.loads((ROOT / "data/memory_phrases.json").read_text(encoding="utf-8"))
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
    return {"about": "Набор «Памяти» по классам (tools/corpus_memory.py — пересобрать; не править руками).", "facts": d["facts"], "phrases": out}


def match(got, want):
    if want is None or not got:
        return (want is None) == (not got)
    if want["op"] == "ask":                                  # похоже, но не то: ни один факт не стёрт
        return got["op"] == "forget" and all(x.startswith("? ") for x in got["facts"])
    return got["op"] == want["op"] and (want["op"] == "wipe" or got["facts"] == want["facts"])


def measure(path):
    sys.path.insert(0, str(ROOT / "core"))
    import mem_ask as M
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    ph, facts = d["phrases"], d["facts"]

    def full(r):
        if r and r["op"] != "wipe":
            ids = M.pick(r["what"], facts, r.get("one", True), r["op"] == "source") if r["what"] else []
            r = dict(r, facts=[("? " if i < 0 else "") + facts[i if i >= 0 else -1 - i] for i in ids])
        return r
    js = Path(tempfile.mkdtemp()) / "run.js"
    js.write_text('const fs=require("fs"),vm=require("vm"),w=process.argv[2]+"/";global.window=global;'
                  'for(const f of ["leadparse.js","memask.js"])vm.runInThisContext(fs.readFileSync(w+f,"utf8"));'
                  'const d=JSON.parse(fs.readFileSync(process.argv[3],"utf8")),M=DewiarMemAsk;'
                  'process.stdout.write(JSON.stringify(d.phrases.map(p=>{const r=M.parse(p.say);if(!r||r.op==="wipe")return r;'
                  'const ids=r.what?M.pick(r.what,d.facts,r.one!==false,r.op==="source"):[];return Object.assign({},r,{facts:ids.map(i=>(i<0?"? ":"")+d.facts[i<0?-1-i:i])})})));', encoding="utf-8")
    r = subprocess.run(["node", str(js), str(ROOT / "android/assets/www"), str(path)], capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise SystemExit(r.stderr[-1500:])
    by, okp, okf, differ, bad = defaultdict(lambda: [0, 0, 0]), 0, 0, 0, []
    for p, j in zip(ph, json.loads(r.stdout)):
        g = full(M.parse(p["say"]))
        a, b = match(g, p["want"]), match(j, p["want"])
        okp += a
        okf += b
        differ += (g or None) != (j or None)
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
        f = sys.argv[sys.argv.index("--file") + 1] if "--file" in sys.argv else ROOT / "data/corpus/memory.json"
        m = measure(f)
        for c, (n, a, b) in sorted(m["classes"].items()):
            print(f"  {c:<28} {a * 100 // n:>3} % / {b * 100 // n:>3} %   ({n})")
        print(f"ИТОГ: компьютер {m['pc']} из {m['n']}, телефон {m['phone']} из {m['n']}, расходятся {m['differ']}")
        if "--json" in sys.argv:
            Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
        return
    dst = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else ROOT / "data/corpus/memory.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(build(), ensure_ascii=False, indent=0), encoding="utf-8")
    print(dst)


if __name__ == "__main__":
    main()
