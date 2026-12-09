"""№1394 (09.12, пакет): две задачи «Генеральный договор» остановились — «застрял: много раз повторил одно и то же». Модель
двадцать раз подряд слала run_python и write_file с кодом «[убрано из памяти: 7467 знаков]»: память задачи заменила её
большой код пометкой, а переписать 7 тысяч знаков заново она не могла. Слой (было №986 — только ошибка-подсказка): большой
текст при чистке памяти программа кладёт в _out/mem/, пометка несёт ключ, и вызов с пометкой программа сама разворачивает
обратно — тот же код выполняется. Класс: run_python (code), write_file (content), пометка внутри текста; пометка без ключа
(старые задачи) — по-прежнему понятная ошибка."""
import json
import re

from task_mock import Host, Mock, done, ok, wait_for
import tasks as TK

A = "Договор"
seen = {}
mock = Mock({})
BIG = "x = 41\n" + "# строка образца договора\n" * 260 + "print('ВЕРНУЛОСЬ', x + 1)\n"
DOC = "Пункт договора. " * 200


def stub_of(req, what):
    lj = json.dumps(req["messages"], ensure_ascii=False)
    m = re.findall(r"\[убрано из памяти: %d знаков · #[0-9a-f]{8}[^\]]*\]" % len(what), lj)
    return m[-1] if m else ""


def again_code(req):
    seen["code_stub"] = stub_of(req, BIG)
    return ("run_python", {"code": seen["code_stub"] or "[убрано из памяти: 1 знаков]"})


def again_doc(req):
    seen["doc_stub"] = stub_of(req, DOC)
    return ("write_file", {"path": "outputs/копия.md", "content": "Шапка\n" + (seen["doc_stub"] or "[убрано из памяти: 1 знаков]")})


def look(req):
    lj = json.dumps(req["messages"][-3:], ensure_ascii=False)
    seen["ran"] = seen.get("ran") or "ВЕРНУЛОСЬ 42" in lj
    try:
        seen["copy"] = (t.dir / "outputs" / "копия.md").read_text(encoding="utf-8")
    except OSError:
        seen["copy"] = ""
    return ("log", {"text": "посмотрел"})


steps = [("run_python", {"code": BIG}), ("write_file", {"path": "outputs/договор.md", "content": DOC})]
steps += [("run_python", {"code": f"print({k})"}) for k in range(24)]
steps += [again_code, look, again_doc, look, ("show", {"path": "outputs/копия.md"}), ("finish", {"summary": "Готово."})]
mock.scripts[A] = steps
host = Host(mock)
tm = TK.TaskManager(host)
t = tm.create(A, "Проверка возврата из памяти")
ok(wait_for(lambda: t.status in ("done", "failed"), 120), f"задача закончилась ({t.status} {t.error})")
ok(bool(seen.get("code_stub")), f"старый большой код в памяти — пометкой с ключом: {seen.get('code_stub')!r}")
ok(seen.get("ran") is True, "вызов с пометкой вместо кода — программа вернула код и выполнила его (ВЕРНУЛОСЬ 42)")
ok(bool(seen.get("doc_stub")) and seen.get("copy", "").startswith("Шапка\nПункт договора.") and seen["copy"].count("Пункт договора.") == 200,
   "пометка внутри содержимого write_file — развёрнута в исходный текст")
jr = (t.dir / "журнал.md").read_text(encoding="utf-8")
ok("🧷 Вернула из памяти" in jr, "журнал говорит, что текст возвращён из памяти")
ok("застрял" not in (t.error or ""), "задача не застревает")

# пометка без ключа (задачи до 1.1.59) и чужой ключ — понятная ошибка, не тихий мусор
tc = tm.create("Старая", "x", start=False)
r = tm._tool(tc, "run_python", {"code": "[убрано из памяти: 3543 знаков]"})
ok(r.startswith("Ошибка") and "не код" in r, f"пометка без ключа — понятная ошибка: {r[:90]}")
r = tm._tool(tc, "run_python", {"code": "[убрано из памяти: 3543 знаков · #deadbeef]"})
ok(r.startswith("Ошибка") and "не код" in r, "ключа нет в памяти программы — та же понятная ошибка")
(tc.dir / "_out" / "mem").mkdir(parents=True, exist_ok=True)
(tc.dir / "_out" / "mem" / "0123abcd.txt").write_text("кусок " * 400, encoding="utf-8")
r = tm._tool(tc, "write_file", {"path": "outputs/f.md", "content": "[убрано из памяти: 2400 знаков · #0123abcd]", "append": True})
ok(r.startswith("Ошибка") and not (tc.dir / "outputs" / "f.md").exists(),
   f"дописывание (append) с пометкой — не разворачиваем: тот же кусок дважды был бы дублем (ревью 1.1.59): {r[:80]}")
r = tm._tool(tc, "run_python", {"code": "[убрано из памяти: 3 знаков · #../../x]"})
ok(r.startswith("Ошибка"), "ключ — только 8 шестнадцатеричных знаков: путь за пределы папки не пройдёт")
done()
