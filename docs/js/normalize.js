// Turns whatever shape the JSON exports have into one predictable shape.
// This is the only file that knows about field names in your JSON, so if an
// export uses different names, this is the place to adjust.
//
// Accepted layouts (see README for the documented one):
//  - a plain array of rows, or an object wrapping one array ({"movies": [...]}),
//    or a phpMyAdmin-style export ([{type:"header"}, {type:"table", data:[...]}])
//  - movie rows with their copies nested ({"name": "...", "copies": [{...}]}),
//    or one row per copy with the movie nested ({"movie": {...}}) or flattened
//  - formats / tags as an array of strings, an array of {name}/{label}, or one
//    comma-separated string
//  - cover_image as a full URL, a TMDB poster path ("/abc123.jpg"), or a file in the repo

const isBlank = (v) => v === undefined || v === null || v === '';

/** First non-blank value among the given keys of obj, else null. */
export function pick(obj, ...keys) {
  if (!obj || typeof obj !== 'object') return null;
  for (const k of keys) if (!isBlank(obj[k])) return obj[k];
  return null;
}

const first = (...vals) => {
  for (const v of vals) if (!isBlank(v)) return v;
  return null;
};

export function rowsOf(json, ...wrapperKeys) {
  if (Array.isArray(json)) {
    const table = json.find((x) => x && x.type === 'table' && Array.isArray(x.data));
    return table ? table.data : json;
  }
  if (json && typeof json === 'object') {
    for (const k of wrapperKeys) if (Array.isArray(json[k])) return json[k];
    const arrays = Object.values(json).filter(Array.isArray);
    if (arrays.length === 1) return arrays[0];
  }
  return [];
}

const collator = new Intl.Collator(undefined, { sensitivity: 'base', numeric: true });
export const compareText = (a, b) => collator.compare(a, b);

export function toList(value) {
  if (isBlank(value)) return [];
  const parts = Array.isArray(value) ? value : String(value).split(/[,;|]/);
  const out = [];
  for (const part of parts) {
    const raw = part && typeof part === 'object' ? pick(part, 'name', 'label') : part;
    const text = isBlank(raw) ? '' : String(raw).trim();
    if (text && !out.includes(text)) out.push(text);
  }
  return out.sort(compareText);
}

/** 'YYYY-MM-DD' (or a bare year) as a string; anything else becomes null. */
export function toDate(value) {
  if (isBlank(value)) return null;
  const s = String(value).trim();
  if (/^\d{4}$/.test(s)) return s === '0000' ? null : s;
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s);
  return m && m[1] !== '0000' ? m[0] : null;
}

export function toNumber(value) {
  if (isBlank(value)) return null;
  const n = Number(value);
  return Number.isFinite(n) ? n : null;
}

export const yearOf = (date) => (date ? parseInt(date.slice(0, 4), 10) : null);

const text = (v) => (isBlank(v) ? null : String(v).trim() || null);
const id = (v) => (isBlank(v) ? null : v);
const isObject = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);

// --- Episode numbers ---------------------------------------------------------------

const MAX_RANGE = 10000;

/**
 * Production numbers from a volume's "episodes" field: ["1-15"], [1, 3, 5], "1-4, 7", 12 ...
 * Returns { numbers: sorted unique integers, bad: the pieces that couldn't be read }.
 */
export function parseEpisodes(value) {
  const numbers = new Set();
  const bad = [];
  if (isBlank(value)) return { numbers: [], bad };
  const parts = Array.isArray(value) ? value : String(value).split(',');
  for (const part of parts) {
    const s = String(part).trim();
    if (!s) continue;
    const range = /^(\d+)\s*(?:-|–|—|to)\s*(\d+)$/i.exec(s);
    if (range) {
      let from = Number(range[1]);
      let to = Number(range[2]);
      if (from > to) [from, to] = [to, from];
      if (to - from > MAX_RANGE) { bad.push(s); continue; }
      for (let n = from; n <= to; n += 1) numbers.add(n);
    } else if (/^\d+$/.test(s)) {
      numbers.add(Number(s));
    } else {
      bad.push(s);
    }
  }
  return { numbers: [...numbers].sort((a, b) => a - b), bad };
}

