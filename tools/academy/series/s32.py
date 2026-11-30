import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import KIT_CSS, KIT2_CSS, CURSOR, CURSOR_JS, mess, MESS_JS, qr
TITLE = "Урок 32 · Лира в салоне"
IDEA = ("Второй набор для бизнеса (владелец 30.11: «в какие ещё виды бизнесов внедрять Лиру уже сегодня»; «по каждому — урок, "
        "чтобы было просто и понятно»): ссылка и QR — клиент сам выбирает услугу, мастера и свободное время; двое на одно окно не "
        "попадут; мастеру — запись в Telegram с «Подтвердить»; клиенту — напоминание за 2 часа и «Отменить»; расписание по "
        "мастерам; закрыть время голосом. Настройка — пять шагов в «Компании» → «Наборы для бизнеса».")
H1 = "Лира в салоне"
TAG = "Запись к мастеру: клиенты записываются сами — круглые сутки"
NEXT = "Скоро — новые уроки"
ICON = ('<svg viewBox="0 0 24 24"><rect x="4" y="5" width="16" height="15" rx="3"/><path d="M4 10h16M9 3v4M15 3v4"/><path d="M9.5 15l2 2 3.5-4"/></svg>')
SCENES = ["title", "problem", "setup", "masters", "link", "client", "master", "remind", "sched", "how", "end"]
TWO = "{ lira: [330, 730, 210, 1], patrik: [330, 350, 250, 1] }"
POS = {"problem": TWO, "sched": TWO}

V = "Лаванда"
NAV = [("g", "Главное"), ("🏠", "Главная", ""), ("g", "Для себя"), ("💬", "Чат", ""), ("📅", "Календарь", ""),
       ("g", "Работа"), ("🏢", "Компания", "team"), ("👥", "Клиенты", "clients"), ("🌐", "Сайты", "sites"),
       ("g", "Настройка"), ("🧠", "Мозг", "brain")]


def nav():
    return "".join(f'<div class="g">{x[1]}</div>' if x[0] == "g" else f'<span data-n="{x[2]}"><i>{x[0]}</i>{x[1]}</span>' for x in NAV)


STEPS = ["Место", "Услуги", "Мастера", "Ссылка и QR", "Telegram"]
SVCS = [("Стрижки", "Мужская стрижка", "1 500", 45, False), ("Стрижки", "Женская стрижка", "от 2 200", 60, True),
        ("Окрашивание", "Окрашивание в один тон", "4 800", 150, False), ("Маникюр", "Маникюр с покрытием", "2 500", 90, False)]
PASTE = "Мужская стрижка — 1500, 45 мин\nЖенская стрижка — от 2200\nОкрашивание в один тон — 4800, 2,5 ч\nМаникюр с покрытием — 2500, 1,5 ч"
MASTERS = [("А", "Анна", "топ-стилист", "#9b5fb5", [0, 1, 2]), ("О", "Олег", "барбер", "#c0723a", [0]), ("М", "Мира", "мастер маникюра", "#3f8f7a", [3])]
# расписание дня: (мастер, с, мин, кто, состояние)
DAY = [(0, "10:00", 60, "Ольга", "ok"), (0, "11:30", 150, "Ирина", "ok"), (0, "15:00", 60, "Марина", "new"), (0, "17:00", 45, "Пётр", "ok"),
       (1, "10:00", 45, "Илья", "done"), (1, "11:00", 45, "Артём", "ok"), (1, "16:30", 45, "Денис", "new"),
       (2, "10:30", 90, "Вера", "done"), (2, "13:00", 90, "Ольга", "ok"), (2, "18:00", 90, "Ксения", "ok")]

