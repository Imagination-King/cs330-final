// Where the data lives and how covers are built. Edit here, nowhere else.

export const DATA_FILES = {
  movies: 'data/movie_copies.json',
  // The first of these that exists is used (the table was renamed collections -> box_sets).
  boxSets: ['data/box_sets.json', 'data/collections.json'],
  tv: 'data/tv_shows.json',
  tvVolumes: 'data/tv_volumes.json', // optional; volumes can also be nested in each show
  tvFavorites: 'data/tv_favorites.json', // optional: favorite episodes
  covers: 'data/covers.json', // optional; written by scripts/fetch_covers.py
};

// TMDB serves poster images from this host. No API key is needed to *display* them.
export const TMDB_IMAGE_BASE = 'https://image.tmdb.org/t/p/';
export const GRID_IMAGE_SIZE = 'w342';
export const DETAIL_IMAGE_SIZE = 'w500';
