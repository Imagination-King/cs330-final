"""TV shows: detail, add, edit. (No delete: TV shows can't be deleted from the web interface.)"""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

import commands
import covers
import forms
import queries
from db import transaction
from webutil import render_detail

bp = Blueprint("tv", __name__, url_prefix="/tv")


@bp.get("/<int:show_id>")
def detail(show_id):
    show = queries.get_tv(show_id)
    if show is None:
        abort(404)
    return render_detail("tv_detail.html", s=show)


@bp.route("/new", methods=["GET", "POST"])
def new():
    return _form(None)


@bp.route("/<int:show_id>/edit", methods=["GET", "POST"])
def edit(show_id):
    return _form(show_id)


def _form(show_id):
    existing = None
    if show_id is not None:
        existing = queries.get_tv(show_id)
        if existing is None:
            abort(404)

    all_tags = queries.all_tags()

    def show(values, selected_tags, errors=None):
        return render_template(
            "tv_form.html", existing=existing, all_tags=all_tags,
            statuses=forms.TV_STATUSES, values=values, selected_tags=selected_tags,
            errors=errors or {},
        )

    if request.method == "GET":
        if existing:
            return show(forms.tv_values(existing), [t["id"] for t in existing["tags"]])
        return show({"status": "completed"}, [])

    clean, tag_ids, errors = forms.parse_tv(request.form, {t["id"] for t in all_tags})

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
                commands.update_tv(show_id, clean)
                saved_id = show_id
            else:
                saved_id = commands.create_tv(clean)
            commands.set_tv_tags(saved_id, tag_ids)
    except Exception:
        if new_cover != old_cover:
            covers.delete_cover(new_cover)
        raise

    covers.delete_cover(to_delete)
    flash(f"Saved “{clean['name']}”.", "ok")
    return redirect(url_for("tv.detail", show_id=saved_id))
