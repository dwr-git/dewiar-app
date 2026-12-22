"""Живые фразы из пакетов (19.12, первая выборка «как говорят люди»: 1600 фраз из 115 пакетов; сами фразы — личные, в
репозиторий не идут, сюда — их классы). Разборы без модели — один слой на компьютере и телефоне, сверено на обоих:
1) напоминание: «dwrapp/31-32», «123-45-67» — не время (было «31:32», «45:67»); «dewiar.com» — с точкой;
2) деньги: «не трать мои деньги» — упрёк, не вопрос о расходах; доход и расход двумя суммами — модели, а не половину;
3) музыка: «включи звук на телевизор», «включи мозг», «включи не мою музыку», «Поставь, пожалуйста,», «включи по» — не музыка.
(Деньги и музыка — ещё и в наборах data/money_phrases.json, data/music_phrases.json.)"""
import json, os, subprocess, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import when, money, music  # noqa: E402,E401
W = ROOT / "android/assets/www"
REM = [("Сегодня в 21:30 напомни - загрузить на Ютуб это dwrapp/31-32 video", "dwrapp/31-32", (21, 30)),
       ("напомни завтра в 10 позвонить по номеру 8-029-123-45-67", "8-029-123-45-67", (10, 0)),
       ("напомни в 9 вечера продлить домен dewiar.com", "dewiar.com", (21, 0)),
       ("напомни завтра в 8-45 выйти из дома", "Выйти из дома", (8, 45)),
       ("напомни завтра в 23-15 выключить свет", "Выключить свет", (23, 15)),
       ("напомни завтра в 10 оплатить счет №12-34", "№12-34", (10, 0)),          # ревью 1.2.5: номер — не время
       ("напомни в 9 вечера зайти на e.g.com", "e.g.com", (21, 0))]
js = ("const W=require(process.argv[1]+'/whenparse.js'),M=require(process.argv[1]+'/moneyparse.js'),U=require(process.argv[1]+'/musicparse.js');"
      "const a=JSON.parse(process.argv[2]);process.stdout.write(JSON.stringify({w:a.w.map(s=>{const r=W.parse(s);return r&&{text:r.text,h:new Date(r.at).getHours(),m:new Date(r.at).getMinutes()}}),"
      "m:a.m.map(s=>M.parse(s,'RUB')),u:a.u.map(s=>U.parse(s))}))")
MON = ["я не просил писать стихи, не трать мои деньги, делай только то, что я прошу", "не тратьте моё время",
       "запиши в доход (зарплата) 54788,89 руб., а в расход 40000 руб., если этот расход ещё не внесён",
       "потратил 300, а получил 500", "получил 500, потратил 300"]                # ревью 1.2.5: и глаголами, в любом порядке
QRY = ["сколько я потратил за неделю", "покажи расходы за 1 декабря и доходы за 1 декабря"]
MUS = ["Включи тогда звук на телевизор на HD-разъём.", "включи мозг", "включи не мою музыку", "Поставь, пожалуйста,", "включи по", "включи камеру"]
YES = ["включи джаз", "включи звуки природы", "включи камерную музыку", "поставь Сплин", "включи U2", "включи компьютерную музыку",
       "включи Не спеши"]                                                         # ревью 1.2.5: короткие названия и «Не…» — музыка
ph = json.loads(subprocess.run(["node", "-e", js, str(W), json.dumps({"w": [x[0] for x in REM], "m": MON + QRY, "u": MUS + YES},
                                                                     ensure_ascii=False)], capture_output=True, text=True, timeout=60).stdout)
import datetime as _d0  # noqa: E402
for (s, want, hm), j in zip(REM, ph["w"]):
    if s.lower().startswith("сегодня") and _d0.datetime.now().time() >= _d0.time(*hm):
        continue                                        # прогон поздно вечером: «сегодня в 21:30» уже прошло (полный прогон 1.2.8)
    r = when.parse(s)
    ok(r and want in r["text"] and (r["at"].hour, r["at"].minute) == hm, f"компьютер: «{s[:45]}…» → «{r and r['text']}» {r and r['at']:%H:%M}")
    ok(j and want in j["text"] and (j["h"], j["m"]) == hm, f"телефон: «{s[:45]}…» → «{j and j['text']}»")
