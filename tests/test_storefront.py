"""End-to-end behaviour through the HTTP surface: browse, basket, order, admin."""

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

import pytest
from fastapi.testclient import TestClient

from app import catalogue, db
from app.main import app


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


def first_product(**kwargs):
    return catalogue.search_products(**kwargs)["products"][0]


def test_home_renders_rails(client):
    response = client.get("/")
    assert response.status_code == 200
    body = response.text
    assert "Marzouk" in body
    assert "Bestsellers" in body and "New arrivals" in body
    assert body.count('class="card"') >= 20


def test_category_page_lists_only_that_category(client):
    response = client.get("/c/books")
    assert response.status_code == 200
    assert "Books" in response.text
    product = first_product(category="books")
    assert f"/p/{product['slug']}" in response.text


def test_unknown_category_is_404(client):
    assert client.get("/c/nope").status_code == 404


def test_product_page_shows_variants_and_specs(client):
    product = first_product(category="clothing")
    response = client.get(f"/p/{product['slug']}")
    assert response.status_code == 200
    assert product["title"] in response.text
    assert "Specifications" in response.text
    assert "Add to basket" in response.text


def test_product_page_has_no_payment_fields(client):
    product = first_product()
    body = client.get(f"/p/{product['slug']}").text.lower()
    for banned in ("card number", "cvv", "cvc", "security code", "pay now"):
        assert banned not in body


def test_generated_artwork_is_deterministic(client):
    product = first_product()
    first = client.get(f"/media/product/{product['sku']}.svg")
    second = client.get(f"/media/product/{product['sku']}.svg")
    assert first.status_code == 200
    assert first.headers["content-type"].startswith("image/svg+xml")
    assert first.text == second.text
    other = first_product(category="garden")
    assert client.get(f"/media/product/{other['sku']}.svg").text != first.text


def test_add_to_basket_and_update(client):
    product = first_product(category="groceries")
    response = client.post("/cart/add", data={"product_id": product["id"], "qty": 2, "next": "/cart"},
                           follow_redirects=True)
    assert response.status_code == 200
    assert product["title"] in response.text
    assert "Checkout — no payment" in response.text

    page = client.get("/cart").text
    match = re.search(r'name="qty" value="(\d+)"', page)
    assert match and int(match.group(1)) == 2

    client.post("/cart/update", data={"product_id": product["id"], "variant_id": "", "qty": 1})
    assert re.search(r'name="qty" value="1"', client.get("/cart").text)

    client.post("/cart/remove", data={"product_id": product["id"], "variant_id": ""})
    assert "Nothing in it yet" in client.get("/cart").text


def test_cart_respects_stock(client):
    out = db.one("SELECT id FROM products WHERE stock = 0 LIMIT 1")
    if not out:
        pytest.skip("no out-of-stock product in this catalogue")
    response = client.post("/cart/add", data={"product_id": out["id"], "qty": 1},
                           follow_redirects=True)
    assert "Out of stock" in response.text


def test_variant_product_adds_the_chosen_variant(client):
    product = next(p for p in catalogue.search_products(category="clothing")["products"]
                   if p["variant_count"])
    detail = catalogue.product_by_slug(product["slug"])
    variant = next(v for v in detail["variants"] if v["stock"] > 2)
    client.post("/cart/add", data={"product_id": product["id"], "variant_id": variant["id"],
                                   "qty": 1}, follow_redirects=True)
    assert variant["label"] in client.get("/cart").text


def test_checkout_creates_order_without_payment(client):
    product = first_product(category="home")
    before = product["stock"]
    client.post("/cart/add", data={"product_id": product["id"], "qty": 1}, follow_redirects=True)
    response = client.post("/checkout", data={
        "name": "Ahmed Marzouk", "email": "ahmed@example.com", "phone": "01004920562",
        "address1": "12 El Geish Street", "address2": "Flat 4", "city": "Tanta",
        "region": "Gharbia", "postcode": "31511", "shipping": "standard", "note": "Ring twice",
    }, follow_redirects=False)
    assert response.status_code == 303
    location = response.headers["location"]
    assert location.startswith("/order/MZ-")

    order_page = client.get(location)
    assert order_page.status_code == 200
    assert "Order confirmed" in order_page.text
    assert html.escape(product["title"]) in order_page.text
    assert "No payment was taken" in order_page.text
    assert db.one("SELECT stock FROM products WHERE id=?", (product["id"],))["stock"] == before - 1
    assert db.one("SELECT status FROM orders ORDER BY id DESC LIMIT 1")["status"] == "pending"


