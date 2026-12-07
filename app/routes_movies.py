"""Movies: detail, add, edit. (No delete: movies can't be deleted from the web interface.)"""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

import commands
import covers
import forms
import queries
from db import transaction
from webutil import render_detail

bp = Blueprint("movies", __name__, url_prefix="/movie")


@bp.get("/<int:movie_id>")
def detail(movie_id):
    movie = queries.get_movie(movie_id)
    if movie is None:
        abort(404)
    return render_detail("movie_detail.html", m=movie)


@bp.route("/new", methods=["GET", "POST"])
def new():
    return _form(None)


@bp.route("/<int:movie_id>/edit", methods=["GET", "POST"])
def edit(movie_id):
    return _form(movie_id)


def _form(movie_id):
    existing = None
    if movie_id is not None:
        existing = queries.get_movie(movie_id)
        if existing is None:
            abort(404)

    all_tags = queries.all_tags()

    def show(values, selected_tags, errors=None, duplicates=None, file_note=False):
        return render_template(
            "movie_form.html", existing=existing, all_tags=all_tags, values=values,
            selected_tags=selected_tags, errors=errors or {},
            duplicates=duplicates or [], file_note=file_note,
        )

    if request.method == "GET":
        if existing:
            return show(forms.movie_values(existing), [t["id"] for t in existing["tags"]])
        return show({}, [])

    clean, tag_ids, errors = forms.parse_movie(request.form, {t["id"] for t in all_tags})

    # Adding a movie whose title already exists: warn first, add only if confirmed.
    if not errors and existing is None and request.form.get("confirm_duplicate") != "1":
        duplicates = queries.find_movies_by_title(clean["name"])
        if duplicates:
            uploaded = request.files.get("cover")
            return show(request.form, tag_ids, duplicates=duplicates,
                        file_note=bool(uploaded and uploaded.filename))

    old_cover = existing["cover_image"] if existing else None
    new_cover, to_delete = old_cover, None
    if not errors:
        new_cover, to_delete, cover_error = covers.handle_cover(request.files, request.form, old_cover)
        if cover_error:
            errors["cover"] = cover_error
    if errors:
        return show(request.form, tag_ids, errors=errors)

    clean["cover_image"] = new_cover
    try:
        with transaction():
            if existing:
                commands.update_movie(movie_id, clean)
                saved_id = movie_id
            else:
                saved_id = commands.create_movie(clean)
            commands.set_movie_tags(saved_id, tag_ids)
    except Exception:
        if new_cover != old_cover:
            covers.delete_cover(new_cover)
        raise

    covers.delete_cover(to_delete)
    flash(f"Saved “{clean['name']}”.", "ok")
    return redirect(url_for("movies.detail", movie_id=saved_id))
