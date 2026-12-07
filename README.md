# My Collection

My Collection is a personal movie and television collection tracker developed for the CS330 final project. It uses a relational MySQL database to distinguish titles from the physical copies, box sets and television volumes in which they are owned. It records formats, tags, ratings, reviews, cover images and favorite television episodes. Watching history and play counts are left to Jellyfin.

The project provides two versions of the collection browser:

| Directory | Description |
| --- | --- |
| `app/` | Full Flask/MySQL application for browsing and maintaining the collection. |
| `docs/` | Read-only HTML, CSS and JavaScript version designed for GitHub Pages. It reads JSON rather than connecting to MySQL. |

Both versions provide grid and list views, title search, filtering, sorting, collection statistics, light/dark mode, and detail views for movies, TV shows and box sets. The Flask version additionally provides forms for adding and editing titles and physical releases, uploading covers, and deleting copies, box sets, TV volumes and favorite episodes. Movies and TV shows themselves cannot be deleted through the interface. Formats and tags are managed directly in the database.

## Option 1: Run the static website

This is the quickest way to view the collection. The included `docs/data/` files contain catalog data, so no database, Flask installation, Node.js or API key is required. The published website only requires a modern web browser.

To run it locally, install Python 3 if needed, extract or clone the project, and open a terminal in the project root:

```sh
cd docs
python -m http.server 8000
```

Open <http://localhost:8000> in a browser. Press `Ctrl+C` in the terminal to stop the server. If `python` is not recognized, try `py` on Windows or `python3` on macOS/Linux.

Do not open `index.html` directly from the file system: the browser may block the requests that load the JSON files. An internet connection is needed to load Pico CSS from its CDN and any remotely hosted cover images.

### Publish on GitHub Pages

1. Push the repository to GitHub.
2. In the repository's **Settings > Pages**, select **Deploy from a branch**.
3. Choose the branch containing the site (normally `main`), select `/docs` as the folder, and save.
4. Open the site URL provided by GitHub Pages once deployment finishes.

GitHub Pages hosts only the static version; it does not run the Python application or the MySQL database. Commit and push updated JSON files and any local cover images to publish changes. Do not publish data, reviews, or images you want to keep private.

## Option 2: Install and run the Flask application

### Requirements

- Python 3.9 or newer recommended, with `pip`.
- MySQL Server (MySQL 8.x recommended) running locally or on an accessible host.
- A MySQL account with permission to create the database and tables for initial setup. For everyday use, an account with `SELECT`, `INSERT`, `UPDATE` and `DELETE` privileges on `my_collection` is sufficient.
- MySQL Workbench or the `mysql` command-line client for executing the SQL scripts.
- A modern browser.

### 1. Create the database

For a **fresh installation**, execute the following SQL files in order from the project root. You can open and execute each script in MySQL Workbench or use the MySQL command-line client.

| Order | File | Purpose |
| --- | --- | --- |
| 1 | `week-8-schema.sql` | Creates the `my_collection` database and original tables. |
| 2 (optional) | `week-8-sample-data.sql` | Populates the original tables with demonstration movies, copies, shows, box sets, formats and tags. |
| 3 | `app/schema_changes.sql` | Renames `collections` to `box_sets`, adds cover fields, and creates the TV volume and favorite episode tables expected by the Flask application. |

The optional sample data script must run **before** `app/schema_changes.sql`: it refers to the original `collections` table and assumes fresh auto-increment IDs. It is demonstration data, not a full import of the collection in `docs/data/`. If you skip it, add your own formats and tags directly in MySQL before assigning them in the application, for example:

```sql
USE my_collection;
INSERT INTO formats (name) VALUES ('DVD'), ('Blu-ray'), ('VHS');
INSERT INTO tags (label) VALUES ('Action'), ('Drama'), ('Science Fiction');
```

For example, using the MySQL client from Command Prompt on Windows or a POSIX shell:

```sh
mysql -u root -p < week-8-schema.sql
mysql -u root -p < week-8-sample-data.sql
mysql -u root -p < app/schema_changes.sql
```

The second command is optional. In PowerShell, use MySQL Workbench or the MySQL client's `source` command instead of shell input redirection.

**Existing databases:** back up the database before changing its schema. For a fresh installation, use `app/schema_changes.sql` as shown above, or run `week-9-schema-changes.sql` followed by `week-10-schema-changes.sql` instead (not both paths). The scripts are not repeatable migrations. If you already ran week 9, the week 10 script adds `tv_volumes.episodes` (255 characters) and creates the favorites table; if either already exists, inspect the existing schema before running it.

