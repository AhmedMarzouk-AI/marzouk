"""Marzouk storefront: routes and rendering.

Server-rendered FastAPI + Jinja2 + SQLite. No JavaScript framework, no build
step, no external requests at runtime: every page is HTML the server composes,
with a small vanilla script for the basket and the search box.
"""

from __future__ import annotations

import re
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import (FileResponse, HTMLResponse, JSONResponse, PlainTextResponse,
                               RedirectResponse, Response)
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.gzip import GZipMiddleware

from . import cart as cart_mod
from . import catalogue, db, imaging, photos, security

BASE_DIR = Path(__file__).resolve().parent
APP_NAME = "Marzouk"
CURRENCY_SYMBOL = "E£"
ORDER_STATUSES = ["pending", "packed", "shipped", "delivered", "cancelled"]

@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="Marzouk", docs_url=None, redoc_url=None, lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=800)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


def money(piastres: int | None) -> str:
    if piastres is None:
        return "—"
    return f"{CURRENCY_SYMBOL}{piastres / 100:,.2f}"


def short_date(value: str | None) -> str:
    if not value:
        return ""
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return value
    return dt.strftime("%d %b %Y")


def stars(rating: float) -> str:
    full = int(rating)
    half = 1 if rating - full >= 0.5 else 0
    return "★" * full + ("½" if half else "") + "☆" * (5 - full - half)


templates.env.filters["money"] = money
templates.env.filters["short_date"] = short_date
templates.env.filters["stars"] = stars
templates.env.filters["num"] = lambda value: f"{int(value):,}"
templates.env.filters["photo"] = photos.photo_url
templates.env.globals["dept_banner"] = photos.banner_url
templates.env.globals["app_name"] = APP_NAME
templates.env.globals["statuses"] = ORDER_STATUSES


def qs(request: Request, **overrides) -> str:
    """Rebuild the current query string with some values replaced."""
    items = [(k, v) for k, v in request.query_params.multi_items() if k not in overrides]
    for key, value in overrides.items():
        if value not in (None, ""):
            items.append((key, str(value)))
    return "?" + urlencode(items) if items else "?"


templates.env.globals["qs"] = qs


@app.middleware("http")
async def session_and_timing(request: Request, call_next):
    started = time.perf_counter()
    cookie = request.cookies.get(security.COOKIE_NAME)
    session = security.load_session(cookie)
    fresh_cookie = None
    if session is None:
        value, _cart = security.create_session()
        fresh_cookie = value
        session = db.one("SELECT * FROM sessions WHERE id=?", (security.session_sid(value),))
    request.state.session = session
    request.state.cart_id = session["cart_id"]
    request.state.user = None
    if session["user_id"]:
        request.state.user = db.one("SELECT * FROM users WHERE id=?", (session["user_id"],))

    response = await call_next(request)
    if fresh_cookie:
        response.set_cookie(security.COOKIE_NAME, fresh_cookie, max_age=security.SESSION_DAYS * 86400,
                            httponly=True, samesite="lax", path="/")
    response.headers["X-Render-Time"] = f"{(time.perf_counter() - started) * 1000:.1f}ms"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    return response


def context(request: Request, **extra) -> dict:
    rows = cart_mod.items(request.state.cart_id)
    base = {
        "request": request,
        "categories": catalogue.categories(),
        "cart_count": sum(r["qty"] for r in rows),
        "user": getattr(request.state, "user", None),
        "year": datetime.now(timezone.utc).year,
        "promo": promo_from_cookie(request),
        "product_total": db.stats().get("products", 0),
    }
    base.update(extra)
    return base


def promo_from_cookie(request: Request) -> dict | None:
    code = security.unsign(request.cookies.get("mz_promo") or "")
    return cart_mod.find_promo(code) if code else None


RECENT_COOKIE = "mz_rv"


def recent_ids(request: Request) -> list[int]:
    raw = security.unsign(request.cookies.get(RECENT_COOKIE) or "")
    if not raw:
        return []
    return [int(part) for part in raw.split(",") if part.isdigit()][:12]


def remember_view(request: Request, product_id: int) -> list[int]:
    ids = [i for i in recent_ids(request) if i != product_id]
    ids.insert(0, product_id)
    return ids[:12]


