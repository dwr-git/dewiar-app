"""№1394 (09.12): «мобильная версия после привязки к компьютеру сразу зависает при открытии и даже не даёт обновиться». С
компьютера пришло ~9000 кусков «Моих файлов» (8667 файлов в папках Знаний: «отправлено 1500… 2192… 2111… 3181»), и на каждый
кусок телефон читал оглавление docs.json из файла и писал его целиком заново — квадрат от числа файлов на главном потоке.
Слой: оглавление в памяти, на диск — одним разом после пачки (и при уходе в фон); большая пачка обмена отдаёт экран.
Проверка: 3000 кусков через syncApply — оглавление пишется не на каждый кусок, быстро, файлы целы после «перезапуска»."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


www = Path(tempfile.mkdtemp()) / "www"
subprocess.run(["bash", str(ROOT / "android/tools/www_assemble.sh"), str(www)], check=True, capture_output=True)
from playwright.sync_api import sync_playwright  # noqa: E402
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    pg = b.new_page(viewport={"width": 393, "height": 820}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("https://**", lambda r: r.abort())
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(900)
    r = pg.evaluate("""async () => {
      let writes = 0; const orig = fileSave;
      window.fileSave = (n, t) => { if (n === "docs.json") writes++; return orig(n, t); };
      const z = btoa(String.fromCharCode(...new Uint8Array(await new Response(new Blob([JSON.stringify(["кусок текста"])]).stream()
        .pipeThrough(new CompressionStream("deflate"))).arrayBuffer())));
      const t0 = performance.now();
      for (let f = 0; f < 1500; f++) for (let i = 0; i < 2; i++) {
        const id = (f.toString(16).padStart(6, "0") + "abcdef").slice(0, 12);
        syncApply({ kind: "doc", id: id + "." + i, data: { name: "Договор " + f + ".doc", path: "E:/Договора/" + f + ".doc", mtime: 1000 + f, size: 100, n: 2, z } });
      }
      const ms = performance.now() - t0, during = writes;
      await new Promise(r => setTimeout(r, 500));
      const after = writes, n1 = docList().length;
      DOCX = null;                                       // «перезапуск»: оглавление — с диска
      const n2 = docList().length;
      return { ms, during, after, n1, n2 };
    }""")
    ok(r["during"] == 0 and r["after"] == 1, f"3000 кусков — оглавление на диск один раз после пачки, а не на каждый: {r['during']} → {r['after']}")
    ok(r["ms"] < 4000, f"3000 кусков применяются быстро: {r['ms']:.0f} мс")
    ok(r["n1"] == 1500 and r["n2"] == 1500, f"все 1500 файлов видны и после перезапуска: {r['n1']} / {r['n2']}")
    src = (ROOT / "android/www-src/app/16-sync.js").read_text(encoding="utf-8")
    ok("if (docTimer) docFlush();" in src and src.index("if (docTimer) docFlush();") < src.index("save();", src.index("if (docTimer) docFlush();")),
       "обмен пишет оглавление раньше, чем помечает куски полученными")
    ok('it.kind === "doc" && ++nIt % 150 === 0) await new Promise' in src, "большая пачка «Моих файлов» отдаёт экран (только на кусках файлов)")
    ok(not errs, f"без ошибок JavaScript: {errs[:2]}")
    b.close()
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
