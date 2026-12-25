#!/usr/bin/env python3
"""Набор «Беседа или дело» (план 1.2.3, сделан в 1.2.25) — уровень 1 «понимание без модели», две стороны одной границы:
1) беседа (data/talk_phrases.json, сотни фраз × как их говорят) — ни один быстрый разбор не берёт её за просьбу (компьютер и телефон);
2) дело (все размеченные наборы data/corpus: файлы, почта, деньги…) — не уходит модели как «просто разговор» без действий (talk_lean.talk_turn).
    python3 tools/corpus_talk.py                  # → data/corpus/talk.json
    python3 tools/corpus_talk.py --measure [--json out.json]"""
import json
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRE = [("Лира, ", "имя в начале"), ("Слушай, ", "продолжение разговора"), ("Знаешь, ", "продолжение разговора"), ("Ну ", "продолжение разговора")]
DEEDS = ("dela", "files", "mail", "memory", "money", "music", "notes", "people", "tasks")


def build():
    d = json.loads((ROOT / "data/talk_phrases.json").read_text(encoding="utf-8"))
    out = []
    for p in d["phrases"]:
        s, c = p["say"], p["class"]
        out.append({"say": s, "class": [c]})
        for pre, k in PRE:
            out.append({"say": pre + (s if re.match(r"[А-ЯЁ][а-яё]+(?:\s|,)", s) and s.split()[0] in ("Дима", "Катя") else s[0].lower() + s[1:]), "class": [c, k]})
        out.append({"say": re.sub(r"\s+", " ", re.sub(r"[,!?:;«»\"—]|\.(?=\s|$)", " ", s)).lower().strip(), "class": [c, "огрехи распознавания"]})
    return {"about": "Набор «Беседа» по классам (tools/corpus_talk.py — пересобрать; не править руками).", "phrases": out}


def taken(say, people, groups):
    """Какие быстрые разборы компьютера взяли фразу -> {слой: что поняли}."""
    import capture, file_ask, mail_ask, mem_ask, money, music, people_ask, task_ask, when  # noqa: E401
    got = {"деньги": money.parse(say, "RUB"), "заметки": capture.parse(say) or capture.parse_del(say), "дела": when.parse(say), "музыка": music.parse(say, False, False),
           "файлы": file_ask.parse(say), "почта": mail_ask.parse(say), "память": mem_ask.parse(say), "задачи": task_ask.parse(say),
           "близкие": people_ask.parse(say, people, groups), "валюта": money.currency_cmd(say)}
    return {k: v for k, v in got.items() if v}


def phone(path):
    js = Path(tempfile.mkdtemp()) / "run.js"
    js.write_text('globalThis.window=globalThis;const W=process.argv[2]+"/";const M=require(W+"moneyparse.js"),N=require(W+"noteparse.js"),T=require(W+"whenparse.js"),U=require(W+"musicparse.js");'
                  'const d=JSON.parse(require("fs").readFileSync(process.argv[3],"utf8"));const f=(k,g)=>{try{return g()}catch(e){return "СБОЙ "+k+" "+e.message}};'
                  'process.stdout.write(JSON.stringify(d.phrases.map(p=>{const o={"деньги":f("деньги",()=>M.parse(p.say,"RUB")),"заметки":f("заметки",()=>N.parse(p.say)),'
                  '"дела":f("дела",()=>(T.parse||T.whenParse)(p.say)),"музыка":f("музыка",()=>U.parse(p.say,false,false)),"валюта":f("валюта",()=>M.currencyCmd(p.say,"RUB"))};'
                  'return Object.fromEntries(Object.entries(o).filter(x=>x[1]))})));', encoding="utf-8")
    r = subprocess.run(["node", str(js), str(ROOT / "android/assets/www"), str(path)], capture_output=True, text=True, timeout=200)
    if r.returncode:
        raise SystemExit(r.stderr[-800:])
    return json.loads(r.stdout)


def measure(path):
    sys.path.insert(0, str(ROOT / "core"))
    import modules
    import talk_lean
    pe = json.loads((ROOT / "data/people_phrases.json").read_text(encoding="utf-8"))
    ph = json.loads(Path(path).read_text(encoding="utf-8"))["phrases"]
    by, bad, ok_pc, ok_ph, lean = defaultdict(lambda: [0, 0, 0]), [], 0, 0, 0
    for p, j in zip(ph, phone(path)):
        g = taken(p["say"], pe["people"], pe.get("groups") or ())
        ok_pc += not g; ok_ph += not j; lean += talk_lean.talk_turn(p["say"], [], modules.wanted(p["say"]))
        for c in p["class"]:
            x = by[c]; x[0] += 1; x[1] += not g; x[2] += not j
        if g or j:
            bad.append({"say": p["say"], "pc": g, "phone": j})
    deed, lost, lost_n = 0, defaultdict(list), 0
    for k in DEEDS:
        for p in json.loads((ROOT / f"data/corpus/{k}.json").read_text(encoding="utf-8"))["phrases"]:
            if p.get("want"):
                deed += 1
                if talk_lean.talk_turn(p["say"], [], modules.wanted(p["say"])):
                    lost_n += 1; lost[k].append(p["say"])
    return {"n": len(ph), "pc": ok_pc, "phone": ok_ph, "lean": lean, "classes": dict(by), "bad": bad, "deed": deed, "lost": lost_n, "lost_say": dict(lost)}


def main():
    if "--measure" in sys.argv:
        f = sys.argv[sys.argv.index("--file") + 1] if "--file" in sys.argv else ROOT / "data/corpus/talk.json"
        m = measure(f)
        for c, (n, a, b) in sorted(m["classes"].items()):
            print(f"  {c:<28} {a * 100 // n:>3} % / {b * 100 // n:>3} %   ({n})")
        print(f"ИТОГ: беседа — компьютер {m['pc']} из {m['n']}, телефон {m['phone']}; с лёгкой подсказкой {m['lean']}; дел {m['deed']}, ушло в беседу {m['lost']}")
        if "--json" in sys.argv:
            Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(m, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        return
    dst = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else ROOT / "data/corpus/talk.json"
    dst.write_text(json.dumps(build(), ensure_ascii=False, indent=0), encoding="utf-8")
    print(dst)


if __name__ == "__main__":
    main()