def promo_cookie(code: str) -> str:
    return security.sign(code)


def render(request: Request, template: str, status_code: int = 200, **extra) -> HTMLResponse:
    return templates.TemplateResponse(request, template, context(request, **extra),
                                      status_code=status_code)


def safe_next(value: str | None, default: str = "/") -> str:
    if value and value.startswith("/") and not value.startswith("//"):
        return value
    return default


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    rails = catalogue.home_rails()
    seen = catalogue.by_ids(recent_ids(request))
    if seen:
        picks: list[dict] = []
        seen_ids = {p["id"] for p in seen}
        for product in seen[:2]:
            for candidate in catalogue.co_purchased(product["id"], limit=6):
                if candidate["id"] not in seen_ids and candidate["id"] not in {p["id"] for p in picks}:
                    picks.append(candidate)
        rails["for_you"] = picks[:8]
        rails["seen"] = seen[:8]
    return render(request, "home.html", rails=rails,
                  title="Marzouk — everything, delivered")


@app.get("/c/{slug}", response_class=HTMLResponse)
def category_page(request: Request, slug: str):
    category = catalogue.category_by_slug(slug)
    if not category:
        return render(request, "404.html", status_code=404, title="Category not found")
    qp = request.query_params
    brands = tuple(b for b in qp.getlist("brand") if b)
    results = catalogue.search_products(
        category=slug, subcategory=qp.get("sub") or None, brands=brands,
        sort=qp.get("sort", "relevance"), page=int(qp.get("page", 1) or 1),
        min_price=_int_or_none(qp.get("min_price")) * 100 if qp.get("min_price") else None,
        max_price=_int_or_none(qp.get("max_price")) * 100 if qp.get("max_price") else None,
        min_rating=_float_or_none(qp.get("min_rating")),
        in_stock=qp.get("in_stock") == "1", on_sale=qp.get("on_sale") == "1",
    )
    return render(request, "listing.html", title=f"{category['name']} — Marzouk",
                  heading=category["name"], blurb=category["blurb"], category=category,
                  results=results, sorts=catalogue.SORTS, base_url=f"/c/{slug}",
                  active_brands=brands, filters=_filters_from(qp),
                  banner=photos.banner_url(slug) or f"/media/category/{slug}.svg", search_query="",
                  shelves=catalogue.shelves(slug), active_shelf=qp.get("sub", ""))


@app.get("/search", response_class=HTMLResponse)
def search_page(request: Request):
    qp = request.query_params
    q = qp.get("q", "").strip()
    brands = tuple(b for b in qp.getlist("brand") if b)
    results = catalogue.search_products(
        q=q, category=qp.get("category") or None, brands=brands,
        sort=qp.get("sort", "relevance"), page=int(qp.get("page", 1) or 1),
        min_price=_int_or_none(qp.get("min_price")) * 100 if qp.get("min_price") else None,
        max_price=_int_or_none(qp.get("max_price")) * 100 if qp.get("max_price") else None,
        min_rating=_float_or_none(qp.get("min_rating")),
        in_stock=qp.get("in_stock") == "1", on_sale=qp.get("on_sale") == "1",
    )
    heading = f"Results for “{q}”" if q else "All products"
    return render(request, "listing.html", title=f"{heading} — Marzouk", heading=heading,
                  blurb=f"{results['total']} products", category=None, results=results,
                  sorts=catalogue.SORTS, base_url="/search", active_brands=brands,
                  filters=_filters_from(qp), banner=None, search_query=q)


