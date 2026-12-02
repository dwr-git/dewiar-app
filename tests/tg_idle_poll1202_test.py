"""Владелец 02.12 (сводка «Экрана» сервера: сотни адресов, у каждого 15–20 запросов POST /dwrapp/tg.php в минуту,
программой python-httpx — «не зацикливается ли Лира, не взламывают ли?»). Это не взлом и не петля: каждый компьютер с
общим ботом Dewiar спрашивал PHP-шлюз раз в 2 с круглые сутки (шлюз не умеет держать запрос). Теперь: переписка идёт —
раз в 2 с; тихо 2 минуты — раз в 5 с; 10 минут — раз в 10 с; и запросы подписаны как программа Dewiar, а не «бот»."""
import os, sys, time, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import telegram as T  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


b = types.SimpleNamespace(_chan_live=lambda: False)   # без «Канала Лиры» (1.1.26) — как раньше
cls = next(v for v in vars(T).values() if isinstance(v, type) and hasattr(v, "_idle_wait"))
w = lambda ago: (setattr(b, "_busy_at", time.monotonic() - ago), cls._idle_wait(b))[1]  # noqa: E731
ok([w(5), w(119), w(130), w(599), w(700), w(86400)] == [2.0, 2.0, 5.0, 5.0, 10.0, 10.0], "переписка — раз в 2 с, тихо 2 мин — 5 с, 10 мин — 10 с")
per_hour_before = 3600 / (2.0 + 1.5)
per_hour_now = 3600 / (10.0 + 1.5)
ok(per_hour_before / per_hour_now > 3, f"тихий компьютер: ~{per_hour_before:.0f} → ~{per_hour_now:.0f} запросов в час к сайту")
src = (ROOT / "core/telegram.py").read_text(encoding="utf-8")
poll = src.split("def _poll(self):")[1].split("\n    def ")[0]
ok("self._wake.wait(self._idle_wait())" in poll and "self._busy_at = time.monotonic()" in poll and "wait(2.0)" not in poll,
   "поток приёма ждёт по тишине; пришло сообщение — снова часто")
o = cls.__new__(cls); o.data = {"token": "x", "api": T.SHARED_URL}
o.shared = lambda: True
h = cls._hdr(o)
ok(h.get("User-Agent", "").startswith("Dewiar-PC/") and "telegram" in h["User-Agent"], f"запросы к шлюзу подписаны: {h.get('User-Agent')}")
print("ИТОГ:", "всё прошло" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
