import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import KIT_CSS, KIT2_CSS, CURSOR, CURSOR_JS, mess, MESS_JS, qr
TITLE = "Урок 31 · Лира в ресторане"
IDEA = ("Первый набор для бизнеса (владелец 30.11: «видео — урок Лиры: Лира в ресторане»; «просто и понятно»): QR на столе — "
        "меню на телефоне гостя, заказ, «Позвать официанта», «Счёт», совет Лиры только по меню; официант — в Telegram с «Беру», "
        "гость видит «Анна идёт к вам»; стоп-лист голосом; оценка — плохая сразу владельцу; «Сегодня» — зал по столам; "
        "английское меню одной кнопкой. Настройка — пять шагов в «Компании» → «Наборы для бизнеса».")
H1 = "Лира в ресторане"
TAG = "QR на столе: меню, заказ, официант и счёт — и Лира у каждого гостя"
NEXT = "Скоро — новые уроки"
ICON = ('<svg viewBox="0 0 24 24"><path d="M4 3v7a3 3 0 0 0 3 3v8M7 3v6M10 3v7a3 3 0 0 1-3 3"/><path d="M17 21V3c-2 1.5-3 4-3 7v4h3"/></svg>')
SCENES = ["title", "problem", "setup", "qr", "guest", "waiter", "stop", "rate", "today", "foreign", "how", "end"]
TWO = "{ lira: [330, 730, 210, 1], patrik: [330, 350, 250, 1] }"
POS = {"problem": TWO, "guest": TWO, "stop": TWO, "today": TWO}

V = "Сад"
NAV = [("g", "Главное"), ("🏠", "Главная", ""), ("g", "Для себя"), ("💬", "Чат", ""), ("📅", "Календарь", ""),
       ("g", "Работа"), ("🏢", "Компания", "team"), ("👥", "Клиенты", "clients"), ("🌐", "Сайты", "sites"),
       ("g", "Настройка"), ("🧠", "Мозг", "brain")]


def nav():
    return "".join(f'<div class="g">{x[1]}</div>' if x[0] == "g" else f'<span data-n="{x[2]}"><i>{x[0]}</i>{x[1]}</span>' for x in NAV)


STEPS = ["Заведение", "Меню", "Столы и QR", "Официанты", "Гости"]
MENU = [("Супы", [("Борщ с говядиной", "350 г", "420", ["хит"]), ("Том ям", "300 г", "590", ["острое"]), ("Крем-суп из тыквы", "300 г", "360", ["без мяса"])]),
        ("Горячее", [("Стейк из лосося", "280 г", "890", []), ("Паста карбонара", "300 г", "560", []), ("Утиная ножка конфи", "320 г", "780", ["новинка"])]),
        ("Десерты", [("Медовик", "150 г", "310", ["хит"]), ("Шоколадный фондан", "160 г", "380", [])])]
EN = {"Борщ с говядиной": "Beef borscht", "Том ям": "Tom yum", "Крем-суп из тыквы": "Pumpkin cream soup", "Стейк из лосося": "Salmon steak",
      "Паста карбонара": "Pasta carbonara", "Утиная ножка конфи": "Duck leg confit", "Медовик": "Honey cake", "Шоколадный фондан": "Chocolate fondant",
      "Супы": "Soups", "Горячее": "Mains", "Десерты": "Desserts", "хит": "popular", "острое": "spicy", "без мяса": "vegetarian", "новинка": "new"}
PASTE = "Супы\nБорщ с говядиной, 350 г — 420\nТом ям, острый — 590\nКрем-суп из тыквы — 360\n\nГорячее\nСтейк из лосося — 890"
FLOOR = [0, 2, 5, 1, 4, 0, 3, 2, 0, 1, 2, 0]                  # сколько звали с каждого стола (стол 5 — ждут)