The current `tv_favorite_episodes` schema uses `season_num` (nullable), `episode_num`, a required `title`, and an optional `note`. Existing installations using the older `episode_no` column must migrate it to `episode_num`, add `season_num`, supply titles for any existing untitled favorites, make `title` non-nullable, and ensure the unique key is `(show_id, episode_num)` after renaming the column. `CREATE TABLE IF NOT EXISTS` does not update an existing table. Do not drop the old table just to update its structure.

If you already installed a version with a 500-character `tv_volumes.episodes` or the redundant unique `(id, show_id)` key, check the existing data first:

```sql
SELECT id, episodes FROM tv_volumes WHERE CHAR_LENGTH(episodes) > 255;
SELECT show_id, episode_num, COUNT(*) AS copies
FROM tv_favorite_episodes
GROUP BY show_id, episode_num HAVING COUNT(*) > 1;
```

Shorten any long episode lists without changing their coverage, and resolve duplicate favorite production numbers manually before altering the tables. If favorites were previously numbered within each season, convert them to series-wide production numbers first. Then run the applicable changes:

```sql
ALTER TABLE tv_volumes MODIFY COLUMN episodes VARCHAR(255) NULL;
ALTER TABLE tv_favorite_episodes ADD UNIQUE KEY (show_id, episode_num);
```

Only add the unique key if it is missing (`SHOW INDEX FROM tv_favorite_episodes;`). The old redundant `(id, show_id)` index can be removed using its actual name if desired.

There is currently no script to import the collection JSON files into MySQL automatically. The sample SQL data and the static site data are independent until a database export replaces the static files.

### 2. Install Python dependencies

From the project root, enter the application directory:

```sh
cd app
python -m pip install flask pymysql
```

If PyMySQL reports that cryptography is required for the MySQL authentication method, install the authentication dependency with `python -m pip install "pymysql[rsa]"`. On Linux distributions that restrict global pip installation, use the distribution's Python packages for Flask and PyMySQL if direct pip installation is blocked.

### 3. Configure the database connection

In `app/`, copy `config.example.py` to `config.py`:

```powershell
# Windows PowerShell
Copy-Item config.example.py config.py
```

```sh
# macOS/Linux
cp config.example.py config.py
```

Edit `config.py` to match the MySQL server and credentials:

```python
DB_HOST = "localhost"
DB_PORT = 3306
DB_USER = "your_mysql_user"
DB_PASSWORD = "your_mysql_password"
DB_NAME = "my_collection"
SECRET_KEY = "replace_with_a_random_secret"
```

Generate a random secret using:

```sh
python -c "import secrets; print(secrets.token_hex(32))"
```

The secret protects Flask sessions and form tokens. Keep `config.py` private (it is already excluded by `.gitignore`). The settings may alternatively be supplied through the `MC_DB_HOST`, `MC_DB_PORT`, `MC_DB_USER`, `MC_DB_PASSWORD`, `MC_DB_NAME` and `MC_SECRET_KEY` environment variables, which override the corresponding file settings.

### 4. Start the application

Ensure MySQL is running, then execute from `app/`:

```sh
python app.py
```

Open <http://127.0.0.1:5000>. Use the **Add** menu to create a movie, TV show, box set or movie copy. A movie's detail page lets you add copies; a show's detail page lets you add physical volumes and favorite episodes. Stop the server with `Ctrl+C`.

The development server is configured to listen only on the local machine and runs in debug mode. The application has CSRF protection but no user authentication. Do not expose it publicly as-is; add authentication, disable debug mode, and use a production WSGI server before self-hosting.

### Database organization

- `movies` and `tv_shows` store information about titles, independently of the copies owned.
- `movie_copies` stores each physical movie copy, its edition and optional membership in a `box_sets` record.
- `tv_volumes` stores physical television releases, such as an individual season or complete series. Episodes are represented by production numbers in a comma-separated list or range (up to 255 characters) (for example, `1-4, 7`). The application calculates episode ownership from the union of a show's volumes and its total episode count.
- `formats` and `tags` are lookup tables, linked through `copy_formats`, `volume_formats`, `movie_tags` and `tv_tags`.
- `tv_favorite_episodes` stores selected episode numbers, optional season numbers, required titles and optional notes rather than an exhaustive episode catalog. Episode numbers are series-wide production numbers regardless of season; `(show_id, episode_num)` must be unique. Season 0 can represent specials. Volume coverage uses the same production numbering.

Uploaded covers are saved in `app/static/covers/`, with their relative paths stored in the database. Back up this directory alongside the database if you use uploaded images.

