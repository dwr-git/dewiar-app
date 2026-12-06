"""№1341 (06.12): «Добавь ссылку на калькулятор» — Лира добавила пункт «Ссылки» в меню шапки, а кнопки на странице человек не
увидел (и с уточнением «не в меню, а на страницу» — то же). Причина: каждый новый раздел сайта получал подпись в меню, и
раздел «Ссылки» вставал ещё и пунктом меню. Теперь кнопки-ссылки («Ссылки») и «Призыв» — на странице, без пункта меню
(подпись — только если её дали явно), а правке сайта сказано: «добавь ссылку / кнопку на адрес» — кнопка на странице."""
import os, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path[:0] = [str(ROOT), str(ROOT / "core")]
os.environ["DEWIAR_DRY_TOOLS"] = "1"
import sites, sites_base as B  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


S = sites.Sites(tempfile.mkdtemp())
s = S.create("personal", fill=False)
sid = s["id"]
navs0 = [b.get("nav") for b in s["pages"][0]["blocks"] if b.get("nav")]
s = S.apply(sid, [{"op": "add_block", "type": "links", "data": {"variant": "buttons", "title": "Посчитать маржу",
                                                                 "items": [{"title": "Калькулятор", "href": "https://dainty-phoenix-9d3143.netlify.app/calculator"}]}}])
bl = s["pages"][0]["blocks"]
lk = [b for b in bl if b["type"] == "links" and b.get("title") == "Посчитать маржу"]
ok(len(lk) == 1 and lk[0]["items"][0]["href"].endswith("/calculator"), "кнопка-ссылка на внешний адрес — разделом на странице")
ok(not lk[0].get("nav"), "без пункта «Ссылки» в меню шапки")
ok([b.get("nav") for b in bl if b.get("nav")] == navs0, f"меню шапки не изменилось: {navs0}")
html = S.render(sid)
ok("https://dainty-phoenix-9d3143.netlify.app/calculator" in html and "Калькулятор" in html, "на странице есть кнопка с адресом калькулятора")
s = S.apply(sid, [{"op": "add_block", "type": "links", "data": {"nav": "Мы в сети", "items": [{"title": "Telegram", "href": "https://t.me/x"}]}}])
ok(any(b.get("nav") == "Мы в сети" for b in s["pages"][0]["blocks"]), "попросили подпись в меню — пункт есть")
s = S.apply(sid, [{"op": "add_block", "type": "prices"}])
ok(any(b["type"] == "prices" and b.get("nav") for b in s["pages"][0]["blocks"]), "обычные разделы — по-прежнему с пунктом меню")
ok("а не пункт меню" in B.EDIT_SYSTEM and "add_block links" in B.EDIT_SYSTEM, "правке сайта сказано: ссылка — кнопкой на странице")
print("ИТОГ:", "провалов " + str(len(fails)) if fails else "всё прошло")
sys.exit(1 if fails else 0)
