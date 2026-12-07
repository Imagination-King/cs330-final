// Fetches the JSON files and hands them to the catalog builder.
import { buildCatalog } from './catalog.js';
import { DATA_FILES } from './config.js';
import { normalizeCollection, normalizeFavorite, normalizeMovieRow, normalizeTv, normalizeVolume, rowsOf } from './normalize.js';

async function getJSON(url, { optional = false } = {}) {
  const res = await fetch(url, { cache: 'no-cache' });
  if (res.status === 404 && optional) return null;
  if (!res.ok) throw new Error(`${url} (HTTP ${res.status})`);
  try {
    return await res.json();
  } catch (e) {
    throw new Error(`${url} isn't valid JSON (${e.message})`);
  }
}

/** The first of several possible file names that exists, as { url, json } (json null if none). */
async function getFirstJSON(urls) {
  for (const url of urls) {
    const json = await getJSON(url, { optional: true });
    if (json !== null) return { url, json };
  }
  return { url: urls[0], json: null };
}

export async function loadCatalog() {
  const [movies, boxSets, tv, volumes, favorites, covers] = await Promise.all([
    getJSON(DATA_FILES.movies, { optional: true }),
    getFirstJSON(DATA_FILES.boxSets),
    getJSON(DATA_FILES.tv, { optional: true }),
    getJSON(DATA_FILES.tvVolumes, { optional: true }),
    getJSON(DATA_FILES.tvFavorites, { optional: true }),
    getJSON(DATA_FILES.covers, { optional: true }),
  ]);

  const missing = [
    [movies, DATA_FILES.movies], [boxSets.json, boxSets.url], [tv, DATA_FILES.tv],
  ].filter(([json]) => json === null).map(([, url]) => url);
  if (missing.length) console.warn('Data file(s) not found, treated as empty:', missing.join(', '));

  const movieRows = rowsOf(movies, 'movies', 'movie_copies', 'copies');
  const entries = movieRows.map(normalizeMovieRow).filter(Boolean);
  if (entries.length < movieRows.length) {
    console.warn(`${movieRows.length - entries.length} movie row(s) skipped: no title found.`);
  }

  const notes = [];
  const favoriteRows = rowsOf(favorites, 'tv_favorites', 'favorites');
  const validFavorites = favoriteRows.map(normalizeFavorite).filter(Boolean);
  if (validFavorites.length < favoriteRows.length) {
    notes.push(`${favoriteRows.length - validFavorites.length} favorite episode row(s) skipped: missing title or invalid episode/season number.`);
  }
  const items = buildCatalog({
      movies: entries,
      collections: rowsOf(boxSets.json, 'box_sets', 'collections').map(normalizeCollection).filter(Boolean),
      tv: rowsOf(tv, 'tv_shows', 'shows').map(normalizeTv).filter(Boolean),
      tvVolumes: rowsOf(volumes, 'tv_volumes', 'volumes').map(normalizeVolume).filter(Boolean),
      tvFavorites: validFavorites,
      covers: covers && typeof covers === 'object' ? covers : {},
      notes,
    });
  return { items, missing, notes };
}
