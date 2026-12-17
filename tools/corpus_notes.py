#!/usr/bin/env python3
"""Большой набор «Заметок» (план владельца 16.12, п. 4) — уровень 1 «понимание без модели». Из размеченного набора
data/notes_phrases.json (один слой: core/capture.py и noteparse.js) — те же просьбы так, как их говорят люди: с обращением
(«Лира, …», «лира …» без запятой — так приходит из распознавания, «Эй, Лира, …»), с вежливостью («Пожалуйста, …»,
«Будь добра, …», «Лира, пожалуйста, …») и «…, пожалуйста» в конце. Ожидаемое — то же, что у исходной фразы.
    python3 tools/corpus_notes.py                  # → data/corpus/notes.json
    python3 tools/corpus_notes.py --measure [--json out.json] [--file набор]   # компьютер и телефон по классам"""
import json
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRE = [("Лира, ", "имя в начале"), ("лира ", "имя в начале"), ("Эй, Лира, ", "имя в начале"), ("Пожалуйста, ", "вежливость"),
       ("Будь добра, ", "вежливость"), ("Лира, пожалуйста, ", "имя и вежливость")]
NAMED = re.compile(r"^[А-ЯЁA-Z][а-яёa-z-]+\s*,")          # фраза уже с обращением («Андрей, запиши…») — второе не добавляем


INF = {"запиши": "записать", "сделай": "сделать", "добавь": "добавить", "создай": "создать", "запомни": "запомнить"}
MODAL = [("Можешь ", "«можешь …»"), ("Лира, можешь ", "«можешь …»"), ("Не забудь ", "«не забудь …»")]
# «можешь записать …?» — вопрос, умею ли (ревью 1.1.97): не заметка, решает модель
NOT_NOTE = ["Можешь записать разговор?", "Можешь записать видео с экрана", "Ты можешь запомнить мой день рождения?", "Запиши видео?",
            "Мог бы ты записать мне рецепт борща", "Можешь записать наш звонок?", "Ты можешь записать песню?", "Лира, можешь записать экран?",
            "Можешь запомнить, где я припарковался?", "Ты можешь записывать встречи?"]


def build():
    base = json.loads((ROOT / "data/notes_phrases.json").read_text(encoding="utf-8"))["phrases"]
    out = []
    for p in base:
        s = p["say"]
        if not NAMED.match(s):
            for pre, c in PRE:
                out.append({"say": pre + (s[0].lower() + s[1:] if pre[0].isupper() else s), "want": p["want"], "class": [c]})
        out.append({"say": s.rstrip(".!") + ", пожалуйста", "want": p["want"], "class": ["«пожалуйста» в конце"]})
        v = s.split(" ", 1)
        if len(v) == 2 and v[0].lower() in INF and not s.rstrip().endswith("?") and p["want"]:
            for pre, c in MODAL:
                if pre == "Не забудь " and v[0].lower() != "запиши":
                    continue
                out.append({"say": pre + INF[v[0].lower()] + " " + v[1], "want": p["want"], "class": [c]})
    for p in base:                              # «Сделай, пожалуйста, заметку…» — вежливость после глагола
        v = p["say"].split(" ", 1)
        if len(v) == 2 and v[0].lower() in INF and p["want"] and not NAMED.match(p["say"]):
            out.append({"say": v[0] + ", пожалуйста, " + v[1], "want": p["want"], "class": ["«пожалуйста» в середине"]})
    # ревью 1.1.97: в диктовке («запиши: …», «запиши, что …») «пожалуйста» без запятой — часть текста
    for say, txt in [("заметка: не забудь сказать пожалуйста", "Не забудь сказать пожалуйста"),
                     ("запиши: позвонить маме и сказать спасибо пожалуйста", "Позвонить маме и сказать спасибо пожалуйста"),
                     ("запиши, что Маша просила купить хлеб пожалуйста", "Маша просила купить хлеб пожалуйста")]:
        out.append({"say": say, "want": {"op": "note", "title": txt, "text": txt}, "class": ["«пожалуйста» в диктовке"]})
    # стенд 17.12: «Запиши ещё заметку: сериалы…» — «ещё (одну)» не часть заметки
    for p in base:
        v, w = p["say"].split(" ", 1), p["want"]
        if len(v) == 2 and v[0].lower() in INF and w and w.get("op") == "note" and not NAMED.match(p["say"]):
            for more in ("ещё", "ещё одну"):
                if v[1].lower().startswith("заметку") or v[1].startswith(":"):
                    out.append({"say": f"{v[0]} {more} {v[1]}", "want": w, "class": ["«ещё (одну)»"]})
    for say, txt in [("Запиши ещё заметку: сериалы на зиму — Тьма и Чернобыль", "Сериалы на зиму — Тьма и Чернобыль"),
                     ("запиши ещё: купить молоко", "Купить молоко"), ("Сделай ещё одну заметку: позвонить Пете", "Позвонить Пете"),
                     ("Запиши заметку ещё одну: код домофона 45К", "Код домофона 45К")]:
        out.append({"say": say, "want": {"op": "note", "title": txt, "text": txt}, "class": ["«ещё (одну)»"]})
    for s in NOT_NOTE:
        out.append({"say": s, "want": None, "class": ["не заметка"]})
    return {"about": "Набор «Заметок» по классам (tools/corpus_notes.py — пересобрать; не править руками).", "phrases": out}


def measure(path):
    sys.path.insert(0, str(ROOT / "core"))
    import capture as C
    ph = json.loads(Path(path).read_text(encoding="utf-8"))["phrases"]
    js = Path(tempfile.mkdtemp()) / "run.js"
    js.write_text('const N=require(process.argv[2]);const d=JSON.parse(require("fs").readFileSync(process.argv[3],"utf8"));'
                  'process.stdout.write(JSON.stringify(d.phrases.map(p=>N.parse(p.say))));', encoding="utf-8")
    jo = json.loads(subprocess.run(["node", str(js), str(ROOT / "android/assets/www/noteparse.js"), str(path)],
                                   capture_output=True, text=True, timeout=120).stdout)
    norm = lambda r: None if not r else {k: v for k, v in r.items() if k != "day"}  # noqa: E731
    by, okp, okf, differ, rows = defaultdict(lambda: [0, 0, 0]), 0, 0, 0, []
    for p, j in zip(ph, jo):
        gp, gf = norm(C.parse(p["say"])), norm(j)
        a, b = gp == p["want"], gf == p["want"]
        okp += a; okf += b; differ += gp != gf
        for c in p.get("class") or []:
            x = by[c]; x[0] += 1; x[1] += a; x[2] += b
        if not (a and b):
            rows.append({"say": p["say"], "pc": gp, "phone": gf, "want": p["want"]})
    return {"n": len(ph), "pc": okp, "phone": okf, "differ": differ, "classes": dict(by), "bad": rows}


def main():
    if "--measure" in sys.argv:
        f = sys.argv[sys.argv.index("--file") + 1] if "--file" in sys.argv else ROOT / "data/corpus/notes.json"
        m = measure(f)
        for c, (n, a, b) in sorted(m["classes"].items()):
            print(f"  {c:<24} {a * 100 // n:>3} % / {b * 100 // n:>3} %   ({n})")
        print(f"ИТОГ: компьютер {m['pc']} из {m['n']}, телефон {m['phone']} из {m['n']}, расходятся {m['differ']}")
        if "--json" in sys.argv:
            Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
        return
    dst = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else ROOT / "data/corpus/notes.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(build(), ensure_ascii=False, indent=0), encoding="utf-8")
    print(dst)


if __name__ == "__main__":
    main()
