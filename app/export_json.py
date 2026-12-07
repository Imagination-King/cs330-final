"""Export the database to the JSON files the static GitHub Pages site reads.

    python export_json.py --site ../docs

writes ../docs/data/{movie_copies,box_sets,tv_shows,tv_volumes,tv_favorites}.json and copies
uploaded cover files from static/covers/ to ../docs/covers/ (so cover_image paths keep working
there). Existing destination files require confirmation before they are overwritten.
It never touches data/covers.json (that's written by docs/scripts/fetch_covers.py).

Database settings come from config.py / MC_* environment variables, same as the web app.
"""
import argparse
import datetime
import json
import os
import shutil
import sys
from decimal import Decimal

from app import create_app
from db import query_all
from episodes import parse_episodes


def _clean(value):
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.date().isoformat() if isinstance(value, datetime.datetime) else value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return value


def _group(rows, key, value):
    out = {}
    for r in rows:
        out.setdefault(r[key], []).append(r[value])
    return {k: sorted(v, key=str.casefold) for k, v in out.items()}


def export_data():
    """-> {filename: json-able}"""
    formats_by_copy = _group(query_all(
        "SELECT cf.copy_id AS k, f.name AS v FROM copy_formats cf JOIN formats f ON f.id = cf.format_id"), "k", "v")
    tags_by_movie = _group(query_all(
        "SELECT mt.movie_id AS k, t.label AS v FROM movie_tags mt JOIN tags t ON t.id = mt.tag_id"), "k", "v")
    tags_by_show = _group(query_all(
        "SELECT tt.tv_id AS k, t.label AS v FROM tv_tags tt JOIN tags t ON t.id = tt.tag_id"), "k", "v")
    formats_by_volume = _group(query_all(
        "SELECT vf.volume_id AS k, f.name AS v FROM volume_formats vf JOIN formats f ON f.id = vf.format_id"), "k", "v")

    boxes = query_all("SELECT id, name, cover_image FROM box_sets ORDER BY name")
    box_name = {b["id"]: b["name"] for b in boxes}
    copies_by_movie = {}
    for cp in query_all("SELECT id, movie_id, edition, collection_id FROM movie_copies ORDER BY id"):
        copies_by_movie.setdefault(cp["movie_id"], []).append({
            "id": cp["id"], "movie_id": cp["movie_id"], "collection_id": cp["collection_id"],
            "edition": cp["edition"],
            "formats": formats_by_copy.get(cp["id"], []),
            "box_set": box_name.get(cp["collection_id"]),
        })
    movies = [{
        "id": m["id"], "name": m["name"], "rel_date": _clean(m["rel_date"]), "rating": _clean(m["rating"]),
        "review": m["review"], "cover_image": m["cover_image"] or "",
        "tags": tags_by_movie.get(m["id"], []), "copies": copies_by_movie.get(m["id"], []),
    } for m in query_all(
        "SELECT id, name, rel_date, rating, review, cover_image FROM movies ORDER BY name, rel_date")]

    shows = query_all(
        """SELECT id, name, start_date, end_date, status, ep_count, rating, review, cover_image
           FROM tv_shows ORDER BY name""")
    show_name = {s["id"]: s["name"] for s in shows}
    volumes = []
    for v in query_all("SELECT id, show_id, name, details, episodes, cover_image FROM tv_volumes ORDER BY show_id, id"):
        numbers, bad = parse_episodes(v["episodes"])
        volumes.append({
            "id": v["id"], "show_id": v["show_id"], "show": show_name[v["show_id"]], "name": v["name"], "details": v["details"],
            "formats": formats_by_volume.get(v["id"], []),
            # as typed in the database; the site reads the same text format
            "episodes": [p.strip() for p in (v["episodes"] or "").split(",") if p.strip()],
            "cover_image": v["cover_image"] or "",
        })
        if bad:
            print(f"warning: {show_name[v['show_id']]} / {v['name']}: unreadable episodes {bad}", file=sys.stderr)
    favorites = [{
        "id": f["id"], "show_id": f["show_id"], "show": show_name[f["show_id"]],
        "season_num": f["season_num"], "episode_num": f["episode_num"], "title": f["title"], "note": f["note"],
    } for f in query_all(
        "SELECT id, show_id, season_num, episode_num, title, note FROM tv_favorite_episodes ORDER BY show_id, season_num, episode_num, id")]

    return {
        "movie_copies.json": movies,
        "box_sets.json": [{"id": b["id"], "name": b["name"], "cover_image": b["cover_image"] or ""} for b in boxes],
        "tv_shows.json": [{
            "id": s["id"], "name": s["name"], "start_date": _clean(s["start_date"]), "end_date": _clean(s["end_date"]),
            "status": s["status"], "ep_count": s["ep_count"], "rating": _clean(s["rating"]),
            "review": s["review"], "cover_image": s["cover_image"] or "",
            "tags": tags_by_show.get(s["id"], []),
        } for s in shows],
        "tv_volumes.json": volumes,
        "tv_favorites.json": favorites,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--site", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs"),
                    help="root of the static site (default: ../docs)")
    args = ap.parse_args(argv)

    app = create_app()
    data_dir = os.path.join(args.site, "data")
    with app.app_context():
        data = export_data()

    src = os.path.join(app.static_folder, "covers")
    dst = os.path.join(args.site, "covers")
    files = sorted(f for f in os.listdir(src) if os.path.isfile(os.path.join(src, f))) if os.path.isdir(src) else []
    overwrites = [os.path.join(data_dir, name) for name in data if os.path.lexists(os.path.join(data_dir, name))]
    overwrites += [os.path.join(dst, f) for f in files if os.path.lexists(os.path.join(dst, f))]
    if overwrites:
        print("WARNING: This export will overwrite existing static site files with data from the configured database:", file=sys.stderr)
        for path in overwrites:
            print(f"  {os.path.abspath(path)}", file=sys.stderr)
        print("Back up or commit the existing files before continuing. Even an empty database replaces existing catalog data.", file=sys.stderr)
        try:
            answer = input("Continue with export? [y/N] ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            answer = ""
        if answer not in ("y", "yes"):
            print("Export cancelled; no destination files changed.")
            return 1

    os.makedirs(data_dir, exist_ok=True)
    for name, payload in data.items():
        with open(os.path.join(data_dir, name), "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        print(f"{name}: {len(payload)} entries")

    if files:
        os.makedirs(dst, exist_ok=True)
        for f in files:
            shutil.copy2(os.path.join(src, f), os.path.join(dst, f))
        print(f"covers: {len(files)} file(s) copied to {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
