/* scene.js — «Образы» (30.11; владелец: «людям нравится визуализация в Лире… важно её не испортить»; люди: «выводить бы на
   весь экран, как скринсейвер, когда музыка играет — для релакса»). Тот же движок частиц, что «Лира показывает»
   (holo.js: Morph.Stage и библиотека образов), но не к ответу, а сам по себе — четыре спокойных сценария:

     music — «Музыка»: частицы дышат в такт тому, что играет (спектр из ядра — mm_vis, как эквалайзер виджета), образы
             меняются сами, на сильной доле — разлётом; тишина — медленно и без пульса;
     calm  — «Покой»: космос, море, лес — один образ за другим, мягко;
     breath — «Дыхание»: луна растёт на вдохе и тает на выдохе (4 с вдох, 6 с выдох — шесть вдохов в минуту);
     guess — «Угадайка»: образ проступает из тумана медленно; «Ответ» — название, «Дальше» — следующий;
     dream — «Сны» (владелец 30.11, 22:22: «что-то случайное или не случайное, всегда разное, не повторяющееся, удивительные
             комбинации… чтобы прямо удивляло»): каждые ~13 с — новая картина из библиотеки: встреча двух образов, образ
             в своём мире (море, звёзды, северное сияние, снег), стайка, превращение по цепочке (гусеница → кокон → бабочка);
             небо, ракурс и переход — каждый раз другие, недавние образы не повторяются;
     radar — «Радар»: самое сильное из «Радара» за последние дни — образ по смыслу новости, заголовок и источник; между
             новостями — растущая тема надписью из частиц; нажали — статья в браузере («Читать»).

   Один файл — для вкладки блокнота у виджета (ui/padscene.js) и для окна во весь экран (ui/scene.html).
   Не ломать: нет WebGL / «меньше движения» в системе / слабое устройство (Holo.ok) — сцена не запускается, вместо неё
   строка «здесь не получится». Холст живёт, только пока сцену видно (stop() отдаёт видеокарту).

   API: Scene.ok(), Scene.ready() → Promise, Scene.start(host, {mode, full, onState, onOpen(url)}) → {mode(m), next(), reveal(),
        read(), stop(), alive, playing, revealed, state} */
