-- What the app expects, on top of your ORIGINAL schema (movies, movie_copies, collections,
-- tv_shows, formats, copy_formats, tags, movie_tags, tv_tags).
--
-- Consolidated alternative to the week-9 and week-10 migration scripts.
-- If you already ran week 9, see the migration notes at the bottom and the root README.

USE my_collection;

ALTER TABLE movies  ADD COLUMN cover_image VARCHAR(255);
ALTER TABLE tv_shows ADD COLUMN cover_image VARCHAR(255);
ALTER TABLE collections RENAME box_sets,
    ADD COLUMN cover_image VARCHAR(255);

CREATE TABLE tv_volumes(  -- physical copies of full series, individual seasons, or sets of episodes
    id INTEGER PRIMARY KEY AUTO_INCREMENT,
    show_id INTEGER NOT NULL,
    name VARCHAR(255) NOT NULL,
    details VARCHAR(255),
    episodes VARCHAR(255),            -- production numbers: '1-15', '1, 3, 5', '1-4, 7'
    cover_image VARCHAR(255),
    FOREIGN KEY (show_id) REFERENCES tv_shows(id)
);

CREATE TABLE volume_formats(
    volume_id INTEGER,
    format_id INTEGER,
    PRIMARY KEY(volume_id, format_id),
    FOREIGN KEY (volume_id) REFERENCES tv_volumes(id),
    FOREIGN KEY (format_id) REFERENCES formats(id)
);

CREATE TABLE tv_favorite_episodes(
    id INTEGER AUTO_INCREMENT PRIMARY KEY,
    show_id INTEGER NOT NULL,
    season_num INTEGER,
    episode_num INTEGER NOT NULL,
    title VARCHAR(255) NOT NULL,
    note TEXT,
    FOREIGN KEY (show_id) REFERENCES tv_shows(id) ON DELETE CASCADE,
    UNIQUE KEY(show_id, episode_num)
);

-- ---------------------------------------------------------------------------------------
-- Already ran week 9? Run only this:
--
--   DROP TABLE IF EXISTS volume_episode;
--   DROP TABLE IF EXISTS tv_episodes;
--   ALTER TABLE tv_volumes ADD COLUMN episodes VARCHAR(255) AFTER details;
--   -- then the CREATE TABLE tv_favorite_episodes statement above, if it does not already exist.
--   -- For an existing favorites table, migrate its columns and indexes instead (see root README).
--
-- tv_shows.format_id (from the first version of this app) is no longer used. A show's formats
-- are the formats of its volumes. You can leave the column or drop it.
