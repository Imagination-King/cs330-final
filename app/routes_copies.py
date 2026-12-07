"""Movie copies: add, edit, and delete with confirmation."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

import commands
import forms
import queries
from db import transaction
from webutil import safe_next

bp = Blueprint("copies", __name__, url_prefix="/copy")


@bp.route("/new", methods=["GET", "POST"])
def new():
    return _form(None)


@bp.route("/<int:copy_id>/edit", methods=["GET", "POST"])
def edit(copy_id):
    return _form(copy_id)


def _form(copy_id):
    existing = None
    if copy_id is not None:
        existing = queries.get_copy(copy_id)
        if existing is None:
            abort(404)

    movies = queries.all_movie_names()
    collections = queries.all_collections()
    all_formats = queries.all_formats()
    next_url = safe_next("")

    def show(values, selected_formats, errors=None):
        return render_template(
            "copy_form.html", existing=existing, movies=movies, collections=collections,
            all_formats=all_formats, values=values, selected_formats=selected_formats,
            errors=errors or {}, next_url=next_url,
        )

    if request.method == "GET":
        if existing:
            return show(forms.copy_values(existing), [f["id"] for f in existing["formats"]])
        return show({
            "movie_id": request.args.get("movie_id", ""),
            "collection_id": request.args.get("collection_id", ""),
        }, [])

    clean, format_ids, errors = forms.parse_copy(
        request.form,
        {m["id"] for m in movies},
        {c["id"] for c in collections},
        {f["id"] for f in all_formats},
    )
    if errors:
        return show(request.form, format_ids, errors)

    with transaction():
        if existing:
            commands.update_copy(copy_id, clean)
            saved_id = copy_id
        else:
            saved_id = commands.create_copy(clean)
        commands.set_copy_formats(saved_id, format_ids)

    flash("Copy saved.", "ok")
    return redirect(safe_next(url_for("movies.detail", movie_id=clean["movie_id"])))


@bp.route("/<int:copy_id>/delete", methods=["GET", "POST"])
def delete(copy_id):
    copy = queries.get_copy(copy_id)
    if copy is None:
        abort(404)
    movie_url = url_for("movies.detail", movie_id=copy["movie_id"])

    if request.method == "POST":
        with transaction():
            commands.delete_copy(copy_id)
        flash(f"Deleted a copy of “{copy['movie_name']}”.", "ok")
        return redirect(safe_next(movie_url))

    description = [f"Edition: {copy['edition'] or '—'}"]
    description.append("Formats: " + (", ".join(f["name"] for f in copy["formats"]) or "—"))
    if copy["collection_name"]:
        description.append(f"Box set: {copy['collection_name']}")
    return render_template(
        "confirm_delete.html",
        title=f"Delete this copy of “{copy['movie_name']}”?",
        message="Only this copy is removed. The movie stays in your collection.",
        details=description,
        confirm_label="Delete copy",
        cancel_url=safe_next(movie_url),
    )