CSS = KIT_CSS + KIT2_CSS + """
:root { --cafe: #2f6b5a; }
#plane svg { stroke: var(--cafe); }
.st { left: 640px; top: 112px; width: 1180px; height: 728px; grid-template-columns: 230px 1fr; }
.st nav { padding: 24px 12px; gap: 2px; } .st nav span { font-size: 17px; } .st nav span i { font-style: normal; margin-right: 8px; }
.st .pg { position: relative; padding: 24px 28px; }
.btn { position: relative; display: inline-block; padding: 12px 22px; border-radius: 15px; font-size: 17px; font-weight: 800; box-shadow: var(--raise-s); white-space: nowrap; }
.btn.pri { color: #fff; background: var(--cafe); box-shadow: none; }
.btn::after { content: ""; position: absolute; inset: -7px; border-radius: 21px; border: 3px solid var(--cafe); opacity: var(--ta, 0); transform: scale(var(--ts, 1)); }
.hero2 { display: flex; align-items: center; gap: 22px; padding: 18px 22px; border-radius: 24px; background: radial-gradient(120% 160% at 0% 0%, rgba(47,107,90,.18), transparent 60%); box-shadow: var(--raise-s); }
.hero2 h3 { font: 700 30px Unbounded; } .hero2 p { margin-top: 4px; font-size: 16px; font-weight: 700; color: var(--mut); }
.live { display: inline-flex; align-items: center; gap: 8px; padding: 5px 12px; border-radius: 99px; font-size: 14px; font-weight: 800; color: #1e7d5b; background: rgba(47,179,131,.14); margin-bottom: 6px; }
.live i { width: 9px; height: 9px; border-radius: 50%; background: #2fb383; }
.ring { position: relative; flex: none; width: 92px; height: 92px; border-radius: 50%; display: grid; place-items: center; margin-left: auto; }
.ring::before { content: ""; position: absolute; inset: 0; border-radius: 50%; background: conic-gradient(var(--cafe) calc(var(--p, 0) * 1%), rgba(36,50,74,.1) 0);
  -webkit-mask: radial-gradient(farthest-side, transparent calc(100% - 11px), #000 calc(100% - 10px)); mask: radial-gradient(farthest-side, transparent calc(100% - 11px), #000 calc(100% - 10px)); }
.ring b { font: 700 26px Unbounded; } .ring b small { font: 800 13px Manrope; color: var(--mut); margin-left: 3px; }
.ring.lg { width: 150px; height: 150px; } .ring.lg b { font-size: 40px; }
.path { display: flex; gap: 8px; margin: 14px 0 12px; } .path span { display: flex; align-items: center; gap: 8px; padding: 7px 14px 7px 7px; border-radius: 99px; font-size: 15px; font-weight: 800; color: var(--mut); box-shadow: var(--raise-s); }
.path span i { width: 26px; height: 26px; border-radius: 50%; display: grid; place-items: center; font-style: normal; font-size: 13px; box-shadow: var(--press); }
.path span.ok i { color: #fff; background: var(--cafe); box-shadow: none; } .path span.on { color: var(--ink); background: rgba(47,107,90,.1); }
.paste { position: relative; padding: 14px 18px; border-radius: 18px; box-shadow: var(--press); font-size: 16px; font-weight: 600; line-height: 1.5; white-space: pre-wrap; height: 172px; color: var(--ink); }
.drop2 { display: grid; place-items: center; text-align: center; padding: 14px; border-radius: 18px; background: rgba(47,107,90,.07); font-size: 15px; font-weight: 700; color: var(--mut); }
.drop2 b { display: block; font-size: 17px; color: var(--ink); } .drop2 i { font-style: normal; font-size: 34px; }
.g2 { display: grid; grid-template-columns: 1.4fr 1fr; gap: 16px; }
.sec2 h6 { margin: 12px 4px 6px; font: 700 18px Unbounded; }
.dsh { display: grid; grid-template-columns: 1fr 86px 70px auto; gap: 10px; align-items: center; padding: 8px 12px; border-radius: 14px; font-size: 16px; font-weight: 700; }
.dsh:nth-child(odd) { background: rgba(36,50,74,.035); } .dsh em { font-style: normal; color: var(--mut); font-size: 14px; } .dsh b { text-align: right; }
.tg { display: inline-block; padding: 3px 10px; border-radius: 99px; font-size: 13px; font-weight: 800; }
.tg.hit { color: #8a5d00; background: rgba(232,163,23,.2); } .tg.spicy { color: #b4361e; background: rgba(210,74,47,.15); } .tg.veg { color: #2b7547; background: rgba(60,154,95,.15); } .tg.new { color: var(--cafe); background: rgba(47,107,90,.14); }
.tg.off { color: var(--mut); background: rgba(36,50,74,.08); }
/* лист QR */
#sheet { left: 640px; top: 120px; width: 760px; padding: 26px; border-radius: 26px; background: #fff; box-shadow: var(--raise); display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.qc { display: grid; grid-template-columns: 128px 1fr; gap: 16px; align-items: center; padding: 16px; border-radius: 18px; background: #f6f7f4; }
.qc .q { width: 128px; height: 128px; padding: 8px; border-radius: 12px; background: #fff; } .qc .q svg { width: 100%; height: 100%; }
.qc .v { font: 600 16px Georgia, serif; } .qc .t { font: 700 36px Georgia, serif; color: var(--cafe); margin: 2px 0 6px; } .qc small { font-size: 13px; font-weight: 700; color: var(--mut); }
#qn { left: 1440px; top: 150px; width: 400px; }
/* телефон гостя */
.gp .scr { background: #f3f4f1; padding: 30px 18px; position: relative; }
.gp .gh { display: flex; justify-content: space-between; align-items: center; } .gp .tb { padding: 5px 11px; border-radius: 99px; font-size: 13px; font-weight: 800; color: var(--cafe); background: rgba(47,107,90,.13); }
.gp .ln2 { padding: 4px 9px; border-radius: 99px; font-size: 12px; font-weight: 800; color: var(--mut); background: rgba(36,50,74,.07); }
.gp h4 { margin: 12px 0 2px; font: 600 34px/1 Georgia, serif; } .gp .ab { font-size: 14px; color: var(--mut); font-weight: 600; }
.gp h6 { margin: 14px 2px 8px; font: 600 20px Georgia, serif; }
#gmw { height: 390px; overflow: hidden; margin-top: 4px; -webkit-mask: linear-gradient(#000 85%, transparent); mask: linear-gradient(#000 85%, transparent); }
.gi { position: relative; padding: 11px 13px; border-radius: 16px; background: #fff; margin-bottom: 8px; box-shadow: 0 8px 18px -14px rgba(25,35,30,.45); }
.gi b { display: block; font-size: 15.5px; } .gi .pr { position: absolute; right: 13px; top: 11px; font-weight: 800; font-size: 15px; }
.gi .rw { display: flex; align-items: center; gap: 6px; margin-top: 6px; font-size: 12.5px; color: var(--mut); font-weight: 700; }
.gi .pl { margin-left: auto; width: 30px; height: 30px; border-radius: 99px; display: grid; place-items: center; font-weight: 800; background: rgba(36,50,74,.07); }
.gi .pl.has { width: auto; padding: 0 10px; color: #fff; background: var(--cafe); }
.gi.off { opacity: .5; } .gi.off .pr { text-decoration: line-through; }
.dock2 { position: absolute; left: 14px; right: 14px; bottom: 16px; display: grid; gap: 8px; }
.dock2 .acts { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; }
.dock2 .acts span { display: grid; place-items: center; gap: 2px; padding: 8px 2px 7px; border-radius: 14px; background: #fff; font-size: 11.5px; font-weight: 800; box-shadow: 0 8px 18px -14px rgba(25,35,30,.5); }
.dock2 .acts span i { font-style: normal; font-size: 18px; } .dock2 .acts span.lr { color: #fff; background: var(--cafe); }
.cbar { display: flex; justify-content: space-between; padding: 12px 15px; border-radius: 14px; background: #1d2320; color: #f3f4f1; font-size: 14.5px; font-weight: 800; }
.cbar i { font-style: normal; opacity: .75; }
.stt { display: flex; align-items: center; gap: 9px; padding: 10px 13px; border-radius: 14px; background: #fff; font-size: 14px; font-weight: 800; box-shadow: 0 8px 18px -14px rgba(25,35,30,.5); }
.stt i { width: 10px; height: 10px; border-radius: 50%; background: #e0a422; box-shadow: 0 0 0 4px rgba(224,164,34,.25); } .stt.ok i { background: #2fb383; box-shadow: 0 0 0 4px rgba(47,179,131,.25); }
.sheet2 { position: absolute; left: 0; right: 0; bottom: 0; padding: 18px 16px 20px; border-radius: 26px 26px 0 0; background: #fff; box-shadow: 0 -18px 40px -20px rgba(0,0,0,.4); }
.sheet2 h5 { margin: 0 0 10px; font: 600 21px Georgia, serif; }
.sheet2 .bb { padding: 10px 13px; border-radius: 16px; font-size: 14.5px; font-weight: 600; line-height: 1.4; background: #eceee9; max-width: 88%; margin-top: 8px; }
.sheet2 .bb.me { margin-left: auto; color: #fff; background: var(--cafe); }
.sheet2 .ok2 { display: block; margin-top: 10px; padding: 12px; border-radius: 14px; text-align: center; color: #fff; background: var(--cafe); font-weight: 800; }
.sheet2 .stars { text-align: center; font-size: 36px; letter-spacing: 6px; color: #e0a422; }
.sheet2 .note { margin-top: 8px; padding: 10px 12px; border-radius: 12px; background: #eceee9; font-size: 14px; font-weight: 600; }
#Gp .phone { left: 640px; top: 120px; }
/* Telegram официанта */
.tgw .scr { background: #dfe9f2; padding: 30px 14px; }
.tgw .hd { display: flex; align-items: center; gap: 10px; padding: 0 6px 12px; font-size: 16px; font-weight: 800; }
.tgw .hd i { width: 38px; height: 38px; border-radius: 50%; display: grid; place-items: center; font-style: normal; background: var(--cafe); color: #fff; }
.tgw .hd small { display: block; font-size: 12px; color: var(--mut); }
.tgm { margin-top: 10px; padding: 12px 14px; border-radius: 16px; background: #fff; font-size: 15px; font-weight: 600; line-height: 1.45; white-space: pre-line; }
.tgm .kb { display: block; margin-top: 10px; padding: 9px; border-radius: 10px; text-align: center; font-weight: 800; color: #2b6aa8; background: #eef4fb; position: relative; }
.tgm .kb::after { content: ""; position: absolute; inset: -6px; border-radius: 14px; border: 3px solid #2b6aa8; opacity: var(--ta, 0); transform: scale(var(--ts, 1)); }
.tgm .dn { display: block; margin-top: 8px; font-weight: 800; color: #1e7d5b; }
#Tw .phone { left: 1440px; top: 120px; }
/* «Сегодня» */
.tl4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-top: 12px; }
.tl4 > div { padding: 12px 16px; border-radius: 20px; box-shadow: var(--raise-s); } .tl4 small { display: block; font-size: 13.5px; font-weight: 800; color: var(--mut); }
.tl4 b { display: block; margin-top: 2px; font: 600 30px Unbounded; } .tl4 b span { font: 800 14px Manrope; color: var(--mut); margin-left: 4px; } .tl4 em { display: block; font-style: normal; font-size: 13px; font-weight: 700; color: var(--mut); }
.bars2 { display: flex; align-items: flex-end; gap: 3px; height: 30px; margin-top: 6px; } .bars2 i { flex: 1; border-radius: 3px; background: rgba(47,107,90,.25); } .bars2 i.now { background: var(--cafe); }
.flr { display: grid; grid-template-columns: repeat(6, 1fr); gap: 10px; margin-top: 12px; }
.flr span { aspect-ratio: 1.25; border-radius: 16px; display: grid; place-items: center; font: 700 22px Unbounded; position: relative; box-shadow: var(--raise-s); }
.flr span small { position: absolute; right: 8px; top: 5px; font: 800 12px Manrope; color: var(--mut); }
.flr span.w { background: rgba(224,164,34,.55); box-shadow: 0 0 0 6px rgba(224,164,34,.18); }
#fx { left: 1450px; top: 600px; width: 390px; } #fx > i { background: rgba(176,74,92,.14); }
#so { left: 1450px; top: 420px; width: 390px; } #so > i { background: rgba(36,50,74,.08); }
/* как начать */
#how { top: 150px; width: 980px; }
.chk { display: flex; gap: 12px; margin-top: 16px; } .chk span { flex: 1; display: flex; align-items: center; gap: 10px; padding: 14px 12px; border-radius: 18px; box-shadow: var(--raise-s); font-size: 17px; font-weight: 800; }
.chk span i { flex: none; width: 26px; height: 26px; border-radius: 8px; box-shadow: var(--press); display: grid; place-items: center; font-style: normal; font-size: 15px; color: #fff; }
.chk span.on i { background: var(--cafe); box-shadow: none; }
.zh { display: flex; align-items: center; gap: 26px; }
"""

