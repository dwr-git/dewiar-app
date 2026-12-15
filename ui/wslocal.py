"""Связь окон с ядром на этом же компьютере (ws://127.0.0.1) — мимо системного прокси.

№1477 (14.12, школьный компьютер с прокси в настройках Windows): websockets с 15-й версии сам берёт прокси системы
(urllib.request.getproxies — на Windows из реестра) — и даже 127.0.0.1 шёл через школьный прокси: «ядро не ответило (proxy
rejected connection: HTTP 403)», виджет и студия без ядра. Своё ядро — всегда напрямую."""
from websockets.sync.client import connect as _connect


def connect(uri, **kw):
    try:
        return _connect(uri, proxy=None, **kw)
    except TypeError:                     # websockets < 15 прокси не знает — и так напрямую
        return _connect(uri, **kw)
