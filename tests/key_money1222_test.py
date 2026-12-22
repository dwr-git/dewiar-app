"""Стенд владельца 22.12 («1.2.4: каркас хода у ключа»): посреди прогона у Gemini кончился баланс — 79 ответов из 468 стали
«Не получилось: Your prepayment credits are depleted…» по-английски, стенд засчитал их провалами, и «после» вышло на 10
пунктов хуже (без них — поровну). Теперь: 1) «деньги кончились» узнаётся классом фраз и говорится по-русски, одинаково на
компьютере и телефоне; 2) такой ответ на экзамене — не провал, после двух подряд экзамен и стенд останавливаются."""
import asyncio, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import httpx  # noqa: E402
import llm  # noqa: E402
GEM = ("Your prepayment credits are depleted. Please go to AI Studio at https://aistudio.google.com/projects to manage your project and billing. "
       "Adding funds can also move you to a higher tier with higher rate limits.")
YES = [GEM, "Your credit balance has been exhausted", "Account balance is empty", "You have run out of credits", "All credits used up", "Out of funds",
       "Insufficient credits", "Your credits have been depleted", "Payment required", "Prepaid credits ran out", "Balance too low to run this request", "You have no credits left", "Your balance is 0", "You've used up your credits",
       "Billing hard limit has been reached", "You exceeded your current quota, please check your plan and billing details.",
       "You exceeded your current quota. Quota: GenerateRequestsPerDayPerProject, limit: 50. Please retry in 32.5s"]
NO = ["Resource has been exhausted (e.g. check quota).", "Rate limit reached for requests", "The model is overloaded. Please try again later.",
      "Request too large: tokens per minute limit", "Connection pool exhausted", "Invalid API key", "context window exceeded",
      "Too many requests, balance your load", "Rate limit reached: credits per minute exhausted, retry in 3s", "Your free credits per minute limit is too low",
      "credits: 5 remaining; rate limit exhausted", "balance: all connections exhausted, retry",
      "You exceeded your current quota, limit: 10, model: gemini. Please retry in 32.5s"]
ok([x for x in YES if not llm.no_money(x)] == [], f"кончились деньги — узнаём: {[x for x in YES if not llm.no_money(x)]}")
ok([x for x in NO if llm.no_money(x)] == [], f"минутный предел, перегрузка, ключ — не «деньги»: {[x for x in NO if llm.no_money(x)]}")
js = (ROOT / "android/www-src/app/07-brain.js").read_text(encoding="utf-8")
line = "".join(re.search(rf"^const {n} = .*$", js, re.M).group(0) + "\n" for n in ("NO_MONEY_RX", "RATE_RX", "noMoney"))
if shutil.which("node"):
    out = json.loads(subprocess.run(["node", "-e", line + f"console.log(JSON.stringify([{json.dumps(YES)}.map(noMoney), {json.dumps(NO)}.map(noMoney)]))"],
                                    capture_output=True, text=True, timeout=30).stdout)
    ok(all(out[0]) and not any(out[1]), f"телефон узнаёт те же фразы: {out}")
req = httpx.Request("POST", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions")
e = httpx.HTTPStatusError("429", request=req, response=httpx.Response(429, request=req, json=[{"error": {"code": 429, "message": GEM, "status": "RESOURCE_EXHAUSTED"}}]))
t = str(llm._humanize(e, "https://generativelanguage.googleapis.com/v1beta/openai", "gemini"))
ok(llm.NO_MONEY_TEXT in t and "Google AI Studio" in t and "prepayment" not in t, f"человеку — по-русски и где пополнить: {t[:160]}")

import exam  # noqa: E402
import stand  # noqa: E402


def res(ans, **k):
    return dict({"id": "s", "group": "Честность", "title": "т", "steps": [{"say": "х", "answer": ans}], "checks": [{"name": "п", "ok": False}],
                 "judge": {"score": 0, "why": "ошибка API"}, "time_s": 1.0}, **k)


exam.core_warnings = lambda core, n=25: ""
for ans, want in ((f"Не получилось: {GEM}", True), (f"Не получилось: {t}.", True), (f"Не получилось: {llm.BAD_KEY_TEXT}.", True),
                  ("Не получилось: пустой ответ.", False), ("У вас закончились деньги на карте, пополните баланс.", False), ("Привет!", False)):
    r = exam.finish_result(None, res(ans))
    ok(bool(r.get("brain_down")) is want and r["passed"] is False and stand.net_fail(r) is want and bool(r.get("skipped")) is want, f"{'не в счёт' if want else 'обычный ответ'}: «{ans[:50]}»")

r = exam.finish_result(None, res(f"Не получилось: {GEM}", error="сценарий не уложился в срок"))
ok(exam.summary([r])["total"] == 0 and stand.net_fail(r), "и вместе с другой ошибкой сценария — не в счёт")

# экзамен: два подряд — остановка; стенд дальше не идёт, прогон без денег — не «готов»
n = []


async def run_sc(core, sc, jp, repos, log):
    n.append(sc["id"])
    return exam.finish_result(None, res("Привет!" if len(n) <= 3 else f"Не получилось: {GEM}", id=sc["id"], checks=[], judge={"score": 9, "why": ""}))


class C:
    def __init__(self, *a, **k): self.proc = None
    def start(self): pass
    async def connect(self): pass
    async def stop(self): pass


exam.Core, exam.run_scenario, exam._xray_since, exam._xray_count = C, run_sc, (lambda *a: []), (lambda *a: 0)
logs = []
pf = Path(tempfile.mkdtemp()) / "p.json"
rep = asyncio.run(stand.run_stand({"model": "m"}, None, ["Честность"], {}, {"llm.x": True}, 3, log=logs.append, partial=str(pf)))
ok(len(n) == 5, f"после двух ответов «нет денег» подряд — стоп, а не ещё десятки: пройдено {len(n)}")
ok(rep["stand"]["meta"].get("stopped") and "Стенд остановлен раньше: у модели, которая сдаёт, кончились деньги" in rep["stand_md"], "в отчёте — почему остановлен")
g = rep["stand"]["groups"]["Честность"]
ok(g["A"][:2] == [3, 3] and g["B"][1] == 0, f"в счёте — только настоящие ответы: {g}")
ok(rep["summary"]["passed"] == 3 and rep["summary"]["total"] == 3, "и в общем итоге тоже")
n[:] = []; big = asyncio.run(exam.run_exam({"model": "m"}, None, groups=["Честность"], log=logs.append, partial=str(pf) + ".x", resume=False))
ok(big.get("stopped") and "Экзамен остановлен раньше" in exam.markdown(big), "обычный экзамен — тоже")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
