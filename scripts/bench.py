"""Measure the storefront against a running server.

    python scripts/bench.py --base http://127.0.0.1:8000 --runs 60

Reports p50/p95 per route from the server's own X-Render-Time header and from
wall clock, so the numbers in the README are reproducible rather than claimed.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
import urllib.parse
import urllib.request
from pathlib import Path


def fetch(url: str) -> tuple[float, float, int, int]:
    started = time.perf_counter()
    with urllib.request.urlopen(url, timeout=20) as response:
        body = response.read()
        render = response.headers.get("X-Render-Time", "0ms")
        status = response.status
    elapsed = (time.perf_counter() - started) * 1000
    render_ms = float(render.replace("ms", "")) if render.endswith("ms") else 0.0
    return elapsed, render_ms, status, len(body)


def summarise(values: list[float]) -> dict:
    values = sorted(values)
    def at(pct: float) -> float:
        index = min(len(values) - 1, int(round(pct * (len(values) - 1))))
        return round(values[index], 1)
    return {
        "p50": at(0.50), "p95": at(0.95), "mean": round(statistics.fmean(values), 1),
        "min": round(values[0], 1), "max": round(values[-1], 1),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--runs", type=int, default=40)
    parser.add_argument("--out", default="bench.json")
    args = parser.parse_args()

    catalogue = json.loads((Path(__file__).resolve().parent.parent / "data" / "seed.json").read_text())
    products = catalogue["products"]
    sample_slug = products[0]["slug"]
    routes = [
        ("home", "/"),
        ("department", "/c/electronics"),
        ("search (two words)", "/search?q=wireless+earbuds"),
        ("search (typo)", "/search?q=cofee"),
        ("search + filters", "/c/clothing?sort=price_asc&min_rating=4&in_stock=1"),
        ("product", f"/p/{sample_slug}"),
        ("product artwork", f"/media/product/{products[0]['sku']}.svg"),
        ("basket", "/cart"),
    ]

    results = {}
    for name, path in routes:
        url = args.base + path
        fetch(url)  # warm the connection and the template cache
        wall, render, status, size = [], [], [], []
        for _ in range(args.runs):
            w, r, s, n = fetch(url)
            wall.append(w)
            render.append(r)
            status.append(s)
            size.append(n)
        results[name] = {
            "path": path,
            "requests": args.runs,
            "status": sorted(set(status)),
            "bytes": round(statistics.fmean(size) / 1024, 1),
            "wall_ms": summarise(wall),
            "server_ms": summarise(render),
        }
        print(f"{name:<22} {results[name]['status']} "
              f"p50 {results[name]['wall_ms']['p50']:>6} ms  "
              f"p95 {results[name]['wall_ms']['p95']:>6} ms  "
              f"{results[name]['bytes']:>7} KB")

    queries = ["earbuds", "coffee", "olive oil", "trousers", "cordless drill", "yoga mat",
               "childrens book", "dog harness", "car wax", "garden pot"]
    latencies = []
    for _ in range(6):
        for query in queries:
            w, _, _, _ = fetch(args.base + "/search?q=" + urllib.parse.quote(query))
            latencies.append(w)
    results["search latency (60 requests)"] = summarise(latencies)
    print(f"search latency: p50 {results['search latency (60 requests)']['p50']} ms, "
          f"p95 {results['search latency (60 requests)']['p95']} ms")

    Path(args.out).write_text(json.dumps(results, indent=2) + "\n")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
