"""Большой набор «Близких» — уровень 1 «понимание без модели» (план владельца 16.12, п. 4; ворота — цифра не падает).
Написать и позвонить людям из «Близких»: одному, нескольким, в группу; обращения, вежливость, все имена («Насте», «Лёхе»,
«Людочке») и огрехи распознавания — data/people_phrases.json × tools/corpus_people.py. Было (1.2.11, компьютер): 851 из 1519,
и 194 просьбы уходили близким НЕ ТЕМИ словами: «напиши маме, чтобы купила хлеб» — «Чтобы купила хлеб», «напиши маме и
папе привет» — маме «И папе привет», «отправь маме фото» — слово «Фото». Дальше — не ниже data/corpus/people.base.json;
и ни одного сообщения по фразе, где писать не просили."""
import json, os, subprocess, sys, tempfile, time, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


tmp = Path(tempfile.mkdtemp())
subprocess.run([sys.executable, str(ROOT / "tools/corpus_people.py"), "--out", str(tmp / "p.json")], check=True, capture_output=True)
ok((tmp / "p.json").read_text(encoding="utf-8") == (ROOT / "data/corpus/people.json").read_text(encoding="utf-8"),
   "data/corpus/people.json — ровно то, что собирает tools/corpus_people.py из data/people_phrases.json")
r = subprocess.run([sys.executable, str(ROOT / "tools/corpus_people.py"), "--measure", "--json", str(tmp / "m.json")],
                   capture_output=True, text=True, timeout=600)
print(r.stdout[-1500:], r.stderr[-500:])
m = json.loads((tmp / "m.json").read_text(encoding="utf-8")) if (tmp / "m.json").exists() else {}
base = json.loads((ROOT / "data/corpus/people.base.json").read_text(encoding="utf-8"))
ok(m.get("n") == base["n"], f"набор целиком: {m.get('n')} фраз")
ok(m.get("pc", 0) >= base["pc"], f"компьютер: {m.get('pc')} (ворота — не ниже {base['pc']}): {[x['say'] for x in m.get('bad', [])][:3]}")
ok(m.get("phone", 0) >= base["phone"], f"телефон: {m.get('phone')} (ворота — не ниже {base['phone']})")
ok(m.get("differ", 99) == 0, f"компьютер и телефон понимают буква в букву: расходятся {m.get('differ')}")
sent = [x["say"] for x in m.get("bad", [{"want": None, "pc": 1, "say": "нет замера"}]) if x["want"] is None and x["pc"]]
ok(not sent, f"не просили писать или нужна голова — ничего не отправлено: {sent[:3]}")

# трудные случаи: кому — в падеже, похожие имена, вопрос Лире, второй адресат, строки сообщения (проверяющий 1.2.12)
import people_ask  # noqa: E402
H = json.loads((ROOT / "data/people_hard.json").read_text(encoding="utf-8"))
cases = [[x["say"], [{"pid": n, "name": n} for n in H["people"][x["people"]]], [{"gid": "Семья", "name": "Семья"}]] for x in H["phrases"]]
run0 = tmp / "hard.js"
run0.write_text("""const fs=require("fs"),vm=require("vm"),w=process.argv[2]+"/";global.window=global;
for(const f of ["leadparse.js","peopleparse.js"])vm.runInThisContext(fs.readFileSync(w+f,"utf8"));
console.log(JSON.stringify(JSON.parse(fs.readFileSync(0,"utf8")).map(c=>{try{return DewiarPeople.parse(...c)}catch(e){return "СБОЙ "+e.message}})))""", encoding="utf-8")
r = subprocess.run(["node", str(run0), str(ROOT / "android/assets/www")], input=json.dumps(cases), capture_output=True, text=True, timeout=60)
phone = json.loads(r.stdout) if r.returncode == 0 else [r.stderr[-300:]] * len(cases)
wrong, diff = [], []
for x, c, j in zip(H["phrases"], cases, phone):
    try:
        g = people_ask.parse(*c)
    except Exception as e:  # noqa: BLE001
        g = f"СБОЙ {e}"
    good = g is None if x["to"] is None else isinstance(g, dict) and g["to"] == x["to"] and (g["op"] == "call" if x.get("call") else g.get("text") == x["text"])
    if not good:
        wrong.append((x["say"], g))
    if g != j:
        diff.append((x["say"], j))
