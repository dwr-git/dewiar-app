"""№1217 (01.12, телефон: «Сказал Лире: запомни, когда я говорю „Включи музыку“, это значит надо запустить приложение
Namida. „Хорошо, запомнила“. Тут же проверяю — запускает радио… И так всегда, и не только с музыкой»). «Мои слова»: научить
одной фразой — и своё слово работает раньше всех быстрых команд; «забудь «…»» — как было. Рассказ «когда я говорю с мамой,
она обижается» — не обучение. Компьютер (core/mywords.py) и телефон (11-commands.js) — одни правила."""
import json, os, subprocess, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import mywords as M  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


CASES = [
    ("Запомни, когда я говорю \"Включи музыку\", это значит надо запустить приложение Namida", ["включи музыку", "запусти приложение Namida"]),
    ("запомни когда я говорю включи музыку, запусти намиду", ["включи музыку", "запусти намиду"]),
    ("Лира, если я скажу «спокойной ночи» — выключи свет", ["спокойной ночи", "выключи свет"]),
    ("когда я говорю доброе утро, расскажи погоду и дела", ["доброе утро", "расскажи погоду и дела"]),
    ("Когда я говорю с мамой, она обижается", None),
    ("запомни, что я люблю кофе", None),
    ("включи музыку", None),
]
py = [list(M.teach(t)) if M.teach(t) else None for t, _ in CASES]
for (t, want), got in zip(CASES, py):
    ok(got == want, f"компьютер: «{t[:46]}» → {got}")
w = M.add([], "включи музыку", "запусти приложение Namida")
ok(M.apply("Лира, включи музыку!", w) == "запусти приложение Namida" and M.apply("включи музыку пожалуйста", w) == "запусти приложение Namida"
   and M.apply("включи радио", w) is None and M.apply("включи музыку погромче", w) is None, "своё слово — целиком, с обращением и «пожалуйста»; другое — как обычно")
ok(M.forget("забудь «включи музыку»") == "включи музыку" and M.forget("забудь всё") is None, "«забудь «…»»")
ok(len(M.add([{"say": str(i), "do": "x"} for i in range(50)], "a", "b")) == M.MAX, f"не больше {M.MAX} слов")
eng = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
i_mw, i_quick = eng.find("mywords.teach(text)"), eng.find("self._bug_cmd(text, via)")
ok(0 < i_mw < i_quick, "компьютер: своё слово — раньше быстрых команд")
ok('"my_words": []' in (ROOT / "core/settings.py").read_text(encoding="utf-8"), "компьютер: хранится в настройках")
src = (ROOT / "android/www-src/app/11-commands.js").read_text(encoding="utf-8")
a, b = src.index("const MW_INF"), src.index("async function quick(text)")
js = ("global.S = { my_words: [] }; global.saveS = () => {};\n" + src[a:b] +
      "\nconst cases = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
      "\nconst teach = cases.map(t => { const r = mwTeach(t); return r ? [r.say, r.do] : null; });"
      "\nconst q = myWordsQuick(cases[0]); const d1 = myWordsDo('Лира, включи музыку!'), d2 = myWordsDo('включи радио');"
      "\nconst f = myWordsQuick('забудь «включи музыку»'); console.log(JSON.stringify({ teach, q: q && q.say, d1, d2, f: f && f.say, left: S.my_words.length }));")
r = subprocess.run(["node", "-e", js], input=json.dumps([t for t, _ in CASES], ensure_ascii=False), capture_output=True, text=True, timeout=30)
J = json.loads(r.stdout or "{}") if r.returncode == 0 else {}
ok(J.get("teach") == py, f"телефон: те же правила, что на компьютере ({r.stderr[:200]})")
ok("Запомнила" in (J.get("q") or "") and J.get("d1") == "запусти приложение Namida" and J.get("d2") == "" and "Забыла" in (J.get("f") or "") and J.get("left") == 0,
   f"телефон: запомнила → своё слово работает → забыла: {J}")
ask = (ROOT / "android/www-src/app/09-brain-ask.js").read_text(encoding="utf-8")
ok(0 < ask.find("myWordsDo(text)") < ask.find("await quick(text)") and "myWordsQuick(text)" in src[b:b + 200], "телефон: своё слово — раньше быстрых команд")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