@app.get("/p/{slug}", response_class=HTMLResponse)
def product_page(request: Request, slug: str):
    product = catalogue.product_by_slug(slug)
    if not product:
        return render(request, "404.html", status_code=404, title="Product not found")
    variant_options: dict[str, list[dict]] = {}
    for variant in product["variants"]:
        for axis, value in variant["options"].items():
            bucket = variant_options.setdefault(axis, [])
            seen = next((item for item in bucket if item["value"] == value), None)
            if seen is None:
                bucket.append({"value": value, "in_stock": variant["stock"] > 0})
            elif variant["stock"] > 0:
                # An option is buyable if any variant carrying it is in stock.
                # Taking the flag from the first variant that mentions the value
                # greyed out colours and sizes that were on the shelf.
                seen["in_stock"] = True
    # The page has to open on a combination a shopper can actually buy: the
    # variant picker starts from these values, and a default that lands on a
    # sold-out or non-existent combination disables Add to basket on load.
    default_variant = next((v for v in product["variants"] if v["stock"] > 0),
                           product["variants"][0] if product["variants"] else None)
    import json as _json
    also = catalogue.co_purchased(product["id"], limit=4)
    similar = catalogue.similar_products(product, limit=4)
    seen = [p for p in catalogue.by_ids(recent_ids(request)) if p["id"] != product["id"]][:4]
    response = render(request, "product.html", title=f"{product['title']} — Marzouk",
                      product=product, default_variant=default_variant,
                      also_bought=also, similar=similar, recently_viewed=seen,
                      category=catalogue.category_by_slug(product["category"]),
                      variant_options=variant_options,
                      variants_json=_json.dumps([{"id": v["id"], "options": v["options"],
                                                  "price": v["price"], "stock": v["stock"],
                                                  "label": v["label"]} for v in product["variants"]]),
                      added=request.query_params.get("added") == "1")
    value = ",".join(str(i) for i in remember_view(request, product["id"]))
    response.set_cookie(RECENT_COOKIE, security.sign(value), max_age=30 * 86400,
                        httponly=True, samesite="lax", path="/")
    return response


@app.get("/media/product/{sku}.svg")
def product_image(sku: str):
    row = db.one("SELECT p.sku, p.category, p.brand, p.title, p.subcategory, c.hue "
                 "FROM products p JOIN categories c ON c.slug = p.category WHERE p.sku=?", (sku,))
    if not row:
        return PlainTextResponse("not found", status_code=404)
    svg = imaging.product_art(row["sku"], row["category"], row["hue"], row["brand"],
                              row["title"], row["subcategory"])
    return _svg_response(svg, etag=f"{row['sku']}-v2")


PHOTO_NAME = re.compile(r"^[a-z0-9]+(?:[-_][a-z0-9]+)*-\d+(?:-\d+)?$")
MEDIA_CACHE = {"Cache-Control": "public, max-age=604800, immutable"}


@app.get("/media/p/{name}.webp")
def product_photo(name: str):
    """A licensed product photograph (400px grid size, or the 800px original)."""
    if not PHOTO_NAME.match(name):
        return PlainTextResponse("not found", status_code=404)
    path = BASE_DIR / "static" / "img" / "p" / f"{name}.webp"
    if not path.is_file():
        return PlainTextResponse("not found", status_code=404)
    return FileResponse(path, media_type="image/webp", headers=MEDIA_CACHE)


@app.get("/media/b/{name}.webp")
def department_photo(name: str):
    """A wide department photograph (1200px, or the 600px band)."""
    if not PHOTO_NAME.match(name):
        return PlainTextResponse("not found", status_code=404)
    path = BASE_DIR / "static" / "img" / "b" / f"{name}.webp"
    if not path.is_file():
        return PlainTextResponse("not found", status_code=404)
    return FileResponse(path, media_type="image/webp", headers=MEDIA_CACHE)


@app.get("/media/category/{slug}.svg")
def category_image(slug: str):
    category = catalogue.category_by_slug(slug)
    if not category:
        return PlainTextResponse("not found", status_code=404)
    return _svg_response(imaging.category_banner(category["slug"], category["name"], category["hue"]),
                         etag=f"{slug}-v1")


def _svg_response(svg: str, etag: str) -> Response:
    return Response(svg, media_type="image/svg+xml",
                    headers={"Cache-Control": "public, max-age=604800, immutable",
                             "ETag": f'"{etag}"'})


@app.get("/favicon.svg")
def favicon():
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
           '<rect width="64" height="64" rx="14" fill="#14110f"/>'
           '<text x="32" y="44" font-family="Georgia, serif" font-size="36" fill="#e8c07a" '
           'text-anchor="middle">M</text></svg>')
    return _svg_response(svg, etag="favicon-1")