CSS = KIT_CSS + KIT2_CSS + """
:root { --bk: #7a4a8c; }
#plane svg { stroke: var(--bk); }
.st { left: 640px; top: 112px; width: 1180px; height: 728px; grid-template-columns: 230px 1fr; }
.st nav { padding: 24px 12px; gap: 2px; } .st nav span { font-size: 17px; } .st nav span i { font-style: normal; margin-right: 8px; }
.st .pg { position: relative; padding: 24px 28px; }
.btn { position: relative; display: inline-block; padding: 12px 22px; border-radius: 15px; font-size: 17px; font-weight: 800; box-shadow: var(--raise-s); white-space: nowrap; }
.btn.pri { color: #fff; background: var(--bk); box-shadow: none; }
.btn::after, .kb::after, .tap::after { content: ""; position: absolute; inset: -7px; border-radius: 21px; border: 3px solid var(--bk); opacity: var(--ta, 0); transform: scale(var(--ts, 1)); pointer-events: none; }
.hero2 { display: flex; align-items: center; gap: 22px; padding: 18px 22px; border-radius: 24px; background: radial-gradient(120% 160% at 100% 0%, rgba(122,74,140,.18), transparent 60%); box-shadow: var(--raise-s); }
.hero2 h3 { font: 700 30px Unbounded; } .hero2 p { margin-top: 4px; font-size: 16px; font-weight: 700; color: var(--mut); }
.live { display: inline-flex; align-items: center; gap: 8px; padding: 5px 12px; border-radius: 99px; font-size: 14px; font-weight: 800; color: #1e7d5b; background: rgba(47,179,131,.14); margin-bottom: 6px; }
.live i { width: 9px; height: 9px; border-radius: 50%; background: #2fb383; }
.ring { position: relative; flex: none; width: 92px; height: 92px; border-radius: 50%; display: grid; place-items: center; margin-left: auto; }
.ring::before { content: ""; position: absolute; inset: 0; border-radius: 50%; background: conic-gradient(var(--bk) calc(var(--p, 0) * 1%), rgba(36,50,74,.1) 0);
  -webkit-mask: radial-gradient(farthest-side, transparent calc(100% - 11px), #000 calc(100% - 10px)); mask: radial-gradient(farthest-side, transparent calc(100% - 11px), #000 calc(100% - 10px)); }
.ring b { font: 700 26px Unbounded; } .ring b small { font: 800 13px Manrope; color: var(--mut); margin-left: 3px; }
.ring.lg { width: 150px; height: 150px; } .ring.lg b { font-size: 40px; }
.path { display: flex; gap: 8px; margin: 14px 0 12px; } .path span { display: flex; align-items: center; gap: 8px; padding: 7px 14px 7px 7px; border-radius: 99px; font-size: 15px; font-weight: 800; color: var(--mut); box-shadow: var(--raise-s); }
.path span i { width: 26px; height: 26px; border-radius: 50%; display: grid; place-items: center; font-style: normal; font-size: 13px; box-shadow: var(--press); }
.path span.ok i { color: #fff; background: var(--bk); box-shadow: none; } .path span.on { color: var(--ink); background: rgba(122,74,140,.1); }
.paste { position: relative; padding: 14px 18px; border-radius: 18px; box-shadow: var(--press); font-size: 16px; font-weight: 600; line-height: 1.55; white-space: pre-wrap; height: 132px; color: var(--ink); }
.drop2 { display: grid; place-items: center; text-align: center; padding: 14px; border-radius: 18px; background: rgba(122,74,140,.07); font-size: 15px; font-weight: 700; color: var(--mut); }
.drop2 b { display: block; font-size: 17px; color: var(--ink); } .drop2 i { font-style: normal; font-size: 34px; }
.g2 { display: grid; grid-template-columns: 1.5fr 1fr; gap: 16px; }
.sv { display: grid; grid-template-columns: 1fr 150px 110px 110px; gap: 10px; align-items: center; padding: 9px 14px; border-radius: 14px; font-size: 16.5px; font-weight: 700; }
.sv:nth-child(odd) { background: rgba(36,50,74,.035); } .sv em { font-style: normal; color: var(--mut); font-size: 14px; } .sv b { text-align: right; }
.sv .mn { justify-self: end; padding: 4px 12px; border-radius: 10px; box-shadow: var(--press); font-size: 15px; }
.sv .mn.est { background: rgba(232,163,23,.25); box-shadow: none; }
.svh { display: grid; grid-template-columns: 1fr 150px 110px 110px; gap: 10px; padding: 12px 14px 2px; font-size: 13px; font-weight: 800; color: var(--mut); }
.svh span:nth-child(3), .svh span:nth-child(4) { text-align: right; }
/* мастера */
.mc { display: grid; gap: 12px; margin-top: 4px; }
.mcd { padding: 14px 16px; border-radius: 22px; box-shadow: var(--raise-s); display: grid; gap: 10px; }
.mcd .tp { display: flex; align-items: center; gap: 14px; } .mcd .tp b { font-size: 20px; } .mcd .tp small { font-size: 15px; font-weight: 700; color: var(--mut); margin-left: 6px; }
.av { width: 48px; height: 48px; border-radius: 50%; display: grid; place-items: center; color: #fff; font: 700 19px Unbounded; flex: none; }
.chp { display: flex; flex-wrap: wrap; gap: 6px; } .chp span { padding: 6px 12px; border-radius: 99px; font-size: 14px; font-weight: 800; color: var(--mut); background: rgba(36,50,74,.05); }
.chp span.on { color: var(--bk); background: rgba(122,74,140,.14); }
.wk { display: flex; gap: 6px; } .wk span { width: 54px; padding: 6px 0; text-align: center; border-radius: 10px; font-size: 13.5px; font-weight: 800; box-shadow: var(--press); }
.wk span.off { box-shadow: none; color: #b04a5c; background: rgba(176,74,92,.12); }
/* плакат и ссылка */
#post { left: 640px; top: 150px; width: 600px; padding: 34px 36px; border-radius: 34px; color: #fff; display: grid; grid-template-columns: 1fr 210px; gap: 26px; align-items: center;
  background: linear-gradient(150deg, #8d58a3, #4e2c5c); box-shadow: 0 40px 80px -40px rgba(60,20,80,.7); }
#post .v { font: 600 20px Georgia, serif; opacity: .85; } #post h4 { font: 600 46px/1.02 Georgia, serif; margin: 10px 0 14px; }
#post ul { list-style: none; font-size: 17px; font-weight: 700; line-height: 1.7; } #post li::before { content: "✓  "; }
#post .q { width: 210px; height: 210px; padding: 12px; border-radius: 20px; background: #fff; } #post .q svg { width: 100%; height: 100%; }
#lnk { left: 1290px; top: 170px; width: 520px; }
#ig { left: 1290px; top: 360px; width: 520px; padding: 22px; border-radius: 30px; background: var(--bg); box-shadow: var(--raise); }
#ig .hd { display: flex; align-items: center; gap: 16px; } #ig .hd i { width: 76px; height: 76px; border-radius: 50%; display: grid; place-items: center; font: 600 26px Georgia, serif; color: #fff; background: linear-gradient(150deg, #8d58a3, #4e2c5c); font-style: normal; box-shadow: 0 0 0 4px #fff, 0 0 0 7px #e1306c; }
#ig .hd b { font-size: 21px; } #ig .hd small { display: block; font-size: 15px; font-weight: 700; color: var(--mut); }
#ig p { margin-top: 14px; font-size: 17px; font-weight: 700; line-height: 1.45; } #ig p a { color: #2b6aa8; text-decoration: none; }
#ig .ib { margin-top: 12px; display: flex; gap: 10px; } #ig .ib span { flex: 1; padding: 11px; border-radius: 12px; text-align: center; font-size: 16px; font-weight: 800; background: rgba(36,50,74,.06); }
#ig .ib span.on { color: #fff; background: var(--bk); }
#mir { left: 640px; top: 640px; width: 600px; }
/* телефон клиента */
.cp .scr { background: #f5f3f6; padding: 28px 18px; position: relative; }
.cp .bd { display: inline-flex; padding: 5px 11px; border-radius: 99px; font-size: 13px; font-weight: 800; color: var(--bk); background: rgba(122,74,140,.13); }
.cp h4 { margin: 10px 0 2px; font: 600 34px/1 Georgia, serif; } .cp .ab { font-size: 14px; color: var(--mut); font-weight: 600; }
.cs { position: absolute; left: 18px; right: 18px; top: 150px; }
.cs h6 { display: flex; align-items: center; gap: 8px; margin: 0 0 10px; font: 600 21px Georgia, serif; } .cs h6 i { width: 22px; height: 22px; border-radius: 50%; display: grid; place-items: center; font: 800 12px Manrope; font-style: normal; color: var(--bk); background: rgba(122,74,140,.14); }
.cs .it { position: relative; padding: 12px 14px; border-radius: 16px; background: #eeebef; margin-bottom: 8px; font-size: 15.5px; font-weight: 700; }
.cs .it b { position: absolute; right: 14px; top: 12px; } .cs .it small { display: block; margin-top: 3px; font-size: 12.5px; font-weight: 700; color: var(--mut); }
.cs .it.on { background: rgba(122,74,140,.16); }
.mts { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.mts span { position: relative; display: grid; justify-items: center; gap: 6px; padding: 14px 6px 12px; border-radius: 18px; background: #eeebef; font-size: 15px; font-weight: 800; text-align: center; }
.mts span small { font-size: 12px; color: var(--mut); font-weight: 700; } .mts .av { width: 46px; height: 46px; font-size: 17px; }
.mts span.on { background: rgba(122,74,140,.16); }
.dys { display: flex; gap: 6px; } .dys span { position: relative; flex: 1; padding: 8px 0; border-radius: 14px; background: #eeebef; display: grid; justify-items: center; font-size: 12px; font-weight: 800; color: var(--mut); }
.dys span b { font: 600 20px Georgia, serif; color: var(--ink); } .dys span.on { background: var(--bk); color: rgba(255,255,255,.85); } .dys span.on b { color: #fff; }
.prt { margin: 12px 2px 6px; font-size: 12.5px; font-weight: 800; color: var(--mut); }
.tms { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; } .tms span { position: relative; padding: 9px 0; border-radius: 12px; background: #eeebef; text-align: center; font-size: 15px; font-weight: 800; }
.tms span.on { color: #fff; background: var(--bk); }
.fld { padding: 12px 14px; border-radius: 14px; background: #eeebef; font-size: 15.5px; font-weight: 700; margin-bottom: 8px; min-height: 46px; }
.go { position: relative; display: block; padding: 14px; border-radius: 14px; text-align: center; color: #fff; background: var(--bk); font-weight: 800; font-size: 16px; }
.tkt { border-radius: 24px; overflow: hidden; background: #fff; box-shadow: 0 14px 30px -18px rgba(40,20,50,.5); }
.tkt .tt { padding: 18px 18px 16px; color: #fff; background: linear-gradient(150deg, #8d58a3, #4e2c5c); }
.tkt .ck { width: 40px; height: 40px; border-radius: 50%; display: grid; place-items: center; background: rgba(255,255,255,.2); font-size: 20px; margin-bottom: 8px; }
.tkt .tt small { font-size: 12.5px; font-weight: 800; opacity: .85; } .tkt .tt h5 { margin: 2px 0 0; font: 600 23px/1.15 Georgia, serif; } .tkt .tt p { margin-top: 5px; font-size: 14px; font-weight: 700; opacity: .9; }
.tkt .tb { padding: 14px 14px 16px; display: grid; gap: 8px; }
.tkt .ss { display: flex; align-items: center; gap: 8px; font-size: 13.5px; font-weight: 800; color: var(--mut); } .tkt .ss i { width: 9px; height: 9px; border-radius: 50%; background: #e0a422; }
.tkt .ss.ok i { background: #2fb383; } .tkt .ss.ok { color: #1e7d5b; }
.tkt .b1 { padding: 12px; border-radius: 13px; text-align: center; color: #fff; background: var(--bk); font-weight: 800; font-size: 14.5px; }
.tkt .b2 { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; } .tkt .b2 span { padding: 11px 4px; border-radius: 13px; text-align: center; background: #eeebef; font-weight: 800; font-size: 13.5px; }
#Cp .phone { left: 640px; top: 120px; }
#chk2 { left: 1130px; top: 250px; width: 680px; }
#chk2 .row em.warn { color: #b04a5c; }
/* Telegram */
.tgw .scr { background: #dfe9f2; padding: 30px 14px; }
.tgw .hd { display: flex; align-items: center; gap: 10px; padding: 0 6px 12px; font-size: 16px; font-weight: 800; }
.tgw .hd i { width: 38px; height: 38px; border-radius: 50%; display: grid; place-items: center; font-style: normal; background: var(--bk); color: #fff; }
.tgw .hd small { display: block; font-size: 12px; color: var(--mut); }
.tgm { margin-top: 10px; padding: 12px 14px; border-radius: 16px; background: #fff; font-size: 15px; font-weight: 600; line-height: 1.45; white-space: pre-line; }
.kbr { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; margin-top: 10px; }
.kb { position: relative; display: block; padding: 9px; border-radius: 10px; text-align: center; font-weight: 800; color: #2b6aa8; background: #eef4fb; }
.tgm .dn { display: block; margin-top: 8px; font-weight: 800; color: #1e7d5b; }
#Tm .phone { left: 1440px; top: 120px; }
#Tc .phone { left: 640px; top: 120px; }
#free { left: 1130px; top: 330px; width: 640px; } #free > i { background: rgba(122,74,140,.14); }
#slt { left: 1130px; top: 520px; width: 640px; }
.sl2 { display: flex; gap: 10px; margin-top: 4px; } .sl2 span { flex: 1; padding: 14px 0; border-radius: 16px; text-align: center; font-size: 22px; font-weight: 800; box-shadow: var(--raise-s); }
.sl2 span.fr { color: #fff; background: var(--bk); box-shadow: none; }
/* расписание */
.tl4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-top: 12px; }
.tl4 > div { padding: 12px 16px; border-radius: 20px; box-shadow: var(--raise-s); } .tl4 small { display: block; font-size: 13.5px; font-weight: 800; color: var(--mut); }
.tl4 b { display: block; margin-top: 2px; font: 600 30px Unbounded; } .tl4 b span { font: 800 14px Manrope; color: var(--mut); margin-left: 4px; } .tl4 em { display: block; font-style: normal; font-size: 13px; font-weight: 700; color: var(--mut); }
.mtr { height: 9px; border-radius: 9px; overflow: hidden; display: flex; margin-top: 8px; background: rgba(36,50,74,.08); } .mtr i { display: block; height: 100%; }
.tln { position: relative; display: grid; grid-template-columns: 54px 1fr 1fr 1fr; gap: 0 10px; margin-top: 14px; }
.tln .hd { display: flex; align-items: center; gap: 8px; padding: 0 4px 8px; font-size: 16px; font-weight: 800; } .tln .hd .av { width: 30px; height: 30px; font-size: 12px; }
.tln .hrs { position: relative; } .tln .hrs span { position: absolute; right: 4px; transform: translateY(-50%); font-size: 12px; font-weight: 800; color: var(--mut); }
.tln .col { position: relative; height: 330px; border-radius: 16px; box-shadow: var(--press); background: repeating-linear-gradient(to bottom, rgba(36,50,74,.07) 0 1px, transparent 1px 33px); }
.vb { position: absolute; left: 5px; right: 5px; padding: 4px 8px; border-radius: 10px; font-size: 13px; font-weight: 800; line-height: 1.2; overflow: hidden; background: rgba(122,74,140,.28); }
.vb small { display: block; font-size: 11.5px; color: var(--mut); } .vb.new { background: rgba(232,163,23,.32); } .vb.done { background: rgba(47,179,131,.28); }
.vb.blk { color: var(--mut); background: repeating-linear-gradient(135deg, rgba(36,50,74,.12) 0 6px, rgba(36,50,74,.05) 6px 12px); }
.tln .now { position: absolute; left: 0; right: 0; height: 2px; background: #d04a63; z-index: 2; }
#bl { left: 1450px; top: 420px; width: 390px; } #bl > i { background: rgba(36,50,74,.08); }
#td { left: 1450px; top: 600px; width: 390px; } #td > i { background: rgba(232,163,23,.18); }
/* как начать */
#how { top: 150px; width: 980px; }
.chk { display: flex; gap: 12px; margin-top: 16px; } .chk span { flex: 1; display: flex; align-items: center; gap: 10px; padding: 14px 12px; border-radius: 18px; box-shadow: var(--raise-s); font-size: 17px; font-weight: 800; }
.chk span i { flex: none; width: 26px; height: 26px; border-radius: 8px; box-shadow: var(--press); display: grid; place-items: center; font-style: normal; font-size: 15px; color: #fff; }
.chk span.on i { background: var(--bk); box-shadow: none; }
.zh { display: flex; align-items: center; gap: 26px; }
"""

