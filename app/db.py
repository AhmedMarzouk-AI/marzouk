"""SQLite storage: schema, seed loading, connection handling.

One file, WAL mode, one connection per thread. The catalogue is loaded from the
committed data/seed.json, so the database itself is a build artefact and never
needs to be in git.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from pathlib import Path

from .search import normalise_document

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB = BASE_DIR / "data" / "marzouk.db"
SEED_FILE = BASE_DIR / "data" / "seed.json"
ORDERS_SEED_FILE = BASE_DIR / "data" / "orders_seed.json"

_local = threading.local()
_db_path: Path = Path(os.environ.get("MARZOUK_DB", DEFAULT_DB))

SCHEMA = """
CREATE TABLE IF NOT EXISTS categories (
    slug        TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    blurb       TEXT NOT NULL,
    hue         INTEGER NOT NULL,
    position    INTEGER NOT NULL,
    product_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS products (
    id          INTEGER PRIMARY KEY,
    sku         TEXT NOT NULL UNIQUE,
    slug        TEXT NOT NULL UNIQUE,
    title       TEXT NOT NULL,
    brand       TEXT NOT NULL,
    category    TEXT NOT NULL REFERENCES categories(slug),
    subcategory TEXT NOT NULL,
    summary     TEXT NOT NULL,
    description TEXT NOT NULL,
    bullets     TEXT NOT NULL,
    specs       TEXT NOT NULL,
    price       INTEGER NOT NULL,
    compare_at  INTEGER,
    currency    TEXT NOT NULL DEFAULT 'EGP',
    stock       INTEGER NOT NULL,
    rating      REAL NOT NULL,
    reviews     INTEGER NOT NULL,
    histogram   TEXT NOT NULL,
    samples     TEXT NOT NULL,
    tags        TEXT NOT NULL,
    badges      TEXT NOT NULL,
    created     TEXT NOT NULL,
    weight_g    INTEGER NOT NULL,
    ships_in_days INTEGER NOT NULL,
    author      TEXT,
    variant_count INTEGER NOT NULL DEFAULT 0,
    popularity  REAL NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_products_category ON products(category);
CREATE INDEX IF NOT EXISTS idx_products_brand ON products(brand);
CREATE INDEX IF NOT EXISTS idx_products_price ON products(price);
CREATE INDEX IF NOT EXISTS idx_products_rating ON products(rating);

CREATE TABLE IF NOT EXISTS variants (
    id          INTEGER PRIMARY KEY,
    product_id  INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    sku         TEXT NOT NULL UNIQUE,
    options     TEXT NOT NULL,
    label       TEXT NOT NULL,
    price       INTEGER NOT NULL,
    stock       INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_variants_product ON variants(product_id);

CREATE VIRTUAL TABLE IF NOT EXISTS products_fts USING fts5(
    title, brand, tags, body,
    tokenize = 'unicode61 remove_diacritics 2'
);

CREATE TABLE IF NOT EXISTS search_terms (
    term TEXT PRIMARY KEY,
    df   INTEGER NOT NULL
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY,
    email         TEXT NOT NULL UNIQUE,
    name          TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    is_admin      INTEGER NOT NULL DEFAULT 0,
    created       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id         TEXT PRIMARY KEY,
    user_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    cart_id    TEXT NOT NULL,
    created    TEXT NOT NULL,
    expires    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cart_items (
    cart_id    TEXT NOT NULL,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    variant_id INTEGER REFERENCES variants(id) ON DELETE CASCADE,
    qty        INTEGER NOT NULL,
    added      TEXT NOT NULL,
    PRIMARY KEY (cart_id, product_id, variant_id)
);

CREATE TABLE IF NOT EXISTS orders (
    id            INTEGER PRIMARY KEY,
    number        TEXT NOT NULL UNIQUE,
    user_id       INTEGER REFERENCES users(id) ON DELETE SET NULL,
    email         TEXT NOT NULL,
    name          TEXT NOT NULL,
    phone         TEXT NOT NULL,
    address1      TEXT NOT NULL,
    address2      TEXT NOT NULL DEFAULT '',
    city          TEXT NOT NULL,
    region        TEXT NOT NULL,
    postcode      TEXT NOT NULL DEFAULT '',
    country       TEXT NOT NULL DEFAULT 'Egypt',
    shipping_method TEXT NOT NULL,
    note          TEXT NOT NULL DEFAULT '',
    subtotal      INTEGER NOT NULL,
    shipping      INTEGER NOT NULL,
    discount      INTEGER NOT NULL DEFAULT 0,
    total         INTEGER NOT NULL,
    promo         TEXT NOT NULL DEFAULT '',
    status        TEXT NOT NULL DEFAULT 'pending',
    created       TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id);

CREATE TABLE IF NOT EXISTS order_items (
    id         INTEGER PRIMARY KEY,
    order_id   INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL,
    variant_id INTEGER,
    sku        TEXT NOT NULL,
    title      TEXT NOT NULL,
    slug       TEXT NOT NULL,
    options    TEXT NOT NULL DEFAULT '',
    unit_price INTEGER NOT NULL,
    qty        INTEGER NOT NULL,
    line_total INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items(order_id);

CREATE TABLE IF NOT EXISTS promos (
    code     TEXT PRIMARY KEY,
    kind     TEXT NOT NULL,
    value    INTEGER NOT NULL,
    min_subtotal INTEGER NOT NULL DEFAULT 0,
    active   INTEGER NOT NULL DEFAULT 1,
    note     TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS events (
    id      INTEGER PRIMARY KEY,
    ts      TEXT NOT NULL,
    kind    TEXT NOT NULL,
    detail  TEXT NOT NULL DEFAULT ''
);
"""


def db_path() -> Path:
    return _db_path


def set_db_path(path: str | Path) -> None:
    """Point the app at another database file (used by the tests)."""
    global _db_path
    _db_path = Path(path)
    if hasattr(_local, "conn"):
        _local.conn.close()
        del _local.conn


def connect() -> sqlite3.Connection:
    conn = getattr(_local, "conn", None)
    if conn is not None:
        return conn
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA temp_store=MEMORY")
    conn.execute("PRAGMA cache_size=-32000")
    conn.execute("PRAGMA mmap_size=134217728")
    conn.execute("PRAGMA foreign_keys=ON")
    _local.conn = conn
    return conn


def query(sql: str, params: tuple | list = ()) -> list[sqlite3.Row]:
    return connect().execute(sql, params).fetchall()


def one(sql: str, params: tuple | list = ()):
    return connect().execute(sql, params).fetchone()


def execute(sql: str, params: tuple | list = ()) -> sqlite3.Cursor:
    conn = connect()
    cur = conn.execute(sql, params)
    conn.commit()
    return cur


def is_seeded() -> bool:
    try:
        row = one("SELECT COUNT(*) AS n FROM products")
    except sqlite3.OperationalError:
        return False
    return bool(row and row["n"] > 0)


def init_db(force: bool = False) -> dict:
    """Create the schema and load the seed catalogue if it is missing."""
    conn = connect()
    conn.executescript(SCHEMA)
    conn.commit()
    if force:
        for table in ("order_items", "orders", "cart_items", "sessions", "users",
                      "products_fts", "search_terms", "variants", "products",
                      "categories", "promos"):
            conn.execute(f"DELETE FROM {table}")
        conn.commit()
    if not is_seeded():
        load_seed(conn)
        load_orders(conn)
    seed_promos(conn)
    seed_admin(conn)
    return stats()


def load_seed(conn: sqlite3.Connection) -> None:
    data = json.loads(SEED_FILE.read_text(encoding="utf-8"))
    products = data["products"]
    term_df: dict[str, int] = {}

    rows = []
    for position, cat in enumerate(data["categories"]):
        rows.append((cat["slug"], cat["name"], cat["blurb"], cat["hue"], position, cat["count"]))
    conn.executemany(
        "INSERT OR REPLACE INTO categories(slug,name,blurb,hue,position,product_count) VALUES (?,?,?,?,?,?)",
        rows,
    )

    product_rows = []
    variant_rows = []
    fts_rows = []
    for pid, product in enumerate(products, start=1):
        tags = " ".join(product["tags"])
        body = " ".join(product["description"] + product["bullets"] + [product["subcategory"]])
        product_rows.append((
            pid, product["sku"], product["slug"], product["title"], product["brand"],
            product["category"], product["subcategory"], product["summary"],
            json.dumps(product["description"]), json.dumps(product["bullets"]),
            json.dumps(product["specs"]), int(product["price"] * 100),
            int(product["compare_at"] * 100) if product["compare_at"] else None,
            product["currency"], product["stock"], product["rating"], product["reviews"],
            json.dumps(product["histogram"]), json.dumps(product["review_samples"]),
            json.dumps(product["tags"]), json.dumps(product["badges"]), product["created"],
            product["weight_g"], product["ships_in_days"], product.get("author"),
            len(product["variants"]),
            float(product["reviews"]) * 0.5 + product["rating"] * 10.0,
        ))
        for v in product["variants"]:
            label = " / ".join(v["option"].values())
            variant_rows.append((pid, v["sku"], json.dumps(v["option"]), label,
                                 int(v["price"] * 100), v["stock"]))
        doc_title = normalise_document(product["title"])
        doc_brand = normalise_document(product["brand"])
        doc_tags = normalise_document(tags, product["subcategory"], product["category"])
        doc_body = normalise_document(body)
        fts_rows.append((pid, doc_title, doc_brand, doc_tags, doc_body))
        for term in set((doc_title + " " + doc_brand + " " + doc_tags + " " + doc_body).split()):
            term_df[term] = term_df.get(term, 0) + 1

    conn.executemany(
        "INSERT OR REPLACE INTO products(id,sku,slug,title,brand,category,subcategory,summary,"
        "description,bullets,specs,price,compare_at,currency,stock,rating,reviews,histogram,"
        "samples,tags,badges,created,weight_g,ships_in_days,author,variant_count,popularity) "
        "VALUES (" + ",".join("?" * 27) + ")",
        product_rows,
    )
    conn.executemany(
        "INSERT OR REPLACE INTO variants(id,product_id,sku,options,label,price,stock) "
        "VALUES ((SELECT COALESCE(MAX(id),0)+1 FROM variants),?,?,?,?,?,?)",
        variant_rows,
    )
    conn.execute("DELETE FROM products_fts")
    conn.executemany(
        "INSERT INTO products_fts(rowid,title,brand,tags,body) VALUES (?,?,?,?,?)",
        fts_rows,
    )
    conn.execute("DELETE FROM search_terms")
    conn.executemany("INSERT OR REPLACE INTO search_terms(term,df) VALUES (?,?)",
                     [(t, df) for t, df in term_df.items() if len(t) > 1])
    conn.commit()


def load_orders(conn: sqlite3.Connection) -> None:
    """Seeded order history: the training data behind the recommendations."""
    if not ORDERS_SEED_FILE.exists():
        return
    if conn.execute("SELECT 1 FROM orders LIMIT 1").fetchone():
        return
    data = json.loads(ORDERS_SEED_FILE.read_text(encoding="utf-8"))
    sku_to_id = {row["sku"]: row["id"] for row in conn.execute("SELECT id, sku FROM products")}
    for order in data["orders"]:
        cur = conn.execute(
            "INSERT OR IGNORE INTO orders(number,user_id,email,name,phone,address1,address2,city,"
            "region,postcode,country,shipping_method,note,subtotal,shipping,discount,total,promo,"
            "status,created) VALUES (?,NULL,?,?,?,?,'',?,?,'','Egypt',?,'',?,?,0,?,'',?,?)",
            (order["number"], order["email"], order["name"], order["phone"], order["address1"],
             order["city"], order["region"], order["shipping_method"], order["subtotal"],
             order["shipping"], order["total"], order["status"], order["created"]),
        )
        order_id = cur.lastrowid
        for item in order["items"]:
            product_id = sku_to_id.get(item["sku"])
            if not product_id:
                continue
            conn.execute(
                "INSERT INTO order_items(order_id,product_id,variant_id,sku,title,slug,options,"
                "unit_price,qty,line_total) "
                "SELECT ?, id, NULL, sku, title, slug, '', ?, ?, ? FROM products WHERE id=?",
                (order_id, item["price"] * 100, item["qty"], item["price"] * 100 * item["qty"],
                 product_id),
            )
    conn.commit()


PROMOS = [
    ("WELCOME10", "percent", 10, 0, "10 % off a first order"),
    ("MARZOUK50", "fixed", 5000, 50000, "E£50 off orders over E£500"),
    ("FREESHIP", "shipping", 0, 0, "Free standard shipping"),
]


def seed_promos(conn: sqlite3.Connection) -> None:
    conn.executemany(
        "INSERT OR IGNORE INTO promos(code,kind,value,min_subtotal,active,note) VALUES (?,?,?,?,1,?)",
        PROMOS,
    )
    conn.commit()


def seed_admin(conn: sqlite3.Connection) -> None:
    from .security import hash_password

    if conn.execute("SELECT 1 FROM users WHERE is_admin=1").fetchone():
        return
    conn.execute(
        "INSERT OR IGNORE INTO users(email,name,password_hash,is_admin,created) VALUES (?,?,?,1,?)",
        (os.environ.get("MARZOUK_ADMIN_EMAIL", "admin@marzouk.shop"),
         "Store admin",
         hash_password(os.environ.get("MARZOUK_ADMIN_PASSWORD", "marzouk-demo-admin")),
         "2026-12-01T09:00:00+02:00"),
    )
    conn.commit()


def stats() -> dict:
    row = one(
        "SELECT (SELECT COUNT(*) FROM products) AS products,"
        "       (SELECT COUNT(*) FROM categories) AS categories,"
        "       (SELECT COUNT(*) FROM variants) AS variants,"
        "       (SELECT COUNT(*) FROM search_terms) AS terms,"
        "       (SELECT COUNT(DISTINCT brand) FROM products) AS brands"
    )
    return dict(row) if row else {}