PROBLEM = mess(["Официант, можно меню?", "Что у вас без мяса?", "Счёт, пожалуйста!", "Стол 7 ждёт 10 минут", "Пароль от Wi-Fi?",
                "Есть детское меню?", "Борщ закончился!", "Отзыв: 2 из 5"], "Пятница, полный зал")


def tags(t):
    cls = {"хит": "hit", "острое": "spicy", "без мяса": "veg", "новинка": "new"}
    return "".join(f'<span class="tg {cls.get(x, "")}" data-en="{EN.get(x, x)}">{x}</span>' for x in t)


def dish_rows():
    out = ""
    for si, (sec, items) in enumerate(MENU[:2]):
        out += f'<div class="sec2" data-s="{si}"><h6>{sec}</h6>' + "".join(
            f'<div class="dsh"><span>{n}</span><em>{w}</em><b>{p}</b><span>{tags(t)}</span></div>' for n, w, p, t in items) + "</div>"
    return out


def guest_menu():
    out = ""
    k = 0
    for sec, items in MENU:
        out += f'<h6 data-en="{EN[sec]}">{sec}</h6>'
        for n, w, p, t in items:
            out += (f'<div class="gi" data-k="{k}"><b data-en="{EN[n]}">{n}</b><span class="pr">{p} ₽</span>'
                    f'<div class="rw">{w} {tags(t)}<span class="pl">+</span></div></div>')
            k += 1
    return out


