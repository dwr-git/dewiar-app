"""Для проверок: одна проверка своей модели «сказала „сделала“ — а журнал хода пуст» (ledger.unbacked_done) с прежним порядком параметров: просьба, ответ,
вызванные действия. До 1.2.27 на её месте стояли семь функций по словам (saved_claim, money_claim, action_claim…)."""
import ledger


def claim(ask, answer, called=()):
    return ledger.unbacked_done(ask, answer, [{"name": x, "args": {}} for x in called or ()])
