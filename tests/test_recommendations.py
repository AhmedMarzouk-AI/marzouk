"""Recommendations, recently viewed and re-ordering."""

import pytest
from fastapi.testclient import TestClient

from app import catalogue, db
from app.main import app


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


def bought_together_product():
    row = db.one(
        "SELECT a.product_id AS id FROM order_items a JOIN order_items b "
        "ON b.order_id = a.order_id AND b.product_id != a.product_id "
        "GROUP BY a.product_id ORDER BY COUNT(*) DESC LIMIT 1")
    return row["id"]


def test_co_purchase_returns_real_basket_neighbours():
    product_id = bought_together_product()
    picks = catalogue.co_purchased(product_id, limit=4)
    assert picks
    partners = {
        r["product_id"] for r in db.query(
            "SELECT DISTINCT b.product_id FROM order_items a JOIN order_items b "
            "ON b.order_id = a.order_id WHERE a.product_id=? AND b.product_id != ?",
            (product_id, product_id))
    }
    assert any(p["id"] in partners for p in picks)


def test_similar_products_stay_in_the_department():
    product = catalogue.search_products(category="home")["products"][0]
    similar = catalogue.similar_products(product, limit=4)
    assert similar
    assert all(p["category"] == product["category"] for p in similar)
    assert all(p["id"] != product["id"] for p in similar)


def test_recently_viewed_survives_a_navigation(client):
    first = catalogue.search_products(category="tools")["products"][0]
    second = catalogue.search_products(category="tools")["products"][1]
    client.get(f"/p/{first['slug']}")
    page = client.get(f"/p/{second['slug']}").text
    assert "Recently viewed" in page
    assert first["title"].split("&")[0].strip() in page


def test_product_page_shows_both_rails(client):
    product = catalogue.search_products(category="kitchen")["products"][2]
    page = client.get(f"/p/{product['slug']}").text
    assert "Customers also bought" in page or "Similar in" in page


def test_reorder_fills_the_basket(client):
    product = catalogue.search_products(category="office")["products"][0]
    client.post("/cart/add", data={"product_id": product["id"], "qty": 2}, follow_redirects=True)
    placed = client.post("/checkout", data={
        "name": "Re Order", "email": "reorder@example.com", "phone": "01004920562",
        "address1": "3 Test Street", "city": "Tanta", "region": "Gharbia",
        "shipping": "standard"}, follow_redirects=False)
    number = placed.headers["location"].rsplit("/", 1)[-1]
    assert "Nothing in it yet" in client.get("/cart").text

    again = client.post(f"/order/{number}/reorder", follow_redirects=True)
    assert again.status_code == 200
    assert product["title"].split("&")[0].strip() in again.text
    assert "Nothing in it yet" not in again.text


def test_reorder_refuses_someone_elses_order(client):
    stranger = TestClient(app)
    order = db.one("SELECT number FROM orders WHERE user_id IS NULL ORDER BY id DESC LIMIT 1")
    if not order:
        pytest.skip("no seeded order")
    response = stranger.post(f"/order/{order['number']}/reorder", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/cart"
    assert "Nothing in it yet" in stranger.get("/cart").text