ok(not wrong and len(cases) >= 170, f"трудные случаи ({len(cases)}): не тому и не теми словами — ни разу: {wrong[:3]}")
ok(not diff, f"и телефон — так же: {diff[:3]}")
F = people_ask.forms
ok(F("андрей", 0) == {"андрею"} and F("рая", 0) == {"рае"} and F("ева", 0) == {"еве"} and "анастасии" in F("анастасия", 0) and "исаевой" in F("исаева", 0) and F("павел", 0) == {"павлу"} and "игорьку" in F("игорек", 0)
   and "маму" in F("мама", 1) and "мамой" in F("мама", 2) and F("марго", 0) == {"марго"}, "имена склоняются")
t0 = time.time()
for q in ("напиши маме " + "и папе " * 250, "напиши " + "маме, " * 300, "позвони " + "маме " * 300, "напиши маме " + "что " * 500, "а " * 1000):
    people_ask.parse(q, cases[0][1], [])
ok(time.time() - t0 < 2, f"длинное и странное разбирается быстро: {time.time() - t0:.2f} с")

# имена: один список на компьютере и телефоне
import close  # noqa: E402
js = (ROOT / "android/assets/www/peopleparse.js").read_text(encoding="utf-8")
ok(json.loads(js[js.index("/*NICKS*/") + 9:js.index("/*END*/")] if "/*NICKS*/" in js else js.split("const NICKS = ")[1].split(";\n")[0]) == close.NICKS,
   "уменьшительные имена — те же, что в core/close.py")
P2 = [{"pid": "s", "name": "Софья"}, {"pid": "d", "name": "Дмитрий"}]
ok(close.match_name("соне", P2) is P2[0] and close.match_name("мите", P2) is P2[1] and not close.match_name("сон", P2) and not close.match_name("сонный", P2),
   "«Соне» и «Мите» — Софья и Дмитрий, «сон» и «сонный» — нет")

P3 = [{"pid": "a", "name": "Мама"}, {"pid": "b", "name": "Мама Лены"}, {"pid": "c", "name": "Александра"}, {"pid": "d", "name": "Наталия"}]
ok(close.match_name("маме", P3) is P3[0] and close.match_name("маме Лены", P3) is P3[1] and close.match_name("Саша", P3) is P3[2] and close.match_name("Наташе", P3) is P3[3],
   "по имени от модели — тоже: «маме» — Мама, а не Мама Лены; «Саша» — Александра")

# компьютер: ушло тем, кому просили; кому-то нет — сказано честно
import engine_tools as ET  # noqa: E402
from close import CloseError  # noqa: E402
D = json.loads((ROOT / "data/people_phrases.json").read_text(encoding="utf-8"))
log, said, evs = [], [], []


class FakeClose:
    st = {"people": D["people"], "groups": D["groups"]}

    def send(self, pid, msg):
        if pid == "papa":
            raise CloseError("У Папа Dewiar ещё не открывался.")
        log.append((pid, msg))

    def call(self, pid, video=False):
        log.append((pid, video))
        return {}


e = types.SimpleNamespace(emit=lambda k, **a: evs.append((a.get("name"), a.get("status"))), close=FakeClose(),
                          _say_quick=lambda t, *a, **k: said.append((t, k.get("acts"))))
e._people_call = lambda *a: ET.ToolsMixin._people_call(e, *a)
do = lambda q: ET.ToolsMixin._people_cmd(e, q)     # noqa: E731
ok(do("Напиши маме и Вере, что мы приехали") and log == [("mama", "Мы приехали"), ("vera", "Мы приехали")]
   and said[-1] == ("Отправил маме и Вере.", ["close_send"]), f"двоим сразу: {log}, {said[-1]}")
