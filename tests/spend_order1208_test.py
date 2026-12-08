"""Траты: одна категория — одно место, новые сверху, со временем (1.1.54; владелец 08.12: «в „Транспорте“ такси, и тут же
отдельно „Такси“ — с другим такси… в тратах за день отсортировано с утра до вечера, может наоборот — чем свежее, тем выше?
и может быть время траты?»):
— своя категория, которую назвала модель («Такси», «Парикмахер», «Сладости», «Связь и сервисы»), в итогах — внутри общей по
  тем же словам, что и запись; не узнали («Работа») — своя; компьютер (money.show_category) и телефон (DewiarSpend.show с
  DewiarMoney) — одинаково;
— время записи (created) идёт через синхронизацию в обе стороны; списки — новые сверху, у записи — время."""
import json, os, subprocess, sys, tempfile, time
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import money as M  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


CASES = {"Такси": "Транспорт", "такси": "Транспорт", "Бензин": "Транспорт", "Парикмахер": "Красота и спорт", "Сладости": "Продукты",
         "Связь и сервисы": "Дом и связь", "Аптека": "Здоровье", "Кафе": "Кафе и рестораны", "Еда": "Продукты", "Транспорт": "Транспорт",
         "Работа": "Работа", "Ремонт балкона": "Дом и связь", "Другое": "Другое"}
got_py = {c: M.show_category(c, "expense", "") for c in CASES}
ok(got_py == CASES, f"компьютер: своя категория — внутри общей: {[(c, g) for c, g in got_py.items() if g != CASES[c]]}")
js = r"""
global.window = global;
require(process.argv[2]); require(process.argv[3]);
const cases = JSON.parse(process.argv[4]), out = {};
for (const c of Object.keys(cases)) out[c] = DewiarSpend.show(c, "");
const l = [{ date: "2026-12-07", created: 100 }, { date: "2026-12-07", created: 300 }, { date: "2026-12-06", created: 999 }, { date: "2026-12-07" }];
const t = new Date(2026, 11, 7, 14, 5).getTime() / 1000;
process.stdout.write(JSON.stringify({ show: out, order: l.slice().sort(DewiarSpend.newest).map(x => x.created || 0), at: DewiarSpend.at({ created: t }), none: DewiarSpend.at({}) }));
"""
f = Path(tempfile.mkdtemp()) / "run.js"; f.write_text(js, encoding="utf-8")
r = subprocess.run(["node", str(f), str(ROOT / "android/assets/www/moneyparse.js"), str(ROOT / "ui/assets/spend.js"), json.dumps(CASES, ensure_ascii=False)],
                   capture_output=True, text=True, timeout=60)
ok(r.returncode == 0, f"телефонный показ запускается: {r.stderr[:200]}")
j = json.loads(r.stdout or "{}")
ok(j.get("show") == CASES, f"телефон: так же, как компьютер: {[(c, g) for c, g in (j.get('show') or {}).items() if g != CASES[c]]}")
ok(j.get("order") == [300, 100, 0, 999], f"новые сверху: день, потом время записи: {j.get('order')}")
ok(j.get("at") == " · 14:05" and j.get("none") == "", f"время записи в строке: {j.get('at')!r}")
# время записи — через синхронизацию
tmp = Path(tempfile.mkdtemp())
m = M.Money(tmp / "money.json")
x = m.upsert({"id": "p1", "date": "2026-12-07", "kind": "expense", "amount": 3, "currency": "BYN", "category": "Продукты", "note": "", "created": 1796650000})
ok(x.get("created") == 1796650000, "с телефона пришло время записи — компьютер его сохраняет")
y = m.upsert({"id": "p2", "date": "2026-12-07", "kind": "expense", "amount": 3, "currency": "BYN", "category": "Продукты", "note": "", "created": "x"})
ok(abs(int(y.get("created")) - time.time()) < 5, "нет времени (старый телефон) — время прихода")
snap = (ROOT / "core/sync_snap.py").read_text(encoding="utf-8")
sy = (ROOT / "android/www-src/app/16-sync.js").read_text(encoding="utf-8")
ok('d["created"] = int(m["created"])' in snap and "created: +x.created" in sy and "created: +d.created" in sy, "created уходит и приходит на обеих сторонах")
pay = (ROOT / "ui/studio/pay.js").read_text(encoding="utf-8"); sh = (ROOT / "android/www-src/app/14-sheets.js").read_text(encoding="utf-8")
ok("sort(DewiarSpend.newest)" in pay and "DewiarSpend.clock(x)" in pay and "S_.clock(x)" in sh and "+q.created" in sh, "студия и телефон: новые сверху, со временем")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
