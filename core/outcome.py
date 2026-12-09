"""Итог действия — данными (1.1.53, «Журнал хода»; владелец 07.12: «ответ о сделанном строит программа, модель не говорит
„готово“ за программу»).

Инструмент по-прежнему возвращает текст для модели — но это Done: строка (весь старый код работает как раньше) плюс
данные `out`: что за способность (cap), что сделано (op), состояние мира после действия (state) и `say` — фраза человеку
о сделанном, собранная из настоящего результата (в мужском роде, как пишет код: род персонажа ставит engine._g).
Сложение строк сохраняет данные (dela: итог + «что впереди»), остальные операции со строкой дают обычный str — так и надо:
изменённый текст уже не итог действия.

Кто читает:
  - fast_confirm.confirm — при llm.turnlog берёт say прямо отсюда (без разбора текста регулярками);
  - engine_tools._use_tool — out уходит в журнал хода (рентген: acts[].out).
Нет say (итог с оговоркой: «утро или вечер?», не нашлось, несколько подходят) — говорит модель, как раньше."""


class Done(str):
    """Итог действия: str(self) — текст для модели; out — {cap, op, say, state…}."""
    out = None

    def __new__(cls, text, **out):
        s = super().__new__(cls, text)
        s.out = {k: v for k, v in out.items() if v is not None}
        return s

    def __add__(self, other):
        return Done(str(self) + str(other), **(self.out or {}))

    def __radd__(self, other):
        return Done(str(other) + str(self), **(self.out or {}))


def out_of(r):
    """Данные итога (dict) или None — у любого ответа инструмента."""
    o = getattr(r, "out", None)
    return o if isinstance(o, dict) else None


def say_of(r):
    """Фраза человеку о сделанном или "" — когда программа может сказать итог сама."""
    o = out_of(r)
    return str(o.get("say") or "") if o else ""


def count(n, one, few, many):
    """3 → «3 пункта», 11 → «11 пунктов» — число с формой слова."""
    n = int(n)
    w = one if n % 10 == 1 and n % 100 != 11 else few if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else many
    return f"{n} {w}"


def low(s):
    """Первая буква — строчная (кроме аббревиатур): «Полить цветы» → «полить цветы» в середине фразы."""
    s = str(s or "").strip()
    return s[:1].lower() + s[1:] if len(s) > 1 and not s[1:2].isupper() else s
