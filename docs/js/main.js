// Page controller: loads the data, wires the controls, re-renders on change.
import { loadCatalog } from './data.js';
import { applyFilters, computeStats, parseFilters, sortItems } from './listing.js';
import { compareText } from './normalize.js';
import { COLUMNS, DEFAULT_HIDDEN_COLUMNS, fillOptions, renderDetail, renderResults, renderStats } from './ui.js';
import { el } from './dom.js';

const $ = (id) => document.getElementById(id);
const html = document.documentElement;
const form = $('filters');

const FIELDS = ['q', 'type', 'tag', 'format', 'status', 'rating_min', 'rating_max', 'year_from', 'year_to', 'sort', 'dir'];
const DEFAULTS = { sort: 'name', dir: 'asc' };

let items = [];
let byKey = new Map();
let view = 'grid';

const store = {
  get(key) { try { return localStorage.getItem(key); } catch { return null; } },
  set(key, value) { try { localStorage.setItem(key, value); } catch { /* private mode etc. */ } },
};

// --- Form <-> URL ---------------------------------------------------------------------

function fillForm(params) {
  for (const name of FIELDS) form.elements[name].value = params.get(name) ?? DEFAULTS[name] ?? '';
  form.elements.hide_in_collections.checked = params.get('hide_in_collections') === '1';
}

function currentParams() {
  const p = new URLSearchParams();
  for (const name of FIELDS) {
    const value = form.elements[name].value.trim();
    if (value && value !== DEFAULTS[name]) p.set(name, value);
  }
  if (form.elements.hide_in_collections.checked) p.set('hide_in_collections', '1');
  if (view !== 'grid') p.set('view', view);
  return p;
}

function render() {
  const params = currentParams();
  const qs = params.toString();
  history.replaceState(null, '', `${location.pathname}${qs ? `?${qs}` : ''}${location.hash}`);

  const f = parseFilters(params);
  const shown = sortItems(applyFilters(items, f), f);
  renderStats($('stats'), computeStats(shown), f.active);
  renderResults($('results'), shown, view, f.active);

  $('clear-filters').hidden = !f.active;
  $('columns-menu').hidden = view !== 'list';
  for (const btn of document.querySelectorAll('[data-view]')) {
    const on = btn.dataset.view === view;
    btn.classList.toggle('secondary', !on);
    btn.classList.toggle('outline', !on);
    btn.setAttribute('aria-pressed', String(on));
  }
}

// --- Controls ----------------------------------------------------------------------------

function wireFilters() {
  form.addEventListener('submit', (e) => e.preventDefault());
  let timer;
  form.elements.q.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(render, 150); });
  form.addEventListener('change', render);
  $('clear-filters').addEventListener('click', () => {
    fillForm(new URLSearchParams());
    render();
  });
  for (const btn of document.querySelectorAll('[data-view]')) {
    btn.addEventListener('click', () => {
      view = btn.dataset.view;
      store.set('view', view);
      render();
    });
  }
}

function wireColumns() {
  const menu = $('columns-list');
  menu.replaceChildren(...COLUMNS.map(([key, label]) => {
    const box = el('input', { type: 'checkbox', 'data-col': key });
    box.checked = !html.classList.contains(`hide-${key}`);
    box.addEventListener('change', () => {
      html.classList.toggle(`hide-${key}`, !box.checked);
      const hidden = COLUMNS.map(([k]) => k).filter((k) => html.classList.contains(`hide-${k}`));
      store.set('hiddenCols', JSON.stringify(hidden));
    });
    return el('li', {}, el('label', {}, box, ` ${label}`));
  }));
}

function wireTheme() {
  $('theme-toggle').addEventListener('click', () => {
    const current = html.getAttribute('data-theme')
      || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
    const next = current === 'dark' ? 'light' : 'dark';
    html.setAttribute('data-theme', next);
    store.set('theme', next);
  });
}

// --- Detail pop-up, driven by the URL hash so every item has a shareable link ------------

const dialog = $('detail-modal');

function syncDialog() {
  let key = '';
  try { key = decodeURIComponent(location.hash.slice(1)); } catch { /* malformed hash */ }
  const item = byKey.get(key);
  if (!item) {
    if (dialog.open) dialog.close();
    return;
  }
  renderDetail($('detail-body'), item);
  $('detail-body').scrollTop = 0;
  if (!dialog.open) dialog.showModal();
}

function wireDialog() {
  window.addEventListener('hashchange', syncDialog);
  dialog.addEventListener('close', () => {
    if (location.hash) history.replaceState(null, '', location.pathname + location.search);
  });
  dialog.addEventListener('click', (e) => {
    if (e.target === dialog || e.target.closest('[data-close]')) dialog.close();
  });
}

// --- Start ----------------------------------------------------------------------------------

async function init() {
  wireTheme();
  wireDialog();

  let result;
  try {
    result = await loadCatalog();
  } catch (err) {
    const box = $('load-error');
    box.hidden = false;
    box.replaceChildren(
      el('strong', {}, "Couldn't load the data. "), `${err.message}. `,
      "If you opened index.html straight from disk, serve the folder instead (for example ",
      el('code', {}, 'python -m http.server'), ' in this folder) and open the address it prints.');
    return;
  }

  items = result.items;
  const notesBox = $('data-notes');
  if (result.notes?.length) {
    notesBox.hidden = false;
    notesBox.querySelector('summary').textContent = `Data notes (${result.notes.length})`;
    notesBox.querySelector('ul').replaceChildren(...result.notes.map((n) => el('li', {}, n)));
  }
  byKey = new Map(items.map((it) => [it.key, it]));

  // Dropdown options come from the data itself, so they can't offer something that doesn't exist.
  fillOptions(form.elements.tag, [...new Set(items.flatMap((it) => it.tags))].sort(compareText));
  fillOptions(form.elements.format, [...new Set(items.flatMap((it) => it.formats))].sort(compareText));

  const params = new URLSearchParams(location.search);
  const saved = store.get('view');
  if (['grid', 'list'].includes(params.get('view'))) {
    view = params.get('view');
    store.set('view', view);   // a link with ?view=list also becomes the remembered view
  } else {
    view = saved === 'list' ? 'list' : 'grid';
  }
  fillForm(params);
  form.querySelector('details').open = parseFilters(params).active;

  wireFilters();
  wireColumns();
  render();
  syncDialog();
}

init();
