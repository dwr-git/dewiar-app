import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import KIT_CSS, KIT2_CSS, CURSOR, CURSOR_JS, mess, MESS_JS
TITLE = "Урок 33 · Диктофон Лиры"
IDEA = ("Владелец 16.12: «протестировал диктофон в Лире — это изумительно… снять новый ролик про диктофон, и про транскрибацию уже "
        "записанных аудио упомянуть». Настоящие части программы: кольцо волны и плашка записи — ui/assets/recui.js (уровень — "
        "громкость голоса Лиры в кадре), карточка выжимки — ui/assets/recbrief.js; студия — «Диктофон» (1.1.95).")
H1 = "Диктофон Лиры"
TAG = "Запись любой длины — и одним нажатием суть: договорённости и задачи"
NEXT = "Скоро — новые уроки"
ICON = '<svg viewBox="0 0 24 24"><path d="M12 3.5a3 3 0 0 1 3 3v5a3 3 0 0 1-6 0v-5a3 3 0 0 1 3-3z"/><path d="M6 11a6 6 0 0 0 12 0M12 17v3.5M9 20.5h6"/></svg>'
SCENES = ["title", "problem", "rec", "stop", "brief", "keep", "file", "how", "end"]
TWO = "{ lira: [330, 730, 210, 1], patrik: [330, 350, 250, 1] }"
POS = {"problem": TWO}

NAV = [("g", "Главное"), ("🏠", "Главная", ""), ("g", "Для себя"), ("💬", "Чат", ""), ("📝", "Заметки", ""), ("📂", "Мои файлы", ""),
       ("g", "Плагины"), ("🎙", "Диктофон", "dict"), ("🍳", "Кухня", ""), ("g", "Настройка"), ("🧠", "Мозг", "")]


def nav():
    return "".join(f'<div class="g">{x[1]}</div>' if x[0] == "g" else f'<span data-n="{x[2]}"><i>{x[0]}</i>{x[1]}</span>' for x in NAV)


BRIEF = {"id": "x", "name": "Запись 17.12 10-02", "dur": 2723, "state": "done", "bstate": "done",
         "brief": {"title": "Планёрка по запуску", "summary": "Запуск переносим на март; бюджет утверждён, дизайн — к 20 января.",
                   "points": ["Бюджет утверждён", "Дизайн — к 20 января"], "decisions": ["Запуск — в марте"],
                   "tasks": [{"what": "Подготовить смету", "who": "Олег", "when": "до пятницы"},
                             {"what": "Позвонить юристу", "who": "Анна", "when": "завтра"}]}}
MESS = ["Кто готовит смету?", "А что решили по срокам?", "Я думал, это Анна…", "Где запись совещания?", "Давайте ещё раз созвонимся"]