PROBLEM = mess(["Можно на завтра?", "Звонят во время стрижки", "Сколько стоит окрашивание?", "Пишут в 23:40", "Кто у меня в 15:00?",
                "Клиент не пришёл", "Перенесите на пятницу", "Окно пропало"], "Суббота, телефон звонит")


def svc_rows():
    return "".join(f'<div class="sv"><span>{n}</span><em>{c}</em><b>{p} ₽</b><span class="mn{" est" if e else ""}">{m} мин</span></div>' for c, n, p, m, e in SVCS)


def master_cards():
    out = ""
    for i, (a, n, r, col, sv) in enumerate(MASTERS):
        out += (f'<div class="mcd" data-i="{i}"><div class="tp"><span class="av" style="background:{col}">{a}</span><div><b>{n}</b><small>{r}</small></div></div>'
                f'<div class="chp">' + "".join(f'<span class="{"on" if k in sv else ""}">{s[1]}</span>' for k, s in enumerate(SVCS)) + "</div>"
                + ('<div class="wk">' + "".join(f'<span class="{"off" if d == "пн" else ""}">{d}</span>' for d in ["пн", "вт", "ср", "чт", "пт", "сб", "вс"]) + "</div>" if i == 0 else "")
                + "</div>")
    return out


def mins(t):
    h, m = t.split(":")
    return int(h) * 60 + int(m)


