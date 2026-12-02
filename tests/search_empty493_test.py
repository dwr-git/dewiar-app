"""№493 (02.12, «встроенный поиск на любые запросы отвечает „Ничего не нашлось“»): пустая страница первого поисковика
(сменил вёрстку или тихо не пускает программы, без слова «капча») считалась честным «пусто», и дальше не искали. Теперь —
следующий поисковик; пусто у всех — ещё сервер Dewiar; на телефоне пустая страница — тоже поиск через сервер Dewiar."""
import os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import tools_web as W  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


class R:
    def __init__(self, text, code=200):
        self.text, self.status_code = text, code


BING = '<li class="b_algo"><h2><a href="https://example.com/a">Погода в Минске</a></h2><p>Сегодня −2°</p></li>'
asked = []


def engines(pages):
    def mk(name, page, parse):
        def fn():
            asked.append(name)
            return R(page), parse
        return (name, fn)
    return lambda q: [mk(n, pg, pr) for n, pg, pr in pages]


W._ENGINE_REST.clear()
W._engines = engines([("DuckDuckGo", "<html><body>новая вёрстка без результатов</body></html>", W.parse_ddg),
                      ("DuckDuckGo Lite", "<html></html>", W.parse_ddg_lite), ("Bing", BING, W.parse_bing)])
res, who = W.search_engines("погода минск")
ok(who == "Bing" and res and res[0]["url"] == "https://example.com/a", f"пустая страница DuckDuckGo — ищет дальше, нашёл {who}: {asked}")
asked.clear()
W._engines = engines([("DuckDuckGo", "<html></html>", W.parse_ddg), ("Bing", "<html></html>", W.parse_bing)])
via_q = []
out = W.t_web_search({"query": "редкий запрос"}, {"settings": type("S", (), {"get": lambda *a: None})(),
                                                   "dewiar_web": lambda k, q: via_q.append(q) or [{"title": "С сервера", "url": "https://s.example", "snippet": "найдено"}]})
ok(via_q == ["редкий запрос"] and "С сервера" in out, f"пусто у всех — спросили сервер Dewiar: {out[:60]}")
out = W.t_web_search({"query": "совсем ничего"}, {"settings": type("S", (), {"get": lambda *a: None})(), "dewiar_web": lambda k, q: []})
ok(out == "Ничего не нашлось.", "пусто везде — честно «ничего не нашлось»")
js = (ROOT / "android/www-src/app/12-tools.js").read_text(encoding="utf-8")
ws = js[js.find("async function webSearch"):js.find("async function webSearch") + 2200]
ok("пустая страница поисковика" in ws and "dewiarWeb(\"search\"" in ws, "телефон: пустая страница — поиск через сервер Dewiar")
sys.exit(1 if fails else 0)
