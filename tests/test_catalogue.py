"""The catalogue is generated, so the tests pin down what the generator promises."""

import hashlib
import json
from pathlib import Path

from app import db
from app.seed import build_catalogue


def test_seed_is_reproducible():
    first = json.dumps(build_catalogue(), sort_keys=True)
    second = json.dumps(build_catalogue(), sort_keys=True)
    assert hashlib.sha256(first.encode()).hexdigest() == hashlib.sha256(second.encode()).hexdigest()


def test_catalogue_size_and_shape():
    data = build_catalogue()
    products = data["products"]
    assert len(products) >= 600
    assert len(data["categories"]) >= 10
    per_category = {}
    for product in products:
        per_category[product["category"]] = per_category.get(product["category"], 0) + 1
    assert len(per_category) >= 10
    assert min(per_category.values()) >= 20


def test_product_fields_are_sane():
    for product in build_catalogue()["products"]:
        assert product["price"] > 0
        assert product["currency"] == "EGP"
        assert 3.0 <= product["rating"] <= 5.0
        assert product["title"] and product["slug"] and product["sku"]
        assert len(product["bullets"]) >= 3
        assert len(product["specs"]) >= 4
        assert product["description"] and all(len(p) > 40 for p in product["description"])
        if product["compare_at"]:
            assert product["compare_at"] > product["price"]
        for variant in product["variants"]:
            assert variant["price"] > 0
            assert variant["stock"] >= 0


def test_skus_and_slugs_are_unique():
    products = build_catalogue()["products"]
    assert len({p["sku"] for p in products}) == len(products)
    assert len({p["slug"] for p in products}) == len(products)


def test_committed_seed_matches_generator():
    """data/seed.json must be what app/seed.py produces today."""
    root = Path(__file__).resolve().parent.parent
    on_disk = json.loads((root / "data" / "seed.json").read_text())
    regenerated = build_catalogue()
    assert on_disk["meta"]["seed"] == regenerated["meta"]["seed"]
    assert on_disk["products"] == regenerated["products"]
    assert on_disk["categories"] == regenerated["categories"]


def test_every_svg_is_valid_xml():
    """An unescaped '&' in a brand name once broke the artwork for a whole category."""
    import xml.etree.ElementTree as ET

    from app.imaging import category_banner, product_art

    for product in build_catalogue()["products"]:
        svg = product_art(product["sku"], product["category"], 200, product["brand"])
        ET.fromstring(svg)  # raises if the markup is not well-formed
    for slug, name, hue in (("home", "Home", 26), ("kitchen", "Kitchen", 10)):
        ET.fromstring(category_banner(slug, name, hue))


def test_database_loaded_every_product():
    assert db.stats()["products"] == len(build_catalogue()["products"])
    assert db.stats()["variants"] > 1000