CSS = KIT_CSS + KIT2_CSS + """
:root { --rec: #ff5a6e; }
#plane svg { stroke: var(--rec); }
/* телефон: диктофон */
#Ph .phone { left: 1436px; top: 56px; width: 450px; height: 850px; }
#Ph .scr { position: relative; padding: 0; background: #e9eef6; }
.tb { display: flex; align-items: center; gap: 10px; padding: 28px 24px 0; }
.tb .ch { display: flex; align-items: center; gap: 10px; padding: 6px 16px 6px 6px; border-radius: 99px; box-shadow: var(--raise-s); font-size: 19px; font-weight: 800; }
.tb .ch img { width: 40px; height: 40px; border-radius: 50%; object-fit: cover; }
#avw { position: absolute; left: 50%; top: 150px; width: 210px; height: 210px; margin-left: -105px; }
#ava { position: absolute; inset: 0; border-radius: 50%; overflow: hidden; box-shadow: 0 20px 40px -20px rgba(36,50,74,.5), 0 0 0 10px #f3f6fb; }
#ava img { width: 100%; height: 100%; object-fit: cover; }
#avw .dwrec-ring, #rp .dwrec-p { transition: none !important; animation: none !important; }
#rp { position: absolute; left: 22px; right: 22px; top: 440px; }
#rp .dwrec-p { width: 100%; background: rgba(255,255,255,.62); color: var(--ink); box-shadow: var(--raise-s); }
#rp .dwrec-t { font-size: 40px; } #rp .dwrec-lbl, #rp .dwrec-hint { font-size: 16px; } #rp .dwrec-p button { font-size: 19px; padding: 14px; }
#rp .dwrec-saved b { font-size: 21px; } #rp .dwrec-saved small { font-size: 16px; }
.bb { position: absolute; left: 0; right: 0; bottom: 26px; display: flex; align-items: center; justify-content: space-between; padding: 0 30px; }
.bb span { width: 60px; height: 60px; border-radius: 50%; display: grid; place-items: center; font-size: 26px; box-shadow: var(--raise-s); }
.bb span.mic { width: 86px; height: 86px; font-size: 34px; color: #fff; background: var(--brand); box-shadow: none; }
#am { position: absolute; left: 24px; bottom: 104px; width: 300px; padding: 10px; border-radius: 24px; background: #fff; box-shadow: 0 24px 50px -20px rgba(36,50,74,.45); }
#am div { position: relative; display: flex; align-items: center; gap: 14px; padding: 14px 14px; border-radius: 14px; font-size: 20px; font-weight: 700; }
#am div i { font-style: normal; font-size: 24px; } #am div.on { background: rgba(255,90,110,.12); }
#bs { position: absolute; left: 0; right: 0; bottom: 0; top: 130px; padding: 18px 24px 24px; border-radius: 34px 34px 0 0; background: #f6f8fc; box-shadow: 0 -20px 40px -20px rgba(36,50,74,.35); font-size: 21px; overflow: hidden; }
#bs::before { content: ""; position: absolute; left: 0; right: 0; top: 0; height: 84px; background: #f6f8fc; z-index: 1; }
#bs .gr, #bs > h5 { position: relative; z-index: 2; }
#bs .gr { width: 70px; height: 6px; border-radius: 9px; background: rgba(36,50,74,.18); margin: 0 auto 16px; }
#bs > h5 { font: 700 26px Unbounded; margin: 0 0 12px; }
#bs .dwb { gap: 12px; } #bs .dwb-acts button { font-size: 18px; padding: 12px 16px; }
#ld { position: absolute; left: 24px; right: 24px; top: 210px; display: grid; gap: 14px; }
#ld p { font-size: 20px; font-weight: 800; color: var(--mut); text-align: center; }
#ld .bar { height: 12px; border-radius: 9px; background: rgba(36,50,74,.1); overflow: hidden; } #ld .bar i { display: block; height: 100%; width: 0; background: var(--brand); }
.tap::after { content: ""; position: absolute; inset: -7px; border-radius: 21px; border: 3px solid var(--rec); opacity: var(--ta, 0); transform: scale(var(--ts, 1)); pointer-events: none; }
/* подписи справа от телефона */
.say2 { position: absolute; left: 720px; width: 640px; padding: 22px 28px; border-radius: 28px; background: var(--bg); box-shadow: var(--raise); font-size: 26px; font-weight: 800; line-height: 1.35; }
.say2 small { display: block; margin-top: 6px; font-size: 19px; font-weight: 700; color: var(--mut); }
.say2 b { color: var(--rec); }
#k1 { top: 260px; } #k2 { top: 470px; } #k3 { top: 300px; } #k4 { top: 300px; } #k5 { top: 520px; }
.note { position: absolute; left: 640px; top: 640px; width: 600px; }
/* студия: «Диктофон» */
#stu { left: 600px; top: 112px; width: 1240px; height: 760px; grid-template-columns: 240px 1fr; }
#stu nav span { font-size: 17px; } #stu nav span i { font-style: normal; margin-right: 8px; }
#stu nav span.on { background: var(--rec); }
.tl2 { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; margin-top: 18px; }
.tl2 > div { position: relative; display: grid; justify-items: center; gap: 8px; padding: 22px 18px 20px; border-radius: 26px; text-align: center; background: rgba(36,50,74,.04); }
.tl2 .ic { width: 70px; height: 70px; border-radius: 50%; display: grid; place-items: center; font-size: 30px; color: #fff; }
.tl2 b { font-size: 21px; } .tl2 small { font-size: 15.5px; font-weight: 700; color: var(--mut); line-height: 1.4; }
.tl2 .bt { margin-top: 4px; padding: 11px 22px; border-radius: 14px; font-size: 17px; font-weight: 800; box-shadow: var(--raise-s); }
.tl2 .bt.r { color: #fff; background: linear-gradient(135deg, #ff5a6e, #ff8a5c); box-shadow: none; }
#dz.over { background: rgba(75,91,214,.12); box-shadow: 0 0 0 3px rgba(75,91,214,.45); }
#fq { position: absolute; left: 0; top: 0; display: flex; align-items: center; gap: 10px; padding: 12px 18px; border-radius: 16px; background: #fff; box-shadow: 0 20px 40px -14px rgba(36,50,74,.45); font-size: 18px; font-weight: 800; z-index: 8; }
.sr { margin-top: 16px; padding: 13px 18px; border-radius: 16px; box-shadow: var(--press); font-size: 18px; font-weight: 700; color: var(--mut); min-height: 50px; }
.sr b { color: var(--ink); }
.ls { margin-top: 10px; display: grid; gap: 4px; }
.li { display: grid; grid-template-columns: 52px 1fr auto; align-items: center; gap: 14px; padding: 12px 10px; border-radius: 16px; }
.li i { width: 48px; height: 48px; border-radius: 14px; display: grid; place-items: center; font-style: normal; font-size: 22px; background: rgba(75,91,214,.1); }
.li b { font-size: 19px; } .li small { display: block; font-size: 15px; font-weight: 700; color: var(--mut); margin-top: 2px; }
.li .pr { display: flex; align-items: center; gap: 10px; font-size: 16px; font-weight: 800; }
.li .pr .bar { width: 160px; height: 10px; border-radius: 9px; background: rgba(36,50,74,.1); overflow: hidden; } .li .pr .bar i { display: block; height: 100%; background: var(--brand); }
.li .bt { padding: 9px 16px; border-radius: 12px; font-size: 16px; font-weight: 800; box-shadow: var(--raise-s); }
.hit { display: none; margin: 4px 0 0 66px; padding: 10px 14px; border-radius: 12px; background: rgba(255,90,110,.08); font-size: 17px; font-weight: 600; }
.hit time { font-weight: 800; color: var(--rec); margin-right: 10px; } .hit mark { background: rgba(255,200,70,.55); border-radius: 4px; padding: 0 3px; }
/* финал: где искать */
#how { left: 620px; top: 220px; width: 1100px; }
"""

