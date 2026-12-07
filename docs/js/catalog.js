// Builds the combined list of movies, TV shows and box sets from the
// normalized rows. Mirrors what queries.load_catalog did against MySQL.
import { compareText, formatRanges, yearOf } from './normalize.js';

/** Key under which covers.json stores a lookup. scripts/fetch_covers.py uses the same keys. */
export function coverKey(kind, id, name, date) {
  if (id !== null && id !== undefined) return `${kind}:${id}`;
  if (kind === 'movie') return `movie:${name.toLowerCase()}|${yearOf(date) ?? ''}`;
  return `${kind}:${name.toLowerCase()}`;
}

/**
 * Cover precedence: an explicit cover (URL or file in the repo) in the JSON, then a
 * TMDB poster path in the JSON, then whatever covers.json found for this item.
 */
function resolveCover({ coverPath, posterPath }, cacheEntry) {
  if (coverPath) return { kind: 'url', url: coverPath };
  if (posterPath) return { kind: 'tmdb', path: posterPath };
  const cached = typeof cacheEntry === 'string' ? cacheEntry : cacheEntry && cacheEntry.poster_path;
  return cached ? { kind: 'tmdb', path: cached } : null;
}

const uniqueSorted = (values) => [...new Set(values)].sort(compareText);

const slug = (s) => s.toLowerCase().normalize('NFKD').replace(/[̀-ͯ]/g, '')
  .replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '') || 'item';

/**
 * What the search box matches against (listing.js compares it with the lowercased query).
 * Titles filed with the article at the end ("Accountant, The") also match the way
 * you'd type them ("the accountant").
 */
function searchText(name) {
  const lower = name.toLowerCase();
  const m = /^(.*\S),\s*(the|an|a)$/.exec(lower);
  return m ? `${lower} | ${m[2]} ${m[1]}` : lower;
}

function baseItem(type, id, name) {
  return {
    key: `${type}-${id}`, type, id, name, search: searchText(name),
    date: null, endDate: null, rating: null, review: null, cover: null,
    tags: [], formats: [], copies: null, collections: [], collectionOnly: false,
    status: null, epCount: null, movieCount: null,
    copyList: [], members: [], volumes: [], epOwned: null, epMissing: null, favorites: [],
  };
}

/**
 * movies: [{ movie, copies: [copy, ...] }]  (a movie with no copies is fine)
 * Items without an id in the JSON get one made from their title (and year), so links like
 * #movie-alien-1979 keep working when the file is re-ordered or rows are added.
 */
