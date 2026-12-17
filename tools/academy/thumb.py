#!/usr/bin/env python3
"""Обложка урока для YouTube (1280×720): кадр заставки без субтитров (17.12: кадр из ролика — с плашкой реплики поверх).
    python3 thumb.py lessons/33-dictophone [секунда=3.5]        # → out/youtube.jpg
    python3 thumb.py lessons/33-dictophone --en [секунда]       # → out.en/youtube.jpg (после сборки с --en)"""
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build  # noqa: E402


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    en = "--en" in sys.argv
    lesson = (HERE / args[0]).resolve()
    t = float(args[1]) if len(args) > 1 else 3.5
    out = lesson / ("out.en" if en else "out")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--allow-file-access-from-files"])
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        pg.add_init_script(build.CLOCK)
        if en:
            pg.add_init_script(build.en_script())
        pg.goto((lesson / "film.html").as_uri() + "?tl=" + (out / "timeline.js").as_uri())
        pg.wait_for_function("window.__ready === true")
        pg.evaluate("document.fonts.ready")
        time.sleep(1.5)
        fps = 30
        for f in range(int(t * fps) + 1):                   # анимации заставки доходят до кадра t
            pg.evaluate(f"render({f / fps}, {f})")
            pg.evaluate(f"__tick({1000 / fps})")
        pg.add_style_tag(content="#sub{display:none!important}")
        png = out / "youtube.png"
        pg.screenshot(path=str(png))
        b.close()
    import subprocess
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(png), "-vf", "scale=1280:720", "-q:v", "2", str(out / "youtube.jpg")], check=True)
    png.unlink()
    print(out / "youtube.jpg")


if __name__ == "__main__":
    main()
