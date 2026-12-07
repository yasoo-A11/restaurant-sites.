"""Qahwa Baladi menu: sections, sub-groups and name fixes.

Source of truth for items and prices is data/products.json (the café's own
Orderking menu, fetched 2026-12-07). This file only decides how the items are
arranged and corrects obvious typing mistakes in names. Every source item must
appear exactly once here, or in HIDDEN.
"""
import json, pathlib

HERE = pathlib.Path(__file__).resolve().parent

# Typing mistakes fixed in item names (source id -> corrected name).
FIX = {
    8: "زنجبيل",                     # زنجييل
    12: "نسكافيه بلاك",              # نسكافية بلاك
    13: "نسكافيه حليب",              # نسكافيةحليب
    18: "لاتيه",                     # لاتية
    64: "شيشة مكس",                  # شيشه مكس
    76: "كوفي ميكس",                 # كوفس ميكس
    82: "ايس سبانش لاتيه",           # ايس سبنش لاتيه
    83: "قهوة بندق",                 # قهوه بندق
    89: "شاي بالليمون",              # شاي باليمون
    94: "ايس وايت موكا",             # ايس وابت موكا
    107: "ايس كابتشينو",             # ايس كابيتشينو
    112: "جوافة بالليمون",           # جوافة باليمون
    129: "ميلك تشيك كراميل",         # مبلك تشيك كراميل
    130: "ميلك تشيك فراولة",         # ميلك تسيك فراولة
    131: "ميلك تشيك شوكلت",          # مبلك تشيك شوكلت
    132: "ميلك تشيك مانجا",          # مبلك تشيك مانجا
    140: "سندوتش كفتة",              # سندونش كفنة
    201: "قرفة فانيليا لاتيه ماتشا",  # قرفة فنيليا لاتيه ماتشا
    212: "ليمون ماتشا سباركلينج",    # ليمون ماتشا سباراكلينج
}

# Not shown: a zero-price placeholder the till uses for free-text additions.
HIDDEN = {91}

# Item ids whose photos/<id>.png is a real, full-size photo (not an enlarged 150 px Orderking
# thumbnail). build.py shows these larger.
REAL_PHOTOS = set()

# (slug, section title, chip label, [(sub-heading or "", [ids...]), ...])
MENU = [
    ("qahwa", "قهوة ومشروبات مميزة", "قهوة", [
        ("شاي", [1, 89, 78, 3, 2, 69]),
        ("أعشاب ومشروبات سخنة", [4, 5, 6, 8, 221, 137, 99, 7, 217, 15, 14, 100, 101]),
        ("قهوة", [9, 10, 11, 83, 76, 12, 13]),
        ("إسبريسو ولاتيه", [16, 17, 219, 22, 97, 96, 95, 20, 21, 18, 19, 135, 23, 102, 103, 98]),
        ("قهوة باردة", [81, 138]),
    ]),
    ("asir", "عصائر فريش", "عصائر", [
        ("", [27, 28, 29, 25, 26, 24, 84, 114, 79, 48]),
        ("مكس", [119, 113, 112, 85, 115, 87, 121, 120]),
        ("بالحليب", [139, 111, 110]),
        ("سموزي", [34, 35, 36, 37, 38, 39, 40, 116, 117, 118]),
    ]),
    ("cocktail", "كوكتيل", "كوكتيل", [
        ("", [33, 31, 125, 126, 127]),
        ("موخيتو", [73, 90, 123, 124]),
        ("قهوة باردة", [80, 136, 106, 107, 82, 94, 104, 105, 108, 109]),
        ("ميلك شيك", [32, 128, 129, 130, 131, 132, 133, 134]),
        ("زبادي", [67, 68]),
    ]),
    ("barda", "مشروبات باردة", "مشروبات باردة", [
        ("", [49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 74, 75, 216, 61]),
    ]),
    ("shisha", "شيشة", "شيشة", [
        ("", [63, 220, 62, 64]),
        ("إضافات", [222, 223]),
    ]),
    ("akl", "أكل", "أكل", [
        ("", [45, 47, 140, 46, 144, 145, 141, 142, 143, 86, 43, 44]),
        ("إضافات", [146]),
    ]),
    ("boba", "بوبا", "بوبا", [
        ("ميلك تي", [147, 149, 150, 151, 179, 181, 176]),
        ("لاتيه وشوكولاتة", [156, 157, 158, 148, 159, 160, 180]),
        ("فواكه", [153, 155, 154, 161, 152, 186, 182, 184, 187, 185, 188, 183]),
        ("صودا", [162, 163, 165, 164, 166, 189, 191, 190]),
        ("تشيك", [167, 168, 169, 170, 171, 172]),
        ("زبادي", [196, 198, 197]),
        ("ماتشا", [173, 174, 194, 192, 193, 175, 195]),
        ("إضافات", [177, 178]),
    ]),
    ("matcha", "ماتشا", "ماتشا", [
        ("لاتيه", [199, 200, 201, 214, 215]),
        ("فواكه", [210, 211, 202, 205, 204, 203, 206, 212, 208, 209, 207]),
        ("إضافات", [213]),
    ]),
    ("extra", "إضافات", "إضافات", [
        ("", [224, 88, 218]),
    ]),
]

AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def ar(n):
    """Number or text with Western digits -> Arabic-Indic digits."""
    return str(n).translate(AR_DIGITS)


def source():
    """Source items keyed by int id: {id: {"name", "price", "group"}}."""
    raw = json.loads((HERE / "data/products.json").read_text(encoding="utf-8"))["data"]
    out = {}
    for p in raw:
        price = float(p["price"])
        assert price == int(price), p
        assert p["price"] == p["dineinprice"] == p["takeawayprice"], p
        assert p["active"] == "1" and p["deleted_at"] is None, p
        out[int(p["id"])] = {"name": " ".join(p["name"].split()), "price": int(price), "group": int(p["productgroupid"])}
    return out


def load():
    """Sections ready to render, after checking nothing was lost or doubled."""
    src = source()
    seen = []
    sections = []
    for slug, title, chip, groups in MENU:
        gs = []
        for sub, ids in groups:
            items = []
            for i in ids:
                s = src[i]
                items.append({"id": i, "name": ar(FIX.get(i, s["name"])), "price": s["price"], "src_name": s["name"]})
                seen.append(i)
            gs.append({"sub": sub, "items": items})
        sections.append({"slug": slug, "title": title, "chip": chip, "groups": gs, "count": sum(len(g["items"]) for g in gs)})
    assert len(seen) == len(set(seen)), "an item is listed twice: %s" % sorted(i for i in set(seen) if seen.count(i) > 1)
    missing = set(src) - set(seen) - HIDDEN
    assert not missing, "items missing from MENU: %s" % sorted(missing)
    assert not (set(seen) & HIDDEN), "a hidden item is listed"
    assert not (set(FIX) - set(src)), "FIX names an unknown id"
    return sections


if __name__ == "__main__":
    S = load()
    src = source()
    print("source items:", len(src), "| shown:", sum(s["count"] for s in S), "| hidden:", sorted(HIDDEN))
    for s in S:
        print("\n== %s (%d)" % (s["title"], s["count"]))
        for g in s["groups"]:
            print("  -- %s" % (g["sub"] or "(no sub-heading)"))
            for it in g["items"]:
                mark = "  *fixed from: %s" % it["src_name"] if it["id"] in FIX else ""
                print("     %3d  %-28s %4d%s" % (it["id"], it["name"], it["price"], mark))
