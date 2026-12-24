"""Generate the synthetic Marzouk catalogue.

Run `python -m app.seed` to rebuild data/seed.json from scratch. The generator
is deterministic: the same MASTER_SEED always produces the same bytes, so the
committed seed file can be audited and regenerated rather than trusted.

Everything in the output is invented: brands, product names, model codes,
descriptions, reviews and prices. No real product, brand or photograph is used.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import unicodedata
from datetime import date, timedelta
from pathlib import Path

from .catalogue_data import CATEGORIES

MASTER_SEED = 20261224
GENERATED_AT = "2026-12-20T09:00:00+02:00"
CURRENCY = "EGP"

FIRST_NAMES = [
    "Nour", "Mariam", "Youssef", "Salma", "Karim", "Hana", "Omar", "Dina",
    "Tarek", "Rania", "Ali", "Farida", "Hesham", "Aya", "Bassem", "Laila",
]
SURNAMES = [
    "El-Sayed", "Hassan", "Mansour", "Fahmy", "Abdel-Rahman", "Kamal", "Rashad",
    "Sabry", "Naguib", "Shoukry", "Zaki", "Barakat",
]

REVIEW_OPENERS = [
    "Exactly what the listing promised.",
    "Second one I have bought.",
    "Arrived two days early and well packed.",
    "Better than the price suggests.",
    "Does the job without any drama.",
    "Small thing, but the finish is lovely.",
    "Bought it as a gift and ended up ordering one for myself.",
    "Held up well after three months of daily use.",
]
REVIEW_MIDDLES = [
    "The {feature} is the part that sold me and it holds up.",
    "I was unsure about the {feature} but it works exactly as described.",
    "The {feature} is genuinely useful, not a bullet point.",
    "Nothing flashy, but the {feature} is done properly.",
]
REVIEW_CLOSERS = [
    "Would buy again.",
    "Four stars only because the packaging was bulky.",
    "Recommended if you want one that lasts.",
    "Good value for what it is.",
    "",
]

PARA_ONE = [
    "The {title} is the kind of {noun_lower} you stop thinking about once it is in place: "
    "{f1_lower}, {f2_lower} and nothing shouting for attention.",
    "{brand} designed the {title} around {f1_lower}, then spent the rest of the budget on "
    "{f2_lower} and {f3_lower}. Nothing in it is decorative.",
    "There is not much theatre to the {title}. It is built around {f1_lower} and "
    "{f2_lower}, and it does the one job it has without asking for maintenance.",
    "The {title} sits in the middle of the {sub_lower} range and earns it: {f1_lower}, "
    "{f2_lower}, and a finish that survives a real week.",
]
PARA_TWO = [
    "It ships in recyclable packaging with a two-year warranty, and every part that wears is "
    "available as a spare.",
    "Finish and size options are listed above; the specification table is the one the factory "
    "publishes, not a marketing rewrite.",
    "We hold it in the Cairo warehouse, so orders placed before 3 pm go out the same day.",
    "If it is not right, the return window is 30 days and the label is on us.",
]
PARA_BOOK = [
    "{pages} pages, {binding_lower}, and a spine that opens flat on a desk.",
    "Set in a readable 11/15 and printed on uncoated stock that does not glare under a lamp.",
    "A staff pick from the {sub_lower} shelf; the reading-group notes are at the back.",
]
BOOK_TITLE_A = [
    "The Salt", "A Quiet", "The Last", "Small", "The Glass", "Every", "The Paper",
    "Northern", "The Borrowed", "Half", "The Long", "Blue",
]
BOOK_TITLE_B = [
    "Orchard", "Arithmetic", "Crossing", "Ledger", "Season", "House of Maps",
    "Ferry", "Inventory", "Garden", "Almanac", "Correspondence", "Hour",
]
BOOK_AUTHORS = [
    "N. Fahmy-Rashad", "Ilan Okafor", "Mira Halvorsen", "T. Abdel-Latif",
    "Sana Qureshi", "Emil Rask", "Yara Moustafa", "Dov Peretz", "Lina Sarkis",
    "Hugo Vantour", "Amal Bouzid", "R. Kestrel",
]

COMMON_SPECS = {
    "electronics": {"Warranty": ["1 year", "2 years"], "In the box": ["Device, USB-C cable, guide", "Device, case, guide"]},
    "home": {"Assembly": ["Flat-pack, 20 min", "No assembly", "Flat-pack, 45 min"], "Care": ["Wipe clean", "Machine washable cover"]},
    "kitchen": {"Dishwasher safe": ["Yes", "No", "Base only"], "Warranty": ["1 year", "2 years", "5 years"]},
    "clothing": {"Care": ["Machine wash 30°", "Machine wash 40°", "Hand wash"], "Origin": ["Portugal", "Egypt", "Turkey"]},
    "books": {"Binding": ["Sewn", "Perfect bound", "Case bound"], "Publisher": ["Marzouk Press", "Salt Harbour Books", "Northline Editions"]},
    "sports": {"Warranty": ["1 year", "2 years"], "Care": ["Wipe clean", "Machine washable"]},
    "toys": {"Safety": ["CE, EN 71", "CE, ASTM F963"], "Batteries": ["Not required", "3 x AA not included"]},
    "beauty": {"Made in": ["Egypt", "France", "Poland"], "Shelf life": ["12 months after opening", "24 months after opening"]},
    "tools": {"Warranty": ["2 years", "Lifetime (hand tools)"], "Case": ["Included", "Not included"]},
    "groceries": {"Storage": ["Cool, dry place", "Refrigerate after opening"], "Origin": ["Egypt", "Greece", "Italy", "Turkey"]},
    "office": {"Recycled content": ["0 %", "80 %", "100 %"], "Warranty": ["1 year", "2 years"]},
    "garden": {"Season": ["All year", "Spring", "Autumn"], "Warranty": ["1 year", "2 years"]},
    "pets": {"Warranty": ["1 year", "2 years"], "Care": ["Machine washable", "Wipe clean"]},
    "automotive": {"Warranty": ["1 year", "2 years"], "Fit": ["Universal", "Model specific"]},
}


def _rng(*parts: object) -> random.Random:
    """A random stream keyed by the parts, so every SKU is independent."""
    key = "|".join(str(p) for p in (MASTER_SEED,) + parts).encode("utf-8")
    return random.Random(int.from_bytes(hashlib.sha256(key).digest()[:8], "big"))


def slugify(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    out = []
    for ch in norm.lower():
        if ch.isalnum():
            out.append(ch)
        elif out and out[-1] != "-":
            out.append("-")
    return "".join(out).strip("-")


def _title_case_feature(feature: str) -> str:
    return feature[:1].upper() + feature[1:]


def _price(rng: random.Random, band: tuple[int, int]) -> int:
    lo, hi = band
    # A log-ish spread so the range feels like a real shelf, not a uniform line.
    span = rng.random() ** 1.7
    value = lo + (hi - lo) * span
    if value < 1000:
        return int(round(value / 5.0) * 5)
    if value < 5000:
        return int(round(value / 10.0) * 10) - 1
    return int(round(value / 50.0) * 50) - 1


def _round_price(value: int) -> int:
    """Prices end in .99 or a round number, the way shelves actually price."""
    if value < 200:
        return max(5, int(round(value / 5.0) * 5) - 1)
    if value < 2000:
        return int(round(value / 10.0) * 10) - 1
    return int(round(value / 50.0) * 50) - 1


def _variant_matrix(rng: random.Random, axes: dict[str, list[str]], base_price: int):
    """Build the variant rows: every combination, each with its own stock."""
    if not axes:
        return [], {"stock": 0}
    names = list(axes)
    combos: list[dict[str, str]] = [{}]
    for name in names:
        combos = [dict(c, **{name: option}) for c in combos for option in axes[name]]
    variants = []
    for combo in combos:
        delta = 0
        for axis, option in combo.items():
            if axis in ("Size", "Storage", "Capacity", "Weight", "Volume", "Pack size", "Pieces"):
                idx = axes[axis].index(option)
                delta += int(base_price * 0.04 * idx)
        roll = rng.random()
        if roll < 0.06:
            stock = 0
        elif roll < 0.22:
            stock = rng.randint(1, 4)
        else:
            stock = rng.randint(8, 60)
        variants.append({
            "option": combo,
            "price": _round_price(base_price + delta),
            "stock": stock,
            "sku": None,
        })
    return variants, {}


def build_product(cat: dict, sub: dict, index: int) -> dict:
    rng = _rng(cat["slug"], sub["name"], index)
    brand = rng.choice(cat["brands"])
    noun = rng.choice(sub["nouns"])
    is_book = cat.get("kind") == "book"

    if is_book:
        title = f"{rng.choice(BOOK_TITLE_A)} {rng.choice(BOOK_TITLE_B)}"
        author = rng.choice(BOOK_AUTHORS)
        display = title
    else:
        modifier = rng.choice(cat["modifiers"])
        model = rng.choice(["", " Pro", " Mini", " II", " X2", " S1", " 2.0"])
        display = f"{brand} {modifier} {noun}{model}"

    sku = f"MZ-{cat['slug'][:2].upper()}{sub['name'][:2].upper()}-{index:04d}{rng.randint(10, 99)}"
    price = _price(rng, sub["price"])
    on_sale = rng.random() < 0.28
    compare_at = _round_price(int(price * rng.uniform(1.12, 1.45))) if on_sale else None

    features = rng.sample(sub["features"], k=min(len(sub["features"]), rng.randint(4, 6)))
    bullets = [_title_case_feature(f) for f in features]

    specs: dict[str, str] = {}
    for key, options in sub["specs"].items():
        specs[key] = rng.choice(options)
    for key, options in COMMON_SPECS.get(cat["slug"], {}).items():
        if key not in specs:
            specs[key] = rng.choice(options)
    if is_book:
        specs["Author"] = author
    else:
        specs["Brand"] = brand
    specs["SKU"] = sku

    noun_lower = noun.lower()
    sub_lower = sub["name"].lower()
    f1 = features[0]
    f2 = features[1] if len(features) > 1 else features[0]
    f3 = features[2] if len(features) > 2 else features[0]
    if is_book:
        p1 = (f"\u201c{display}\u201d is a {sub_lower} title from {author}, published by {brand}. "
              + rng.choice(PARA_BOOK).format(
                  pages=specs.get("Pages", "256"), sub_lower=sub_lower,
                  binding_lower=specs.get("Binding", "sewn").lower()))
        p2 = rng.choice([PARA_TWO[1], "Printed in Cairo on FSC-certified stock; the audiobook edition is read by the author."])
    else:
        p1 = rng.choice(PARA_ONE).format(
            title=display, brand=brand, noun_lower=noun_lower, sub_lower=sub_lower,
            f1_lower=f1[0].lower() + f1[1:], f2_lower=f2[0].lower() + f2[1:],
            f3_lower=f3[0].lower() + f3[1:],
        )
        p2 = rng.choice(PARA_TWO)

    variants, _ = _variant_matrix(rng, sub.get("variants") or {}, price)
    for i, variant in enumerate(variants):
        variant["sku"] = f"{sku}-{i + 1:02d}"
    stock = sum(v["stock"] for v in variants) if variants else (
        0 if rng.random() < 0.05 else rng.randint(3, 140)
    )

    rating = round(min(5.0, max(3.2, rng.gauss(4.35, 0.34))), 1)
    reviews = int(rng.choice([0, 3, 8, 17, 34, 61, 120, 240]) * rng.uniform(0.7, 1.4))
    histogram = []
    remaining = reviews
    for stars in (5, 4, 3, 2, 1):
        share = {5: 0.62, 4: 0.24, 3: 0.08, 2: 0.04, 1: 0.02}[stars]
        count = int(reviews * share * rng.uniform(0.75, 1.25))
        count = min(count, remaining)
        remaining -= count
        histogram.append({"stars": stars, "count": count})

    review_rows = []
    if reviews >= 3:
        for _ in range(3):
            mid = rng.choice(REVIEW_MIDDLES).format(feature=features[0][0].lower() + features[0][1:])
            text = " ".join(x for x in (rng.choice(REVIEW_OPENERS), mid, rng.choice(REVIEW_CLOSERS)) if x)
            review_rows.append({
                "author": f"{rng.choice(FIRST_NAMES)} {rng.choice(SURNAMES)[0]}.",
                "rating": rng.choice([5, 5, 5, 4, 4, 3]),
                "text": text,
                "date": (date(2026, 11, 30) - timedelta(days=rng.randint(3, 300))).isoformat(),
            })

    created = date(2026, 12, 15) - timedelta(days=rng.randint(0, 420))
    tags = sorted({slugify(f).replace("-", " ") for f in features} |
                  {cat["slug"], slugify(sub["name"]).replace("-", " ")})
    badges = []
    if on_sale:
        badges.append("deal")
    if (date(2026, 12, 15) - created).days < 45:
        badges.append("new")
    if reviews > 120 and rating >= 4.4:
        badges.append("bestseller")

    return {
        "sku": sku,
        "slug": f"{slugify(display)}-{index:03d}",
        "title": display,
        "brand": brand,
        "category": cat["slug"],
        "subcategory": sub["name"],
        "author": author if is_book else None,
        "summary": bullets[0] + " · " + bullets[1] if len(bullets) > 1 else bullets[0],
        "description": [p1, p2],
        "bullets": bullets,
        "specs": specs,
        "price": price,
        "compare_at": compare_at,
        "currency": CURRENCY,
        "variants": variants,
        "stock": stock,
        "rating": rating,
        "reviews": reviews,
        "histogram": histogram,
        "review_samples": review_rows,
        "tags": tags,
        "badges": badges,
        "created": created.isoformat(),
        "weight_g": int(rng.choice([180, 350, 600, 1200, 2400, 8000]) * rng.uniform(0.8, 1.3)),
        "ships_in_days": rng.choice([1, 1, 2, 2, 3, 5]),
    }


def build_catalogue() -> dict:
    products = []
    categories = []
    for cat in CATEGORIES:
        subs = cat["subs"]
        per_sub = [cat["count"] // len(subs)] * len(subs)
        for i in range(cat["count"] - sum(per_sub)):
            per_sub[i] += 1
        for sub, n in zip(subs, per_sub):
            for i in range(n):
                products.append(build_product(cat, sub, len(products) + 1))
        categories.append({
            "slug": cat["slug"],
            "name": cat["name"],
            "blurb": cat["blurb"],
            "hue": cat["hue"],
            "subcategories": [s["name"] for s in subs],
            "count": per_sub and sum(per_sub),
        })
    # Titles must be unique; append a model code where the vocabulary repeats.
    seen: dict[str, int] = {}
    for product in products:
        base = product["title"]
        seen[base] = seen.get(base, 0) + 1
        if seen[base] > 1:
            product["title"] = f"{base} {product['sku'][-2:]}"
    return {
        "meta": {
            "name": "Marzouk catalogue",
            "seed": MASTER_SEED,
            "generated_at": GENERATED_AT,
            "currency": CURRENCY,
            "product_count": len(products),
            "category_count": len(categories),
            "note": "Synthetic demo data. Brands, product names, copy and imagery are invented.",
        },
        "categories": categories,
        "products": products,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build data/seed.json")
    parser.add_argument("--out", default="data/seed.json")
    args = parser.parse_args()
    catalogue = build_catalogue()
    path = Path(args.out)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(catalogue, indent=1, ensure_ascii=False, sort_keys=False)
    path.write_text(payload + "\n", encoding="utf-8")
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
    prices = [p["price"] for p in catalogue["products"]]
    print(f"wrote {path} sha256:{digest}")
    print(f"products={len(catalogue['products'])} categories={len(catalogue['categories'])} "
          f"bytes={len(payload)} price_min={min(prices)} price_max={max(prices)}")


if __name__ == "__main__":
    main()
