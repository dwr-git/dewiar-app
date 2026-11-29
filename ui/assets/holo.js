/* holo.js — «Лира показывает» (1.0.95; владелец 29.11: «сверхсовременно и круто, и реально полезно»).
   Пока Лира рассказывает, её лицо рассыпается на частицы и собирается в то, о чём речь: Сатурн, ДНК, лису в лесу,
   дождь за окном. Потом образ снова становится лицом. Один и тот же файл — в виджете компьютера (ui/hud.html)
   и в приложении телефона (05-talk.js).

   Без лишнего запроса к модели: образ подбирается по словам вопроса и ответа из готовой библиотеки (465 образов
   Morph, ui/assets/holo/lib.js). Поэтому показ мгновенный, бесплатный и одинаковый у любого «мозга».
   Когда показывать (plan): «покажи / как выглядит X» — X; погода — дождь, снег, солнце по ответу; «почему / как /
   расскажи / что такое» с предметом из библиотеки в вопросе — сам предмет, а если объяснение — ещё и то, о чём
   следующие фразы ответа; сказка и история — сцена к каждой фразе с предметами (лес, лиса, луна…).
   Иначе (команды, болтовня, дела) — ничего: лицо остаётся лицом.

   Не ломать: тяжёлое (движок 120 КБ, библиотека 560 КБ) грузится только когда показывать есть что; холст живёт
   только во время показа и потом отдаёт видеокарту (loseContext); нет WebGL, слабое устройство, «меньше движения»
   в системе — показа нет, всё как раньше. Частиц 18–30 тысяч (на сайте Morph — до 220 тысяч), 30–40 кадров.

   API: Holo.ok(), Holo.ready() → Promise, Holo.plan(вопрос, ответ) → план | null,
        Holo.play(host, faceCanvas, план, {look: portal|glow|ink|graphite, from:{x,y,s}, tint, voice, onOpen, onClose, onEnd}) → {speaking(on), level(v), stop(fast)} */
