"""Render the favicon and home-screen icon from the emblem (run once; needs Playwright)."""
import pathlib
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent
svg = (HERE / "logo/emblem.svg").read_text(encoding="utf-8").replace("<path ", '<path fill="#2c190f" ')
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, size, radius in (("icon-64.png", 64, 14), ("icon-180.png", 180, 0)):
        pg = b.new_page(viewport={"width": size, "height": size})
        pg.set_content('<body style="margin:0;background:transparent"><div style="width:%dpx;height:%dpx;border-radius:%dpx;background:#e9b53a;display:grid;place-items:center"><div style="width:80%%">%s</div></div>' % (size, size, radius, svg))
        pg.screenshot(path=str(HERE / "logo" / name), omit_background=True)
        pg.close()
    b.close()
print("icons written")
