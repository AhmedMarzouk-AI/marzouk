"""Read-side queries: rails, listings, facets, search and product detail.

Every page in the shop is rendered from these functions. Search goes through
FTS5 with BM25 weights, a title boost and a typo-correction pass; listings use
plain indexed filters. Nothing here writes.
"""

from __future__ import annotations

import json
import time
from functools import lru_cache

from . import db
from .search import build_match, correct, match_from_tokens, tokens

PAGE_SIZE = 24

SORTS = {
    "relevance": "Relevance",
    "price_asc": "Price: low to high",
    "price_desc": "Price: high to low",
    "rating": "Customer rating",
    "newest": "Newest arrivals",
    "popular": "Most reviewed",
}

ORDER_SQL = {
    "price_asc": "p.price ASC, p.rating DESC",
    "price_desc": "p.price DESC, p.rating DESC",
    "rating": "p.rating DESC, p.reviews DESC",
    "newest": "p.created DESC, p.id DESC",
    "popular": "p.reviews DESC, p.rating DESC",
}


def _product(row) -> dict:
    item = dict(row)
    for field in ("description", "bullets", "specs", "histogram", "samples", "tags", "badges"):
        if field in item and isinstance(item[field], str):
            item[field] = json.loads(item[field])
    return item


@lru_cache(maxsize=1)
def categories() -> tuple[dict, ...]:
    rows = db.query("SELECT * FROM categories ORDER BY position")
    return tuple(dict(r) for r in rows)


def category_by_slug(slug: str) -> dict | None:
    for cat in categories():
        if cat["slug"] == slug:
            return cat
    return None


def shelves(category: str) -> list[dict]:
    """Subcategories with counts, for the department page's shelf chips."""
    rows = db.query(
        "SELECT subcategory AS name, COUNT(*) AS count FROM products WHERE category=? "
        "GROUP BY subcategory ORDER BY count DESC", (category,))
    return [dict(r) for r in rows]


def brands_for(category: str | None = None) -> list[str]:
    if category:
        rows = db.query(
            "SELECT brand, COUNT(*) AS n FROM products WHERE category=? GROUP BY brand ORDER BY n DESC",
            (category,))
    else:
        rows = db.query("SELECT brand, COUNT(*) AS n FROM products GROUP BY brand ORDER BY brand")
    return [r["brand"] for r in rows]


def _lookup(prefix: str, low: int, high: int, limit: int):
    return db.query(
        "SELECT term, df FROM search_terms WHERE term LIKE ? AND length(term) BETWEEN ? AND ? "
        "ORDER BY df DESC LIMIT ?",
        (prefix + "%", low, high, limit),
    )


