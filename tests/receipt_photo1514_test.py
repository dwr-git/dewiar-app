"""№1514 (17.12, владелец, телефон): прислал фото чека с «Посмотри, пожалуйста» — Лира ответила о фото, но в расходы не
записала; следом голосом «по этому чеку, пожалуйста, добавь в мои расходы» — «я не вижу фото чека в этом сообщении».
Слои, которые дали сбой, и что теперь (компьютер и телефон одинаково):
1) фото без просьбы («посмотри», «вот», без слов) — программа сначала смотрит, не чек ли это; чек — «Это чек — …, итого X.
   Записать в расходы?»; «да / запиши / добавь» — запись прочитанного; «нет» — не записываем; не чек — фото модели, как было;
2) следующая фраза о присланном фото («по этому чеку добавь в мои расходы», «запиши в расходы» без суммы) — чек того фото
   читает программа и записывает (20 мин);
3) «по этому чеку / у этому чеку (так распознало) добавь в мои расходы», «добавь этот чек в расходы» — просьба без суммы,
   а не вопрос «сколько я потратил» (money.ASK_RX ↔ moneyparse.js);
4) модели следующая фраза уходит вместе с прошлым фото (прошлое сообщение было с фото или говорят о нём: «чек», «этот»)."""
import json, os, shutil, subprocess, sys, tempfile, time
from datetime import date
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import money as MM  # noqa: E402

fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


ASK = ["у этому чеку Пожалуйста добавь в мои расходы", "по этому чеку добавь в мои расходы", "добавь этот чек в расходы",
       "по чеку запиши в расходы", "Лира, по этому чеку, пожалуйста, добавь в мои расходы", "с фото запиши в расходы"]
node = shutil.which("node")
js = json.loads(subprocess.run([node, "-e", "global.window=globalThis;require(process.argv[3]);const M=require(process.argv[1]);"
                                "console.log(JSON.stringify(JSON.parse(process.argv[2]).map(t=>(M.parse(t,'BYN')||{}).op)))",
                                str(ROOT / "android/assets/www/moneyparse.js"), json.dumps(ASK, ensure_ascii=False),
                                str(ROOT / "android/assets/www/leadparse.js")], capture_output=True, text=True).stdout or "null") if node else [None] * len(ASK)
for t, j in zip(ASK, js):
    p = (MM.parse(t, "BYN") or {}).get("op")
    ok(p == "ask" and (j is None or j == "ask"), f"«{t}» — просьба записать без суммы (компьютер {p}, телефон {j})")
for t in ("мои расходы", "покажи мои расходы", "сколько я потратил за неделю"):
    ok((MM.parse(t, "BYN") or {}).get("op") == "query", f"«{t}» — по-прежнему вопрос о тратах")

# ---------- компьютер ----------
import acts_day as AD  # noqa: E402


class Money:
    def __init__(self):
        self.rows = []

    def twin(self, *a, **k):
        return None

    def add(self, kind, amount, cur, cat, note, day, said=None):
        it = {"id": len(self.rows) + 1, "kind": kind, "amount": float(amount), "currency": cur or "BYN", "category": cat or "Другое",
              "note": note, "date": day or date.today().isoformat()}
        self.rows.append(it)
        return it


said = []
cls = next(c for c in vars(AD).values() if isinstance(c, type) and hasattr(c, "_receipt_offer"))
e = cls.__new__(cls)
e.money, e._default_currency = Money(), lambda: "BYN"
e._say_quick = lambda msg, text, via=None, **k: said.append(msg)
e.emit = lambda *a, **k: None
RC = '{"receipt": true, "total": 6.02, "currency": "BYN", "shop": "Евроопт", "date": "", "items": ["хлеб"]}'
e.vision_ask = lambda b64, prompt, system: RC
ok(e._receipt_offer("Посмотри, пожалуйста.", ["AAAA"]) and "Записать в расходы?" in said[-1] and "6,02" in said[-1] and not e.money.rows,
   f"компьютер: просто фото чека — итог и вопрос «записать?», ничего не записано: {said[-1:]}")
ok(e._receipt_answer("у этому чеку Пожалуйста добавь в мои расходы") and len(e.money.rows) == 1 and abs(e.money.rows[0]["amount"] - 6.02) < 1e-6,
   f"компьютер: «по этому чеку добавь в расходы» — записан итог чека: {said[-1:]}")
