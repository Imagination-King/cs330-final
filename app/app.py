"""Movie collection web interface.  Run with:  python app.py"""
import os
import secrets

from flask import Flask, render_template

import db
import webutil
from routes_browse import bp as browse_bp
from routes_collections import bp as collections_bp
from routes_copies import bp as copies_bp
from routes_movies import bp as movies_bp
from routes_tv import bp as tv_bp
from routes_tv_items import bp as tv_items_bp

SETTINGS = ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME", "SECRET_KEY")


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(
        DB_HOST="localhost", DB_PORT=3306, DB_USER="root", DB_PASSWORD="",
        DB_NAME="my_collection", SECRET_KEY=None,
        MAX_CONTENT_LENGTH=8 * 1024 * 1024,  # cover uploads up to 8 MB
    )
    # Settings come from config.py, then MC_* environment variables.
    app.config.from_pyfile(os.path.join(app.root_path, "config.py"), silent=True)
    for key in SETTINGS:
        value = os.environ.get("MC_" + key)
        if value is not None:
            app.config[key] = value
    if test_config:
        app.config.update(test_config)

    # Without a SECRET_KEY we still run, but sessions reset on every restart.
    app.config["SECRET_KEY"] = app.config.get("SECRET_KEY") or secrets.token_hex(32)
    app.config.setdefault("COVERS_DIR", os.path.join(app.static_folder, "covers"))

    app.teardown_appcontext(db.close_db)
    app.before_request(webutil.check_csrf)
    app.jinja_env.globals.update(csrf_token=webutil.csrf_token, args_url=webutil.args_url)
    app.jinja_env.filters.update(
        date=webutil.fmt_date, rating=webutil.fmt_rating, cover_url=webutil.cover_url
    )

    for blueprint in (browse_bp, movies_bp, tv_bp, tv_items_bp, collections_bp, copies_bp):
        app.register_blueprint(blueprint)

    def error_page(title, message, status):
        return render_template("error.html", title=title, message=message), status

    @app.errorhandler(400)
    def bad_request(e):
        return error_page("Can't do that", e.description, 400)

    @app.errorhandler(404)
    def not_found(e):
        return error_page("Not found", "That page doesn't exist.", 404)

    @app.errorhandler(413)
    def too_large(e):
        return error_page("File too large", "Cover images can be at most 8 MB.", 413)

    @app.errorhandler(db.MySQLError)
    def database_error(e):
        app.logger.exception("Database error")
        return error_page("Database error", str(e), 500)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