@app.post("/cart/add")
async def cart_add(request: Request):
    form = await request.form()
    variant_raw = str(form.get("variant_id") or "")
    ok, message = cart_mod.add(request.state.cart_id, int(form.get("product_id") or 0),
                               int(variant_raw) if variant_raw else None,
                               int(form.get("qty") or 1))
    target = safe_next(str(form.get("next") or request.headers.get("referer") or "/cart"), "/cart")
    if not ok:
        return RedirectResponse(_with_flash(target, message), status_code=303)
    separator = "&" if "?" in target else "?"
    return RedirectResponse(f"{target}{separator}added=1", status_code=303)


@app.get("/cart", response_class=HTMLResponse)
def cart_page(request: Request):
    rows = cart_mod.items(request.state.cart_id)
    totals = cart_mod.totals(rows, promo=promo_from_cookie(request))
    return render(request, "cart.html", title="Your basket — Marzouk", items=rows, totals=totals,
                  flash=request.query_params.get("flash"))


@app.post("/cart/update")
async def cart_update(request: Request):
    form = await request.form()
    product_id = int(form.get("product_id") or 0)
    variant_raw = str(form.get("variant_id") or "")
    if product_id:
        cart_mod.set_qty(request.state.cart_id, product_id,
                         int(variant_raw) if variant_raw else None, int(form.get("qty") or 0))
    return RedirectResponse("/cart", status_code=303)


@app.post("/cart/remove")
async def cart_remove(request: Request):
    form = await request.form()
    variant_raw = str(form.get("variant_id") or "")
    cart_mod.remove(request.state.cart_id, int(form.get("product_id") or 0),
                    int(variant_raw) if variant_raw else None)
    return RedirectResponse("/cart", status_code=303)


@app.post("/cart/promo")
async def cart_promo(request: Request):
    form = await request.form()
    if form.get("clear"):
        response = RedirectResponse("/cart?flash=Promo+code+removed", status_code=303)
        response.delete_cookie("mz_promo", path="/")
        return response
    code = (form.get("code") or "").strip().upper()
    response = RedirectResponse("/cart", status_code=303)
    if not code:
        response.headers["location"] = "/cart?flash=Enter+a+promo+code+first"
    elif cart_mod.find_promo(code):
        response.set_cookie("mz_promo", promo_cookie(code), max_age=86400,
                            httponly=True, samesite="lax", path="/")
        response.headers["location"] = f"/cart?flash=Promo+{code}+applied"
    else:
        response.headers["location"] = "/cart?flash=That+code+is+not+valid"
    return response


@app.get("/checkout", response_class=HTMLResponse)
def checkout_page(request: Request):
    rows = cart_mod.items(request.state.cart_id)
    if not rows:
        return RedirectResponse("/cart", status_code=303)
    method = request.query_params.get("shipping", "standard")
    totals = cart_mod.totals(rows, method=method, promo=promo_from_cookie(request))
    user = getattr(request.state, "user", None)
    return render(request, "checkout.html", title="Checkout — Marzouk", items=rows, totals=totals,
                  method=method, prefill=dict(user) if user else {}, errors={}, values={})


