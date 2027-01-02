"""«Мой месяц с Лирой» (0.61; план «Лира — любимица всех»: «итоги месяца: что сделали, сколько дел и напоминаний, траты по
категориям, лучшие моменты»). Всё считается здесь, на компьютере, из того, что уже есть: «Дела» (done.json), напоминания
(журнал «прозвенело»), «Деньги», заметки, дневник, «Дозор», «Заботливая память». В интернет ничего не уходит.

gather(eng, ym) -> {ym, title («октябрь»), done {n, best_day, best_n, streak, top}, rem {n}, money {cur, expense, income,
cats}, notes {n}, diary {days}, watch {n}, care {n}, empty}. context(d) — строки для модели («расскажи мой месяц»).
Студия: карточка на «Главной» в первые 7 дней месяца — о прошлом; голосом — «как прошёл мой месяц?» (инструмент month)."""
import datetime as dt
import re
from pathlib import Path

MONTHS = ["январь", "февраль", "март", "апрель", "май", "июнь", "июль", "август", "сентябрь", "октябрь", "ноябрь", "декабрь"]
MONTHS_GEN = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]
MONTHS_IN = ["январе", "феврале", "марте", "апреле", "мае", "июне", "июле", "августе", "сентябре", "октябре", "ноябре", "декабре"]


def _cats(cats):
    """Куда ушли деньги: четыре самые большие категории, остальные — одной строкой «Остальное», чтобы сумма строк сходилась
    с «потрачено» (отчёт №405, 29.10: «верх правильный, низ не добавлено» — показывались только три)."""
    cats = sorted(cats, key=lambda x: -(x.get("sum") or 0))
    if len(cats) <= 5:
        return cats
    return cats[:4] + [{"name": "Остальное", "sum": round(sum(x.get("sum") or 0 for x in cats[4:]), 2), "rest": True}]


def bounds(ym):
    y, m = (int(x) for x in ym.split("-"))
    start = dt.date(y, m, 1)
    end = dt.date(y + (m == 12), m % 12 + 1, 1)
    return start, end


def prev_ym(today=None):
    d = (today or dt.date.today()).replace(day=1) - dt.timedelta(days=1)
    return f"{d.year}-{d.month:02d}"


def _in(d, start, end):
    return start <= d < end


def _norm(t):
    return re.sub(r"[^\wё]+", " ", str(t or "").lower().replace("ё", "е")).strip()


def _month_done(eng, start, end):
    return sorted((x for x in (eng.done.items or []) if _in(dt.datetime.fromtimestamp(x["at"] / 1000).date(), start, end)), key=lambda x: x["at"])


def one_off(eng, items, start, end):
    """Разовые дела из items: без того, что повторяется (владелец 02.01: «„Пора выключать компьютер“ — у меня каждый день…
    данные не должны браться из повторяемых событий»). Повторяется — то же название или то же напоминание сделано в другой
    день (журнал за месяц и по 45 дней вокруг) либо это нынешняя привычка по расписанию."""
    days, a, b = {}, start - dt.timedelta(days=45), end + dt.timedelta(days=45)
    for x in eng.done.items or []:
        d = dt.datetime.fromtimestamp(x["at"] / 1000).date()
        if _in(d, a, b):
            for k in (("t", _norm(x.get("title"))), ("r", str(x.get("rid") or ""))):
                if k[1]:
                    days.setdefault(k, set()).add(d)
    ids, texts = eng._habits(True) if hasattr(eng, "_habits") else (set(), set())
    hn = {_norm(t) for t in texts} - {""}
    rep = lambda x: (len(days.get(("t", _norm(x.get("title"))), ())) > 1 or len(days.get(("r", str(x.get("rid") or "")), ())) > 1  # noqa: E731
                     or _norm(x.get("title")) in hn or str(x.get("rid") or "") in ids)
    return [x for x in items if not rep(x)]


def rang(log_, start, end):
    """Сколько раз напомнила Лира: напоминания и напоминания, записанные «делом по расписанию» (у владельца «Обед — не забудь
    карту» — дело: 02.01 «реальная цифра значительно больше»). Не в счёт: пропущенные, сводки и итоги (готовые дела), частые
    проверки (одно дело чаще трёх раз в день)."""
    n, often = 0, {}
    for e in log_:
        day = str(e.get("at", ""))[:10]
        try:
            if e.get("skipped") or not _in(dt.date.fromisoformat(day), start, end):
                continue
        except ValueError:                              # одна битая запись счёта не обнуляет
            continue
        if e.get("kind") == "job":
            if e.get("title") in SUMMARIES:
                continue
            often.setdefault((day, str(e.get("id") or e.get("text") or "")), []).append(1)
        else:
            n += 1
    return n + sum(len(v) for v in often.values() if len(v) <= 3)


