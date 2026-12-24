"""docs/images/front-page-rating.webp: the front page's overall rating (English tasks), as README shows it.

    .venv/bin/python -m ai_serve_benchmark serve --results results --port 8111 &        # from the repository root
    .venv/bin/python scripts/shot_front_page.py http://127.0.0.1:8111/ /tmp/front.png
    then convert to WebP (Pillow): Image.open(png).convert("RGB").save(webp, "WEBP", quality=88, method=6)

The page's column is 46rem; for the picture it is widened to 58rem so the memory column shows (the content is the
same). Display names and sizes come from results/extra.json."""
import sys

from playwright.sync_api import sync_playwright

url, out = sys.argv[1], sys.argv[2]
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1200, "height": 1400}, device_scale_factor=1, color_scheme="light",
                    locale="en-US")
    pg.goto(url, wait_until="load", timeout=180000)
    pg.add_style_tag(content="main { max-width: 58rem !important; }")
    pg.wait_for_timeout(1500)
    box = pg.evaluate("""() => {
      const all = [...document.querySelectorAll('body *')];
      const top = all.find(e => e.children.length < 6 && /^\\s*Tasks asked in/.test(e.innerText || ''));
      const note = all.filter(e => /^Not measured and therefore counted as 0/.test((e.innerText || '').trim())).pop();
      const table = [...document.querySelectorAll('table')].find(x => /Tokens per answer/.test(x.innerText));
      const t = top.getBoundingClientRect(), n = note.getBoundingClientRect(), r = table.getBoundingClientRect();
      const left = Math.min(t.left, n.left, r.left) - 16, right = Math.max(n.right, r.right) + 16;
      return {x: left, w: right - left, y: t.top + window.scrollY - 8, bottom: n.bottom + window.scrollY + 8};
    }""")
    pg.screenshot(path=out, full_page=True,
                  clip={"x": box["x"], "y": box["y"], "width": box["w"], "height": box["bottom"] - box["y"]})
    b.close()