import datetime as _dt  # noqa: E402
for s in ("напомни через 1:30 выключить духовку", "поставь таймер на 1:30"):        # ревью 1.2.5: полтора часа, а не 01:30 ночи
    r = when.parse(s)
    d = (r["at"] - _dt.datetime.now()).total_seconds() / 60 if r else 0
    jr = json.loads(subprocess.run(["node", "-e", "const W=require(process.argv[1]+'/whenparse.js');const r=W.parse(process.argv[2]);"
                                    "process.stdout.write(JSON.stringify(r&&(r.at-Date.now())/60000))", str(W), s], capture_output=True, text=True).stdout)
    ok(r and 88 <= d <= 91 and jr and 88 <= jr <= 91, f"«{s}» — через полтора часа (компьютер {d:.0f} мин, телефон {jr or 0:.0f} мин)")
# ревью 1.2.6: «в планах / в файле» — содержание, а не «куда»; «-ка» — вежливость в общем слое (lead), «Ка-тет» — название;
# «запиши в планы 28 числа…» — к «Делам» (№1413), а не к «Заметкам»
import capture, domains  # noqa: E402,E401
jn = json.loads(subprocess.run(["node", "-e", "const N=require(process.argv[1]+'/noteparse.js'),U=require(process.argv[1]+'/musicparse.js');"
                                "process.stdout.write(JSON.stringify({n:JSON.parse(process.argv[2]).map(s=>N.parse(s)),u:JSON.parse(process.argv[3]).map(s=>U.parse(s))}))",
                                str(W), json.dumps(["запиши в заметку: в планах на выходные сходить в кино", "запомни, в планах у меня поездка в Минск",
                                                    "запиши-ка купить хлеб", "запиши в наши планы поехать на море"], ensure_ascii=False),
                                json.dumps(["включите-ка джаз", "поставь Ка-тет"], ensure_ascii=False)], capture_output=True, text=True).stdout)
NOTES = [("запиши в заметку: в планах на выходные сходить в кино", "note"), ("запомни, в планах у меня поездка в Минск", "fact"),
         ("запиши-ка купить хлеб", "note"), ("запиши в наши планы поехать на море", None)]
for (s, op), j in zip(NOTES, jn["n"]):
    r = capture.parse(s)
    ok((r or {}).get("op") == op and (j or {}).get("op") == op and not str((r or {}).get("title", "")).lower().startswith("ка "),
       f"заметки: «{s}» → {op} (оба): {r}")
for s, j in zip(["включите-ка джаз", "поставь Ка-тет"], jn["u"]):
    ok((music.parse(s) or {}).get("op") == "play" and (j or {}).get("op") == "play", f"музыка: «{s}» — играть (оба)")
ok(domains.expert_of("Запиши в планы 28 числа в 10 утра утренник у сына", layers=True) == "reminders"
   and domains.expert_of("запиши купить хлеб", layers=True) == "notes", "«запиши в планы 28 числа…» — к «Делам», «запиши купить хлеб» — к «Заметкам»")
r = when.parse("напомни через 1:30 часа выключить духовку")
ok(r and r["text"] == "Выключить духовку", f"«через 1:30 часа» — текст без «часа»: {r and r['text']}")
for s, j in zip(MON, ph["m"]):
    ok(money.parse(s, "RUB") is None and j is None, f"деньги: «{s[:50]}…» — не запись и не вопрос (оба)")
for s, j in zip(QRY, ph["m"][len(MON):]):
    ok((money.parse(s, "RUB") or {}).get("op") == "query" and (j or {}).get("op") == "query", f"«{s}» — по-прежнему вопрос (оба)")
for s, j in zip(MUS, ph["u"][:len(MUS)]):
    ok(music.parse(s) is None and j is None, f"музыка: «{s}» — не музыка (оба)")
for s, j in zip(YES, ph["u"][len(MUS):]):
    ok((music.parse(s) or {}).get("op") == "play" and (j or {}).get("op") == "play", f"музыка: «{s}» — по-прежнему музыка (оба)")
print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
