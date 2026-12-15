"""Пакет 15.12 (ночной разбор): «задача остановилась: не выполнено: проверка итога не согласилась 3 раза — в выдержке файла
`outputs/security_agent.py` код обрывается посередине функции `scan_connections`». Файл был целым: проверяющий видел только
обрезанную выдержку. Гарантия — в программе, а не в просьбе к модели:
1) проверяющему прямо сказано, какие файлы целы по проверке кода (синтаксис, конец файла);
2) замечание «файл оборван / недописан / обрывается посередине» о таком файле — ложное, отбрасывается; других замечаний нет —
   решают машинные проверки (unclear), а не третий отказ подряд;
3) настоящий брак остаётся: замечание о другом файле или не об обрыве — как было; оборванный HTML код и сам видит."""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import quality as Q  # noqa: E402
import quality_task as QT  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


seen = []


def asker(reply):
    def ask(system, messages):
        seen.append(messages[-1]["content"])
        return reply
    return ask


CUT = '{"verdict": "revise", "problems": "В выдержке файла `outputs/security_agent.py` код обрывается посередине функции `scan_connections`."}'
v, p = Q.verify_task(asker(CUT), "Сделай агента безопасности", "Готово: outputs/security_agent.py", ["outputs/security_agent.py"],
                     whole=["outputs/security_agent.py"])
ok(v == "unclear" and not p, f"«код обрывается» о файле, целом по проверке кода, — отброшено: {v} {p!r}")
ok("ФАЙЛЫ ЦЕЛЫ" in seen[-1] and "outputs/security_agent.py" in seen[-1], "проверяющему сказано, какие файлы целы")
for txt in ("Файл security_agent.py обрезан — нет конца.", "outputs/security_agent.py оборван на середине.",
            "The file outputs/security_agent.py is truncated."):
    v, p = Q.verify_task(asker('{"verdict": "revise", "problems": "%s"}' % txt), "цель", "итог", ["outputs/security_agent.py"],
                         whole=["outputs/security_agent.py"])
    ok(v == "unclear", f"класс фраз об обрыве: «{txt}» → {v}")
MIX = '{"verdict": "revise", "problems": "1) outputs/security_agent.py обрывается посередине. 2) В отчёте нет таблицы портов."}'
v, p = Q.verify_task(asker(MIX), "цель", "итог", ["outputs/security_agent.py", "outputs/отчёт.md"], whole=["outputs/security_agent.py"])
ok(v == "revise" and "таблицы портов" in p and "обрывается" not in p, f"настоящее замечание остаётся, ложное — нет: {p!r}")
v, p = Q.verify_task(asker('{"verdict": "revise", "problems": "outputs/page.html обрывается — нет конца страницы."}'), "цель", "итог",
                     ["outputs/page.html", "outputs/security_agent.py"], whole=["outputs/security_agent.py"])
ok(v == "revise" and "page.html" in p, "об обрыве другого (не проверенного целым) файла — замечание остаётся")
v, p = Q.verify_task(asker(CUT), "цель", "итог", ["outputs/security_agent.py"])
ok(v == "revise", "без сведений о целых файлах — как раньше")
# ревью 1.1.84: замечания о содержании («не закончен», «incomplete») — не про обрыв файла, остаются
for txt in ("В outputs/report.html раздел «Выводы» не закончен — нет итога.", "outputs/data.json incomplete: нет цен за март."):
    v, p = Q.verify_task(asker('{"verdict": "revise", "problems": "%s"}' % txt), "цель", "итог", ["outputs/report.html", "outputs/data.json"],
                         whole=["outputs/report.html", "outputs/data.json"])
    ok(v == "revise", f"о содержании — остаётся: «{txt}»")
ok('"</html>" in Q.file_text(p, limit=10 ** 7).lower()' in (ROOT / "core/tasks_verify.py").read_text(encoding="utf-8"), "HTML целый — только с концом страницы")

# код: целый .py — без замечаний, оборванный HTML — с замечанием (в whole он не попадёт)
d = Path(tempfile.mkdtemp())
(d / "a.py").write_text("def scan_connections():\n    return []\n", encoding="utf-8")
(d / "b.html").write_text("<html><body><p>начало", encoding="utf-8")
(d / "c.py").write_text("def scan_connections(:\n", encoding="utf-8")
ok(not Q.check_file(d / "a.py", "a.py", final=True), "целый .py — проверка кода без замечаний")
ok(Q.check_file(d / "b.html", "b.html", final=True), "оборванный HTML — код видит сам")
ok(Q.check_file(d / "c.py", "c.py", final=True), "сломанный .py — код видит сам")
src = (ROOT / "core/tasks_verify.py").read_text(encoding="utf-8")
ok("whole=whole" in src and "Q.check_file(p, rel, final=True)" in src, "задача передаёт проверяющему целые по коду файлы")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
