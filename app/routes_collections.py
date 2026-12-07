"""Collections (box sets): detail, add, edit, and delete with confirmation."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

import commands
import covers
import forms
import queries
from db import transaction
from webutil import render_detail

bp = Blueprint("collections", __name__, url_prefix="/collection")


@bp.get("/<int:collection_id>")
def detail(collection_id):
    collection = queries.get_collection(collection_id)
    if collection is None:
        abort(404)
    return render_detail("collection_detail.html", c=collection)


@bp.route("/new", methods=["GET", "POST"])
def new():
    return _form(None)


@bp.route("/<int:collection_id>/edit", methods=["GET", "POST"])
def edit(collection_id):
    return _form(collection_id)


def _form(collection_id):
    existing = None
    if collection_id is not None:
        existing = queries.get_collection(collection_id)
        if existing is None:
            abort(404)

    def show(values, errors=None):
        return render_template("collection_form.html", existing=existing,
                               values=values, errors=errors or {})

    if request.method == "GET":
        return show(forms.collection_values(existing) if existing else {})

    clean, errors = forms.parse_collection(request.form)
    old_cover = existing["cover_image"] if existing else None
    new_cover, to_delete = old_cover, None
    if not errors:
        new_cover, to_delete, cover_error = covers.handle_cover(request.files, request.form, old_cover)
        if cover_error:
            errors["cover"] = cover_error
    if errors:
        return show(request.form, errors)

    clean["cover_image"] = new_cover
    try:
        with transaction():
            if existing:
                commands.update_collection(collection_id, clean)
                saved_id = collection_id
            else:
                saved_id = commands.create_collection(clean)
    except Exception:
        if new_cover != old_cover:
            covers.delete_cover(new_cover)
        raise

    covers.delete_cover(to_delete)
    flash(f"Saved “{clean['name']}”.", "ok")
    return redirect(url_for("collections.detail", collection_id=saved_id))


@bp.route("/<int:collection_id>/delete", methods=["GET", "POST"])
def delete(collection_id):
    collection = queries.get_collection(collection_id)
    if collection is None:
        abort(404)

    if request.method == "POST":
        with transaction():
            commands.delete_collection(collection_id)
        covers.delete_cover(collection["cover_image"])
        flash(f"Deleted the box set “{collection['name']}”.", "ok")
        return redirect(url_for("browse.index"))

    count = len(collection["copies"])
    details = []
    if count:
        details.append(
            f"Its {count} cop{'y' if count == 1 else 'ies'} will NOT be deleted. "
            "They become standalone copies of their movies."
        )
    else:
        details.append("It has no copies in it.")
    return render_template(
        "confirm_delete.html",
        title=f"Delete the box set “{collection['name']}”?",
        message="This removes the box set itself.",
        details=details,
        confirm_label="Delete box set",
        cancel_url=url_for("collections.detail", collection_id=collection_id),
    )
