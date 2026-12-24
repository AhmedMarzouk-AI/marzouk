"""Rebuild `app/photo_index.json`: which licensed photo each SKU shows.

The catalogue is generated (`app/seed.py`), so the photo mapping is generated
from it the same way: every product is classified into an object type by
`app.imaging.choose_object`, and the SKU hash picks one photo from that type's
pool in `data/photos.json`. Deterministic, so the committed index always matches
what this script produces.

    python scripts/build_photo_index.py            # rewrite app/photo_index.json
    python scripts/build_photo_index.py --check     # exit 1 if it is out of date
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.imaging import choose_object  # noqa: E402

TARGET = ROOT / "app" / "photo_index.json"


def build() -> dict:
    seed = json.loads((ROOT / "data" / "seed.json").read_text(encoding="utf-8"))
    manifest = json.loads((ROOT / "data" / "photos.json").read_text(encoding="utf-8"))

    pools: dict[str, list[str]] = {}
    banners: dict[str, str] = {}
    for key, row in manifest.items():
        obj = row["object"]
        if obj.startswith("dept_"):
            banners.setdefault(obj[len("dept_"):], key)
            continue
        pools.setdefault(obj, []).append(key)
    for keys in pools.values():
        keys.sort(key=lambda k: int(k.rsplit("-", 1)[1]))

    by_sku: dict[str, str] = {}
    missing: set[str] = set()
    for product in seed["products"]:
        obj = product.get("object") or choose_object(product["title"], product.get("subcategory", ""),
                                                     product["category"])
        pool = pools.get(obj)
        if not pool:
            missing.add(obj)
            continue
        digest = hashlib.sha256(product["sku"].encode("utf-8")).digest()
        by_sku[product["sku"]] = pool[int.from_bytes(digest[:4], "big") % len(pool)]

    if missing:
        raise SystemExit(f"no photographs for these object types: {sorted(missing)}")

    return {"generated_by": "scripts/build_photo_index.py",
            "photo_count": len(manifest),
            "by_sku": by_sku,
            "banners": banners}


def render(index: dict) -> str:
    return json.dumps(index, indent=0, sort_keys=True) + "\n"


def main() -> int:
    text = render(build())
    if "--check" in sys.argv:
        current = TARGET.read_text(encoding="utf-8") if TARGET.exists() else ""
        if current != text:
            print(f"{TARGET.relative_to(ROOT)} is out of date: run python scripts/build_photo_index.py")
            return 1
        print(f"{TARGET.relative_to(ROOT)} is up to date")
        return 0
    TARGET.write_text(text, encoding="utf-8")
    print(f"wrote {TARGET.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
