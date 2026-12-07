"""Write statements. Call these inside `with transaction():`.

Note there is deliberately no delete_movie or delete_tv: movies and TV shows
can't be deleted from the web interface. Only copies, collections, TV volumes and favorite episodes can.
"""
from db import execute


def _replace_links(table, owner_col, owner_id, other_col, other_ids):
    # table and column names are fixed strings from the callers below, never user input.
    execute(f"DELETE FROM {table} WHERE {owner_col} = %s", (owner_id,))
    for other_id in other_ids:
        execute(
            f"INSERT INTO {table} ({owner_col}, {other_col}) VALUES (%s, %s)",
            (owner_id, other_id),
        )


# --- Movies ---------------------------------------------------------------------

def create_movie(d):
    return execute(
        "INSERT INTO movies (name, rel_date, rating, review, cover_image) VALUES (%s, %s, %s, %s, %s)",
        (d["name"], d["rel_date"], d["rating"], d["review"], d["cover_image"]),
    )


def update_movie(movie_id, d):
    execute(
        "UPDATE movies SET name = %s, rel_date = %s, rating = %s, review = %s, cover_image = %s WHERE id = %s",
        (d["name"], d["rel_date"], d["rating"], d["review"], d["cover_image"], movie_id),
    )


def set_movie_tags(movie_id, tag_ids):
    _replace_links("movie_tags", "movie_id", movie_id, "tag_id", tag_ids)


# --- TV shows ---------------------------------------------------------------------

def create_tv(d):
    return execute(
        """INSERT INTO tv_shows
               (name, start_date, end_date, status, ep_count, rating, review, cover_image)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
        (d["name"], d["start_date"], d["end_date"], d["status"], d["ep_count"],
         d["rating"], d["review"], d["cover_image"]),
    )


def update_tv(show_id, d):
    execute(
        """UPDATE tv_shows
           SET name = %s, start_date = %s, end_date = %s, status = %s, ep_count = %s,
               rating = %s, review = %s, cover_image = %s
           WHERE id = %s""",
        (d["name"], d["start_date"], d["end_date"], d["status"], d["ep_count"],
         d["rating"], d["review"], d["cover_image"], show_id),
    )


def set_tv_tags(show_id, tag_ids):
    _replace_links("tv_tags", "tv_id", show_id, "tag_id", tag_ids)


# --- TV volumes and favorite episodes -------------------------------------------------

def create_volume(d):
    return execute(
        "INSERT INTO tv_volumes (show_id, name, details, episodes, cover_image) VALUES (%s, %s, %s, %s, %s)",
        (d["show_id"], d["name"], d["details"], d["episodes"], d["cover_image"]),
    )


def update_volume(volume_id, d):
    execute(
        "UPDATE tv_volumes SET name = %s, details = %s, episodes = %s, cover_image = %s WHERE id = %s",
        (d["name"], d["details"], d["episodes"], d["cover_image"], volume_id),
    )


def set_volume_formats(volume_id, format_ids):
    _replace_links("volume_formats", "volume_id", volume_id, "format_id", format_ids)


def delete_volume(volume_id):
    """Deletes one physical release. The show itself is untouched."""
    execute("DELETE FROM volume_formats WHERE volume_id = %s", (volume_id,))
    execute("DELETE FROM tv_volumes WHERE id = %s", (volume_id,))


def create_favorite(d):
    return execute(
        "INSERT INTO tv_favorite_episodes (show_id, season_num, episode_num, title, note) VALUES (%s, %s, %s, %s, %s)",
        (d["show_id"], d["season_num"], d["episode_num"], d["title"], d["note"]),
    )


def update_favorite(favorite_id, d):
    execute(
        "UPDATE tv_favorite_episodes SET season_num = %s, episode_num = %s, title = %s, note = %s WHERE id = %s",
        (d["season_num"], d["episode_num"], d["title"], d["note"], favorite_id),
    )


def delete_favorite(favorite_id):
    execute("DELETE FROM tv_favorite_episodes WHERE id = %s", (favorite_id,))


# --- Collections --------------------------------------------------------------------

def create_collection(d):
    return execute(
        "INSERT INTO box_sets (name, cover_image) VALUES (%s, %s)",
        (d["name"], d["cover_image"]),
    )


def update_collection(collection_id, d):
    execute(
        "UPDATE box_sets SET name = %s, cover_image = %s WHERE id = %s",
        (d["name"], d["cover_image"], collection_id),
    )


def delete_collection(collection_id):
    """Deletes the box set only. Its copies stay and become standalone copies."""
    execute("UPDATE movie_copies SET collection_id = NULL WHERE collection_id = %s", (collection_id,))
    execute("DELETE FROM box_sets WHERE id = %s", (collection_id,))


# --- Copies ---------------------------------------------------------------------------

def create_copy(d):
    return execute(
        "INSERT INTO movie_copies (edition, movie_id, collection_id) VALUES (%s, %s, %s)",
        (d["edition"], d["movie_id"], d["collection_id"]),
    )


def update_copy(copy_id, d):
    execute(
        "UPDATE movie_copies SET edition = %s, movie_id = %s, collection_id = %s WHERE id = %s",
        (d["edition"], d["movie_id"], d["collection_id"], copy_id),
    )


def set_copy_formats(copy_id, format_ids):
    _replace_links("copy_formats", "copy_id", copy_id, "format_id", format_ids)


def delete_copy(copy_id):
    """Deletes one copy. The movie itself is untouched."""
    execute("DELETE FROM copy_formats WHERE copy_id = %s", (copy_id,))
    execute("DELETE FROM movie_copies WHERE id = %s", (copy_id,))
