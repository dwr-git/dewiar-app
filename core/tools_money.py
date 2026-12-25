"""Действия модели: деньги — записать, найти, поправить трату, отчёт."""

import re

from tools_base import ToolError


# Бюджет, лимит, «заложим 70 тысяч» — план, а не трата: в расходы не пишем (иначе «потрачено 70 000» в отчёте)
PLAN_RX = re.compile(r"\b(?:бюджет|лимит)\w*\s+(?:на|для)\b|^\s*(?:бюджет|лимит|план)\w*\b|заложи\w*|запланир\w*|планиру\w*|"
                     r"(?:увелич|уменьш|повыш|сниж)\w*\s+(?:с|до)\s+\d", re.I)


SPENT_RX = re.compile(r"из бюджета|потрат|купил|оплат|заплат|получил|пришл|зарплат", re.I)


def is_plan(note):
    return bool(PLAN_RX.search(note or "")) and not SPENT_RX.search(note or "")


def t_money_add(a, ctx):
    m = ctx.get("money")
    if m is None:
        raise ToolError("учёт денег недоступен")
    if is_plan(f"{a.get('category') or ''} {a.get('note') or ''}".strip()) or is_plan(a.get("note") or ""):
        return ("Не записано: это план (бюджет, лимит), а не трата или доход — в расходы не пишу. Запомни его как факт "
                "(remember, например «Бюджет на мебель — 65 тысяч рублей»): новое значение заменит старое и сохранит историю.")
    from money import fmt, grounded
    # 1.1.65 (№1401, телефон и компьютер одним правилом): сумму называет человек — в этой просьбе, в прошлом обмене репликами
    # или на приложенном чеке; модель не записывает трату по памяти о старом разговоре («13,71 за столовую» через 7 часов)
    if a.get("amount") in (None, "", 0, "0"):              # стенд 16.12: «Купил молоко» — модель звала без суммы
        raise ToolError("не записано — сумма не названа. Спроси человека, сколько стоило и за что.")
    gr = (ctx.get("money_ground") or (lambda: None))()
    if gr and not grounded(a.get("amount"), *gr):
        # ошибкой, а не итогом: журнал хода видит «не сделано», и «записала» модели поправится правдой (ревью 1.1.65)
        raise ToolError(f"не записано — суммы {a.get('amount')} нет в словах человека, трату по памяти о прошлом не записываю. Не "
                        "говори «записала». Спроси человека, какую сумму и за что записать; если речь о чеке на фото — попроси "
                        "прислать его снова.")
    cur = a.get("currency") or None
    # №1101 (26.11): «12 рублей» голосом приходит как «12 ₽», и модель ставит RUB — у кого основная валюта BYN, это просто
    # «рубли»: RUB — только если человек сказал «российских» (или RUB)
    if str(cur or "").upper() == "RUB" and m.currency() == "BYN" and not re.search(r"российск|\brub\b", str((ctx.get("turn_text") or (lambda: ""))() or ""), re.I):
        cur = None
    if not cur or str(cur).upper() == m.currency():        # №1581: основная TRY, а сказано «428 рублей» — рубли, что бы ни решила модель
        from money import CURRENCIES, _currency, currency_near
        said_t, main = str((ctx.get("turn_text") or (lambda: ""))() or "").split("\n\nВложения:")[0], m.currency()
        near, c0 = currency_near(said_t, a.get("amount"), main), _currency(said_t, main)
        # «двести рублей», «2 тысячи рублей» — суммы цифрами рядом нет: верим рублям, если своя валюта в просьбе не названа
        rub = c0 if c0 in ("RUB", "BYN", "UAH") and not re.search(CURRENCIES.get(main, ("", "$^"))[1], said_t.lower()) else ""
        cur = next((x for x in (near, rub) if x and x != main), None) or cur
    # №1257: слова человека однозначно называют категорию («трубочка с кремом» — еда), а модель сказала другое («Красота») —
    # верим словам; свою категорию человека («Мебель») не трогаем: только когда названная моделью — из общего списка
    cat = a.get("category") or ""
    try:
        from money import sure_category, canon_category, EXPENSE_CATS, INCOME_CATS
        kind_ = a.get("kind") or "expense"
        said = f"{(ctx.get('turn_text') or (lambda: ''))() or ''} {a.get('note') or ''}"
        sure = sure_category(said, kind_)
        known = dict(EXPENSE_CATS if kind_ == "expense" else INCOME_CATS)
        cc = canon_category(cat, kind_) if cat else ""
        low = said.lower().replace("ё", "е")
        # и названная моделью сама подтверждается словами («шоколад в подарок» — «Подарки») — оставляем её
        if sure and cc != sure and (not cc or (cc in known and not re.search(known[cc], low))):
            cat = sure
    except Exception:  # noqa: BLE001
        pass
    # стенд 10.12 (money_no_dup1401): упрёк «ты же не записала!» — модель записывала ту же трату второй раз. Та же сумма, вид,
    # валюта и день записаны только что (15 минут) — это она: второй раз не пишем, а говорим, что уже есть (идемпотентность,
    # план «Качество», шаг 3). Человек сам сказал «ещё одна / снова / второй» — новая трата, пишем
    from money import again
    said_ = str((ctx.get("turn_text") or (lambda: ""))() or "")
    # что сказано: заметка модели о ЭТОЙ трате, а не вся фраза («кофе 5 и булку 5» — в фразе оба предмета); заметки нет — фраза.
    # Записанное в этом же ходе — не повтор («такси туда 12 и обратно 12» — две траты), ревью 1.1.68
    t0_ = (ctx.get("turn_t0") or (lambda: 0))() or 0
    tw = m.twin(a.get("kind") or "expense", a.get("amount") or 0, cur, a.get("date") or None, str(a.get("note") or "").strip() or said_,
                since=t0_) if hasattr(m, "twin") and not again(said_) else None
    if tw:
        import time as _time
        from outcome import Done, low
        from money import show_category
        hm = _time.strftime("%H:%M", _time.localtime(float(tw.get("created") or 0)))
        kw = "доход" if tw["kind"] == "income" else "расход"
        c_ = low(show_category(tw["category"], tw["kind"], tw.get("note") or ""))
        return Done(f"Не записано повторно: эта трата уже записана в {hm} — {kw} {fmt(tw['amount'], tw['currency'])}, {tw['category']}. "
                    "Скажи человеку, что она уже записана (не «записала сейчас»); если это правда ещё одна такая же — пусть скажет "
                    "«ещё одна».", cap="money", op="exists",
                    say=f"Эта трата уже записана в {hm}: {kw} {fmt(tw['amount'], tw['currency'])} — {c_}. Второй раз не записываю; "
                        "если это ещё одна такая же — скажите «ещё одна».",
                    state={"id": tw.get("id"), "amount": tw["amount"], "currency": tw["currency"], "category": c_, "date": tw["date"]})
    try:
        it = m.add(a.get("kind") or "expense", a.get("amount") or 0, cur, cat,
                   a.get("note") or "", a.get("date") or None)
    except (TypeError, ValueError) as e:
        raise ToolError(str(e)) from e
    # №382 (28.10): «бот куда-то записал расходы, такого раздела нет, в „Платежах“ нет» — говорим, где их видно
    # (1.1.52: траты — «Платежи» → «Траты»; на телефоне — «Мой день» → «Деньги»)
    from outcome import Done, low
    from datetime import date as _date
    from money import show_category
    kind_w = "доход" if it["kind"] == "income" else "расход"
    try:
        d_ = _date.fromisoformat(str(it["date"]))
        day_ = "" if d_ == _date.today() else f" за {d_.day} {('января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря')[d_.month - 1]}"
    except ValueError:
        day_ = ""
    cat_ = show_category(it["category"], it["kind"], it.get("note") or "")
    return Done(f"Записано: {kind_w} {fmt(it['amount'], it['currency'])}, {it['category']}, {it['date']}. "
                "Если человек спросит, где это смотреть или впервые записывает траты: студия → «Платежи» → «Траты», на телефоне — "
                "«Мой день» → «Деньги». В ответе — коротко.",
                cap="money", op="add", say=f"Записал {kind_w} {fmt(it['amount'], it['currency'])}{day_} — {low(cat_)}.",
                state={"id": it.get("id"), "amount": it["amount"], "currency": it["currency"], "category": cat_, "date": it["date"]})


