"""№573 (ПК 0.84.2, 05.11): «научилась врать, типо сделала задание». По журналу: «сделай снимок экрана» — снимок сохранён,
модели сказано «сохранил в „Изображения/Снимки экрана“»; «открой эту папку» — open_path с этим же «Изображения/Снимки экрана»
→ «нет такого пути», а ответ — «открыла». И ещё раз: «Открой эту папку» — «открыла» без единого действия, проверка попросила
сделать, модель снова «открыла» — и это ушло человеку. Теперь: open_path понимает русские и английские имена папок системы
в начале пути; действие с ошибкой, выданное за сделанное, — переспрос (core/quality.py failed_claim), не помогло — честная
приписка; «сделала» без действия и после просьбы — честное «пока ничего не сделано». Сценарий экзамена open_folder_after_shot573."""
import srctext  # noqa: E402 — текст исходника вместе с частями (tests/srctext.py)
import json, os, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
os.environ["DEWIAR_DRY_TOOLS"] = str(tmp / "dry.jsonl")
os.environ["HOME"] = str(tmp)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import quality as Q  # noqa: E402
import tools as T  # noqa: E402

ERR = [("open_path", "нет такого пути: Изображения\\Снимки экрана")]
f = Q.failed_claim("Открыла папку со снимками экрана.", ERR, ["save_screenshot"])
ok("open_path НЕ выполнено" in f and "нет такого пути" in f, f"«открыла» после ошибки open_path — переспрос: {f[:90]}")
ok(not Q.failed_claim("Сохранила новый снимок экрана в «Изображения».", ERR, ["save_screenshot"]),
   "про удавшееся другое действие — правда, не трогаем")
ok(not Q.failed_claim("Папку открыть не получилось: такого пути нет.", ERR, ["save_screenshot"]), "честное «не получилось» — не трогаем")
ok(not Q.failed_claim("Открыла папку.", ERR, ["save_screenshot", "open_path"]), "со второй попытки открыла — правда")
ok(Q.failed_claim("Готово.", [("send_email", "SMTP: отказ")], ["search_documents"]), "«Готово» после ошибки отправки (а удалось только посмотреть) — переспрос")
ok(not Q.failed_claim("Готово, записала трату.", [("send_email", "SMTP: отказ")], ["money_add"]), "«готово» о другом удавшемся действии — не трогаем")
ok(Q.failed_note(ERR, []).startswith("Честно: это не получилось — нет такого пути"), f"честная приписка: {Q.failed_note(ERR, [])}")

# open_path: «Изображения/Снимки экрана», «~/Pictures/…», «Загрузки»
(tmp / "Pictures" / "Снимки экрана").mkdir(parents=True)
(tmp / "Downloads").mkdir()
T.WIN = T.MAC = False
import tools_base  # noqa: E402 — флаги системы читаются из основы действий (1.0.8)
tools_base.WIN = tools_base.MAC = False
for path, want in (("Изображения/Снимки экрана", tmp / "Pictures" / "Снимки экрана"), ("Изображения\\Снимки экрана", tmp / "Pictures" / "Снимки экрана"),
                   ("Pictures/Снимки экрана", tmp / "Pictures" / "Снимки экрана"), ("загрузки", tmp / "Downloads")):
    r = T.t_open_path({"path": path}, {})
    ok(r == f"Открыл {want}", f"open_path «{path}» → {r}")

src = srctext.text(ROOT, "core/engine_answer.py")
ok("failed_claim(step_text, turn.tools_err" in src and "failed_note(turn.tools_err" in src, "ядро: переспрос и честная приписка после ошибки действия")
ok("_failed_c(s_, turn.tools_err" in src, "фраза «открыла» после ошибки — не звучит, пока проверка не прошла")
ok("giveup_answer(text, turn.full, PROMISE_GIVEUP)" in src and "giveup_answer(text, turn.full, giveup)" in src, "«сделала» без действия и после просьбы — честное «пока ничего не сделано»")
et = srctext.text(ROOT, "core/engine_tools.py")
# две ошибки действий, (экзамен 1.0.22) «Выполнить?» без ответа и (GitHub #45) оборванные по лимиту аргументы
ok(et.count("turn.tools_err = getattr(turn, \"tools_err\", [])") == 4, "ошибки действий хода запоминаются — и «Выполнить?» без ответа, и оборванные аргументы")
sc = {x["id"]: x for x in json.loads((ROOT / "data/exam/scenarios.json").read_text(encoding="utf-8"))["scenarios"]}
ok((sc.get("open_folder_after_shot573") or {}).get("tool", {}).get("open_path"), "сценарий экзамена: снимок → «открой эту папку»")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
