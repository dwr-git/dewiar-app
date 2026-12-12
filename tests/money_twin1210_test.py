"""Стенд 10.12 (малая модель, «Деньги», money_no_dup1401): «13,71 за столовую» записано, затем упрёк «ты же не записала!» —
модель записывала ту же трату второй раз (судья 0/10) или говорила «Сейчас записала», ничего не делая (3/10). Слой, а не фраза:
действие записи идемпотентно — та же сумма, вид, валюта и день только что (15 минут), и слова не о другой покупке, — второй
раз не пишется, итог «уже записана в ЧЧ:ММ», а «записала» в ответе поправляет программа. Класс: упрёки разными словами,
«ещё одна / снова / второй» — новая трата, другая покупка той же цены — новая. Компьютер и телефон — одним правилом."""
import json, os, subprocess, sys, tempfile, time
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
os.environ["DEWIAR_STATE_DIR"] = tempfile.mkdtemp()
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import money as M  # noqa: E402
import tools_money as TM  # noqa: E402
import ledger  # noqa: E402

MP = str(ROOT / "android/assets/www/moneyparse.js")


def node(js, *args):
    r = subprocess.run(["node", "-e", js, *args], capture_output=True, text=True, timeout=60)
    if r.returncode:
        print(r.stderr[:500])
    return json.loads(r.stdout or "null")


# ---------- 1) «ещё одна» — класс, компьютер и телефон одинаково ----------
AG = [("ещё одна 150 за кофе", True), ("запиши ещё 150 за кофе", True), ("снова кофе 150", True), ("второй кофе за 150", True),
      ("и опять такси 12 рублей", True), ("два раза по 5 за проезд", True), ("повторно 13,71", True),
      ("ты ещё не записала", False), ("опять не записала!", False), ("Ещё раз: 13,71 за столовую", False), ("ты же не записала 13,71", False),
      ("почему не внесла трату?", False), ("Лира, ты так и не записала мои расходы", False), ("снова не внесла", False),
      ("ты опять ничего не записала!", False), ("опять забыла записать 13,71", False), ("ты не записала, запиши снова", False),
      ("запиши снова 13,71", False)]
js = node(f"const M=require({MP!r});console.log(JSON.stringify(JSON.parse(process.argv[1]).map(t=>M.again(t))))", json.dumps([t for t, _ in AG], ensure_ascii=False))
for (t, want), j in zip(AG, js or [None] * len(AG)):
    p = M.again(t)
    ok(p == want and j == want, f"«{t}» — {'ещё одна трата' if want else 'не новая (упрёк / повтор просьбы)'}: компьютер {p}, телефон {j}")

ST = ["Ты же не записала 13,71 за столовую!", "ты же не записала!", "купил куртку в магазине за 100", "Записала расход 13,71 руб. — кафе",
      "Лира, почему ты не внесла трату", "хлеб 1,90", "молоко 1,90"]
js = node(f"const M=require({MP!r});console.log(JSON.stringify(JSON.parse(process.argv[1]).map(t=>[...M.contentStems(t)].sort())))", json.dumps(ST, ensure_ascii=False))
for t, j in zip(ST, js or [None] * len(ST)):
    p = sorted(M.content_stems(t))
    ok(p == j, f"предметные слова «{t}»: компьютер {p}, телефон {j}")

# ---------- 2) действие записи на компьютере ----------
m = M.Money(Path(tempfile.mkdtemp()) / "money.json", currency_fn=lambda: "BYN")


def add(said, amount=13.71, cat="Кафе и рестораны", note="", t0=None):
    try:
        return TM.t_money_add({"kind": "expense", "amount": amount, "category": cat, "note": note},
                              {"money": m, "turn_text": lambda: said, "money_ground": lambda: None,
                               "turn_t0": lambda: t0 if t0 is not None else time.time() + 1})
    except TM.ToolError as e:
        return "Ошибка: " + str(e)


r = add("13,71 за столовую", note="столовая")
ok(str(r).startswith("Записано") and len(m.items) == 1, "первая запись — записано")
for said, cat in (("Ты же не записала!", "Еда"), ("ты не записала 13,71 за столовую", "Кафе и рестораны"),
                  ("Почему не внесла в расходы?", ""), ("Лира, ещё раз: запиши 13,71", "Другое")):
    r = add(said, cat=cat)
    ok(str(r).startswith("Не записано повторно") and len(m.items) == 1 and getattr(r, "out", {}).get("op") == "exists"
       and "уже записана в" in (getattr(r, "out", {}).get("say") or ""), f"упрёк «{said}» (модель: «{cat or '—'}») — второй раз не записано: {str(r)[:70]}")
r = add("ещё одна 13,71 за столовую", note="столовая")
ok(str(r).startswith("Записано") and len(m.items) == 2, "«ещё одна» — новая трата, записано")
r = add("молоко 13,71", cat="Продукты", note="молоко")
ok(str(r).startswith("Записано") and len(m.items) == 3, "другая покупка той же цены («молоко» после «столовой») — записано")
r = add("13,71 за проезд", amount=13.71, cat="Транспорт", note="проезд")
ok(str(r).startswith("Записано") and len(m.items) == 4, "«за проезд» той же суммы — другая трата, записано")
m.items[0]["created"] = int(time.time()) - 3600
m.items[1]["created"] = int(time.time()) - 3600
r = add("Ты же не записала столовую!", note="столовая")
ok(str(r).startswith("Записано") and len(m.items) == 5, "та же сумма час назад — не «только что»: записано (решают слова и проверка суммы)")
r = add("13,71 за столовую", amount=13.71, note="столовая")
ok(str(r).startswith("Не записано повторно"), "и сразу снова то же — уже записано")

