# Qahwa Baladi menu (قهوة بلدي)

The café's own menu page, published at `qahwa-baladi/`. It is not a demo: it has no
expiry, and `qahwa-baladi` is listed in `paid.txt` so `tools/lock.py` never touches it.

## Files

- `data/products.json`, `data/categories.json`, `data/settings.json` — the café's menu as
  fetched from its Orderking QR menu on 2026-12-07 (items and prices come only from here).
- `menu.py` — how the items are arranged (sections, sub-groups), the list of corrected
  names (`FIX`) and hidden items (`HIDDEN`). It refuses to build if an item is missing
  or listed twice. `python3 menu.py` prints the whole menu.
- `tpl.html` — the page (styles and script inline). `build.py` fills in the sections.
- `build.py` — `python3 tools/qahwa-baladi/build.py qahwa-baladi` rebuilds the page in place.
- `icons.py` — re-renders the favicon/home-screen icon from `logo/emblem.svg` (needs Playwright).
- `test.py` — checks every item and price against `data/products.json` and clicks every
  control at phone and desktop sizes: `python3 tools/qahwa-baladi/test.py [url]` (needs
  Playwright; about 6 minutes; default url is the live page).
- `fonts/` — Rakkas (headings, prices) and Readex Pro (text), self-hosted.

## Changing the menu

- A price or name changed, or an item was added/removed: update `data/products.json`
  (re-download from the Orderking API or edit by hand), place any new id in `MENU` in
  `menu.py`, then run the build command above.
- A new photo: save it as `photos/<item id>.png` next to `build.py` and rebuild.
- The page must never contain a `Date.parse("…")` call: `tools/lock.py` treats that as a
  demo expiry. The build checks for it.
