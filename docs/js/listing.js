// Filtering, sorting and stats. A direct port of listing.py (pure functions, no DOM).
import { compareText, yearOf } from './normalize.js';

export const TYPES = ['movie', 'tv', 'collection'];
export const TV_STATUSES = ['completed', 'airing', 'on hold'];
export const SORTS = ['name', 'date', 'rating'];

const num = (raw) => {
  if (raw === null || raw === undefined || String(raw).trim() === '') return null;
  const n = Number(raw);
  return Number.isFinite(n) ? n : null;
};
const int = (raw) => {
  const n = num(raw);
  return n === null ? null : Math.trunc(n);
};

/** Reads a URLSearchParams into a filter object. Unknown values are ignored. */
export function parseFilters(params) {
  const get = (k) => (params.get(k) || '').trim();
  const f = {
    q: get('q'),
    type: TYPES.includes(get('type')) ? get('type') : '',
    tag: get('tag'),
    format: get('format'),
    status: TV_STATUSES.includes(get('status')) ? get('status') : '',
    ratingMin: num(params.get('rating_min')),
    ratingMax: num(params.get('rating_max')),
    yearFrom: int(params.get('year_from')),
    yearTo: int(params.get('year_to')),
    hideInCollections: params.get('hide_in_collections') === '1',
    sort: SORTS.includes(get('sort')) ? get('sort') : 'name',
    dir: get('dir') === 'desc' ? 'desc' : 'asc',
  };
  f.active = Boolean(
    f.q || f.type || f.tag || f.format || f.status ||
    f.ratingMin !== null || f.ratingMax !== null ||
    f.yearFrom !== null || f.yearTo !== null || f.hideInCollections,
  );
  return f;
}

export function applyFilters(items, f) {
  const needle = f.q.toLowerCase();
  return items.filter((it) => {
    if (f.type && it.type !== f.type) return false;
    if (needle && !it.search.includes(needle)) return false;
    if (f.tag && !it.tags.includes(f.tag)) return false;
    if (f.format && !it.formats.includes(f.format)) return false;
    if (f.status && it.status !== f.status) return false;
    if (f.ratingMin !== null && (it.rating === null || it.rating < f.ratingMin)) return false;
    if (f.ratingMax !== null && (it.rating === null || it.rating > f.ratingMax)) return false;
    const year = yearOf(it.date);
    if (f.yearFrom !== null && (year === null || year < f.yearFrom)) return false;
    if (f.yearTo !== null && (year === null || year > f.yearTo)) return false;
    if (f.hideInCollections && it.collectionOnly) return false;
    return true;
  });
}

// Titles sort exactly as written. Your data already files articles at the end
// ("Accountant, The"), so a leading "A" or "An" counts as part of the title.
const byName = (a, b) =>
  compareText(a.name, b.name) || a.type.localeCompare(b.type) || String(a.id).localeCompare(String(b.id));

export function sortItems(items, f) {
  const sign = f.dir === 'desc' ? -1 : 1;
  if (f.sort === 'name') return [...items].sort((a, b) => sign * byName(a, b));

  const field = f.sort === 'date' ? 'date' : 'rating';
  const have = items.filter((it) => it[field] !== null);
  const missing = items.filter((it) => it[field] === null).sort(byName);
  have.sort((a, b) => {
    const x = a[field], y = b[field];
    const cmp = x < y ? -1 : x > y ? 1 : 0;
    return sign * cmp || byName(a, b);
  });
  return [...have, ...missing]; // items without a value always go last
}

export function computeStats(items) {
  const movies = items.filter((it) => it.type === 'movie');
  const shows = items.filter((it) => it.type === 'tv');
  const boxes = items.filter((it) => it.type === 'collection');

  const rateable = [...movies, ...shows];
  const ratings = rateable.map((it) => it.rating).filter((r) => r !== null);
  const avgRating = ratings.length ? ratings.reduce((a, b) => a + b, 0) / ratings.length : null;

  const counts = new Map();
  for (const it of rateable) for (const fmt of it.formats) counts.set(fmt, (counts.get(fmt) || 0) + 1);

  return {
    total: items.length,
    movies: movies.length,
    tv: shows.length,
    collections: boxes.length,
    copies: movies.reduce((n, it) => n + (it.copies || 0), 0),
    avgRating,
    rated: ratings.length,
    unrated: rateable.length - ratings.length,
    formats: [...counts.entries()].sort((a, b) => b[1] - a[1] || compareText(a[0], b[0])),
  };
}
