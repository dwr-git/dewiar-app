#!/usr/bin/env python3
"""Замер слоя «Дел» (1.1.54): набор data/dela_phrases.json через разбор компьютера (core/when.py) и телефона (app.js в
браузере: quick() — тот путь, которым телефон ставит напоминание без модели). Печатает, что разобрано не так, и итог
«компьютер N из M, телефон K из M, расходятся L». python3 tools/dela_measure.py [--json out.json]"""
import json, re, sys
from datetime import datetime, timedelta
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
# --file — другой набор (большой: data/corpus/dela.json, tools/corpus_dela.py); --pc — только компьютер (без браузера)
SRC = Path(sys.argv[sys.argv.index("--file") + 1]) if "--file" in sys.argv else ROOT / "data/dela_phrases.json"
DATA = json.loads(SRC.read_text(encoding="utf-8"))


def at_of(want, now):
    a = want["at"]
    return now + timedelta(minutes=int(a[1:])) if a.startswith("+") else datetime.strptime(a, "%Y-%m-%d %H:%M")


def norm_text(s):
    return re.sub(r"[.\s]+$", "", str(s or "").strip().lower().replace("ё", "е"))


def rep_norm(r):
    if not r:
        return None
    r = dict(r)
    if r.get("kind") == "weekly" and sorted(r.get("days") or []) == list(range(7)):
        r = {"kind": "daily", "time": r.get("time")}
    return {k: (sorted(v) if isinstance(v, list) else v) for k, v in r.items() if k in ("kind", "days", "time", "minutes", "day")}


def judge(got, want, now):
    """-> "" (как надо) или почему не так."""
    if want is None:
        return "" if not got else f"поставил, а не должен: {got.get('text')!r} {got.get('at')}"
    if not got:
        return "не понял (ушло бы модели)"
    bad = []
    if got.get("kind") != want["kind"]:
        bad.append(f"вид {got.get('kind')} ≠ {want['kind']}")
    if norm_text(got.get("text")) != norm_text(want["text"]):
        bad.append(f"текст {got.get('text')!r} ≠ {want['text']!r}")
    wa, ga = at_of(want, now), got.get("at")
    if not ga or abs((ga - wa).total_seconds()) > 70:
        bad.append(f"время {ga:%d.%m %H:%M} ≠ {wa:%d.%m %H:%M}" if ga else "без времени")
    if rep_norm(got.get("repeat")) != rep_norm(want.get("repeat")):
        bad.append(f"повтор {rep_norm(got.get('repeat'))} ≠ {rep_norm(want.get('repeat'))}")
    return "; ".join(bad)


def pc(p, now):
    import when
    r = when.parse(p["say"], now)
    return None if not r else {"kind": r["kind"], "text": r["text"], "at": r["at"], "repeat": r.get("repeat")}


PHONE_JS = r"""async ([items]) => {
  const out = [];
  for (const it of items) {
    const made = [];
    window.addAlarm = (title, at, kind, repeat) => { made.push({ title, at: +at, kind: kind || "reminder", repeat: repeat || "" }); return { id: "x" }; };
    window.alarmCard = () => "";
    const real = Date; const fixed = new real(it.now).getTime();
    // «сейчас» для фразы: Date без аргументов и Date.now — это время
    window.Date = class extends real { constructor(...a) { super(...(a.length ? a : [fixed])); } static now() { return fixed; } };
    let r = null;
    try { r = await quick(it.say); } catch (e) { r = { err: String(e) }; }
    window.Date = real;
    out.push({ made, r: r && (r.say || r.err || "") });
  }
  return out;
}"""


def phone_rep(rep, at):
    if not rep:
        return None
    if rep.startswith("i:"):
        return {"kind": "interval", "minutes": int(rep[2:])}
    if rep.startswith("m:"):
        return {"kind": "monthly", "day": int(rep[2:]), "time": f"{at:%H:%M}"}
    days = {"daily": list(range(7)), "weekdays": [0, 1, 2, 3, 4], "weekly": [at.weekday()]}.get(rep)
    if days is None and rep.startswith("d:"):
        days = [int(c) for c in rep[2:]]
    t = f"{at:%H:%M}"
    return {"kind": "daily", "time": t} if days == list(range(7)) else {"kind": "weekly", "days": days, "time": t}


def phone_all(items):
    import shutil, subprocess, tempfile
    from playwright.sync_api import sync_playwright
    www = Path(tempfile.mkdtemp()) / "www"
    shutil.copytree(ROOT / "android/assets/www", www)
    for f in ("entities.js", "spend.js", "i18n.data.js", "i18n.tx.js", "i18n.js"):
        shutil.copy(ROOT / "ui/assets" / f, www / f)
    shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
    (www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                    capture_output=True, text=True, check=True).stdout, encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page()
        pg.route("**/*", lambda r: r.abort() if r.request.url.startswith("http") else r.continue_())
        pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(900)
        res = pg.evaluate(PHONE_JS, [items])
        b.close()
    out = []
    for it, r in zip(items, res):
        m = r["made"]
        if not m:
            out.append(None)
            continue
        x = m[0]
        at = datetime.fromtimestamp(x["at"] / 1000)
        title = x["title"]
        if x["kind"] == "timer":
            title = "Таймер"
        out.append({"kind": x["kind"], "text": title, "at": at, "repeat": phone_rep(x["repeat"], at)})
    return out


def main():
    ph = DATA["phrases"]
    nows = [datetime.strptime(p.get("now") or DATA["now"], "%Y-%m-%d %H:%M") for p in ph]
    items = [{"say": p["say"], "now": n.strftime("%Y-%m-%dT%H:%M:00")} for p, n in zip(ph, nows)]
    got_ph = [None] * len(items) if "--pc" in sys.argv else phone_all(items)
    quiet = "--quiet" in sys.argv
    by = {}
    rows, okp, okf, differ = [], 0, 0, 0
    for p, n, gf in zip(ph, nows, got_ph):
        gp = pc(p, n)
        jp, jf = judge(gp, p["want"], n), judge(gf, p["want"], n)
        okp += not jp; okf += not jf
        same = (gp is None) == (gf is None) and (gp is None or (judge(gf, {"kind": gp["kind"], "text": gp["text"], "at": gp["at"].strftime("%Y-%m-%d %H:%M"), "repeat": gp.get("repeat")}, n) == ""))
        differ += not same
        rows.append({"say": p["say"], "pc": jp, "phone": jf, "same": same, "class": p.get("class") or []})
        for c in p.get("class") or []:
            b = by.setdefault(c, [0, 0, 0])
            b[0] += 1; b[1] += not jp; b[2] += not jf
        if (jp or jf) and not quiet:
            print(f"• {p['say']}\n    компьютер: {jp or 'как надо'}\n    телефон:   {jf or 'как надо'}")
    M = len(ph)
    if by:
        print("\nПо классам (компьютер / телефон):")
        for c, (n, a, b) in sorted(by.items(), key=lambda kv: kv[1][1] / kv[1][0]):
            print(f"  {c:<24} {a * 100 // n:>3} % / {b * 100 // n:>3} %   ({n})")
    print(f"\nИТОГ: компьютер {okp} из {M}, телефон {okf if '--pc' not in sys.argv else '—'} из {M}, расходятся {differ}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps({"pc": okp, "phone": okf, "n": M, "differ": differ, "classes": by, "rows": rows},
                                                                           ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