PH = """
  <div class="layer" id="Ph"><div class="phone"><div class="scr">
    <div class="tb"><span class="ch"><img src="../../../../data/avatars/lira.webp" alt="">Лира</span></div>
    <div id="avw"><div id="ava"><img src="../../../../data/avatars/lira.webp" alt=""></div></div>
    <div id="rp"></div>
    <div class="bb"><span>⌨️</span><span class="mic">🎙</span><span id="clip">📎</span></div>
    <div id="am"><div><i>📷</i>Сфотографировать</div><div><i>🖼</i>Фото или файл</div><div><i>🎵</i>Аудиофайл</div><div class="tap" id="amR"><i>🔴</i>Записать звук</div></div>
    <div id="bs"><div class="gr"></div><h5>Запись</h5><div id="ld"><p>Расшифровываю…</p><div class="bar"><i id="ldb"></i></div></div><div id="bx"></div></div>
  </div></div></div>
  <div class="say2" id="k1">Скрепка → <b>«Записать звук»</b><small>на компьютере и телефоне</small></div>
  <div class="say2" id="k2">Хоть час, хоть три<small>на телефоне — и с погасшим экраном</small></div>
  <div class="say2" id="k3"><b>«Стоп»</b> → «Расшифровать и сделать выжимку»<small>запись уже в «Облаке Лиры»</small></div>
  <div class="say2" id="k4">Суть · договорились · задачи<small>кто, что и к какому сроку</small></div>
  <div class="say2" id="k5">«В заметки» · «Напомнить о задачах»<small>заметка в папке «Записи», напоминания — на сроки</small></div>
"""