SUMMARIES = {"Утренняя сводка", "Итог дня", "Итоги недели", "Курс валют", "Главные новости", "Погода и что надеть"}


def _money(v):
    return f"{round(v):,}".replace(",", "\u00a0")


def wins(d, prev, over=True):
    """«Чем можно гордиться» — итоги, посчитанные программой, а не названия последних дел: разовое «сделать доступ» гордостью
    не становится. Нечего сказать — пусто, и раздела нет. over — месяц кончился: о деньгах раньше судить рано («2 января потрачено
    на 4 235 меньше, чем в декабре»)."""
    w, dn, m, pm = [], d.get("done") or {}, d.get("money") or {}, prev.get("money") or {}
    if dn.get("real_best_n", 0) >= 3:
        b = dt.date.fromisoformat(dn["real_best_day"])
        w.append(f"Больше всего успели {b.day} {d['in_gen']}: дел — {dn['real_best_n']}, не считая повседневных")
    a, b = dn.get("real", 0), (prev.get("done") or {}).get("real", 0)
    if b >= 5 and a - b >= 3:
        w.append(f"Разовых дел закрыто больше, чем месяцем раньше: {a} против {b}")
    if over and m.get("expense", 0) > 0 and m.get("income", 0) > m["expense"]:
        w.append(f"Пришло больше, чем потрачено: разница — {_money(m['income'] - m['expense'])} {m['cur']}")
    if over and m.get("cur") and m.get("cur") == pm.get("cur") and m.get("expense", 0) > 0 and pm.get("expense", 0) * .95 > m["expense"]:
        w.append(f"Потрачено меньше, чем месяцем раньше, на {_money(pm['expense'] - m['expense'])} {m['cur']}")
    return w


def gather(eng, ym=None, today=None, _prev=True):
    ym = ym or f"{(today or dt.date.today()).year}-{(today or dt.date.today()).month:02d}"
    start, end = bounds(ym)
    out = {"ym": ym, "title": MONTHS[start.month - 1], "in": MONTHS_IN[start.month - 1], "in_gen": MONTHS_GEN[start.month - 1], "year": start.year}
    # дела
    try:
        items = _month_done(eng, start, end)
        by = {}
        for x in items:
            k = dt.datetime.fromtimestamp(x["at"] / 1000).date()
            by[k] = by.get(k, 0) + 1
        best = max(by.items(), key=lambda kv: kv[1], default=(None, 0))
        run = streak = 0
        prev = None
        for k in sorted(by):
            run = run + 1 if prev is not None and (k - prev).days == 1 else 1
            prev = k
            streak = max(streak, run)
        out["done"] = {"n": len(items), "best_day": best[0].isoformat() if best[0] else "", "best_n": best[1], "streak": streak,
                       "days": len(by), "top": [],             # раньше — названия последних дел; старая страница студии пустой список просто не покажет
                       "by_day": [by.get(start + dt.timedelta(days=i), 0) for i in range((end - start).days)]}
        real = one_off(eng, items, start, end)
        rb = {}
        for x in real:
            k = dt.datetime.fromtimestamp(x["at"] / 1000).date()
            rb[k] = rb.get(k, 0) + 1
        rbest = max(rb.items(), key=lambda kv: kv[1], default=(None, 0))
        out["done"].update(real=len(real), real_best_day=rbest[0].isoformat() if rbest[0] else "", real_best_n=rbest[1],
                           names=[x["title"] for x in real[-8:]])
    except Exception:  # noqa: BLE001
        out["done"] = {"n": 0}
    # напоминания (прозвенело)
    try:
        out["rem"] = {"n": rang(eng._reminder_log(), start, end)}
    except Exception:  # noqa: BLE001
        out["rem"] = {"n": 0}
    # деньги
    try:
        s = eng.money.summary(start.isoformat(), (end - dt.timedelta(days=1)).isoformat())
        c = max(s.get("by_currency") or [{}], key=lambda x: x.get("expense", 0))   # главная валюта — где больше трат
        out["money"] = {"cur": c.get("currency", ""), "expense": c.get("expense", 0), "income": c.get("income", 0),
                        "cats": _cats(c.get("expense_cats") or []), "n": s.get("count", 0)}
    except Exception:  # noqa: BLE001
        out["money"] = {"n": 0}
    # заметки — новые и изменённые за месяц
    try:
        root = Path(eng.workspace.ensure()) / "Заметки"
        out["notes"] = {"n": sum(1 for f in root.rglob("*.md") if _in(dt.date.fromtimestamp(f.stat().st_mtime), start, end))}
    except Exception:  # noqa: BLE001
        out["notes"] = {"n": 0}
    # дневник — сколько дней Лира писала
    try:
        root = Path(eng.workspace.ensure()) / "Дневник"
        days = 0
        for f in root.rglob("*.md"):
            try:
                if _in(dt.date.fromisoformat(f.stem[:10]), start, end):
                    days += 1
            except ValueError:
                continue
        out["diary"] = {"days": days}
    except Exception:  # noqa: BLE001
        out["diary"] = {"days": 0}
    try:
        out["watch"] = {"n": sum(1 for x in eng.watches.data["items"] if x.get("status") == "done"
                                 and _in(dt.date.fromtimestamp(x.get("done_at") or 0), start, end))}
    except Exception:  # noqa: BLE001
        out["watch"] = {"n": 0}
    try:
        out["care"] = {"n": sum(1 for x in eng.care.items if x.get("asked") and _in(dt.date.fromisoformat(x["day"]), start, end))}
    except Exception:  # noqa: BLE001
        out["care"] = {"n": 0}
    out["empty"] = not any((out["done"].get("n"), out["rem"].get("n"), out["money"].get("n"), out["notes"].get("n"), out["diary"].get("days")))
    if _prev:
        out["wins"] = wins(out, gather(eng, prev_ym(start), _prev=False), over=end <= (today or dt.date.today()))
    return out