def test_checkout_validates_input(client):
    product = first_product()
    client.post("/cart/add", data={"product_id": product["id"], "qty": 1}, follow_redirects=True)
    response = client.post("/checkout", data={"name": "", "email": "not-an-email", "phone": "12",
                                              "address1": "", "city": "", "region": "",
                                              "shipping": "standard"})
    assert response.status_code == 422
    assert "Enter an email" in response.text


def test_guest_cannot_read_someone_elses_order(client):
    other = TestClient(app)
    order = db.one("SELECT number FROM orders ORDER BY id DESC LIMIT 1")
    if not order:
        pytest.skip("no order yet")
    assert other.get(f"/order/{order['number']}").status_code == 404


def test_account_signup_login_and_history(client):
    response = client.post("/signup", data={"name": "Salma Test", "email": "salma@example.com",
                                            "password": "correct horse battery"},
                           follow_redirects=False)
    assert response.status_code == 303
    assert "Salma Test" in client.get("/account").text

    product = first_product(category="toys")
    client.post("/cart/add", data={"product_id": product["id"], "qty": 1}, follow_redirects=True)
    placed = client.post("/checkout", data={
        "name": "Salma Test", "email": "salma@example.com", "phone": "01000000000",
        "address1": "5 Sea Road", "city": "Alexandria", "region": "Alexandria",
        "shipping": "express",
    }, follow_redirects=False)
    number = placed.headers["location"].rsplit("/", 1)[-1]
    assert number in client.get("/account").text
    assert number in client.get(f"/account/orders/{number}").text

    client.post("/logout")
    assert client.get("/account", follow_redirects=False).status_code == 303
    bad = client.post("/login", data={"email": "salma@example.com", "password": "wrong"})
    assert bad.status_code == 401
    good = client.post("/login", data={"email": "salma@example.com", "password": "correct horse battery"},
                       follow_redirects=False)
    assert good.status_code == 303


def test_promo_code_reduces_total(client):
    product = first_product(category="beauty")
    client.post("/cart/add", data={"product_id": product["id"], "qty": 1}, follow_redirects=True)
    client.post("/cart/promo", data={"code": "WELCOME10"}, follow_redirects=True)
    page = client.get("/cart").text
    assert "WELCOME10" in page
    assert "Discount" in page


def test_admin_requires_login(client):
    response = client.get("/admin", follow_redirects=False)
    assert response.status_code == 303
    assert "/admin/login" in response.headers["location"]


def test_admin_can_update_price_and_stock(client):
    client.post("/admin/login", data={"email": "admin@marzouk.shop", "password": "marzouk-demo-admin"},
                follow_redirects=False)
    product = first_product(category="tools")
    response = client.post(f"/admin/products/{product['id']}",
                           data={"price": "1234.50", "stock": "7", "next": "/admin/products"},
                           follow_redirects=False)
    assert response.status_code == 303
    row = db.one("SELECT price, stock FROM products WHERE id=?", (product["id"],))
    assert row["price"] == 123450
    assert row["stock"] == 7
    assert "Products" in client.get("/admin/products").text


def test_admin_can_move_an_order(client):
    client.post("/admin/login", data={"email": "admin@marzouk.shop", "password": "marzouk-demo-admin"})
    order = db.one("SELECT number FROM orders ORDER BY id DESC LIMIT 1")
    if not order:
        pytest.skip("no order yet")
    client.post(f"/admin/orders/{order['number']}/status", data={"status": "shipped"},
                follow_redirects=False)
    assert db.one("SELECT status FROM orders WHERE number=?", (order["number"],))["status"] == "shipped"


def test_health_and_stats(client):
    assert client.get("/healthz").json()["ok"] is True
    stats = client.get("/api/stats").json()
    assert stats["products"] >= 600 and stats["categories"] >= 10


def test_suggestions_endpoint(client):
    items = client.get("/api/suggest?q=cof").json()["items"]
    assert items and all("slug" in item for item in items)


def test_404_page(client):
    response = client.get("/this/does/not/exist")
    assert response.status_code == 404
    assert "not on the shelf" in response.text


def test_single_variant_product_keeps_its_buy_box(client):
    """A product with no axes must still render a usable buy box.

    The product page ships its variant list to the browser, and the picker used
    to blank the stock line and disable the button when a product had no axes to
    choose from. 1,016 of the catalogue's products carry no variant rows at all,
    so that turned a third of the shop unbuyable on page load.
    """
    seed = json.loads((ROOT / "data" / "seed.json").read_text(encoding="utf-8"))
    single = next(
        p for p in seed["products"]
        if not p["variants"] and p["stock"] > 0
    )
    body = client.get(f"/p/{single['slug']}").text
    assert "That combination is not available" not in body
    assert "data-stock-line" in body
    assert "In stock" in body or "left" in body
    assert re.search(r'<button class="btn full" type="submit"(?![^>]*disabled)', body)
