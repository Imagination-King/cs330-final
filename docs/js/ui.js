// Everything that turns catalog items into DOM.
import { DETAIL_IMAGE_SIZE, GRID_IMAGE_SIZE, TMDB_IMAGE_BASE } from './config.js';
import { el } from './dom.js';
import { formatRanges } from './normalize.js';

export const COLUMNS = [
  ['type', 'Type'], ['date', 'Date'], ['end', 'End date'], ['rating', 'Rating'],
  ['status', 'Status'], ['eps', 'Episodes'], ['formats', 'Formats'], ['tags', 'Tags'],
  ['copies', 'Copies'], ['collection', 'Box set'], ['review', 'Review'],
];
export const DEFAULT_HIDDEN_COLUMNS = ['end', 'eps', 'status', 'review'];

const TYPE_LABEL = { movie: 'Movie', tv: 'TV show', collection: 'Box set' };

const fmtRating = (r) => (r === null ? '—' : String(Number(r.toFixed(2))));
const fmtDate = (d) => d || '—';
const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;
const capitalize = (s) => (s ? s[0].toUpperCase() + s.slice(1) : s);
const truncate = (s, n) => (s.length > n ? `${s.slice(0, n - 1)}…` : s);
const hrefFor = (key) => `#${encodeURIComponent(key)}`;

const chips = (list) => (list.length ? list.map((x) => el('span', { class: 'chip' }, x)) : '—');

// --- Covers ----------------------------------------------------------------------

function coverSrc(cover, size) {
  if (!cover) return null;
  if (cover.kind === 'url') return cover.url;
  return `${TMDB_IMAGE_BASE}${size}${cover.path.startsWith('/') ? '' : '/'}${cover.path}`;
}

function coverBox(item, size, badge) {
  const box = el('div', { class: 'cover' });
  const placeholder = () => el('span', { class: 'ph' }, item.name.slice(0, 1));
  const src = coverSrc(item.cover, size);
  if (src) {
    const img = el('img', { src, alt: '', loading: 'lazy' });
    img.addEventListener('error', () => img.replaceWith(placeholder())); // dead link -> letter tile
    box.append(img);
  } else {
    box.append(placeholder());
  }
  if (badge) box.append(badge);
  return box;
}

function badgeFor(item) {
  if (item.type === 'tv') return el('span', { class: 'badge' }, 'TV');
  if (item.type === 'collection') return el('span', { class: 'badge' }, 'Box set');
  if (item.collectionOnly) {
    return el('span', { class: 'badge badge-in', title: `Only owned in: ${item.collections.join(', ')}` }, 'In box set');
  }
  return null;
}

// --- Stats -----------------------------------------------------------------------

export function renderStats(root, s, filtered) {
  const stat = (value, label) => el('div', { class: 'stat' }, el('strong', {}, value), el('small', {}, label));
  root.replaceChildren(
    stat(s.total, filtered ? 'items (filtered)' : 'items'),
    stat(s.movies, 'movies'),
    stat(s.tv, 'TV shows'),
    stat(s.collections, 'box sets'),
    stat(s.copies, 'movie copies'),
    stat(s.avgRating === null ? '—' : fmtRating(s.avgRating), `avg rating (${s.rated} rated, ${s.unrated} not)`),
    s.formats.length
      ? el('div', { class: 'stat stat-formats' }, el('small', {}, 'by format'),
        el('div', {}, s.formats.map(([name, count]) => el('span', { class: 'chip' }, `${name} · ${count}`))))
      : null,
  );
}

// --- Results: grid and list ------------------------------------------------------

export function renderResults(root, items, view, filtered) {
  if (!items.length) {
    root.replaceChildren(el('article', {}, el('p', {},
      filtered ? 'Nothing matches those filters.' : 'Nothing here yet. Put your JSON exports in the data/ folder.')));
    return;
  }
  root.replaceChildren(view === 'list' ? listView(items) : gridView(items));
}

function gridView(items) {
  return el('div', { class: 'grid-view' }, items.map((it) =>
    el('a', { class: 'card', href: hrefFor(it.key) },
      coverBox(it, GRID_IMAGE_SIZE, badgeFor(it)),
      el('div', { class: 'meta' },
        el('strong', {}, it.name),
        el('small', {}, it.type === 'collection' ? plural(it.movieCount, 'movie') : fmtDate(it.date))))));
}

