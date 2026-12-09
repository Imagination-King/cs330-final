USE my_collection;

DROP TABLE IF EXISTS volume_episode;
DROP TABLE IF EXISTS tv_episodes;

ALTER TABLE tv_volumes
ADD COLUMN episodes VARCHAR(255) NULL; -- comma separated list, range, or combo of both (1-7, 10, 12)

CREATE TABLE volume_format(
    vol_id INTEGER REFERENCES tv_volumes(id),
    format_id INTEGER REFERENCES formats(id),
    PRIMARY KEY (vol_id, format_id)
);

CREATE TABLE IF NOT EXISTS tv_favorite_episodes(
    id INTEGER AUTO_INCREMENT PRIMARY KEY,
    show_id INTEGER NOT NULL,
    season_num INTEGER,
    episode_num INTEGER NOT NULL,
    title VARCHAR(255) NOT NULL,
    note TEXT,
    FOREIGN KEY (show_id) REFERENCES tv_shows(id) ON DELETE CASCADE,
    UNIQUE KEY(show_id, episode_num)
);
