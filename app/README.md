# My Collection: movie, TV and box set tracker

A small Flask web interface for the `my_collection` MySQL database.

## Setup

1. **Database.** `schema_changes.sql` has everything the app expects on top of your original schema:
   `cover_image` on `movies`, `tv_shows` and `box_sets` (the old `collections` table, renamed), and the TV tables
   `tv_volumes` (with an `episodes` text column), `volume_formats` and `tv_favorite_episodes`. If you already ran
   the week-9 file, see the migration notes at the bottom of `schema_changes.sql` and the root README.
2. **Install the two dependencies:** `python -m pip install flask pymysql`
3. **Configure:** copy `config.example.py` to `config.py` and fill in your MySQL user/password.
4. **Run:** `python app.py`, then open <http://127.0.0.1:5000>.

Pico CSS is loaded from a CDN, so the page styling needs an internet connection.

## What it does

- **Browse** movies, TV shows and box sets together, in **grid** view (cover, title, date) or **list**
  view (every field, with a *Columns* menu to toggle each one). Your choices are remembered.
- **Filter and sort** by title, type, tag, format, TV status, rating range, release year, and a
  toggle that hides movies you only own inside a box set. The **stats block** at the top always
  reflects the current filter.
- **Detail pop-ups** (modal) for every movie, show and box set. A box set's pop-up lists its movies.
  Movies you only own inside a box set carry an "In box set" badge in the grid.
- **TV:** a show's formats come from its volumes (physical releases). Each volume lists its episodes as text
  (`1-15`, `1, 3, 5`, `1-4, 7`, production numbers); the show page works out "13 of 52 owned (missing 14–52)" from the
  show's episode count. **Favorite episodes** (optional season, required episode number and title, optional note) are entered only for episodes you want to call out. The episode number is always series-wide (a production number), regardless of the optional season. Each show can have only one favorite per production number. Season 0 can represent specials. Volume episode lists are limited to 255 characters.
  Watching history is deliberately not stored (Jellyfin tracks that).
- **Add / edit** movies, TV shows, box sets, copies, TV volumes and favorite episodes. Formats and tags are pick-lists only: the
  interface can't add to or change those tables.
- **Delete** is only available for **copies**, **box sets**, **TV volumes** and **favorite episodes**, each behind a confirmation page.
  Deleting a box set keeps its copies (they become standalone). Movies and TV shows can't be deleted
  from the interface at all.
- **Duplicate warning** when you add a movie whose title already exists (case-insensitive). You can
  still add it anyway.
- **Cover images:** upload on any add/edit form. Files go in `static/covers/`, and only the path is
  stored in the database. `cover_image` can also hold a full URL or a TMDB poster path (`/abc123.jpg`), which
  the page turns into an image link.
- **Static site export:** `python export_json.py --site ../docs` writes the JSON files for the GitHub Pages
  version (and copies uploaded covers next to it). Database IDs are retained, and existing destination files require confirmation before overwriting.

## Files

| File | Purpose |
| --- | --- |
| `app.py` | App setup, settings, error pages |
| `db.py` | MySQL connection and transaction helper |
| `queries.py` | All read queries |
| `commands.py` | All write statements |
| `listing.py` | Filtering, sorting and stats for the browse page |
| `forms.py` | Form validation |
| `covers.py` | Cover upload handling |
| `episodes.py` | Parsing/formatting episode ranges like `1-4, 7` |
| `export_json.py` | Database to JSON for the static site |
| `webutil.py` | CSRF, template filters, helpers |
| `routes_*.py` | One file per area: browse, movies, tv, tv_items (volumes, favorites), collections, copies |
| `templates/`, `static/` | Pages, CSS, JavaScript |

## Notes

- Filtering and sorting happen in Python after loading the catalog (about 7 small queries per page
  load). That keeps the code simple and is fine for personal collections of thousands of items.
- There is no login. It's meant for one person on `127.0.0.1`. Before putting it on a server, add
  authentication and run it with a real WSGI server (e.g. gunicorn) instead of `python app.py`.
- Every form has a CSRF token, since the delete actions are destructive.