/** [1,2,3,4,7,9,10] -> "1–4, 7, 9–10" */
export function formatRanges(numbers) {
  const out = [];
  let i = 0;
  while (i < numbers.length) {
    let j = i;
    while (j + 1 < numbers.length && numbers[j + 1] === numbers[j] + 1) j += 1;
    out.push(j > i ? `${numbers[i]}–${numbers[j]}` : String(numbers[i]));
    i = j + 1;
  }
  return out.join(', ');
}

// --- Covers -----------------------------------------------------------------------

const TMDB_POSTER_PATH = /^\/[^/]+\.(?:jpe?g|png|webp)$/i;

/**
 * Reads a cover from any of the given objects. cover_image can hold a full URL, a TMDB
 * poster path ("/abc123.jpg"), or a path to a file in the repo; the older cover_path /
 * poster_path names still work. An empty string means "no cover".
 * Returns { coverPath: URL or repo file, posterPath: TMDB path }.
 */
function coverFrom(...sources) {
  let coverPath = null;
  let posterPath = null;
  for (const s of sources) {
    const image = text(pick(s, 'cover_image', 'movie_cover_image'));
    if (image) {
      if (TMDB_POSTER_PATH.test(image)) posterPath ??= image;
      else coverPath ??= image;
    }
    coverPath ??= text(pick(s, 'cover_path', 'movie_cover_path'));
    posterPath ??= text(pick(s, 'poster_path', 'movie_poster_path'));
  }
  return { coverPath, posterPath };
}

// --- Row normalizers ----------------------------------------------------------------

/** One copy: { id, edition, formats, collectionId, collectionName } (the box set it's in, if any). */
function copyFields(raw) {
  const boxObject = [raw.box_set, raw.collection].find(isObject);
  const boxName = [raw.box_set, raw.collection].find((v) => typeof v === 'string' && v.trim());
  return {
    id: id(pick(raw, 'id', 'copy_id')),
    edition: text(pick(raw, 'edition')),
    formats: toList(pick(raw, 'formats', 'format', 'format_names')),
    collectionId: id(first(pick(raw, 'box_set_id', 'collection_id'), pick(boxObject, 'id'))),
    collectionName: text(first(pick(raw, 'box_set_name', 'collection_name'), pick(boxObject, 'name'), boxName)),
  };
}

/** The movie's own fields. `m` holds them; `raw` is the enclosing row for flattened layouts. */
function movieFields(m, raw) {
  const name = text(first(pick(m, 'name', 'title'), pick(raw, 'movie_name', 'movie_title', 'title', 'name')));
  if (!name) return null;
  return {
    id: id(first(pick(m, 'id'), pick(raw, 'movie_id'))),
    name,
    date: toDate(first(pick(m, 'rel_date', 'release_date'), pick(raw, 'rel_date', 'release_date', 'movie_date'))),
    rating: toNumber(first(pick(m, 'rating'), pick(raw, 'rating', 'movie_rating'))),
    review: text(first(pick(m, 'review'), pick(raw, 'review', 'movie_review'))),
    tags: toList(first(pick(m, 'tags'), pick(raw, 'tags', 'movie_tags'))),
    tmdbId: id(first(pick(m, 'tmdb_id'), pick(raw, 'tmdb_id', 'movie_tmdb_id'))),
    ...coverFrom(m, raw),
  };
}

/**
 * One row of the movies file -> { movie, copies: [copy, ...] }, or null if it has no title.
 * Handles both layouts: a movie with its copies nested in it, and one row per copy.
 */
export function normalizeMovieRow(raw) {
  if (!isObject(raw)) return null;
  if (Array.isArray(raw.copies)) {
    const movie = movieFields(raw, raw);
    return movie && { movie, copies: raw.copies.filter(isObject).map(copyFields) };
  }
  const movie = movieFields(isObject(raw.movie) ? raw.movie : {}, raw);
  return movie && { movie, copies: [copyFields(raw)] };
}