ST = """
  <div class="layer" id="Sl"><div class="st" id="stu"><nav>""" + nav() + """</nav><div class="pg">
    <h3>Диктофон</h3><small>Запись, расшифровка и выжимка — все записи с поиском</small>
    <div class="tl2"><div><span class="ic" style="background:linear-gradient(145deg,#ff6a8b,#f0435f)">🎙</span><b>Записать звук</b><small>Встреча, лекция, мысли вслух — любой длины</small><span class="bt r">● Записать</span></div>
      <div id="dz"><span class="ic" style="background:#4F8DF7">🎬</span><b>Расшифровать файл</b><small>Созвон, интервью, голосовое — аудио или видео</small><span class="bt">Выбрать файл</span></div></div>
    <div class="sr" id="sr">🔍 <span id="srT">Найти в записях: о чём говорили…</span></div>
    <div class="ls">
      <div class="li" id="lN" style="display:none"><i>🎧</i><div><b>Созвон с юристом</b><small id="lNs">21 мин · расшифровываю</small></div><span id="lNr"></span></div>
      <div class="hit" id="h1"><time>12:40</time>…смету готовит Олег, <mark>сроки</mark> — до пятницы…</div>
      <div class="li"><i>🎙</i><div><b>Планёрка по запуску</b><small>45 мин · 4210 слов · сегодня в 11:02</small></div><span class="bt">Выжимка</span></div>
      <div class="hit" id="h2"><time>07:15</time>…по договору аренды <mark>сроки</mark> переносим на март…</div>
      <div class="li"><i>🎬</i><div><b>Лекция по истории</b><small>1 ч 30 мин · вчера в 18:20</small></div><span class="bt">Выжимка</span></div>
    </div>
  </div></div><div id="fq">🎧 Созвон с юристом.m4a</div></div>
  <div class="layer" id="Ho"><div class="card" id="how"><h3>Где диктофон</h3>
    <div class="row"><i>📎</i>Виджет и телефон: скрепка → «Записать звук»<em class="ok">до 6 часов</em></div>
    <div class="row"><i>🎙</i>Студия: «Диктофон» — записать или расшифровать файл<em>аудио и видео</em></div>
    <div class="row"><i>📂</i>Все записи — в «Облаке Лиры»<em>на всех устройствах</em></div>
    <div class="row"><i>💬</i>«О чём договорились на планёрке?» — спросите Лиру<em>по вашим записям</em></div></div></div>
"""

HTML = """
  <script src="../../../../ui/assets/recui.js"></script><script src="../../../../ui/assets/recbrief.js"></script>
  <div class="layer" id="L-left">""" + mess(MESS, "Через день никто не помнит") + """</div>
""" + PH + ST + CURSOR

