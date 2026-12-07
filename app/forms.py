"""Form parsing and validation. Each parse_* returns (clean_values, ..., errors)."""
import datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from episodes import parse_episodes

TV_STATUSES = ("completed", "airing", "on hold")  # matches the ENUM in tv_shows


# --- Field helpers ------------------------------------------------------------------

def _text(form, key, label, errors, required=False, max_len=None):
    value = (form.get(key) or "").strip()
    if required and not value:
        errors[key] = f"{label} is required."
    elif max_len and len(value) > max_len:
        errors[key] = f"{label} must be {max_len} characters or fewer."
    return value or None


def _date(form, key, label, errors):
    raw = (form.get(key) or "").strip()
    if not raw:
        return None
    try:
        value = datetime.date.fromisoformat(raw)
    except ValueError:
        errors[key] = f"{label} must be a valid date (YYYY-MM-DD)."
        return None
    if value.year < 1000:
        errors[key] = f"{label} must be in the year 1000 or later."
        return None
    return value


def _rating(form, errors):
    raw = (form.get("rating") or "").strip()
    if not raw:
        return None
    message = "Rating must be a number between 0 and 10."
    try:
        value = Decimal(raw)
    except InvalidOperation:
        errors["rating"] = message
        return None
    if not value.is_finite() or value < 0 or value > 10:
        errors["rating"] = message
        return None
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _int(form, key, label, errors, minimum=0, maximum=1_000_000):
    raw = (form.get(key) or "").strip()
    if not raw:
        return None
    try:
        value = int(raw)
    except ValueError:
        errors[key] = f"{label} must be a whole number."
        return None
    if value < minimum or value > maximum:
        errors[key] = f"{label} must be between {minimum} and {maximum}."
        return None
    return value


def _ids(form, key, allowed):
    """Checkbox values -> list of valid ids (unknown or repeated ones are dropped)."""
    found = []
    for raw in form.getlist(key):
        try:
            value = int(raw)
        except ValueError:
            continue
        if value in allowed and value not in found:
            found.append(value)
    return found


def _choice_id(form, key, label, errors, allowed, required=False):
    raw = (form.get(key) or "").strip()
    if not raw:
        if required:
            errors[key] = f"{label} is required."
        return None
    try:
        value = int(raw)
    except ValueError:
        value = None
    if value not in allowed:
        errors[key] = f"Pick one of the listed {label.lower()} options."
        return None
    return value


# --- Parsers ------------------------------------------------------------------------

def parse_movie(form, allowed_tag_ids):
    errors = {}
    clean = {
        "name": _text(form, "name", "Title", errors, required=True, max_len=255),
        "rel_date": _date(form, "rel_date", "Release date", errors),
        "rating": _rating(form, errors),
        "review": _text(form, "review", "Review", errors, max_len=20000),
    }
    return clean, _ids(form, "tags", allowed_tag_ids), errors


def parse_tv(form, allowed_tag_ids):
    errors = {}
    clean = {
        "name": _text(form, "name", "Title", errors, required=True, max_len=255),
        "start_date": _date(form, "start_date", "Start date", errors),
        "end_date": _date(form, "end_date", "End date", errors),
        "status": (form.get("status") or "").strip(),
        "ep_count": _int(form, "ep_count", "Episode count", errors),
        "rating": _rating(form, errors),
        "review": _text(form, "review", "Review", errors, max_len=20000),
    }
    if clean["status"] not in TV_STATUSES:
        errors["status"] = "Pick a status."
    if clean["start_date"] and clean["end_date"] and clean["end_date"] < clean["start_date"]:
        errors["end_date"] = "End date can't be before the start date."
    return clean, _ids(form, "tags", allowed_tag_ids), errors


def parse_volume(form, allowed_format_ids):
    errors = {}
    clean = {
        "name": _text(form, "name", "Name", errors, required=True, max_len=255),
        "details": _text(form, "details", "Details", errors, max_len=255),
        "episodes": _text(form, "episodes", "Episodes", errors, max_len=255),
    }
    if clean["episodes"]:
        _, bad = parse_episodes(clean["episodes"])
        if bad:
            errors["episodes"] = (
                "Couldn't read: " + ", ".join(bad) + ". Use numbers and ranges like 1-15 or 1, 3, 5."
            )
    return clean, _ids(form, "formats", allowed_format_ids), errors


def parse_favorite(form):
    errors = {}
    clean = {
        "season_num": _int(form, "season_num", "Season", errors, minimum=0),
        "episode_num": _int(form, "episode_num", "Production number", errors, minimum=1),
        "title": _text(form, "title", "Title", errors, required=True, max_len=255),
        "note": _text(form, "note", "Note", errors, max_len=5000),
    }
    if clean["episode_num"] is None and "episode_num" not in errors:
        errors["episode_num"] = "Production number is required."
    return clean, errors


def parse_collection(form):
    errors = {}
    clean = {"name": _text(form, "name", "Name", errors, required=True, max_len=255)}
    return clean, errors


def parse_copy(form, allowed_movie_ids, allowed_collection_ids, allowed_format_ids):
    errors = {}
    clean = {
        "edition": _text(form, "edition", "Edition", errors, max_len=255),
        "movie_id": _choice_id(form, "movie_id", "Movie", errors, allowed_movie_ids, required=True),
        "collection_id": _choice_id(form, "collection_id", "Box set", errors, allowed_collection_ids),
    }
    return clean, _ids(form, "formats", allowed_format_ids), errors


# --- Prefill values for the edit forms ----------------------------------------------------

def _iso(value):
    return value.isoformat() if value else ""


def _plain(value):
    return format(value, "f") if value is not None else ""


def movie_values(m):
    return {
        "name": m["name"], "rel_date": _iso(m["rel_date"]),
        "rating": _plain(m["rating"]), "review": m["review"] or "",
    }


def tv_values(s):
    return {
        "name": s["name"], "start_date": _iso(s["start_date"]), "end_date": _iso(s["end_date"]),
        "status": s["status"], "ep_count": "" if s["ep_count"] is None else str(s["ep_count"]),
        "rating": _plain(s["rating"]), "review": s["review"] or "",
    }


def volume_values(v):
    return {
        "name": v["name"], "details": v["details"] or "", "episodes": v["episodes"] or "",
    }


def favorite_values(fe):
    return {
        "season_num": "" if fe["season_num"] is None else str(fe["season_num"]),
        "episode_num": str(fe["episode_num"]), "title": fe["title"] or "", "note": fe["note"] or "",
    }


def collection_values(c):
    return {"name": c["name"]}


def copy_values(cp):
    return {
        "edition": cp["edition"] or "", "movie_id": str(cp["movie_id"]),
        "collection_id": "" if cp["collection_id"] is None else str(cp["collection_id"]),
    }
