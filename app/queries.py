"""Read queries. Everything returns plain dicts and lists."""
from collections import defaultdict

from db import query_all, query_one
from episodes import coverage, format_ranges, parse_episodes


# --- Lookup lists -------------------------------------------------------------

def all_formats():
    return query_all("SELECT id, name FROM formats ORDER BY name")


def all_tags():
    return query_all("SELECT id, label FROM tags ORDER BY label")


def all_collections():
    return query_all("SELECT id, name FROM box_sets ORDER BY name")


def all_movie_names():
    return query_all("SELECT id, name, rel_date FROM movies ORDER BY name, rel_date")


def find_movies_by_title(name):
    return query_all(
        "SELECT id, name, rel_date FROM movies WHERE LOWER(name) = LOWER(%s) ORDER BY rel_date",
        (name,),
    )


# --- The combined catalog for the browse page ---------------------------------

def _item(kind, row_id, name, **extra):
    """One row of the browse page. Every item has every key (None when n/a)."""
    item = {
        "type": kind, "id": row_id, "name": name,
        "date": None, "end_date": None, "rating": None, "review": None,
        "cover_image": None, "tags": [], "formats": [], "copies": None,
        "collections": [], "collection_only": False,
        "status": None, "ep_count": None, "movie_count": None,
        "ep_owned": None,
    }
    item.update(extra)
    return item


def load_catalog():
    """Every movie, TV show and collection as a list of uniform dicts.

    A handful of simple queries, grouped in Python. Filtering and sorting
    happen in listing.py.
    """
    movies = query_all("SELECT id, name, rel_date, rating, review, cover_image FROM movies")
    copies = query_all(
        """SELECT mc.id, mc.movie_id, mc.collection_id, c.name AS collection_name
           FROM movie_copies mc
           LEFT JOIN box_sets c ON c.id = mc.collection_id"""
    )
    copy_formats = query_all(
        "SELECT cf.copy_id, f.name FROM copy_formats cf JOIN formats f ON f.id = cf.format_id"
    )
    movie_tags = query_all(
        "SELECT mt.movie_id, t.label FROM movie_tags mt JOIN tags t ON t.id = mt.tag_id"
    )
    shows = query_all(
        """SELECT id, name, start_date, end_date, status, ep_count, rating, review, cover_image
           FROM tv_shows"""
    )
    volume_rows = query_all("SELECT id, show_id, episodes FROM tv_volumes")
    volume_formats = query_all(
        """SELECT vf.volume_id, f.name FROM volume_formats vf
           JOIN formats f ON f.id = vf.format_id"""
    )
    tv_tags = query_all(
        "SELECT tt.tv_id, t.label FROM tv_tags tt JOIN tags t ON t.id = tt.tag_id"
    )
    collections = query_all("SELECT id, name, cover_image FROM box_sets")

    formats_by_copy = defaultdict(set)
    for row in copy_formats:
        formats_by_copy[row["copy_id"]].add(row["name"])

    copies_by_movie = defaultdict(list)
    copies_by_collection = defaultdict(list)
    for cp in copies:
        cp["formats"] = formats_by_copy.get(cp["id"], set())
        copies_by_movie[cp["movie_id"]].append(cp)
        if cp["collection_id"] is not None:
            copies_by_collection[cp["collection_id"]].append(cp)

    formats_by_volume = defaultdict(set)
    for row in volume_formats:
        formats_by_volume[row["volume_id"]].add(row["name"])
    volumes_by_show = defaultdict(list)
    for v in volume_rows:
        v["episode_numbers"] = parse_episodes(v["episodes"])[0]
        volumes_by_show[v["show_id"]].append(v)

    tags_by_movie = defaultdict(list)
    for row in movie_tags:
        tags_by_movie[row["movie_id"]].append(row["label"])
    tags_by_show = defaultdict(list)
    for row in tv_tags:
        tags_by_show[row["tv_id"]].append(row["label"])

    def ci(values):
        return sorted(values, key=str.casefold)

    items = []

    for m in movies:
        mine = copies_by_movie.get(m["id"], [])
        in_collections = {cp["collection_name"] for cp in mine if cp["collection_id"] is not None}
        items.append(_item(
            "movie", m["id"], m["name"],
            date=m["rel_date"], rating=m["rating"], review=m["review"],
            cover_image=m["cover_image"],
            tags=ci(tags_by_movie.get(m["id"], [])),
            formats=ci({fmt for cp in mine for fmt in cp["formats"]}),
            copies=len(mine),
            collections=ci(in_collections),
            collection_only=bool(mine) and all(cp["collection_id"] is not None for cp in mine),
        ))

    for s in shows:
        mine = volumes_by_show.get(s["id"], [])
        owned, _ = coverage(s["ep_count"], mine)
        items.append(_item(
            "tv", s["id"], s["name"],
            date=s["start_date"], end_date=s["end_date"], rating=s["rating"],
            review=s["review"], cover_image=s["cover_image"],
            tags=ci(tags_by_show.get(s["id"], [])),
            formats=ci({fmt for v in mine for fmt in formats_by_volume.get(v["id"], ())}),
            status=s["status"], ep_count=s["ep_count"], ep_owned=owned,
        ))

    for c in collections:
        mine = copies_by_collection.get(c["id"], [])
        items.append(_item(
            "collection", c["id"], c["name"],
            cover_image=c["cover_image"],
            formats=ci({fmt for cp in mine for fmt in cp["formats"]}),
            copies=len(mine),
            movie_count=len({cp["movie_id"] for cp in mine}),
        ))

    return items