HTML = PROBLEM + """
  <div class="layer" id="L-left">
    <div class="st" id="stu"><nav>""" + nav() + """</nav>
      <div class="pg">
        <div class="hero2"><div><span class="live" id="lv"><i></i>Работает — гости сканируют QR</span><h3>Кафе «""" + V + """»</h3><p>Домашняя кухня и кофе в тихом дворике</p></div>
          <div class="ring" id="zR"><b id="zN">0<small>из 5</small></b></div></div>
        <div class="path" id="pth">""" + "".join(f'<span data-i="{i}"><i>{i + 1}</i>{t}</span>' for i, t in enumerate(STEPS)) + """</div>
        <div class="pane" id="pMe"><div class="g2"><div class="paste" id="pst"></div><div class="drop2"><div><i>📄</i><b>Файл меню</b>PDF, Word или фото</div></div></div>
          <div style="margin-top:12px"><span class="btn pri" id="mGo">Разобрать</span></div>
          <div id="mRes">""" + dish_rows() + """</div></div>
        <div class="pane" id="pTo"><div class="tl4">
            <div><small>Вызовы сегодня</small><b>30</b><span class="bars2">""" + "".join(f'<i class="{"now" if i == 19 else ""}" style="height:{h}%"></i>' for i, h in enumerate([0] * 8 + [10, 25, 30, 20, 45, 60, 40, 25, 30, 55, 80, 100, 70, 0, 0, 0])) + """</span></div>
            <div><small>Официант подходит</small><b>58<span>с</span></b><em>в среднем за минуту</em></div>
            <div><small>Заказы через QR</small><b>19</b><em>≈ 41 300 ₽</em></div>
            <div><small>Оценка за 30 дней</small><b>4,7</b><em style="color:#c98a00">★★★★★ · 64 оценки</em></div></div>
          <div class="cd2" style="margin-top:16px"><h6 style="font:700 20px Unbounded;margin:0">Зал</h6><small style="font-size:14px;font-weight:700;color:var(--mut)">Чем ярче стол — тем чаще звали; мигает — ждут прямо сейчас</small>
            <div class="flr">""" + "".join(f'<span data-n="{i + 1}" data-h="{n}">{i + 1}{f"<small>{n}</small>" if n else ""}</span>' for i, n in enumerate(FLOOR)) + """</div></div></div>
      </div></div>
    <div class="card" id="sheet">""" + "".join(
        f'<div class="qc"><div class="q">{qr(25, 8, 11 + t)}</div><div><div class="v">{V}</div><div class="t">Стол {t}</div><small>Наведите камеру —<br>меню, заказ, официант</small></div></div>'
        for t in range(1, 7)) + """</div>
    <div class="toast" id="qn"><i>🖨</i><div><small>12 СТОЛОВ · A4</small><b>Лист QR готов к печати</b></div></div>
    <div class="toast" id="so"><i>🚫</i><div><small>СТОП-ЛИСТ</small><b>Борщ — «Сегодня нет»</b></div></div>
    <div class="toast" id="fx"><i>⚠️</i><div><small>СТОЛ 5 · ★★★☆☆ · ВАМ И ОФИЦИАНТАМ</small><b>«Долго несли горячее»</b></div></div>
    <div class="card" id="how"><div class="zh" style="justify-content:space-between"><div><h3>Лира в ресторане</h3><small>Студия → «Компания» → «Наборы для бизнеса» → «Кафе и ресторан»</small></div>
      <div class="ring lg" id="hR"><b id="hN">0<small>из 5</small></b></div></div>
      <div class="chk" id="chk">""" + "".join(f'<span><i>✓</i>{t}</span>' for t in STEPS) + """</div>
      <div class="row"><i>📱</i>Гость: меню, заказ, официант, счёт, Лира<em>по QR, без приложения</em></div>
      <div class="row"><i>✋</i>Официант: вызов в Telegram, «Беру»<em>гость видит, кто идёт</em></div>
      <div class="row"><i>☁️</i>Работает на сервере Dewiar<em class="ok">компьютер можно выключить</em></div></div>
  </div>
  <div class="layer" id="Gp"><div class="phone gp"><div class="scr" id="gs">
    <div class="gh"><span class="tb">Стол 5</span><span class="ln2" id="lng">RU · EN</span></div>
    <h4 data-en="Sad">""" + V + """</h4><div class="ab" data-en="Home cooking and coffee in a quiet courtyard">Домашняя кухня и кофе в тихом дворике</div>
    <div id="gmw"><div id="gm">""" + guest_menu() + """</div></div>
    <div class="dock2"><div class="stt" id="gst"><i></i><span id="gstT">Заказ у официанта — он подтвердит</span></div>
      <div class="cbar" id="cb"><span id="cbN">Заказ · 3 позиции</span><i>≈ 1 230 ₽</i></div>
      <div class="acts"><span><i>🛎</i><em data-en="Waiter" style="font-style:normal">Официант</em></span><span><i>🧾</i><em data-en="Bill" style="font-style:normal">Счёт</em></span><span class="lr"><i>✦</i>Лира</span><span><i>☆</i><em data-en="Rate" style="font-style:normal">Оценить</em></span></div></div>
    <div class="sheet2" id="shO"><h5>Ваш заказ</h5><div class="dsh" style="padding:6px 2px"><span>Борщ с говядиной ×2</span><em></em><b>840 ₽</b><span></span></div>
      <div class="dsh" style="padding:6px 2px"><span>Медовик</span><em></em><b>310 ₽</b><span></span></div><div class="note">без лука, пожалуйста</div><span class="ok2" id="oGo">Отправить официанту</span></div>
    <div class="sheet2" id="shL"><h5>Спросить Лиру</h5><div class="bb me" id="lq">Что взять к вину? Только не острое</div>
      <div class="bb" id="la">Стейк из лосося — 890 ₽, с пюре из цветной капусты. К белому вину — то, что нужно.</div></div>
    <div class="sheet2" id="shR"><h5>Как всё прошло?</h5><div class="stars" id="rS">★★★☆☆</div><div class="note">Долго несли горячее</div><span class="ok2">Отправить</span></div>
  </div></div></div>
  <div class="layer" id="Tw"><div class="phone tgw"><div class="scr">
    <div class="hd"><i>🍽</i><div>Кафе «""" + V + """»<small>бот заведения · Анна, официант</small></div></div>
    <div class="tgm" id="tm1">🍽 Стол 5 — заказ
• Борщ с говядиной ×2 — 420
• Медовик — 310
Итого ≈ 1 150 ₽
«без лука, пожалуйста»<span class="kb" id="kb1">✋ Беру</span><span class="dn" id="dn1">✅ Анна · за 40 с</span></div>
    <div class="tgm" id="tm2">🔔 Стол 9 — зовут официанта<span class="kb">✋ Беру</span></div>
  </div></div></div>
  """ + CURSOR + """
"""