(function (root) {
  "use strict";
  const MODES = ["music", "radar", "dream", "calm", "breath", "guess", "mine"];
  const LABEL = { music: "Музыка", dream: "Сны", radar: "Радар", calm: "Покой", breath: "Дыхание", guess: "Угадайка", mine: "Своя картинка" };
  // список сценариев (владелец 30.11, 22:36: «выпадающим списком… выше Музыка, Радар, а сомнительное — ниже… мило и красиво»)
  const HINT = { music: "частицы танцуют под то, что играет", radar: "главное из «Радара» — нажмите, чтобы прочитать",
    dream: "маленькие истории: встречи и превращения", calm: "пейзажи: звёзды, море, горы — тихо", breath: "луна растёт на вдохе, тает на выдохе",
    guess: "образ проступает — угадайте", mine: "ваш логотип или фото — из частиц" };
  const ICON = {
    music: '<path d="M9 18V6l10-2v12"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="16.5" cy="16" r="2.5"/>',
    radar: '<circle cx="12" cy="12" r="1.6"/><path d="M7.8 16.2a6 6 0 0 1 0-8.4M16.2 7.8a6 6 0 0 1 0 8.4M5 19a10 10 0 0 1 0-14M19 5a10 10 0 0 1 0 14"/>',
    dream: '<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/><path d="M16.5 3.5l.6 1.6 1.6.6-1.6.6-.6 1.6-.6-1.6-1.6-.6 1.6-.6z"/>',
    calm: '<path d="M3 9c2.5-2 4.5-2 7 0s4.5 2 7 0 3-1.5 4-1M3 15c2.5-2 4.5-2 7 0s4.5 2 7 0 3-1.5 4-1"/>',
    breath: '<circle cx="12" cy="12" r="8" opacity=".45"/><circle cx="12" cy="12" r="4"/>',
    guess: '<circle cx="12" cy="12" r="9"/><path d="M9.6 9.3a2.5 2.5 0 1 1 3.4 2.4c-.6.3-1 .8-1 1.5v.6M12 17h.01"/>',
    mine: '<rect x="3.5" y="5" width="17" height="14" rx="3"/><circle cx="9" cy="10" r="1.6"/><path d="M4 17l5-4.5 3.5 3 3-2.5 4.5 4"/>' };
  // «Как это работает» (владелец 30.11, 22:37: «возле „Во весь экран“ — информация, как работает… чтобы было легко понять»)
  const HOW = {
    music: ["Включите музыку в любом плеере на компьютере или радио Лиры — частицы дышат в такт, а на сильной доле образ разлетается и собирается в новый. Внизу — плеер: ⏮ ⏯ ⏭, название трека и подрежимы: образы, обложка трека, космос, плазма.", "Лира слышит только громкость звука компьютера по частотам — ничего не записывает и никуда не отправляет."],
    radar: ["Самое важное, что «Радар» нашёл за последние дни: каждая новость — образом по смыслу, с заголовком и источником. Между ними — растущая тема надписью из частиц и погода (город — как в «Утре с Лирой»).", "Нажмите на образ или «Читать» — статья откроется в браузере."],
    dream: ["Картины, которые не повторяются: встречи с маленькой историей (кот и луна), образ в своём мире, стайки и превращения — гусеница → кокон → бабочка.", "Меняются сами; «Дальше» — новая сразу."],
    calm: ["Пейзажи без сюжета: звёздное небо, северное сияние, море, снегопад, горы и водопады — один медленно сменяет другой. Хорошо фоном для работы или отдыха.", "Во весь экран — как заставка. Истории с героями — в «Снах»."],
    breath: ["Дыхание 4–6: луна растёт на вдохе (4 счёта) и тает на выдохе (6 счётов) — шесть вдохов в минуту успокаивают за пару минут.", "Просто дышите вместе с луной."],
    guess: ["Образ медленно проступает из тумана — назовите вслух, что это. Игра для детей и компании.", "«Ответ» — название, «Дальше» — следующий; не угадали — подскажу сама."],
    mine: ["Ваш логотип или фото собирается из частиц и медленно покачивается — своя заставка. Для кафе и офиса — логотип на экране в зале.", "Выберите картинку или вставьте её (Ctrl+V); сменить — «Другая». Картинка остаётся только на этом компьютере."] };
  const svg = (k) => `<svg viewBox="0 0 24 24" aria-hidden="true">${ICON[k] || ""}</svg>`;
  // музыке — инструменты и то, что «звучит» (космос, вода, огонь, бабочки); покою — природа и небо; угадайке — понятное всем
  const SETS = {
    music: ["headphones", "piano", "violin", "trumpet", "speaker", "microphone", "galaxy", "nebula", "saturn", "comet", "aurora", "stars",
      "jellyfish", "whale", "butterfly", "firefly", "fire", "wave", "waterfall", "sakura", "rainbow", "hummingbird", "dolphin"],
    // «Покой» — пейзажи без героев (владелец 01.12: «„Сны“ и „Покой“ не очень понятно чем отличаются, одни и те же картинки»)
    space: ["stars", "galaxy", "nebula", "saturn", "comet", "aurora", "earth", "fullmoon", "astronaut", "rocket", "ufo", "telescope"],
    calm: ["stars", "aurora", "sea", "snowfall", "river", "fullmoon", "galaxy", "nebula", "earth",
      "mountain", "waterfall", "lake", "forest", "island"],
    guess: ["cat", "dog", "horse", "elephant", "giraffe", "lion", "bear", "rabbit", "fox", "owl", "penguin", "dolphin", "whale", "turtle",
      "butterfly", "snail", "octopus", "crab", "eagle", "panda", "kangaroo", "camel", "dinosaur", "piano", "violin", "trumpet", "headphones",
      "saturn", "rocket", "bicycle", "car", "train", "plane", "ship", "house", "castle", "lighthouse", "tree", "cactus", "mushroom",
      "umbrella", "clock", "bulb", "guitar", "anchor", "key", "teapot", "cake", "apple", "pear", "banana", "pineapple", "icecream", "snowman"],
  };
  const MOOD = { music: ["purple", "indigo", "fuchsia", "sunset", "royal", "aurora", "cherry", "sapphire"],
    calm: ["skyblue", "ocean", "teal", "emerald", "lavender", "mint", "malachite", "silver"],
    breath: ["skyblue", "lavender", "ocean", "silver"], guess: ["indigo", "sapphire", "royal", "purple", "teal"],
    radar: ["indigo", "sapphire", "royal", "silver", "teal", "aurora"] };
  /* «Сны»: что не берём в картины (знаки, тревожное, медицина, погодные значки) и что красиво превращается одно в другое */
  const DREAM_NO = /^(arrow|check|cross|plus|question|exclaim|zzz|bomb|cannon|skeleton|syringe|virus|bacteria|pill|blood|cell|lungs|tooth|ear|hand|chart_|candlesticks|coin_stack|oil_barrel|bank|industry|container_ship|ev_charging|medical_cross|cardiogram|earthquake|tsunami|tornado|hurricane|newspaper|server|data_stream|signal_wave|neuron_dish|police|trafficlight|fly|worm|spider|scorpion|snake|deadtree|ghost|witch|cauldron|bow|sword|axe)/;
  const DREAM_CATS = /^(?:символы|новости|тело|погода)$/;            // разделы библиотеки (lib.js cat) — данные, не интерфейс
  const CHAINS = [["caterpillar", "cocoon", "butterfly"], ["egg", "chick", "chicken"], ["seed", "sunflower", "bee"], ["drop", "cloud", "rainbow"],
    ["acorn", "tree", "owl"], ["snowflake", "snowman", "snowglobe"], ["star", "constellation", "galaxy"], ["cocoon", "butterfly", "flower"],
    ["shell", "seahorse", "mermaid"], ["egg", "dragon", "castle"], ["note", "violin", "headphones"], ["bulb", "rocket", "saturn"],
    ["sakura", "swan", "fullmoon"], ["teapot", "cup", "book"], ["map", "compass", "ship"], ["apple", "appletree", "hedgehog"],
    ["candle", "lantern", "lighthouse"], ["key", "chest", "diamond"], ["feather", "bird", "nest"], ["snowflake", "iceberg", "polarbear"]];
  // встречи, у которых есть маленькая история (кот и луна, лиса и фонарь) — чаще случайных пар
  const DUETS = [["cat", "fullmoon"], ["fox", "lantern"], ["whale", "lighthouse"], ["astronaut", "saturn"], ["owl", "fullmoon"], ["child", "kite"],
    ["bear", "honey"], ["rabbit", "carrot"], ["penguin", "iceberg"], ["dragon", "castle"], ["unicorn", "rainbow"], ["wizard", "crystalball"],
    ["mermaid", "shell"], ["pirate", "chest"], ["dog", "ball"], ["mouse", "cheese"], ["bee", "sunflower"], ["hedgehog", "mushroom"],
    ["squirrel", "acorn"], ["child", "snowman"], ["robot", "bulb"], ["musician", "piano"], ["frog", "umbrella"], ["turtle", "island"],
    ["hummingbird", "flower"], ["ufo", "cow"], ["chef", "cake"], ["dolphin", "sailboat"], ["elephant", "balloons"], ["cat", "fish"],
    ["butterfly", "tulip"], ["camel", "pyramid"], ["sailor", "anchor"], ["lion", "crown"], ["polarbear", "fish"], ["fairy", "flower"],
    ["knight", "dragon"], ["princess", "castle"], ["teddy", "gift"], ["owl", "book"], ["fox", "fullmoon"], ["deer", "pine"], ["seal", "ball"],
    ["painter", "easel"], ["dancer", "note"], ["santa", "xmastree"], ["parrot", "pirate"], ["monkey", "banana"], ["panda", "bamboo"]];
  // случайная пара — только из миров, которые дружат (животное и природа, человек и транспорт…), а не кот и дверь
  const PAIRS = "животные природа животные космос люди транспорт люди музыка животные еда люди строения космос транспорт животные праздник природа строения люди животные".split(" ").reduce((o, w, i, l) => (i % 2 ? o : o.concat([[w, l[i + 1]]])), []);   // пары разделов lib.js
  const WORLDS = [["sea", ["whale", "dolphin", "jellyfish", "sailboat", "lighthouse", "seagull", "mermaid", "turtle", "island", "octopus", "submarine", "ship"]],
    ["stars", ["astronaut", "rocket", "saturn", "ufo", "owl", "wizard", "whale", "unicorn", "telescope", "fox", "balloon", "deer"]],
    ["aurora", ["deer", "polarbear", "wolf", "penguin", "pine", "tent", "fox", "owl", "iceberg", "house"]],
    ["snowfall", ["snowman", "fox", "deer", "pine", "house", "rabbit", "xmastree", "lantern", "sled", "owl"]]];
  const KEYS = ["g1", "g2", "g3", "b1", "b2", "b3"];
  const BREATH_IN = 4, BREATH_OUT = 6;

  function ok() { return !!(root.Holo && root.Holo.ok && root.Holo.ok()); }
  const pick = (list, not) => { const l = list.filter(x => x !== not); return l[Math.floor(Math.random() * l.length)] || list[0]; };
  function css() {
    if (document.getElementById("scene-css")) return;
    const st = document.createElement("style"); st.id = "scene-css";
    st.textContent =
      ".sc-host{position:relative;overflow:hidden;isolation:isolate;transition:background 2.4s ease;" +
        "background:radial-gradient(circle at 20% 85%,var(--g1),transparent 55%),radial-gradient(circle at 85% 15%,var(--g2),transparent 55%)," +
        "radial-gradient(circle at 45% 45%,var(--g3),transparent 55%),linear-gradient(140deg,var(--b1) 0%,var(--b2) 52%,var(--b3) 100%)}" +
      ".sc-host canvas{position:absolute;inset:0;width:100%;height:100%;display:block;mix-blend-mode:screen}" +
      ".sc-host::after{content:'';position:absolute;inset:0;pointer-events:none;background:radial-gradient(ellipse at 50% 50%,transparent 58%,rgba(4,6,20,.45) 100%)}" +
      ".sc-say{position:absolute;left:0;right:0;bottom:9%;z-index:2;text-align:center;color:#fff;pointer-events:none;" +
        "font:600 clamp(15px,2.4vmin,30px)/1.3 var(--font,'Manrope',system-ui,sans-serif);letter-spacing:.02em;text-shadow:0 2px 18px rgba(0,0,0,.45);" +
        "opacity:0;transform:translateY(6px);transition:opacity .9s ease,transform .9s ease}" +
      ".sc-say.on{opacity:.92;transform:none}.sc-say small{display:block;margin-top:.35em;font-size:.62em;font-weight:500;opacity:.75}" +
      /* выбор сценария: стеклянная «таблетка» над сценой и список под ней */
      ".sc-pick{position:absolute;z-index:4;top:12px;left:12px;font-family:var(--font,'Manrope',system-ui,sans-serif)}" +
      ".sc-pick>button{display:flex;align-items:center;gap:8px;border:0;cursor:pointer;color:#fff;font:600 13.5px/1 inherit;font-family:inherit;" +
        "box-sizing:border-box;height:35px;padding:0 12px 0 10px;border-radius:999px;background:rgba(255,255,255,.13);-webkit-backdrop-filter:blur(14px) saturate(1.3);" +
        "backdrop-filter:blur(14px) saturate(1.3);box-shadow:0 6px 22px -10px rgba(0,0,0,.55);transition:background .2s}" +
      ".sc-pick>button:hover{background:rgba(255,255,255,.2)}.sc-pick svg{width:17px;height:17px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round;flex:none}" +
      ".sc-pick>button .ch{width:12px;height:12px;opacity:.7;transition:transform .2s}.sc-pick.open>button .ch{transform:rotate(180deg)}" +
      ".sc-menu{position:absolute;top:calc(100% + 8px);left:0;min-width:236px;padding:6px;border-radius:18px;background:rgba(18,20,40,.62);" +
        "-webkit-backdrop-filter:blur(22px) saturate(1.4);backdrop-filter:blur(22px) saturate(1.4);box-shadow:0 24px 50px -18px rgba(0,0,0,.7);" +
        "opacity:0;transform:translateY(-6px) scale(.98);transform-origin:top left;pointer-events:none;transition:opacity .18s ease,transform .18s ease}" +
      ".sc-pick.open .sc-menu{opacity:1;transform:none;pointer-events:auto}" +
      ".sc-menu button{display:flex;align-items:center;gap:11px;width:100%;border:0;background:transparent;color:rgba(255,255,255,.88);cursor:pointer;" +
        "text-align:left;padding:9px 10px;border-radius:12px;font-family:inherit;transition:background .15s}" +
      ".sc-menu button:hover{background:rgba(255,255,255,.08)}.sc-menu button[aria-checked=true]{background:rgba(255,255,255,.15);color:#fff}" +
      ".sc-menu i{width:30px;height:30px;border-radius:10px;display:grid;place-items:center;background:rgba(255,255,255,.1);flex:none;font-style:normal}" +
      ".sc-menu b{display:block;font:650 13.5px/1.2 inherit;font-family:inherit}.sc-menu small{display:block;font-size:11.5px;line-height:1.3;opacity:.62;margin-top:2px}" +
      ".sc-menu hr{border:0;height:1px;background:rgba(255,255,255,.08);margin:5px 8px}" +
      ".sc-pick button:focus-visible{outline:none;box-shadow:0 0 0 2px rgba(255,255,255,.45)}" +
      ".sc-pick{display:flex;gap:6px;align-items:flex-start}.sc-pick>.inf{width:35px;padding:0;justify-content:center}.sc-pick>.inf svg{width:18px;height:18px;transition:filter .25s,transform .25s}" +
      ".sc-pick>.ln{align-self:center;max-width:min(330px,38vw);padding-left:4px;color:#fff;font-size:12.5px;line-height:1.3;opacity:.74;" +
        "white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-shadow:0 1px 10px rgba(0,0,0,.45);pointer-events:none}.sc-pick>.ln[hidden]{display:none}" +
      ".sc-pick>.inf:hover svg,.sc-pick.how>.inf svg{filter:drop-shadow(0 0 6px rgba(255,236,170,.9));transform:translateY(-1px)}.sc-pick.how>.inf{color:#fff6d8}" +
      ".sc-pick.how>.inf{background:rgba(255,255,255,.26)}" +
      ".sc-how{position:absolute;top:calc(100% + 8px);left:0;width:min(300px,calc(100vw - 48px));padding:14px 15px 13px;border-radius:18px;color:#fff;" +
        "background:rgba(18,20,40,.62);-webkit-backdrop-filter:blur(22px) saturate(1.4);backdrop-filter:blur(22px) saturate(1.4);box-shadow:0 24px 50px -18px rgba(0,0,0,.7);" +
        "opacity:0;transform:translateY(-6px);pointer-events:none;transition:opacity .2s ease,transform .2s ease}" +
      ".sc-pick.how .sc-how{opacity:1;transform:none;pointer-events:auto}.sc-pick.open .sc-how{opacity:0;pointer-events:none}" +
      ".sc-how h4{display:flex;align-items:center;gap:8px;margin:0 0 7px;font:650 14.5px/1.2 inherit;font-family:inherit}" +
      ".sc-how p{margin:0;font-size:12.8px;line-height:1.5;opacity:.86}.sc-how p.k{margin-top:8px;padding:8px 10px;border-radius:11px;background:rgba(255,255,255,.08);opacity:.95}" +
      ".sc-how p.f{margin-top:8px;font-size:11.5px;opacity:.55}" +
      ".sc-mine{position:absolute;z-index:3;left:50%;top:50%;transform:translate(-50%,-50%);display:flex;align-items:center;gap:9px;border:0;cursor:pointer;color:#fff;" +
        "font:650 14.5px/1 var(--font,'Manrope',system-ui,sans-serif);padding:14px 20px;border-radius:999px;background:rgba(255,255,255,.15);" +
        "-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);box-shadow:0 14px 36px -14px rgba(0,0,0,.6);transition:background .2s,transform .2s}" +
      ".sc-mine:hover{background:rgba(255,255,255,.24)}.sc-mine svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}" +
      ".sc-mine.small{left:auto;top:auto;right:14px;bottom:14px;transform:none;padding:9px 14px;font-size:13px}.sc-mine[hidden]{display:none}" +
      /* «Музыка»: капсула плеера внизу — ⏮ ⏯ ⏭ и что играет (свой плеер Лиры или любой на компьютере), прячется вместе с курсором */
      ".sc-np{position:absolute;z-index:4;left:50%;bottom:18px;display:flex;align-items:center;gap:2px;box-sizing:border-box;height:48px;" +
        "padding:0 6px;max-width:calc(100% - 28px);border-radius:999px;color:#fff;font-family:var(--font,'Manrope',system-ui,sans-serif);" +
        "background:rgba(255,255,255,.13);-webkit-backdrop-filter:blur(14px) saturate(1.3);backdrop-filter:blur(14px) saturate(1.3);" +
        "box-shadow:0 12px 34px -14px rgba(0,0,0,.6);opacity:0;transform:translate(-50%,8px);pointer-events:none;transition:opacity .45s ease,transform .45s ease}" +
      ".sc-np.on{opacity:1;transform:translate(-50%,0);pointer-events:auto}.sc-np.on.idle{opacity:0;transform:translate(-50%,8px);pointer-events:none}" +
      ".sc-np button{flex:none;width:36px;height:36px;border:0;border-radius:50%;background:transparent;color:inherit;display:grid;place-items:center;" +
        "cursor:pointer;transition:background .2s,transform .15s}.sc-np button:hover{background:rgba(255,255,255,.14)}.sc-np button:active{transform:scale(.92)}" +
      ".sc-np button:focus-visible{outline:none;box-shadow:0 0 0 2px rgba(255,255,255,.45)}.sc-np button[hidden]{display:none}" +
      ".sc-np .pp{width:40px;height:40px;background:rgba(255,255,255,.17)}.sc-np .pp:hover{background:rgba(255,255,255,.26)}" +
      ".sc-np svg{width:17px;height:17px;fill:currentColor;stroke:currentColor;stroke-width:1.1;stroke-linejoin:round}.sc-np .pp svg{width:18px;height:18px}" +
      ".sc-np .tt{display:flex;flex-direction:column;justify-content:center;min-width:0;max-width:min(280px,42vw);padding:0 14px 0 8px}" +
      ".sc-np .tt[hidden]{display:none}.sc-np .tt b{font-size:13px;font-weight:650;line-height:1.25;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}" +
      ".sc-np .tt small{font-size:11.5px;line-height:1.3;opacity:.66;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}" +
      ".sc-np i.sep{flex:none;width:1px;height:22px;margin:0 6px;background:rgba(255,255,255,.18)}" +
      ".sc-np .sub{width:32px;height:32px;opacity:.62}.sc-np .sub:hover{opacity:1}.sc-np .sub[aria-pressed=true]{opacity:1;background:rgba(255,255,255,.2)}" +
      ".sc-np .sub svg{fill:none;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}" +
      ".sc-plasma{position:absolute;inset:-8%;width:116%;height:116%;display:block;pointer-events:none;filter:blur(28px) saturate(1.25);" +
        "opacity:0;transition:opacity 1.4s ease}.sc-plasma.on{opacity:.72}" +
      ".sc-host.np .sc-say{bottom:calc(9% + 54px)}";
    document.head.appendChild(st);
  }

  function start(host, opt) {
    opt = opt || {};
    if (!ok()) return null;
    css();
    host.classList.add("sc-host");
    const cv = document.createElement("canvas"), say = document.createElement("div");
    cv.setAttribute("aria-hidden", "true"); say.className = "sc-say"; say.setAttribute("aria-live", "polite");
    host.append(cv, say);
    let stage = null, dead = false, mode = MODES.includes(opt.mode) ? opt.mode : "music", cur = "", t0 = 0, last = 0, timer = 0, vis = null,
      lvl = 0, avg = 0, playing = false, revealed = false, phase = "", recent = [], chain = null, news = null, ni = 0, item = null, hold = 14, pickBtn = null, file = null;
    /* ---------- капсула плеера («Музыка») ---------- */
    const NP_SVG = { previous: '<path d="M6.5 6v12"/><path d="M18 6.5v11L9.5 12z"/>', next: '<path d="M17.5 6v12"/><path d="M6 6.5v11l8.5-5.5z"/>',
      play: '<path d="M8.5 6v12l9.5-6z"/>', pause: '<path d="M7.5 6h3v12h-3zM13.5 6h3v12h-3z"/>' };
    const NP_LBL = { previous: "Предыдущий трек", next: "Следующий трек", play: "Играть", pause: "Пауза" };
    const np = document.createElement("div"); np.className = "sc-np"; np.setAttribute("role", "group"); np.setAttribute("aria-label", "Плеер");
    // подрежимы «Музыки» (владелец 01.12: «частицы в виде звёзд и вселенных… образов обложек… плазмы — подрежимы») —
    // в той же капсуле, справа: образы (как было), обложка трека из частиц, космос; плазма — фон под любым из них
    const SUB = { img: ["Образы", '<path d="M9 18V6l10-2v12"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="16.5" cy="16" r="2.5"/>'],
      cover: ["Обложка трека из частиц", '<rect x="4" y="4" width="16" height="16" rx="3"/><circle cx="12" cy="12" r="3.2"/><circle cx="12" cy="12" r=".6"/>'],
      space: ["Космос", '<circle cx="12" cy="12" r="3.4"/><path d="M3.5 14.5c2.6 2.2 14.4-1.6 17-6.5M17.5 4.5l.5 1.4 1.4.5-1.4.5-.5 1.4-.5-1.4-1.4-.5 1.4-.5zM5.5 5.5v.01"/>'],
      plasma: ["Плазма — цветной фон, дышит басом", '<path d="M4 15c1.8-4.5 4.6-6.8 8-6.8s6.2 2.3 8 6.8"/><path d="M6.5 18.5c1.4-2.4 3.2-3.6 5.5-3.6s4.1 1.2 5.5 3.6" opacity=".6"/>'] };
    const keyGet = (k, d) => { try { return localStorage.getItem(k) || d; } catch (e) { return d; } };
    const keySet = (k, v) => { try { localStorage.setItem(k, v); } catch (e) { } };
    let msub = keyGet("dw.scene.msub", "img"), plasmaOn = keyGet("dw.scene.plasma", "") === "1", coverShown = "";
    if (!SUB[msub] || msub === "plasma") msub = "img";
    np.innerHTML = ["previous", "play_pause", "next"].map(k => `<button type="button" data-k="${k}"${k === "play_pause" ? ' class="pp"' : ""}></button>`).join("") +
      '<span class="tt" hidden><b></b><small></small></span><i class="sep" aria-hidden="true"></i>' +
      ["img", "cover", "space", "plasma"].map(k => `<button type="button" class="sub" data-s="${k}" title="${SUB[k][0]}" aria-label="${SUB[k][0]}" aria-pressed="false">` +
        `<svg viewBox="0 0 24 24" aria-hidden="true">${SUB[k][1]}</svg></button>`).join("");
    host.append(np);
    let npd = null, npAt = 0, npIdle = 0, npBusy = false;
    // плеер сам сказал, играет ли (MPRIS, свой плеер) — верим ему; не сказал (Windows) — по звуку компьютера
    const npPlaying = () => npd && npd.status ? npd.status === "Playing" : !!(vis && vis.playing);
    function npPaint() {
      const on = mode === "music" && !!npd && (npd.can || []).length > 0, was = np.classList.contains("on");
      np.classList.toggle("on", on); host.classList.toggle("np", on);
      if (on && !was) npWake();                                     // появилась — видна несколько секунд
      if (!on) return;
      np.querySelectorAll("button[data-k]").forEach(b => {
        const k = b.dataset.k === "play_pause" ? (npPlaying() ? "pause" : "play") : b.dataset.k;
        b.hidden = !(npd.can || []).includes(b.dataset.k);
        if (b.dataset.i !== k) { b.dataset.i = k; b.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true">${NP_SVG[k]}</svg>`; b.title = NP_LBL[k]; b.setAttribute("aria-label", NP_LBL[k]); }
      });
      np.querySelectorAll(".sub").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.s === "plasma" ? plasmaOn : b.dataset.s === msub)));
      const tt = np.querySelector(".tt"); tt.hidden = !npd.title;
      tt.firstChild.textContent = npd.title || ""; tt.lastChild.textContent = [npd.artist, npd.player].filter(Boolean).join(" · ");
      if (!npPlaying()) np.classList.remove("idle");                 // тишина — кнопка «Играть» видна, не прячем
    }
    function npWake() {
      np.classList.remove("idle"); clearTimeout(npIdle);
      npIdle = setTimeout(() => { if (npPlaying() && !np.matches(":hover") && !np.querySelector(":focus-visible")) np.classList.add("idle"); else if (np.matches(":hover")) npWake(); }, 3200);
    }
    async function npFetch() {
      if (mode !== "music" || document.hidden || !root.core || !core.call || performance.now() - npAt < 2500) return;
      npAt = performance.now();
      try { npd = await core.call("mm_np"); } catch (e) { npd = null; }
      if (!dead) npPaint();
    }
    np.onclick = async (e) => {
      e.stopPropagation(); const b = e.target.closest("button"); if (!b) return;
      if (b.dataset.s) { subPick(b.dataset.s); return; }
      if (npBusy) return;
      npBusy = true; npWake();
      try { const r = await core.call("mm_key", { act: b.dataset.k }); if (r) { npd = r; if (r.error) text(r.error, ""); } }
      catch (x) { text(String(x && x.message || x), ""); }
      npBusy = false; npAt = performance.now() - 1700; npPaint();
    };
    host.addEventListener("pointermove", npWake);
    function subPick(k) {
      npWake();
      if (k === "plasma") { plasmaOn = !plasmaOn; keySet("dw.scene.plasma", plasmaOn ? "1" : ""); }
      else if (k !== msub) {
        msub = k; keySet("dw.scene.msub", k); coverShown = "";
        if (stage && mode === "music") { if (k === "cover" && npd && npd.art) cover(); else show(pick(avail(k === "space" ? "space" : "music"), cur), "burst"); }
      }
      npPaint(); plasmaPaint();
    }
    /* обложка трека из частиц: новая — разлёт и сборка; нет обложки (плеер её не отдаёт) — образы, как обычно */
    function cover() {
      const art = npd && npd.art; if (!art || art === coverShown || !root.Morph || !root.Morph.fromImage) return;
      coverShown = art;
      root.Morph.fromImage(art, { max: 260, holo: false }).then(sh => {
        if (dead || mode !== "music" || msub !== "cover" || coverShown !== art) return;
        last = performance.now(); cur = "cover"; stage.camera(null);
        stage.show(sh, { transition: "burst" }); stage.setZoom(fit() * 0.92);
      }, () => { coverShown = ""; });
    }
    /* плазма: несколько больших мягких пятен под частицами, плывут и дышат басом (как фон у музыкальных плееров) */
    const pl = document.createElement("canvas"); pl.className = "sc-plasma"; pl.width = 96; pl.height = 60; pl.setAttribute("aria-hidden", "true");
    host.insertBefore(pl, host.firstChild);
    const PL = [["110,40,235", .62, .13, 0], ["220,40,150", .5, .17, 2.1], ["30,100,235", .55, .11, 4.2], ["0,170,220", .38, .19, 1.3], ["130,60,230", .45, .09, 3.3]];
    function plasmaPaint() { pl.classList.toggle("on", mode === "music" && plasmaOn); }
    function plasmaTick(t, lv) {
      if (!(mode === "music" && plasmaOn)) return;
      const g = pl.getContext("2d"), W = pl.width, H = pl.height; g.clearRect(0, 0, W, H); g.globalCompositeOperation = "screen";
      PL.forEach(([c, a, sp, ph], i) => {
        const x = W * (0.5 + 0.38 * Math.sin(t * sp + ph)), y = H * (0.5 + 0.34 * Math.cos(t * sp * 1.3 + ph * 1.7));
        const r = W * (0.27 + 0.08 * Math.sin(t * 0.4 + i)) * (1 + lv * 0.55);
        const gr = g.createRadialGradient(x, y, 0, x, y, r); gr.addColorStop(0, `rgba(${c},${a})`); gr.addColorStop(1, `rgba(${c},0)`);
        g.fillStyle = gr; g.fillRect(0, 0, W, H);
      });
    }
    const st = (x) => { if (opt.onState) try { opt.onState(Object.assign({ mode, playing, revealed, name: cur && byId(cur) ? byId(cur).name : "" }, x || {})); } catch (e) {} };
    const byId = (id) => (root.HOLO_LIB || []).find(a => a.id === id);
    function sky() {
      const S2 = root.Holo.SKIES || {}, k = pick(mode === "dream" ? Object.keys(S2) : MOOD[mode] || MOOD.calm);
      (S2[k] || S2.skyblue || []).forEach((v, i) => host.style.setProperty("--" + KEYS[i], v));
    }
    function spec(id) {
      const a = byId(id); if (!a || !a.shape) return null;
      return { groups: [{ shape: a.shape, pos: a.env ? a.pos || [0, 0, 0] : [0, 0, 0], size: a.env ? (a.size || 2) : (a.size || 1) * 1.05, anchor: "center", env: !!a.env,
        move: a.move ? Object.assign({}, a.move) : null }] };
    }
    function show(id, tr, sec) {
      const sp = spec(id); if (!sp || !stage) return false;
      cur = id; last = performance.now();
      stage.camera(byId(id).env ? { yaw: 0, pitch: 0.06, zoom: 1.05, spin: 0.02 } : { yaw: 0.2, pitch: 0.12, zoom: 1.05, spin: 0.03 });
      stage.show(sp, sec ? { sec, transition: tr || "rise" } : { transition: tr || "soft" });
      if (mode !== "breath") stage.setZoom((mode === "guess" ? 0.9 : 1) * fit());
      return true;
    }
    function text(main, sub) {
      if (!main) { say.classList.remove("on"); return; }
      say.innerHTML = ""; say.append(document.createTextNode(main));
      if (sub) { const s = document.createElement("small"); s.textContent = sub; say.append(s); }
      say.classList.add("on");
    }
    // узкое высокое окно (блокнот у виджета) — образ меньше, чтобы кит не уходил за край
    const fit = () => Math.max(0.5, Math.min(1, host.clientWidth / Math.max(1, host.clientHeight) * 1.05));
    const avail = (set) => (SETS[set] || SETS.calm).filter(id => byId(id));
    function enter(m) {
      mode = MODES.includes(m) ? m : "music"; revealed = false; phase = ""; t0 = performance.now(); sky(); text("");
      if (pickBtn) pickBtn.hidden = mode !== "mine";
      coverShown = ""; npPaint(); plasmaPaint();
      if (!stage) return;
      stage.setLevel(0); stage.setZoom(fit());
      if (mode === "breath") { show("fullmoon", "rise"); stage.camera({ yaw: 0, pitch: 0, zoom: 1, spin: 0 }); }   // луна — лицом к нам
      else if (mode === "guess") next();
      else if (mode === "dream") dream("rise");
      else if (mode === "radar") radar();
      else if (mode === "mine") mine();
      else show(pick(avail(mode), cur), "rise");
      st();
    }

    /* ---------- «Сны»: картина из библиотеки, каждый раз новая ---------- */
    const pool = () => (root.HOLO_LIB || []).filter(a => a.shape && !a.env && !DREAM_NO.test(a.id) && !DREAM_CATS.test(a.cat || "") && !SETS.calm.includes(a.id));
    const fresh = (ids) => { const l = ids.filter(id => byId(id) && !recent.includes(id)); return l.length ? l : ids.filter(id => byId(id)); };
    const remember = (...ids) => { recent = recent.concat(ids).slice(-70); };
    const rnd = (a, b) => a + Math.random() * (b - a);
    const en = () => /^en/.test(document.documentElement.lang || "");     // подписи «Снов» — на языке студии (в библиотеке есть en)
    const nm = (id) => { const a = byId(id); return a ? String((en() && a.en) || a.name).toLowerCase() : ""; };
    const and = () => (en() ? " & " : " и ");
    function obj(a, x, y, k) {
      return { shape: a.shape, pos: [x, y != null ? y : a.y != null ? a.y : 0, 0], size: (a.size || 1) * k, anchor: "center",
        rot: [0, x > 0.4 ? 200 : x < -0.4 ? -20 : rnd(-30, 30), 0], move: a.move ? Object.assign({}, a.move) : null };
    }
    function paint(groups, words, tr) {
      if (!stage || !groups.length) return;
      last = performance.now(); sky();
      stage.camera({ yaw: rnd(-0.5, 0.5), pitch: rnd(0.02, 0.2), zoom: 1.05, spin: rnd(0.01, 0.045) * (Math.random() < 0.5 ? -1 : 1) });
      stage.show({ groups }, { transition: tr || pick(["soft", "swirl", "sweep", "burst", "rise"]) });
      stage.setZoom(fit() * rnd(0.92, 1.05));
      text(words, ""); setTimeout(() => { if (!dead && mode === "dream" && performance.now() - last > 5000) text(""); }, 5600);
    }
    function dream(tr) {
      if (!stage) return;
      if (chain && chain.length) {                          // превращение по цепочке — следующее звено
        const id = chain.shift(), a = byId(id);
        if (a) { cur = id; remember(id); paint([obj(a, 0, 0, 1.1)], chain.done.concat(nm(id)).join(" → "), "burst"); chain.done.push(nm(id)); hold = 7; return; }
      }
      chain = null; hold = rnd(11, 15);
      const kind = pick(["meet", "meet", "world", "world", "flock", "chain", "solo"]), P = pool();
      if (kind === "chain") {
        const ok3 = CHAINS.filter(x => x.every(id => byId(id))), ch = pick(ok3.filter(x => !recent.includes(x[2])).length ? ok3.filter(x => !recent.includes(x[2])) : ok3);
        if (ch) { chain = ch.slice(); chain.done = []; return dream(); }
      }
      if (kind === "world") {
        const [env, who] = pick(WORLDS.filter(w => byId(w[0]))), e = byId(env), id = pick(fresh(who)), a = byId(id);
        if (e && a) {
          cur = id; remember(id);
          const g = [{ shape: e.shape, pos: e.pos || [0, 0, 0], size: (e.size || 2), anchor: "center", env: true }, obj(a, rnd(-0.3, 0.3), env === "stars" || env === "aurora" ? rnd(-0.1, 0.25) : null, 0.95)];
          return paint(g, nm(id) + " · " + nm(env), tr);
        }
      }
      if (kind === "flock") {                               // стайка: тот же образ трижды — большой и два поменьше
        const a = pick(P.filter(x => /животные|природа|космос/.test(x.cat) && !recent.includes(x.id)));
        if (a) { cur = a.id; remember(a.id); return paint([obj(a, -1.05, 0.25, 0.55), obj(a, 0, -0.1, 0.9), obj(a, 1.05, 0.3, 0.5)], nm(a.id), tr); }
      }
      if (kind === "meet") {                                // встреча: с историей (чаще) или из дружных миров
        let a = null, b = null;
        const du = DUETS.filter(d => d.every(id => byId(id)) && !recent.includes(d[0] + "+" + d[1]));
        if (du.length && Math.random() < 0.65) { const d = pick(du); a = byId(d[0]); b = byId(d[1]); remember(d[0] + "+" + d[1]); }
        else {
          const [c1, c2] = pick(PAIRS).slice().sort(() => Math.random() - 0.5);
          a = pick(P.filter(x => x.cat === c1 && !recent.includes(x.id))); b = pick(P.filter(x => x.cat === c2 && !recent.includes(x.id)));
        }
        if (a && b) { cur = a.id; remember(a.id, b.id); return paint([obj(a, -0.75, null, 1), obj(b, 0.75, null, 0.95)], nm(a.id) + and() + nm(b.id), tr); }
      }
      const a = pick(P.filter(x => !recent.includes(x.id))) || pick(P);
      if (a) { cur = a.id; remember(a.id); paint([obj(a, 0, 0, 1.1)], nm(a.id), tr); }
    }

    /* ---------- «Радар»: новости и темы образами; нажали — статья ---------- */
    async function radar() {
      item = null; news = null; ni = 0;
      text("Открываю «Радар»…", "");
      let feed = [], trends = [];
      try { feed = ((await root.core.call("insight_feed", { sort: "signal" })) || {}).items || []; } catch (e) { feed = []; }
      try { trends = ((await root.core.call("insight_trends", {})) || {}).trends || []; } catch (e) { trends = []; }
      if (dead || mode !== "radar") return;
      const now = Date.now() / 1000, out = [];
      for (const x of feed) {
        if (!x.url || x.fb === -1 || now - (x.ts || 0) > 5 * 86400) continue;
        const sc = (root.Holo._news ? root.Holo._news(x.title + ". " + (x.summary || "")) : [])[0];
        if (sc && sc.icon === "newspaper") continue;          // тяжёлые новости в картину не превращаем
        let id = sc && sc.icon;
        if (!id) { const f = root.Holo._find ? root.Holo._find(x.title + " " + (x.tags || []).join(" "), { tags: true, concepts: true }) : []; id = f.length ? f[0].a.id : ""; }
        out.push({ id: id && byId(id) ? id : "globe", title: x.title, src: x.src || "", url: x.url, signal: x.signal });
        if (out.length >= 14) break;
      }
      const up = trends.filter(t => t.status === "up" || t.status === "new").slice(0, 4), wx = await weather();
      if (dead || mode !== "radar") return;
      news = [];
      // погода — вперемежку (владелец 30.11, 22:42: «облачка, солнце, луна и цифры… иногда вперемежку»): второй и раз в ~6 новостей
      out.forEach((x, i) => { news.push(x); if (i % 3 === 2 && up.length) news.push({ trend: up.shift() }); if (wx && i % 6 === 0) news.push({ wx }); });
      if (!out.length && wx) news.push({ wx });
      if (!news.length) { text("В «Радаре» пока нет свежего", "добавьте источники в разделе «Радар» — и новости станут образами"); news = null; return show(pick(avail("calm"), cur), "soft"); }
      radarNext();
    }
    // погода — только пока открыт «Радар» и не чаще раза в 3 часа (город — из «Утра»): программе и сети — без лишних запросов
    const WX_KEY = "dw.scene.wx", WX_SEC = 3 * 3600;
    async function weather() {
      let c = null; try { c = JSON.parse(localStorage.getItem(WX_KEY) || "null"); } catch (e) { c = null; }
      if (c && Date.now() / 1000 - c.at < WX_SEC) return c.w;
      let w = null; try { w = ((await root.core.call("scene_weather", {})) || {}).weather || null; } catch (e) { w = null; }
      try { localStorage.setItem(WX_KEY, JSON.stringify({ at: Date.now() / 1000, w })); } catch (e) { }
      return w;
    }
    const sg = (t) => (t > 0 ? "+" : t < 0 ? "−" : "") + Math.abs(Math.round(t)) + "°";
    function wxShow(w) {
      const sc = (root.Holo._weather ? root.Holo._weather("Сейчас " + (w.sky || "") + ".") : [])[0], icon = sc && byId(sc.icon) ? sc.icon : "partly_cloudy";
      const a = byId(icon), t = sg(+w.now || 0);
      last = performance.now(); cur = icon; sky();
      stage.camera({ yaw: 0, pitch: 0.04, zoom: 1, spin: 0 });
      stage.show({ groups: [{ shape: a.shape, pos: [-0.62, 0, 0], size: (a.size || 1) * 0.95, anchor: "center", move: a.move ? Object.assign({}, a.move) : null },
        { shape: { color: "#ffffff", parts: [{ type: "text", text: t, size: 1, depth: 0.05 }] }, pos: [0.82, 0, 0], size: 0.62, anchor: "center" }] }, { transition: "soft" });
      stage.setZoom(fit());
      const day = w.min != null && w.max != null ? `днём ${sg(w.min)}…${sg(w.max)}` : "";
      text(`${w.city || "Погода"} · ${w.sky || ""}`.replace(/ · $/, ""), [w.feels != null && Math.round(w.feels) !== Math.round(w.now) ? "ощущается " + sg(w.feels) : "",
        w.wind != null ? "ветер " + Math.round(w.wind / 3.6) + " м/с" : "", day, w.rain ? "осадки " + w.rain + "%" : ""].filter(Boolean).join(" · "));
    }
    function radarNext() {
      if (!news || !news.length || !stage) return;
      const x = news[ni++ % news.length]; item = x.url ? x : null; hold = x.trend ? 9 : x.wx ? 11 : 15;
      if (x.wx) { wxShow(x.wx); st({ item: null }); return; }
      if (x.trend) {
        const t = x.trend, word = String(t.name).slice(0, 22);
        last = performance.now(); cur = ""; sky();
        stage.camera({ yaw: 0, pitch: 0, zoom: 1, spin: 0 });
        stage.show({ groups: [{ shape: { color: "#ffffff", parts: [{ type: "text", text: word, size: 1, depth: 0.05 }] }, pos: [0, 0, 0], size: Math.min(1.25, 8 / Math.max(1, word.length)), anchor: "center" }] }, { transition: "sweep" });
        stage.setZoom(fit());
        text(t.status === "new" ? "Новая тема" : "Тема растёт", `${t.day} ${t.day % 10 === 1 && t.day % 100 !== 11 ? "материал" : t.day % 10 >= 2 && t.day % 10 <= 4 && (t.day % 100 < 10 || t.day % 100 >= 20) ? "материала" : "материалов"} за сутки`);
      } else {
        show(x.id, pick(["soft", "swirl", "sweep"]));
        text(x.title.length > 110 ? x.title.slice(0, 107).replace(/\s+\S*$/, "") + "…" : x.title, [x.src, "нажмите — откроется статья"].filter(Boolean).join(" · "));
      }
      st({ item: item ? { title: item.title, url: item.url } : null });
    }
    function read() { if (item && item.url && opt.onOpen) opt.onOpen(item.url); }

    /* ---------- «Своя картинка»: логотип или фото из частиц — своя заставка (владелец 30.11, 22:55) ---------- */
    const MINE_KEY = "dw.scene.mine";
    function mineUi() {
      if (!pickBtn) {
        pickBtn = document.createElement("button"); pickBtn.type = "button"; pickBtn.className = "sc-mine";
        file = document.createElement("input"); file.type = "file"; file.accept = "image/*"; file.hidden = true;
        pickBtn.onclick = (e) => { e.stopPropagation(); file.click(); };
        file.onchange = () => { if (file.files && file.files[0]) take(file.files[0]); file.value = ""; };
        host.append(pickBtn, file);
      }
      const has = !!stored();
      pickBtn.hidden = mode !== "mine";
      pickBtn.classList.toggle("small", has);
      pickBtn.innerHTML = `${svg("mine")}<span>${has ? "Другая" : "Выбрать картинку"}</span>`;
    }
    let mineMem = "", mineShape = null;                     // хранилище не дало записать (большая картинка, окно без него) — помним здесь
    const stored = () => { try { return localStorage.getItem(MINE_KEY) || mineMem; } catch (e) { return mineMem; } };
    // картинку уменьшаем до 600 px (PNG — прозрачный фон логотипа сохраняется) и запоминаем на этом компьютере
    function take(blob) {
      if (!blob || !/^image\//.test(blob.type || "")) return;
      const url = URL.createObjectURL(blob), img = new Image();
      img.onload = () => {
        const k = Math.min(1, 600 / Math.max(img.naturalWidth, img.naturalHeight)), c = document.createElement("canvas");
        c.width = Math.max(1, Math.round(img.naturalWidth * k)); c.height = Math.max(1, Math.round(img.naturalHeight * k));
        c.getContext("2d").drawImage(img, 0, 0, c.width, c.height); URL.revokeObjectURL(url);
        let data = c.toDataURL("image/png"); mineMem = data;
        try { localStorage.setItem(MINE_KEY, data); }
        catch (e) { try { data = c.toDataURL("image/jpeg", 0.86); mineMem = data; localStorage.setItem(MINE_KEY, data); } catch (e2) { } }
        if (!dead && mode === "mine") mine(data);
      };
      img.onerror = () => { URL.revokeObjectURL(url); text("Эта картинка не открылась", "попробуйте PNG или JPG"); };
      img.src = url;
    }
    async function mine(data) {
      data = data || stored(); mineUi();
      if (!data) { if (byId("sparkles")) show("sparkles", "soft"); text("Ваш логотип или фото — из частиц", "выберите картинку или вставьте её (Ctrl+V)"); return; }
      text("");
      try {
        const sh = await root.Morph.fromImage(data, { max: 300, holo: false });
        if (dead || mode !== "mine") return;
        last = performance.now(); cur = "mine"; mineShape = sh;
        // владелец 01.12: «выбирается, но с ней потом ничего не происходит» — без своей камеры движок сам покачивает снимок
        stage.camera(null);
        stage.show(sh, { transition: "rise" }); stage.setZoom(fit() * 0.95);
      } catch (e) { text("Эта картинка не открылась", "попробуйте PNG или JPG"); }
      mineUi();
    }
    const onPaste = (e) => {
      if (dead || mode !== "mine") return;
      const f = [...((e.clipboardData && e.clipboardData.items) || [])].find(x => x.kind === "file" && /^image\//.test(x.type));
      if (f) { e.preventDefault(); take(f.getAsFile()); }
    };
    document.addEventListener("paste", onPaste);
    function next() {
      if (!stage) return;
      if (mode === "guess") {
        revealed = false; text("Что это?", "образ проступает — назовите вслух, а потом «Ответ»");
        stage.setZoom(0.9 * fit());
        show(pick(avail("guess"), cur), "rise", 9);          // медленно, деталь за деталью — успеть угадать
      } else if (mode === "dream") dream();
      else if (mode === "radar") radarNext();
      else if (mode === "mine") { /* своя картинка — одна, сама не меняется */ }
      else if (mode !== "breath") show(pick(avail(mode), cur), ["soft", "swirl", "sweep"][Math.floor(Math.random() * 3)]);
      st();
    }
    function reveal() {
      if (mode !== "guess" || !cur || revealed) return;
      revealed = true; const a = byId(cur); text(a ? a.name.replace(/^./, c => c.toUpperCase()) : "", "«Дальше» — следующий образ");
      st();
    }
    async function poll() {
      if (dead) return;
      if (mode === "music" && !document.hidden && root.core && core.call) {
        try { vis = await core.call("mm_vis", { ext: 1 }); } catch (e) { vis = null; }
        npFetch();
      }
      if (!dead) setTimeout(poll, 140);
    }
    function tick() {
      if (dead || !stage) return;
      const t = (performance.now() - t0) / 1000, since = (performance.now() - last) / 1000;
      if (mode === "music") {
        const b = vis && vis.playing && Array.isArray(vis.bands) ? vis.bands : null;
        const was = playing; playing = !!b;
        const e = b ? Math.min(1, (b[0] || 0) * 0.45 + (b[1] || 0) * 0.35 + (b[2] || 0) * 0.2) : 0;
        lvl += (e - lvl) * (e > lvl ? 0.5 : 0.15); avg += (e - avg) * 0.02;
        stage.setLevel(Math.min(1, lvl * 1.1));
        if (was !== playing) { text(playing ? "" : "Включите музыку — частицы будут танцевать в такт", playing ? "" : npd ? "в любом плеере на компьютере или «Лира, включи радио»" : "«Лира, включи радио» или раздел «Музыка»"); st(); npPaint(); if (playing) npWake(); }
        plasmaTick(t, lvl);
        if (msub === "cover" && npd && npd.art) cover();          // обложка держится, пока играет трек; новый трек — новая
        else {
          if (msub === "cover" && coverShown) coverShown = "";
          const set = avail(msub === "space" ? "space" : "music");
          // смена образа: раз в ~18 с, а на сильной доле после тихого места — сразу, разлётом
          if (playing && since > 7 && e > 0.55 && e > avg * 1.9) show(pick(set, cur), "burst");
          else if (since > (playing ? 18 : 26)) show(pick(set, cur), playing ? "swirl" : "soft");
        }
      } else if (mode === "calm") {
        stage.setLevel(0.06 + 0.04 * Math.sin(t * 0.7));
        if (since > 22) show(pick(avail("calm"), cur), ["soft", "sweep"][Math.floor(Math.random() * 2)]);
      } else if (mode === "breath") {
        const per = BREATH_IN + BREATH_OUT, k = t % per, inh = k < BREATH_IN;
        const f = inh ? k / BREATH_IN : 1 - (k - BREATH_IN) / BREATH_OUT, ease = 0.5 - 0.5 * Math.cos(Math.PI * f);
        stage.setZoom((0.78 + 0.5 * ease) * fit()); stage.setLevel(0.08 + 0.25 * ease);
        const ph = inh ? "in" : "out";
        if (ph !== phase) { phase = ph; text(inh ? "Вдох" : "Выдох", inh ? "медленно, через нос — четыре счёта" : "ещё медленнее — шесть счётов"); }
      } else if (mode === "dream") {
        stage.setLevel(0.07 + 0.05 * Math.sin(t * 0.5));
        if (since > hold) dream();
      } else if (mode === "mine") {
        stage.setLevel(0.06 + 0.05 * Math.sin(t * 0.6));
        if (mineShape && since > 32) { last = performance.now(); stage.show(mineShape, { transition: pick(["swirl", "sweep", "burst"]) }); }
      } else if (mode === "radar") {
        stage.setLevel(0.05);
        if (news && since > hold) radarNext();
      } else if (mode === "guess") {
        stage.setLevel(0.05);
        if (!revealed && since > 22) reveal();                   // никто не назвал — подскажем сами
        if (revealed && since > 34) next();
      }
    }
    try {
      const phone = /Android|iPhone|iPad/i.test(navigator.userAgent || ""), big = Math.min(host.clientWidth, host.clientHeight) > 600;
      stage = new root.Morph.Stage(cv, { count: opt.full ? (phone ? 60000 : 120000) : big ? 80000 : 42000, fps: phone ? 30 : 45, glow: 1,
        autoRotate: 0.35, interactive: false, touch: false, zoom: false, bg: [0, 0, 0] });
    } catch (e) { cv.remove(); say.remove(); np.remove(); pl.remove(); host.classList.remove("sc-host"); return null; }
    enter(mode); poll();
    timer = setInterval(tick, 50);
    return {
      mode(m) { if (!dead && m !== mode) enter(m); },
      next() { if (!dead) next(); },
      reveal() { if (!dead) reveal(); },
      read() { if (!dead) read(); },
      get item() { return item ? { title: item.title, url: item.url } : null; },
      stop() {
        if (dead) return; dead = true; clearInterval(timer);
        try { const gl = stage.gl, lose = gl && gl.getExtension("WEBGL_lose_context"); stage.destroy(); if (lose) lose.loseContext(); } catch (e) {}
        cv.remove(); say.remove(); np.remove(); pl.remove(); clearTimeout(npIdle); host.classList.remove("sc-host", "np"); host.removeEventListener("pointermove", npWake);
        document.removeEventListener("paste", onPaste); if (pickBtn) { pickBtn.remove(); file.remove(); }
      },
      get alive() { return !dead; },
      get playing() { return playing; },
      get revealed() { return revealed; },
      get state() { return { mode, playing, revealed, shape: cur, item: item ? item.url : "" }; },
    };
  }

  /* Выбор сценария — одна «таблетка» с выпадающим списком (вкладка блокнота и окно во весь экран: один вид, одно место).
     menu(host, {mode, onPick(m)}) -> {set(m), close()} */
  function menu(host, o) {
    css();
    const box = document.createElement("div"); box.className = "sc-pick";
    let cur = MODES.includes(o.mode) ? o.mode : "music";
    box.innerHTML = `<button type="button" aria-haspopup="menu" aria-expanded="false"><span class="ic"></span><span class="tx"></span>` +
      `<svg class="ch" viewBox="0 0 24 24"><path d="M6 9l6 6 6-6"/></svg></button>` +
      `<button type="button" class="inf" aria-expanded="false" title="Как это работает" aria-label="Как это работает"><svg viewBox="0 0 24 24"><path d="M9.2 17.5h5.6M10 20.5h4M12 3.5a6 6 0 0 0-3.6 10.8c.6.5.8 1.1.8 1.8v.4h5.6v-.4c0-.7.3-1.3.8-1.8A6 6 0 0 0 12 3.5z"/><path d="M12 7.2v.01M9.7 9.4c.2-1.1 1.1-1.9 2.3-1.9" opacity=".7"/></svg></button><div class="sc-how" role="note"></div>` +
      `<span class="ln" aria-hidden="true"></span>` +
      `<div class="sc-menu" role="menu">` +
      MODES.map((m, i) => (i === 3 ? "<hr>" : "") + `<button type="button" role="menuitemradio" data-m="${m}"><i>${svg(m)}</i><span><b>${LABEL[m]}</b><small>${HINT[m]}</small></span></button>`).join("") + `</div>`;
    const top = box.firstElementChild;
    const inf = box.querySelector(".inf"), how = box.querySelector(".sc-how"), ln = box.querySelector(".ln");
    // одна строка у лампочки — что это за режим (владелец 01.12: «„Сны“, „Покой“ — не очень понятно, чем отличаются»);
    // в узком окне её нет — там хватает списка и лампочки
    const fitLn = () => { ln.hidden = host.clientWidth < 560; };
    if (root.ResizeObserver) new ResizeObserver(fitLn).observe(host);
    const paint = () => { top.querySelector(".ic").innerHTML = svg(cur); top.querySelector(".tx").textContent = LABEL[cur]; ln.textContent = HINT[cur] || ""; fitLn();
      const h = HOW[cur] || ["", ""];
      how.innerHTML = `<h4>${svg(cur)}${LABEL[cur]}</h4><p></p><p class="k"></p><p class="f">${o.full ? "Esc или двойной щелчок — назад" : "⤢ — во весь экран, как заставка; Esc — назад"}</p>`;
      how.children[1].textContent = h[0]; how.children[2].textContent = h[1];
      box.querySelectorAll(".sc-menu [data-m]").forEach(b => b.setAttribute("aria-checked", String(b.dataset.m === cur))); };
    const tell = (on) => { box.classList.toggle("how", on); inf.setAttribute("aria-expanded", String(on)); };
    inf.onclick = (e) => { e.stopPropagation(); box.classList.remove("open"); tell(!box.classList.contains("how")); };
    how.onclick = (e) => e.stopPropagation();
    const open = (on) => { if (on) tell(false); box.classList.toggle("open", on); top.setAttribute("aria-expanded", String(on)); if (on) { const b = box.querySelector('.sc-menu [aria-checked="true"]'); if (b) b.focus(); } };
    top.onclick = (e) => { e.stopPropagation(); open(!box.classList.contains("open")); };
    box.querySelector(".sc-menu").onclick = (e) => { e.stopPropagation(); const b = e.target.closest("[data-m]"); if (!b) return; cur = b.dataset.m; paint(); open(false); if (o.onPick) o.onPick(cur); };
    box.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && (box.classList.contains("open") || box.classList.contains("how"))) { e.stopPropagation(); open(false); tell(false); top.focus(); }
      if ((e.key === "ArrowDown" || e.key === "ArrowUp") && box.classList.contains("open")) {
        e.preventDefault(); e.stopPropagation();
        const l = [...box.querySelectorAll(".sc-menu [data-m]")], i = l.indexOf(document.activeElement);
        (l[(i + (e.key === "ArrowDown" ? 1 : l.length - 1)) % l.length] || l[0]).focus();
      }
    });
    document.addEventListener("click", () => { open(false); tell(false); });
    paint(); host.appendChild(box);
    return { set(m) { if (MODES.includes(m)) { cur = m; paint(); } }, close() { open(false); tell(false); },
      get open() { return box.classList.contains("open") || box.classList.contains("how"); }, el: box };
  }

  // сцене нужна библиотека образов и движок — грузим через holo.js (тот же кэш, что у «Лира показывает»)
  function ready() { return root.Holo && root.Holo.ready ? root.Holo.ready() : Promise.reject(new Error("holo.js")); }
  root.Scene = { ok, ready, start, menu, MODES, LABEL };
})(window);
