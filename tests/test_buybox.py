"""Every product page in the catalogue has to open on something you can buy.

The buy box is half server-rendered and half built by `app/static/app.js`: the
template prints the axes, the variant list and the stock line, and the script
re-picks on load and on every change. That split has broken twice in ways a
sample of pages did not catch — products with no variants at all, and products
whose default combination did not exist — so this test walks the whole
catalogue rather than a handful of pages.

It reads each page the way a browser does: the option a `<select>` starts on is
its first option that is not disabled, and the script then looks for a variant
with exactly those option values.
"""

import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

ROOT = Path(__file__).resolve().parent.parent
SEED = json.loads((ROOT / "data" / "seed.json").read_text(encoding="utf-8"))

SELECT = re.compile(r'<select data-axis="([^"]+)">(.*?)</select>', re.S)
OPTION = re.compile(r'<option value="([^"]*)"([^>]*)>')
VARIANTS = re.compile(r'<script type="application/json" data-variants>(.*?)</script>', re.S)
BUTTON = re.compile(r'<button class="btn full" type="submit"([^>]*)>')


def _axes(body):
    """The select axes, with each option's value, disabled and selected state."""
    out = {}
    for axis, inner in SELECT.findall(body):
        options = [(value, "disabled" in attrs, "selected" in attrs)
                   for value, attrs in OPTION.findall(inner)]
        out[axis] = options
    return out


def _opening_choice(options):
    """What the browser shows before anyone touches the select.

    A `selected` option wins, as it does in a browser; otherwise the first
    option that is not disabled.
    """
    for value, disabled, selected in options:
        if selected and not disabled:
            return value
    for value, disabled, _ in options:
        if not disabled:
            return value
    return None


@pytest.fixture(scope="module")
def crawled():
    rows = []
    with TestClient(app) as client:
        for product in SEED["products"]:
            body = client.get(f"/p/{product['slug']}").text
            rows.append((product, body))
    return rows


def test_every_product_page_opens_on_a_buyable_combination(crawled):
    problems = []
    for product, body in crawled:
        sku, title = product["sku"], product["title"]
        if "data-stock-line" not in body:
            problems.append(f"{sku} {title}: no stock line on the page")
            continue
        button = BUTTON.search(body)
        if not button:
            problems.append(f"{sku} {title}: no Add to basket button")
            continue

        match = VARIANTS.search(body)
        variants = json.loads(match.group(1)) if match else []
        axes = _axes(body)

        if not axes:
            if product["stock"] > 0 and "disabled" in button.group(1):
                problems.append(f"{sku} {title}: Add to basket disabled with {product['stock']} in stock")
            continue

        chosen = {axis: _opening_choice(options) for axis, options in axes.items()}
        if any(value is None for value in chosen.values()):
            problems.append(f"{sku} {title}: an axis has every option sold out, so nothing can be picked")
            continue
        hit = next((v for v in variants
                    if all(v["options"].get(axis) == value for axis, value in chosen.items())), None)
        if hit is None:
            problems.append(f"{sku} {title}: opens on {chosen}, which is not a variant")
            continue
        if hit["stock"] <= 0 and any(v["stock"] > 0 for v in variants):
            problems.append(f"{sku} {title}: opens on sold-out {hit['label']} while other options are in stock")
        if "disabled" in button.group(1) and hit["stock"] > 0:
            problems.append(f"{sku} {title}: Add to basket disabled on an in-stock combination")
    assert problems == [], problems[:10]


def test_the_template_marks_the_same_option_the_script_will_pick(crawled):
    """The `selected` attribute and the opening choice must not disagree."""
    problems = []
    for product, body in crawled:
        axes = _axes(body)
        for axis, options in axes.items():
            marked = [value for value, _, selected in options if selected]
            opening = _opening_choice(options)
            if marked and marked != [opening]:
                problems.append(f"{product['sku']} {axis}: marked {marked}, browser opens on {opening}")
    assert problems == [], problems[:10]


def test_no_star_rating_without_reviews(crawled):
    """A rating needs reviews behind it.

    398 products carried a rating with a zero review count, which reads as a
    bug to anyone who looks twice. The template hides the rating when the count
    is zero; this walks the whole catalogue so the rule cannot be applied to
    some products and forgotten for others.
    """
    problems = []
    for product, body in crawled:
        if product["reviews"]:
            continue
        rating = re.search(r'<p class="pdp-rating">(.*?)</p>', body, re.S)
        block = rating.group(1) if rating else ""
        if "stars" in block or re.search(r"\b0 reviews", block):
            problems.append(f"{product['sku']} {product['title']}: shows a rating with no reviews")
        if re.search(r'class="stars"[\s\S]{0,80}?\b0 reviews', body):
            problems.append(f"{product['sku']} {product['title']}: a card shows a rating with no reviews")
    assert problems == [], problems[:10]
