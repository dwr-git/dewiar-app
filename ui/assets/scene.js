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
    music: ["Включите музыку в любом плеере на компьютере или радио Лиры — всё живёт в такт. Внизу — плеер: ⏮ ⏯ ⏭, громкость, ход трека (нажмите — перемотка) и виды: образы, обложка (в круге, квадрате, сотах — вокруг свои эффекты; ещё нажатие — следующий вид), космос (каждый раз новая галактика, туманность или узор), эквалайзер (шесть видов, меняются сами; ещё нажатие — следующий), плазма в цветах трека и «Сама» — меняет всё под музыку, иногда покажет погоду. Колесо мыши — ближе и дальше, потянуть — повернуть.", "Лира слышит только громкость звука компьютера по частотам — ничего не записывает и никуда не отправляет."],
    radar: ["Самое важное, что «Радар» нашёл за последние дни: каждая новость — образом по смыслу, с заголовком и источником. Между ними — растущая тема надписью из частиц и погода (город — как в «Утре с Лирой»).", "Нажмите на образ или «Читать» — статья откроется в браузере."],
    dream: ["Картины, которые не повторяются: встречи с маленькой историей (кот и луна), образ в своём мире, стайки и превращения — гусеница → кокон → бабочка.", "Меняются сами; «Дальше» — новая сразу."],
    calm: ["Пейзажи без сюжета: звёздное небо, северное сияние, море, снегопад, горы и водопады — один медленно сменяет другой. Хорошо фоном для работы или отдыха.", "Во весь экран — как заставка. Истории с героями — в «Снах»."],
    breath: ["Дыхание 4–6: луна растёт на вдохе (4 счёта) и тает на выдохе (6 счётов) — шесть вдохов в минуту успокаивают за пару минут.", "Просто дышите вместе с луной."],
    guess: ["Образ медленно проступает из тумана — назовите вслух, что это. Игра для детей и компании.", "«Ответ» — название, «Дальше» — следующий; не угадали — подскажу сама."],
    mine: ["Ваш логотип или фото собирается из частиц и медленно покачивается — своя заставка. Для кафе и офиса — логотип на экране в зале.", "Выберите картинку или вставьте её (Ctrl+V); сменить — «Другая». Картинка остаётся только на этом компьютере."] };
  const svg = (k) => `<svg viewBox="0 0 24 24" aria-hidden="true">${ICON[k] || ""}</svg>`;
  // музыке — инструменты и то, что «звучит» (космос, вода, огонь, бабочки); покою — природа и небо; угадайке — понятное всем
  const SETS = {
    // «Музыка»: птицы, деревья, цветы, море, небо — то, что узнаётся сразу (владелец 01.12, 22:37: «много картинок непонятных…
    // есть красивые — птицы, деревья, а есть фигня невнятная»; рояль, микрофон, наушники и «пустые звёзды» — убраны)
    music: ["swan", "dove", "hummingbird", "flamingo", "heron", "parrot", "swallow", "butterfly", "dragonfly", "jellyfish", "whale", "dolphin",
      "seahorse", "deer", "sakura", "tree", "appletree", "autumntree", "birch", "palm", "flower", "rose", "sunflower", "tulip", "feather",
      "galaxy", "nebula", "saturn", "comet", "rainbow"],   // «волна» убрана (02.12: «странная, часто мелькает»)
    // «Покой» — пейзажи без героев (владелец 01.12: «„Сны“ и „Покой“ не очень понятно чем отличаются, одни и те же картинки»)
    space: ["galaxy", "nebula", "saturn", "comet", "aurora", "earth", "fullmoon", "astronaut", "rocket", "ufo", "telescope"],
    calm: ["aurora", "sea", "snowfall", "river", "fullmoon", "galaxy", "nebula", "earth",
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
      ".sc-host canvas{position:absolute;inset:0;width:100%;height:100%;display:block;mix-blend-mode:screen;cursor:grab;touch-action:none}" +
      ".sc-host canvas.turning{cursor:grabbing}.sc-host canvas.sc-st{transition:opacity 1s ease}.sc-host.vz canvas.sc-st{opacity:0;cursor:auto}" +
      /* эквалайзер и плазма (sceneviz.js) — свои холсты поверх неба: плавно появляются, частицы под ними гаснут */
      ".sc-host canvas.sc-viz,.sc-host canvas.sc-plz{mix-blend-mode:normal;pointer-events:none;cursor:auto;opacity:0;transition:opacity 1.1s ease}" +
      ".sc-host canvas.sc-viz.on,.sc-host canvas.sc-plz.on{opacity:1}" +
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
      ".sc-host.np .sc-say{bottom:calc(9% + 54px)}" +
      ".sc-host.drop::before{content:'';position:absolute;inset:10px;z-index:6;border:2px dashed rgba(255,255,255,.55);border-radius:22px;pointer-events:none;background:rgba(255,255,255,.06)}" +
      /* ход трека — тонкая линия по низу капсулы (нажать — перемотать), громкость — ползунок раскрывается у динамика */
      ".sc-np .bar{position:absolute;left:30px;right:30px;bottom:-15px;height:11px;cursor:pointer;display:none}.sc-np.seek .bar{display:block}.sc-np.seek{bottom:30px}" +
      ".sc-np .bar::before,.sc-np .bar i{content:'';position:absolute;left:0;bottom:3px;height:2px;border-radius:2px;transition:height .15s,bottom .15s}" +
      ".sc-np .bar::before{right:0;background:rgba(255,255,255,.16)}.sc-np .bar i{width:calc(var(--p,0) * 100%);background:rgba(255,255,255,.8)}" +
      ".sc-np .bar:hover::before,.sc-np .bar:hover i{height:4px;bottom:2px}" +
      ".sc-np .bar b{position:absolute;bottom:15px;left:calc(var(--h,0) * 100%);transform:translateX(-50%);padding:3px 8px;border-radius:8px;" +
        "background:rgba(10,12,30,.7);font-size:11.5px;font-weight:600;font-variant-numeric:tabular-nums;white-space:nowrap;opacity:0;pointer-events:none;transition:opacity .15s}" +
      ".sc-np .bar:hover b{opacity:1}" +
      ".sc-np .vol{display:flex;align-items:center}.sc-np .vol[hidden]{display:none}.sc-np .vol button svg{fill:none;stroke-width:1.6;stroke-linecap:round}" +
      ".sc-np .vol button svg path:first-child{fill:currentColor}" +
      ".sc-np .vol input{width:0;opacity:0;margin:0;padding:0;height:20px;-webkit-appearance:none;appearance:none;background:transparent;cursor:pointer;" +
        "transition:width .25s ease,opacity .2s ease,margin .25s ease}" +
      ".sc-np .vol:hover input,.sc-np .vol:focus-within input{width:76px;opacity:1;margin:0 6px 0 0}" +
      ".sc-np .vol input:focus{outline:none}" +
      ".sc-np .vol input::-webkit-slider-runnable-track{height:3px;border-radius:3px;background:linear-gradient(90deg,rgba(255,255,255,.9) calc(var(--v,0) * 100%),rgba(255,255,255,.2) 0)}" +
      ".sc-np .vol input::-webkit-slider-thumb{-webkit-appearance:none;width:12px;height:12px;margin-top:-4.5px;border-radius:50%;background:#fff;box-shadow:0 1px 5px rgba(0,0,0,.35)}" +
      ".sc-np .vol input::-moz-range-track{height:3px;border-radius:3px;background:rgba(255,255,255,.2)}" +
      ".sc-np .vol input::-moz-range-progress{height:3px;border-radius:3px;background:rgba(255,255,255,.9)}" +
      ".sc-np .vol input::-moz-range-thumb{width:12px;height:12px;border:0;border-radius:50%;background:#fff}" +
      ".sc-np.narrow .tt{display:none}.sc-np .sub.auto[aria-pressed=true]{background:linear-gradient(135deg,rgba(255,255,255,.28),rgba(255,255,255,.12))}";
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
    let stage = null, dead = false, mode = MODES.includes(opt.mode) ? opt.mode : "music", cur = "", t0 = 0, last = 0, timer = 0, vis = null, beatN = null,
      lvl = 0, avg = 0, uz = 1, zb = 1, playing = false, revealed = false, phase = "", recent = [], chain = null, news = null, ni = 0, item = null, hold = 14, pickBtn = null, file = null;
    /* ---------- капсула плеера («Музыка») ---------- */
    const NP_SVG = { previous: '<path d="M6.5 6v12"/><path d="M18 6.5v11L9.5 12z"/>', next: '<path d="M17.5 6v12"/><path d="M6 6.5v11l8.5-5.5z"/>',
      play: '<path d="M8.5 6v12l9.5-6z"/>', pause: '<path d="M7.5 6h3v12h-3zM13.5 6h3v12h-3z"/>' };
    const NP_LBL = { previous: "Предыдущий трек", next: "Следующий трек", play: "Играть", pause: "Пауза" };
    const np = document.createElement("div"); np.className = "sc-np"; np.setAttribute("role", "group"); np.setAttribute("aria-label", "Плеер");
    // подрежимы «Музыки» (владелец 01.12: «частицы в виде звёзд и вселенных… образов обложек… плазмы — подрежимы») —
    // в той же капсуле, справа: образы (как было), обложка трека из частиц, космос; плазма — фон под любым из них
    const SUB = { img: ["Образы", '<path d="M9 18V6l10-2v12"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="16.5" cy="16" r="2.5"/>'],
      cover: ["Обложка", '<rect x="4" y="4" width="16" height="16" rx="3"/><circle cx="12" cy="12" r="3.2"/><circle cx="12" cy="12" r=".6"/>'],
      space: ["Космос", '<circle cx="12" cy="12" r="3.4"/><path d="M3.5 14.5c2.6 2.2 14.4-1.6 17-6.5M17.5 4.5l.5 1.4 1.4.5-1.4.5-.5 1.4-.5-1.4-1.4-.5 1.4-.5zM5.5 5.5v.01"/>'],
      eq: ["Эквалайзер", '<path d="M4 10v4M8 7v10M12 4.5v15M16 8v8M20 10.5v3"/>'],
      auto: ["Сама — меняет виды под музыку", '<path d="M3.5 7h3.2c2 0 3.2 1 4.3 2.6l2.4 3.8c1.1 1.6 2.3 2.6 4.3 2.6h2.8"/><path d="M3.5 17h3.2c1.6 0 2.7-.7 3.6-1.8M14.6 8.8c.9-1.1 2-1.8 3.6-1.8h2.3"/><path d="M18.2 4.6 20.6 7l-2.4 2.4M18.2 14.6l2.4 2.4-2.4 2.4"/>'],
      plasma: ["Плазма — живой свет в цветах трека", '<path d="M4 15c1.8-4.5 4.6-6.8 8-6.8s6.2 2.3 8 6.8"/><path d="M6.5 18.5c1.4-2.4 3.2-3.6 5.5-3.6s4.1 1.2 5.5 3.6" opacity=".6"/>'] };
    const keyGet = (k, d) => { try { return localStorage.getItem(k) || d; } catch (e) { return d; } };
    const keySet = (k, v) => { try { localStorage.setItem(k, v); } catch (e) { } };
    // эквалайзер, плазма и «Космос» — ui/assets/sceneviz.js (владелец 01.12, 22:17: «довезти до идеала»). Эквалайзер —
    // шесть видов, сами сменяют друг друга; повторное нажатие — следующий. «Сама» — по умолчанию (владелец 01.12, 22:22)
    const VZ = root.SceneViz || null;
    let msub = keyGet("dw.scene.msub", "img"), coverShown = "", autoOn = keyGet("dw.scene.autoOn", "1") === "1", autoAt = 0, autoN = 0, wxAt = 0, viz = null;
    if (!SUB[msub] || msub === "auto" || ((msub === "eq" || msub === "plasma") && !VZ)) msub = "img";
    np.innerHTML = ["previous", "play_pause", "next"].map(k => `<button type="button" data-k="${k}"${k === "play_pause" ? ' class="pp"' : ""}></button>`).join("") +
      '<span class="vol" hidden><button type="button" data-v="1"></button><input type="range" min="0" max="1" step="0.01" aria-label="Громкость"></span>' +
      '<span class="tt" hidden><b></b><small></small></span><i class="sep" aria-hidden="true"></i>' +
      ["img", "cover", "space", "eq", "plasma", "auto"].map(k => `<button type="button" class="sub${k === "auto" ? " auto" : ""}" data-s="${k}" title="${SUB[k][0]}" aria-label="${SUB[k][0]}" aria-pressed="false">` +
        `<svg viewBox="0 0 24 24" aria-hidden="true">${SUB[k][1]}</svg></button>`).join("") +
      '<span class="bar" role="slider" aria-label="Ход трека" tabindex="-1"><i></i><b></b></span>';
    host.append(np);
    let npd = null, npAt = 0, npIdle = 0, npBusy = false, npGot = 0, volAt = 0, lastTitle = "", titleT = 0;
    const volBox = np.querySelector(".vol"), volIn = volBox.querySelector("input"), volBtn = volBox.querySelector("button"), bar = np.querySelector(".bar");
    const VOL_SVG = (v) => '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9.5h3.2L11.5 6v12l-4.3-3.5H4z"/>' +
      (v <= 0.001 ? '<path d="M15 9.5l5 5M20 9.5l-5 5"/>' : '<path d="M14.6 9.6a3.4 3.4 0 0 1 0 4.8"/>' + (v > 0.5 ? '<path d="M16.9 7.3a6.6 6.6 0 0 1 0 9.4"/>' : "")) + "</svg>";
    const mmss = (x) => { x = Math.max(0, Math.round(x || 0)); return Math.floor(x / 60) + ":" + String(x % 60).padStart(2, "0"); };
    // где сейчас трек: плеер сказал при последнем опросе, а между опросами — считаем сами, пока играет
    const npPos = () => !npd || !npd.dur ? 0 : Math.min(npd.dur, (npd.pos || 0) + (npPlaying() ? (performance.now() - npGot) / 1000 : 0));
    function volPaint() {
      const v = npd && typeof npd.vol === "number" ? Math.min(1, npd.vol) : null;
      volBox.hidden = v == null;
      if (v == null) return;
      if (performance.now() - volAt > 1500) volIn.value = String(v);
      const cur = +volIn.value; volIn.style.setProperty("--v", String(cur));
      const k = cur <= 0.001 ? "0" : cur > 0.5 ? "2" : "1";
      if (volBtn.dataset.i !== k) { volBtn.dataset.i = k; volBtn.innerHTML = VOL_SVG(cur); }
      volBtn.title = volBtn.ariaLabel = cur <= 0.001 ? "Включить звук" : "Без звука"; volBtn.setAttribute("aria-label", volBtn.title);
    }
    /* 02.12, 15:05 (владелец: «статус композиции в Яндекс Музыке всегда на начале — это поток… для потоков не показывать»):
       плеер называет длину, но позиция не идёт — это поток (радио, «Моя волна»): полосу не показываем. Позиция сдвинулась
       хоть раз за трек — полоса есть. Полоса — отдельной тонкой линией под капсулой, не впритык к кнопкам. */
    let posKey = "", posFirst = null, posMoved = false, posSeenAt = 0;
    function posTrack() {
      const k = npd ? (npd.title || "") + "|" + (npd.artist || "") + "|" + (npd.dur || 0) : "";
      if (k !== posKey) { posKey = k; posFirst = npd ? npd.pos : null; posMoved = false; posSeenAt = performance.now(); return; }
      if (npd && npd.pos != null && posFirst != null && Math.abs(npd.pos - posFirst) > 1.5) posMoved = true;
    }
    const isStream = () => npPlaying() && !posMoved && performance.now() - posSeenAt > 7000;
    function barPaint() {
      const on = !!(npd && npd.seek && npd.dur > 1) && !isStream(); np.classList.toggle("seek", on);
      if (on) bar.style.setProperty("--p", String(npPos() / npd.dur));
    }
    let volT = 0;
    async function volSet(v) {
      v = Math.max(0, Math.min(1, v)); volAt = performance.now(); volIn.value = String(v); if (npd) npd.vol = v; volPaint();
      clearTimeout(volT);
      volT = setTimeout(async () => { try { const r = await core.call("mm_key", { act: "vol", v }); if (r && !dead) { npd = Object.assign(r, { vol: v }); npGot = performance.now(); } } catch (e) {} }, 90);
    }
    volIn.oninput = (e) => { e.stopPropagation(); npWake(); volSet(+volIn.value); };
    volIn.onclick = (e) => e.stopPropagation();
    let volMem = 0.5;
    volBtn.onclick = (e) => { e.stopPropagation(); npWake(); const v = +volIn.value; if (v > 0.001) { volMem = v; volSet(0); } else volSet(volMem || 0.5); };
    np.addEventListener("wheel", (e) => {                         // колесо над капсулой — громкость (над сценой — масштаб)
      e.preventDefault(); e.stopPropagation(); npWake();
      if (!volBox.hidden) volSet(+volIn.value + (e.deltaY < 0 ? 0.05 : -0.05));
    }, { passive: false });
    bar.onpointermove = (e) => { const r = bar.getBoundingClientRect(), f = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width));
      bar.style.setProperty("--h", String(f)); bar.lastChild.textContent = npd && npd.dur ? mmss(f * npd.dur) + " / " + mmss(npd.dur) : ""; };
    bar.onclick = async (e) => {
      e.stopPropagation(); npWake(); if (!npd || !npd.dur) return;
      const r = bar.getBoundingClientRect(), t = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * npd.dur;
      npd.pos = t; npGot = performance.now(); barPaint();
      try { const x = await core.call("mm_key", { act: "seek", t }); if (x && !dead) { npd = x; npd.pos = t; npGot = performance.now(); } } catch (er) {}
      npAt = performance.now() - 1200;
    };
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
      np.querySelectorAll(".sub").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.s === "auto" ? autoOn : b.dataset.s === msub)));
      const eb = np.querySelector('.sub[data-s="eq"]'), el = viz ? `${SUB.eq[0]}: ${viz.styleName()}` + (msub === "eq" ? ` (ещё раз — ${viz.after()})` : "") : SUB.eq[0];
      eb.title = el; eb.setAttribute("aria-label", el);
      const cb = np.querySelector('.sub[data-s="cover"]'), cl = viz ? `${SUB.cover[0]}: ${viz.coverName()}` + (msub === "cover" ? ` (ещё раз — ${viz.coverAfter()})` : "") : SUB.cover[0];
      cb.title = cl; cb.setAttribute("aria-label", cl);
      const tt = np.querySelector(".tt"); tt.hidden = !npd.title;
      tt.firstChild.textContent = npd.title || ""; tt.lastChild.textContent = [npd.artist, npd.player].filter(Boolean).join(" · ");
      np.classList.toggle("narrow", host.clientWidth < 700);
      volPaint(); barPaint();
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
      npGot = performance.now(); posTrack();
      if (dead) return;
      npPaint();
      // новый трек — название крупно на несколько секунд (владелец 01.12: «буквы названия… из пикселей?» — частицами
      // мелкие буквы не читаются, а так — ясно и красиво, как у музыкальных плееров)
      const tl = npd && npd.title ? npd.title + "\n" + (npd.artist || "") : "";
      if (tl !== lastTitle) {
        const first = !lastTitle; lastTitle = tl;
        if (tl && !first && npPlaying() && mode === "music") {
          text(npd.title, npd.artist || ""); clearTimeout(titleT);
          titleT = setTimeout(() => { if (!dead && mode === "music" && playing) text(""); }, 5200);
        }
      }
    }
    np.onclick = async (e) => {
      e.stopPropagation(); const b = e.target.closest("button"); if (!b) return;
      if (b.dataset.s) { subPick(b.dataset.s, true); return; }
      if (b.dataset.v) return;
      if (npBusy) return;
      npBusy = true; npWake();
      try { const r = await core.call("mm_key", { act: b.dataset.k }); if (r) { npd = r; if (r.error) text(r.error, ""); } }
      catch (x) { text(String(x && x.message || x), ""); }
      npBusy = false; npAt = performance.now() - 1700; npPaint();
    };
    host.addEventListener("pointermove", npWake);
    function subPick(k, manual) {
      npWake();
      if (k === "auto") { autoOn = !autoOn; keySet("dw.scene.autoOn", autoOn ? "1" : "0"); autoAt = autoOn ? 0 : autoAt; if (autoOn) autoNext(); }
      else if (k === "eq" && msub === "eq" && viz) { if (manual) autoOff(); viz.next(true); hint(`Эквалайзер: ${viz.styleName()}`); }
      // «Обложка» ещё раз — следующий вид (просто обложка, круги, квадрат, соты… из частиц)
      else if (k === "cover" && msub === "cover" && viz) { if (manual) autoOff(); viz.nextCover(true); coverShown = ""; view(true); hint(`Обложка: ${viz.coverName()}`); }
      else if (k === msub) { if (manual) autoOff(); }                 // нажали тот вид, что уже идёт, — «оставь его»
      else if (k !== msub) {
        if (manual) autoOff();
        msub = k; keySet("dw.scene.msub", k); coverShown = ""; wxAt = 0;
        if (stage && mode === "music") view(true);
        if (k === "eq" && manual && viz) hint(`Эквалайзер: ${viz.styleName()}`);
        if (k === "cover" && manual && viz) hint(`Обложка: ${viz.coverName()}`);
      }
      npPaint();
    }
    function autoOff() { if (autoOn) { autoOn = false; keySet("dw.scene.autoOn", "0"); } }
    let hintT = 0;
    function hint(s) { if (playing && mode === "music") { text(s, ""); clearTimeout(hintT); hintT = setTimeout(() => { if (!dead && mode === "music" && playing) text(""); }, 2600); } }
    /* «Сама» (по умолчанию): раз в полминуты-минуту, лучше на сильной доле, — новый вид: космос, эквалайзер (он и сам
       меняет вид), плазма, обложка, образы; изредка — погода (владелец 01.12: «допускается в музыке иногда показывать
       погоду, мне нравится, как это выглядит»). Ручной выбор вида её выключает */
    function autoNext() {
      autoAt = performance.now(); autoN++;
      if (autoN % 5 === 0 && performance.now() - wxAt > 20 * 60000) { wxAt = performance.now(); weather().then(w => { if (w && !dead && mode === "music" && autoOn) { msub = "wx"; view(false); wxShow(w); npPaint(); } }); return; }
      const opts = ["space", "space", "img"].concat(viz ? ["eq", "eq"].concat(viz.plasmaOk ? ["plasma", "plasma"] : []) : []).concat(npd && npd.art ? ["cover"] : []);
      const k = pick(opts, msub);
      if (k !== msub) subPick(k);
      else if (k === "eq" && viz) viz.next(false);
      npPaint();
    }
    /* вид «Музыки» на сцене: эквалайзер и плазма — свои холсты (частицы прячутся и не тратят видеокарту), остальное — частицы */
    let pauseT = 0;
    // «Обложка» — свой холст (обложка в рамке), кроме вида «из частиц» — он на сцене, как раньше
    const cvOn = () => msub === "cover" && !!viz && viz.coverStyle !== "dust";
    function view(fresh) {
      const v = mode === "music" && (msub === "eq" || msub === "plasma" || cvOn()) && viz ? msub : null;
      if (viz) viz.view(v);
      host.classList.toggle("vz", !!v); clearTimeout(pauseT);
      if (v) { cur = v; text(""); pauseT = setTimeout(() => { if (!dead && host.classList.contains("vz") && stage) stage.pause(); }, 1300); return; }
      if (stage) stage.resume();
      if (!fresh || !stage || mode !== "music" || msub === "wx") return;
      if (msub === "cover" && npd && npd.art) cover();
      else if (msub === "space") cosmo("swirl");
      else show(pick(avail("music"), cur), "burst");
    }
    /* «Космос»: природная форма из частиц, каждый раз новая (галактика, туманность, аттрактор, шёлк, сияние…) */
    function cosmo(tr) {
      if (!stage || !VZ) return show(pick(avail("space"), cur), tr);
      const c = VZ.cosmos(viz ? viz.pal() : null); cur = "cosmos:" + c.name; last = performance.now();
      stage.camera(Object.assign({}, c.cam, { zoom: fit() * 1.02 }));
      stage.show(c.spec, { transition: tr || "soft" });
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
      coverShown = ""; npPaint(); uz = 1; if (msub === "wx") msub = keyGet("dw.scene.msub", "img");
      if (!stage) return;
      stage.setLevel(0); stage.setBands(null); stage.setZoom(fit()); view(false);
      if (mode === "breath") { show("fullmoon", "rise"); stage.camera({ yaw: 0, pitch: 0, zoom: 1, spin: 0 }); }   // луна — лицом к нам
      else if (mode === "guess") next();
      else if (mode === "dream") dream("rise");
      else if (mode === "radar") radar();
      else if (mode === "mine") mine();
      else if (mode === "music" && (msub === "eq" || msub === "plasma" || cvOn()) && viz) { view(false); st(); return; }
      else if (mode === "music" && msub === "space") cosmo("rise");
      else if (mode === "calm" && VZ && Math.random() < 0.35) cosmo("rise");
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
        const sc = (root.Holo._news ? root.Holo._news(x.title + ". " + (x.summary || ""), out.slice(-8).map(o => o.id)) : [])[0];
        if (sc && sc.icon === "newspaper") continue;          // тяжёлые новости в картину не превращаем
        let id = sc && sc.icon;
        if (!id) { const f = root.Holo._find ? root.Holo._find(x.title + " " + (x.tags || []).join(" "), { tags: true, concepts: true }) : []; id = f.length ? f[0].a.id : ""; }
        out.push({ id: id && byId(id) ? id : root.Holo._world ? root.Holo._world(x.title, out.slice(-3).map(o => o.id)) : "globe", title: x.title, src: x.src || "", url: x.url, signal: x.signal });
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
        // №1379: во весь экран окно поверх всех — на время выбора файла отпускаем (opt.onFile). «Отмена» событием приходит не
        // везде, поэтому возвращаем и тогда, когда окно снова в фокусе
        let picking = 0;
        const done = () => { if (!picking) return; picking = 0; if (opt.onFile) opt.onFile(false); };
        pickBtn.onclick = async (e) => { e.stopPropagation(); if (opt.onFile) { picking = 1; const p = opt.onFile(true);
          // ждём ответа окна только в Windows и не дольше полусекунды: в Linux и Mac выбор файла разрешён лишь сразу по щелчку
          if (/Windows/i.test(navigator.userAgent)) await Promise.race([Promise.resolve(p).catch(() => 0), new Promise(r => setTimeout(r, 500))]); } file.click(); };
        file.onchange = () => { done(); if (file.files && file.files[0]) take(file.files[0]); file.value = ""; };
        file.addEventListener("cancel", done);
        if (opt.onFile) { root.addEventListener("blur", () => { if (picking) picking = 2; }); root.addEventListener("focus", () => { if (picking === 2) setTimeout(done, 400); }); }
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
      if (!data) { if (byId("sparkles")) show("sparkles", "soft"); text("Ваш логотип или фото — из частиц", "выберите картинку, перетащите её сюда или вставьте (Ctrl+V)"); return; }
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
    // картинку перетащили на сцену — сразу «Своя картинка» с ней (владелец 01.12: «думал, драг-энд-дроп включит „Свою
    // картинку“, — не работает»)
    const isImg = (e) => [...((e.dataTransfer && e.dataTransfer.items) || [])].some(x => x.kind === "file" && /^image\//.test(x.type));
    host.addEventListener("dragover", (e) => { if (!dead && isImg(e)) { e.preventDefault(); e.dataTransfer.dropEffect = "copy"; host.classList.add("drop"); } });
    host.addEventListener("dragleave", (e) => { if (!host.contains(e.relatedTarget)) host.classList.remove("drop"); });
    host.addEventListener("drop", (e) => {
      host.classList.remove("drop");
      const f = [...((e.dataTransfer && e.dataTransfer.files) || [])].find(x => /^image\//.test(x.type)); if (!f || dead) return;
      e.preventDefault();
      if (mode !== "mine") { enter("mine"); if (opt.onMode) try { opt.onMode("mine"); } catch (er) { } }
      take(f);
    });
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
      if (!dead) setTimeout(poll, mode === "music" ? 70 : 140);   // «Музыке» — чаще: удар баса должен совпасть со звуком
    }
    function tick() {
      if (dead || !stage) return;
      const t = (performance.now() - t0) / 1000, since = (performance.now() - last) / 1000;
      if (mode === "music") {
        const b = vis && vis.playing && Array.isArray(vis.bands) ? vis.bands : null;
        const was = playing; playing = !!b;
        const e = b ? Math.min(1, (b[0] || 0) * 0.45 + (b[1] || 0) * 0.35 + (b[2] || 0) * 0.2) : 0;
        lvl += (e - lvl) * (e > lvl ? 0.5 : 0.15); avg += (e - avg) * 0.02;
        // 02.12 (владелец: «картинки пикселями почти не синхронизированы… басы визуально не чувствуются»): ровный фон громкости —
        // тише, а на каждый удар баса из ядра (vis.beat — счётчик) частицы разом вздрагивают наружу и вспыхивают
        stage.setLevel(Math.min(1, lvl * (msub === "space" ? 0.45 : 0.6)));
        if (b && typeof vis.beat === "number") { if (beatN !== null && vis.beat !== beatN) stage.kick(Math.min(1, 0.6 + 0.4 * (+vis.kick || 0))); beatN = vis.beat; }
        barPaint();
        if (was !== playing) { text(playing ? "" : "Включите музыку — частицы будут танцевать в такт", playing ? "" : npd ? "в любом плеере на компьютере или «Лира, включи радио»" : "«Лира, включи радио» или раздел «Музыка»"); st(); npPaint(); if (playing) npWake(); }
        if (viz) { viz.data(vis); if (npd) viz.track(npd.art || "", npd.title || ""); }
        if (autoOn && playing && (performance.now() - autoAt) / 1000 > (msub === "wx" ? 12 : e > 0.55 && e > avg * 1.8 ? 26 : 48)) autoNext();
        if (msub === "wx") { /* погода держится ~12 с, потом «Сама» выберет вид */ }
        else if (cvOn()) { /* обложка в рамке — холст sceneviz.js сам следит за треком */ }
        else if (msub === "cover" && npd && npd.art) cover();          // обложка держится, пока играет трек; новый трек — новая
        else if (msub === "eq" || msub === "plasma") { if (!viz) { msub = "img"; view(true); } }
        else if (msub === "space") {
          // «Космос» — плавно, без разлётов (владелец 01.12: «плавные, рандомные, не повторяющиеся… завораживали»)
          if (since > (playing ? 22 : 30)) cosmo(pick(["soft", "swirl", "soft"]));
        } else {
          if (msub === "cover" && coverShown) coverShown = "";
          const set = avail("music");
          // смена образа: раз в ~18 с, а на сильной доле после тихого места — сразу, разлётом
          if (playing && since > 7 && e > 0.55 && e > avg * 1.9) show(pick(set, cur), "burst");
          else if (since > (playing ? 18 : 26)) show(pick(set, cur), playing ? "swirl" : "soft");
        }
      } else if (mode === "calm") {
        stage.setLevel(0.06 + 0.04 * Math.sin(t * 0.7));
        if (since > 22) { if (VZ && Math.random() < 0.35) cosmo("soft"); else show(pick(avail("calm"), cur), ["soft", "sweep"][Math.floor(Math.random() * 2)]); }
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
      const phone = /Android|iPhone|iPad/i.test(navigator.userAgent || ""), big = Math.min(host.clientWidth, host.clientHeight) > 600, hq = !phone && !!(root.Holo._fine && root.Holo._fine());
      stage = new root.Morph.Stage(cv, { count: opt.full ? (phone ? 60000 : hq ? 90000 : 120000) : big ? (hq ? 64000 : 80000) : 42000, hq, fps: phone ? 30 : 45, glow: 1,
        autoRotate: 0.35, interactive: true, touch: false, zoom: false, bg: [0, 0, 0] });   // вертеть мышью и пальцем (владелец 01.12); масштаб — свой, ниже
    } catch (e) { cv.remove(); say.remove(); np.remove(); host.classList.remove("sc-host"); return null; }
    stage.onSlow = root.Holo._slow;
    cv.classList.add("sc-st");
    // плазма не справилась с видеокартой (кадр чёрный) — кнопка уходит, вместо неё «Космос»
    const plzGone = () => { const b = np.querySelector('.sub[data-s="plasma"]'); if (b) b.hidden = true;
      if (msub === "plasma") { msub = "space"; keySet("dw.scene.msub", "space"); if (mode === "music") { view(true); hint("Плазма на этой видеокарте не рисуется — показываю «Космос»"); } npPaint(); } };
    if (VZ) try { viz = VZ.create(host, (what) => { if (what === "plasma") plzGone(); }); if (!viz.plasmaOk) plzGone(); } catch (e) { viz = null; }
    /* масштаб (владелец 01.12: «стоит ли делать зум? в исходной программе он был»): колесо и два пальца — множитель поверх
       того, что задаёт сценарий (камера, «уместить в окно»); новый режим — снова как задумано */
    {
      const sz = stage.setZoom.bind(stage), cam = stage.camera.bind(stage);
      stage.setZoom = (z) => { zb = +z || 1; sz(zb * uz); };
      stage.camera = (c) => { cam(c ? Object.assign({}, c, { zoom: (c.zoom || 1) * uz }) : c); if (!c) sz(zb * uz); };
      const zoomTo = (k) => {
        const old = uz; uz = Math.max(0.5, Math.min(2.6, k)); if (uz === old) return;
        if (stage.camT) stage.camT.zoom *= uz / old; else sz(zb * uz);
      };
      host.addEventListener("wheel", (e) => {
        if (e.target.closest(".sc-np,.sc-pick,.sc-menu,.sc-how") || e.ctrlKey) return;
        e.preventDefault(); zoomTo(uz * Math.exp(-e.deltaY * (e.deltaMode === 1 ? 0.05 : 0.0015)));
      }, { passive: false });
      const tp = new Map(); let pinch = 0;
      const span = () => { const [a, b] = [...tp.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
      host.addEventListener("pointerdown", (e) => { if (e.pointerType === "touch") { tp.set(e.pointerId, { x: e.clientX, y: e.clientY }); if (tp.size === 2) pinch = span(); } });
      host.addEventListener("pointermove", (e) => {
        if (!tp.has(e.pointerId)) return; tp.set(e.pointerId, { x: e.clientX, y: e.clientY });
        if (tp.size === 2 && pinch > 0) { const d = span(); zoomTo(uz * d / pinch); pinch = d; }
      });
      const up = (e) => { tp.delete(e.pointerId); if (tp.size < 2) pinch = 0; };
      host.addEventListener("pointerup", up); host.addEventListener("pointercancel", up);
      // образ вертят (владелец 01.12: «в оригинале можно было вертеть изображения… это давало интерактив»): потянули —
      // это поворот, а не нажатие (в «Радаре» нажатие открывает статью)
      let down = null, turned = false;
      cv.addEventListener("pointerdown", (e) => { down = [e.clientX, e.clientY]; turned = false; cv.classList.add("turning"); });
      cv.addEventListener("pointermove", (e) => { if (down && Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 6) turned = true; });
      const end = () => { down = null; cv.classList.remove("turning"); };
      cv.addEventListener("pointerup", end); cv.addEventListener("pointercancel", end);
      host.addEventListener("click", (e) => { if (turned && e.target === cv) { e.stopImmediatePropagation(); turned = false; } }, true);
    }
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
        if (viz) viz.destroy(); clearTimeout(pauseT);
        cv.remove(); say.remove(); np.remove(); clearTimeout(npIdle); host.classList.remove("sc-host", "np", "vz"); host.removeEventListener("pointermove", npWake);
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