e._receipt_offer("", ["AAAA"])
ok(e._receipt_answer("нет") and len(e.money.rows) == 1 and "не записываю" in said[-1], "компьютер: «нет» — не записываем")
e._receipt_offer("вот", ["AAAA"])
ok(e._receipt_answer("да") and len(e.money.rows) == 2, "компьютер: «да» — записано")
e.vision_ask = lambda b64, prompt, system: '{"receipt": false}'
ok(not e._receipt_offer("Посмотри, пожалуйста.", ["AAAA"]), "компьютер: на фото не чек — отвечает модель (видит фото)")
ok(not e._receipt_offer("какая это порода собаки?", ["AAAA"]), "компьютер: фото с вопросом о другом — сразу модели, чек не ищем")
src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok("self._receipt_answer(text, via) or (__import__(\"money\").receipt_past(text" in src and "self._receipt_cmd(text, lp[0], via)" in src
   and "self._receipt_offer(text, images, via)" in src and "прикладываю его снова" in src,
   "компьютер: следующая фраза — по прошлому фото (запись чека; модели — вместе с фото)")
from answer_rules import PIC_REF_RX  # noqa: E402
for t, want in (("по этому чеку добавь в мои расходы", True), ("а что на фото внизу?", True), ("какая погода", False)):
    ok(bool(PIC_REF_RX.search(t)) == want, f"«{t}» — {'о присланном фото' if want else 'не о нём'}")

# ---------- телефон: то же живьём ----------
from playwright.sync_api import sync_playwright  # noqa: E402

www = Path(tempfile.mkdtemp()) / "www"
shutil.copytree(ROOT / "android/assets/www", www)
shutil.copy(ROOT / "ui/assets/entities.js", www / "entities.js")
for f in ("i18n.data.js", "i18n.tx.js", "i18n.js"):
    shutil.copy(ROOT / "ui/assets" / f, www / f)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page()
    errs = []
    pg.on("pageerror", lambda x: errs.append(str(x)))
    pg.goto((www / "index.html").as_uri())
    pg.wait_for_timeout(800)
    pg.evaluate("""() => { S.llm.cloud = true; visionModel = async () => "vis-model"; window.RCV = '""" + RC + """';
      llmStream = async () => ({ text: window.RCV }); saveMoney([]); receiptWait = null; lastPics = null; }""")
    r = pg.evaluate("""async () => { const x = await receiptPropose(['data:image/jpeg;base64,AAAA']); return { x, m: money(), w: !!receiptWait }; }""")
    ok(r["x"] and "Записать в расходы?" in r["x"]["say"] and "6,02" in r["x"]["say"] and not r["m"] and r["w"],
       f"телефон: просто фото чека — итог и «записать?»: {r['x']}")
    r = pg.evaluate("""async () => { const x = await receiptAnswer('у этому чеку Пожалуйста добавь в мои расходы'); return { x, m: money() }; }""")
    ok(r["x"] and r["x"]["say"].startswith("По чеку:") and len(r["m"]) == 1 and abs(r["m"][0]["amount"] - 6.02) < 1e-6,
       f"телефон: «по этому чеку добавь в расходы» — записан итог: {r['x']}")
    r = pg.evaluate("""async () => { await receiptPropose(['u']); const x = await receiptAnswer('нет'); return { x, m: money() }; }""")
    ok(r["x"] and "не записываю" in r["x"]["say"] and len(r["m"]) == 1, f"телефон: «нет» — не записываем: {r['x']}")
    r = pg.evaluate("""async () => { window.RCV = '{"receipt": false}'; receiptWait = null; const x = await receiptPropose(['u']); return x; }""")
    ok(r is None, "телефон: на фото не чек — дальше модель")
    r = pg.evaluate("""() => [photoPlain('Посмотри, пожалуйста.'), photoPlain(''), photoPlain('вот'), photoPlain('что это?'),
                              photoPlain('какая это порода собаки?'), photoPlain('переведи текст')]""")
    ok(r == [True, True, True, True, False, False], f"телефон: «просто фото» — посмотри/вот/без слов, а не вопрос о другом: {r}")
    # следующая фраза без фото: чек прошлого фото читает программа (quick → «ask» + lastPics)
    r = pg.evaluate("""async () => { window.RCV = '""" + RC + """'; saveMoney([]); lastPics = { urls: ['u'], at: Date.now() };
      const x = await quick('у этому чеку Пожалуйста добавь в мои расходы'); return { x, m: money() }; }""")
    ok(r["x"] and r["x"]["say"].startswith("По чеку:") and len(r["m"]) == 1, f"телефон: фраза следом без фото — по чеку прошлого фото: {r['x']}")
    ok(not errs, f"без ошибок страницы: {errs[:2]}")
    b.close()
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok("receiptLook ? ((await receiptPropose(rcUrls)) || attQuick())" in app and "rcAns ? rcAns" in app
   and "window.DewiarMoney.receiptPast(text, (Date.now() - lastPics.at) / 1000, CUR)" in app,
   "телефон: фото без просьбы — проверка чека; «да» — запись; модели следующая фраза — вместе с фото")
print("—" * 40)
print("Провалов:", len(fails))
sys.exit(1 if fails else 0)
