"""TV volumes (physical releases) and favorite episodes: add, edit, delete with confirmation."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

import commands
import covers
import forms
import queries
from db import MySQLError, transaction
from episodes import parse_episodes

bp = Blueprint("tvitems", __name__, url_prefix="/tv")


def _show_or_404(show_id):
    show = queries.get_tv(show_id)
    if show is None:
        abort(404)
    return show


def _warn_outside(show, numbers, what):
    outside = [n for n in numbers if show["ep_count"] and not 1 <= n <= show["ep_count"]]
    if outside:
        flash(f"Note: {what} {', '.join(map(str, outside[:5]))}{'…' if len(outside) > 5 else ''} "
              f"is outside 1–{show['ep_count']} (the show's episode count). Saved anyway.", "warn")


# --- Volumes --------------------------------------------------------------------------

@bp.route("/<int:show_id>/volume/new", methods=["GET", "POST"])
def volume_new(show_id):
    return _volume_form(_show_or_404(show_id), None)


@bp.route("/volume/<int:volume_id>/edit", methods=["GET", "POST"])
def volume_edit(volume_id):
    volume = queries.get_volume(volume_id)
    if volume is None:
        abort(404)
    return _volume_form(_show_or_404(volume["show_id"]), volume)


def _volume_form(show, existing):
    all_formats = queries.all_formats()

    def render(values, selected, errors=None):
        return render_template(
            "volume_form.html", show=show, existing=existing, all_formats=all_formats,
            values=values, selected_formats=selected, errors=errors or {},
        )

    if request.method == "GET":
        if existing:
            return render(forms.volume_values(existing), [f["id"] for f in existing["formats"]])
        return render({}, [])

    clean, format_ids, errors = forms.parse_volume(request.form, {f["id"] for f in all_formats})
    old_cover = existing["cover_image"] if existing else None
    new_cover, to_delete = old_cover, None
    if not errors:
        new_cover, to_delete, cover_error = covers.handle_cover(request.files, request.form, old_cover)
        if cover_error:
            errors["cover"] = cover_error
    if errors:
        return render(request.form, format_ids, errors)

    clean["cover_image"] = new_cover
    clean["show_id"] = show["id"]
    try:
        with transaction():
            if existing:
                commands.update_volume(existing["id"], clean)
                saved_id = existing["id"]
            else:
                saved_id = commands.create_volume(clean)
            commands.set_volume_formats(saved_id, format_ids)
    except Exception:
        if new_cover != old_cover:
            covers.delete_cover(new_cover)
        raise
    covers.delete_cover(to_delete)
    _warn_outside(show, parse_episodes(clean["episodes"])[0], "episode")
    flash(f"Saved “{clean['name']}”.", "ok")
    return redirect(url_for("tv.detail", show_id=show["id"]))


@bp.route("/volume/<int:volume_id>/delete", methods=["GET", "POST"])
def volume_delete(volume_id):
    volume = queries.get_volume(volume_id)
    if volume is None:
        abort(404)
    show_url = url_for("tv.detail", show_id=volume["show_id"])
    if request.method == "POST":
        with transaction():
            commands.delete_volume(volume_id)
        covers.delete_cover(volume["cover_image"])
        flash(f"Deleted “{volume['name']}” of {volume['show_name']}.", "ok")
        return redirect(show_url)
    return render_template(
        "confirm_delete.html",
        title=f"Delete “{volume['name']}” of {volume['show_name']}?",
        message="Only this release is removed. The show stays in your collection.",
        details=[
            "Episodes: " + (volume["episode_text"] or "—"),
            "Formats: " + (", ".join(f["name"] for f in volume["formats"]) or "—"),
        ],
        confirm_label="Delete volume",
        cancel_url=show_url,
    )


# --- Favorite episodes ----------------------------------------------------------------

@bp.route("/<int:show_id>/favorite/new", methods=["GET", "POST"])
def favorite_new(show_id):
    return _favorite_form(_show_or_404(show_id), None)


@bp.route("/favorite/<int:favorite_id>/edit", methods=["GET", "POST"])
def favorite_edit(favorite_id):
    favorite = queries.get_favorite(favorite_id)
    if favorite is None:
        abort(404)
    return _favorite_form(_show_or_404(favorite["show_id"]), favorite)


def _favorite_form(show, existing):
    def render(values, errors=None):
        return render_template(
            "favorite_form.html", show=show, existing=existing, values=values, errors=errors or {},
        )

    if request.method == "GET":
        return render(forms.favorite_values(existing) if existing else {})

    clean, errors = forms.parse_favorite(request.form)
    if errors:
        return render(request.form, errors)

    clean["show_id"] = show["id"]
    try:
        with transaction():
            if existing:
                commands.update_favorite(existing["id"], clean)
            else:
                commands.create_favorite(clean)
    except MySQLError as exc:
        if exc.args and exc.args[0] == 1062:  # duplicate key; transaction has rolled back
            return render(request.form, {"episode_num": "This show already has a favorite with that production number."})
        raise
    _warn_outside(show, [clean["episode_num"]], "episode")
    flash(f"Saved favorite {_favorite_label(clean)}.", "ok")
    return redirect(url_for("tv.detail", show_id=show["id"]))


def _favorite_label(favorite):
    season = favorite["season_num"]
    episode = favorite["episode_num"]
    return f"episode {episode}" if season is None else f"episode {episode} (season {season})"


@bp.route("/favorite/<int:favorite_id>/delete", methods=["GET", "POST"])
def favorite_delete(favorite_id):
    favorite = queries.get_favorite(favorite_id)
    if favorite is None:
        abort(404)
    show_url = url_for("tv.detail", show_id=favorite["show_id"])
    if request.method == "POST":
        with transaction():
            commands.delete_favorite(favorite_id)
        flash(f"Removed {_favorite_label(favorite)} from the favorites of {favorite['show_name']}.", "ok")
        return redirect(show_url)
    return render_template(
        "confirm_delete.html",
        title=f"Remove {_favorite_label(favorite)} from favorites?",
        message=f"Only the favorite entry for {favorite['show_name']} is removed.",
        details=[f"Title: {favorite['title'] or '—'}"],
        confirm_label="Remove favorite",
        cancel_url=show_url,
    )
