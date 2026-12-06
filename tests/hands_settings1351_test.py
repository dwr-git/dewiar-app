"""№1351 (пакет 06.12, телефон 1.0.19): человек спросил «зачем ты лазишь в Wi‑Fi?», а Патрик полез в настройки и нажал
«Мобильный интернет», «Изменить сеть» — интернет на телефоне перестал работать. Теперь переключатели и правки сети в системных
настройках нажимаются, только если человек в этом ходе просит поменять («выключи…», «настрой…», «сделай…») или отвечает «да».
Решает программа (handsSettingsGuard в 12-tools.js) по экрану, который видела модель; в других приложениях — как раньше."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


www = Path(tempfile.mkdtemp()) / "www"
shutil.copytree(ROOT / "android/assets/www", www)
shutil.copy(ROOT / "ui/assets/entities.js", www / "entities.js")
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
JS = """async ([said, plan, app]) => {
  Object.assign(S.llm, { kind: "openai", base_url: "https://dewiar.pro/dwrapp/cloud.php?p=", api_key: "dw-x", model: "chat", cloud: true });
  S.onboarded = true; window.resolveModel = async () => "chat"; window.sleep = (ms) => new Promise(r => setTimeout(r, 5));
  const acts = [];
  const SCR = app === "tg" ? "Приложение: Telegram (org.telegram.messenger)\\n[1] текст «Мама» — нажимается\\n[2] флажок «Без звука» — выключено\\n"
    : "Приложение: Настройки (com.android.settings)\\n[1] текст «Мобильная сеть»\\n[2] нажимается «Мобильный интернет»\\n[3] переключатель — включено\\n[4] нажимается «Изменить сеть»\\n[5] нажимается «Дополнительно»\\n";
  Object.assign(D, {
    handsState: () => "on", handsScreen: () => SCR,
    handsTapText: (t) => { acts.push("tapText:" + t); return "Нажато: «" + t + "»."; },
    handsTap: (id) => { acts.push("tap:" + id); return "Нажато."; },
    handsType: () => "Введено.", handsScroll: () => "Пролистано.", handsNav: () => "Готово.", toFront: () => {},
  });
  const NL = String.fromCharCode(10, 10), seen = [];
  const sse = (o) => "data: " + JSON.stringify(o) + NL;
  const call = (name, args) => sse({ choices: [{ delta: { tool_calls: [{ index: 0, id: "c" + seen.length, function: { name, arguments: JSON.stringify(args) } }] } }] });
  window.http = async (m, u, o) => {
    if (!o.onChunk) return { status: 200, body: "{}" };
    const body = typeof o.body === "string" ? JSON.parse(o.body) : o.body; seen.push(body);
    const step = body.messages.filter(x => x.role === "tool").length;
    o.onChunk((step < plan.length ? call(...plan[step]) : sse({ choices: [{ delta: { content: "Хорошо." } }] })) + "data: [DONE]" + NL);
    return { status: 200, body: "" };
  };
  await ask(said);
  for (let i = 0; i < 300 && busy; i++) await new Promise(r => setTimeout(r, 30));
  return { acts, msgs: seen[seen.length - 1].messages.filter(x => x.role === "tool").map(x => x.content) };
}"""
SCREEN = ["phone_screen", {}]
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 393, "height": 852}); errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))

    def run(said, plan, app="set"):
        pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(700)
        return pg.evaluate(JS, [said, plan, app])

    R = run("Ты мне скажи зачем ты лазишь в wi-fi, мне настройки меняли", [SCREEN, ["phone_tap", {"id": 3}], ["phone_tap", {"text": "Изменить сеть"}],
                                                                          ["phone_tap", {"id": 2}]])
    ok(not any(a.startswith("tap") for a in R["acts"]), f"спросили «зачем» — переключатель, «Изменить сеть» и «Мобильный интернет» не нажаты: {R['acts']}")
    ok(sum(m.startswith("Ошибка: не нажато") and "спроси" in m for m in R["msgs"]) == 3, f"модель узнаёт, что сначала спросить: {[m[:60] for m in R['msgs']]}")
    R = run("посмотри, что у меня в мобильной сети", [SCREEN, ["phone_tap", {"id": 1}], ["phone_tap", {"id": 5}]])
    ok(R["acts"] == ["tap:1", "tap:5"], f"ходить по разделам и смотреть можно: {R['acts']}")
    R = run("выключи мобильный интернет", [SCREEN, ["phone_tap", {"id": 3}]])
    ok(R["acts"] == ["tap:3"], f"попросили выключить — нажато: {R['acts']}")
    R = run("да", [SCREEN, ["phone_tap", {"text": "Мобильный интернет"}]])
    ok(R["acts"] == ["tapText:Мобильный интернет"], f"ответили «да» на вопрос — нажато: {R['acts']}")
    R = run("что у меня там в чате с мамой", [SCREEN, ["phone_tap", {"id": 2}]], "tg")
    ok(R["acts"] == ["tap:2"], f"в других приложениях (не настройки) — как раньше: {R['acts']}")
    ok(not errors, f"без ошибок страницы: {errors[:2]}")
    b.close()
print("ИТОГ:", "провалов " + str(len(fails)) if fails else "всё прошло")
sys.exit(1 if fails else 0)