export function buildCatalog({ movies = [], collections = [], tv = [], tvVolumes = [], tvFavorites = [], covers = {}, notes = [] }) {
  // Movies listed inside box sets become entries with one copy each, in that box set.
  const boxEntries = collections.flatMap((b) => b.movies.map((movie) => ({
    movie,
    copies: [{ id: null, edition: b.edition, formats: b.formats, collectionId: b.id, collectionName: b.name }],
  })));
  const entries = [...movies, ...boxEntries];

  // One spelling per format / tag, whatever the capitalization in the files (first seen wins).
  const spellings = new Map();
  const canon = (kind) => (value) => {
    const k = `${kind}:${value.toLowerCase()}`;
    if (!spellings.has(k)) spellings.set(k, value);
    else if (spellings.get(k) !== value) {
      const note = `${kind === 'format' ? 'Format' : 'Tag'} "${value}" is also written "${spellings.get(k)}"; treated as the same.`;
      if (!notes.includes(note)) notes.push(note);
    }
    return spellings.get(k);
  };
  const canonFormat = canon('format');
  const canonTag = canon('tag');
  for (const e of entries) {
    e.movie.tags = uniqueSorted(e.movie.tags.map(canonTag));
    for (const c of e.copies) c.formats = uniqueSorted(c.formats.map(canonFormat));
  }
  for (const b of collections) b.formats = uniqueSorted(b.formats.map(canonFormat));
  for (const s of tv) {
    s.formats = uniqueSorted(s.formats.map(canonFormat));
    s.tags = uniqueSorted(s.tags.map(canonTag));
  }
  for (const v of tvVolumes) v.formats = uniqueSorted(v.formats.map(canonFormat));

  const used = new Set();
  const claim = (type, id) => used.add(`${type}-${id}`);
  const idFor = (type, given, name, date) => {
    if (given !== null && given !== undefined) { claim(type, given); return given; }
    const year = yearOf(date);
    const titleHasYear = year !== null && name.includes(String(year));   // "Cinderella (1950)"
    const base = slug(year !== null && !titleHasYear ? `${name} ${year}` : name);
    let candidate = base;
    for (let n = 2; used.has(`${type}-${candidate}`); n += 1) candidate = `${base}-${n}`;
    claim(type, candidate);
    return candidate;
  };

  // --- Box sets: from the box sets file, plus any a copy points at that isn't listed.
  const boxById = new Map();
  const boxByName = new Map();
  const addBox = (b) => {
    const box = { ...b, id: idFor('collection', b.id, b.name, null) };
    boxById.set(String(box.id), box);
    boxByName.set(box.name.toLowerCase(), box);
    return box;
  };
  collections.forEach(addBox);

  const resolveBox = (copy) => {
    if (copy.collectionId !== null) {
      return boxById.get(String(copy.collectionId))
        ?? addBox({ id: copy.collectionId, name: copy.collectionName ?? `Box set ${copy.collectionId}` });
    }
    if (copy.collectionName) {
      return boxByName.get(copy.collectionName.toLowerCase())
        ?? addBox({ id: null, name: copy.collectionName });
    }
    return null;
  };

  // --- Movies: merged by id, or by title + year when there's no id.
  const movieMap = new Map();
  const byName = new Map();   // lowercase title -> entries, to merge "Alien" (no year) with "Alien" (1979)
  const compatible = (a, b) => (a.id === null || b.id === null || String(a.id) === String(b.id))
    && (yearOf(a.date) === null || yearOf(b.date) === null || yearOf(a.date) === yearOf(b.date));
  for (const { movie, copies } of entries) {
    const lower = movie.name.toLowerCase();
    let entry = movie.id !== null ? movieMap.get(`id:${movie.id}`) : null;
    entry ??= (byName.get(lower) ?? []).find((e) => compatible(e.movie, movie));
    if (!entry) {
      // rawId is the id as it appears in the JSON (maybe null); covers.json is keyed by that.
      entry = { movie: { ...movie, rawId: movie.id, id: idFor('movie', movie.id, movie.name, movie.date) }, copies: [] };
      if (movie.id !== null) movieMap.set(`id:${movie.id}`, entry);
      byName.set(lower, [...(byName.get(lower) ?? []), entry]);
    } else {
      // Fill gaps from later rows, so one complete row is enough.
      for (const field of ['date', 'rating', 'review', 'tmdbId', 'coverPath', 'posterPath']) {
        if (entry.movie[field] === null) entry.movie[field] = movie[field];
      }
      entry.movie.tags = uniqueSorted([...entry.movie.tags, ...movie.tags]);
    }
    for (const copy of copies) {
      const box = resolveBox(copy);
      entry.copies.push({
        id: copy.id, edition: copy.edition, formats: copy.formats,
        collectionId: box ? box.id : null,
        collectionKey: box ? `collection-${box.id}` : null,
        collectionName: box ? box.name : null,
      });
    }
  }

  const items = [];
  const movieItemsByBox = new Map();

  for (const { movie, copies: mine } of [...byName.values()].flat()) {
    const it = baseItem('movie', movie.id, movie.name);
    Object.assign(it, {
      date: movie.date, rating: movie.rating, review: movie.review, tags: movie.tags,
      cover: resolveCover(movie, covers[coverKey('movie', movie.rawId, movie.name, movie.date)]),
      formats: uniqueSorted(mine.flatMap((c) => c.formats)),
      copies: mine.length,
      copyList: mine,
      collections: uniqueSorted(mine.filter((c) => c.collectionName).map((c) => c.collectionName)),
      collectionOnly: mine.length > 0 && mine.every((c) => c.collectionId !== null),
    });
    items.push(it);
    for (const c of mine) {
      if (c.collectionId === null) continue;
      const k = String(c.collectionId);
      if (!movieItemsByBox.has(k)) movieItemsByBox.set(k, new Map());
      const members = movieItemsByBox.get(k);
      if (!members.has(it.key)) members.set(it.key, { item: it, copies: [] });
      members.get(it.key).copies.push(c);
    }
  }

  // --- TV shows. Volumes come from the show itself and from tv_volumes.json (matched by name or id).
  const showKeys = new Map();
  for (const sh of tv) {
    showKeys.set(`name:${sh.name.toLowerCase()}`, sh);
    if (sh.id !== null) showKeys.set(`id:${sh.id}`, sh);
  }
  const extra = new Map();
  for (const v of tvVolumes) {
    const sh = v.showId !== null ? showKeys.get(`id:${v.showId}`) : (v.showName && showKeys.get(`name:${v.showName.toLowerCase()}`));
    if (!sh) {
      notes.push(`Volume "${v.name}" belongs to "${v.showName ?? v.showId ?? '?'}", which isn't in tv_shows.json; ignored.`);
      continue;
    }
    extra.set(sh, [...(extra.get(sh) ?? []), v]);
  }
  const favs = new Map();
  for (const f of tvFavorites) {
    const sh = f.showId !== null ? showKeys.get(`id:${f.showId}`) : (f.showName && showKeys.get(`name:${f.showName.toLowerCase()}`));
    if (!sh) {
      notes.push(`Favorite episode ${f.episode} belongs to "${f.showName ?? f.showId ?? '?'}", which isn't in tv_shows.json; ignored.`);
      continue;
    }
    const favorites = favs.get(sh) ?? [];
    if (favorites.some((entry) => entry.episode === f.episode)) {
      notes.push(`${sh.name}: duplicate favorite production number ${f.episode}; later entry ignored.`);
      continue;
    }
    favorites.push(f);
    favs.set(sh, favorites);
  }
  for (const s of tv) {
    const volumes = [...s.volumes, ...(extra.get(s) ?? [])];
    for (const v of volumes) {
      if (v.badEpisodes?.length) notes.push(`${s.name} / ${v.name}: couldn't read episode(s) ${v.badEpisodes.map((x) => `"${x}"`).join(', ')}.`);
    }
    // Episodes are production numbers 1..ep_count; a volume covers some of them.
    let epOwned = null;
    let epMissing = null;
    if (s.epCount) {
      const owned = new Set();
      for (const v of volumes) {
        const outside = v.episodes.filter((n) => n < 1 || n > s.epCount);
        if (outside.length) notes.push(`${s.name} / ${v.name}: episode(s) ${formatRanges(outside)} are outside 1–${s.epCount}.`);
        v.episodes.filter((n) => n >= 1 && n <= s.epCount).forEach((n) => owned.add(n));
      }
      epOwned = owned.size;
      epMissing = [];
      for (let n = 1; n <= s.epCount; n += 1) if (!owned.has(n)) epMissing.push(n);
    }
    for (const f of favs.get(s) ?? []) {
      if (s.epCount && f.episode > s.epCount) notes.push(`${s.name}: favorite episode ${f.episode} is beyond the episode count (${s.epCount}).`);
    }
    const it = baseItem('tv', idFor('tv', s.id, s.name, s.startDate), s.name);
    const volumeCover = volumes.map((v) => resolveCover(v)).find(Boolean) ?? null;
    Object.assign(it, {
      date: s.startDate, endDate: s.endDate, rating: s.rating, review: s.review,
      tags: s.tags, status: s.status, epCount: s.epCount, epOwned, epMissing,
      formats: uniqueSorted([...s.formats, ...volumes.flatMap((v) => v.formats)]),
      volumes,
      favorites: (favs.get(s) ?? []).sort((a, b) => (a.season ?? -1) - (b.season ?? -1) || a.episode - b.episode),
      cover: resolveCover(s, covers[coverKey('tv', s.id, s.name, s.startDate)]) ?? volumeCover,
    });
    items.push(it);
  }

  // --- Box sets last, since their cover can fall back to a member movie's.
  for (const box of boxById.values()) {
    const it = baseItem('collection', box.id, box.name);
    const members = [...(movieItemsByBox.get(String(box.id))?.values() ?? [])]
      .sort((a, b) => compareText(a.item.name, b.item.name));
    const copyCount = members.reduce((n, m) => n + m.copies.length, 0);
    const own = resolveCover(box, covers[coverKey('collection', box.id, box.name, null)]);
    Object.assign(it, {
      cover: own ?? members.map((m) => m.item.cover).find(Boolean) ?? null,
      formats: uniqueSorted(members.flatMap((m) => m.copies.flatMap((c) => c.formats))),
      copies: copyCount,
      movieCount: members.length,
      members: members.map((m) => ({
        key: m.item.key, name: m.item.name, date: m.item.date, copies: m.copies,
      })),
    });
    items.push(it);
  }

  return items;
}