def _money_line(x):
    from money import fmt
    return f"{x['date'][8:10]}.{x['date'][5:7]} {'+' if x['kind'] == 'income' else '−'}{fmt(x['amount'], x['currency'])} {x.get('note') or x.get('category') or ''}".strip()


def t_money_find(a, ctx):
    """Идея №75 (30.10): «убрать ошибочную запись или дубль, поменять валюту — голосом нельзя». Сначала найти."""
    m = ctx.get("money")
    if m is None:
        raise ToolError("учёт денег недоступен")
    import datetime as _dt
    end = a.get("to") or a.get("date") or _dt.date.today().isoformat()
    start = a.get("from") or a.get("date") or (_dt.date.today() - _dt.timedelta(days=31)).isoformat()
    found = m.find(start, end, a.get("amount"), a.get("text") or "", a.get("currency") or "", a.get("kind") or "")
    if not found:
        return f"С {start} по {end} таких записей нет. Скажи человеку и спроси, когда это было или на какую сумму."
    return ("Найдено (id — для money_fix):\n" + "\n".join(f"{x['id']}: {_money_line(x)}" for x in found)
            + "\nДальше — money_fix с нужными id (удалить или поправить); подтверждение человек даст сам, переспрашивать не нужно."
            + (" Похожих несколько — уточни у человека, какую, если он не сказал «все»." if len(found) > 1 else ""))


