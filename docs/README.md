# My Collection (static, read-only version)

The same collection browser as the Flask app, but with no server and no database: it's plain
HTML/JS that reads JSON files, so it can be hosted on GitHub Pages. Adding, editing and
deleting are switched off in this version. The Flask app in `../app/` is the full version; its `export_json.py` writes the JSON files this site reads.

Everything else carries over: grid/list view, column toggles, search and filters, sorting, the
stats block (follows the active filter), light/dark mode, and detail pop-ups for movies, TV shows
and box sets. Filters live in the URL and every item has its own link (for example
`#movie-a-quiet-place-2018`), so views and items can be bookmarked or shared.

## Try it locally

Browsers block `fetch` of local files, so serve the folder rather than opening `index.html`:

    python -m http.server
    # then open http://localhost:8000

(Pico CSS loads from a CDN, so you need to be online for the styling.)

## Put it on GitHub Pages

1. Put the contents of this folder at the root of a repo (or in its `docs/` folder).
2. Repo **Settings → Pages**, choose the branch and `/ (root)` or `/docs`.
3. Replace the files in `data/` with fresh exports whenever your database changes, commit, push.
   With the Flask app's database, one command does it: `python export_json.py --site ../docs` (run in `app/`). Confirm the overwrite prompt if destination files exist.

## The JSON files (in `data/`)

`js/normalize.js` is the only file that knows field names, and it accepts several variations,
so small differences in an export are fine. A missing file is treated as empty. The database exporter retains primary keys and relationship IDs. Older files without IDs still load using names; their title-based bookmarks change when IDs are introduced.

**`movie_copies.json`**: one entry per movie, with its copies inside it:

    { "id": 42, "name": "Aquaman", "rel_date": "2018-12-21", "rating": null, "review": null, "cover_image": "",
      "tags": ["Action"],
      "copies": [ { "id": 17, "movie_id": 42, "edition": null, "formats": ["DVD", "Blu-ray"], "collection_id": 3, "box_set": "Some Box Set" } ] }

- `rating`, `review`, `tags`, `id` and `tmdb_id` are optional. A movie with an empty `copies` list is still shown.
- `formats` and `tags` can be arrays of strings, arrays of `{name}`/`{label}`, or one comma-separated string.
- A copy that belongs to a box set names it with `box_set` (a name), `collection_id` / `box_set_id`, or `box_set: {id, name}`.
  The box set is created from that if it isn't in `box_sets.json`.
- Movies without an `id` are told apart by title + year, and get links built from the title. An older layout
  with one row per copy (and the movie nested in each) also loads.

**`box_sets.json`** (or `collections.json`): a box set and optionally the movies inside it. The database exporter lists all movie copies (including box-set copies) in `movie_copies.json`, linked to the box set by ID, and exports only the box set metadata here. For manually maintained files, the nested movie layout is also supported:

    [ { "name": "Alien Anthology", "formats": ["Blu-ray"], "edition": null, "cover_image": "",
        "movies": [
          "Alien",
          { "name": "Aliens", "rel_date": "1986-07-18", "tags": "Sci-Fi, Horror", "rating": null, "review": null }
        ] } ]

- Each listed movie gets one copy in the box set, in the box set's `formats` and `edition`. A movie can be a bare
  title or an object with the same fields as a movie in `movie_copies.json` (`rel_date`, `tags`, `rating`, ...).
- A movie that is also in `movie_copies.json` (same title, and the same year if both have one) is one movie with
  two copies, so a loose DVD plus a box-set Blu-ray shows both.
- `id` is optional in manually authored data; `tmdb_collection_id` is optional (see Covers). Do not also list the same physical copy in both files.

**`tv_shows.json`**: `id`, `name`, `start_date`, `end_date`, `status` (`completed` / `airing` / `on hold`), `ep_count`,
`rating`, `review`, `tags`, `cover_image`. No episode list is needed: a show has episodes 1 to `ep_count`
(production numbers).

**`tv_volumes.json`**: the physical releases, linked to a show by `show_id` (preferred), or its name (`"show"`):

    [ { "id": 15, "show_id": 8, "show": "Star Wars Rebels", "name": "Season 1", "details": null, "formats": ["DVD"],
        "episodes": ["1-15"], "cover_image": "" } ]

