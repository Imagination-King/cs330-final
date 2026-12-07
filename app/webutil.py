"""Small web helpers: CSRF, redirects, template filters, detail rendering."""
import hmac
import re
import secrets
from decimal import Decimal
from urllib.parse import urlsplit

from flask import abort, make_response, render_template, request, session, url_for


# --- CSRF -------------------------------------------------------------------

def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]


def check_csrf():
    if request.method == "POST":
        sent = request.form.get("_csrf", "")
        expected = session.get("_csrf", "")
        if not expected or not hmac.compare_digest(sent, expected):
            abort(400, description="This form expired. Go back, reload the page and try again.")


# --- URLs -------------------------------------------------------------------

def args_url(**overrides):
    """URL of the browse page with the current query args plus overrides."""
    merged = dict(request.args.items())
    merged.update(overrides)
    merged = {k: v for k, v in merged.items() if v not in (None, "")}
    return url_for("browse.index", **merged)


def safe_next(default):
    """The ?next= / next form value if it is a local path, otherwise `default`."""
    nxt = request.values.get("next", "")
    if nxt.startswith("/") and not nxt.startswith("//") and "\\" not in nxt and not urlsplit(nxt).netloc:
        return nxt
    return default


# --- Template filters ---------------------------------------------------------

def fmt_date(value):
    return value.isoformat() if value else "—"


def fmt_rating(value):
    if value is None:
        return "—"
    return format(Decimal(value).normalize(), "f")


TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w342"
_TMDB_POSTER_PATH = re.compile(r"^/[^/]+\.(?:jpe?g|png|webp)$", re.IGNORECASE)


def cover_url(path):
    """cover_image can be an upload ('covers/x.jpg'), a full URL, or a TMDB poster path ('/abc.jpg')."""
    if not path:
        return ""
    if path.startswith(("http://", "https://")):
        return path
    if _TMDB_POSTER_PATH.match(path):
        return TMDB_IMAGE_BASE + path
    return url_for("static", filename=path)


# --- Detail pages: modal fragment or full page --------------------------------

def render_detail(template, **context):
    """Detail pages render as a bare fragment for the modal (fetched with an
    X-Modal header) and as a normal full page when opened directly."""
    is_modal = bool(request.headers.get("X-Modal"))
    layout = "modal_frame.html" if is_modal else "page_frame.html"
    response = make_response(render_template(template, layout=layout, **context))
    response.headers["Vary"] = "X-Modal"
    return response
