"""Filtering, sorting and stats for the browse page (pure Python, no DB access)."""
import re
from collections import Counter
from decimal import Decimal, InvalidOperation

from forms import TV_STATUSES

TYPES = ("movie", "tv", "collection")
SORTS = ("name", "date", "rating")


def _decimal(raw):
    try:
        value = Decimal((raw or "").strip())
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def _integer(raw):
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def parse_filters(args):
    f = {
        "q": (args.get("q") or "").strip(),
        "type": args.get("type") if args.get("type") in TYPES else "",
        "tag": (args.get("tag") or "").strip(),
        "format": (args.get("format") or "").strip(),
        "status": args.get("status") if args.get("status") in TV_STATUSES else "",
        "rating_min": _decimal(args.get("rating_min")),
        "rating_max": _decimal(args.get("rating_max")),
        "year_from": _integer(args.get("year_from")),
        "year_to": _integer(args.get("year_to")),
        "hide_in_collections": args.get("hide_in_collections") == "1",
        "sort": args.get("sort") if args.get("sort") in SORTS else "name",
        "dir": "desc" if args.get("dir") == "desc" else "asc",
    }
    f["active"] = any([
        f["q"], f["type"], f["tag"], f["format"], f["status"],
        f["rating_min"] is not None, f["rating_max"] is not None,
        f["year_from"] is not None, f["year_to"] is not None,
        f["hide_in_collections"],
    ])
    return f


def apply_filters(items, f):
    needle = f["q"].casefold()
    out = []
    for it in items:
        if f["type"] and it["type"] != f["type"]:
            continue
        if needle and needle not in _search_text(it["name"]):
            continue
        if f["tag"] and f["tag"] not in it["tags"]:
            continue
        if f["format"] and f["format"] not in it["formats"]:
            continue
        if f["status"] and it["status"] != f["status"]:
            continue
        rating = it["rating"]
        if f["rating_min"] is not None and (rating is None or rating < f["rating_min"]):
            continue
        if f["rating_max"] is not None and (rating is None or rating > f["rating_max"]):
            continue
        year = it["date"].year if it["date"] else None
        if f["year_from"] is not None and (year is None or year < f["year_from"]):
            continue
        if f["year_to"] is not None and (year is None or year > f["year_to"]):
            continue
        if f["hide_in_collections"] and it["collection_only"]:
            continue
        out.append(it)
    return out


def _search_text(name):
    """Lowercased title; titles filed as "Name, The" also match the way you'd type them ("the name")."""
    lower = name.casefold()
    m = re.match(r"^(.*\S),\s*(the|an|a)$", lower)
    return f"{lower} | {m.group(2)} {m.group(1)}" if m else lower


def _name_key(name):
    """Sort by the title as written, with numbers in natural order (3 before 10)."""
    return [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in re.split(r"(\d+)", name.casefold())]


def sort_items(items, f):
    reverse = f["dir"] == "desc"

    def by_name(it):
        return (_name_key(it["name"]), it["type"], it["id"])

    if f["sort"] == "name":
        return sorted(items, key=by_name, reverse=reverse)

    field = "date" if f["sort"] == "date" else "rating"
    have = [it for it in items if it[field] is not None]
    missing = sorted((it for it in items if it[field] is None), key=by_name)
    have.sort(key=lambda it: (it[field], _name_key(it["name"])), reverse=reverse)
    return have + missing  # items without a value always go last


def compute_stats(items):
    movies = [it for it in items if it["type"] == "movie"]
    shows = [it for it in items if it["type"] == "tv"]
    collections = [it for it in items if it["type"] == "collection"]

    rateable = movies + shows
    ratings = [it["rating"] for it in rateable if it["rating"] is not None]
    average = (sum(ratings) / len(ratings)).quantize(Decimal("0.01")) if ratings else None

    format_counts = Counter(fmt for it in rateable for fmt in it["formats"])

    return {
        "total": len(items),
        "movies": len(movies),
        "tv": len(shows),
        "collections": len(collections),
        "copies": sum(it["copies"] or 0 for it in movies),
        "avg_rating": average,
        "rated": len(ratings),
        "unrated": len(rateable) - len(ratings),
        "formats": sorted(format_counts.items(), key=lambda kv: (-kv[1], kv[0].casefold())),
    }