def timeline():
    a, px = 600, 330 / 600
    hrs = "".join(f'<span style="top:{(h * 60 - a) * px}px">{h}:00</span>' for h in range(10, 21, 2))
    cols = ""
    for i, (av, n, r, col, sv) in enumerate(MASTERS):
        blocks = "".join(f'<div class="vb {s}" style="top:{(mins(t) - a) * px}px;height:{max(22, d * px - 3)}px">{t} {w}</div>' for m, t, d, w, s in DAY if m == i)
        if i == 1:
            blocks += f'<div class="vb blk" id="vbk" style="top:{(720 - a) * px}px;height:{120 * px - 3}px">обучение<small>12:00–14:00</small></div>'
        cols += f'<div class="col">{blocks}{"<div class=now id=nw></div>" if i == 0 else ""}</div>'
    head = "<span></span>" + "".join(f'<div class="hd"><span class="av" style="background:{c}">{a}</span>{n}</div>' for a, n, r, c, s in MASTERS)
    return f'<div class="tln">{head}<div class="hrs">{hrs}</div>{cols}</div>'


HTML = PROBLEM + """
  <div class="layer" id="L-left">
    <div class="st" id="stu"><nav>""" + nav() + """</nav>
      <div class="pg">
        <div class="hero2"><div><span class="live" id="lv"><i></i>Работает — клиенты записываются</span><h3>Студия «""" + V + """»</h3><p>Стрижки, окрашивание и маникюр — у метро</p></div>
          <div class="ring" id="zR"><b id="zN">0<small>из 5</small></b></div></div>
        <div class="path" id="pth">""" + "".join(f'<span data-i="{i}"><i>{i + 1}</i>{t}</span>' for i, t in enumerate(STEPS)) + """</div>
        <div class="pane" id="pSe"><div class="g2"><div class="paste" id="pst"></div><div class="drop2"><div><i>📄</i><b>Файл прайса</b>PDF, Word или фото</div></div></div>
          <div style="margin-top:12px"><span class="btn pri" id="sGo">Разобрать</span></div>
          <div id="sRes"><div class="svh"><span>Услуга</span><span>Раздел</span><span>Цена</span><span>Длится</span></div>""" + svc_rows() + """</div></div>
        <div class="pane" id="pMa"><div class="mc" id="mc">""" + master_cards() + """</div></div>
        <div class="pane" id="pSc"><div class="tl4">
            <div><small>Сегодня</small><b>10<span>записей</span></b><em>с 10:00 до 19:30</em></div>
            <div><small>Ждут подтверждения</small><b>2</b><em>Марина 15:00 · Денис 16:30</em></div>
            <div><small>Неделя вперёд</small><b>58</b><em>суббота — всё занято</em></div>
            <div><small>Пришли за 30 дней</small><b>96<span>%</span></b><span class="mtr"><i style="width:91%;background:#2fb383"></i><i style="width:4%;background:#d04a63"></i><i style="width:5%;background:rgba(36,50,74,.3)"></i></span></div></div>
          """ + timeline() + """</div>
      </div></div>
    <div id="post" class="card"><div><div class="v">""" + V + """</div><h4>Записаться онлайн</h4><ul><li>свободное время всех мастеров</li><li>запись за минуту — без звонка</li><li>напоминание в Telegram</li></ul></div>
      <div class="q">""" + qr(25, 8, 32) + """</div></div>
    <div class="toast" id="lnk"><i>🔗</i><div><small>ОДНА ССЫЛКА — ДЛЯ ВСЕХ</small><b>dewiar.pro/book?id=lavanda</b></div></div>
    <div id="ig" class="card"><div class="hd"><i>Л</i><div><b>lavanda.studio</b><small>Салон красоты · у метро</small></div></div>
      <p>Стрижки, окрашивание, маникюр ✂️<br>Запись онлайн 24/7 👇<br><a>dewiar.pro/book?id=lavanda</a></p><div class="ib"><span class="on">Записаться</span><span>Сообщение</span></div></div>
    <div class="toast" id="mir"><i>🪞</i><div><small>НА СТОЙКУ И ЗЕРКАЛА · A4</small><b>Плакат и четыре карточки с QR</b></div></div>
    <div class="card" id="chk2"><h3>Двое на одно окно не попадут</h3><small>время проверяется в момент записи</small>
      <div class="row"><i>✅</i>Суббота 15:00 · Анна — Ольга<em class="ok">записана</em></div>
      <div class="row" id="r2"><i>⛔</i>Суббота 15:00 · Анна — Марина<em class="warn">уже занято</em></div>
      <div class="row" id="r3"><i>✨</i>Марине — ближайшее свободное<em>16:00</em></div></div>
    <div class="toast" id="free"><i>🔓</i><div><small>ОТМЕНА В ОДНО КАСАНИЕ</small><b>Суббота 15:00 у Анны — снова свободно</b></div></div>
    <div class="card" id="slt"><small>Что видят другие клиенты</small><div class="sl2"><span>14:00</span><span id="f15">15:00</span><span>16:00</span><span>17:30</span></div></div>
    <div class="toast" id="bl"><i>🚧</i><div><small>ОЛЕГ · ЗАВТРА · ГОЛОСОМ</small><b>12:00–14:00 — закрыто</b></div></div>
    <div class="toast" id="td"><i>⏳</i><div><small>ЕЩЁ НЕ ПОДТВЕРЖДЕНЫ</small><b>Марина 15:00 · Денис 16:30</b></div></div>
    <div class="card" id="how"><div class="zh" style="justify-content:space-between"><div><h3>Лира в салоне</h3><small>Студия → «Компания» → «Наборы для бизнеса» → «Запись к мастеру»</small></div>
      <div class="ring lg" id="hR"><b id="hN">0<small>из 5</small></b></div></div>
      <div class="chk" id="chk">""" + "".join(f'<span><i>✓</i>{t}</span>' for t in STEPS) + """</div>
      <div class="row"><i>📱</i>Клиент: услуга, мастер, свободное время<em>по ссылке или QR</em></div>
      <div class="row"><i>✂️</i>Мастер: запись в Telegram, «Подтвердить»<em>клиент сразу узнаёт</em></div>
      <div class="row"><i>☁️</i>Работает на сервере Dewiar<em class="ok">компьютер можно выключить</em></div></div>
  </div>
  <div class="layer" id="Cp"><div class="phone cp"><div class="scr">
    <span class="bd">📅 Онлайн-запись</span><h4>""" + V + """</h4><div class="ab">ул. Садовая, 12 · 10:00–20:00</div>
    <div class="cs" id="c1"><h6><i>1</i>Услуга</h6>""" + "".join(f'<div class="it{" tap" if k == 1 else ""}" id="{"cS" if k == 1 else ""}">{n}<b>{p} ₽</b><small>⏱ {m // 60 and f"{m // 60} ч " or ""}{m % 60 and f"{m % 60} мин" or ""}</small></div>' for k, (c, n, p, m, e) in enumerate(SVCS)) + """</div>
    <div class="cs" id="c2"><h6><i>2</i>Мастер</h6><div class="mts"><span><i class="av" style="background:#fff;color:var(--bk);font-style:normal">✦</i>Любой мастер<small>ближайшее время</small></span>
      <span class="tap" id="cM"><i class="av" style="background:#9b5fb5;font-style:normal">А</i>Анна<small>топ-стилист</small></span></div></div>
    <div class="cs" id="c3"><h6><i>3</i>День и время</h6><div class="dys">""" + "".join(f'<span class="{"tap" if d == "сб" else ""}" id="{"cD" if d == "сб" else ""}">{d}<b>{n}</b></span>' for d, n in [("чт", 4), ("пт", 5), ("сб", 6), ("вс", 7), ("пн", 8)]) + """</div>
      <div class="prt">Утро</div><div class="tms"><span>10:00</span><span>10:30</span><span>11:00</span></div>
      <div class="prt">День</div><div class="tms"><span>14:00</span><span class="tap" id="cT">15:00</span><span>15:30</span><span>16:00</span></div>
      <div class="prt">Вечер</div><div class="tms"><span>17:30</span><span>18:00</span><span>18:30</span></div></div>
    <div class="cs" id="c4"><h6><i>4</i>Ваши контакты</h6><div class="fld" id="fN"></div><div class="fld" id="fP"></div><span class="go" id="cGo">Записаться на 15:00</span></div>
    <div class="cs" id="c5" style="top:118px"><div class="tkt"><div class="tt"><div class="ck">✓</div><small>Вы записаны</small><h5>сб, 6 декабря, 15:00</h5><p>Женская стрижка · мастер Анна</p></div>
      <div class="tb"><div class="ss" id="cSt"><i></i><span id="cStT">Ждёт подтверждения мастера</span></div><span class="b1">✈ Напомнить в Telegram</span><div class="b2"><span>В календарь</span><span>Отменить</span></div></div></div></div>
  </div></div></div>
  <div class="layer" id="Tm"><div class="phone tgw"><div class="scr">
    <div class="hd"><i>📅</i><div>Лаванда — запись<small>бот места · Анна, топ-стилист</small></div></div>
    <div class="tgm" id="tm1">📅 Новая запись: Ольга, +375 29 111-22-33
Женская стрижка · от 2 200 ₽
сб, 6 декабря в 15:00 · мастер Анна<div class="kbr" id="kbr"><span class="kb" id="kOk">✓ Подтвердить</span><span class="kb">✕ Отменить</span></div><span class="dn" id="dn1">✓ Подтверждено</span></div>
  </div></div></div>
  <div class="layer" id="Tc"><div class="phone tgw"><div class="scr">
    <div class="hd"><i>📅</i><div>Лаванда — запись<small>бот места</small></div></div>
    <div class="tgm" id="tc1">✓ Ваша запись подтверждена: Женская стрижка
сб, 6 декабря в 15:00 · мастер Анна</div>
    <div class="tgm" id="tc2">⏰ Напоминаю: скоро вы записаны в «Лаванду»
Женская стрижка · 15:00 · мастер Анна
📍 ул. Садовая, 12<div class="kbr" style="grid-template-columns:1fr"><span class="kb" id="kCx">Отменить запись</span></div></div>
    <div class="tgm" id="tc3">Запись отменена. Будем рады видеть вас в другой раз 💜</div>
  </div></div></div>
  """ + CURSOR + """
"""