# --- Detail queries -----------------------------------------------------------

def _copies(where, params):
    """Copies (with movie, collection and formats) matching a fixed WHERE clause."""
    rows = query_all(
        f"""SELECT mc.id, mc.edition, mc.movie_id, mv.name AS movie_name,
                   mv.rel_date AS movie_date, mc.collection_id, c.name AS collection_name
            FROM movie_copies mc
            JOIN movies mv ON mv.id = mc.movie_id
            LEFT JOIN box_sets c ON c.id = mc.collection_id
            WHERE {where}
            ORDER BY mv.name, mc.id""",
        params,
    )
    formats_by_copy = defaultdict(list)
    if rows:
        placeholders = ",".join(["%s"] * len(rows))
        for row in query_all(
            f"""SELECT cf.copy_id, f.id, f.name
                FROM copy_formats cf JOIN formats f ON f.id = cf.format_id
                WHERE cf.copy_id IN ({placeholders})
                ORDER BY f.name""",
            [r["id"] for r in rows],
        ):
            formats_by_copy[row["copy_id"]].append({"id": row["id"], "name": row["name"]})
    for r in rows:
        r["formats"] = formats_by_copy.get(r["id"], [])
    return rows


def get_movie(movie_id):
    movie = query_one(
        "SELECT id, name, rel_date, rating, review, cover_image FROM movies WHERE id = %s",
        (movie_id,),
    )
    if movie is None:
        return None
    movie["tags"] = query_all(
        """SELECT t.id, t.label FROM movie_tags mt JOIN tags t ON t.id = mt.tag_id
           WHERE mt.movie_id = %s ORDER BY t.label""",
        (movie_id,),
    )
    movie["copies"] = _copies("mc.movie_id = %s", (movie_id,))
    return movie


def all_shows():
    return query_all("SELECT id, name FROM tv_shows ORDER BY name")


