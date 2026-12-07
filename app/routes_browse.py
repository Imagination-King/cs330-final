"""The main page: grid/list of movies, TV shows and box sets, with filters and stats."""
from flask import Blueprint, make_response, render_template, request

import listing
import queries
from forms import TV_STATUSES

bp = Blueprint("browse", __name__)

ONE_YEAR = 60 * 60 * 24 * 365


@bp.get("/")
def index():
    f = listing.parse_filters(request.args)
    items = listing.apply_filters(queries.load_catalog(), f)
    items = listing.sort_items(items, f)

    # The chosen view is remembered in a cookie so the page opens the way you left it.
    requested = request.args.get("view")
    view = requested if requested in ("grid", "list") else request.cookies.get("view", "grid")
    if view not in ("grid", "list"):
        view = "grid"

    response = make_response(render_template(
        "index.html",
        items=items,
        stats=listing.compute_stats(items),
        f=f,
        view=view,
        formats=queries.all_formats(),
        tags=queries.all_tags(),
        statuses=TV_STATUSES,
    ))
    if requested in ("grid", "list"):
        response.set_cookie("view", view, max_age=ONE_YEAR, samesite="Lax")
    return response