log.clear()
ok(do("Напиши маме и папе привет") and log == [("mama", "Привет")] and "Отправил: Мама" in said[-1][0] and "Папа" in said[-1][0]
   and "не открывался" in said[-1][0], f"одному не ушло — так и сказано: {said[-1][0]}")
log.clear()
ok(do("Напиши папе привет") and not log and said[-1][0].startswith("Не получилось отправить") and not said[-1][1], f"не ушло никому: {said[-1]}")
ok(do("Набери маму") and said[-1][0] == "Звоню: Мама." and do("Позвони Людмиле по видео") and said[-1][0] == "Звоню Людмиле по видео."
   and log == [("mama", False), ("luda", True)], f"звонок: {said[-2:]}, {log}")
log.clear()
ok(do("Напиши в группу Семья: ужин в семь") and log == [("g1", "Ужин в семь")] and said[-1][0] == "Отправил в группу «Семья».", f"в группу: {said[-1]}")
n = len(said)
ok(not do("Напиши маме, чтобы купила хлеб") and not do("Отправь маме фото") and len(said) == n, "сочинить и файл — решает модель")

# телефон: та же дорожка настоящим кодом приложения
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
fn = app[app.index("async function peopleQuick(text)"):]
fn = fn[:fn.index("\n}\n") + 3]
run = tmp / "run.js"
run.write_text("""const fs=require("fs"),vm=require("vm"),w=process.argv[2]+"/";global.window=global;
for(const f of ["leadparse.js","peopleparse.js"])vm.runInThisContext(fs.readFileSync(w+f,"utf8"));
const D=JSON.parse(fs.readFileSync(process.argv[3],"utf8")),log=[];
global.clLoad=()=>D;global.persona=()=>({gender:"female"});global.PERSONAS=[{name:"Лира"}];
global.clSend=async(id,t)=>{if(id==="papa")throw new Error("У Папа Dewiar ещё не открывался.");log.push([id,t]);return{to:D.people.concat(D.groups).find(x=>(x.pid||x.gid)===id).name}};
global.closeCallFirst=async(who,pid)=>{log.push(["call",pid+who]);return pid==="andr"?null:{ok:true,text:"Звоню через Dewiar."}};
""" + fn + """
(async()=>{const o=[];for(const q of ["Напиши маме и Вере, что мы приехали","Напиши маме и папе привет","Набери маму по видео","Позвони Андрею","Напиши маме, чтобы купила хлеб"])o.push(await peopleQuick(q));
console.log(JSON.stringify([o.map(x=>x&&x.say),log]))})()""", encoding="utf-8")
r = subprocess.run(["node", str(run), str(ROOT / "android/assets/www"), str(ROOT / "data/people_phrases.json")], capture_output=True, text=True, timeout=60)
o, plog = json.loads(r.stdout) if r.returncode == 0 else ([r.stderr[-400:]] * 5, [])
ok(o[0] == "Отправила маме и Вере через Dewiar: «Мы приехали»." and plog[:2] == [["mama", "Мы приехали"], ["vera", "Мы приехали"]], f"телефон, двоим: {o[0]}")
ok("Отправила: Мама" in str(o[1]) and "не открывался" in str(o[1]), f"телефон, одному не ушло: {o[1]}")
ok(o[2] == "Звоню через Dewiar." and ["call", "mama по видео"] in plog, f"телефон, звонок: {o[2]}")
ok(o[3] is None and o[4] is None, f"телефон: у Андрея нет Dewiar — дальше, в телефонную книгу; сочинить — модели: {o[3:]}")
idx = (ROOT / "android/assets/www/index.html").read_text(encoding="utf-8")
ok(0 < idx.find('src="leadparse.js') < idx.find('src="peopleparse.js') < idx.find('src="app.js'), "peopleparse.js подключён в приложении — после leadparse.js, до app.js")
ok("(?<!" not in js and "(?<=" not in js, "без просмотра назад: старые телефоны (WebView) его не знают")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