def _volumes(where, params):
    """Volumes (with formats and parsed episode numbers) matching a fixed WHERE clause."""
    rows = query_all(
        f"""SELECT v.id, v.show_id, v.name, v.details, v.episodes, v.cover_image, s.name AS show_name
            FROM tv_volumes v JOIN tv_shows s ON s.id = v.show_id
            WHERE {where}
            ORDER BY v.id""",
        params,
    )
    formats_by_volume = defaultdict(list)
    if rows:
        placeholders = ",".join(["%s"] * len(rows))
        for row in query_all(
            f"""SELECT vf.volume_id, f.id, f.name
                FROM volume_formats vf JOIN formats f ON f.id = vf.format_id
                WHERE vf.volume_id IN ({placeholders})
                ORDER BY f.name""",
            [r["id"] for r in rows],
        ):
            formats_by_volume[row["volume_id"]].append({"id": row["id"], "name": row["name"]})
    for r in rows:
        r["formats"] = formats_by_volume.get(r["id"], [])
        r["episode_numbers"], r["bad_episodes"] = parse_episodes(r["episodes"])
        r["episode_text"] = format_ranges(r["episode_numbers"])
    return rows


def get_volume(volume_id):
    rows = _volumes("v.id = %s", (volume_id,))
    return rows[0] if rows else None


def get_favorite(favorite_id):
    return query_one(
        """SELECT fe.id, fe.show_id, fe.season_num, fe.episode_num, fe.title, fe.note, s.name AS show_name, s.ep_count
           FROM tv_favorite_episodes fe JOIN tv_shows s ON s.id = fe.show_id
           WHERE fe.id = %s""",
        (favorite_id,),
    )


def get_tv(show_id):
    show = query_one(
        """SELECT id, name, start_date, end_date, status, ep_count, rating, review, cover_image
           FROM tv_shows WHERE id = %s""",
        (show_id,),
    )
    if show is None:
        return None
    show["tags"] = query_all(
        """SELECT t.id, t.label FROM tv_tags tt JOIN tags t ON t.id = tt.tag_id
           WHERE tt.tv_id = %s ORDER BY t.label""",
        (show_id,),
    )
    show["volumes"] = _volumes("v.show_id = %s", (show_id,))
    show["formats"] = sorted(
        {f["name"] for v in show["volumes"] for f in v["formats"]}, key=str.casefold
    )
    show["ep_owned"], show["ep_missing"] = coverage(show["ep_count"], show["volumes"])
    show["ep_missing_text"] = format_ranges(show["ep_missing"]) if show["ep_missing"] else ""
    show["favorites"] = query_all(
        """SELECT id, season_num, episode_num, title, note FROM tv_favorite_episodes
           WHERE show_id = %s ORDER BY season_num, episode_num, id""",
        (show_id,),
    )
    show["notes"] = []
    for v in show["volumes"]:
        if v["bad_episodes"]:
            show["notes"].append(
                f"{v['name']}: couldn't read episode(s) " + ", ".join(f"“{x}”" for x in v["bad_episodes"]) + "."
            )
        outside = [n for n in v["episode_numbers"] if show["ep_count"] and not 1 <= n <= show["ep_count"]]
        if outside:
            show["notes"].append(
                f"{v['name']}: episode(s) {format_ranges(outside)} are outside 1–{show['ep_count']}."
            )
    for fe in show["favorites"]:
        if show["ep_count"] and not 1 <= fe["episode_num"] <= show["ep_count"]:
            show["notes"].append(f"Favorite episode {fe['episode_num']} is outside 1–{show['ep_count']}.")
    return show


def get_collection(collection_id):
    collection = query_one(
        "SELECT id, name, cover_image FROM box_sets WHERE id = %s", (collection_id,)
    )
    if collection is None:
        return None
    collection["copies"] = _copies("mc.collection_id = %s", (collection_id,))
    movies = {}
    for cp in collection["copies"]:
        entry = movies.setdefault(cp["movie_id"], {
            "id": cp["movie_id"], "name": cp["movie_name"],
            "date": cp["movie_date"], "copies": [],
        })
        entry["copies"].append(cp)
    collection["movies"] = list(movies.values())
    return collection


def get_copy(copy_id):
    rows = _copies("mc.id = %s", (copy_id,))
    return rows[0] if rows else None