## Export the database to the static site

After making changes in the Flask app, run the following from `app/` (using the same Python interpreter and database configuration):

```sh
python export_json.py --site ../docs
```

This writes or replaces `movie_copies.json`, `box_sets.json`, `tv_shows.json`, `tv_volumes.json` and `tv_favorites.json` in `docs/data/`, and copies any uploaded covers to `docs/covers/`. It leaves `covers.json` untouched. Back up or commit the existing static data before exporting: the export replaces the catalog with the contents of the configured database, even if it contains only sample data or is empty. It is a one-way export, not automatic synchronization or a database backup.

If any destination catalog or uploaded cover file already exists, the exporter lists the affected paths and asks `Continue with export? [y/N]`. Type `y` or `yes` to proceed; any other response, including Enter, cancels before destination files are written. A new destination with no conflicting files needs no confirmation.

The exporter preserves database IDs for movies, physical copies, box sets, TV shows, volumes and favorite episodes, plus the relevant foreign keys. Formats and tags remain display-name lists. The static catalog uses IDs to distinguish titles and link related records. The first ID-based export changes older title-based bookmarks and cover-cache keys. If using TMDB, rerun the cover lookup after that export; when switching to a different database or reusing IDs, clear or review `covers.json` first to avoid incorrect matches.

### Optional: Fetch cover images from TMDB

The static site supports uploaded/local cover paths, image URLs and TMDB poster paths. It can also use `docs/data/covers.json` as a lookup cache. The Flask application does not automatically consume this cache.

To populate the cache, obtain an API key or read access token from <https://www.themoviedb.org/settings/api>. From `docs/`, run:

```powershell
# Windows PowerShell
$env:TMDB_API_KEY = "your_api_key"
python scripts/fetch_covers.py
```

```sh
# macOS/Linux
export TMDB_API_KEY="your_api_key"
python scripts/fetch_covers.py
```

Alternatively, set `TMDB_READ_TOKEN` to the API read access token. The script uses only Python's standard library, saves progress in `data/covers.json`, skips previously processed titles, and accepts `--retry-missing` to retry unmatched titles. Inspect the matches before publishing. For box set lookups, supply both a local `id` and `tmdb_collection_id` in the JSON. The static site itself never needs the API credentials; do not commit them.

After exporting data and optionally fetching covers, test the static site locally, then commit and push the updated files for GitHub Pages.

## Project structure

| Path | Purpose |
| --- | --- |
| `week-8-schema.sql` | Original database schema. |
| `week-8-sample-queries.sql` | Example SQL queries for the database. |
| `week-9-schema-changes.sql`, `week-10-schema-changes.sql` | Sequential alternative to the consolidated application schema. |
| `week-8-sample-data.sql` | Optional demonstration SQL data (not the static collection). |
| `app/app.py`, `app/config.example.py` | Flask entry point and configuration template. |
| `app/schema_changes.sql` | Schema changes required by the current Flask application. |
| `app/db.py`, `app/queries.py`, `app/commands.py` | MySQL connections, transactions, read queries and write commands. |
| `app/routes_*.py`, `app/forms.py` | Request handling and form validation. |
| `app/listing.py`, `app/episodes.py`, `app/covers.py` | Filtering/statistics, episode parsing and cover uploads. |
| `app/templates/`, `app/static/` | Flask templates, JavaScript and CSS. |
| `app/export_json.py` | Exports database contents to the static site. |
| `docs/index.html`, `docs/css/`, `docs/js/` | Static website and client-side catalog logic. |
| `docs/data/` | JSON files consumed by the static website. |
| `docs/scripts/fetch_covers.py` | Optional TMDB cover lookup script. |

See [app/README.md](app/README.md) for additional details about the Flask implementation and [docs/README.md](docs/README.md) for the static JSON formats and cover lookup behavior. Use the installation and export order in this root README for the current project layout.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| `ModuleNotFoundError` for Flask or PyMySQL | Install dependencies using the same Python interpreter used to run the app. |
| MySQL connection refused or access denied | Ensure MySQL is running, and check the host, port, username, password and permissions. |
| Unknown MySQL table or column | Compare the installed schema with `week-8-schema.sql` and `app/schema_changes.sql`. |
| Empty format/tag choices | Populate the `formats` and `tags` lookup tables. |
| Static catalog is empty or fails to load | Serve `docs/` over HTTP, check the files in `docs/data/`, and look for JSON or network errors in the browser console. |
| Covers appear as placeholders | Check image paths, internet connectivity, and whether a matching entry exists in `covers.json`. |
