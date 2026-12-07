"""Build the Qahwa Baladi menu page.  Usage: python3 build.py <outdir>

Photos: a PNG named <item id>.png in photos/ next to this file is converted to
<outdir>/img/<id>.webp (large) and <outdir>/img/t/<id>.webp (thumbnail). When photos/ has no
file for an item, the photo already in <outdir>/img is kept, so a rebuild into the published
folder never loses photos.

How large a photo is shown: the café's Orderking photos are only 150 px, enlarged 8x here, so
they are shown small enough to stay sharp (ZOOM). A real photo listed in menu.REAL_PHOTOS is
shown larger (REAL).
"""
import sys, pathlib, html, shutil, json
from PIL import Image
from menu import load, REAL_PHOTOS

HERE = pathlib.Path(__file__).resolve().parent
OUT = pathlib.Path(sys.argv[1]).resolve()
(OUT / "img/t").mkdir(parents=True, exist_ok=True)
(OUT / "fonts").mkdir(exist_ok=True)

BIG, THUMB = 960, 168
SR = 8        # photos/ holds the café's Orderking photos enlarged 8x: their real size is 150 px at most
ZOOM = 1.5    # an enlarged photo is shown at 1.5 CSS px per real pixel (4.5 screen pixels on a 3x phone);
              # shown any larger it looks blurred, which is what "pixelated" on the phone was
REAL = 300    # a real, full-size photo (menu.REAL_PHOTOS) is shown this many CSS px on its long side
SIZES = HERE / "data/photos.json"   # [width, height, shown width in CSS px] of every published photo
sizes = json.loads(SIZES.read_text(encoding="utf-8")) if SIZES.exists() else {}


def on_white(im):
    """True when all four corners are near white (a product shot on white)."""
    w, h = im.size
    k = max(4, min(w, h) // 20)
    for box in ((0, 0, k, k), (w - k, 0, w, k), (0, h - k, k, h), (w - k, h - k, w, h)):
        px = im.crop(box).resize((1, 1), Image.BOX).getpixel((0, 0))
        if min(px) < 238:
            return False
    return True


def photo(i):
    """Write the large photo and the square thumbnail; return [w, h, shown width] or None."""
    src = HERE / "photos" / ("%d.png" % i)
    big, th = OUT / "img" / ("%d.webp" % i), OUT / "img/t" / ("%d.webp" % i)
    if not src.exists():
        # no source photo here (a fresh clone has none): keep the photo that is already published
        if big.exists() and th.exists():
            with Image.open(big) as im:
                w, h = im.size
            known = sizes.get(str(i))
            return known if known and known[:2] == [w, h] else [w, h, round(min(ZOOM * 150, max(w, h) / 3) * w / max(w, h))]
        return None
    im = Image.open(src).convert("RGB")
    white = on_white(im)
    if white:
        # a product on white: trim the empty margin so the product itself fills the photo
        ink = im.convert("L").point(lambda v: 255 if v < 244 else 0).getbbox()
        if ink:
            pad = int(max(ink[2] - ink[0], ink[3] - ink[1]) * 0.03)
            im = im.crop((max(0, ink[0] - pad), max(0, ink[1] - pad), min(im.width, ink[2] + pad), min(im.height, ink[3] + pad)))
    w, h = im.size
    long_css = REAL if i in REAL_PHOTOS else max(120, round(ZOOM * max(w, h) / SR))
    b = im.copy()
    b.thumbnail((BIG, BIG), Image.LANCZOS)
    assert max(b.size) >= 3 * long_css or i in REAL_PHOTOS, "photo %d would look blurred: %s shown at %d" % (i, b.size, long_css)
    b.save(big, "WEBP", quality=80, method=6)
    if white:
        # centre the trimmed product on a white square
        side = int(max(w, h) * 1.08)
        sq = Image.new("RGB", (side, side), "white")
        sq.paste(im, ((side - w) // 2, (side - h) // 2))
    else:
        side = min(w, h)
        sq = im.crop(((w - side) // 2, (h - side) // 2, (w - side) // 2 + side, (h - side) // 2 + side))
    sq.resize((THUMB, THUMB), Image.LANCZOS).save(th, "WEBP", quality=76, method=6)
    sizes[str(i)] = [b.size[0], b.size[1], round(long_css * b.size[0] / max(b.size))]
    return sizes[str(i)]


E = lambda s: html.escape(s, quote=True)
sections = load()
chips, secs, shown, no_photo = [], [], 0, []
for s in sections:
    chips.append('<a class="chip" href="#%s" data-sec="%s">%s</a>' % (s["slug"], s["slug"], E(s["chip"])))
    rows = ['  <section class="sec" id="%s" aria-labelledby="h-%s">' % (s["slug"], s["slug"]),
            '    <h2 id="h-%s">%s</h2>' % (s["slug"], E(s["title"]))]
    for g in s["groups"]:
        if g["sub"]:
            rows.append('    <h3 class="sub">%s</h3>' % E(g["sub"]))
        rows.append('    <ul class="items">')
        for it in g["items"]:
            ph = photo(it["id"])
            if ph:
                ph = "%dx%dx%d" % tuple(ph)
                th = '<img class="th" src="img/t/%d.webp" width="56" height="56" alt="" loading="lazy" decoding="async">' % it["id"]
            else:
                th = '<span class="th th0" aria-hidden="true"></span>'
                no_photo.append(it["id"])
            price = str(it["price"]).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
            rows.append('      <li class="it" data-id="%d" data-p="%d"%s data-s="%s"><button class="row" type="button" aria-expanded="false">%s<span class="nm">%s</span><span class="pr">%s</span></button></li>'
                        % (it["id"], it["price"], (' data-ph="%s"' % ph) if ph else "", E((g["sub"] + " " + s["title"]).strip()), th, E(it["name"]), price))
            shown += 1
        rows.append("    </ul>")
    rows.append("  </section>")
    secs.append("\n".join(rows))

page = (HERE / "tpl.html").read_text(encoding="utf-8")
for key, val in (("__CHIPS__", "".join(chips)), ("__SECTIONS__", "\n".join(secs))):
    assert page.count(key) == 1, key
    page = page.replace(key, val)
assert "__" not in page.split("<script>")[0].replace("__proto__", ""), "unfilled placeholder"
assert 'Date.parse("' not in page  # tools/lock.py locks any page that has one
(OUT / "index.html").write_text(page, encoding="utf-8")
SIZES.write_text(json.dumps(sizes, sort_keys=True, separators=(",", ":")), encoding="utf-8")
for f in ("fonts/rakkas-arabic.woff2", "fonts/readex-arabic.woff2", "fonts/readex-latin.woff2"):
    shutil.copyfile(HERE / f, OUT / f)
shutil.copyfile(HERE / "logo/emblem.svg", OUT / "emblem.svg")
for f in ("icon-64.png", "icon-180.png"):
    if (HERE / "logo" / f).exists():
        shutil.copyfile(HERE / "logo" / f, OUT / f)
size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file())
print("built %s: %d items shown, %d without photo %s, index %.0f KB, folder %.1f MB"
      % (OUT, shown, len(no_photo), no_photo, len(page.encode()) / 1024, size / 1e6))
