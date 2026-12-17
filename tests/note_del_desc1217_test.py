"""Стенд 17.12 («Живые просьбы», 0 из 10 и «до», и «после»): «У меня там где-то была поездка в Гродно или про Гродно что-то,
заметка. Удали её.» — модель звала удаление файлов без адреса или переспрашивала «удалить?» после прямого «удали». Теперь
понимает программа — один слой на компьютер и телефон (capture.parse_del / note_pick ↔ noteparse.js parseDel / notePick).
Класс: описание до и после «удали», «где-то была…», «про / о / с названием», обращение и вежливость, падежи («о поездке»).
Подходит одна — удаляет (компьютер — в корзину, телефон — с «Вернуть»); ни одной или две равных — решает модель. Не сюда:
«удали все заметки», «последнюю», «удали из списка покупок…», «запиши в заметку: удалить…»."""
import json, os, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import acts_quick  # noqa: E402
import capture  # noqa: E402

fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


TITLES = ["Поездка в Гродно, двадцатого января, гостиница у Немана", "Сериалы на зиму — Тьма и Чернобыль", "Код домофона 45К",
          "Рецепт борща", "Список покупок", "Идеи для подарка маме", "Купить молоко и хлеб"]
CASES = [("У меня там где-то была поездка в Гродно или про Гродно что-то, заметка. Удали её.", 0),
         ("удали заметку про Гродно", 0), ("Где-то была заметка про Гродно, удали её", 0), ("Заметку про сериалы удали", 1),
         ("сотри заметку о поездке в Гродно", 0), ("Лира, удали, пожалуйста, заметку с кодом домофона", 2),
         ("слушай, а убери заметку с рецептом борща", 3), ("Удалите заметку «Сериалы на зиму»", 1),
         ("там была заметка, что-то про домофон, удали её", 2), ("удали заметку про Минск", None),
         # ревью 1.1.98: по половине слов удалялась чужая — теперь нужны все названные слова
         ("удали заметку про подарок папе", None), ("удали заметку про рецепт пирога", None), ("удали заметку про подарок маме", 5),
         ("где то была заметка про борщ удали её", 3)]
NO = ["удали все заметки", "удали последнюю заметку", "удали из списка покупок хлеб", "запиши в заметку удалить спам",
      "удали заметку", "найди заметку про Гродно", "покажи заметки", "удали напоминание про Гродно", "удали файл гродно.txt",
      # ревью 1.1.98: кусок из заметки и вопрос — не удаление заметки целиком
      "удали из заметки молоко", "удали фото из заметки про Гродно", "удали картинку в заметке про борщ",
      "как удалить заметку про Гродно", "можно ли удалить заметку про борщ?", "удали из заметки про Минск слово выходные"]
for say, want in CASES:
    d = capture.parse_del(say)
    k = capture.note_pick(TITLES, d["what"]) if d else None
    ok(d is not None and k == want, f"«{say}» → {d} → {TITLES[k] if k is not None else '—'}")
for say in NO:
    ok(capture.parse_del(say) is None, f"не удаление заметки по описанию: «{say}»")
NODE = shutil.which("node")
if NODE:
    src = [s for s, _ in CASES] + NO
    js = (f"const N = require({json.dumps(str(ROOT / 'android/assets/www/noteparse.js'))}); const T = {json.dumps(TITLES, ensure_ascii=False)};"
          f"console.log(JSON.stringify({json.dumps(src, ensure_ascii=False)}.map(t => {{ const d = N.parseDel(t); return [d, d ? N.notePick(T, d.what) : -1]; }})));")
    r = subprocess.run([NODE, "-e", js], capture_output=True, text=True, timeout=30)
    ph = json.loads(r.stdout) if r.returncode == 0 else []
    pc = []
    for t in src:
        d = capture.parse_del(t)
        k = capture.note_pick(TITLES, d["what"]) if d else None
        pc.append([d, -1 if k is None else k])
    diff = [t for t, a, b in zip(src, pc, ph) if a != b]
    ok(r.returncode == 0 and not diff, f"телефон понимает так же: {diff[:3]} {r.stderr[-200:]}")


class W:
    def __init__(self):
        self.items = [{"title": t, "path": f"Заметки/{t}.md"} for t in TITLES]
        self.gone = []

    def notes(self, limit=100):
        return [dict(x) for x in self.items]

    def remove(self, p):
        self.gone.append(p)
        self.items = [x for x in self.items if x["path"] != p]


class E(acts_quick.QuickMixin):
    def __init__(self):
        self.workspace, self.said = W(), []

    def _say_quick(self, msg, said, via=None, **k):
        self.said.append(msg)

    def emit(self, *a, **k):
        pass


e = E()
ok(e._note_del_cmd(CASES[0][0]) and e.workspace.gone == [f"Заметки/{TITLES[0]}.md"] and "в корзине" in e.said[-1],
   f"компьютер: заметка про Гродно — в корзину сразу, без «удалить?»; сериалы на месте: {e.said}")
e = E()
ok(not e._note_del_cmd("удали заметку про Минск") and not e.workspace.gone, "нет такой — решает модель, ничего не тронуто")
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok("window.DewiarNotes.parseDel(t)" in app and "noteDelete(n.id, false, true)" in app and "if (ask || undo) undoBar(" in app,
   "телефон: тот же слой, удаление с «Вернуть»")
print("—" * 40)
print("Провалов:", len(fails))
sys.exit(1 if fails else 0)
