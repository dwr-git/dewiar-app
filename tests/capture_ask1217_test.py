"""№631 (17.12, Huawei P60 Pro): «нажимаю виджет на рабочем столе, спрашиваю „Ира, какая будет завтра погода“ — а она
записывает это в „Идеи“». Класс: после значка «Записать» сказан вопрос или просьба к Лире (с именем и без, имя с огрехом
распознавания, без «?» — распознавание его не ставит) → ответ, как в чате, приложение не уходит на рабочий стол. Мысли,
списки дел, «купить как можно больше…» — по-прежнему в «Идеи»."""
import json, os, re, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


src = (ROOT / "android/www-src/app/13-notes.js").read_text(encoding="utf-8")
ask = (ROOT / "android/www-src/app/09-brain-ask.js").read_text(encoding="utf-8")
ok("const capAsk = cap && !fast && !att.length && captureAsk(text)" in ask and "if (cap && !capAsk) captureBack();" in ask,
   "вопрос после «Записать» — не в «Идеи» и не на рабочий стол")
built = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok("function captureAsk(" in built, "app.js собран с проверкой (tools/app_join.py)")
m = re.search(r"const CAP_ASK = .*?\nfunction captureAsk\(text\) \{.*?\n\}\n", src, re.S)
ok(m is not None, "код проверки найден")
NODE = shutil.which("node")
if m and NODE:
    ASK = ["Ира какая будет завтра погода", "Лира, какая будет завтра погода", "Лера сколько стоит доллар",
           "какая завтра погода", "Будет ли завтра дождь", "Скажи, кто выиграл матч", "Лира, расскажи анекдот",
           "почему небо голубое", "а когда у меня встреча", "Мира, где ближайшая аптека", "Сколько ехать до Казани",
           "сделать ремонт на кухне?", "Пожалуйста, подскажи рецепт блинов",
           "what's the weather tomorrow", "Lira, how far is the moon"]
    IDEA = ["Купить как можно больше молока к выходным", "Сделать ремонт на кухне", "идея для книги: герой просыпается в лесу",
            "Позвонить маме вечером", "Кира любит рисовать — купить ей краски", "Новый логотип в зелёных тонах",
            "Как я провёл лето — тема для поста", "Ира придёт в пятницу", "Buy more milk", "Whatever happens, call grandma on Sunday",
            # ревью 1.1.98: мысли, похожие на вопрос
            "Когда вернусь из отпуска разобрать шкаф", "Как только получу зарплату купить велосипед", "Чем больше читаю, тем меньше знаю",
            "Кто рано встаёт, тому бог подаёт", "Найди время на спорт", "Проверь шины перед поездкой", "Скажи Саше про день рождения",
            "Когда будем в Минске зайти в музей"]
    js = (ROOT / "android/assets/www/leadparse.js").read_text(encoding="utf-8") + "\n" + \
        "const persona = () => ({ name: 'Лира' });  // имя по-английски — свой прогон ниже\n" + m.group(0) + \
        f"\nconst A = {json.dumps(ASK, ensure_ascii=False)}, I = {json.dumps(IDEA, ensure_ascii=False)};\n" + \
        "console.log(JSON.stringify({ a: A.filter(x => !captureAsk(x)), i: I.filter(x => captureAsk(x)) }));"
    js = "var window = globalThis;\n" + js
    r = subprocess.run([NODE, "-e", js], capture_output=True, text=True, timeout=30)
    out = json.loads(r.stdout or "{}") if r.returncode == 0 else {}
    ok(r.returncode == 0, f"node: {r.stderr[-300:]}")
    ok(out.get("a") == [], f"вопросы и просьбы — к Лире ({len(ASK)} фраз), мимо: {out.get('a')}")
    ok(out.get("i") == [], f"мысли — в «Идеи» ({len(IDEA)} фраз), лишние: {out.get('i')}")
print("—" * 40)
print("Провалов:", len(fails))
sys.exit(1 if fails else 0)
