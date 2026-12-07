#!/usr/bin/env python3
"""Look up cover posters on TMDB and save them to data/covers.json.

Run this on your own computer whenever you add titles. The website itself never
calls the TMDB API (so no API key ends up in your public repo); it only reads the
poster paths this script saves, and loads the images from image.tmdb.org.

    export TMDB_API_KEY=...        # the "API Key" from themoviedb.org/settings/api
    # or: export TMDB_READ_TOKEN=... (the "API Read Access Token")
    python scripts/fetch_covers.py

Titles that already have a result are skipped, so re-running is cheap, and progress is
saved as it goes (Ctrl-C is safe). Unmatched titles are remembered as misses; add
--retry-missing to try them again.

Titles are cleaned up before searching ("Accountant, The" -> "The Accountant",
"Cinderella (1950)" -> "Cinderella" + year 1950). A result is only accepted if its title
is close to yours, so an obscure title is left without a cover rather than given the
wrong one. Each saved entry has a "matched" field showing what TMDB returned, so you
can check the matches.

To fix a wrong or missing match, put a "tmdb_id" (movies, TV shows) or
"tmdb_collection_id" (box sets) on the item in your JSON and delete its entry from
covers.json, or set "cover_image" on the item directly (a full URL, or a TMDB
poster path like "/abc123.jpg"). Items with a cover_image are never looked up.
Only box sets with a "tmdb_collection_id" are looked up; the site otherwise shows
the cover of a movie in the box set.

Standard library only; no installs needed.
"""
import argparse
import difflib
import json
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.themoviedb.org/3"
MIN_SIMILARITY = 0.8   # how close a result's title must be to yours (0 to 1)

# "Firefly Season 2", "The Wire: Complete Series" -> search for the series name.
SEASON_SUFFIX = re.compile(
    r"\s*[:\-–—]?\s*(?:the\s+)?(?:complete\s+(?:series|collection)|seasons?\s+\d+(?:\s*[-–&,]\s*\d+)*)\s*$",
    re.I,
)
ARTICLE_AT_END = re.compile(r"^(?P<title>.*\S),\s*(?P<article>The|An|A)$", re.I)
YEAR_AT_END = re.compile(r"\s*\((\d{4})\)\s*$")
ANY_PARENTHETICAL = re.compile(r"\s*\([^)]*\)")


# --- Reading the JSON (same field names as js/normalize.js) -------------------------------

def blank(v):
    return v is None or v == ""


def first(*vals):
    for v in vals:
        if not blank(v):
            return v
    return None


def pick(obj, *keys):
    if not isinstance(obj, dict):
        return None
    return first(*(obj.get(k) for k in keys))


def rows_of(data, *wrapper_keys):
    if isinstance(data, list):
        for x in data:
            if isinstance(x, dict) and x.get("type") == "table" and isinstance(x.get("data"), list):
                return x["data"]
        return data
    if isinstance(data, dict):
        for k in wrapper_keys:
            if isinstance(data.get(k), list):
                return data[k]
        lists = [v for v in data.values() if isinstance(v, list)]
        if len(lists) == 1:
            return lists[0]
    return []


