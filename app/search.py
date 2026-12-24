"""Search: normalisation, stemming, query building, ranking and typo tolerance.

The index is SQLite FTS5 over a normalised, lightly stemmed copy of every
product. Queries are normalised the same way, so "Ear-Buds" and "earbuds" hit
the same rows, and BM25 weights put a title match well above a body match.

Typo tolerance is deliberately simple and cheap: when a token is not in the
vocabulary, the nearest vocabulary term within one edit (two for long words) is
substituted and the search is retried. The page tells the shopper what it did.
"""

from __future__ import annotations

import re
import unicodedata

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in", "is",
    "it", "of", "on", "or", "the", "to", "with", "you", "your",
}

SYNONYMS = {
    "phone": "smartphone",
    "mobile": "smartphone",
    "laptop": "laptop",
    "notebook": "laptop",
    "tv": "television",
    "telly": "television",
    "fridge": "refrigerator",
    "earphone": "earbuds",
    "earphones": "earbuds",
    "headphone": "headphones",
    "sneaker": "sneakers",
    "trainers": "sneakers",
    "trainer": "sneakers",
    "shoe": "shoes",
    "trouser": "trousers",
    "pant": "trousers",
    "tshirt": "shirt",
    "tee": "shirt",
    "charger": "charger",
    "cable": "cable",
    "cooker": "pot",
    "pan": "pan",
    "mug": "mug",
    "cup": "mug",
    "coffee": "coffee",
    "kid": "children",
    "kids": "children",
    "toy": "toys",
    "doggo": "dog",
    "cat": "cat",
    "car": "automotive",
    "auto": "automotive",
}

def stem(token: str) -> str:
    """A small, predictable stemmer. Not linguistic, but consistent both ways."""
    if len(token) <= 3:
        return token
    if token.endswith("ies") and len(token) >= 5:
        return token[:-3] + "y"
    if token.endswith("ing") and len(token) >= 6:
        return token[:-3]
    if token.endswith("ed") and len(token) >= 5:
        return token[:-2]
    if token.endswith("es") and len(token) >= 5 and token[-3] in "sxz":
        return token[:-2]
    if token.endswith("s") and len(token) >= 4 and not token.endswith(("ss", "us", "is", "as", "os")):
        return token[:-1]
    return token


def fold(text: str) -> str:
    """Lowercase ASCII with punctuation flattened to spaces."""
    norm = unicodedata.normalize("NFKD", text)
    ascii_text = norm.encode("ascii", "ignore").decode("ascii")
    ascii_text = ascii_text.replace("&", " and ")
    out = []
    for ch in ascii_text.lower():
        out.append(ch if ch.isalnum() else " ")
    return re.sub(r"\s+", " ", "".join(out)).strip()


def tokens(text: str, keep_stopwords: bool = False) -> list[str]:
    out = []
    for raw in fold(text).split():
        if not keep_stopwords and raw in STOPWORDS:
            continue
        if len(raw) == 1 and raw not in ("x", "s", "m", "l"):
            continue
        out.append(stem(raw))
    return out


def normalise_document(*parts: str) -> str:
    """The text stored in the FTS columns."""
    return " ".join(tokens(" ".join(p for p in parts if p)))


def expand(token: str) -> list[str]:
    """The token plus any synonym of it, deduplicated."""
    out = [token]
    syn = SYNONYMS.get(token)
    if syn:
        syn_stem = stem(syn)
        if syn_stem != token:
            out.append(syn_stem)
    return out


def match_from_tokens(toks: list[str], mode: str = "and") -> str:
    """Build an FTS5 MATCH expression from already-normalised tokens."""
    if not toks:
        return ""
    groups = []
    for token in toks:
        options = expand(token)
        if len(options) == 1:
            groups.append(f'"{options[0]}"*')
        else:
            groups.append("(" + " OR ".join(f'"{o}"*' for o in options) + ")")
    joiner = " AND " if mode == "and" else " OR "
    return joiner.join(groups)


def build_match(query: str, mode: str = "and") -> tuple[str, list[str]]:
    """Turn a shopper's query into an FTS5 MATCH expression."""
    toks = tokens(query)
    return match_from_tokens(toks, mode), toks


def edit_distance(a: str, b: str, cap: int = 3) -> int:
    """Levenshtein distance, giving up early once it passes the cap."""
    if a == b:
        return 0
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(
                previous[j] + 1,
                current[j - 1] + 1,
                previous[j - 1] + (ca != cb),
            ))
        if min(current) > cap:
            return cap + 1
        previous = current
    return previous[-1]


def correct(toks: list[str], lookup) -> tuple[list[str], list[tuple[str, str]]]:
    """Swap unknown tokens for the closest known ones.

    `lookup(prefix, low, high, limit)` returns candidate (term, df) rows.
    Returns the corrected token list and the list of (from, to) changes.
    """
    out: list[str] = []
    changes: list[tuple[str, str]] = []
    for token in toks:
        if lookup(token, len(token), len(token), 1):
            out.append(token)
            continue
        cap = 1 if len(token) <= 5 else 2
        candidates = lookup(token[:2], max(2, len(token) - 2), len(token) + 2, 200)
        best: tuple[int, int, str] | None = None
        for term, df in candidates:
            distance = edit_distance(token, term, cap)
            if distance <= cap:
                score = (distance, -df, term)
                if best is None or score < best:
                    best = score
        if best is None and len(token) > 3:
            # Try dropping the first letter's constraint: typos often start the word.
            candidates = lookup(token[:1], max(2, len(token) - 2), len(token) + 2, 200)
            for term, df in candidates:
                distance = edit_distance(token, term, cap)
                if distance <= cap:
                    score = (distance, -df, term)
                    if best is None or score < best:
                        best = score
        if best is None:
            out.append(token)
        else:
            out.append(best[2])
            changes.append((token, best[2]))
    return out, changes
