//@ Телефон и веб-версия, часть 25: карта идущей задачи в кружке персонажа (Лира 2, глубокая дорожка).
//@ Собирается в android/assets/www/app.js (tools/app_join.py) — порядок частей = порядок исполнения; шапка «//@» в app.js не попадает.
/* ---------- Орбита задачи в кружке (владелец 06.12: «на мобильном… пиксельная анимация вместо фото Лиры в кружочке, там
   можно нечто подобное показывать, где это уместно, в том же самом блоке… главное, не поломать ничего»).
   Большая задача идёт на компьютере или в облаке (mind().tasks, приходит синхронизацией; план — todos, core/sync_snap.py),
   а Лира молчит — вместо лица орбита задачи (рисует ui/assets/taskorb.js — тот же файл, что в виджете компьютера).
   Заговорили, слушает, отвечает, «Лира показывает», набор текста, длинный ответ — сразу лицо; задача кончилась или давно
   не обновлялась (компьютер уснул) — лицо. Нажатие на кружок — как всегда: говорить. */
const TKO_FRESH = 60 * 60e3;                       // запись задачи старше часа — компьютер, видно, уснул: не показываем
let tkoOn = false;
function tkoWhen() {                               // уместно: Лира в покое и кружок — её обычный, полноразмерный
  return state === "idle" && !holoP && !document.body.classList.contains("typing") && !document.body.classList.contains("holo-on")
    && !$("#stage").classList.contains("long") && S.taskorb !== false;
}
function tkoShow(on) {
  if (on === tkoOn) return;
  tkoOn = on;
  $("#orbwrap").classList.toggle("tasking", on);
  const box = $("#orbtask"); if (box) box.setAttribute("aria-hidden", on ? "false" : "true");
  if (orb) { orb.paused = on; if (!on && orb._wake) orb._wake(); }      // лицо спрятано — не рисуем его зря
}
function tkoTick() {
  const wrap = $("#orbwrap"); if (!wrap || !window.TaskOrb) return;
  const t = document.hidden ? null : TaskOrb.pick(mind().tasks, TKO_FRESH), show = !!t && tkoWhen();
  if (show) {
    let box = $("#orbtask");
    if (!box) { box = document.createElement("div"); box.id = "orbtask"; wrap.appendChild(box); }
    TaskOrb.paint(box, t, { lite: typeof liteOn === "function" && liteOn() });
    TaskOrb.tick(box);
  }
  tkoShow(show);
  if (show && orb && !orb.paused) orb.paused = true;                        // прокрутка листа будит облик — снова усыпить
}
setInterval(tkoTick, 1000);