@app.post("/checkout", response_class=HTMLResponse)
async def checkout_submit(request: Request):
    form = await request.form()
    rows = cart_mod.items(request.state.cart_id)
    if not rows:
        return RedirectResponse("/cart", status_code=303)
    values = {k: (form.get(k) or "").strip() for k in
              ("name", "email", "phone", "address1", "address2", "city", "region",
               "postcode", "note", "shipping")}
    method = values["shipping"] or "standard"
    promo = promo_from_cookie(request)
    totals = cart_mod.totals(rows, method=method, promo=promo)
    errors = validate_checkout(values)
    if errors:
        return render(request, "checkout.html", status_code=422, title="Checkout — Marzouk",
                      items=rows, totals=totals, method=method, prefill=values, errors=errors,
                      values=values)

    number = _order_number()
    user = getattr(request.state, "user", None)
    conn = db.connect()
    with conn:
        cur = conn.execute(
            "INSERT INTO orders(number,user_id,email,name,phone,address1,address2,city,region,"
            "postcode,country,shipping_method,note,subtotal,shipping,discount,total,promo,status,created) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (number, user["id"] if user else None, values["email"], values["name"],
             values["phone"], values["address1"], values["address2"], values["city"],
             values["region"], values["postcode"], "Egypt", method, values["note"],
             totals["subtotal"], totals["shipping"], totals["discount"], totals["total"],
             (promo or {}).get("code", ""), "pending",
             datetime.now(timezone.utc).replace(microsecond=0).isoformat()),
        )
        order_id = cur.lastrowid
        for item in rows:
            conn.execute(
                "INSERT INTO order_items(order_id,product_id,variant_id,sku,title,slug,options,"
                "unit_price,qty,line_total) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (order_id, item["product_id"], item["variant_id"], item["sku"], item["title"],
                 item["slug"], item["label"], item["unit_price"], item["qty"], item["line_total"]),
            )
            if item["variant_id"]:
                conn.execute("UPDATE variants SET stock = MAX(0, stock - ?) WHERE id=?",
                             (item["qty"], item["variant_id"]))
            conn.execute("UPDATE products SET stock = MAX(0, stock - ?) WHERE id=?",
                         (item["qty"], item["product_id"]))
        conn.execute("INSERT INTO events(ts,kind,detail) VALUES (?,?,?)",
                     (datetime.now(timezone.utc).isoformat(), "order", number))
    cart_mod.clear(request.state.cart_id)
    response = RedirectResponse(f"/order/{number}", status_code=303)
    response.set_cookie("mz_last_order", security.sign(number), max_age=30 * 86400,
                        httponly=True, samesite="lax", path="/")
    response.delete_cookie("mz_promo", path="/")
    return response


def validate_checkout(values: dict) -> dict:
    errors: dict[str, str] = {}
    if len(values["name"]) < 2:
        errors["name"] = "Enter the name for the delivery."
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", values["email"]):
        errors["email"] = "Enter an email we can send the confirmation to."
    if len(re.sub(r"\D", "", values["phone"])) < 8:
        errors["phone"] = "Enter a phone number the courier can reach."
    if len(values["address1"]) < 5:
        errors["address1"] = "Enter the street and building."
    if not values["city"]:
        errors["city"] = "Enter a city."
    if not values["region"]:
        errors["region"] = "Enter a governorate."
    if values["shipping"] not in ("standard", "express"):
        errors["shipping"] = "Choose a delivery speed."
    return errors


def _order_number() -> str:
    stamp = datetime.now(timezone.utc).strftime("%y%m%d")
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return f"MZ-{stamp}-" + "".join(secrets.choice(alphabet) for _ in range(4))


def _can_view_order(request: Request, order) -> bool:
    if not order:
        return False
    user = getattr(request.state, "user", None)
    if user and (order["user_id"] == user["id"] or user["is_admin"]):
        return True
    return security.unsign(request.cookies.get("mz_last_order") or "") == order["number"]


@app.post("/order/{number}/reorder")
def reorder(request: Request, number: str):
    order = db.one("SELECT * FROM orders WHERE number=?", (number,))
    if not _can_view_order(request, order):
        return RedirectResponse("/cart", status_code=303)
    items = db.query("SELECT * FROM order_items WHERE order_id=?", (order["id"],))
    added, skipped = 0, 0
    for item in items:
        ok, _message = cart_mod.add(request.state.cart_id, item["product_id"], item["variant_id"],
                                    item["qty"])
        if ok:
            added += 1
        else:
            skipped += 1
    flash = f"{added} item{'s' if added != 1 else ''} added to your basket"
    if skipped:
        flash += f", {skipped} no longer available"
    return RedirectResponse(_with_flash("/cart", flash), status_code=303)


@app.get("/order/{number}", response_class=HTMLResponse)
def order_page(request: Request, number: str):
    order = db.one("SELECT * FROM orders WHERE number=?", (number,))
    if not _can_view_order(request, order):
        return render(request, "404.html", status_code=404, title="Order not found")
    items = db.query("SELECT * FROM order_items WHERE order_id=? ORDER BY id", (order["id"],))
    return render(request, "order.html", title=f"Order {number} — Marzouk", order=order, items=items)


@app.get("/signup", response_class=HTMLResponse)
def signup_page(request: Request):
    return render(request, "signup.html", title="Create an account — Marzouk", errors={}, values={})