def load_json(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        return None


def year_of(date):
    m = re.match(r"(\d{4})", str(date or ""))
    return int(m.group(1)) if m and m.group(1) != "0000" else None


def clean(v):
    return str(v).strip() if not blank(v) else None


def has_cover(*sources):
    """True if any of the dicts already sets a cover by hand (those are never looked up)."""
    keys = ("cover_image", "cover_path", "poster_path", "movie_cover_image", "movie_cover_path", "movie_poster_path")
    return any(pick(s, *keys) is not None for s in sources)


def first_existing(data_dir, *names):
    for name in names:
        data = load_json(os.path.join(data_dir, name))
        if data is not None:
            return data
    return None


def collect(data_dir):
    """The items to look up: {cover_key: {kind, name, year, tmdb_id}} (items with no cover yet).

    Keys must match coverKey() in js/catalog.js.
    """
    wanted = {}

    movie_rows = rows_of(load_json(os.path.join(data_dir, "movie_copies.json")), "movies", "movie_copies", "copies")
    for raw in movie_rows:
        if not isinstance(raw, dict):
            continue
        nested = isinstance(raw.get("copies"), list)       # a movie with its copies inside it
        m = raw if nested else (raw.get("movie") if isinstance(raw.get("movie"), dict) else {})
        name = clean(first(pick(m, "name", "title"), pick(raw, "movie_name", "movie_title", "title", "name")))
        if not name:
            continue
        mid = first(pick(m, "id"), pick(raw, "movie_id"))
        year = year_of(first(pick(m, "rel_date", "release_date"), pick(raw, "rel_date", "release_date", "movie_date")))
        key = f"movie:{mid}" if mid is not None else f"movie:{name.lower()}|{year or ''}"
        entry = wanted.setdefault(key, {"kind": "movie", "name": name, "year": year, "tmdb_id": None, "explicit": False})
        entry["explicit"] = entry["explicit"] or has_cover(m, raw)
        entry["tmdb_id"] = entry["tmdb_id"] or first(pick(m, "tmdb_id"), pick(raw, "tmdb_id", "movie_tmdb_id"))

    volume_rows = rows_of(load_json(os.path.join(data_dir, "tv_volumes.json")), "tv_volumes", "volumes")
    for raw in rows_of(load_json(os.path.join(data_dir, "tv_shows.json")), "tv_shows", "shows"):
        name = clean(pick(raw, "name", "title"))
        if not name:
            continue
        sid = pick(raw, "id", "tv_id")
        key = f"tv:{sid}" if sid is not None else f"tv:{name.lower()}"
        volumes = list(raw.get("volumes") or raw.get("tv_volumes") or [])
        volumes += [v for v in volume_rows if isinstance(v, dict)
                    and (str(pick(v, "show", "show_name") or "").lower() == name.lower()
                         or (sid is not None and pick(v, "show_id") == sid))]
        wanted[key] = {
            "kind": "tv", "name": name, "year": year_of(pick(raw, "start_date", "start")),
            "tmdb_id": pick(raw, "tmdb_id"),
            # a cover on the show itself, or on any of its volumes, means "already has one"
            "explicit": has_cover(raw) or any(has_cover(v) for v in volumes if isinstance(v, dict)),
        }

    boxes = first_existing(data_dir, "box_sets.json", "collections.json")
    for raw in rows_of(boxes, "box_sets", "collections"):
        # Movies listed inside a box set; skipped if the movie is already known (same title, compatible year).
        for item in raw.get("movies") or [] if isinstance(raw, dict) else []:
            m = {"name": item} if isinstance(item, str) else item
            if not isinstance(m, dict):
                continue
            mname = clean(pick(m, "name", "title"))
            if not mname:
                continue
            myear = year_of(pick(m, "rel_date", "release_date"))
            mid = pick(m, "id")
            twin = next((w for k, w in wanted.items() if w["kind"] == "movie" and w["name"].lower() == mname.lower()
                         and (w["year"] is None or myear is None or w["year"] == myear)), None)
            if twin:
                twin["tmdb_id"] = twin["tmdb_id"] or pick(m, "tmdb_id")
                twin["explicit"] = twin["explicit"] or has_cover(m)
                continue
            key = f"movie:{mid}" if mid is not None else f"movie:{mname.lower()}|{myear or ''}"
            wanted[key] = {"kind": "movie", "name": mname, "year": myear, "tmdb_id": pick(m, "tmdb_id"), "explicit": has_cover(m)}
        cid = pick(raw, "tmdb_collection_id")
        bid = pick(raw, "id", "box_set_id", "collection_id")
        name = clean(pick(raw, "name", "title"))
        if cid is None or bid is None or not name:
            continue
        wanted[f"collection:{bid}"] = {"kind": "collection", "name": name, "year": None, "tmdb_id": cid, "explicit": has_cover(raw)}

    return {k: v for k, v in wanted.items() if not v["explicit"]}


# --- Cleaning titles and judging matches --------------------------------------------------------

def title_variants(name, strip_seasons=False):
    """(queries, year_hint): what to search for, best guess first, and a year found in the title."""
    year_hint = None
    m = YEAR_AT_END.search(name)
    if m:
        year_hint = int(m.group(1))
        name = name[:m.start()]
    if strip_seasons:
        name = SEASON_SUFFIX.sub("", name) or name

    def article_first(s):
        a = ARTICLE_AT_END.match(s.strip())
        return f"{a.group('article')} {a.group('title')}" if a else s.strip()

    variants = [article_first(name)]
    without_parens = article_first(ANY_PARENTHETICAL.sub("", name))   # "Blade Runner (The Final Cut)"
    if without_parens and without_parens not in variants:
        variants.append(without_parens)
    return variants, year_hint


def _normalize(s):
    s = re.sub(r"[^a-z0-9]+", " ", s.lower().replace("&", " and ")).strip()
    return re.sub(r"^(the|an|a) ", "", s)


def similarity(a, b):
    return difflib.SequenceMatcher(None, _normalize(a), _normalize(b)).ratio()


def best_match(results, query, *title_keys):
    """The result with a poster whose title is closest to the query (ties go to the first,
    which TMDB lists as the most popular), or None if nothing is close enough."""
    best, best_score = None, 0.0
    for r in results or []:
        if not r.get("poster_path"):
            continue
        score = max(similarity(query, r.get(k) or "") for k in title_keys)
        if score >= MIN_SIMILARITY and score > best_score:
            best, best_score = r, score
    return best


# --- Talking to TMDB -------------------------------------------------------------------------

class Tmdb:
    def __init__(self, api_key=None, read_token=None, pause=0.05):
        self.api_key, self.read_token, self.pause = api_key, read_token, pause

    def get(self, path, **params):
        if self.api_key and not self.read_token:
            params["api_key"] = self.api_key
        req = urllib.request.Request(f"{API}{path}?{urllib.parse.urlencode(params)}")
        req.add_header("Accept", "application/json")
        if self.read_token:
            req.add_header("Authorization", f"Bearer {self.read_token}")
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=20) as resp:
                    time.sleep(self.pause)
                    return json.load(resp)
            except urllib.error.HTTPError as err:
                if err.code == 429 and attempt < 3:
                    time.sleep(int(err.headers.get("Retry-After", "2")))
                    continue
                if err.code == 404:
                    return None
                raise
        return None