/** A movie listed inside a box set: a bare title, or an object with the same fields as a movie entry. */
function boxMovie(raw) {
  if (typeof raw === 'string') return movieFields({ name: raw }, {});
  return isObject(raw) ? movieFields(raw, raw) : null;
}

/**
 * A box set. "movies" lists what's inside (titles, or movie objects with a date, tags, ...);
 * each one gets a copy in this box set, in the box set's "formats" and "edition".
 */
export function normalizeCollection(raw) {
  if (!isObject(raw)) return null;
  const name = text(pick(raw, 'name', 'title'));
  if (!name) return null;
  return {
    id: id(pick(raw, 'id', 'box_set_id', 'collection_id')),
    name,
    edition: text(pick(raw, 'edition')),
    formats: toList(pick(raw, 'formats', 'format')),
    movies: (Array.isArray(raw.movies) ? raw.movies : []).map(boxMovie).filter(Boolean),
    ...coverFrom(raw),
    tmdbCollectionId: id(pick(raw, 'tmdb_collection_id')),
  };
}

/**
 * A physical TV release: a full series, a season, or a set of episodes (tv_volumes).
 * "episodes" are production numbers. "show" is the show's name, as written in tv_shows.json.
 */
export function normalizeVolume(raw) {
  if (!isObject(raw)) return null;
  const { numbers, bad } = parseEpisodes(pick(raw, 'episodes', 'episode_numbers', 'production_numbers'));
  return {
    id: id(pick(raw, 'id', 'volume_id')),
    showName: text(pick(raw, 'show', 'show_name')),
    showId: id(pick(raw, 'show_id')),
    name: text(pick(raw, 'name', 'title')) ?? 'Volume',
    details: text(pick(raw, 'details')),
    formats: toList(pick(raw, 'formats', 'format')),
    episodes: numbers,
    badEpisodes: bad,
    ...coverFrom(raw),
  };
}

/** A favorite episode linked by show_id (preferred) or show name. */
export function normalizeFavorite(raw) {
  if (!isObject(raw)) return null;
  const episode = toNumber(pick(raw, 'episode_num', 'episode', 'episode_no', 'production_number'));
  const seasonRaw = pick(raw, 'season_num', 'season_number', 'season');
  const season = toNumber(seasonRaw);
  const title = text(pick(raw, 'title', 'episode_title', 'name'));
  if (!title || (seasonRaw !== null && (season === null || !Number.isInteger(season) || season < 0))) return null;
  if (episode === null || !Number.isInteger(episode) || episode < 1) return null;
  return {
    id: id(pick(raw, 'id', 'favorite_id')),
    showName: text(pick(raw, 'show', 'show_name')),
    showId: id(pick(raw, 'show_id')),
    season,
    episode,
    title,
    note: text(pick(raw, 'note', 'description')),
  };
}

export function normalizeTv(raw) {
  if (!isObject(raw)) return null;
  const name = text(pick(raw, 'name', 'title'));
  if (!name) return null;
  const volumes = (raw.volumes ?? raw.tv_volumes);
  return {
    id: id(pick(raw, 'id', 'tv_id')),
    name,
    startDate: toDate(pick(raw, 'start_date', 'start')),
    endDate: toDate(pick(raw, 'end_date', 'end')),
    status: text(pick(raw, 'status')),
    epCount: toNumber(pick(raw, 'ep_count', 'episodes')),
    rating: toNumber(pick(raw, 'rating')),
    review: text(pick(raw, 'review')),
    tags: toList(pick(raw, 'tags', 'tv_tags')),
    formats: toList(pick(raw, 'formats', 'format', 'format_name')),
    volumes: Array.isArray(volumes) ? volumes.map(normalizeVolume).filter(Boolean) : [],
    tmdbId: id(pick(raw, 'tmdb_id')),
    ...coverFrom(raw),
  };
}