@app.post("/signup", response_class=HTMLResponse)
async def signup_submit(request: Request):
    form = await request.form()
    values = {k: (form.get(k) or "").strip() for k in ("name", "email", "password")}
    errors = {}
    if len(values["name"]) < 2:
        errors["name"] = "Enter your name."
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", values["email"]):
        errors["email"] = "Enter a valid email address."
    if len(values["password"]) < 8:
        errors["password"] = "Use at least 8 characters."
    if not errors and db.one("SELECT 1 FROM users WHERE email=?", (values["email"].lower(),)):
        errors["email"] = "That email already has an account."
    if errors:
        return render(request, "signup.html", status_code=422, title="Create an account — Marzouk",
                      errors=errors, values=values)
    cur = db.execute(
        "INSERT INTO users(email,name,password_hash,is_admin,created) VALUES (?,?,?,0,?)",
        (values["email"].lower(), values["name"], security.hash_password(values["password"]),
         datetime.now(timezone.utc).replace(microsecond=0).isoformat()),
    )
    security.login_session(request.state.session["id"], cur.lastrowid)
    return RedirectResponse("/account", status_code=303)


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return render(request, "login.html", title="Sign in — Marzouk", errors={}, values={},
                  next=request.query_params.get("next", "/account"))


@app.post("/login", response_class=HTMLResponse)
async def login_submit(request: Request):
    form = await request.form()
    email = (form.get("email") or "").strip().lower()
    next_url = safe_next(str(form.get("next") or "/account"))
    user = db.one("SELECT * FROM users WHERE email=?", (email,))
    if not user or not security.verify_password(form.get("password") or "", user["password_hash"]):
        return render(request, "login.html", status_code=401, title="Sign in — Marzouk",
                      errors={"form": "That email and password do not match an account."},
                      values={"email": email}, next=next_url)
    security.login_session(request.state.session["id"], user["id"])
    return RedirectResponse(next_url, status_code=303)


@app.post("/logout")
def logout(request: Request):
    security.logout_session(request.state.session["id"])
    response = RedirectResponse("/", status_code=303)
    response.delete_cookie(security.COOKIE_NAME, path="/")
    return response


@app.get("/account", response_class=HTMLResponse)
def account_page(request: Request):
    user = getattr(request.state, "user", None)
    if not user:
        return RedirectResponse("/login?next=/account", status_code=303)
    orders = db.query("SELECT * FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 20", (user["id"],))
    return render(request, "account.html", title="Your account — Marzouk", orders=orders)


@app.get("/account/orders/{number}", response_class=HTMLResponse)
def account_order(request: Request, number: str):
    user = getattr(request.state, "user", None)
    if not user:
        return RedirectResponse("/login", status_code=303)
    order = db.one("SELECT * FROM orders WHERE number=? AND user_id=?", (number, user["id"]))
    if not order:
        return render(request, "404.html", status_code=404, title="Order not found")
    items = db.query("SELECT * FROM order_items WHERE order_id=? ORDER BY id", (order["id"],))
    return render(request, "order.html", title=f"Order {number} — Marzouk", order=order, items=items)


def _admin(request: Request):
    user = getattr(request.state, "user", None)
    return user if user and user["is_admin"] else None


@app.get("/admin/login", response_class=HTMLResponse)
def admin_login_page(request: Request):
    return render(request, "admin_login.html", title="Store admin — Marzouk", errors={}, values={})


@app.post("/admin/login", response_class=HTMLResponse)
async def admin_login(request: Request):
    form = await request.form()
    email = (form.get("email") or "").strip().lower()
    user = db.one("SELECT * FROM users WHERE email=? AND is_admin=1", (email,))
    if not user or not security.verify_password(form.get("password") or "", user["password_hash"]):
        return render(request, "admin_login.html", status_code=401, title="Store admin — Marzouk",
                      errors={"form": "Wrong admin email or password."},
                      values={"email": email})
    security.login_session(request.state.session["id"], user["id"])
    return RedirectResponse("/admin", status_code=303)


@app.get("/admin", response_class=HTMLResponse)
def admin_home(request: Request):
    if not _admin(request):
        return RedirectResponse("/admin/login", status_code=303)
    return render(request, "admin.html", title="Store admin — Marzouk",
                  overview=catalogue.admin_overview())