def _result(poster, tmdb_id, title, year=None):
    label = f"{title} ({year})" if year else title
    return {"poster_path": poster, "tmdb_id": tmdb_id, "matched": label}


def find_movie(api, name, year, tmdb_id):
    if tmdb_id is not None:
        r = api.get(f"/movie/{tmdb_id}")
        if r and r.get("poster_path"):
            return _result(r["poster_path"], r["id"], r.get("title", name), year_of(r.get("release_date")))
        return None
    variants, hint = title_variants(name)
    year = year or hint
    for query in variants:
        for y in ([year, None] if year else [None]):   # the year in your data may be off by one
            params = {"query": query, **({"year": y} if y else {})}
            hit = best_match((api.get("/search/movie", **params) or {}).get("results"), query, "title", "original_title")
            if hit:
                return _result(hit["poster_path"], hit["id"], hit.get("title", name), year_of(hit.get("release_date")))
    return None


def find_tv(api, name, year, tmdb_id):
    if tmdb_id is not None:
        r = api.get(f"/tv/{tmdb_id}")
        if r and r.get("poster_path"):
            return _result(r["poster_path"], r["id"], r.get("name", name), year_of(r.get("first_air_date")))
        return None
    variants, hint = title_variants(name, strip_seasons=True)
    year = year or hint
    for query in variants:
        for y in ([year, None] if year else [None]):   # a later season's start year isn't the series' first air year
            params = {"query": query, **({"first_air_date_year": y} if y else {})}
            hit = best_match((api.get("/search/tv", **params) or {}).get("results"), query, "name", "original_name")
            if hit:
                return _result(hit["poster_path"], hit["id"], hit.get("name", name), year_of(hit.get("first_air_date")))
    return None


def find_collection(api, name, year, tmdb_id):
    r = api.get(f"/collection/{tmdb_id}")
    if r and r.get("poster_path"):
        return _result(r["poster_path"], r["id"], r.get("name", name))
    return None


FINDERS = {"movie": find_movie, "tv": find_tv, "collection": find_collection}


# --- Main ----------------------------------------------------------------------------------------

def save_json_atomically(path, data):
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path) or ".", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False, sort_keys=True)
        fh.write("\n")
    os.replace(tmp, path)


def run(api, data_dir, retry_missing=False, out=print, save_every=25):
    covers_path = os.path.join(data_dir, "covers.json")
    covers = load_json(covers_path) or {}
    everything = collect(data_dir)
    todo = {}
    for key, item in everything.items():
        have = covers.get(key)
        if have is not None and (have.get("poster_path") if isinstance(have, dict) else have):
            continue
        if have is not None and not retry_missing:
            continue
        todo[key] = item

    found, missed, failed = 0, [], []
    try:
        for i, (key, item) in enumerate(sorted(todo.items()), 1):
            try:
                result = FINDERS[item["kind"]](api, item["name"], item["year"], item["tmdb_id"])
            except (urllib.error.URLError, OSError) as err:
                failed.append(f"{item['name']}: {err}")
                continue  # network trouble: don't record a miss, try again next run
            if result:
                covers[key] = result
                found += 1
                out(f"[{i}/{len(todo)}] ok       {item['name']}  ->  {result['matched']}")
            else:
                covers[key] = {"poster_path": None, "matched": None}
                missed.append(item["name"])
                out(f"[{i}/{len(todo)}] no match {item['name']}")
            if i % save_every == 0:
                save_json_atomically(covers_path, covers)
    except KeyboardInterrupt:
        out("\nInterrupted. Progress so far is saved; run the script again to continue.")
    finally:
        save_json_atomically(covers_path, covers)

    out(f"\n{found} found, {len(missed)} without a match, {len(failed)} failed, "
        f"{len(todo)} looked up of {len(everything)} without covers.")
    for line in failed:
        out(f"  failed: {line}")
    return found, missed, failed


def main(argv=None):
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Fetch TMDB poster paths into data/covers.json")
    ap.add_argument("--data-dir", default=os.path.join(here, "..", "data"))
    ap.add_argument("--retry-missing", action="store_true", help="look up titles that had no match last time")
    args = ap.parse_args(argv)

    token, key = os.environ.get("TMDB_READ_TOKEN"), os.environ.get("TMDB_API_KEY")
    if not (token or key):
        sys.exit("Set TMDB_API_KEY (or TMDB_READ_TOKEN) first. Get one free at https://www.themoviedb.org/settings/api")
    run(Tmdb(api_key=key, read_token=token), args.data_dir, args.retry_missing)


if __name__ == "__main__":
    main()
