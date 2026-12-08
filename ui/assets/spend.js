/* Траты — общее для студии («Платежи» → «Траты») и телефона («Мой день» → «Деньги»), 1.1.52 (владелец 07.12: «основные
   разделы — красивые иконки, сумма в каждом и процент… одна функция — одно место и одно название на компьютере и телефоне»).
   Категория для показа — как core/money.py show_category (CAFE_WORDS, FOOD_WORDS, CAFE_NOTE: меняете там — меняйте здесь;
   сверяет tests/spend_cats1207_test.py); значок — по категории или по смыслу своей («Такси», «Работа»); цвет — постоянный. */
(function () {
  const ICON = {
    "Продукты": '<path d="M4 9h16l-1.6 9.2a2 2 0 0 1-2 1.8H7.6a2 2 0 0 1-2-1.8z"/><path d="M8.5 9 12 4l3.5 5"/><path d="M9.5 13v3M14.5 13v3"/>',
    "Кафе и рестораны": '<path d="M5 9h11v4a5 5 0 0 1-5 5h-1a5 5 0 0 1-5-5z"/><path d="M16 10.5h1.5a2.2 2.2 0 0 1 0 4.4H16"/><path d="M8.5 3.5c-.6.8.6 1.5 0 2.5M12 3.5c-.6.8.6 1.5 0 2.5"/>',
    "Транспорт": '<path d="M5 16.5V12l2-4.5h10l2 4.5v4.5z"/><path d="M5 16.5V19M19 16.5V19M5 12h14"/><circle cx="8" cy="14.3" r=".6"/><circle cx="16" cy="14.3" r=".6"/>',
    "Дом и связь": '<path d="M4 11 12 4l8 7v9h-5.5v-5.5h-5V20H4z"/>',
    "Здоровье": '<path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/><path d="M8.5 12h2l1-2 2 4 1-2h1"/>',
    "Одежда": '<path d="M8.5 4 4 7l2 4 2-1v10h8V10l2 1 2-4-4.5-3c-.8 1.8-2 2.6-3.5 2.6S9.3 5.8 8.5 4z"/>',
    "Развлечения": '<path d="M4 8.5V6h16v2.5a2 2 0 0 0 0 4V15H4v-2.5a2 2 0 0 0 0-4z"/><path d="M10 6v9" stroke-dasharray="1.6 1.8"/>',
    "Подарки": '<path d="M4.5 10.5h15V20h-15zM3.5 7h17v3.5h-17zM12 7v13"/><path d="M12 7c-1.4-3.6-5.6-3-4.4-.2M12 7c1.4-3.6 5.6-3 4.4-.2"/>',
    "Техника": '<path d="M5 6h14v9.5H5zM3 18.5h18"/>',
    "Учёба": '<path d="M4 5.5h6a2 2 0 0 1 2 2V19a2 2 0 0 0-2-1.5H4zM20 5.5h-6a2 2 0 0 0-2 2V19a2 2 0 0 1 2-1.5h6z"/>',
    "Красота и спорт": '<path d="M6.5 8v8M17.5 8v8M3.5 10v4M20.5 10v4M6.5 12h11"/>',
    "Дети": '<circle cx="12" cy="9" r="4"/><path d="M5.5 20a6.5 6.5 0 0 1 13 0"/><circle cx="8" cy="5.2" r="1.6"/><circle cx="16" cy="5.2" r="1.6"/>',
    "Животные": '<circle cx="7" cy="9" r="1.6"/><circle cx="10.5" cy="6" r="1.6"/><circle cx="14.5" cy="6" r="1.6"/><circle cx="18" cy="9" r="1.6"/><path d="M8 17c0-3 2-5.5 4.5-5.5S17 14 17 17c0 2-2 2.5-4.5 2s-4.5.2-4.5-2z"/>',
    "Работа": '<path d="M4 8h16v11H4zM9 8V5.5h6V8M4 12.5h16"/>',
    "Связь": '<path d="M4.5 9.5a11 11 0 0 1 15 0M7 12.5a7 7 0 0 1 10 0M9.6 15.4a3.2 3.2 0 0 1 4.8 0"/><circle cx="12" cy="18.2" r=".8"/>',
    "Подписки": '<path d="M4 12a8 8 0 0 1 13.7-5.6L20 9M20 4.5V9h-4.5M20 12a8 8 0 0 1-13.7 5.6L4 15M4 19.5V15h4.5"/>',
    "Другое": '<path d="M4 4.5h7.5l8.5 8.5-7 7-9-9z"/><circle cx="8.3" cy="8.8" r="1.1"/>',
};
  const ORDER = ["Продукты", "Кафе и рестораны", "Транспорт", "Дом и связь", "Здоровье", "Одежда", "Развлечения", "Подарки", "Техника", "Учёба",
    "Красота и спорт", "Дети", "Животные", "Другое"];
  // слова для узнавания (не текст интерфейса — поэтому выражениями, а не строками: их не переводят)
  const CAFE_WORDS = /^(кофе|кофейня|столовая|обеды?|ужин|завтрак|питание вне дома|фастфуд|перекус|доставка еды)$/;
  const FOOD_WORDS = /^(еда|питание|пища|продукты и еда|еда и напитки|напитки)$/;
  const CAFE_NOTE = /кофе|кафе|ресторан|столов|обед|ужин|завтрак|перекус|пицц|суши|бургер|шаурм|доставк|бар(?![а-яё])|кофейн|фастфуд|макдон|kfc/i;
  const SYN_CAFE = /^(кафе|рестораны?|общепит)$/, SYN_FOOD = /^(продукты?|продуктовые|продукты питания|еда и продукты)$/;
  function show(cat, note) {
    const c = String(cat || "").replace(/\s+/g, " ").trim(), low = c.toLowerCase().replace(/ё/g, "\u0435");
    if (!c) return "Другое";
    if (SYN_CAFE.test(low) || CAFE_WORDS.test(low)) return "Кафе и рестораны";
    if (SYN_FOOD.test(low)) return "Продукты";
    if (FOOD_WORDS.test(low)) return CAFE_NOTE.test(note || "") ? "Кафе и рестораны" : "Продукты";
    // своя категория («Такси», «Парикмахер», «Сладости») — внутри общей по тем же словам, что и запись (как show_category;
    // слова — в moneyparse.js; в студии категорию для показа присылает ядро — x.cat)
    if (!ORDER.includes(c) && window.DewiarMoney && DewiarMoney.category) { const g = DewiarMoney.category(low, "expense"); if (g && g !== "Другое") return g; }
    return c;
  }
  function key(n) {
    const l = String(n || "").toLowerCase();
    return ICON[n] ? n : /такси|бензин|транспорт|проезд|авто/.test(l) ? "Транспорт" : /работ|офис|бизнес/.test(l) ? "Работа"
      : /подписк|сервис|яндекс|netflix|spotify/.test(l) ? "Подписки" : /связ|интернет|мобил|телефон/.test(l) ? "Связь"
      : /ед[аы]|питан|кофе|столов|обед/.test(l) ? "Кафе и рестораны" : /аптек|лекар|врач/.test(l) ? "Здоровье" : "Другое";
  }
  const icon = (n) => `<svg viewBox="0 0 24 24" aria-hidden="true">${ICON[key(n)]}</svg>`;
  function hue(n) { const i = ORDER.indexOf(n); if (i >= 0) return i % 8 + 1; let h = 0; for (const ch of String(n)) h = (h * 31 + ch.charCodeAt(0)) >>> 0; return h % 8 + 1; }
  // период: день / неделя (пн–вс) / месяц, off — сколько периодов назад (0 — нынешний)
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  function range(per, off) {
    const t = new Date(); t.setHours(12, 0, 0, 0);
    if (per === "day") { const a = new Date(t); a.setDate(a.getDate() + off); return [a, a]; }
    if (per === "week") { const a = new Date(t); a.setDate(a.getDate() - (a.getDay() + 6) % 7 + 7 * off); const b = new Date(a); b.setDate(b.getDate() + 6); return [a, b]; }
    return [new Date(t.getFullYear(), t.getMonth() + off, 1, 12), new Date(t.getFullYear(), t.getMonth() + off + 1, 0, 12)];
  }
  const MG = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"];
  const MN = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"];
  function title(per, off, a, b) {
    if (per === "day") return off === 0 ? "Сегодня" : off === -1 ? "Вчера" : `${a.getDate()} ${MG[a.getMonth()]}`;
    if (per === "week") return off === 0 ? "Эта неделя" : off === -1 ? "Прошлая неделя"
      : `${a.getDate()}${a.getMonth() !== b.getMonth() ? " " + MG[a.getMonth()] : ""} — ${b.getDate()} ${MG[b.getMonth()]}`;
    return MN[a.getMonth()] + (a.getFullYear() !== new Date().getFullYear() ? " " + a.getFullYear() : "");
  }
  // строка под названием периода — точные даты: «понедельник, 7 декабря», «7 — 13 декабря», «1 — 31 декабря»
  const WDN = ["воскресенье", "понедельник", "вторник", "среда", "четверг", "пятница", "суббота"];
  function sub(per, off, a, b) {
    if (per === "day") return off > -2 ? `${WDN[a.getDay()]}, ${a.getDate()} ${MG[a.getMonth()]}` : WDN[a.getDay()];
    return `${a.getDate()}${a.getMonth() !== b.getMonth() ? " " + MG[a.getMonth()] : ""} — ${b.getDate()} ${MG[b.getMonth()]}`;
  }
  const plural = (n, a, b, c) => n % 10 === 1 && n % 100 !== 11 ? a : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 12 || n % 100 > 14) ? b : c;
  // время записи (created — секунды, 1.1.54, владелец 08.12: «может быть время траты?») — « · 14:05» или ""
  const at = (x) => { const s = +(x && x.created) || 0; if (!s) return ""; const d = new Date(s * 1000);
    return d.getFullYear() > 2000 ? ` · ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}` : ""; };
  // новые сверху: день, потом когда записали
  const newest = (a, b) => String(b.date).localeCompare(String(a.date)) || (+b.created || 0) - (+a.created || 0);
  // время в строке дня — только если трату записали в тот же день (проверяющий 1.1.56: «вчера купил кофе», сказанное сегодня в
  // 9:00, иначе стояло бы под «Вчера» с 09:00 — будто время покупки)
  const clock = (x) => { const s = +(x && x.created) || 0; return s && iso(new Date(s * 1000)) === String(x.date || "").slice(0, 10) ? at(x).replace(/^ · /, "") : ""; };
  // траты по дням (владелец 08.12: «много записей… чтобы по дням») — одинаково в студии и на телефоне: ops — новые сверху,
  // amt(x) — сумма в валюте итога -> [{iso, title («Сегодня», «Вчера», «5 декабря»), sub («вторник, 8 декабря» — как под периодом, и так его переводит словарь / «суббота»), sum, items}]
  function days(ops, amt) {
    const by = new Map();
    ops.forEach(x => { const k = String(x.date || "").slice(0, 10); let g = by.get(k); if (!g) by.set(k, g = { iso: k, sum: 0, items: [] }); g.items.push(x); g.sum += amt(x); });
    const t = new Date(); t.setHours(12, 0, 0, 0); const today = iso(t); t.setDate(t.getDate() - 1); const yest = iso(t);
    return [...by.values()].map(g => { const d = new Date(g.iso + "T12:00"), nm = isNaN(d) ? g.iso : `${d.getDate()} ${MG[d.getMonth()]}`, near = g.iso === today || g.iso === yest;
      return Object.assign(g, { title: g.iso === today ? "Сегодня" : g.iso === yest ? "Вчера" : nm, sub: isNaN(d) ? "" : near ? `${WDN[d.getDay()]}, ${nm}` : WDN[d.getDay()] }); });
  }
  // сколько дней показать сразу и сколько добавляет «Ещё» — длинный месяц не строится целиком (там же: «скроллю, аж подтормаживает»)
  const DAYS_PAGE = 7;
  window.DewiarSpend = { ICON, ORDER, show, icon, hue, iso, range, title, sub, plural, at, clock, newest, days, DAYS_PAGE };
})();
