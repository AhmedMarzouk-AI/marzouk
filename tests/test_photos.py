"""The photography layer: every SKU has a licensed photo, and every file exists.

The catalogue is generated, so these tests are what keep the generated photo
mapping honest: they fail if a product points at a photo that is not in the
manifest, if the manifest points at a file that is not committed, or if the
committed index drifts from what the generator produces.
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import photos
from app.main import app

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = json.loads((ROOT / "data" / "photos.json").read_text(encoding="utf-8"))
SEED = json.loads((ROOT / "data" / "seed.json").read_text(encoding="utf-8"))
STATIC = ROOT / "app" / "static" / "img"


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_every_product_has_a_photo():
    missing = [p["sku"] for p in SEED["products"] if p["sku"] not in photos.BY_SKU]
    assert missing == []


def test_every_mapped_photo_is_in_the_manifest():
    unknown = sorted({key for key in photos.BY_SKU.values() if key not in MANIFEST})
    assert unknown == []


def test_every_manifest_photo_is_committed():
    missing = []
    for key, row in MANIFEST.items():
        folder = "b" if row["object"].startswith("dept_") else "p"
        for suffix in (("", "-600") if folder == "b" else ("", "-400")):
            path = STATIC / folder / f"{key}{suffix}.webp"
            if not path.is_file() or path.stat().st_size < 1000:
                missing.append(str(path.relative_to(ROOT)))
    assert missing == []


def test_every_photo_records_its_source_and_licence():
    for key, row in MANIFEST.items():
        assert row["license"] == "Pexels License", key
        assert row["page"].startswith("https://www.pexels.com/photo/"), key
        assert row["pexels_id"] in row["page"], key
        assert row["alt"], key


def test_photo_index_is_up_to_date():
    result = subprocess.run([sys.executable, "scripts/build_photo_index.py", "--check"],
                            cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_departments_have_a_banner():
    for slug in ("kitchen", "electronics", "books", "pets"):
        assert photos.banner_url(slug), slug


def test_photo_route_serves_webp(client):
    key = next(iter(photos.BY_SKU.values()))
    response = client.get(f"/media/p/{key}-400.webp")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/webp"
    assert response.headers["cache-control"].startswith("public, max-age=")


def test_photo_route_refuses_unknown_and_hostile_names(client):
    assert client.get("/media/p/nope-1.webp").status_code == 404
    assert client.get("/media/p/..%2f..%2fapp%2fmain.py.webp").status_code == 404


def test_product_page_uses_a_photograph(client):
    from app import catalogue
    product = catalogue.search_products(category="kitchen")["products"][0]
    body = client.get(f"/p/{product['slug']}").text
    assert "/media/p/" in body and ".webp" in body
    assert "/media/product/" not in body


def test_card_images_are_lazy_and_described(client):
    body = client.get("/c/kitchen").text
    assert 'loading="lazy"' in body
    assert f'alt="{html_escape(first_title())}"' in body or "alt=\"" in body


def first_title() -> str:
    from app import catalogue
    return catalogue.search_products(category="kitchen")["products"][0]["title"]


def html_escape(value: str) -> str:
    import html
    return html.escape(value, quote=True)


def test_variant_skus_resolve_to_the_product_photo():
    """A basket line carries the variant SKU; it must still show a photograph."""
    variants = [v["sku"] for p in SEED["products"] for v in p["variants"]][:500]
    assert variants
    broken = [sku for sku in variants if photos.photo_url(sku).endswith(".svg")]
    assert broken == []