def search_products(q: str = "", category: str | None = None, subcategory: str | None = None,
                    brands: tuple[str, ...] = (), min_price: int | None = None,
                    max_price: int | None = None, min_rating: float | None = None,
                    in_stock: bool = False, on_sale: bool = False,
                    sort: str = "relevance", page: int = 1, per_page: int = PAGE_SIZE,
                    facets: bool = True) -> dict:
    started = time.perf_counter()
    q = (q or "").strip()
    match = ""
    toks: list[str] = []
    suggestion = None

    if q:
        toks = tokens(q)
        if toks:
            fixed, changes = correct(toks, _lookup)
            if changes:
                suggestion = " ".join(fixed)
            merged = _merge_compounds(fixed)
            toks = merged
            match = match_from_tokens(toks)

    def clause(brand_filter: bool = True, category_filter: bool = True):
        where, params = [], []
        if match:
            where.append("products_fts MATCH ?")
            params.append(match)
        if category and category_filter:
            where.append("p.category = ?")
            params.append(category)
        if subcategory:
            where.append("p.subcategory = ?")
            params.append(subcategory)
        if brands and brand_filter:
            where.append("p.brand IN (" + ",".join("?" * len(brands)) + ")")
            params.extend(brands)
        if min_price is not None:
            where.append("p.price >= ?")
            params.append(min_price)
        if max_price is not None:
            where.append("p.price <= ?")
            params.append(max_price)
        if min_rating:
            where.append("p.rating >= ?")
            params.append(min_rating)
        if in_stock:
            where.append("p.stock > 0")
        if on_sale:
            where.append("p.compare_at IS NOT NULL")
        return (" WHERE " + " AND ".join(where)) if where else "", params

    join = " FROM products p"
    if match:
        join += " JOIN products_fts f ON f.rowid = p.id"

    def run(where_sql, params, order_sql, limit, offset):
        if match:
            rank = "bm25(products_fts, 9.0, 6.0, 3.0, 1.0)"
            boost_params = []
            boost = rank
            if q:
                boost += " + CASE WHEN p.title LIKE ? THEN -6.0 ELSE 0 END"
                boost_params.append(f"%{q}%")
            select = f"SELECT p.*, ({boost}) AS rank"
            return db.query(select + join + where_sql + f" ORDER BY {order_sql} LIMIT ? OFFSET ?",
                            tuple(boost_params) + tuple(params) + (limit, offset))
        select = "SELECT p.*"
        return db.query(select + join + where_sql + f" ORDER BY {order_sql} LIMIT ? OFFSET ?",
                        tuple(params) + (limit, offset))

    def count(where_sql, params):
        row = db.one("SELECT COUNT(*) AS n" + join + where_sql, tuple(params))
        return row["n"] if row else 0

    if sort == "relevance":
        # In stock and well rated first: a shopper should not have to dig past
        # sold-out or badly reviewed items to find something they can buy.
        if match:
            order_sql = ("(rank + CASE WHEN p.stock <= 0 THEN 1.5 ELSE 0 END "
                         "- (p.rating - 4.2) * 0.25) ASC, p.popularity DESC")
        else:
            order_sql = ("(CASE WHEN p.stock <= 0 THEN 1 ELSE 0 END) ASC, "
                         "p.popularity DESC, p.rating DESC")
    else:
        order_sql = ORDER_SQL.get(sort, "p.popularity DESC")

    where_sql, params = clause()
    total = count(where_sql, params)
    relaxed = False

    # If a strict AND query still finds nothing, try the words joined by OR.
    if match and total == 0 and len(toks) > 1:
        or_match, _ = build_match(q, "or")
        if or_match:
            match = or_match
            where_sql, params = clause()
            total = count(where_sql, params)
            relaxed = total > 0

    pages = max(1, (total + per_page - 1) // per_page)
    page = max(1, min(page, pages))
    offset = (page - 1) * per_page
    rows = run(where_sql, params, order_sql, per_page, offset) if total else []

    facet_data: dict = {}
    if facets:
        bwhere, bparams = clause(brand_filter=False)
        facet_data["brands"] = [
            {"value": r["brand"], "count": r["n"]}
            for r in db.query(
                "SELECT p.brand, COUNT(*) AS n" + join + bwhere +
                " GROUP BY p.brand ORDER BY n DESC LIMIT 14", tuple(bparams))
        ]
        cwhere, cparams = clause(category_filter=False)
        facet_data["categories"] = [
            {"value": r["category"], "count": r["n"]}
            for r in db.query(
                "SELECT p.category, COUNT(*) AS n" + join + cwhere +
                " GROUP BY p.category ORDER BY n DESC LIMIT 14", tuple(cparams))
        ]
        swhere, sparams = clause()
        bounds = db.one("SELECT MIN(p.price) AS lo, MAX(p.price) AS hi" + join + swhere, tuple(sparams))
        facet_data["price"] = {"lo": bounds["lo"] or 0, "hi": bounds["hi"] or 0}

    return {
        "products": [_product(r) for r in rows],
        "total": total,
        "page": page,
        "pages": pages,
        "per_page": per_page,
        "sort": sort,
        "query": q,
        "suggestion": suggestion,
        "relaxed": relaxed,
        "facets": facet_data,
        "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
    }


def _merge_compounds(toks: list[str]) -> list[str]:
    """Join neighbouring tokens whose concatenation is a real term."""
    def known(term: str) -> bool:
        return db.one("SELECT 1 FROM search_terms WHERE term=?", (term,)) is not None

    out: list[str] = []
    i = 0
    while i < len(toks):
        if i + 1 < len(toks):
            joined = toks[i] + toks[i + 1]
            if known(joined):
                out.append(joined)
                i += 2
                continue
        out.append(toks[i])
        i += 1
    if len(out) == len(toks) and len(toks) > 2:
        whole = "".join(toks)
        if known(whole):
            return [whole]
    return out


def product_by_slug(slug: str) -> dict | None:
    row = db.one("SELECT * FROM products WHERE slug=?", (slug,))
    if not row:
        return None
    product = _product(row)
    product["variants"] = [
        dict(v, options=json.loads(v["options"]))
        for v in db.query("SELECT * FROM variants WHERE product_id=? ORDER BY id", (row["id"],))
    ]
    return product


def related_products(product: dict, limit: int = 4) -> list[dict]:
    rows = db.query(
        "SELECT * FROM products WHERE category=? AND id != ? "
        "ORDER BY ABS(price - ?) ASC, rating DESC LIMIT ?",
        (product["category"], product["id"], product["price"], limit),
    )
    return [_product(r) for r in rows]


def _rail(sql: str, params: tuple = (), limit: int = 8) -> list[dict]:
    return [_product(r) for r in db.query(sql, params + (limit,))]


def home_rails() -> dict:
    featured = _rail("SELECT * FROM products ORDER BY popularity DESC LIMIT ?", (), 10)
    deals = _rail(
        "SELECT * FROM products WHERE compare_at IS NOT NULL "
        "ORDER BY (1.0 - CAST(price AS REAL) / compare_at) DESC LIMIT ?", (), 8)
    new = _rail("SELECT * FROM products ORDER BY created DESC, id DESC LIMIT ?", (), 8)
    best = _rail("SELECT * FROM products ORDER BY reviews DESC, rating DESC LIMIT ?", (), 8)
    rails = []
    for cat in categories()[:8]:
        items = _rail("SELECT * FROM products WHERE category=? ORDER BY popularity DESC LIMIT ?",
                      (cat["slug"],), 4)
        rails.append({"category": cat, "products": items})
    return {"featured": featured, "deals": deals, "new": new, "bestsellers": best, "rails": rails}


def search_suggestions(prefix: str, limit: int = 8) -> list[dict]:
    """Small typeahead: titles that contain the typed words."""
    from .search import fold

    cleaned = fold(prefix)
    if len(cleaned) < 2:
        return []
    rows = db.query(
        "SELECT p.slug, p.title, p.category, p.price FROM products p "
        "WHERE p.title LIKE ? ORDER BY p.popularity DESC LIMIT ?",
        (prefix.strip().title() + "%", limit),
    )
    if not rows:
        rows = db.query(
            "SELECT p.slug, p.title, p.category, p.price FROM products p "
            "WHERE p.title LIKE ? ORDER BY p.popularity DESC LIMIT ?",
            ("%" + prefix.strip().title() + "%", limit),
        )
    return [dict(r) for r in rows]


def admin_overview() -> dict:
    stats = db.one(
        "SELECT COUNT(*) AS orders, COALESCE(SUM(total),0) AS revenue, "
        "SUM(CASE WHEN status='pending' THEN 1 ELSE 0 END) AS pending FROM orders"
    )
    low = db.one("SELECT COUNT(*) AS n FROM products WHERE stock <= 5")
    recent = db.query("SELECT * FROM orders ORDER BY id DESC LIMIT 8")
    return {"orders": stats["orders"], "revenue": stats["revenue"], "pending": stats["pending"] or 0,
            "low_stock": low["n"], "recent": recent, "catalogue": db.stats()}


# ---------------------------------------------------------------------------
# Recommendations: co-purchase from the order history, similarity by shelf and
# price, and recently viewed from a signed cookie.


def co_purchased(product_id: int, limit: int = 6) -> list[dict]:
    """Products that appear in the same baskets as this one, most often first."""
    rows = db.query(
        "SELECT oi2.product_id AS id, COUNT(*) AS together "
        "FROM order_items oi1 "
        "JOIN order_items oi2 ON oi2.order_id = oi1.order_id AND oi2.product_id != oi1.product_id "
        "WHERE oi1.product_id = ? "
        "GROUP BY oi2.product_id ORDER BY together DESC, oi2.product_id LIMIT ?",
        (product_id, limit * 3),
    )
    if not rows:
        return []
    ids = [r["id"] for r in rows]
    counts = {r["id"]: r["together"] for r in rows}
    placeholders = ",".join("?" * len(ids))
    products = db.query(f"SELECT * FROM products WHERE id IN ({placeholders})", tuple(ids))
    out = []
    for row in products:
        item = _product(row)
        item["also_bought"] = counts[row["id"]]
        out.append(item)
    out.sort(key=lambda p: (p["stock"] <= 0, -p["also_bought"], -p["rating"]))
    return out[:limit]


def similar_products(product: dict, limit: int = 6) -> list[dict]:
    """Same department, close in price, best rated first."""
    low = int(product["price"] * 0.6)
    high = int(product["price"] * 1.6)
    rows = db.query(
        "SELECT * FROM products WHERE category = ? AND id != ? AND price BETWEEN ? AND ? "
        "ORDER BY ABS(price - ?) ASC, rating DESC, reviews DESC LIMIT ?",
        (product["category"], product["id"], low, high, product["price"], limit * 2),
    )
    items = [_product(r) for r in rows]
    items.sort(key=lambda p: (p["stock"] <= 0, -p["rating"]))
    return items[:limit]


def by_ids(ids: list[int]) -> list[dict]:
    """Products in the order given, skipping anything retired."""
    if not ids:
        return []
    placeholders = ",".join("?" * len(ids))
    rows = db.query(f"SELECT * FROM products WHERE id IN ({placeholders})", tuple(ids))
    found = {row["id"]: _product(row) for row in rows}
    return [found[i] for i in ids if i in found]


def popular_in(category: str | None = None, limit: int = 8) -> list[dict]:
    if category:
        rows = db.query(
            "SELECT * FROM products WHERE category=? AND stock > 0 "
            "ORDER BY reviews DESC, rating DESC LIMIT ?", (category, limit))
    else:
        rows = db.query(
            "SELECT * FROM products WHERE stock > 0 ORDER BY reviews DESC, rating DESC LIMIT ?",
            (limit,))
    return [_product(r) for r in rows]
