"""The catalogue has to price like a shop, not like a random number generator.

A kettle at E£18,749 undoes the rest of the page, and so does a camera bag at
E£33,499: one absurd number and a reader stops trusting every other price on the
site. A department band is not enough to catch that, because a department is
shared by things that cost very different amounts. These tests check every
object type against its own band, in the same way the shop's own prices are set.
"""

import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED = json.loads((ROOT / "data" / "seed.json").read_text(encoding="utf-8"))
PRODUCTS = SEED["products"]

import sys

sys.path.insert(0, str(ROOT))

from app.specs_data import OBJECT_BULLETS, OBJECT_PRICE  # noqa: E402

# Nothing in this shop costs more than a high-end laptop or less than a packet
# of seed. A price outside this range is a generation bug, not a premium item.
FLOOR, CEILING = 15, 100_000


def _by_object():
    groups = {}
    for product in PRODUCTS:
        groups.setdefault(product["object"], []).append(product["price"])
    return groups


def test_every_object_type_has_a_price_band():
    missing = sorted({p["object"] for p in PRODUCTS} - set(OBJECT_PRICE))
    assert missing == [], f"object types without a price band: {missing}"


def test_every_product_sits_inside_its_object_band():
    problems = []
    for object_type, prices in _by_object().items():
        lo, hi = OBJECT_PRICE[object_type]
        # The brand tier and the .99 rounding may push a price slightly past the
        # band; a price far outside it means the wrong band was used.
        for price in prices:
            if not (lo * 0.8 <= price <= hi * 1.15):
                problems.append(f"{object_type}: E£{price:,.0f} outside {lo}-{hi}")
    assert problems == [], problems[:8]


def test_each_object_type_median_sits_inside_its_band():
    problems = []
    for object_type, prices in _by_object().items():
        lo, hi = OBJECT_PRICE[object_type]
        median = statistics.median(prices)
        if not lo <= median <= hi:
            problems.append(f"{object_type}: median E£{median:,.0f} outside {lo}-{hi}")
    assert problems == [], problems[:8]


def test_no_price_is_outside_the_shop_range():
    odd = [(p["title"], p["price"]) for p in PRODUCTS if not FLOOR <= p["price"] <= CEILING]
    assert odd == [], odd[:5]


def test_no_item_is_priced_far_above_its_own_type():
    problems = []
    for object_type, prices in _by_object().items():
        median = statistics.median(prices)
        for price in prices:
            if price > median * 12:
                problems.append(f"{object_type}: E£{price:,.0f} against a type median of E£{median:,.0f}")
    assert problems == [], problems[:5]


def test_specs_match_the_object_not_the_shelf():
    """A toaster's "2 slices" must never appear on a slow cooker."""
    problems = []
    for product in PRODUCTS:
        capacity = product["specs"].get("Capacity", "")
        if "slices" in capacity and product.get("object") != "toaster":
            problems.append(f"{product['title']} ({product.get('object')}) has Capacity {capacity}")
    assert problems == [], problems[:5]


def test_bullets_match_the_object_not_the_shelf():
    """A camera bag must not advertise a weather-sealed body and 4K capture.

    Bullets come from the object type's own vocabulary, so every bullet on a
    product has to be one of that type's lines. This is the check that would
    have caught the camera bag reading like a camera.
    """
    problems = []
    for product in PRODUCTS:
        vocabulary = OBJECT_BULLETS.get(product["object"])
        if not vocabulary:
            continue
        allowed = {line[:1].upper() + line[1:] for line in vocabulary}
        stray = [b for b in product["bullets"] if b not in allowed]
        if stray:
            problems.append(f"{product['sku']} ({product['object']}): {stray}")
    assert problems == [], problems[:5]


def test_every_object_type_has_its_own_bullets():
    missing = sorted({p["object"] for p in PRODUCTS} - set(OBJECT_BULLETS))
    assert missing == [], f"object types without bullets: {missing}"


def test_every_product_records_its_object_type():
    missing = [p["sku"] for p in PRODUCTS if not p.get("object")]
    assert missing == []
