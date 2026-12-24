"""Score the "customers also bought" rail against the seeded order history.

    python scripts/eval_recs.py

For every basket in the seeded orders (baskets of two or more items), the first
item is the query and the rest are the truth. We ask: does the top four
co-purchase recommendation contain at least one of the other items in that
basket? The baseline is the four most-reviewed products in the same department,
which is what a shop shows when it has no data at all.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import catalogue, db  # noqa: E402


def main() -> None:
    db.init_db()
    orders = db.query(
        "SELECT order_id, GROUP_CONCAT(product_id) AS ids FROM order_items "
        "GROUP BY order_id HAVING COUNT(*) >= 2")
    baskets = []
    for row in orders:
        ids = [int(i) for i in row["ids"].split(",")]
        baskets.append((ids[0], set(ids[1:])))

    hits = base_hits = 0
    coverage = 0
    for anchor, truth in baskets:
        picks = catalogue.co_purchased(anchor, limit=4)
        if picks:
            coverage += 1
        if any(p["id"] in truth for p in picks):
            hits += 1
        product = db.one("SELECT category FROM products WHERE id=?", (anchor,))
        baseline = catalogue.popular_in(product["category"], limit=4) if product else []
        if any(p["id"] in truth for p in baseline):
            base_hits += 1

    total = len(baskets)
    print(json.dumps({
        "baskets_evaluated": total,
        "co_purchase_hit_rate": round(hits / total, 3),
        "popularity_baseline_hit_rate": round(base_hits / total, 3),
        "coverage": round(coverage / total, 3),
        "lift": round((hits / total) / max(1e-9, base_hits / total), 2),
    }, indent=2))


if __name__ == "__main__":
    main()
