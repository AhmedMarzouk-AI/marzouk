"""The catalogue has to price like a shop, not like a random number generator.

A kettle at E£18,749 undoes the rest of the page: one absurd number and a reader
stops trusting every other price. These tests pin the shape of the price
distribution per department, so a change to a band in `app/catalogue_data.py`
fails here instead of shipping.
"""

import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED = json.loads((ROOT / "data" / "seed.json").read_text(encoding="utf-8"))
PRODUCTS = SEED["products"]

# Department: (median floor, median ceiling, absolute ceiling), in EGP.
BANDS = {
    "groceries": (150, 700, 3000),
    "books": (250, 900, 3500),
    "office": (300, 1500, 6000),
    "garden": (400, 2000, 7000),
    "pets": (400, 2000, 6000),
    "beauty": (500, 2500, 8000),
    "automotive": (500, 2500, 9000),
    "tools": (600, 2500, 20000),
    "toys": (500, 2000, 8000),
    "kitchen": (800, 3500, 12000),
    "home": (1500, 6000, 50000),
    "sports": (1000, 4000, 20000),
    "clothing": (1000, 4500, 20000),
    "electronics": (3000, 20000, 130000),
}

def _by_department():
    groups = {}
    for product in PRODUCTS:
        groups.setdefault(product["category"], []).append(product["price"])
    return groups


def test_every_department_is_inside_its_band():
    problems = []
    for department, prices in _by_department().items():
        floor, ceiling, absolute = BANDS[department]
        median = statistics.median(prices)
        if not floor <= median <= ceiling:
            problems.append(f"{department}: median E£{median:,.0f} outside {floor}-{ceiling}")
        if max(prices) > absolute:
            problems.append(f"{department}: max E£{max(prices):,.0f} above {absolute}")
    assert problems == [], problems


def test_no_item_is_priced_far_above_its_shelf():
    problems = []
    for department, prices in _by_department().items():
        median = statistics.median(prices)
        for price in prices:
            if price > median * 30:
                problems.append(f"{department}: E£{price:,.0f} against a department median of E£{median:,.0f}")
    assert problems == [], problems[:5]


def test_specs_match_the_object_not_the_shelf():
    """A toaster's "2 slices" must never appear on a slow cooker."""
    problems = []
    for product in PRODUCTS:
        capacity = product["specs"].get("Capacity", "")
        if "slices" in capacity and product.get("object") != "toaster":
            problems.append(f"{product['title']} ({product.get('object')}) has Capacity {capacity}")
    assert problems == [], problems[:5]


def test_every_product_records_its_object_type():
    missing = [p["sku"] for p in PRODUCTS if not p.get("object")]
    assert missing == []