function listView(items) {
  const th = (cls, label) => el('th', { class: `col-${cls}` }, label);
  const head = el('tr', {},
    th('type', 'Type'), th('title', 'Title'), th('date', 'Date'), th('end', 'End date'),
    th('rating', 'Rating'), th('status', 'Status'), th('eps', 'Eps'), th('formats', 'Formats'),
    th('tags', 'Tags'), th('copies', 'Copies'), th('collection', 'Box set'), th('review', 'Review'));

  const rows = items.map((it) => {
    const td = (cls, ...kids) => el('td', { class: `col-${cls}` }, ...kids);
    return el('tr', {},
      td('type', TYPE_LABEL[it.type]),
      td('title',
        el('a', { href: hrefFor(it.key) }, it.name),
        it.type === 'collection' ? el('small', { class: 'muted' }, ` ${plural(it.movieCount, 'movie')}`) : null,
        it.collectionOnly ? el('span', { class: 'badge-inline' }, 'box set only') : null),
      td('date', fmtDate(it.date)),
      td('end', fmtDate(it.endDate)),
      td('rating', fmtRating(it.rating)),
      td('status', it.status || '—'),
      td('eps', it.epCount === null ? '—' : it.epCount),
      td('formats', chips(it.formats)),
      td('tags', chips(it.tags)),
      td('copies', it.copies === null ? '—' : it.copies),
      td('collection', it.collections.length ? it.collections.join(', ') : '—'),
      td('review', it.review ? truncate(it.review, 80) : '—'));
  });

  return el('div', { class: 'table-wrap' },
    el('table', { class: 'items striped' }, el('thead', {}, head), el('tbody', {}, rows)));
}

// --- Detail pop-up -----------------------------------------------------------------

const dl = (pairs) => el('dl', {}, pairs.flatMap(([k, v]) => [el('dt', {}, k), el('dd', {}, v)]));

const table = (headings, rows) => el('div', { class: 'table-wrap' },
  el('table', {}, el('thead', {}, el('tr', {}, headings.map((h) => el('th', {}, h)))),
    el('tbody', {}, rows.map((cells) => el('tr', {}, cells.map((c) => el('td', {}, c)))))));

const review = (text) => (text ? [el('h4', {}, 'Review'), el('p', { class: 'review' }, text)] : null);

const ratingText = (r) => (r === null ? '—' : `${fmtRating(r)} / 10`);

function episodeSummary(item) {
  if (item.epCount === null) return '—';
  if (item.epOwned === null || !item.volumes.length) return `${item.epCount}`;
  const base = `${item.epOwned} of ${item.epCount} owned`;
  return item.epMissing.length ? `${base} (missing ${formatRanges(item.epMissing)})` : `${base} (complete)`;
}

export function renderDetail(root, item) {
  const heading = el('h3', {}, item.name, item.type === 'collection' ? el('small', { class: 'muted' }, ' box set') : null);
  const header = el('header', {},
    el('button', { type: 'button', 'aria-label': 'Close', rel: 'prev', 'data-close': true }), heading);
  const cover = coverBox(item, DETAIL_IMAGE_SIZE, null);

  let body;
  if (item.type === 'movie') {
    body = [
      el('div', { class: 'detail-top' }, cover, dl([
        ['Released', fmtDate(item.date)], ['Rating', ratingText(item.rating)], ['Tags', chips(item.tags)],
      ])),
      review(item.review),
      el('h4', {}, `Copies (${item.copyList.length})`),
      item.copyList.length
        ? table(['Edition', 'Formats', 'Box set'], item.copyList.map((c) => [
          c.edition || '—', chips(c.formats),
          c.collectionKey ? el('a', { href: hrefFor(c.collectionKey) }, c.collectionName) : '—',
        ]))
        : el('p', {}, el('small', {}, 'No copies owned.')),
    ];
  } else if (item.type === 'tv') {
    body = [
      el('div', { class: 'detail-top' }, cover, dl([
        ['Status', item.status ? capitalize(item.status) : '—'],
        ['Aired', item.endDate ? `${fmtDate(item.date)} → ${item.endDate}` : fmtDate(item.date)],
        ['Episodes', episodeSummary(item)],
        ['Formats', chips(item.formats)],
        ['Rating', ratingText(item.rating)],
        ['Tags', chips(item.tags)],
      ])),
      review(item.review),
      item.volumes.length ? [
        el('h4', {}, `Volumes (${item.volumes.length})`),
        table(['Volume', 'Episodes', 'Details', 'Formats'], item.volumes.map((v) => [
          v.name,
          v.episodes.length ? `${formatRanges(v.episodes)} (${v.episodes.length})` : '—',
          v.details || '—', chips(v.formats),
        ])),
      ] : null,
      item.favorites.length ? [
        el('h4', {}, 'Favorite episodes'),
        table(['Season', 'Production no.', 'Title', 'Note'], item.favorites.map((f) => [f.season === null ? '—' : String(f.season), String(f.episode), f.title, f.note || '—'])),
      ] : null,
    ];
  } else {
    const rows = item.members.flatMap((m) => m.copies.map((c) => [
      el('a', { href: hrefFor(m.key) }, m.name), fmtDate(m.date), c.edition || '—', chips(c.formats),
    ]));
    body = [
      el('div', { class: 'detail-top' }, cover, dl([['Movies', item.movieCount], ['Copies', item.copies]])),
      el('h4', {}, 'Movies in this box set'),
      rows.length ? table(['Movie', 'Released', 'Edition', 'Formats'], rows)
        : el('p', {}, el('small', {}, 'No movies in this box set yet.')),
    ];
  }
  root.replaceChildren(header, ...body.flat().filter(Boolean));
}

// --- Filter dropdown options -------------------------------------------------------

export function fillOptions(select, values) {
  select.append(...values.map((v) => el('option', { value: v }, v)));
}
