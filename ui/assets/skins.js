/* Темы оформления: id (класс .skin-<id> в skins.css), название, группа, пояснение, tone — облик портрета
   ("mono" — белый край и белые лучи, "ink" — тёмные лучи и белая рамка для светлых тем, "neu" — светлый неоморфизм: без рамки и тени, свет за портретом, "color" — цвет персонажа);
   light — светлая тема (тёмный текст; только виджет — телефон их пока не предлагает), neu — неоморфизм (выпуклые
   формы из одного материала: двойные тени), vivid — «Цветное стекло» (владелец 29.11: «в стекле таком можно даже несколько
   цветных градиентных тем»): яркое небо со звёздами, панели — прозрачное стекло с размытием, белый текст, светлая «Стоп».
   Общие для виджета, студии и телефона. */
window.DEWIAR_SKINS = [
  { id: "brand", name: "Фирменная", group: "Тёмные", sub: "Цвета Dewiar: сиреневый, розовый и голубой" },
  { id: "calm", name: "Сдержанная", group: "Тёмные", sub: "Стекло и мягкий тёмный фон с тёплым отливом" },
  { id: "graphite", name: "Графит", group: "Тёмные", sub: "Почти чёрная, ничего не отвлекает" },
  { id: "neon", name: "Неон", group: "Тёмные", sub: "Как раньше: свечение и цвет персонажа", tone: "color" },
  { id: "glass", name: "Глассморфизм", group: "Светлые", sub: "Полупрозрачное стекло на нежном градиенте", light: true, tone: "ink" },
  { id: "snow", name: "Белоснежная", group: "Светлые", sub: "Чистый белый и мягкие тени, как в Material", light: true, tone: "ink" },
  { id: "neu", name: "Жемчужный", group: "Неоморфизм", sub: "Светлый, выпуклые формы из одного материала", light: true, tone: "neu", neu: true },
  { id: "neusky", name: "Небесный", group: "Неоморфизм", sub: "Светло-голубой, мягкий и прохладный", light: true, tone: "neu", neu: true },
  { id: "neudusk", name: "Небесный вечер", group: "Неоморфизм", sub: "Пара к «Небесному»: дымчатый сине-серый, те же мягкие формы", neu: true },
  { id: "neumint", name: "Мятный", group: "Неоморфизм", sub: "Свежий светло-зелёный, спокойный", light: true, tone: "neu", neu: true },
  { id: "neudark", name: "Графитовый", group: "Неоморфизм", sub: "Тёмный графит, мягкие выпуклые формы", neu: true },
  { id: "neunavy", name: "Ночной", group: "Неоморфизм", sub: "Глубокий синий, формы светятся по краю", neu: true },
  { id: "steel", name: "Сталь", group: "Металл", sub: "Светлый серо-голубой металл" },
  { id: "platinum", name: "Платина", group: "Металл", sub: "Блик света по тёмному металлу" },
  { id: "vision", name: "Вижн", group: "Стекло", sub: "Тёплое серое стекло поверх комнаты, как в очках Apple Vision" },
  { id: "frost", name: "Матовое стекло", group: "Стекло", sub: "Цветные блики сквозь запотевшее стекло" },
  { id: "fog", name: "Туман", group: "Стекло", sub: "Серо-голубая дымка, светлее книзу" },
  { id: "dusk", name: "Сумерки", group: "Стекло", sub: "Мягкие поля синего и персикового, как обои телефона" },
  { id: "skynight", name: "Ночное небо", group: "Цветное стекло", sub: "Сине-сиреневое небо со звёздами, стеклянные панели", vivid: true },
  { id: "skyamethyst", name: "Аметист", group: "Цветное стекло", sub: "Фиолетовый и розовый, как камень на свету", vivid: true },
  { id: "skylagoon", name: "Лагуна", group: "Цветное стекло", sub: "Бирюзовая вода и голубое небо", vivid: true },
  { id: "skyemerald", name: "Изумруд", group: "Цветное стекло", sub: "Глубокий зелёный с морской волной", vivid: true },
  { id: "skysunset", name: "Закат", group: "Цветное стекло", sub: "Оранжевый и малиновый над вечерним морем", vivid: true },
  { id: "skydawn", name: "Рассвет", group: "Цветное стекло", sub: "Персиковый и розовый, мягкое утро", vivid: true },
  { id: "nebula", name: "Туманность", group: "Атмосфера", sub: "Звёзды и далёкие облака газа" },
  { id: "aurora", name: "Сияние", group: "Атмосфера", sub: "Северное сияние над тёмным небом" },
  { id: "ocean", name: "Глубина", group: "Атмосфера", sub: "Свет сверху сквозь толщу воды" },
];
window.DEWIAR_SKIN_IDS = window.DEWIAR_SKINS.map(s => s.id);
// не задана или неизвестна — «Небесный» (стиль по умолчанию с 20.10)
window.dewiarSkin = (id) => window.DEWIAR_SKINS.find(s => s.id === id) || window.DEWIAR_SKINS.find(s => s.id === "neusky") || window.DEWIAR_SKINS[0];
/* «Тема — каждый день новая» (владелец 29.11: «включатель рандомной темы… по умолчанию отключено»; ui.skin_auto, на
   телефоне S.skin_auto): днём (7–22) — любая тема, вечером и ночью — только тёмная (светлая ночью режет глаз). Порядок —
   из номера дня, поэтому на компьютере и телефоне одна и та же тема; два соседних отрезка (день → вечер) не повторяются. */
window.dewiarSkinAuto = (now = new Date()) => {
  const h = now.getHours(), night = h >= 22 || h < 7;
  const day = Math.floor(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()) / 864e5) - (h < 7 ? 1 : 0);   // после полуночи — вечер прошлого дня
  const pick = (slot, isNight) => {
    const pool = window.DEWIAR_SKINS.filter(s => !isNight || !s.light);
    let x = (slot * 2654435761 + 12345) >>> 0; x ^= x >>> 15; x = Math.imul(x, 2246822519) >>> 0; x = (x ^ (x >>> 13)) >>> 0;
    return pool[x % pool.length].id;
  };
  // отрезки по порядку: совпала с предыдущим (уже поправленным) — следующая по списку; шесть отрезков назад хватает
  let slot = day * 2 + (night ? 1 : 0) - 6, isN = night, prev = "";
  for (let k = 0; k <= 6; k++, slot++) {
    const n = k % 2 === 0 ? isN : !isN, pool = window.DEWIAR_SKINS.filter(s => !n || !s.light);
    let id = pick(slot, n);
    if (id === prev) id = pool[(pool.findIndex(s => s.id === id) + 1) % pool.length].id;
    prev = id;
  }
  return prev;
};
// какая тема сейчас: выбранная или (включено «каждый день новая») — сегодняшняя
window.dewiarSkinPick = (id, auto) => window.dewiarSkin(auto ? window.dewiarSkinAuto() : id);
