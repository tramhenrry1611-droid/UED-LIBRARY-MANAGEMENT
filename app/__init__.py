"""Khởi tạo Flask Application theo mô hình MVC chia theo mô-đun."""

from flask import Flask, redirect, url_for

from app.cli import register_cli
from app.config import Config
from app.modules.auth.controllers import auth_bp
from app.modules.books.controllers import books_bp
from app.modules.circulation.controllers import circulation_bp
from app.modules.penalties.controllers import penalties_bp
from app.modules.reports.controllers import reports_bp


def create_app(config_class: type[Config] = Config) -> Flask:
    """Tạo và cấu hình Flask app cùng 5 Blueprint mô-đun."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(books_bp, url_prefix="/books")
    app.register_blueprint(circulation_bp, url_prefix="/circulation")
    app.register_blueprint(penalties_bp, url_prefix="/penalties")
    app.register_blueprint(reports_bp, url_prefix="/reports")

    register_cli(app)

    @app.route("/")
    def index():
        return redirect(url_for("reports.index"))

    return app
