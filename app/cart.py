"""The basket. Stored in SQLite against a cart id held on the session row."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from . import db

FREE_SHIPPING_OVER = 150_000  # piastres: E£1,500
STANDARD_SHIPPING = 6_000     # E£60
EXPRESS_SHIPPING = 12_000     # E£120


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def add(cart_id: str, product_id: int, variant_id: int | None, qty: int = 1) -> tuple[bool, str]:
    product = db.one("SELECT id, title, stock FROM products WHERE id=?", (product_id,))
    if not product:
        return False, "That product is no longer listed."
    if variant_id is not None:
        variant = db.one("SELECT id, stock FROM variants WHERE id=? AND product_id=?",
                         (variant_id, product_id))
        if not variant:
            return False, "That option is no longer available."
        available = variant["stock"]
    else:
        available = product["stock"]
    if available <= 0:
        return False, "Out of stock."
    existing = db.one(
        "SELECT qty FROM cart_items WHERE cart_id=? AND product_id=? AND "
        "(variant_id IS ? OR variant_id = ?)",
        (cart_id, product_id, variant_id, variant_id),
    )
    qty = max(1, min(int(qty), 20))
    new_qty = min(available, (existing["qty"] if existing else 0) + qty)
    if existing:
        db.execute(
            "UPDATE cart_items SET qty=? WHERE cart_id=? AND product_id=? AND "
            "(variant_id IS ? OR variant_id = ?)",
            (new_qty, cart_id, product_id, variant_id, variant_id),
        )
    else:
        db.execute(
            "INSERT INTO cart_items(cart_id,product_id,variant_id,qty,added) VALUES (?,?,?,?,?)",
            (cart_id, product_id, variant_id, new_qty, _now()),
        )
    return True, "Added to basket."


def set_qty(cart_id: str, product_id: int, variant_id: int | None, qty: int) -> None:
    if qty <= 0:
        remove(cart_id, product_id, variant_id)
        return
    db.execute(
        "UPDATE cart_items SET qty=? WHERE cart_id=? AND product_id=? AND "
        "(variant_id IS ? OR variant_id = ?)",
        (min(int(qty), 20), cart_id, product_id, variant_id, variant_id),
    )


def remove(cart_id: str, product_id: int, variant_id: int | None) -> None:
    db.execute(
        "DELETE FROM cart_items WHERE cart_id=? AND product_id=? AND "
        "(variant_id IS ? OR variant_id = ?)",
        (cart_id, product_id, variant_id, variant_id),
    )


def clear(cart_id: str) -> None:
    db.execute("DELETE FROM cart_items WHERE cart_id=?", (cart_id,))


def items(cart_id: str) -> list[dict]:
    rows = db.query(
        "SELECT ci.product_id, ci.variant_id, ci.qty, p.slug, p.title, p.brand, p.category, "
        "       p.price AS base_price, p.stock AS base_stock, v.label, v.options, "
        "       v.price AS variant_price, v.stock AS variant_stock, v.sku AS variant_sku, p.sku "
        "FROM cart_items ci JOIN products p ON p.id = ci.product_id "
        "LEFT JOIN variants v ON v.id = ci.variant_id "
        "WHERE ci.cart_id=? ORDER BY ci.added",
        (cart_id,),
    )
    out = []
    for row in rows:
        unit = row["variant_price"] or row["base_price"]
        available = row["variant_stock"] if row["variant_id"] else row["base_stock"]
        qty = min(row["qty"], max(available, 0))
        out.append({
            "product_id": row["product_id"],
            "variant_id": row["variant_id"],
            "slug": row["slug"],
            "title": row["title"],
            "brand": row["brand"],
            "category": row["category"],
            "sku": row["variant_sku"] or row["sku"],
            "options": json.loads(row["options"]) if row["options"] else {},
            "label": row["label"] or "",
            "unit_price": unit,
            "qty": qty,
            "line_total": unit * qty,
            "available": available,
        })
    return out


def totals(rows: list[dict], method: str = "standard", promo: dict | None = None) -> dict:
    subtotal = sum(r["line_total"] for r in rows)
    count = sum(r["qty"] for r in rows)
    shipping = 0
    if rows:
        if method == "express":
            shipping = EXPRESS_SHIPPING
        elif subtotal < FREE_SHIPPING_OVER:
            shipping = STANDARD_SHIPPING
    discount = 0
    if promo and subtotal >= promo["min_subtotal"]:
        if promo["kind"] == "percent":
            discount = subtotal * promo["value"] // 100
        elif promo["kind"] == "fixed":
            discount = min(promo["value"], subtotal)
        elif promo["kind"] == "shipping":
            shipping = 0
    total = max(0, subtotal - discount) + shipping
    return {
        "subtotal": subtotal,
        "shipping": shipping,
        "discount": discount,
        "total": total,
        "count": count,
        "free_shipping_gap": max(0, FREE_SHIPPING_OVER - subtotal),
    }


def find_promo(code: str) -> dict | None:
    if not code:
        return None
    row = db.one("SELECT * FROM promos WHERE code=? AND active=1", (code.strip().upper(),))
    return dict(row) if row else None
