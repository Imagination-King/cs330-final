"""Cover image uploads. Files live in static/covers/; the DB stores 'covers/<file>'."""
import os
import uuid

from flask import current_app

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp", "gif"}


def _covers_dir():
    return current_app.config["COVERS_DIR"]


def save_cover(file_storage):
    """Save an uploaded image. Returns (relative_path, error); (None, None) if no file."""
    if file_storage is None or not file_storage.filename:
        return None, None
    ext = file_storage.filename.rsplit(".", 1)[-1].lower() if "." in file_storage.filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        return None, "Cover must be a JPG, PNG, WebP or GIF image."
    filename = f"{uuid.uuid4().hex}.{ext}"
    os.makedirs(_covers_dir(), exist_ok=True)
    file_storage.save(os.path.join(_covers_dir(), filename))
    return f"covers/{filename}", None


def delete_cover(relative_path):
    """Remove a file we saved earlier. Ignores anything that isn't one of ours."""
    if not relative_path or not relative_path.startswith("covers/"):
        return
    filename = os.path.basename(relative_path)
    if relative_path != f"covers/{filename}":
        return
    try:
        os.remove(os.path.join(_covers_dir(), filename))
    except OSError:
        pass


def handle_cover(files, form, existing_path=None):
    """Work out the cover change for a submitted form.

    Returns (new_path, old_path_to_delete, error). Save the new path in the DB;
    delete old_path_to_delete only after the DB write succeeds.
    """
    new_path, error = save_cover(files.get("cover"))
    if error:
        return existing_path, None, error
    if new_path:
        return new_path, existing_path, None
    if form.get("remove_cover") == "1" and existing_path:
        return None, existing_path, None
    return existing_path, None, None