@app.get("/admin/products", response_class=HTMLResponse)
def admin_products(request: Request):
    if not _admin(request):
        return RedirectResponse("/admin/login", status_code=303)
    q = request.query_params.get("q", "").strip()
    results = catalogue.search_products(q=q, page=int(request.query_params.get("page", 1) or 1),
                                        per_page=20, sort="popular")
    return render(request, "admin_products.html", title="Products — Marzouk admin",
                  results=results, q=q)


@app.post("/admin/products/{product_id}")
async def admin_update_product(request: Request, product_id: int):
    if not _admin(request):
        return RedirectResponse("/admin/login", status_code=303)
    form = await request.form()
    price_raw = str(form.get("price") or "").strip()
    stock_raw = str(form.get("stock") or "").strip()
    if price_raw:
        try:
            db.execute("UPDATE products SET price=? WHERE id=?",
                       (int(round(float(price_raw) * 100)), product_id))
        except ValueError:
            pass
    if stock_raw:
        try:
            db.execute("UPDATE products SET stock=? WHERE id=?", (max(0, int(stock_raw)), product_id))
        except ValueError:
            pass
    return RedirectResponse(safe_next(str(form.get("next") or "/admin/products")), status_code=303)


@app.get("/admin/orders", response_class=HTMLResponse)
def admin_orders(request: Request):
    if not _admin(request):
        return RedirectResponse("/admin/login", status_code=303)
    status = request.query_params.get("status") or ""
    if status:
        orders = db.query("SELECT * FROM orders WHERE status=? ORDER BY id DESC LIMIT 100", (status,))
    else:
        orders = db.query("SELECT * FROM orders ORDER BY id DESC LIMIT 100")
    return render(request, "admin_orders.html", title="Orders — Marzouk admin", orders=orders,
                  active_status=status)


@app.get("/admin/orders/{number}", response_class=HTMLResponse)
def admin_order(request: Request, number: str):
    if not _admin(request):
        return RedirectResponse("/admin/login", status_code=303)
    order = db.one("SELECT * FROM orders WHERE number=?", (number,))
    if not order:
        return render(request, "404.html", status_code=404, title="Order not found")
    items = db.query("SELECT * FROM order_items WHERE order_id=? ORDER BY id", (order["id"],))
    return render(request, "admin_order.html", title=f"Order {number} — Marzouk admin",
                  order=order, items=items)


@app.post("/admin/orders/{number}/status")
async def admin_order_status(request: Request, number: str):
    if not _admin(request):
        return RedirectResponse("/admin/login", status_code=303)
    form = await request.form()
    status = str(form.get("status") or "")
    if status in ORDER_STATUSES:
        db.execute("UPDATE orders SET status=? WHERE number=?", (status, number))
    return RedirectResponse(f"/admin/orders/{number}", status_code=303)


@app.get("/api/suggest")
def api_suggest(q: str = ""):
    items = catalogue.search_suggestions(q, limit=6)
    return JSONResponse({"items": [{"title": i["title"], "slug": i["slug"], "price": money(i["price"])}
                                   for i in items]})


@app.get("/api/stats")
def api_stats():
    data = db.stats()
    data["orders"] = db.one("SELECT COUNT(*) AS n FROM orders")["n"]
    return JSONResponse(data)


@app.get("/healthz")
def healthz():
    return JSONResponse({"ok": True, "products": db.stats().get("products", 0)})


@app.get("/robots.txt", response_class=PlainTextResponse)
def robots():
    return "User-agent: *\nDisallow: /admin\nDisallow: /account\n"


@app.exception_handler(404)
async def not_found(request: Request, exc):
    return templates.TemplateResponse(request, "404.html", context(request, title="Not found"),
                                      status_code=404)


def _int_or_none(value):
    try:
        return int(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _float_or_none(value):
    try:
        return float(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _filters_from(qp) -> dict:
    return {
        "min_price": qp.get("min_price", ""),
        "max_price": qp.get("max_price", ""),
        "min_rating": qp.get("min_rating", ""),
        "in_stock": qp.get("in_stock") == "1",
        "on_sale": qp.get("on_sale") == "1",
        "sort": qp.get("sort", "relevance"),
    }


def _with_flash(url: str, message: str) -> str:
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}" + urlencode({"flash": message})
