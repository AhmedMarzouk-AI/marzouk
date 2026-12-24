"""Search behaviour: normalisation, ranking, typo tolerance, filters."""

from app import catalogue
from app.search import edit_distance, fold, stem, tokens


def test_fold_and_stem_are_stable():
    assert fold("Ear-Buds 2.0 & Co.") == "ear buds 2 0 and co"
    assert stem("earbuds") == "earbud"
    assert stem("wireless") == "wireless"
    assert tokens("Wireless Earbuds for the gym") == ["wireless", "earbud", "gym"]


def test_edit_distance():
    assert edit_distance("cofee", "coffee") == 1
    assert edit_distance("earbuds", "earbud") == 1
    assert edit_distance("kettle", "kettle") == 0
    assert edit_distance("aaaa", "bbbbbb", cap=2) > 2


def test_plain_search_ranks_title_matches_first():
    result = catalogue.search_products("wireless earbuds")
    assert result["total"] >= 1
    assert "earbud" in result["products"][0]["title"].lower()


def test_search_is_normalised():
    a = catalogue.search_products("Ear-Buds")
    b = catalogue.search_products("earbuds")
    assert a["total"] == b["total"] and a["total"] > 0


def test_typo_is_corrected():
    result = catalogue.search_products("cofee")
    assert result["total"] > 0
    assert result["suggestion"] == "coffee"
    assert "coffee" in result["products"][0]["title"].lower()


def test_typo_in_the_middle_of_a_word():
    result = catalogue.search_products("earbudz")
    assert result["total"] > 0


def test_no_results_is_honest():
    result = catalogue.search_products("qqqzzzxxx")
    assert result["total"] == 0
    assert result["products"] == []


def test_filters_narrow_the_set():
    everything = catalogue.search_products(category="electronics")
    cheap = catalogue.search_products(category="electronics", max_price=200000)
    assert cheap["total"] <= everything["total"]
    assert all(p["price"] <= 200000 for p in cheap["products"])


def test_sorting_by_price():
    result = catalogue.search_products(category="kitchen", sort="price_asc", per_page=20)
    prices = [p["price"] for p in result["products"]]
    assert prices == sorted(prices)


def test_brand_facet_counts_are_consistent():
    result = catalogue.search_products(category="beauty")
    total_from_brands = sum(row["count"] for row in result["facets"]["brands"])
    assert total_from_brands >= result["total"]


def test_pagination_is_stable():
    first = catalogue.search_products(category="books", sort="price_asc", page=1, per_page=10)
    second = catalogue.search_products(category="books", sort="price_asc", page=2, per_page=10)
    assert first["products"][0]["id"] != second["products"][0]["id"]
    assert first["pages"] >= 2


def test_search_is_fast():
    """A demo on one vCPU still has to feel instant."""
    import time

    queries = ["earbuds", "coffee", "olive oil", "trousers", "drill", "yoga mat", "book"]
    started = time.perf_counter()
    for _ in range(5):
        for query in queries:
            catalogue.search_products(query)
    elapsed_ms = (time.perf_counter() - started) * 1000 / (5 * len(queries))
    assert elapsed_ms < 60, f"average search took {elapsed_ms:.1f} ms"