def t_money_fix(a, ctx):
    m = ctx.get("money")
    if m is None:
        raise ToolError("учёт денег недоступен")
    ids = [str(i) for i in (a.get("ids") or []) if str(i).strip()][:50]
    if not ids:
        raise ToolError("нет id — сначала money_find")
    have = {x["id"]: x for x in m.list()}
    miss = [i for i in ids if i not in have]
    if miss:
        raise ToolError("таких записей нет: " + ", ".join(miss) + " — найди заново money_find")
    if (a.get("action") or "delete") == "delete":
        for i in ids:
            m.delete(i)
        return f"Удалено записей: {len(ids)}. Скажи коротко, что убрано."
    patch = {k: a[k] for k in ("amount", "currency", "category", "note", "date", "kind") if a.get(k) not in (None, "")}
    if "currency" in patch:
        patch["currency"] = str(patch["currency"]).upper()[:6]
    if not patch:
        raise ToolError("что поменять? amount, currency, category, note или date")
    for i in ids:
        m.update(i, patch)
    return "Исправлено: " + "; ".join(_money_line(x) for x in m.list() if x["id"] in ids) + ". Скажи коротко."


def t_money_report(a, ctx):
    m = ctx.get("money")
    if m is None:
        raise ToolError("учёт денег недоступен")
    import datetime as _dt
    from money import fmt
    end = a.get("to") or _dt.date.today().isoformat()
    start = a.get("from") or _dt.date.today().replace(day=1).isoformat()
    sm = m.summary(start, end)
    if not sm["count"]:
        return f"С {start} по {end} записей о деньгах нет."
    out = [f"С {start} по {end}, записей: {sm['count']}."]
    for c in sm["by_currency"]:
        out.append(f"{c['currency']}: доходы {fmt(c['income'], c['currency'])}, расходы {fmt(c['expense'], c['currency'])}, "
                   f"остаток {fmt(c['balance'], c['currency'])}. Расходы по категориям: "
                   + ", ".join(f"{x['name']} {fmt(x['sum'], c['currency'])}" for x in c["expense_cats"]) + ".")
    last = m.list(start, end)[:15]
    out.append("Последние: " + "; ".join(f"{x['date']} {'+' if x['kind'] == 'income' else '−'}{x['amount']} "
                                         f"{x['currency']} {x['note'] or x['category']}" for x in last))
    return "\n".join(out)


# ---------- «Деньги» одним действием (CORE2, шаг 4, за llm.money1): записать, найти, отчёт + что теперь за месяц ----------
MONEY_OPS = ("add", "find", "report")


def money_state(ctx):
    """После записи: «За месяц (с 1 декабря): расходы 1 234 BYN, доходы 0 BYN.» — по валюте человека; нет записей — ""."""
    m = ctx.get("money")
    if m is None:
        return ""
    import datetime as _dt
    from money import fmt
    try:
        sm = m.summary(_dt.date.today().replace(day=1).isoformat(), _dt.date.today().isoformat())
    except Exception:  # noqa: BLE001
        return ""
    if not sm.get("count") or not sm.get("by_currency"):
        return ""
    c = sm["by_currency"][0]
    return f"За этот месяц: расходы {fmt(c['expense'], c['currency'])}, доходы {fmt(c['income'], c['currency'])}".rstrip(".") + "."


def t_money(a, ctx):
    """«Деньги» без хода (вызов без хода): та же таблица op -> узкое, что в ходе (domains.LOWER), и итог месяца."""
    import domains
    out = domains.run_big("money", a or {}, ctx)
    if out is None:
        raise ToolError("op — что сделать: add (записать расход или доход), find (найти запись, чтобы удалить или исправить — "
                        "потом money_fix), report (итоги за период)")
    return out