def context(d):
    """Строки для модели: «[Мой месяц с Лирой] …»."""
    if d.get("empty"):
        return f"[Мой месяц с Лирой — {d['title']} {d['year']}] Записей за этот месяц почти нет: дел, трат и заметок не было."
    L = [f"[Мой месяц с Лирой — {d['title']} {d['year']}]"]
    dn = d.get("done") or {}
    if dn.get("n"):
        L.append(f"Сделано дел: {dn['n']} (дней с делами — {dn.get('days', 0)}); из них разовых — {dn.get('real', 0)}, остальные повторяются.")
        if dn.get("names"):
            L.append("Разовые дела месяца (для справки, не достижения): " + "; ".join(f"«{t}»" for t in dn["names"]) + ".")
    if d.get("wins"):
        L.append("Чем можно гордиться (посчитано программой): " + "; ".join(d["wins"]) + ".")
    if (d.get("rem") or {}).get("n"):
        L.append(f"Напоминаний прозвенело: {d['rem']['n']}.")
    m = d.get("money") or {}
    if m.get("n"):
        L.append(f"Деньги: расходы {m['expense']} {m['cur']}, доходы {m['income']} {m['cur']}; больше всего — "
                 + ", ".join(f"{c['name'] or 'без категории'} {c['sum']}" for c in m.get("cats", [])) + ".")
    if (d.get("notes") or {}).get("n"):
        L.append(f"Заметок новых и изменённых: {d['notes']['n']}.")
    if (d.get("diary") or {}).get("days"):
        L.append(f"Дней в дневнике: {d['diary']['days']}.")
    if (d.get("watch") or {}).get("n"):
        L.append(f"«Дозор» дождался: {d['watch']['n']} раз.")
    if (d.get("care") or {}).get("n"):
        L.append(f"Лира спросила, как прошли важные события: {d['care']['n']}.")
    return "\n".join(L)


PROMPT = ("Расскажи пользователю его месяц тепло и живо, своими словами, 4–6 предложений: главное число дел; чем гордиться — "
          "только из строки «Чем можно гордиться», нет её — о гордости не говори; отдельные мелкие дела и повседневные напоминания "
          "достижением не называй; куда ушли деньги (одной фразой, без нравоучений), что ещё было. В конце — одно "
          "доброе пожелание на следующий месяц. Без списков и без цифр подряд.")