JS = CURSOR_JS + MESS_JS + """
  const tap = (el, t0) => { const k = (T - t0) / 0.6; const on = k > 0 && k < 1;
    el.style.setProperty("--ta", on ? (1 - k).toFixed(3) : 0); el.style.setProperty("--ts", on ? (1 + k * 0.2).toFixed(3) : 1);
    el.style.transform = k > 0 && k < 0.22 ? "scale(.95)" : ""; };
  const S = (id) => s(id).start, E = (id) => s(ORDER[ORDER.indexOf(id) + 1]).start;
  layer("L-left", T, s("problem").start + 0.2, s("end").start);
  [...$("#stu nav").querySelectorAll("span")].forEach(c => c.classList.toggle("on", c.dataset.n === "team"));
  // студия: настройка (меню) → «Сегодня»
  const stuK = Math.max(Math.min(out((T - S("setup") - 0.2) / 0.5), 1 - out((T - E("setup") + 0.4) / 0.4)),
    Math.min(out((T - S("today") - 0.2) / 0.5), 1 - out((T - E("today") + 0.4) / 0.4)));
  vis($("#stu"), clamp(stuK), 24, .97);
  const today = T >= S("today") - 0.5;
  $("#pMe").style.display = today ? "none" : ""; $("#pTo").style.display = today ? "" : "none";
  // путь и кольцо: в настройке — 1 → 2 шага; в «Сегодня» — все пять
  const m0 = S("setup"), md = LN.s3a.dur, tGo = at("s3b") + 0.3;
  const nOk = today ? 5 : T > tGo + 1.2 ? 2 : 1;
  [...$("#pth").children].forEach((c, i) => { c.classList.toggle("ok", i < nOk); c.classList.toggle("on", !today && i === nOk - (T > tGo + 1.2 ? 1 : 0)); });
  $("#zR").style.setProperty("--p", (nOk * 20).toFixed(1)); $("#zN").innerHTML = nOk + "<small>из 5</small>";
  vis($("#lv"), today ? 1 : 0, 0);
  $("#pst").textContent = type(\"""" + PASTE.replace("\n", "\\n") + """\", (T - m0 - md * 0.45) / (md * 0.45));
  tap($("#mGo"), tGo);
  [...$("#mRes").querySelectorAll(".dsh, h6")].forEach((c, i) => vis(c, out((T - tGo - 0.8 - i * 0.16) / 0.35), 8));
  // «Сегодня»: плитки и зал
  const t0 = S("today");
  [...$("#pTo").querySelectorAll(".tl4 > div")].forEach((c, i) => vis(c, out((T - t0 - 0.6 - i * 0.25) / 0.4), 10));
  [...$("#pTo").querySelectorAll(".flr span")].forEach((c, i) => { const h = +c.dataset.h, k = out((T - t0 - 1.6 - i * 0.07) / 0.4);
    vis(c, k, 6); c.classList.toggle("w", c.dataset.n === "5" && T > t0 + 2.5); if (c.dataset.n === "5") c.style.transform = `scale(${(1 + 0.04 * Math.max(0, Math.sin(T * 5))).toFixed(3)})`;
    if (c.dataset.n !== "5") c.style.background = h ? `rgba(47,107,90,${(0.1 + h / 5 * 0.55) * k})` : ""; c.style.color = h >= 4 ? "#fff" : ""; });
  scene($("#fx"), T, at("s9c") + LN.s9c.dur * 0.55, E("today"), 20);
  // лист QR
  scene($("#sheet"), T, S("qr") + 0.2, E("qr"), 24);
  [...$("#sheet").children].forEach((c, i) => vis(c, out((T - S("qr") - 0.8 - i * 0.22) / 0.4), 10));
  scene($("#qn"), T, S("qr") + LN.s4a.dur * 0.5, E("qr"), 20);
  // телефон гостя: меню → корзина → заказ → Лира → статус → стоп-лист → оценка → английский
  const gpA = T < S("today") ? [S("guest") + 0.2, S("today")] : [S("foreign") + 0.1, E("foreign")];   // в «Сегодня» — студия без телефона
  layer("Gp", T, gpA[0], gpA[1]);
  const g0 = S("guest"), gd = LN.s5a.dur, tAdd = g0 + gd * 0.3, tCart = g0 + gd * 0.6, tSend = g0 + gd * 0.86;
  const add = [[0, tAdd], [0, tAdd + 0.5], [6, tAdd + 1.0]];
  [...$("#gm").querySelectorAll(".gi")].forEach(c => { const k = +c.dataset.k, n = add.filter(([i, t]) => i === k && T > t).length, pl = c.querySelector(".pl");
    pl.textContent = n ? `−  ${n}  +` : "+"; pl.classList.toggle("has", !!n && T < tSend + 0.6);
    c.classList.toggle("off", k === 0 && T > at("s7b") + 0.2); });
  const gm = $("#gm"); gm.style.transform = `translateY(${-lerp(0, 120, ease((T - tAdd - 0.6) / 0.8)) + lerp(0, 120, ease((T - S("stop")) / 0.6))}px)`;
  vis($("#cb"), T > tAdd && T < tSend + 0.6 ? 1 : 0, 6);
  $("#cbN").textContent = "Заказ · " + add.filter(([, t]) => T > t).length + " позиции";
  vis($("#shO"), Math.min(out((T - tCart) / 0.35), 1 - out((T - tSend - 0.5) / 0.3)), 60, 1);
  tap($("#oGo"), tSend);
  const lq = at("s5b"), la = at("s5c");
  vis($("#shL"), Math.min(out((T - lq + 0.3) / 0.35), 1 - out((T - E("guest") + 0.6) / 0.3)), 60, 1);
  vis($("#lq"), out((T - lq) / 0.3), 6); vis($("#la"), out((T - la) / 0.4), 6);
  const tTake = at("s6a") + LN.s6a.dur * 0.32;
  vis($("#gst"), T > tSend + 0.6 && T < S("rate") ? 1 : 0, 6);
  $("#gst").classList.toggle("ok", T > tTake + 0.5); $("#gstT").textContent = T > tTake + 0.5 ? "Анна идёт к вам · 40 с" : "Заказ у официанта — он подтвердит";
  // официант в Telegram
  layer("Tw", T, S("waiter") + 0.1, E("waiter"));
  vis($("#tm1"), out((T - S("waiter") - 0.6) / 0.4), 10); vis($("#tm2"), out((T - S("waiter") - LN.s6a.dur * 0.7) / 0.4), 10);
  tap($("#kb1"), tTake); vis($("#kb1"), T < tTake + 0.5 ? 1 : 0, 0); $("#kb1").style.display = T < tTake + 0.5 ? "" : "none";
  $("#dn1").style.display = T > tTake + 0.5 ? "" : "none";
  // стоп-лист
  scene($("#so"), T, at("s7b") + 0.1, E("stop"), 20);
  // оценка
  vis($("#shR"), Math.min(out((T - S("rate") - 0.3) / 0.35), 1 - out((T - at("s8b") + 0.2) / 0.3)), 60, 1);
  const rk = clamp((T - S("rate") - 0.8) / 1.2); $("#rS").textContent = "★".repeat(Math.max(1, Math.round(rk * 3))) + "☆".repeat(5 - Math.max(1, Math.round(rk * 3)));
  // английский
  const en = T > S("foreign") + 0.9;
  $("#lng").textContent = en ? "EN" : "RU · EN";
  [...$("#gs").querySelectorAll("[data-en]")].forEach(c => { if (!c.dataset.ru) c.dataset.ru = c.textContent; c.textContent = en ? c.dataset.en : c.dataset.ru; });
  // как начать
  const h0 = S("how");
  scene($("#how"), T, h0 + 0.2, S("end"));
  const hk = clamp((T - h0 - LN.s11a.dur * 0.35) / 1.75);
  [...$("#chk").children].forEach((c, i) => c.classList.toggle("on", hk * 5 > i + 0.5));
  $("#hR").style.setProperty("--p", (100 * hk).toFixed(2)); $("#hN").innerHTML = Math.round(hk * 5) + "<small>из 5</small>";
  [...$("#how").querySelectorAll(".row")].forEach((c, i) => vis(c, out((T - h0 - 0.8 - i * 0.3) / 0.4), 12));
  // курсор: «Разобрать»
  cursor(walk([[m0, [1500, 760]], [tGo, ctr($("#mGo"))]]), Math.min(out((T - m0 - md * 0.6) / 0.4), 1 - out((T - tGo - 0.9) / 0.4)));
"""