JS = CURSOR_JS + MESS_JS + """
  const tap = (el, t0) => { const k = (T - t0) / 0.6; const on = k > 0 && k < 1;
    el.style.setProperty("--ta", on ? (1 - k).toFixed(3) : 0); el.style.setProperty("--ts", on ? (1 + k * 0.2).toFixed(3) : 1);
    el.style.scale = k > 0 && k < 0.22 ? ".95" : ""; };
  const S = (id) => s(id).start, E = (id) => s(ORDER[ORDER.indexOf(id) + 1]).start;
  const win = (el, a, b, dy) => vis(el, Math.min(out((T - a) / 0.4), 1 - out((T - b + 0.35) / 0.35)), dy || 0);
  layer("L-left", T, s("problem").start + 0.2, s("end").start);
  [...$("#stu nav").querySelectorAll("span")].forEach(c => c.classList.toggle("on", c.dataset.n === "team"));
  // студия: услуги → мастера → (ссылка — без студии) → … → расписание
  const stuK = Math.max(Math.min(out((T - S("setup") - 0.2) / 0.5), 1 - out((T - E("masters") + 0.4) / 0.4)),
    Math.min(out((T - S("sched") - 0.2) / 0.5), 1 - out((T - E("sched") + 0.4) / 0.4)));
  vis($("#stu"), clamp(stuK), 24, .97);
  const pane = T >= S("sched") - 0.5 ? "pSc" : T >= S("masters") ? "pMa" : "pSe";
  ["pSe", "pMa", "pSc"].forEach(p => $("#" + p).style.display = p === pane ? "" : "none");
  const nOk = pane === "pSc" ? 5 : pane === "pMa" ? (T > S("masters") + LN.s4a.dur * 0.7 ? 3 : 2) : T > at("s3b") + 0.8 ? 2 : 1;
  const onI = pane === "pSc" ? -1 : pane === "pMa" ? 2 : 1;
  [...$("#pth").children].forEach((c, i) => { c.classList.toggle("ok", i < nOk); c.classList.toggle("on", i === onI); });
  $("#zR").style.setProperty("--p", (nOk * 20).toFixed(1)); $("#zN").innerHTML = nOk + "<small>из 5</small>";
  vis($("#lv"), pane === "pSc" ? 1 : 0, 0);
  // услуги: прайс печатается → «Разобрать» → строки
  const m0 = S("setup"), md = LN.s3a.dur, tGo = m0 + md * 0.92;
  $("#pst").textContent = type(\"""" + PASTE.replace("\n", "\\n") + """\", (T - m0 - md * 0.35) / (md * 0.5));
  tap($("#sGo"), tGo);
  [...$("#sRes").children].forEach((c, i) => vis(c, out((T - tGo - 0.6 - i * 0.18) / 0.35), 8));
  // мастера
  [...$("#mc").children].forEach((c, i) => vis(c, out((T - S("masters") - 0.3 - i * 0.35) / 0.4), 12));
  // ссылка и QR
  const l0 = S("link"), ld = LN.s5a.dur;
  win($("#post"), l0 + 0.2, E("link"), 24);
  win($("#lnk"), l0 + 0.8, E("link"), 16);
  win($("#ig"), l0 + ld * 0.2, E("link"), 20);
  win($("#mir"), l0 + ld * 0.55, E("link"), 16);
  // телефон клиента: услуга → мастер → день и время → контакты → «билет»; в «Мастер» — статус «подтвердил»
  layer("Cp", T, S("client") + 0.1, E("master"));
  const c0 = S("client"), cd = LN.s6a.dur;
  const tS = c0 + cd * 0.18, tM = c0 + cd * 0.36, tD = c0 + cd * 0.5, tT = c0 + cd * 0.62, tB = c0 + cd * 0.92;
  const ph = T < tS + 0.4 ? 1 : T < tM + 0.4 ? 2 : T < tT + 0.4 ? 3 : T < tB + 0.4 ? 4 : 5;
  ["c1", "c2", "c3", "c4", "c5"].forEach((id, i) => vis($("#" + id), ph === i + 1 ? 1 : 0, 14));
  tap($("#cS"), tS); $("#cS").classList.toggle("on", T > tS);
  tap($("#cM"), tM); $("#cM").classList.toggle("on", T > tM);
  tap($("#cD"), tD); $("#cD").classList.toggle("on", T > tD);
  tap($("#cT"), tT); $("#cT").classList.toggle("on", T > tT);
  $("#fN").textContent = type("Ольга", (T - tT - 0.5) / 0.6); $("#fP").textContent = type("+375 29 111-22-33", (T - tT - 1.1) / 1.0);
  tap($("#cGo"), tB);
  const tOk = at("s7a") + LN.s7a.dur * 0.55;
  $("#cSt").classList.toggle("ok", T > tOk + 0.5); $("#cStT").textContent = T > tOk + 0.5 ? "Мастер подтвердил" : "Ждёт подтверждения мастера";
  // двое на одно окно
  win($("#chk2"), at("s6b") - 0.1, E("client"), 24);
  vis($("#r2"), out((T - at("s6b") - 0.9) / 0.4), 10); vis($("#r3"), out((T - at("s6b") - 2.0) / 0.4), 10);
  // мастер в Telegram
  layer("Tm", T, S("master") + 0.1, E("master"));
  vis($("#tm1"), out((T - S("master") - 0.6) / 0.4), 10);
  tap($("#kOk"), tOk); $("#kbr").style.display = T < tOk + 0.5 ? "" : "none"; $("#dn1").style.display = T > tOk + 0.5 ? "" : "none";
  // напоминание и отмена
  layer("Tc", T, S("remind") + 0.1, E("remind"));
  const r0 = S("remind"), rd = LN.s8a.dur, tCx = r0 + rd * 0.62;
  vis($("#tc1"), 1, 0); vis($("#tc2"), out((T - r0 - 0.7) / 0.4), 10); tap($("#kCx"), tCx); vis($("#tc3"), out((T - tCx - 0.6) / 0.4), 10);
  win($("#free"), tCx + 0.7, E("remind"), 18); win($("#slt"), tCx + 1.1, E("remind"), 18);
  $("#f15").classList.toggle("fr", T > tCx + 1.6);
  // расписание: плитки, шкала, «обучение» голосом, «кто записан»
  const t0 = S("sched");
  [...$("#pSc").querySelectorAll(".tl4 > div")].forEach((c, i) => vis(c, out((T - t0 - 0.5 - i * 0.22) / 0.4), 10));
  [...$("#pSc").querySelectorAll(".vb:not(.blk)")].forEach((c, i) => vis(c, out((T - t0 - 1.4 - i * 0.12) / 0.35), 6));
  vis($("#vbk"), out((T - at("s9c") - 0.3) / 0.4), 6, .9);
  $("#nw").style.top = (lerp(150, 175, clamp((T - t0) / 20))) + "px";
  win($("#bl"), at("s9c") + 0.2, E("sched"), 18);
  win($("#td"), at("s9e") + LN.s9e.dur * 0.5, E("sched"), 18);
  // как начать
  const h0 = S("how");
  scene($("#how"), T, h0 + 0.2, S("end"));
  const hk = clamp((T - h0 - LN.s10a.dur * 0.35) / 1.75);
  [...$("#chk").children].forEach((c, i) => c.classList.toggle("on", hk * 5 > i + 0.5));
  $("#hR").style.setProperty("--p", (100 * hk).toFixed(2)); $("#hN").innerHTML = Math.round(hk * 5) + "<small>из 5</small>";
  [...$("#how").querySelectorAll(".row")].forEach((c, i) => vis(c, out((T - h0 - 0.8 - i * 0.3) / 0.4), 12));
  // курсор: «Разобрать»
  cursor(walk([[m0, [1500, 760]], [tGo, ctr($("#sGo"))]]), Math.min(out((T - m0 - md * 0.6) / 0.4), 1 - out((T - tGo - 0.9) / 0.4)));
"""