# ---------- 2б) две траты той же цены в одном ходе — обе (ревью 1.1.68); категория без предмета — не предмет ----------
m.items.clear()
t0 = time.time() - 1
for said, note in (("запиши кофе 5 рублей и булку 5 рублей", "кофе"), ("запиши кофе 5 рублей и булку 5 рублей", "булка")):
    add(said, amount=5, cat="Кафе и рестораны", note=note, t0=t0)
ok(len(m.items) == 2, f"«кофе 5 и булку 5» одним ходом — обе записаны: {len(m.items)}")
m.items.clear()
for note in ("туда", "обратно"):
    add("такси туда 12 и обратно 12", amount=12, cat="Транспорт", note=note, t0=t0)
ok(len(m.items) == 2, "«такси туда 12 и обратно 12» — обе")
m.items.clear()
add("25 рублей продукты", amount=25, cat="Продукты", note="")
r = add("молоко 25", amount=25, cat="Продукты", note="молоко")
ok(str(r).startswith("Записано") and len(m.items) == 2, "«25 рублей продукты», потом «молоко 25» — другая покупка (категория — не предмет)")
js = node(f"const M=require({MP!r});const n=Date.now()/1000;"
          "const it=[{kind:'expense',amount:5,currency:'BYN',date:'2026-12-10',created:n-5,note:'кофе',category:'Кафе'}];"
          "const x={kind:'expense',amount:5,currency:'BYN',date:'2026-12-10'};"
          "console.log(JSON.stringify([!!M.twin(it,x,'ты же не записала!',n),!!M.twin(it,x,'булка',n),!!M.twin(it,x,'ты же не записала!',n,900,n-10)]))")
ok(js == [True, False, False], f"телефон: упрёк — та же; «булка» — другая; записанное в этом ходе — не повтор: {js}")

# стенд 12.12 (телефон, обе стороны 0/10): упрёк пришёл в ту же секунду, что запись (быстрые шаги экзамена), — по целым
# секундам прошлая трата выглядела «этим ходом», и повтор записывался. «В этом ли ходе» — по точному времени записи (made_at)
import time as _t  # noqa: E402
m.items.clear()
r1 = add("Потратил 13 рублей 71 копейку на столовую", amount=13.71, cat="Кафе и рестораны", note="столовую")
t0_same = float(m.items[-1]["created"]) + 0.001 if m.items[-1]["made_at"] < m.items[-1]["created"] + 0.001 else m.items[-1]["made_at"] + 0.001
# следующий ход — в ту же секунду, что запись (по целым секундам — «этот ход»)
r2 = add("А почему ты не записала в расходы? Это же расход.", amount=13.71, cat="Кафе и рестораны", note="Столовая", t0=t0_same)
ok(str(r2).startswith("Не записано повторно") and len(m.items) == 1,
   f"компьютер: упрёк в ту же секунду — не повтор записи: {str(r2)[:60]}")
r3 = add("такси обратно 13,71", amount=13.71, cat="Транспорт", note="такси", t0=m.items[-1]["made_at"] - 0.01)
ok(str(r3).startswith("Записано"), "запись этого же хода (at после начала хода) — другая трата, как было")
js = node(f"const M=require({MP!r});const n=Math.floor(Date.now()/1000)+0.1;"
          "const it=[{kind:'expense',amount:13.71,currency:'BYN',date:'2026-12-10',created:Math.floor(n),made_at:n,note:'столовую',category:'Кафе'}];"
          "const x={kind:'expense',amount:13.71,currency:'BYN',date:'2026-12-10'};"
          "console.log(JSON.stringify([!!M.twin(it,x,'Столовая',n+1,900,n+0.05),!!M.twin(it,x,'Столовая',n+1,900,n-0.05)]))")
ok(js == [True, False], f"телефон: упрёк в ту же секунду — та же; запись после начала хода — этот ход: {js}")
app_ = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok("made_at: Date.now() / 1000 }" in app_, "телефон: у траты — точное время записи (made_at)")

# ---------- 3) журнал хода: «уже записана» — не «записала сейчас» ----------
acts = [{"name": "money_add", "ok": True, "out": {"cap": "money", "op": "exists"}, "result": "Не записано повторно: эта трата уже записана в 13:05"}]
ok(not ledger.backed("Сейчас записала: 13,71 руб.", acts), "«Сейчас записала» итогом «уже записана» не подкреплено — решает проверка")
ok("сейчас ничего не сделано" in ledger.journal_text(acts), "и в журнале для проверки так и написано")
ok(ledger.backed("Записала: 13,71 руб.", [{"name": "money_add", "ok": True, "out": {"op": "add"}}]), "настоящая запись — подкреплено, как раньше")

src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok('(c.get("name") == "money" and str((c.get("args") or {}).get("op") or "") == "add")' in src,
   "поправки о трате — и у «Деньги» (money, op add — эксперт денег, по умолчанию), не только money_add")
ok('startswith("Не записано повторно")' in src and "второй раз я её не записал" in src and "and not fixed_m_" in src,
   "компьютер: «записала» после «уже записана» поправляет программа, ворота хода второй раз не говорят")
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok("M_.twin(m, x," in app and "!M_.again(said_)" in app and "Не записано повторно" in app, "телефон: money_add — то же правило (twin / again)")
ok("второй раз я её не записал" in app and 'noop ? "ledger.j.noop"' in app and "turnT0 / 1000" in app,
   "телефон: поправка, журнал хода («уже было раньше») и «в этом ходе» — как на компьютере")
if fails:
    sys.exit(1)
print("ALL OK")