(function (root) {
  "use strict";
  const ME = (document.currentScript && document.currentScript.src) || "";
  const BASE = ME.replace(/[^/]*(\?.*)?$/, "");            // …/assets/ (компьютер) или …/www/ (телефон)

  /* ---------- можно ли ---------- */
  let okMemo = null;
  function ok() {
    if (okMemo !== null) return okMemo;
    okMemo = false;
    try {
      if (root.matchMedia && root.matchMedia("(prefers-reduced-motion: reduce)").matches) return false;
      const nav = root.navigator || {};
      if (nav.deviceMemory && nav.deviceMemory < 2) return false;
      if (nav.hardwareConcurrency && nav.hardwareConcurrency < 4) return false;
      const c = document.createElement("canvas"), gl = c.getContext("webgl");
      if (!gl) return false;
      const lose = gl.getExtension("WEBGL_lose_context"); if (lose) lose.loseContext();
      okMemo = true;
    } catch (e) { okMemo = false; }
    return okMemo;
  }

  /* ---------- загрузка движка и библиотеки ---------- */
  let readyP = null;
  function script(src) {
    return new Promise((res, rej) => { const s = document.createElement("script"); s.src = src; s.onload = res; s.onerror = rej; document.head.appendChild(s); });
  }
  function ready() {
    if (!readyP) readyP = (root.Morph && root.Morph.Stage ? Promise.resolve() : script(BASE + "holo/morph-core.js"))
      .then(() => root.HOLO_LIB ? 0 : script(BASE + "holo/lib.js")).then(index)
      .catch(e => { readyP = null; throw e; });
    return readyP;
  }

  /* ---------- слова ---------- */
  // Основа слова — как в библиотеке Morph (lib/library.php morph_stem), плюс короткие слова без последней гласной:
  // «лиса/лисы/лису» → «лис», «кота» → «кот», «часы» → «час».
  function stem(w) {
    w = String(w || "").toLowerCase().replace(/ё/g, "е").replace(/[^a-zа-я0-9-]+/g, "");
    if (w.length > 4) {
      w = w.replace(/(иями|ями|ами|иях|ого|его|ому|ему|ыми|ими|ией|ов|ев|ей|ой|ий|ый|ая|яя|ое|ее|ые|ие|ам|ям|ах|ях|ом|ем|ую|юю|es|s)$/, "");
      if (w.length > 4) w = w.replace(/[аяыиеоуюь]$/, "");
    } else if (w.length === 4 && /[а-я]/.test(w)) w = w.replace(/[аяыиеоуюь]$/, "");
    return w;
  }
  // Прилагательное («голубое небо») не должно находить голубя: такое слово совпадает только со словом названия,
  // которое и само прилагательное («белый медведь», «полная луна»).
  const ADJ = /(ый|ий|ой|ая|яя|ое|ее|ые|ие|ого|его|ому|ему|ым|им|ую|юю|ых|их|ыми|ими)$/;
  function toks(s) {
    const out = [], rx = /[a-zA-Zа-яА-ЯёЁ0-9-]+/g; let m;
    while ((m = rx.exec(String(s || "")))) {
      const w = m[0].toLowerCase(), st = stem(w);
      // «-ние / -тие» — почти всегда существительное (землетрясение, растение, движение), не прилагательное
      if (st.length >= 2) out.push({ s: st, at: m.index, adj: w.length >= 5 && /[а-я]/.test(w) && ADJ.test(w) && !/(ни|ти)е$/.test(w) });
    }
    return out;
  }
  // Беглая гласная: «заяц → зайца», «орёл → орла», «лев → льва», «цветок → цветка».
  function variants(st) {
    const v = new Set([st]);
    if (st.length >= 3) {
      v.add(st.replace(/яц$/, "йц")); v.add(st.replace(/[еоа]([кцлнрв])$/, "$1")); v.add(st.replace(/[ео]([кцлнрв])$/, "ь$1"));
    }
    return [...v].filter(x => x.length >= 2);
  }
  // Слова, которые в речи чаще значат другое (земля под ногами, «вопрос», «ключ к разгадке»), — только по прямой
  // просьбе «покажи»: в рассказе и объяснении их не показываем.
  const VAGUE = new Set(["человек", "стрелка", "сигнал", "плюс", "вопрос", "восклицание", "галочка", "крестик", "следы",
    "улыбка", "глаз", "сон", "земля", "карта", "сеть", "письмо", "дорога", "ключ", "лист", "замок", "мир", "кольцо",
    "поток данных", "планета", "звезда", "искры", "спираль", "стол", "стул", "окно", "дверь", "ступени", "лестница",
    "деньги", "телефон", "компьютер", "календарь", "часы", "лампа", "сервер", "мяч", "шарик", "сумка", "кошелёк"]);

  // синонимы-ловушки: «небо» у звёздного неба (а спросили про голубое), «утро» у будильника, «месяц» у луны
  const TAGSTOP = new Set(["неб", "утр", "вечер", "ноч", "ден", "работ", "месяц", "врем", "жизн", "мир", "люд", "человек", "год", "час"].map(x => x));
  /* Понятия без своей фигуры — к близкому образу (владелец 29.11: «образов должно хватать на все случаи жизни»):
     «что такое любовь» — сердце, «как устроена экономика» — монеты, «что такое интернет» — глобус в сети.
     Только для предмета вопроса и для фраз объяснения — не для любого слова в разговоре. */
  const CONCEPT = {
    "любовь": "heart", "влюблен": "heart", "дружба": "heart", "доброта": "heart", "здоровье": "heart", "пульс": "heart", "кровь": "blood",
    "время": "hourglass", "вечность": "infinity", "бесконечность": "infinity", "секунда": "hourglass", "минута": "hourglass",
    "идея": "bulb", "изобретение": "bulb", "мысль": "brain", "память": "brain", "разум": "brain", "интеллект": "brain", "сознание": "brain",
    "успех": "trophy", "победа": "trophy", "чемпион": "trophy", "награда": "medal", "олимпиада": "medal",
    "деньги": "money", "экономика": "coin", "финансы": "coin", "бюджет": "wallet", "инфляция": "coin", "кредит": "card", "ипотека": "house", "банк": "coin",
    "учеба": "book", "знание": "book", "литература": "book", "история": "scroll", "образование": "school", "наука": "atom", "физика": "atom", "химия": "flask",
    "музыка": "note", "песня": "note", "мелодия": "note", "путешествие": "plane", "отпуск": "palm", "туризм": "suitcase", "лето": "sun", "зима": "snowflake",
    "праздник": "fireworks", "рождение": "cake", "новый": "", "семья": "house", "дом": "house", "уют": "house",
    "сон": "moon", "мечта": "star", "звезда": "star", "надежда": "star", "удача": "clover", "счастье": "rainbow", "радость": "rainbow",
    "электричество": "lightning", "энергия": "lightning", "ток": "lightning", "напряжение": "lightning", "свет": "bulb",
    "интернет": "internet", "сеть": "internet", "связь": "signal_wave", "wifi": "wifi", "вай-фай": "wifi", "сигнал": "signal_wave", "данные": "data_stream",
    "искусственный": "chip", "нейросеть": "neuron", "алгоритм": "chip", "программа": "computer", "компьютер": "computer", "процессор": "chip",
    "двигатель": "engine", "мотор": "engine", "механизм": "gear", "технология": "gear",
    "кислород": "molecule", "молекула": "molecule", "вода": "drop", "водород": "molecule", "углекислый": "molecule", "клетка": "cell", "бактерия": "bacteria", "микроб": "bacteria",
    "легкие": "lungs", "дыхание": "lungs", "дышать": "lungs", "зуб": "tooth", "зубы": "tooth", "иммунитет": "cell",
    "землетрясение": "volcano", "ураган": "hurricane", "тайфун": "hurricane", "цунами": "wave", "огонь": "fire", "пожар": "fire", "мороз": "snowflake", "жара": "sun",
    "солнечная": "solar_system", "планеты": "solar_system", "юпитер": "jupiter", "венера": "venus", "меркурий": "mercury", "нептун": "neptune", "уран": "neptune",
    "спорт": "ball", "футбол": "ball", "фитнес": "dumbbell", "лекарство": "pill", "болезнь": "thermometer", "прививка": "syringe", "врач": "doctor",
    "работа": "", "ноутбук": "laptop", "лаптоп": "laptop",
    "глаз": "eye", "зрение": "eye", "листья": "autumntree", "осень": "autumntree", "листопад": "autumntree", "байкал": "lake", "зевать": "zzz", "зеваем": "zzz", "усталость": "zzz",
    "фотосинтез": "leaf", "растение": "seed", "семя": "seed",
  };
  let IDX = null, BYID = {}, CON = null;
  function index() {
    if (IDX) return;
    IDX = [];
    for (const a of root.HOLO_LIB || []) {
      if (BYID[a.id]) continue;
      BYID[a.id] = a;
      const names = [a.name].concat(a.en ? [a.en] : []).map(n => toks(n).map(t => ({ v: variants(t.s), adj: t.adj }))).filter(n => n.length);
      const tl = Array.isArray(a.tags) ? a.tags : String(a.tags || "").split(/[\s,]+/);
      const tags = tl.filter(t => t && !/\s/.test(t)).map(stem).filter(t => t.length >= 3 && !TAGSTOP.has(t));
      IDX.push({ a, names, tags, vague: VAGUE.has(String(a.name).toLowerCase()) });
    }
    CON = {};
    for (const w in CONCEPT) { const id = CONCEPT[w]; if (id) CON[stem(w)] = id; }
    IDX.sort((x, y) => Math.max(...y.names.map(n => n.length)) - Math.max(...x.names.map(n => n.length)));   // «планета Земля» раньше «земли»
  }
  // Предметы в тексте по порядку появления. withTags — синонимы тоже («океан» → море); vague — и расплывчатые слова.
  function find(text, opt) {
    opt = opt || {};
    const T = toks(text), used = new Set(), out = [];
    for (const e of IDX) {
      if (e.vague && !opt.vague) continue;
      let hit = -1;
      for (const n of e.names) {
        for (let i = 0; i <= T.length - n.length && hit < 0; i++) {
          let all = true;
          for (let k = 0; k < n.length; k++) {
            const t = T[i + k];
            if (used.has(i + k) || !n[k].v.includes(t.s) || (t.adj && !n[k].adj)) { all = false; break; }
          }
          if (all) { hit = i; for (let k = 0; k < n.length; k++) used.add(i + k); }
        }
        if (hit >= 0) break;
      }
      if (hit < 0 && opt.tags) for (let i = 0; i < T.length && hit < 0; i++) if (!used.has(i) && !T[i].adj && e.tags.includes(T[i].s)) { hit = i; used.add(i); }
      if (hit >= 0 && !out.some(o => o.a.id === e.a.id)) out.push({ a: e.a, at: T[hit].at });
    }
    if (opt.concepts) T.forEach((t, i) => {                 // понятие → близкий образ, если самого предмета не нашли
      const id = !used.has(i) && !t.adj && CON[t.s];
      if (id && BYID[id] && !out.some(o => o.a.id === id)) { out.push({ a: BYID[id], at: t.at }); used.add(i); }
    });
    return out.sort((x, y) => x.at - y.at);
  }

  /* ---------- когда и что показывать ---------- */
  // «Нарисуй» не берём: это просьба сделать картинку (инструмент картинок), а «покажи, что на диске» — команда.
  // Прямая просьба — «покажи мне кита», «как выглядит кит»; кириллица и \b не дружат — границы слов вручную.
  const B = "(?:^|[^а-яёa-z])";
  const RX = {
    show: new RegExp("^(?:\\S+,\\s*)?(?:покажи|покажите)(?:\\s+мне)?\\s+(?!что|где|как\\s+(?:работ|настро|сдел))|" + B + "как\\s+выгляд|^show me\\b|what does .* look", "i"),
    weather: new RegExp(B + "(?:погод|прогноз)|^(?:\\S+,\\s*)?(?:будет ли|пойд[её]т ли|идёт ли|идет ли)|weather|forecast", "i"),
    command: new RegExp(B + "(?:напомни|поставь|запиши|добавь|включи|выключи|отправь|позвони|напиши|открой|найди|сохрани|переведи|удали|создай|сделай|remind|set|play|send|call|open)", "i"),
    story: new RegExp(B + "(?:сказк|истори|рассказ(?!ывай))|\\bstor(?:y|ies)\\b|fairy|\\btale\\b", "i"),
    // «расскажи утро» — сводка дня, а не рассказ о предмете: «расскажи» — только «о / про / как / почему»
    explain: /^(почему|отчего|зачем|как |объясни|объясните|(?:расскажи|расскажите)\s+(?:о|об|обо|про|как|почему|что|зачем)\s|что такое|что за|кто такой|кто такая|why|how|explain|tell me)/i,
    mine: new RegExp(B + "(?:я|мне|меня|мной|мой|моя|моё|мое|мои|моих|моим|ты|тебя|тебе|твой|твоя|твои|мы|нам|нас|наш|наша|наши|вы|вас|вам|ваш)(?![а-яё])", "i"),
    ask: /^(что|кто|где|когда|сколько|какой|какая|какое|какие|чем|откуда|куда|опиши|what|who|where|when|which)(?![а-яё])/i,
  };
  // Погода — небольшие сцены, а не одиночный предмет: одно облако без неба читается как пятно.
  const W = (id, x, y, size) => ({ id, x, y, size });
  const WEATHER = [
    [/гроз|thunder|storm/i, [W("stormcloud", 0, .55, 1.25), W("lightning", .1, -.25, .9), W("rain", 0, 0, .8)]],
    [/снег|метел|snow/i, [W("cloud", -.2, .55, 1.1), W("snowfall", 0, 0, .9), W("snowflake", .7, -.3, 1)]],
    [/дожд|ливн|ливен|морос|rain|shower/i, [W("stormcloud", 0, .55, 1.15), W("rain", 0, 0, .85)]],
    [/туман|fog|mist/i, [W("fog", 0, 0, 1), W("sun", .55, .45, .55)]],
    [/облачн|пасмурн|туч|cloud|overcast/i, [W("sun", .55, .5, .75), W("cloud", -.35, .1, 1.25), W("cloud", .55, -.2, .85)]],
    [/ясн|солнечн|солнц|clear|sunny/i, [W("sun", 0, 0, 1.3)]]];
  const ENV = [[/\bлес|лесу|лесн|чащ|forest|wood/i, "forest", false], [/\bмор[еяю]|океан|\bsea\b|ocean/i, "sea", true], [/рек[аиуе]\b|river/i, "river", true],
    [/пустын|desert/i, "desert", true], [/ночь|ночью|ночн|звёзд|звезд|космос|night|space|stars/i, "stars", true],
    [/зим[аыуе]|сугроб|снежн|winter/i, "snowfield", true]];

  function sentences(t) {
    const out = [], rx = /[^.!?…\n]+[.!?…]*/g; let m;
    while ((m = rx.exec(t))) if (m[0].trim().length > 2) out.push({ s: m[0], at: m.index });
    return out;
  }
  // Сцена из предметов: окружение (лес, море, звёзды) + до трёх предметов в ряд.
  function scene(items, envId, at, text) {
    const only = items.length && items.every(o => o.a.env) && !envId ? items[0].a : null;   // «почему море солёное» — само море
    if (only) return { at, one: only.id, els: [], text: text || "", title: only.name };
    items = items.filter(o => !o.a.env).slice(0, 3);
    const env = envId && BYID[envId] ? BYID[envId] : null;
    if (!items.length && !env) return null;
    const els = [], X = [[0], [-0.95, 0.95], [-1.35, 0, 1.35]][Math.max(0, items.length - 1)] || [0];
    if (env) els.push({ id: env.id, env: !!env.env, x: env.env ? 0 : -1.6, size: env.env ? 1 : 0.9 });
    const ground = !env && items.some(o => (o.a.anchor || "bottom") === "bottom") && items.length > 1;
    if (ground) els.push({ id: "ground", env: true, x: 0, size: 1 });
    items.forEach((o, i) => els.push({ id: o.a.id, x: X[i], size: Math.max(0.55, Math.min(1.35, o.a.size || 1)) / (o.a.size || 1) * (items.length > 2 ? 0.85 : 1) }));
    const one = !env && items.length === 1;
    return { at, one: one ? items[0].a.id : "", els, text: text || "", title: one ? items[0].a.name : "" };
  }

  function plan(q, a) {
    if (!IDX) return null;
    q = String(q || "").trim(); a = String(a || "").trim();
    if (!q || !a || a.length < 12) return null;
    const scenes = []; let kind = "ask";
    const qs = q.replace(/^(лира|лир|уго|патрик|ева|эва|джарвис)[,\s]+/i, "");
    if (RX.show.test(qs)) {
      const f = find(q, { tags: true, vague: true });
      if (f.length) scenes.push(scene(f, "", 0));
    } else if (RX.weather.test(qs) && !RX.command.test(qs) && !RX.story.test(qs)) {
      kind = "weather";
      const hits = [];                                     // «облачно, к вечеру дождь» — сначала облако, потом дождь
      for (const [rx, els] of WEATHER) { const m = rx.exec(a.slice(0, 320)); if (m && els.every(e => BYID[e.id])) hits.push({ at: m.index, els }); }
      hits.sort((x, y) => x.at - y.at).slice(0, 2).forEach((h, k) => scenes.push({ at: k ? h.at : 0, one: "", els: h.els.map(e => Object.assign({ env: !!BYID[e.id].env }, e)), text: "", title: "", sky: true }));
    } else if (RX.story.test(qs)) {
      kind = "story"; let env = "";
      for (const s of sentences(a).slice(0, 40)) {
        const e = ENV.find(([rx]) => rx.test(s.s)); if (e) env = e[1];
        const f = find(s.s).filter(o => o.a.id !== env);
        if (f.length) { const sc = scene(f, env, s.at, s.s); if (sc) scenes.push(sc); }
        if (scenes.length >= 10) break;
      }
    } else {
      // вопрос «о предмете», а не команда и не счёт («сколько стоят 3 кг яблок по 120» — не повод показывать яблоко)
      if (RX.command.test(qs) || (!RX.explain.test(qs) && !(RX.ask.test(qs) && !/\d/.test(qs)))) return null;
      // о чём спрашивают — показываем, даже если слово в рассказе было бы расплывчатым («как устроен глаз»)
      if (RX.mine.test(qs)) return null;            // «что я ел», «где у меня песни», «что ты умеешь» — о своём, не о мире
      // синонимы («гроза» → грозовая туча) — только в самом предмете вопроса: первые слова после «что такое / почему / как»;
      // дальше по фразе они чаще значат другое («отчёт о работе за месяц» — не шестерёнка и не луна)
      const subj = qs.replace(/^(почему|отчего|зачем|как|объясни\S*|расскажи\S*\s+(?:о|об|обо|про)|что такое|что за|кто так\S+|где|когда|сколько|какой|какая|какое|какие|что|кто|чем)[,\s]+/i, "")
        .replace(/^(?:бывает|бывают|устроен\S*|работает|работают|живут|живёт|растёт|растут|появляется|образуются)\s+/i, "").split(/\s+/).slice(0, 3).join(" ");
      const f = find(qs), seen0 = new Set(f.map(o => o.a.id));
      for (const o of find(subj, { tags: true, concepts: true })) if (!seen0.has(o.a.id)) f.push(o);
      const why = RX.explain.test(qs);
      if (!f.length && !why) return null;
      if (f.length) scenes.push(scene(f.slice(0, 2), "", 0));
      if (why) {                       // объяснение: к фразам ответа — то, о чём они (фотосинтез: дерево, солнце…)
        const seen = new Set(f.map(o => o.a.id));
        for (const s of sentences(a).slice(f.length ? 1 : 0, 24)) {
          const g = find(s.s).filter(o => !seen.has(o.a.id));
          if (!g.length) continue;
          g.forEach(o => seen.add(o.a.id));
          const sc = scene(g.slice(0, 2), "", scenes.length ? s.at : 0, s.s); if (sc) scenes.push(sc);
          if (scenes.length >= 5) break;
        }
      }
    }
    const list = scenes.filter(Boolean);
    if (!list.length) return null;
    const pl = { scenes: list, chars: a.length, kind };
    pl.mood = moodOf(pl);
    return pl;
  }

  /* ---------- сцена → описание для движка (как films в Morph, morph-client.js sceneSpec) ---------- */
  function spec(sc) {
    if (sc.one) return BYID[sc.one] ? BYID[sc.one].shape : null;
    const groups = [];
    for (const el of sc.els) {
      const a = BYID[el.id]; if (!a || !a.shape) continue;
      if (a.env) { groups.push({ shape: a.shape, pos: el.y != null ? [el.x || 0, el.y, 0] : a.pos || [0, 0, 0], size: (a.size || 2) * (el.size || 1), anchor: "center", env: true }); continue; }
      const move = a.move ? Object.assign({}, a.move) : null;
      groups.push({ shape: a.shape, pos: [el.x || 0, el.y != null ? el.y : a.y != null ? a.y : 0, 0], size: (a.size || 1) * (el.size || 1),
        rot: [0, sc.sky ? 0 : el.x > 0.5 ? 200 : el.x < -0.5 ? -20 : 0, 0], anchor: sc.sky ? "center" : a.anchor || "bottom", move });
    }
    return groups.length ? { groups } : null;
  }

  /* ---------- показ ---------- */
  const RATE = 14.5;                 // знаков в секунду: так говорит голос Лиры (и так читают ответ без голоса)
  const MIN_SCENE = 3.6, HOLD = 3.5, BACK = 2.4;
  /* Вид. Движок рисует светом по чёрному (точки складываются) — как на сайте Morph, где под холстом лежит ночной
     градиент, а холст накладывается на него «экраном» (screen): чёрное исчезает, свет остаётся.
     portal (основной, владелец 29.11: «впечатляющее, очень красивое») — портрет раскрывается в круглое окно-портал
       с тем же ночным градиентом и стеклянным бликом; одинаково красиво на светлой и тёмной теме;
     glow — без окна, прямо по тёмному виджету; ink / graphite — «негатив» с умножением: частицы-чернила (цветные
       или графит) прямо по светлому фону. */
  const LOOKS = { portal: 1, pearl: 0.55, glow: 0.95, ink: 0.5, graphite: 0.42 };
  /* Небо в шаре (владелец 29.11: «набор из 20 цветовых комбинаций… жёлтые, зелёные, разные оттенки, чтобы не
     надоедало… темноватый — очень красиво»): 20 тёмных сочетаний по всему цветовому кругу и «Небо 1» (чёрные с кромкой пробовали — «грязно», убраны). Каждое: три свечения (слева
     внизу, справа вверху, в центре) и основа из трёх тонов — не почти чёрная, а глубокая, как «Небо 1» (владелец 29.11: «чтобы не слишком тёмные»). Тема ответа выбирает из подходящих ей, остальное —
     из всех; случайно и без повтора подряд. */
  const SKIES = {
    indigo:   ["rgba(120,119,198,.52)", "rgba(255,119,198,.34)", "rgba(120,219,255,.27)", "#161631", "#2b2b5f", "#314a8b"],
    emerald:  ["rgba(30,200,120,.47)", "rgba(160,255,190,.20)", "rgba(20,120,110,.45)", "#0e3a25", "#1a7051", "#24988a"],
    amber:    ["rgba(255,170,40,.47)", "rgba(255,110,60,.29)", "rgba(255,220,120,.20)", "#3a220e", "#70451a", "#8e4b2f"],
    teal:     ["rgba(20,200,200,.47)", "rgba(80,140,255,.27)", "rgba(120,255,230,.18)", "#0e343a", "#1a6770", "#246499"],
    purple:   ["rgba(170,80,255,.52)", "rgba(255,90,200,.31)", "rgba(110,90,255,.27)", "#200e3a", "#421a70", "#452d90"],
    sunset:   ["rgba(255,120,60,.47)", "rgba(200,70,160,.40)", "rgba(255,200,110,.20)", "#371610", "#662447", "#5a308d"],
    aurora:   ["rgba(60,255,150,.38)", "rgba(150,90,255,.40)", "rgba(40,200,220,.22)", "#0e293a", "#1a5370", "#40308d"],
    ocean:    ["rgba(18,140,205,.52)", "rgba(36,224,210,.27)", "rgba(58,98,255,.34)", "#0e223a", "#1a4a70", "#246c99"],
    lavender: ["rgba(190,160,255,.47)", "rgba(255,190,230,.27)", "rgba(150,180,255,.27)", "#1a1631", "#332b5f", "#374386"],
    malachite:["rgba(20,170,140,.49)", "rgba(120,230,90,.22)", "rgba(10,110,90,.45)", "#0e3a2f", "#1a7060", "#269784"],
    copper:   ["rgba(220,110,60,.47)", "rgba(255,170,110,.25)", "rgba(150,60,40,.40)", "#371a10", "#6b301f", "#82433a"],
    sapphire: ["rgba(40,110,255,.52)", "rgba(110,190,255,.29)", "rgba(80,60,220,.34)", "#0e173a", "#1a3270", "#243499"],
    cherry:   ["rgba(230,40,90,.47)", "rgba(255,120,150,.25)", "rgba(140,30,120,.38)", "#3a0e1c", "#701a3b", "#902d87"],
    lime:     ["rgba(190,240,60,.36)", "rgba(80,220,120,.25)", "rgba(240,230,90,.18)", "#2d3a0e", "#51701a", "#3f823a"],
    peach:    ["rgba(255,160,130,.43)", "rgba(180,120,255,.34)", "rgba(255,210,170,.18)", "#31161a", "#5f2b51", "#4e3a82"],
    mint:     ["rgba(110,255,200,.34)", "rgba(80,190,255,.27)", "rgba(180,255,220,.16)", "#0e3a30", "#1a705c", "#246d98"],
    royal:    ["rgba(60,90,255,.49)", "rgba(255,200,80,.29)", "rgba(120,140,255,.25)", "#0e123a", "#1a2c70", "#3a308c"],
    fuchsia:  ["rgba(255,60,200,.45)", "rgba(40,220,220,.29)", "rgba(170,80,255,.25)", "#390e36", "#6b1a70", "#285894"],
    pine:     ["rgba(80,160,80,.40)", "rgba(240,200,90,.27)", "rgba(40,110,90,.36)", "#163116", "#2b5f2b", "#3a826e"],
    silver:   ["rgba(170,190,220,.38)", "rgba(120,140,200,.27)", "rgba(220,230,255,.16)", "#161d31", "#2b395f", "#3a5182"],
    // «Небо 1» (владелец 29.11: «вот этот особенно нравится, обязательно чтобы был») — главное небо погоды
    skyblue:  ["rgba(108,170,255,.5)", "rgba(255,198,150,.26)", "rgba(172,212,255,.3)", "#0e1c3a", "#1f3a6c", "#2c5692"],
  };
  const MOODS = {
    cosmos: ["indigo", "purple", "sapphire", "aurora", "royal", "fuchsia", "silver"],     // планеты, звёзды, наука
    ocean: ["ocean", "teal", "sapphire", "mint", "malachite"],                            // море и его жители
    sky: ["skyblue", "sapphire", "skyblue", "royal", "sunset", "skyblue", "lavender"],    // погода: «Небо 1» — чаще всех
    forest: ["emerald", "malachite", "pine", "lime", "aurora", "mint"],                   // природа
    dusk: ["sunset", "peach", "lavender", "purple", "amber", "cherry", "fuchsia"],        // сказки
    night: Object.keys(SKIES),                                                            // всё остальное — любое из двадцати
  };
  const MOOD_KEYS = ["g1", "g2", "g3", "b1", "b2", "b3"];
  let lastSky = "";
  function sky(mood) {                     // случайное небо из подходящих теме, не то же, что в прошлый раз
    const list = MOODS[mood] || MOODS.night;
    let k = Math.floor(Math.random() * list.length);
    if (list.length > 1 && list[k] === lastSky) k = (k + 1) % list.length;
    lastSky = list[k];
    return SKIES[list[k]];
  }
  const SEA = /^(sea|river|lake|waterfall|wave|whale|dolphin|shark|fish|jellyfish|octopus|crab|turtle|seahorse|starfish|seal|squid|coral|seaweed|shell|lobster|eel|swordfish|clownfish|pufferfish|angelfish|submarine|ship|boat|sailboat|anchor|island|iceberg|diver|mermaid)/;
  function moodOf(pl) {
    const ids = pl.scenes.flatMap(s => s.one ? [s.one] : s.els.map(e => e.id)), a = BYID[ids.find(id => BYID[id] && !BYID[id].env) || ids[0]] || {};
    if (pl.kind === "weather") return "sky";
    if (ids.some(id => SEA.test(id))) return "ocean";
    if (pl.kind === "story") return "dusk";
    if (a.cat === "космос" || a.cat === "наука" || ids.includes("stars")) return "cosmos";
    if (a.cat === "природа" || ids.includes("forest")) return "forest";
    return "night";
  }
  let css = false;
  function style() {
    if (css) return; css = true;
    const st = document.createElement("style");
    // смешивание — у самой области (отдельный слой поверх виджета), а не у холста внутри: иначе холст смешивается
    // с пустой областью и на светлом фоне выходит белый прямоугольник
    st.textContent =
      ".holo-host{position:absolute;pointer-events:none;z-index:3;overflow:hidden;opacity:0;" +
        "transition:opacity .55s ease,transform .95s cubic-bezier(.18,.86,.2,1)}" +
      ".holo-host.on{opacity:1;transform:none!important}" +
      ".holo-host.l-glow{mix-blend-mode:screen}.holo-host.l-ink,.holo-host.l-graphite{mix-blend-mode:multiply}" +
      ".holo-stage{position:absolute;inset:0;width:100%;height:100%;display:block}" +
      ".holo-stage.l-ink{filter:invert(1) hue-rotate(180deg) saturate(1.25)}" +
      ".holo-stage.l-graphite{filter:invert(1) grayscale(1) contrast(1.15)}" +
      // портал: ночное небо Morph, оттенок персонажа (--holo-tint), блик стекла и мягкая тень, как у предмета на столе
      ".holo-host.l-portal{border-radius:50%;isolation:isolate;" +
        "background:radial-gradient(circle at 24% 78%,var(--g1),transparent 52%)," +
        "radial-gradient(circle at 80% 22%,var(--g2),transparent 55%)," +
        "radial-gradient(circle at 42% 40%,var(--g3),transparent 52%)," +
        "linear-gradient(140deg,var(--b1) 0%,var(--b2) 52%,var(--b3) 100%);" +
        "box-shadow:0 26px 60px -26px rgba(14,18,48,.7),0 0 0 1px rgba(255,255,255,.07) inset}" +
      ".holo-host.l-portal .holo-stage{mix-blend-mode:screen;border-radius:50%}" +
      // жемчужный (светлый) шар: молочное стекло с лёгким оттенком персонажа, частицы внутри — цветными чернилами
      ".holo-host.l-pearl{border-radius:50%;isolation:isolate;" +
        "background:radial-gradient(circle at 30% 24%,#ffffff 0%,rgba(255,255,255,0) 46%)," +
        "radial-gradient(circle at 78% 80%,color-mix(in srgb,var(--holo-tint,#9bd4ff) 26%,transparent),transparent 58%)," +
        "radial-gradient(circle at 18% 82%,rgba(214,200,255,.5),transparent 55%)," +
        "linear-gradient(150deg,#fbfcff 0%,#eef2fa 55%,#e3e9f6 100%);" +
        "box-shadow:0 24px 50px -24px rgba(30,40,90,.38),inset 0 0 0 1px rgba(255,255,255,.9),inset 0 -14px 30px -14px rgba(40,60,120,.18)}" +
      ".holo-host.l-pearl .holo-stage{mix-blend-mode:multiply;border-radius:50%;filter:invert(1) hue-rotate(180deg) saturate(1.35) contrast(1.05)}" +
      ".holo-host.l-pearl::after{content:'';position:absolute;inset:0;border-radius:50%;pointer-events:none;" +
        "background:radial-gradient(ellipse 40% 26% at 33% 15%,rgba(255,255,255,.75),transparent 70%)}" +
      ".holo-host.l-portal::after{content:'';position:absolute;inset:0;border-radius:50%;pointer-events:none;" +
        "background:radial-gradient(ellipse 46% 30% at 32% 16%,rgba(255,255,255,.17),transparent 70%)," +
        "radial-gradient(circle at 50% 50%,transparent 64%,rgba(4,6,20,.5) 100%);" +
        "box-shadow:inset 0 1px 1px rgba(255,255,255,.18),inset 0 -10px 30px -12px color-mix(in srgb,var(--holo-tint,#9bd4ff) 55%,transparent)}";
    document.head.appendChild(st);
  }
  function play(host, face, pl, opt) {
    opt = opt || {};
    style();
    const look = LOOKS[opt.look] ? opt.look : "portal";
    const M = root.Morph, cv = document.createElement("canvas");
    cv.className = "holo-stage l-" + look;
    host.classList.add("holo-host", "l-" + look);
    if (opt.tint) host.style.setProperty("--holo-tint", opt.tint);
    host.dataset.mood = opt.mood || pl.mood || "night";
    sky(host.dataset.mood).forEach((v, i) => host.style.setProperty("--" + MOOD_KEYS[i], v));
    // портал вырастает из портрета: сначала он там, где лицо, и того же размера
    if (opt.from) host.style.transform = "translate(" + Math.round(opt.from.x) + "px," + Math.round(opt.from.y) + "px) scale(" + opt.from.s.toFixed(3) + ")";
    cv.setAttribute("aria-hidden", "true");
    host.appendChild(cv);
    const small = Math.min(host.clientWidth, host.clientHeight) < 180, phone = /Android|iPhone|iPad/i.test(navigator.userAgent || "");
    let stage;
    try {
      stage = new M.Stage(cv, { count: small ? 26000 : phone ? 48000 : 80000, fps: phone ? 30 : 45, glow: LOOKS[look], autoRotate: 0.55,
        interactive: false, touch: false, zoom: false, bg: [0, 0, 0] });
    } catch (e) { cv.remove(); if (opt.onEnd) opt.onEnd(); return null; }
    let faceSpec = null, i = -1, last = 0, t0 = performance.now(), spoke = 0, endAt = 0, dead = false, backAt = 0, timer = 0;
    const voice = !!opt.voice;         // ответ будет озвучен: фразы ведём по голосу, а не по часам (голос начинается чуть позже текста)
    const now = () => performance.now() / 1000;
    const show = (s, tr) => { const sp = spec(s); if (!sp) return; stage.camera(s.one ? null : s.sky ? { yaw: 0, pitch: 0.06, zoom: 1.2, spin: 0.02 } : { yaw: 0.22, pitch: 0.16, zoom: 1.22, spin: 0.03 }); if (s.one) stage.setZoom(1.14); stage.show(sp, { transition: tr }); last = now(); };
    const fin = (fast) => {
      if (dead) return; dead = true; clearInterval(timer);
      host.classList.remove("on");                   // портал сворачивается обратно в портрет
      if (opt.onClose) try { opt.onClose(); } catch (e) {}
      setTimeout(() => {
        try { const gl = stage.gl, lose = gl && gl.getExtension("WEBGL_lose_context"); stage.destroy(); if (lose) lose.loseContext(); } catch (e) {}
        cv.remove(); if (opt.onEnd) opt.onEnd();
      }, fast ? 380 : 900);
    };
    // лицо → частицы: снимок портрета, частицы встают на его место, потом разлетаются в образ
    const start = (fs) => {
      faceSpec = fs;
      if (fs) stage.show(fs, { sec: 0.05 });
      // портрет прячем только теперь, когда его частицы готовы: без «пустого» мига между лицом и окном
      requestAnimationFrame(() => requestAnimationFrame(() => { host.classList.add("on"); if (opt.onOpen) try { opt.onOpen(); } catch (e) {} }));
      // лицо из частиц держим, пока окно раскрывается (≈1 с), — потом оно взрывается образом
      setTimeout(() => { if (!dead) { i = 0; show(pl.scenes[0], fs ? "burst" : "rise"); } }, fs ? 1250 : 200);
      timer = setInterval(tick, 200);
    };
    function tick() {
      if (dead || i < 0) return;
      const t = now(), speaking = spoke > 0 && !endAt;
      if (backAt) { if (t >= backAt) fin(); return; }
      const waitVoice = voice && !spoke && performance.now() - t0 < 6000;
      const pos = speaking ? (performance.now() - spoke) / 1000 * RATE : waitVoice ? 0 : (performance.now() - t0) / 1000 * RATE;
      const nx = pl.scenes[i + 1];
      if (nx && t - last >= MIN_SCENE && (nx.at <= pos || (endAt && t >= endAt - 0.1))) { i++; show(nx, ["soft", "swirl", "sweep"][i % 3]); return; }
      const over = endAt ? t >= endAt && !nx : !spoke && !waitVoice && pos > pl.chars + RATE * 4 && !nx;
      if (over && t - last >= MIN_SCENE) {
        if (faceSpec) { stage.camera(null); stage.setZoom(1); stage.show(faceSpec, { transition: "soft" }); backAt = t + BACK; } else fin();
      }
    }
    const shot = face && face.width > 8 ? (() => { try { return face.toDataURL("image/png"); } catch (e) { return ""; } })() : "";
    if (shot) M.fromImage(shot, { holo: false, max: 220, sharpen: 0.3, title: "" }).then(start, () => start(null)); else start(null);
    return {
      speaking(on) {
        if (dead) return;
        if (on && !spoke) spoke = performance.now();
        if (!on && spoke && !endAt) endAt = now() + HOLD;
      },
      level(v) { if (!dead) stage.setLevel(Math.min(1, (+v || 0) * 0.9)); },
      stop(fast) { fin(fast !== false); },
      get alive() { return !dead; },
    };
  }

  root.Holo = { ok, ready, plan, play, SKIES, MOODS, _index: index, _find: (t, o) => (IDX ? find(t, o) : []), _stem: stem };
})(window);
