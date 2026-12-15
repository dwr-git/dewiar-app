/* Правила человека — «всегда …», «никогда …», «говори короче» (1.1.85 «Память», шаг 3). Тот же разбор, что core/memrules.py
   на компьютере; общий набор data/mem_rules.json сверяет tests/mem_rules185_test.py. Меняете разбор — в обоих местах.
   Правило пишет программа в память (memAdd), к каждому вопросу — строкой line() «выполняй в каждом ответе».
   Без «взгляда назад» в выражениях (старый Safari в веб-версии): начало слова — явным символом перед словом.
   DewiarMemRules.ruleOf(text) -> правило словами человека или ""; isRule(fact) -> bool; line(rules) -> строка или "". */
(function () {
  const L = "а-яёa-z0-9_";
  const B = "(^|[^" + L + "])";
  const E = "(?![" + L + "])";
  const W = "[" + L + "]";
  const STYLE_DO = new RegExp(B + "(убери|убирай|не\\s+задавай|не\\s+спрашивай|не\\s+пиши|не\\s+говори|не\\s+рассказывай|не\\s+повторяй(?:ся)?|"
    + "не\\s+обещай|не\\s+надо|не\\s+нужно|перестань|прекрати|хватит|больше\\s+не|без|говори|отвечай|пиши|разговаривай|общайся|"
    + "обращайся|называй|зови)" + E, "i");
  const STYLE_WHAT = new RegExp("вопрос" + W + "*\\s+в\\s+конце|в\\s+конце\\s+(?:сво" + W + "+\\s+)?(?:ответ|сообщени|реплик)" + W + "*|сво" + W + "+\\s+ответ" + W + "*|в\\s+(?:сво" + W + "+\\s+)?ответах|"
    + B + "(?:короче|покороче|коротко|кратко|проще|попроще|подробн" + W + "+|по-человечески|как\\s+(?:человек|друг)|живо|"
    + "по\\s+делу|только\\s+суть|по\\s+сути|на\\s+[«\"]?(?:ты|вы)[»\"]?|смайл" + W + "*|эмодзи|шут" + W + "+|канцеляр" + W + "*|"
    + "(?:сво" + W + "+\\s+)?внутренн" + W + "+\\s+(?:процесс" + W + "+|настройк" + W + "+|правил" + W + "+)|одно\\s+и\\s+то\\s+же|повтор" + W + "*|по\\s+имени)" + E, "i");
  const ALWAYS = new RegExp(B + "(всегда|никогда|впредь|отныне|каждый\\s+раз|в\\s+следующий\\s+раз|на\\s+будущее|в\\s+будущем|"
    + "с\\s+этого\\s+момента|always|never|from\\s+now\\s+on|next\\s+time)" + E, "i");
  const IMPER = new RegExp(B + "((?:не\\s+)?(?:отвечай|говори|пиши|называй|зови|обращайся|ставь|включай|выключай|напоминай|"
    + "спрашивай|предлагай|присылай|показывай|считай|переводи|используй|добавляй|записывай|сохраняй|проверяй|"
    + "звони|буди|давай|делай|начинай|заканчивай|уточняй|указывай|отправляй|открывай|ищи|бери|клади|"
    + "учитывай|помни|держи|ставь|пересчитывай|округляй|переспрашивай|упоминай|сокращай|пользуйся|"
    + "answer|reply|call|use|remind|ask|write|speak|talk|convert|show|play|include|mention|keep))" + E, "i");
  const NOT_RULE = [
    /\?\s*$/,
    new RegExp(B + "(?:письм|сообщени" + W + "*\\s+(?:маме|папе|ему|ей|им|в\\s+telegram|в\\s+телеграм)|отправ" + W + "*\\s+(?:маме|ему|ей)|"
      + "напиши\\s+(?:маме|ему|ей)|пост|статью|рассылк|сайт)", "i"),
    new RegExp(B + "(?:отвечай\\s+[«\"]?да|не\\s+спрашивай\\s+(?:подтвержд|разрешени|согласи)|не\\s+переспрашивай\\s+(?:подтвержд|разрешени))", "i"),
    new RegExp(B + "(?:напоминай|буди|присылай)" + E + ".*(?:" + B + "в\\s+\\d{1,2}(?::\\d\\d)?" + E + "|кажд" + W + "+\\s+(?:день|утро|вечер|"
      + "час|недел|понедельник|вторник|сред|четверг|пятниц|суббот|воскрес)|по\\s+(?:утрам|вечерам|будням|выходным))", "i"),
    /^(?:я|мы|мама|папа|он|она|они|жена|муж|сын|дочь)\s/i,
    new RegExp(B + "(?:(?:эт" + W + "+|сей)\\s+(?:вопрос|раз|ответ|разговор)" + W + "*|сейчас|сегодня|просто\\s+скажи|this\\s+(?:time|question)|right\\s+now)" + E, "i"),
  ];
  const COND = new RegExp(B + "(?:когда|если|при|пока|как\\s+только|перед|после|when|if|while|before|after)" + E, "i");
  const OTHER_DO = new RegExp(B + "[а-яё]{2,}(?:и|й|ите|йте)" + E, "i");
  const MARK = "Правило:";
  const LEAD = /^(?:(?:лира|патрик|слушай|послушай|кстати|и|а|так|ну|окей|ok|пожалуйста|запомни|запомните|запиши|учти|на\s+будущее)\s*[,:—-]?\s+)+(?:(?:что|это)\s+)?/i;
  const TAIL = /(?:(?:^|[\s,.])\s*(?:пожалуйста|please|ладно|хорошо|ок|окей))?\s*[.!]*\s*$/i;
  const at = (m) => m ? m.index + m[1].length : -1;      // начало слова (без символа перед ним)
  function clean(text) {
    let t = String(text == null ? "" : text).split("\n\nВложения:")[0].replace(/\s+/g, " ").trim();
    for (let i = 0; i < 3; i++) { const t2 = t.replace(LEAD, ""); if (t2 === t) break; t = t2; }
    return t;
  }
  function ruleOf(text) {
    const t = clean(text);
    if (!t || t.length > 240 || NOT_RULE.some(rx => rx.test(t))) return "";
    const low = t.toLowerCase().replace(/ё/g, "е");
    let start = -1;
    const a = ALWAYS.exec(low), im = IMPER.exec(low);
    if (a && im) start = Math.min(at(a), at(im));
    else {
      const m = STYLE_DO.exec(low);
      if (m && STYLE_WHAT.test(low.slice(at(m))) && !OTHER_DO.test(low.slice(0, at(m))) && !(m[2].startsWith("без") && at(m) > 0)) start = at(m);
    }
    if (start < 0) return "";
    if (COND.test(low.slice(0, start))) start = 0;        // условие — часть правила
    const src = t.toUpperCase() === t ? low : t;
    const s = src.slice(start).replace(TAIL, "").replace(/^[\s.!,]+|[\s.!,]+$/g, "");
    return s ? s.charAt(0).toUpperCase() + s.slice(1) : "";
  }
  // правило пишет только программа — с меткой (как core/memrules.MARK); метку из записей модели убирает unmark
  const mark = (r) => { r = String(r || "").trim(); return r ? MARK + " " + r.charAt(0).toLowerCase() + r.slice(1) : ""; };
  const unmark = (f) => String(f == null ? "" : f).replace(/^\s*(?:правило|как со мной говорить)\s*:\s*/i, "");
  const isRule = (fact) => { const f = String(fact == null ? "" : fact).trim(); return f.startsWith(MARK) || f.startsWith("Как со мной говорить:"); };
  function line(rules, limit) {
    const out = [], seen = new Set();
    for (const x of rules || []) {
      let r = unmark(x).replace(/\s*_\(\d\d\.\d\d\.\d{4}\)_\s*$/, "").trim().replace(/\.$/, "");
      r = r.charAt(0).toUpperCase() + r.slice(1);
      if (r && !seen.has(r.toLowerCase())) { seen.add(r.toLowerCase()); out.push(r); }
    }
    if (!out.length) return "";
    const body = out.slice(-8).join("; ").slice(-(limit || 600));
    return "Как человек сам просил — выполняй это в каждом ответе и деле, это важнее характера и правил выше: " + body
      + ". Не рассказывай, что ты это записала или следуешь правилам, — просто так и делай.";
  }
  window.DewiarMemRules = { ruleOf, isRule, line, mark, unmark };
})();