- `episodes` can be ranges (`["1-15"]`), single numbers (`[1, 3, 5]`), a mix (`["1-4", 7]`), or a string (`"1-4, 7"`).
- Database-backed episode lists are limited to 255 characters in comma-separated text form. The static site also accepts arrays.
- A show page lists episodes owned (for example "13 of 52 owned, missing 14-52") and each volume's episodes.
  A show's formats are the formats of its volumes. Volumes can also be nested inside a show as `"volumes": [...]`.

**`tv_favorites.json`** (optional): favorite episodes, linked to a show by `show_id` (preferred), or name:

    [ { "id": 21, "show_id": 9, "show": "Firefly", "season_num": 1,
        "episode_num": 8, "title": "Out of Gas", "note": "Great flashbacks" } ]

`season_num` may be null or a nonnegative integer (including 0 for specials). `episode_num` must be a positive, series-wide production number regardless of season. Each show can have only one favorite per production number; duplicate rows are reported in data notes and the first entry is retained. `title` is required; `note` is optional. Older `episode` and `episode_no` field names are still accepted. Favorites are displayed by season and episode. Invalid rows, production numbers beyond `ep_count`, and references to unknown shows generate data notes.

**Data notes.** Problems that don't stop the site from loading (a volume for an unknown show, episode numbers
beyond `ep_count`, unreadable episode text, "Blu-Ray" vs "Blu-ray") appear in a "Data notes" panel at the top.
Format and tag spellings that differ only in capitalization are treated as the same.

## Covers (TMDB)

`cover_image` can be a full URL, a TMDB poster path (`"/abc123.jpg"`), or a file in the repo
(`"covers/alien.jpg"`). An empty string means "no cover yet". The site never calls the TMDB API
itself, so no API key ends up in your public repo. To fill in covers:

1. Get a free key at <https://www.themoviedb.org/settings/api>.
2. On your own computer: `export TMDB_API_KEY=your_key` then `python scripts/fetch_covers.py`
   (Python only, nothing to install). A few hundred titles take a few minutes; it saves as it goes
   and can be stopped and restarted.
3. It writes poster paths to `data/covers.json`. Commit that file. The page builds image links like
   `https://image.tmdb.org/t/p/w342/<poster_path>` from it.

Re-run it after adding titles; it only looks up what's new. Details:

- **Matching** is by title and year. Titles are tidied first ("Accountant, The" becomes "The Accountant",
  "Cinderella (1950)" searches for "Cinderella" in 1950, "Blade Runner (The Final Cut)" falls back to
  "Blade Runner"), and a result is accepted only if its title is close to yours. Obscure titles (home videos,
  individual episodes, audio dramas) often have no match and show a letter tile, which beats a wrong poster.
- Each saved entry has a `matched` field showing what TMDB returned, so wrong matches are easy to spot.
  To fix one, set `"tmdb_id"` on the item in your JSON and delete its entry in `covers.json`, then re-run.
- A `cover_image` in your JSON always wins and is never looked up.
- `covers.json` is keyed by the item's `id` or, without one, by title and year. If a title's year or an
  item's id changes later, that item is looked up again. When exporting from a different database, review or clear the cache if IDs may have been reused.
- **Box sets** use the cover of a movie inside them, unless you give the box set a `cover_image`, or a
  `"tmdb_collection_id"` together with a local `id` and re-run the script.
- A dead image link falls back to a letter tile.
- `--retry-missing` retries titles that had no match last time.

TMDB's terms ask for attribution; there's a text notice in the page footer. Their guidelines also ask
for their logo next to it if you want to be thorough.

## Search and sorting

Search is case-insensitive and also finds titles filed as "Name, The" when you type them the natural way
("the accountant"). Titles sort exactly as written, with numbers in natural order (3 before 10), so
"Accountant, The" sits under A.

## Layout

| Path | Purpose |
| --- | --- |
| `index.html`, `css/style.css` | Page and styles |
| `js/main.js` | Controls, URL state, pop-up |
| `js/ui.js`, `js/dom.js` | Rendering (text is never inserted as HTML) |
| `js/listing.js` | Filtering, sorting, stats |
| `js/catalog.js`, `js/normalize.js`, `js/data.js` | Reading the JSON into one list |
| `js/config.js` | File names and image sizes |
| `scripts/fetch_covers.py` | TMDB lookup |
| `data/` | Your JSON files |