JS = CURSOR_JS + MESS_JS + """
  const tap = (el, t0) => { const k = (T - t0) / 0.6; const on = k > 0 && k < 1;
    el.style.setProperty("--ta", on ? (1 - k).toFixed(3) : 0); el.style.setProperty("--ts", on ? (1 + k * 0.2).toFixed(3) : 1);
    el.style.scale = k > 0 && k < 0.22 ? ".95" : ""; };
  const S = (id) => s(id).start, E = (id) => s(ORDER[ORDER.indexOf(id) + 1]).start;
  const win = (el, a, b, dy) => vis(el, Math.min(out((T - a) / 0.4), 1 - out((T - b + 0.35) / 0.35)), dy || 0);
  layer("L-left", T, s("problem").start + 0.2, s("rec").start);
  // телефон: скрепка → «Записать звук» → запись (кольцо — громкость голоса Лиры) → «Стоп» → выжимка → «В заметки»
  layer("Ph", T, S("rec") + 0.1, E("keep"));
  const r0 = S("rec"), tMenu = r0 + 0.5, tRec = r0 + 2.1, tStop = S("stop") + LN.s4a.dur * 0.25, tGo = S("stop") + LN.s4a.dur * 0.75;
  vis($("#am"), Math.min(out((T - tMenu) / 0.3), 1 - out((T - tRec - 0.15) / 0.25)), 16, .96);
  tap($("#amR"), tRec - 0.35); $("#amR").classList.toggle("on", T > tRec - 0.35);
  if (!window.RC) { window.RC = DewiarRec.mount({ ring: $("#avw"), panel: $("#rp"), scale: 1.62, focus: false }); window.RCst = ""; }
  const ph = T < tRec ? "" : T < tStop ? "rec" : T < tGo ? "saved" : "";
  if (ph !== RCst) { if (ph === "rec") RC.start(); else if (ph === "saved") RC.saved({ sec: 2723, size: 10900000 }); else RC.hide(); RCst = ph; }
  if (ph === "rec") RC.update({ sec: 2700 + (T - tRec) * 1.0, level: Math.min(1, (TL.env.lira[f + 1] || 0) * 1.7) });
  // выжимка: «Расшифровываю…» → карточка по частям
  const b0 = tGo + 0.2, bOk = S("brief") + 0.6;
  vis($("#bs"), out((T - b0) / 0.45), 120);
  $("#avw").style.opacity = (1 - out((T - b0) / 0.45)).toFixed(3);
  if (!window.BX) { $("#bx").innerHTML = DewiarBrief.html(""" + __import__("json").dumps(BRIEF, ensure_ascii=False) + """, ""); window.BX = 1; }
  $("#ldb").style.width = (100 * clamp((T - b0) / (bOk - b0))).toFixed(1) + "%";
  vis($("#ld"), 1 - out((T - bOk) / 0.3), 0);
  const parts = [...$("#bx .dwb").children];
  parts.forEach((c, i) => vis(c, out((T - bOk - 0.2 - i * 0.55) / 0.4), 12));
  const tNote = S("keep") + LN.s6a.dur * 0.3, tRem = S("keep") + LN.s6a.dur * 0.62;
  const bN = $("#bx [data-act=note]"), bR = $("#bx [data-act=remind]");
  if (bN) { bN.classList.add("tap"); bN.style.position = "relative"; tap(bN, tNote); if (T > tNote + 0.4) { bN.textContent = "✓ В заметках — открыть"; bN.className = "done tap"; } }
  if (bR) { bR.classList.add("tap"); bR.style.position = "relative"; tap(bR, tRem); if (T > tRem + 0.4) { bR.textContent = "✓ Напоминания поставлены"; bR.disabled = true; } }
  // «В заметки»: карточка выжимки длиннее экрана — к кнопкам она плавно прокручивается
  const bs = $("#bs").getBoundingClientRect(), bxEl = $("#bx"), over = Math.max(0, bxEl.scrollHeight + bxEl.offsetTop - $("#bs").clientHeight + 26);
  bxEl.style.transform = `translateY(${(-over * ease((T - S("keep") - 0.1) / 1.0)).toFixed(1)}px)`;
  win($("#k1"), tMenu, tStop - 0.6, 16); win($("#k2"), tRec + 1.2, tStop - 0.6, 16);
  win($("#k3"), tStop, bOk, 16); win($("#k4"), bOk + 0.3, E("brief"), 16); win($("#k5"), S("keep") + 0.2, E("keep"), 16);
  // студия: файл перетаскивают в «Диктофон» → расшифровка → поиск «сроки»
  layer("Sl", T, S("file") + 0.1, E("file"));
  [...$("#stu nav").querySelectorAll("span")].forEach(c => c.classList.toggle("on", c.dataset.n === "dict"));
  const f0 = S("file"), fd = LN.s7a.dur, tDrop = f0 + fd * 0.55, tDone = f0 + fd * 0.95;
  const from = [1500, 980], to = ctr($("#dz"));
  const fk = ease((T - f0 - fd * 0.2) / (tDrop - f0 - fd * 0.2));
  const fp = [lerp(from[0], to[0], fk), lerp(from[1], to[1], fk)];
  const fq = $("#fq"); fq.style.opacity = T < f0 + fd * 0.15 ? 0 : 1 - out((T - tDrop) / 0.3); fq.style.transform = `translate(${fp[0] - 110}px, ${fp[1] - 24}px) rotate(${(1 - fk) * -4}deg)`;
  $("#dz").classList.toggle("over", fk > 0.75 && T < tDrop + 0.3);
  cursor([fp[0] + 60, fp[1] + 18], Math.min(out((T - f0 - fd * 0.15) / 0.3), 1 - out((T - tDrop - 0.4) / 0.3)));
  $("#lN").style.display = T > tDrop ? "" : "none";
  const pk = clamp((T - tDrop) / (tDone - tDrop));
  $("#lNs").textContent = pk < 1 ? "21 мин · расшифровываю на этом компьютере" : "21 мин · 1900 слов · только что";
  $("#lNr").innerHTML = pk < 1 ? `<span class="pr"><span class="bar"><i style="width:${(100 * pk).toFixed(1)}%"></i></span>${Math.round(100 * pk)}%</span>` : '<span class="bt">Выжимка</span>';
  const q0 = at("s7b") + 0.6;
  $("#srT").innerHTML = T > q0 ? "<b>" + type("сроки", (T - q0) / 0.8) + "</b>" : "Найти в записях: о чём говорили…";
  ["h1", "h2"].forEach((id, i) => { const k = out((T - q0 - 1.0 - i * 0.4) / 0.4); $("#" + id).style.display = k > 0 ? "block" : "none"; vis($("#" + id), k, 8); });
  // финал
  layer("Ho", T, S("how") + 0.1, S("end"));
  [...$("#how").querySelectorAll(".row")].forEach((c, i) => vis(c, out((T - S("how") - 0.4 - i * 0.45) / 0.4), 12));
"""
